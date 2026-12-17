import CoreGraphics
import CryptoKit
import Foundation

// Render into a known color space and byte layout. Vision must receive the
// same normalized pixels as the digest, even for unnamed display profiles.
struct FrameKey: Equatable {
    let display: CGDirectDisplayID
    let size: CGSize
    let width, height: Int
    let fast: Bool
    let digest: SHA256.Digest

    static func prepare(_ frame: Frame, fast: Bool) -> (key: FrameKey, normalized: Frame)? {
        let width = frame.image.width, height = frame.image.height
        let stride = width * 4
        guard let rgb = CGColorSpace(name: CGColorSpace.sRGB),
              let context = CGContext(data: nil, width: width, height: height,
                                      bitsPerComponent: 8, bytesPerRow: stride, space: rgb,
                                      bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
              let bytes = context.data else { return nil }
        context.setBlendMode(.copy)
        context.draw(frame.image, in: CGRect(x: 0, y: 0, width: width, height: height))
        guard let image = context.makeImage() else { return nil }
        var hash = SHA256()
        hash.update(bufferPointer: UnsafeRawBufferPointer(start: bytes, count: stride * height))
        let key = FrameKey(display: frame.display, size: frame.size, width: width, height: height,
                           fast: fast, digest: hash.finalize())
        let normalized = Frame(image: image, display: frame.display, size: frame.size, revision: frame.revision)
        return (key, normalized)
    }
}
