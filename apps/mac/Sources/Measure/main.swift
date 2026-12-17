import CoreGraphics
import Foundation
import VyomCore

let labels = (0..<100).map { Label("Item \($0)", CGRect(x: $0, y: 0, width: 1, height: 1)) }
let index = LabelIndex(labels)
let names = ["Linear", "Indexed", "Fast indexed"]
var samples = names.map { _ in [UInt64]() }
for i in 0..<10100 {
    let n = i % labels.count
    let input = "click Item \(n)"
    for offset in names.indices {
        let method = (i + offset) % names.count
        let start = DispatchTime.now().uptimeNanoseconds
        guard case .click(let name)? = (method == 2 ? Command.parse(input) : Command.parseGeneral(input)) else { fatalError("Parse failure") }
        let hit = method == 0 ? Label.resolve(name, in: labels) : index.resolve(name, exactOnly: true)
        guard hit == labels[n] else { fatalError("Incorrect target") }
        let elapsed = DispatchTime.now().uptimeNanoseconds - start
        if i >= 100 { samples[method].append(elapsed) }
    }
}
print("Repeated commands on an unchanged 100-label screen, 100 warmups, 10000 verified per path")
for method in names.indices {
    let sorted = samples[method].sorted()
    let name = names[method]
    print("\(name) median \(sorted[4999]) ns, p95 \(sorted[9499]) ns")
}
print("Excludes index construction, OCR, inference, app input and rendering.")
