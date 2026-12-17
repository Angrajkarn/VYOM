import CoreImage
import CoreMedia
import CoreVideo
import AppKit
import ScreenCaptureKit
import Vision
import VyomCore

enum Issue: String, LocalizedError {
    case goalSetup = "Enable goal sharing, select a local vision model, enable control and allow Accessibility."
    case workflow = "Use workflow focus APP | click LABEL | verify NEW LABEL. Maximum 12 steps."
    case unverified = "Expected outcome was not verified. Remaining steps cancelled."
    case display = "Allow Screen Recording and check the primary display."
    case voice = "Allow microphone and speech recognition. Install on-device dictation for your language."
    case model = "The local model did not return a valid action. Check Ollama and the selected model."
    case changed = "The screen or target changed. Request the action again."
    var errorDescription: String? { rawValue }
}

struct Frame {
    let image: CGImage
    let display: CGDirectDisplayID
    let size: CGSize
    let revision: UInt64?
}

// Holds only the newest video frame. No screen or audio files are written.
final class Screen: NSObject, SCStreamOutput, SCStreamDelegate {
    private let queue = DispatchQueue(label: "vyom.capture", qos: .userInitiated)
    private let ci = CIContext(options: [.cacheIntermediates: false])
    private var stream: SCStream?
    private var buffer: CVPixelBuffer?
    private var display: CGDirectDisplayID = 0
    private var logicalSize: CGSize = .zero
    private var epoch = 0
    private var revision: UInt64 = 0
    private var recognized: (fast: Bool, index: LabelIndex)?
    private var recent: (key: FrameKey, index: LabelIndex, expiry: DispatchTime)?
    private var cacheGeneration = 0
    var failed: (() -> Void)?

    func stream(_ stream: SCStream, didOutputSampleBuffer sampleBuffer: CMSampleBuffer, of type: SCStreamOutputType) {
        guard self.stream === stream, sampleBuffer.isValid,
              let info = CMSampleBufferGetSampleAttachmentsArray(sampleBuffer, createIfNecessary: false) as? [[SCStreamFrameInfo: Any]],
              let status = info.first?[.status] as? Int, status == SCFrameStatus.complete.rawValue,
              let pixel = sampleBuffer.imageBuffer else { return }
        revision &+= 1
        recognized = nil
        buffer = pixel
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) {
        DispatchQueue.main.async { [weak self] in
            guard let self, self.queue.sync(execute: { self.stream === stream }) else { return }
            self.failed?()
        }
    }

    private func configuration() async throws -> (SCContentFilter, SCStreamConfiguration, SCDisplay) {
        let share = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)
        guard let display = share.displays.first(where: { $0.displayID == CGMainDisplayID() }) else { throw Issue.display }
        let ours = share.applications.filter { $0.processID == ProcessInfo.processInfo.processIdentifier }
        let filter = SCContentFilter(display: display, excludingApplications: ours, exceptingWindows: [])
        let config = SCStreamConfiguration()
        let factor = min(1.0, 1920.0 / Double(display.width))
        config.width = Int(Double(display.width) * factor)
        config.height = Int(Double(display.height) * factor)
        config.showsCursor = false
        config.capturesAudio = false
        config.queueDepth = 3
        config.minimumFrameInterval = CMTime(value: 1, timescale: 15)
        config.pixelFormat = kCVPixelFormatType_32BGRA
        return (filter, config, display)
    }

    @MainActor func start() async throws {
        stop()
        let ticket = epoch
        let (filter, config, target) = try await configuration()
        guard ticket == epoch else { throw CancellationError() }
        let live = SCStream(filter: filter, configuration: config, delegate: self)
        try live.addStreamOutput(self, type: .screen, sampleHandlerQueue: queue)
        queue.sync {
            self.stream = live
            self.display = target.displayID
            self.logicalSize = CGSize(width: target.width, height: target.height)
        }
        try await live.startCapture()
        if epoch != ticket {
            try? await live.stopCapture()
            throw CancellationError()
        }
    }

    @MainActor func stop() {
        clearRecent()
        epoch += 1
        let old = queue.sync { () -> SCStream? in
            defer { stream = nil; buffer = nil; recognized = nil; revision &+= 1 }
            return stream
        }
        if let old { Task { try? await old.stopCapture() } }
    }

    func frame(fresh: Bool = false) async throws -> Frame {
        if !fresh, let cached = queue.sync(execute: { () -> Frame? in
            guard let buffer, display == CGMainDisplayID() else { return nil }
            let image = CIImage(cvPixelBuffer: buffer)
            guard let cg = ci.createCGImage(image, from: image.extent) else { return nil }
            return Frame(image: cg, display: display, size: logicalSize, revision: revision)
        }) { return cached }
        let (filter, config, target) = try await configuration()
        let image = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: config)
        return Frame(image: image, display: target.displayID, size: CGSize(width: target.width, height: target.height), revision: nil)
    }

    func labels(fast: Bool, fresh: Bool = false) async throws -> LabelIndex {
        try Task.checkCancellation()
        if !fresh, let hit = queue.sync(execute: { () -> LabelIndex? in
            guard display == CGMainDisplayID(), let recognized, recognized.fast == fast else { return nil }
            return recognized.index
        }) { return hit }
        let frame = try await frame(fresh: fresh)
        try Task.checkCancellation()
        let index = try indexed(frame, fast: fast)
        if let version = frame.revision {
            queue.sync {
                if version == revision { recognized = (fast,index) }
            }
        }
        return index
    }

    var retainsRecentIndex: Bool { queue.sync { recent != nil } }

    func clearRecent() {
        queue.sync { cacheGeneration &+= 1; recent = nil }
    }

    // Called only on the capture queue. A verified repeat renews the
    // idle deadline without allocating a new timer on every frame.
    private func scheduleExpiry(_ deadline: DispatchTime, ticket: Int) {
        queue.asyncAfter(deadline: deadline) { [weak self] in
            guard let self, self.cacheGeneration == ticket, let entry = self.recent else { return }
            if entry.expiry <= .now() { self.recent = nil }
            else { self.scheduleExpiry(entry.expiry, ticket: ticket) }
        }
    }

    func indexed(_ frame: Frame, fast: Bool) throws -> LabelIndex {
        let ticket = queue.sync { cacheGeneration }
        try Task.checkCancellation()
        guard frame.display == CGMainDisplayID() else { throw Issue.changed }
        guard let (key, normalized) = FrameKey.prepare(frame, fast: fast) else {
            return try Self.recognize(frame, fast: fast)
        }
        if let hit = queue.sync(execute: { () -> LabelIndex? in
            guard ticket == cacheGeneration, !Task.isCancelled,
                  let entry = recent, entry.expiry > .now(), entry.key == key else { return nil }
            recent = (key, entry.index, DispatchTime.now() + .seconds(3))
            return entry.index
        }) {
            try Task.checkCancellation()
            guard frame.display == CGMainDisplayID() else { throw Issue.changed }
            return hit
        }
        let index = try Self.recognize(normalized, fast: fast)
        queue.sync {
            guard ticket == cacheGeneration, !Task.isCancelled else { return }
            let expiry = DispatchTime.now() + .seconds(3)
            if recent == nil { scheduleExpiry(expiry, ticket: ticket) }
            recent = (key, index, expiry)
        }
        return index
    }

    static func recognize(_ frame: Frame, fast: Bool) throws -> LabelIndex {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = fast ? .fast : .accurate
        request.usesLanguageCorrection = false
        try VNImageRequestHandler(cgImage: frame.image, options: [:]).perform([request])
        try Task.checkCancellation()
        guard frame.display == CGMainDisplayID() else { throw Issue.changed }
        let labels: [Label] = (request.results ?? []).compactMap { observation in
            guard let text = observation.topCandidates(1).first?.string else { return nil }
            let b = observation.boundingBox
            return Label(text, CGRect(x: b.minX * frame.size.width, y: (1 - b.maxY) * frame.size.height,
                                      width: b.width * frame.size.width, height: b.height * frame.size.height))
        }
        return LabelIndex(labels)
    }
}
