import Foundation

public enum WorkflowStep: Equatable {
    case focus(String), click(String), verify(String), seek(String)

    public static func parse(_ text: String) -> [WorkflowStep]? {
        guard text.utf16.count <= 1500, text.rangeOfCharacter(from: .controlCharacters) == nil else { return nil }
        var steps: [WorkflowStep] = []
        for part in text.components(separatedBy: " | ") {
            let fields = part.split(separator: " ", maxSplits: 1)
            guard fields.count == 2, steps.count < 12 else { return nil }
            let value = fields[1].trimmingCharacters(in: .whitespaces)
            guard !value.isEmpty else { return nil }
            switch fields[0].lowercased() {
            case "focus": steps.append(.focus(value))
            case "click": steps.append(.click(value))
            case "seek": steps.append(.seek(value))
            case "verify": steps.append(.verify(value))
            default: return nil
            }
        }
        guard case .focus? = steps.first else { return nil }
        for (i, step) in steps.enumerated() {
            if case .click = step {
                guard i + 1 < steps.count, case .verify = steps[i+1] else { return nil }
            }
        }
        return steps
    }
}
