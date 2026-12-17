import ApplicationServices
import AppKit
import SwiftUI

final class Panel: NSPanel {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { false }
}

@MainActor struct Workspace: View {
    @ObservedObject var controller: Controller
    @AppStorage("speed") var speed = 0
    @AppStorage("fast") var fast = false
    @AppStorage("keepFocus") var keepFocus = true
    @AppStorage("observeOnly") var observeOnly = false
    @AppStorage("autoReady") var autoReady = false
    @AppStorage("goalSharing") var goalSharing = false
    @AppStorage("visualAdvice") var visualAdvice = false
    @AppStorage("planner") var planner = false
    @AppStorage("context") var context = false
    @AppStorage("model") var model = ""
    @AppStorage("instructions") var instructions = ""
    @FocusState private var focused: Bool
    private let violet = Color(red: 0.38, green: 0.28, blue: 0.86)

    var body: some View {
        VStack(alignment: .leading, spacing: 13) {
            HStack(spacing: 9) {
                Image(nsImage: NSApp.applicationIconImage).resizable()
                    .frame(width: 28, height: 28).clipShape(RoundedRectangle(cornerRadius: 7))
                    .accessibilityHidden(true)
                Text("VYOM").font(.headline)
                if controller.listening {
                    Label("Screen + mic live", systemImage: "record.circle.fill").foregroundStyle(.red)
                }
                Spacer()
                if controller.busy { ProgressView().controlSize(.small) }
                Text(controller.elapsed).monospacedDigit().foregroundStyle(.secondary)
                Button { controller.stop(); controller.settings.toggle() } label: {
                    Image(systemName: controller.settings ? "chevron.left" : "slider.horizontal.3")
                }.help("Preferences").accessibilityLabel("Preferences")
            }
            if controller.settings {
                preferences
            } else {
                HStack(spacing: 8) {
                    TextField("Type a request or goal …", text: $controller.input)
                        .textFieldStyle(.plain).focused($focused).onSubmit { controller.submit() }
                    Button { controller.toggleVoice() } label: {
                        Image(systemName: controller.listening ? "waveform" : "mic")
                            .foregroundStyle(controller.listening ? Color.red : Color.primary)
                    }.help("Start or end voice and live screen capture").accessibilityLabel("Toggle voice")
                    Button { controller.submit() } label: { Image(systemName: "arrow.up") }
                        .buttonStyle(.borderedProminent).tint(violet).disabled(controller.input.isEmpty)
                        .accessibilityLabel("Run request")
                }.padding(10).background(.background, in: RoundedRectangle(cornerRadius: 12))
                if controller.listening {
                    Text(controller.transcript.isEmpty ? "Listening…" : controller.transcript)
                        .foregroundStyle(.secondary).lineLimit(2)
                    if visualAdvice {
                        Text("Live screen + speech transcript → local model").font(.caption).foregroundStyle(.red)
                        if !controller.advice.isEmpty {
                            Text("Model estimate · " + controller.advice).font(.callout).lineLimit(5)
                        }
                    }
                    if !observeOnly {
                        Button(controller.armedApp.map { "Cancel live scroll · " + $0 } ?? "Allow one spoken scroll · 15s") {
                            controller.toggleScroll()
                        }.help("Point inside the active app, then say scroll up or scroll down")
                    }
                }
                Text(controller.status).font(.callout).fixedSize(horizontal: false, vertical: true)
                if let request = controller.workflow?.request ?? controller.pending?.text {
                    ScrollView { Text((controller.goal.map { "Goal · \($0.request)\n" } ?? "") + request).font(.body.monospaced()).textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading) }
                        .frame(height: 72).padding(8).background(.background, in: RoundedRectangle(cornerRadius: 8))
                    if controller.workflow != nil {
                        Toggle("Require a saved file change · choose on approval", isOn: $controller.checkFile)
                    }
                    HStack {
                        Button("Discard") { controller.cancelAction() }
                        Spacer()
                        Button(controller.workflow == nil ? "Allow once" : "Run workflow") { controller.approve() }.buttonStyle(.borderedProminent).tint(violet)
                    }
                }
                Divider()
                HStack {
                    Button(controller.paused ? "Resume" : "Pause") {
                        if controller.paused { controller.run("resume") } else { controller.pause() }
                    }
                    if controller.listening && controller.busy {
                        Button("Cancel action") { controller.cancelAction() }
                    }
                    Button("Stop", role: .destructive) { controller.stop() }
                    Spacer()
                    Text("Esc twice to stop").font(.caption).foregroundStyle(.secondary)
                }
            }
        }.padding(18).frame(width: 440).background(.regularMaterial)
        .onAppear { focused = true }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didBecomeKeyNotification)) { _ in
            if !controller.settings { focused = true }
        }
    }

    @ViewBuilder private var preferences: some View {
        Group {
            Toggle("Observe only · never send input", isOn: $observeOnly)
            Toggle("Ready for new requests after takeover", isOn: $autoReady)
            Toggle("Keep focus in VYOM after an action", isOn: $keepFocus)
            Picker("Pointer speed", selection: $speed) {
                Text("Slow").tag(1); Text("Normal").tag(0); Text("Fast").tag(2)
            }.pickerStyle(.segmented)
            Toggle("Faster OCR and typing, shorter model responses", isOn: $fast)
            Divider()
            Toggle("Use local Ollama for unmatched instructions", isOn: $planner)
            Toggle("Continuously share screen and voice transcript with local Ollama", isOn: $visualAdvice)
            Toggle("Share screen and app names with local Ollama for goal requests", isOn: $goalSharing)
            if planner || visualAdvice || goalSharing {
                TextField("Installed local model name", text: $model)
            }
            if planner {
                Toggle("Share visible screen text with local Ollama", isOn: $context)
                TextField("Custom planner instructions", text: $instructions, axis: .vertical).lineLimit(2...4)
                Text("Use a trusted local model. Screen text can include private data.").font(.caption)
            }
            Text("Commands: highlight, circle, arrow to, point to, click, type, focus, scroll, annotate, draw, clear, again. Control-Space shows VYOM.").font(.caption).foregroundStyle(.secondary)
            HStack {
                Button("Reset memory") { controller.reset() }
                Button("Accessibility…") {
                    AXIsProcessTrustedWithOptions(["AXTrustedCheckOptionPrompt": true] as CFDictionary)
                }
                Spacer()
                Button("Done") { controller.settings = false }
            }
        }
    }
}

@MainActor final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let controller = Controller()
    var panel: Panel!
    var item: NSStatusItem!
    func applicationDidFinishLaunching(_ notification: Notification) {
        UserDefaults.standard.register(defaults: ["keepFocus": true])
        NSApp.setActivationPolicy(.accessory)
        panel = Panel(contentRect: NSRect(x: 0,y: 0,width: 440,height: 260),
                      styleMask: [.titled,.closable,.nonactivatingPanel,.fullSizeContentView],
                      backing: .buffered, defer: false)
        panel.title = "VYOM"; panel.titleVisibility = .hidden
        panel.titlebarAppearsTransparent = true; panel.isMovableByWindowBackground = true
        panel.hidesOnDeactivate = false; panel.isReleasedWhenClosed = false
        panel.collectionBehavior = [.canJoinAllSpaces,.fullScreenAuxiliary]
        panel.level = .floating; panel.delegate = self
        panel.standardWindowButton(.closeButton)?.isHidden = true
        let host = NSHostingView(rootView: Workspace(controller: controller))
        host.sizingOptions = [.preferredContentSize,.intrinsicContentSize,.minSize]
        panel.contentView = host
        panel.setContentSize(host.fittingSize)
        panel.center()
        controller.panel = panel
        let smokeTest = CommandLine.arguments.contains("--smoke-test")
        if !smokeTest { controller.install() }
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let icon = NSApp.applicationIconImage.copy() as? NSImage {
            icon.size = NSSize(width: 18, height: 18)
            item.button?.image = icon
            item.button?.toolTip = "VYOM"
        } else { item.button?.title = "VYOM" }
        let menu = NSMenu()
        for (name,selector) in [("Show VYOM",#selector(showPanel)),("Stop",#selector(halt)),("Quit VYOM",#selector(quit))] {
            let entry = menu.addItem(withTitle: name,action: selector,keyEquivalent: "")
            entry.target = self
        }
        item.menu = menu
        showPanel()
        if smokeTest {
            Task { @MainActor in
                guard let iconURL = Bundle.main.url(forResource: "VYOM", withExtension: "icns"),
                      NSImage(contentsOf: iconURL) != nil, item.button?.image != nil else { fatalError("Missing app icon") }
                controller.run("annotate VYOM test")
                await controller.waitForAction()
                guard panel.isVisible, controller.status == "Annotation shown",
                      NSApp.windows.contains(where: { $0.isVisible && $0.ignoresMouseEvents && $0.level == .statusBar })
                else { fatalError("Panel or overlay failed to appear") }
                controller.stop()
                guard controller.pending == nil, !controller.listening,
                      !NSApp.windows.contains(where: { $0.isVisible && $0.ignoresMouseEvents && $0.level == .statusBar })
                else { fatalError("Stop did not clear the overlay") }
                print("VYOM panel, annotation and stop passed")
                // Use a synthetic image to exercise Vision without capturing the runner's desktop.
                let size = NSSize(width: 800, height: 240)
                let fixture = NSImage(size: size)
                fixture.lockFocus()
                NSColor.white.setFill()
                NSBezierPath(rect: NSRect(origin: .zero, size: size)).fill()
                ("Settings" as NSString).draw(at: NSPoint(x: 80, y: 84), withAttributes: [
                    .font: NSFont.systemFont(ofSize: 54, weight: .medium), .foregroundColor: NSColor.black
                ])
                fixture.unlockFocus()
                guard let image = fixture.cgImage(forProposedRect: nil, context: nil, hints: nil) else { fatalError("No fixture") }
                let frame = Frame(image: image, display: CGMainDisplayID(), size: size, revision: nil)
                guard let index = try? Screen.recognize(frame, fast: false),
                      let hit = index.resolve("Settings", exactOnly: true),
                      hit.bounds.contains(CGPoint(x: 155, y: 121)) else { fatalError("Target recognition failed") }
                print("Vision recognized Settings at the expected screen position")
                let screen = Screen()
                let changed = Frame(image: image, display: frame.display, size: CGSize(width: 400, height: 120), revision: nil)
                guard let key = FrameKey.prepare(frame, fast: false)?.key, key != FrameKey.prepare(changed, fast: false)?.key,
                      key != FrameKey.prepare(frame, fast: true)?.key else { fatalError("Invalid frame identity") }
                var samples = [[UInt64](), [UInt64]()]
                for i in 0..<22 {
                    for path in [i % 2, 1 - i % 2] {
                        let start = DispatchTime.now().uptimeNanoseconds
                        let result = path == 0 ? (try? Screen.recognize(frame, fast: false)) : (try? screen.indexed(frame, fast: false))
                        guard let repeated = result?.resolve("Settings", exactOnly: true), repeated.bounds.contains(CGPoint(x: 155, y: 121)) else { fatalError("Repeat mismatch") }
                        if i >= 2 { samples[path].append(DispatchTime.now().uptimeNanoseconds - start) }
                    }
                }
                for path in 0...1 {
                    let times = samples[path].sorted()
                    print("Vision path \(path) median \(times[9]) ns, p95 \(times[18]) ns")
                }
                await checkAnnotations(frame: frame, bounds: hit.bounds)
                fixture.lockFocus()
                NSColor.white.setFill()
                NSBezierPath(rect: NSRect(origin: .zero, size: size)).fill()
                fixture.unlockFocus()
                guard let blank = fixture.cgImage(forProposedRect: nil, context: nil, hints: nil) else { fatalError() }
                let empty = Frame(image: blank, display: frame.display, size: size, revision: nil)
                guard let updated = try? screen.indexed(empty, fast: false), updated.labels.isEmpty else {
                    fatalError("Stale target survived screen change")
                }
                print("Changed image invalidated Settings")
                guard screen.retainsRecentIndex else { fatalError("No index stored") }
                try? await Task.sleep(nanoseconds: 3_500_000_000)
                guard !screen.retainsRecentIndex else { fatalError("Index retained after idle timeout") }
                print("Idle index released")
                NSApp.terminate(nil)
            }
        }
    }
    @objc func showPanel() { panel.makeKeyAndOrderFront(nil) }
    @objc func halt() { controller.stop() }
    @objc func quit() { controller.stop(); NSApp.terminate(nil) }
    func windowWillClose(_ notification: Notification) { controller.stop() }
    func applicationWillTerminate(_ notification: Notification) { controller.stop() }
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    let delegate = AppDelegate()
    app.delegate = delegate
    withExtendedLifetime(delegate) { app.run() }
}
