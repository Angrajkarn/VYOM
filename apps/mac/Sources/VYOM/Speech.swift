import AVFoundation
import Speech

@MainActor final class Dictation {
    private let engine = AVAudioEngine()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var recognition: SFSpeechRecognitionTask?
    private var tap = false
    private var generation = 0
    var transcript: ((String, Bool) -> Void)?
    var disconnected: (() -> Void)?

    func start() async throws {
        stop()
        let token = generation
        let granted = await AVCaptureDevice.requestAccess(for: .audio)
        let status: SFSpeechRecognizerAuthorizationStatus = await withCheckedContinuation { continuation in
            SFSpeechRecognizer.requestAuthorization { continuation.resume(returning: $0) }
        }
        guard token == generation else { throw CancellationError() }
        guard granted, status == .authorized, let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")),
              recognizer.isAvailable, recognizer.supportsOnDeviceRecognition else { throw Issue.voice }
        let input = engine.inputNode
        let format = input.outputFormat(forBus: 0)
        guard format.channelCount > 0, format.sampleRate > 0 else { throw Issue.voice }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.requiresOnDeviceRecognition = true
        request.shouldReportPartialResults = true
        request.taskHint = .dictation
        self.request = request
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in
            request.append(buffer)
        }
        tap = true
        engine.prepare()
        try engine.start()
        recognition = recognizer.recognitionTask(with: request) { [weak self] result, error in
            DispatchQueue.main.async {
                guard let self, self.generation == token else { return }
                if let result { self.transcript?(result.bestTranscription.formattedString, result.isFinal) }
                else if error != nil { self.disconnected?() }
            }
        }
    }

    func stop() {
        generation += 1
        engine.stop()
        if tap { engine.inputNode.removeTap(onBus: 0); tap = false }
        request?.endAudio()
        recognition?.cancel()
        request = nil
        recognition = nil
    }
}
