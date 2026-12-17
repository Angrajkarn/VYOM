import CoreGraphics
import Foundation
import VyomCore

let labels = (0..<100).map { Label("Item \($0)", CGRect(x: $0, y: 0, width: 1, height: 1)) }
var samples: [UInt64] = []
for i in 0..<10100 {
    let n = i % labels.count
    let input = "click Item \(n)"
    let start = DispatchTime.now().uptimeNanoseconds
    guard case .click(let name)? = Command.parse(input),
          let result = Label.resolve(name, in: labels), result == labels[n] else { fatalError("Incorrect target") }
    let elapsed = DispatchTime.now().uptimeNanoseconds - start
    if i >= 100 { samples.append(elapsed) }
}
samples.sort()
print("Compiled command + cached 100-label lookup, 100 warmups, \(samples.count) verified")
print("Median \(samples[4999]) ns, p95 \(samples[9499]) ns. No OCR, inference, app input or rendering included.")
