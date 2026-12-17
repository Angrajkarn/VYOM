import Foundation

public struct Goal {
    public let request: String
    public let model: String
    public let workflow: String
    public let app: String
    public let expected: String
    public let attempt: Int
    private let clicks: Set<String>

    public init?(json: String, request: String, model: String, prior: Goal? = nil) {
        guard let data = try? JSONDecoder().decode([String: String].self, from: Data(json.utf8)),
              data.count == 1, let workflow = data["workflow"],
              let steps = WorkflowStep.parse(workflow),
              case .verify(let expected)? = steps.last else { return nil }
        var target = ""
        var clicks = Set<String>()
        for step in steps {
            switch step {
            case .focus(let name): target = name
            case .click(let name): clicks.insert(name.lowercased())
            default: break
            }
        }
        if let prior {
            guard prior.attempt == 1, prior.app == target, prior.expected == expected,
                  prior.workflow != workflow, prior.clicks.isDisjoint(with: clicks) else { return nil }
        }
        self.request = request
        self.model = model
        self.workflow = workflow
        self.app = target
        self.expected = expected
        self.clicks = clicks
        attempt = prior == nil ? 1 : 2
    }
}
