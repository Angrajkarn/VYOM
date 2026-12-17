import Foundation

public struct Assessment: Codable {
    public enum Verdict: String, Codable { case met, unmet, unknown }
    public let verdict: Verdict
    public let evidence: String
    public let suggestion: String

    // An assessment is display text only. Never convert model output into
    // an approval, an action or a workflow verification result.
    public static func describe(_ json: String) -> String {
        guard let value = try? JSONDecoder().decode(Assessment.self, from: Data(json.utf8)),
              !value.evidence.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            return "Unknown · no usable visual evidence"
        }
        return "\(value.verdict.rawValue.uppercased()) · \(value.evidence.prefix(240))\n\(value.suggestion.prefix(200))"
    }
}
