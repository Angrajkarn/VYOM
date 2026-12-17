import CryptoKit
import Foundation

public struct FileCheck {
    public enum Failure: LocalizedError {
        case invalid, unchanged
        public var errorDescription: String? {
            switch self {
            case .invalid: return "Choose a regular local file up to 16 MiB."
            case .unchanged: return "No stable file change verified."
            }
        }
    }
    private let url: URL
    private let before: SHA256.Digest?

    private static func read(_ url: URL) throws -> SHA256.Digest? {
        let values = try url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .volumeIsLocalKey])
        guard url.isFileURL, values.isRegularFile == true, values.isSymbolicLink != true,
              values.volumeIsLocal == true else { throw Failure.invalid }
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        let limit = 16 * 1024 * 1024
        let data = try file.read(upToCount: limit + 1) ?? Data()
        guard data.count <= limit, try file.read(upToCount: 1) == nil else { throw Failure.invalid }
        return data.isEmpty ? nil : SHA256.hash(data: data)
    }

    public init(_ url: URL) throws {
        self.url = url
        before = try Self.read(url)
    }

    public func verify() async throws {
        var previous: SHA256.Digest?
        for _ in 0..<12 {
            try await Task.sleep(nanoseconds: 250_000_000)
            let current = try? Self.read(url)
            if current != nil && current != before && current == previous { return }
            previous = current
        }
        throw Failure.unchanged
    }
}
