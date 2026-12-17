import CoreGraphics
import CryptoKit
import Foundation

// Never retain a screenshot for the repeat check. Restrict reuse to raw
// 8-bit RGB captures with a named color space and no custom decode table.
struct FrameKey: Equatable {
    let display: CGDirectDisplayID
    let size: CGSize
    let width, height, stride: Int
    let format: UInt32
    let color: String
    let fast: Bool
    let digest: SHA256.Digest

    init?(_ frame: Frame, fast: Bool) {
        let image = frame.image
        guard image.bitsPerComponent == 8, image.bitsPerPixel == 32,
              image.decode == nil, image.colorSpace?.model == .rgb,
              let name = image.colorSpace?.name, let data = image.dataProvider?.data,
              CFDataGetLength(data) == image.bytesPerRow * image.height,
              let base = CFDataGetBytePtr(data) else { return nil }
        display = frame.display
        size = frame.size
        width = image.width
        height = image.height
        stride = image.bytesPerRow
        format = image.bitmapInfo.rawValue
        color = name as String
        self.fast = fast
        var hash = SHA256()
        hash.update(bufferPointer: UnsafeRawBufferPointer(start: base, count: CFDataGetLength(data)))
        digest = hash.finalize()
    }
}
