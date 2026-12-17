import CoreGraphics
import Foundation
import VyomCore

let labels = (0..<100).map { Label("Item \($0)", CGRect(x: $0, y: 0, width: 1, height: 1)) }
let index = LabelIndex(labels)
var samples = [[UInt64](), [UInt64]()]
for i in 0..<10100 {
    let n = i % labels.count
    let input = "click Item \(n)"
    for method in (i.isMultiple(of: 2) ? [0, 1] : [1, 0]) {
        let start = DispatchTime.now().uptimeNanoseconds
        guard case .click(let name)? = Command.parse(input) else { fatalError("Parse failure") }
        let hit = method == 0 ? Label.resolve(name, in: labels) : index.resolve(name, exactOnly: true)
        guard hit == labels[n] else { fatalError("Incorrect target") }
        let elapsed = DispatchTime.now().uptimeNanoseconds - start
        if i >= 100 { samples[method].append(elapsed) }
    }
}
print("Repeated commands on an unchanged 100-label screen, 100 warmups, 10000 verified per path")
for method in 0...1 {
    let sorted = samples[method].sorted()
    let name = method == 0 ? "Linear" : "Indexed"
    print("\(name) median \(sorted[4999]) ns, p95 \(sorted[9499]) ns")
}
print("Excludes index construction, OCR, inference, app input and rendering.")
