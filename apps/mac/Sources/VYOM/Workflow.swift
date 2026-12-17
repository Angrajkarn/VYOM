import AppKit
import ApplicationServices
import VyomCore

@MainActor struct Workflow {
    let request: String
    let steps: [WorkflowStep]
    let targets: [NSRunningApplication]
    let created = ProcessInfo.processInfo.systemUptime

    init(_ request: String) throws {
        guard let steps = WorkflowStep.parse(request) else { throw Issue.workflow }
        self.steps = steps
        self.request = request
        var apps: [NSRunningApplication] = []
        for step in steps {
            if case .focus(let name) = step {
                let matches = NSWorkspace.shared.runningApplications.filter {
                    $0.activationPolicy == .regular && $0.localizedName?.lowercased() == name.lowercased()
                }
                guard matches.count == 1 else { throw Issue.changed }
                apps.append(matches[0])
            } else {
                guard let app = apps.last else { throw Issue.workflow }
                apps.append(app)
            }
        }
        targets = apps
    }

    func run(screen: Screen, progress: (String) -> Void) async throws {
        let deadline = ProcessInfo.processInfo.systemUptime + 60
        for (i, step) in steps.enumerated() {
            let app = targets[i]
            let pid = app.processIdentifier
            @MainActor func check(_ foreground: Bool = true) throws {
                try Task.checkCancellation()
                guard !app.isTerminated, AXIsProcessTrusted(), ProcessInfo.processInfo.systemUptime < deadline,
                      !UserDefaults.standard.bool(forKey: "observeOnly"),
                      !foreground || NSWorkspace.shared.frontmostApplication?.processIdentifier == pid else { throw Issue.changed }
            }
            try check(false)
            progress("Step \(i+1) of \(steps.count) · \(app.localizedName ?? "Application")")
            switch step {
            case .focus:
                guard app.activate(options: []) else { throw Issue.changed }
                for _ in 0..<50 {
                    if NSWorkspace.shared.frontmostApplication?.processIdentifier == pid { break }
                    try await Task.sleep(nanoseconds: 20_000_000)
                }
                try check()
            case .seek(let name):
                var located = false
                for attempt in 0...4 {
                    try check()
                    let index = try await screen.labels(fast: false, fresh: true)
                    try check()
                    if index.labels.contains(where: { $0.text.lowercased() == name.lowercased() }) {
                        guard let label = index.resolve(name, exactOnly: true),
                              Input.owns(CGPoint(x: label.bounds.midX, y: label.bounds.midY), pid: pid)
                        else { throw Issue.changed }
                        located = true
                        break
                    }
                    if attempt == 4 { break }
                    try await Input.scrollWindow(-6, pid: pid) { try check() }
                    try await Task.sleep(nanoseconds: 250_000_000)
                }
                guard located else { throw Issue.unverified }
            case .verify(let name):
                var consecutive = 0
                for _ in 0..<6 {
                    try check()
                    let labels = try await screen.labels(fast: false, fresh: true)
                    try check()
                    if let label = labels.resolve(name, exactOnly: true),
                       Input.owns(CGPoint(x: label.bounds.midX, y: label.bounds.midY), pid: pid) {
                        consecutive += 1
                        if consecutive == 2 { break }
                    } else { consecutive = 0 }
                    try await Task.sleep(nanoseconds: 150_000_000)
                }
                guard consecutive == 2 else { throw Issue.unverified }
            case .click(let name):
                try check()
                let labels = try await screen.labels(fast: false, fresh: true)
                try check()
                guard case .verify(let expected) = steps[i+1],
                      !labels.labels.contains(where: { $0.text.lowercased() == expected.lowercased() }),
                      let label = labels.resolve(name, exactOnly: true) else { throw Issue.changed }
                let point = CGPoint(x: label.bounds.midX, y: label.bounds.midY)
                guard Input.owns(point, pid: pid) else { throw Issue.changed }
                try await Input.move(to: point, duration: 0.15) { try check() }
                let fresh = try await screen.labels(fast: false, fresh: true)
                try check()
                guard fresh.resolve(name, exactOnly: true)?.bounds.contains(point) == true,
                      !fresh.labels.contains(where: { $0.text.lowercased() == expected.lowercased() }),
                      Input.owns(point, pid: pid) else { throw Issue.changed }
                try Input.click(at: point)
            }
        }
    }
}
