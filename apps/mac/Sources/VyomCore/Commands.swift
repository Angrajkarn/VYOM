import CoreGraphics
import Foundation

public enum Command: Equatable {
    case circle(String), arrow(String)
    case point(String), click(String), highlight(String), write(String), note(String), focus(String)
    case scroll(Int), line(Int, Int, Int, Int), clear, pause, resume, stop, reset, repeatLast

    public var needsReview: Bool {
        switch self {
        case .click, .write, .focus, .scroll, .point: return true
        default: return false
        }
    }

    public static func parse(_ raw: String) -> Command? {
        // Printable ASCII is already one UTF-16 unit per byte. Leave all
        // normalization, uncommon syntax and Unicode to the general parser.
        let bytes = raw.utf8
        if bytes.count <= 1500, bytes.last != 32,
           let space = bytes.firstIndex(of: 32), space != bytes.startIndex,
           bytes.allSatisfy({ (32...126).contains($0) }) {
            let start = bytes.index(after: space)
            if bytes[start] != 32 {
                let verb = String(raw[..<space]).lowercased()
                let argument = String(raw[start...])
                switch verb {
                case "click":
                    if !argument.lowercased().hasPrefix("on ") { return .click(argument) }
                case "highlight", "find": return .highlight(argument)
                case "type": return .write(argument)
                case "focus": return .focus(argument)
                case "annotate": return .note(argument)
                default: break
                }
            }
        }
        return parseGeneral(raw)
    }

    public static func parseGeneral(_ raw: String) -> Command? {
        let text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, text.utf16.count <= 1500,
              text.rangeOfCharacter(from: .controlCharacters) == nil else { return nil }
        let lower = text.lowercased()
        switch lower {
        case "stop", "cancel", "stop now": return .stop
        case "pause", "wait": return .pause
        case "resume", "continue": return .resume
        case "clear", "clear screen", "clear annotations": return .clear
        case "reset memory", "forget session": return .reset
        case "again", "repeat": return .repeatLast
        default: break
        }
        let fields = lower.split(separator: " ")
        if fields.first == "scroll" {
            guard (2...3).contains(fields.count), ["up", "down"].contains(fields[1]) else { return nil }
            let n = fields.count == 3 ? Int(fields[2]) : 6
            guard let n, (1...40).contains(n) else { return nil }
            return .scroll(fields[1] == "up" ? n : -n)
        }
        if lower.hasPrefix("draw ") {
            let parts = fields.dropFirst().filter { !["line", "from", "to"].contains($0) }
            let xy = parts.compactMap { Int($0) }
            guard parts.count == 4, xy.count == 4, xy.allSatisfy({ (0...16384).contains($0) }) else { return nil }
            return .line(xy[0], xy[1], xy[2], xy[3])
        }
        let verbs: [(String, (String) -> Command)] = [
            ("circle ", Command.circle), ("arrow to ", Command.arrow),
            ("point to ", Command.point), ("move to ", Command.point),
            ("click on ", Command.click), ("click ", Command.click),
            ("highlight ", Command.highlight), ("find ", Command.highlight),
            ("annotate ", Command.note), ("show text ", Command.note),
            ("type ", Command.write), ("switch to ", Command.focus), ("focus ", Command.focus)
        ]
        for (prefix, build) in verbs where lower.hasPrefix(prefix) {
            let argument = String(text.dropFirst(prefix.count)).trimmingCharacters(in: .whitespaces)
            if !argument.isEmpty { return build(argument) }
        }
        return nil
    }
}

public struct Label: Equatable {
    public static func == (a: Label, b: Label) -> Bool {
        a.text == b.text && a.bounds.equalTo(b.bounds)
    }
    public let text: String
    public let bounds: CGRect
    public init(_ text: String, _ bounds: CGRect) { self.text = text; self.bounds = bounds }

    public static func resolve(_ phrase: String, in labels: [Label]) -> Label? {
        let search = phrase.lowercased()
        let exact = labels.filter { $0.text.lowercased() == search }
        if !exact.isEmpty { return exact.count == 1 ? exact[0] : nil }
        let partial = labels.filter { $0.text.lowercased().contains(search) }
        return partial.count == 1 ? partial[0] : nil
    }
}

// Invalidate every outstanding callback on steering, takeover or Stop.
public struct Session {
    public private(set) var generation = 0
    public private(set) var paused = false
    public private(set) var last: String?
    private var escapeAt: TimeInterval?
    public init() {}
    @discardableResult public mutating func interrupt(paused: Bool = false) -> Int {
        generation += 1
        self.paused = paused
        return generation
    }
    public func accepts(_ token: Int) -> Bool { !paused && token == generation }
    public mutating func remember(_ command: String) { last = command }
    public mutating func forget() { last = nil; interrupt() }
    public mutating func escape(at now: TimeInterval) -> Bool {
        if let first = escapeAt, now >= first, now - first <= 1 {
            escapeAt = nil
            return true
        }
        escapeAt = now
        return false
    }
}

// Index repeated requests against the same captured screen. Ambiguity fails closed.
public struct LabelIndex {
    public let labels: [Label]
    private let byName: [String: [Label]]

    public init(_ labels: [Label]) {
        self.labels = labels
        byName = Dictionary(grouping: labels, by: { $0.text.lowercased() })
    }
    public func resolve(_ phrase: String, exactOnly: Bool = false) -> Label? {
        let key = phrase.lowercased()
        guard !key.isEmpty else { return nil }
        if let exact = byName[key] { return exact.count == 1 ? exact.first : nil }
        if exactOnly { return nil }
        var candidate: Label?
        for (name, matches) in byName where name.contains(key) {
            guard candidate == nil, matches.count == 1 else { return nil }
            candidate = matches.first
        }
        return candidate
    }
}

// A one-shot opt-in is bound to a process and expires on a monotonic clock.
public struct ScrollPermit {
    private let pid: Int32
    private let expiry: TimeInterval
    public init(pid: Int32, now: TimeInterval) { self.pid = pid; expiry = now + 15 }

    public func direction(for text: String, front: Int32, now: TimeInterval) -> Int? {
        guard front == pid, now < expiry else { return nil }
        switch text.lowercased() {
        case "scroll down": return -6
        case "scroll up": return 6
        default: return nil
        }
    }
}
