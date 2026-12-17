import ApplicationServices
import AppKit
import VyomCore

struct Proposal {
    let text: String
    let action: Command
    let label: Label?
    let app: NSRunningApplication
    let field: AXUIElement?
    let created = ProcessInfo.processInfo.systemUptime
}

@MainActor final class Controller: ObservableObject {
    @Published var input = ""
    @Published var status = "Try “highlight Settings” or “annotate Hello”"
    @Published var goal: Goal?
    @Published var checkFile = false
    @Published var workflow: Workflow?
    @Published var pending: Proposal?
    @Published var listening = false
    @Published var transcript = ""
    @Published var busy = false
    @Published var paused = false
    @Published var elapsed = ""
    @Published var settings = false
    weak var panel: NSPanel?
    private let screen = Screen()
    // Test fixtures may supply labels for visual annotations only. Input
    // proposals and confirmation always use the real screen.
    private let annotationSource: (() async throws -> LabelIndex)?
    init(annotationSource: (() async throws -> LabelIndex)? = nil) {
        self.annotationSource = annotationSource
    }
    func waitForAction() async { await work?.value }

    private let voice = Dictation()
    private let overlay = Overlay()
    private var session = Session()
    private var work: Task<Void, Never>?
    private var speechTimer: Task<Void, Never>?
    private var voiceJob: Task<Void, Never>?
    @Published var advice = ""
    private var visualJob: Task<Void, Never>?
    private var visualGoal = ""
    private var streamReady = false
    private var voiceEpoch = 0
    private var moving = false
    private var localMonitor: Any?
    private var globalMonitor: Any?
    private var partial = ""
    @Published private(set) var armedApp: String?
    private var permit: ScrollPermit?
    private var permitTimer: Task<Void, Never>?
    private var scrolled = false
    private var idle: Task<Void, Never>?
    private var takeover = false
    private var started = Date()
    private var defaults: UserDefaults { .standard }
    private var fast: Bool { defaults.bool(forKey: "fast") }

    func install() {
        screen.failed = { [weak self] in self?.stop("Screen capture ended") }
        voice.disconnected = { [weak self] in self?.stop("Voice ended. Start again when ready.") }
        voice.transcript = { [weak self] text, final in self?.heard(text, final: final) }
        let mask: NSEvent.EventTypeMask = [.keyDown, .mouseMoved, .leftMouseDown, .rightMouseDown, .scrollWheel]
        globalMonitor = NSEvent.addGlobalMonitorForEvents(matching: mask) { [weak self] e in
            self?.observe(e, local: false)
        }
        localMonitor = NSEvent.addLocalMonitorForEvents(matching: mask) { [weak self] e in
            self?.observe(e, local: true)
            return e.type == .keyDown && e.keyCode == 53 ? nil : e
        }
    }

    private func observe(_ event: NSEvent, local: Bool) {
        if event.cgEvent?.getIntegerValueField(.eventSourceUserData) == Input.marker { return }
        if event.type == .keyDown && event.keyCode == 53 {
            if !event.isARepeat && session.escape(at: ProcessInfo.processInfo.systemUptime) { stop() }
            else { pause() }
            return
        }
        if event.type == .keyDown && event.keyCode == 49 && event.modifierFlags.intersection(.deviceIndependentFlagsMask) == .control {
            panel?.makeKeyAndOrderFront(nil)
            return
        }
        if !local && permit != nil && event.type != .mouseMoved { disarm() }
        if takeover || moving || (!local && busy && event.type != .mouseMoved) {
            pause()
            if defaults.bool(forKey: "autoReady") {
                takeover = true
                idle = Task {
                    do { try await Task.sleep(nanoseconds: 1_500_000_000) } catch { return }
                    guard takeover else { return }
                    invalidate()
                    status = "Ready for a new request · previous action cancelled"
                }
            }
        }
        else if (pending != nil || workflow != nil) && !local && event.type != .mouseMoved {
            invalidate()
            status = "Control returned to you · request a new action"
        }
    }

    @discardableResult private func invalidate(paused: Bool = false) -> Int {
        idle?.cancel(); takeover = false
        disarm()
        let token = session.interrupt(paused: paused)
        work?.cancel(); work = nil; pending = nil; workflow = nil; goal = nil
        moving = false; busy = false; self.paused = paused
        overlay.clear()
        return token
    }
    func pause() {
        invalidate(paused: true)
        screen.clearRecent()
        clearAdvice()
        status = "Paused. Resume with a new request."
    }
    func stop(_ message: String = "Stopped") {
        invalidate()
        endVoice()
        status = message
    }
    func reset() {
        stop("Session memory cleared")
        session.forget(); input = ""; elapsed = ""
    }
    func toggleVoice() {
        if listening { stop("Voice off"); return }
        guard !paused else { status = "Resume first"; return }
        listening = true
        status = "Waiting for screen and microphone permissions…"
        let epoch = voiceEpoch
        voiceJob = Task {
            do {
                try await screen.start()
                guard epoch == voiceEpoch else { return }
                streamReady = true
                try await voice.start()
                if epoch == voiceEpoch { status = "Listening on device · English" }
            } catch {
                if epoch == voiceEpoch { stop(error.localizedDescription) }
            }
        }
    }
    private func disarm() {
        permitTimer?.cancel()
        armedApp = nil; permit = nil
    }
    func toggleScroll() {
        if permit != nil { disarm(); return }
        guard listening, !busy, !paused, workflow == nil, pending == nil, AXIsProcessTrusted(),
              !defaults.bool(forKey: "observeOnly"),
              let front = NSWorkspace.shared.frontmostApplication, front.processIdentifier != getpid()
        else { status = "Focus a target app and allow Accessibility first."; return }
        permit = ScrollPermit(pid: front.processIdentifier, now: ProcessInfo.processInfo.systemUptime)
        armedApp = front.localizedName ?? "current app"
        permitTimer = Task {
            do { try await Task.sleep(nanoseconds: 15_000_000_000) } catch { return }
            disarm()
        }
    }
    private func liveScroll(_ text: String) {
        guard let permit, !scrolled, !paused, !busy, workflow == nil, pending == nil,
              !defaults.bool(forKey: "observeOnly"),
              let app = NSWorkspace.shared.frontmostApplication,
              let n = permit.direction(for: text, front: app.processIdentifier, now: ProcessInfo.processInfo.systemUptime),
              let cursor = CGEvent(source: nil)?.location, Input.owns(cursor, pid: app.processIdentifier) else { return }
        disarm()
        scrolled = true
        do { try Input.scroll(n); status = "Spoken scroll sent" }
        catch { status = error.localizedDescription }
    }
    private func clearAdvice() {
        visualJob?.cancel()
        visualJob = nil
        visualGoal = ""; advice = ""
    }
    private func observeGoal(_ goal: String) {
        guard listening, streamReady, !paused, defaults.bool(forKey: "visualAdvice"),
              let model = defaults.string(forKey: "model"), !model.isEmpty,
              !goal.isEmpty, goal != visualGoal else { return }
        clearAdvice()
        visualGoal = goal
        visualJob = Task {
            do {
                try await Task.sleep(nanoseconds: 400_000_000)
                var previous: String?
                while !Task.isCancelled {
                    let frame = try await screen.frame()
                    try Task.checkCancellation()
                    let image = try await Planner.encode(frame)
                    if image == previous {
                        try await Task.sleep(nanoseconds: 600_000_000)
                        continue
                    }
                    let images = previous.map { [$0, image] } ?? [image]
                    let result = try await Planner.observe(images: images, goal: goal, model: model)
                    previous = image
                    try Task.checkCancellation()
                    advice = result
                    try await Task.sleep(nanoseconds: 600_000_000)
                }
            } catch {
                if !Task.isCancelled { advice = error.localizedDescription }
            }
        }
    }
    func endVoice() {
        clearAdvice()
        disarm(); scrolled = false
        streamReady = false
        voiceEpoch += 1; listening = false
        voiceJob?.cancel(); speechTimer?.cancel()
        voice.stop(); screen.stop()
        transcript = ""; partial = ""
    }
    private func heard(_ text: String, final: Bool) {
        guard listening else { return }
        transcript = text
        let parsed = Command.parse(text)
        if parsed == .stop { stop(); return }
        if parsed == .pause { pause() }
        if parsed != .reset && parsed != .pause { observeGoal(text) }
        if !paused && final && !scrolled { liveScroll(text) }
        if !paused && !final && text != partial {
            partial = text
            if busy || pending != nil || workflow != nil { invalidate(); status = "Listening for changes…" }
            liveScroll(text)
            // Clicks and typing remain preview-only during speech.
            if let command = parsed {
                switch command {
                case .circle(let label), .arrow(let label), .highlight(let label), .click(let label), .point(let label):
                    if label.count >= 3 { run("highlight " + label, preview: true) }
                default: break
                }
            }
        }
        speechTimer?.cancel()
        let epoch = voiceEpoch
        speechTimer = Task {
            if !final {
                do { try await Task.sleep(nanoseconds: 850_000_000) } catch { return }
            }
            guard listening, epoch == voiceEpoch else { return }
            voice.stop()
            partial = ""; transcript = ""
            let consumed = scrolled
            scrolled = false
            if !text.isEmpty && !consumed { run(text) }
            guard listening, epoch == voiceEpoch else { return }
            do { try await voice.start() }
            catch { if listening && epoch == voiceEpoch { stop(error.localizedDescription) } }
        }
    }

    private func retireUtterance() {
        if listening && streamReady {
            // Retire the old utterance before accepting typed steering.
            // A late recognition result must never override this request.
            voiceEpoch += 1
            let epoch = voiceEpoch
            speechTimer?.cancel()
            voiceJob?.cancel()
            voice.stop()
            partial = ""; transcript = ""; scrolled = false
            disarm()
            voiceJob = Task {
                guard listening, epoch == voiceEpoch else { return }
                do { try await voice.start() }
                catch { if epoch == voiceEpoch { stop(error.localizedDescription) } }
            }
        }
    }
    func cancelAction() {
        clearAdvice()
        retireUtterance()
        invalidate(paused: paused)
        status = "Action cancelled"
    }
    func submit() {
        let text = input
        guard !text.isEmpty else { return }
        input = ""
        retireUtterance()
        clearAdvice()
        run(text)
    }
    private func propose(_ request: String, token: Int, prior: Goal? = nil, failure: String = "") async throws {
        guard defaults.bool(forKey: "goalSharing"), !defaults.bool(forKey: "observeOnly"),
              let model = defaults.string(forKey: "model"), !model.isEmpty, AXIsProcessTrusted(),
              !request.isEmpty, request.count <= 1200 else { throw Issue.goalSetup }
        busy = true
        status = prior == nil ? "Planning from current screen…" : "Check failed. Looking for another route…"
        let apps = NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular }
            .compactMap { $0.localizedName }.prefix(40)
        let image = try await screen.frame(fresh: true)
        try Task.checkCancellation()
        let result = try await Planner.plan(frame: image, request: request, model: model,
                                            apps: Array(apps), prior: prior, failure: failure)
        guard session.accepts(token) else { return }
        let bound = try Workflow(result.workflow)
        workflow = bound
        goal = result
        busy = false
        status = (prior == nil ? "Review model plan" : "Previous result unverified. Review replacement") +
                 " · Final check in \(result.app) for \(result.expected)"
    }

    func run(_ text: String, preview: Bool = false) {
        let command = Command.parse(text)
        if command == .stop { stop(); return }
        if command == .pause { pause(); return }
        if command == .resume { invalidate(); status = "Ready for a new instruction"; return }
        if command == .reset { reset(); return }
        guard !paused else { return }
        if command == .repeatLast {
            if let old = session.last { run(old) } else { invalidate(); status = "No previous action" }
            return
        }
        let token = invalidate()
        started = Date(); elapsed = ""
        if !preview && text.lowercased().hasPrefix("goal ") {
            clearAdvice()
            busy = true
            work = Task {
                guard session.accepts(token) else { return }
                do { try await propose(String(text.dropFirst(5)), token: token) }
                catch { if session.accepts(token) { busy = false; status = error.localizedDescription } }
            }
            return
        }
        if text.lowercased().hasPrefix("workflow ") {
            guard !preview, !defaults.bool(forKey: "observeOnly"), AXIsProcessTrusted() else {
                status = "Enable control and Accessibility first."
                return
            }
            do {
                workflow = try Workflow(String(text.dropFirst(9)))
                status = "Review all steps. One approval covers the entire sequence."
            } catch { status = error.localizedDescription }
            return
        }
        if command == .clear { status = "Annotations cleared"; return }
        busy = true; status = "Locating target…"
        work = Task {
            do {
                var actionText = text
                var parsed = command
                var labels: LabelIndex?
                let useFast = fast
                if parsed == nil {
                    guard defaults.bool(forKey: "planner"), let model = defaults.string(forKey: "model"), !model.isEmpty else {
                        throw Issue.model
                    }
                    status = "Asking the local planner…"
                    if defaults.bool(forKey: "context") { labels = try await screen.labels(fast: useFast) }
                    guard session.accepts(token) else { return }
                    actionText = try await Planner.suggest(goal: text, instructions: defaults.string(forKey: "instructions") ?? "",
                                                         model: model, labels: labels?.labels ?? [], fast: useFast)
                    parsed = Command.parse(actionText)
                }
                guard let action = parsed, session.accepts(token) else { return }
                var label: Label?
                switch action {
                case .click(let name), .point(let name), .highlight(let name), .circle(let name), .arrow(let name):
                    if !action.needsReview, let annotationSource {
                        labels = try await annotationSource()
                    } else if labels == nil {
                        labels = try await screen.labels(fast: useFast)
                    }
                    guard session.accepts(token) else { return }
                    label = labels?.resolve(name, exactOnly: action.needsReview)
                    guard let label else {
                        busy = false; status = "No unique match. Try a more specific label."
                        return
                    }
                    switch action {
                    case .circle: overlay.show(rect: label.bounds, style: .circle)
                    case .arrow: overlay.show(rect: label.bounds, style: .arrow)
                    default: overlay.show(rect: label.bounds)
                    }
                case .line(let a,let b,let c,let d):
                    let p = CGPoint(x: a,y: b), q = CGPoint(x: c,y: d)
                    let rect = CGDisplayBounds(CGMainDisplayID())
                    guard rect.contains(p), rect.contains(q) else { throw Issue.display }
                    overlay.show(line: (p,q))
                case .note(let note): overlay.show(note: note)
                default: break
                }
                busy = false
                if !action.needsReview {
                    if !preview { session.remember(actionText) }
                    status = preview ? "Target preview · still listening" : "Annotation shown"
                    timing()
                    return
                }
                guard !defaults.bool(forKey: "observeOnly") else { status = "Observe only · control disabled"; return }
                guard AXIsProcessTrusted() else { status = "Allow Accessibility in System Settings to control apps."; return }
                let target: NSRunningApplication
                if case .focus(let name) = action {
                    let matches = NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular && $0.localizedName?.lowercased() == name.lowercased() }
                    guard matches.count == 1 else { throw Issue.changed }
                    target = matches[0]
                } else {
                    guard let front = NSWorkspace.shared.frontmostApplication, front.processIdentifier != getpid() else { throw Issue.changed }
                    target = front
                }
                var field: AXUIElement?
                if case .write = action {
                    field = Input.focusField(target.processIdentifier)
                    guard field != nil else { status = "Focus a standard, non-secure text field first."; return }
                }
                pending = Proposal(text: actionText, action: action, label: label, app: target, field: field)
                status = "Confirm for " + (target.localizedName ?? "the active app")
                timing()
            } catch {
                if session.accepts(token) { busy = false; status = error.localizedDescription }
            }
        }
    }
    private func timing() {
        elapsed = String(format: "%.0f ms", Date().timeIntervalSince(started) * 1000)
    }
    func approve() {
        if let plan = workflow {
            guard !paused, ProcessInfo.processInfo.systemUptime - plan.created <= 30 else {
                stop("Workflow expired")
                return
            }
            var file: FileCheck?
            if checkFile {
                clearAdvice()
                let generation = session.generation
                let picker = NSOpenPanel()
                picker.title = "Select the file that must change"
                picker.resolvesAliases = false
                guard picker.runModal() == .OK, let url = picker.url, session.accepts(generation) else { return }
                do { file = try FileCheck(url) }
                catch { status = error.localizedDescription; return }
                guard ProcessInfo.processInfo.systemUptime - plan.created <= 30 else {
                    stop("Workflow expired")
                    return
                }
            }
            let approved = goal
            let token = invalidate()
            panel?.resignKey()
            started = Date(); busy = true; moving = true
            work = Task {
                do {
                    do {
                        try await plan.run(screen: screen) { status = $0 }
                        guard session.accepts(token) else { return }
                        if let file {
                            status = "Checking for a stable file change…"
                            try await file.verify()
                            guard session.accepts(token) else { return }
                        }
                        status = approved.map { "Visible twice · \($0.app) / \($0.expected)" } ?? "Workflow checks passed"
                        if file != nil { status += " · File changed" }
                    } catch Issue.unverified {
                        guard session.accepts(token), let approved, approved.attempt == 1 else { throw Issue.unverified }
                        moving = false
                        try await propose(approved.request, token: token, prior: approved, failure: status)
                        guard session.accepts(token) else { return }
                    }
                } catch {
                    guard session.accepts(token) else { return }
                    status = error.localizedDescription
                }
                timing(); busy = false; moving = false
                if defaults.bool(forKey: "keepFocus") { panel?.makeKeyAndOrderFront(nil) }
            }
            return
        }
        guard let proposal = pending, !paused, !defaults.bool(forKey: "observeOnly") else { return }
        guard ProcessInfo.processInfo.systemUptime - proposal.created <= 30 else {
            stop("Approval expired. Request the action again.")
            return
        }
        let token = invalidate()
        panel?.resignKey()
        let pid = proposal.app.processIdentifier
        let speed = defaults.integer(forKey: "speed")
        started = Date(); busy = true; moving = true; status = "Acting · move the pointer to interrupt"
        work = Task {
            do {
                @MainActor func check() throws {
                    try Task.checkCancellation()
                    guard session.accepts(token), !proposal.app.isTerminated, AXIsProcessTrusted(),
                          NSWorkspace.shared.frontmostApplication?.processIdentifier == pid else { throw Issue.changed }
                }
                switch proposal.action {
                case .focus:
                    guard session.accepts(token), !proposal.app.isTerminated,
                          proposal.app.activate(options: []) else { throw Issue.changed }
                    let deadline = ProcessInfo.processInfo.systemUptime + 1
                    while NSWorkspace.shared.frontmostApplication?.processIdentifier != pid {
                        guard ProcessInfo.processInfo.systemUptime < deadline else { throw Issue.changed }
                        try await Task.sleep(nanoseconds: 10_000_000)
                    }
                    try check()
                case .click(let name), .point(let name):
                    try check()
                    let fresh = try await screen.labels(fast: fast, fresh: true)
                    try check()
                    guard let actual = fresh.resolve(name, exactOnly: true), let old = proposal.label,
                          actual.text == old.text, old.bounds.insetBy(dx: -3, dy: -3).contains(actual.bounds) else { throw Issue.changed }
                    let point = CGPoint(x: actual.bounds.midX, y: actual.bounds.midY)
                    guard Input.owns(point, pid: pid) else { throw Issue.changed }
                    try await Input.move(to: point, duration: speed == 1 ? 0.65 : (speed == 2 ? 0.08 : 0.27), validate: check)
                    try check()
                    if case .click = proposal.action {
                        guard Input.owns(point, pid: pid) else { throw Issue.changed }
                        try Input.click(at: point)
                    }
                case .write(let text):
                    try check()
                    guard let field = proposal.field else { throw Issue.changed }
                    try await Input.write(text, fast: fast) {
                        try check()
                        guard let now = Input.focusField(pid), CFEqual(field, now) else { throw Issue.changed }
                    }
                case .scroll(let n):
                    try check()
                    // Scroll at the target window centre, never at the confirmation button.
                    let app = AXUIElementCreateApplication(pid)
                    var target: CFTypeRef?
                    guard AXUIElementCopyAttributeValue(app,kAXFocusedWindowAttribute as CFString,&target) == .success, let target else { throw Issue.changed }
                    let window = target as! AXUIElement
                    var p: CFTypeRef?, s: CFTypeRef?
                    var pos = CGPoint.zero, size = CGSize.zero
                    guard AXUIElementCopyAttributeValue(window,kAXPositionAttribute as CFString,&p) == .success,
                          AXUIElementCopyAttributeValue(window,kAXSizeAttribute as CFString,&s) == .success,
                          let p, let s, AXValueGetValue(p as! AXValue,.cgPoint,&pos), AXValueGetValue(s as! AXValue,.cgSize,&size) else { throw Issue.changed }
                    let point = CGPoint(x: pos.x+size.width/2,y: pos.y+size.height/2)
                    guard Input.owns(point,pid: pid) else { throw Issue.changed }
                    try await Input.move(to: point,duration: 0.1,validate: check)
                    try check()
                    guard Input.owns(point, pid: pid) else { throw Issue.changed }
                    try Input.scroll(n)
                default: throw Issue.changed
                }
                guard session.accepts(token) else { return }
                timing(); busy = false; moving = false
                if case .write = proposal.action { session.forget() } else { session.remember(proposal.text) }
                status = "Input sent · check the result in the app"
                if defaults.bool(forKey: "keepFocus") { panel?.makeKeyAndOrderFront(nil) }
            } catch {
                if session.accepts(token) { busy = false; moving = false; status = error.localizedDescription }
            }
        }
    }
}
