import AppKit
import VyomCore

// Time the real submit, match and overlay path with deterministic image input.
// No permissions or event injection. The overlay is displayed on a CI desktop.
@MainActor func checkAnnotations(frame: Frame, bounds: CGRect) async {
    let screen = Screen()
    let full = Controller { try Screen.recognize(frame, fast: false) }
    let cached = Controller { try screen.indexed(frame, fast: false) }
    var samples = [[UInt64](), [UInt64]()]
    let verbs = ["highlight", "circle", "arrow to"]
    let styles: [Overlay.Style] = [.box, .circle, .arrow]
    for trial in 0..<33 {
        let kind = trial % verbs.count
        for path in [trial % 2, 1 - trial % 2] {
            let controller = path == 0 ? full : cached
            controller.input = verbs[kind] + " Settings"
            let start = DispatchTime.now().uptimeNanoseconds
            controller.submit()
            await controller.waitForAction()
            guard controller.status == "Annotation shown",
                  let window = NSApp.windows.first(where: { $0.isVisible && $0.contentView is Overlay.Ink }),
                  let ink = window.contentView as? Overlay.Ink,
                  ink.style == styles[kind], let rect = ink.rect,
                  abs(rect.midX - bounds.midX) < 1, abs(ink.bounds.height - rect.midY - bounds.midY) < 1 else {
                fatalError("Expected annotation missing or misplaced")
            }
            window.display()
            if trial >= 3 { samples[path].append(DispatchTime.now().uptimeNanoseconds - start) }
            controller.cancelAction()
        }
    }
    for path in 0...1 {
        let times = samples[path].sorted()
        print("Annotation path \(path) median \(times[14]) ns, p95 \(times[28]) ns")
    }
    cached.input = "circle Settings"
    cached.submit()
    cached.cancelAction()
    await Task.yield()
    guard !cached.busy, cached.pending == nil, cached.status == "Action cancelled",
          !NSApp.windows.contains(where: { $0.isVisible && $0.contentView is Overlay.Ink })
    else { fatalError("Cancelled action survived") }
}
