import AppKit
import ApplicationServices
import VyomCore

@MainActor enum Input {
    static let marker: Int64 = 0x56594f4d
    static func send(_ event: CGEvent?) throws {
        guard let event, AXIsProcessTrusted() else { throw Issue.changed }
        event.setIntegerValueField(.eventSourceUserData, value: marker)
        event.post(tap: .cghidEventTap)
    }
    static func focusField(_ pid: pid_t) -> AXUIElement? {
        let app = AXUIElementCreateApplication(pid)
        var field: CFTypeRef?
        guard AXUIElementCopyAttributeValue(app, kAXFocusedUIElementAttribute as CFString, &field) == .success,
              let field, CFGetTypeID(field) == AXUIElementGetTypeID() else { return nil }
        let element = field as! AXUIElement
        var role: CFTypeRef?
        guard AXUIElementCopyAttributeValue(element, kAXRoleAttribute as CFString, &role) == .success,
              ["AXTextField", "AXTextArea", "AXComboBox"].contains(role as? String ?? "") else { return nil }
        var subrole: CFTypeRef?
        AXUIElementCopyAttributeValue(element, kAXSubroleAttribute as CFString, &subrole)
        guard subrole as? String != "AXSecureTextField" else { return nil }
        return element
    }
    static func owns(_ point: CGPoint, pid: pid_t) -> Bool {
        var element: AXUIElement?
        var actual: pid_t = 0
        guard AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(point.x), Float(point.y), &element) == .success,
              let element, AXUIElementGetPid(element, &actual) == .success else { return false }
        return actual == pid
    }
    static func move(to target: CGPoint, duration: Double, validate: @MainActor () throws -> Void) async throws {
        guard let start = CGEvent(source: nil)?.location else { throw Issue.changed }
        let steps = max(1, Int(duration * 60))
        for i in 1...steps {
            try validate()
            let t = CGFloat(i) / CGFloat(steps)
            let point = CGPoint(x: start.x + (target.x - start.x) * t, y: start.y + (target.y - start.y) * t)
            try send(CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: point, mouseButton: .left))
            if i < steps { try await Task.sleep(nanoseconds: 16_000_000) }
        }
    }
    static func click(at point: CGPoint) throws {
        for kind: CGEventType in [.leftMouseDown, .leftMouseUp] {
            try send(CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: point, mouseButton: .left))
        }
    }
    static func write(_ text: String, fast: Bool, validate: @MainActor () throws -> Void) async throws {
        guard text.allSatisfy({ String($0).utf16.count <= 20 }) else { throw Issue.changed }
        for (offset, character) in text.enumerated() {
            if offset > 0 { try await Task.sleep(nanoseconds: fast ? 2_000_000 : 7_000_000) }
            try validate()
            let units = Array(String(character).utf16)
            for pressed in [true, false] {
                guard let event = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: pressed) else { throw Issue.changed }
                event.flags = []
                units.withUnsafeBufferPointer { ptr in
                    event.keyboardSetUnicodeString(stringLength: units.count, unicodeString: ptr.baseAddress!)
                }
                try send(event)
            }
        }
    }
    static func scrollWindow(_ n: Int, pid: pid_t, validate: @MainActor () throws -> Void) async throws {
        try validate()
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
        guard owns(point,pid: pid) else { throw Issue.changed }
        try await move(to: point,duration: 0.1,validate: validate)
        try validate()
        guard owns(point, pid: pid) else { throw Issue.changed }
        try scroll(n)
    }
    static func scroll(_ amount: Int) throws {
        try send(CGEvent(scrollWheelEvent2Source: nil, units: .line, wheelCount: 1, wheel1: Int32(amount), wheel2: 0, wheel3: 0))
    }
}

@MainActor final class Overlay {
    private var window: NSWindow?
    private var clearJob: Task<Void, Never>?

    enum Style { case box, circle, arrow }
    final class Ink: NSView {
        var style: Style = .box
        var rect: CGRect?
        var line: (CGPoint, CGPoint)?
        var note: String?
        override func draw(_ dirtyRect: NSRect) {
            let violet = NSColor(calibratedRed: 0.42, green: 0.29, blue: 0.98, alpha: 1)
            violet.setStroke()
            if let box = rect {
                if style == .arrow {
                    let direction: CGFloat = box.midX > bounds.midX ? -1 : 1
                    let tip = CGPoint(x: direction > 0 ? box.maxX + 5 : box.minX - 5, y: box.midY)
                    let arrow = NSBezierPath()
                    arrow.move(to: CGPoint(x: tip.x + direction * 72, y: tip.y))
                    arrow.line(to: tip)
                    for dy: CGFloat in [-10, 10] {
                        arrow.move(to: tip)
                        arrow.line(to: CGPoint(x: tip.x + direction * 14, y: tip.y + dy))
                    }
                    arrow.lineWidth = 5
                    arrow.lineCapStyle = .round
                    arrow.stroke()
                    return
                }
                let path = style == .circle
                    ? NSBezierPath(ovalIn: box.insetBy(dx: -12, dy: -9))
                    : NSBezierPath(roundedRect: box.insetBy(dx: -6, dy: -4), xRadius: 7, yRadius: 7)
                path.lineWidth = 3
                violet.withAlphaComponent(0.14).setFill()
                path.fill()
                path.stroke()
            }
            if let line {
                let path = NSBezierPath()
                path.move(to: line.0); path.line(to: line.1)
                path.lineWidth = 5; path.lineCapStyle = .round; path.stroke()
            }
            if let note {
                let box = NSRect(x: 32, y: bounds.height - 160, width: min(560,bounds.width - 64), height: 96)
                NSColor.black.withAlphaComponent(0.88).setFill()
                NSBezierPath(roundedRect: box, xRadius: 16, yRadius: 16).fill()
                ("VYOM   " + note).draw(in: box.insetBy(dx: 18, dy: 14), withAttributes: [.font: NSFont.systemFont(ofSize: 17, weight: .medium), .foregroundColor: NSColor.white])
            }
        }
    }

    func show(rect: CGRect? = nil, style: Style = .box, line: (CGPoint,CGPoint)? = nil, note: String? = nil) {
        clear()
        guard let screen = NSScreen.screens.first else { return }
        let w = NSWindow(contentRect: screen.frame, styleMask: .borderless, backing: .buffered, defer: false)
        w.backgroundColor = .clear; w.isOpaque = false; w.ignoresMouseEvents = true
        w.level = .statusBar; w.hasShadow = false
        w.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
        let ink = Ink(frame: CGRect(origin: .zero, size: screen.frame.size))
        ink.style = style
        let h = screen.frame.height
        if var box = rect { box.origin.y = h - box.maxY; ink.rect = box }
        if let (a,b) = line { ink.line = (CGPoint(x: a.x,y: h-a.y),CGPoint(x: b.x,y: h-b.y)) }
        ink.note = note
        w.contentView = ink; w.orderFrontRegardless(); window = w
        clearJob = Task { [weak self] in
            do { try await Task.sleep(nanoseconds: 8_000_000_000) } catch { return }
            self?.clear()
        }
    }
    func clear() { clearJob?.cancel(); clearJob = nil; window?.orderOut(nil); window = nil }
}
