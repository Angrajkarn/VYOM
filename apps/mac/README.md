# VYOM for Mac

See [Desktop goals](../../docs/desktop-goals.md) for natural-language planning, recovery and optional file checks.

A native menu bar companion for macOS 14 or later. It runs independently of the web workspace. This development build is ad hoc signed and has no Developer ID notarization. Use a source build if macOS blocks a downloaded artifact. Do not disable Gatekeeper.

## Build and launch

Install Xcode with its command line tools. From the repository root on your Mac run

```sh
apps/mac/build.sh
open apps/mac/dist/VYOM.app
```

The script runs Swift tests, builds a release for the current architecture, measures repeated target lookups, signs the app and runs a synthetic panel and OCR check. It also creates apps/mac/dist/VYOM-mac.zip. Download the matching development artifact from [Mac builds](https://github.com/Angrajkarn/VYOM/actions/workflows/mac.yml) if preferred. Rebuilding may require renewing macOS permissions.

Use the VYOM menu bar item to show the floating panel, stop or quit. Control-Space also shows the panel when macOS forwards the shortcut. A system input-source shortcut may take precedence. Drag the panel away from controls you want to use.

## Try a safe first task

1. Type **annotate Review the draft**. A click-through annotation appears for eight seconds. Use **clear** to dismiss it.
2. Open a disposable, empty TextEdit document and focus the editor. Keep TextEdit frontmost while using the floating VYOM panel. Enter **type Hello from VYOM**. Review the complete text and application name. Choose **Allow once**. Verify the inserted text yourself.
3. Ask **highlight File** and check the outline. Repeated or missing text can prevent targeting. Use **point to File** only after reviewing the preview. Keep your hand off the pointer during movement. Move it to interrupt.
4. Press Escape twice within one second to stop and end voice. A single Escape pauses. The menu bar Stop command works even when the global keyboard monitor is unavailable.

### Permission boundaries

| Permission | Use |
|---|---|
| Screen Recording | Read visible text on the primary display using Apple Vision. Voice mode starts a live screen stream. |
| Accessibility | Move, scroll, type, focus, check the front app and monitor interruption. Enable in System Settings → Privacy & Security. Input Monitoring may also be needed for global shortcuts. |
| Microphone and Speech Recognition | Opt-in English (US) voice commands. On-device recognition must be available. The app does not fall back to cloud transcription. |

Start with Observe only enabled in Preferences. Disable it when you want to review input actions. The review expires after 30 seconds. Clicks and typing always need explicit approval. A click checks a fresh frame for the same unique label and position and checks the target process. Typing requires a supported, non-secure Accessibility text field. A successful input dispatch does not prove the application accepted the intended change. Never dictate credentials or use this build for payments or irreversible actions.

## Commands and steering

| Example | Behavior |
|---|---|
| highlight Settings, circle Settings, arrow to Settings | Find an unambiguous visible label. A unique partial match is permitted for highlighting. |
| click Settings / point to Settings | Require an exact, unique recognized label, ignoring case. |
| type Draft for review | Insert a single line into a supported focused text field. No Enter key is sent. |
| focus TextEdit / switch to TextEdit | Activate a uniquely named running application. |
| scroll down 4 / scroll up | Scroll at the focused window centre, 1–40 lines. |
| annotate Check this / show text Ready | Display a temporary note. |
| draw 100 150 450 150 | Draw a line in logical points measured from the primary display's upper left. |
| pause / resume / stop | Cancel work, accept new instructions or stop the session. Cancelled actions never replay automatically. |
| again / reset memory | Repeat the last remembered request with fresh checks or clear session recall. Typed text is excluded from repeat memory. |

Start voice with the microphone. Interim speech can highlight targets while you speak. By default scrolling needs review. To preauthorize one scroll, select **Allow one spoken scroll**, point inside the same active app and say “scroll down” or “scroll up”. The permit lasts 15 seconds, applies to partial recognition, and sends at most six lines. An early match can fire before you finish speaking. No preauthorization applies to clicks or typing. End voice using the waveform. A typed follow-up discards the current utterance and restarts dictation while live video stays on. Use the waveform or Stop to end capture.

While voice is on, **Cancel action** stops current work and **Discard** removes a proposal. Both keep listening. **Stop** ends capture and cancels work. A new partial utterance cancels outstanding work or a pending proposal. Use a quiet environment to avoid interruptions.

Manual input interrupts active control. The optional readiness setting allows new requests after 1.5 seconds of inactivity following takeover. It does not retry partially typed text. Set movement speed, focus behavior and recognition speed in Preferences. Fast mode reduces the requested delay between characters from 7 ms to 2 ms. VYOM checks the focused field before each character. Verify the result in the target app. App switching checks for foreground activation every 10 ms for up to one second.

## Optional planner

Enable local Ollama and specify an installed chat model with JSON support. Use only local weights with a trusted local server. Unmatched requests and custom instructions go to http://127.0.0.1:11434/api/chat. An additional setting shares up to 120 visible OCR snippets, including potentially private information. Fast mode limits context to 40 labels and output to 80 tokens. Standard mode allows 200 tokens. Screen text is untrusted. Treat every returned proposal as untrusted too.

The unmatched-command planner suggests one command per request. It has no shell or direct input API. Built-in commands bypass the model. Preferences and custom instructions persist in UserDefaults. Reset memory clears session recall, not saved preferences. VYOM holds a SHA-256 fingerprint and label index until three seconds after the last identical capture. Pause and Stop clear this short-lived entry. VYOM keeps the latest live frame and its recognized labels in memory and clears them when capture ends. No audio or screen recording files are produced.

## Scope and validation

[OpenAI's Skydive guide](https://developers.openai.com/codex/features/skydive) describes a product experience. It does not provide a comparable benchmark, model implementation or source code. VYOM supports sampled visual guidance and explicit multi-app workflows. Raw audiovisual streaming, arbitrary goal completion, mid-speech clicks and typing, and verification beyond the supported UI checks remain outside this build.

The Mac CI runner tests command parsing, matching, review requirements, interruption, permission scope and repeated lookup timing. Its app smoke test uses an artificial label image, a real panel and a real overlay. It does not exercise the microphone or inject input into a user's apps. Verify those paths on a permissioned Mac before relying on them. See [paired measurement instructions](../../benchmarks/README.md).

## Reviewed workflows

Open the target applications. Enable Accessibility and Screen Recording. Turn off Observe only when ready to control them. Try a disposable workflow using actual application names and exact visible labels on the primary display.

    workflow focus TextEdit | verify Format | focus Finder | verify Go
    workflow focus Demo | click Reveal | verify Complete

Use explicit steps separated by a space, vertical bar and space. Review the entire sequence and select Run workflow within 30 seconds. One approval covers up to 12 steps. Every click must be followed by a check for a previously absent label in the same app. VYOM checks foreground process, label location and ownership. Unverified results stop the sequence. Status reflects the specified UI checks only. Stop cancels remaining work and cannot reverse actions already sent. Avoid irreversible actions. Typing remains a separate reviewed command.

## Optional visual guidance

Choose a locally installed vision model in Preferences and explicitly enable continuous sharing. After speech begins, VYOM sends a sampled primary-display image and current speech transcript to the configured local Ollama server. It skips unchanged images and compares consecutive changed frames. Advice cannot execute commands. Pause, Stop or a typed replacement clears that guidance. This uses speech transcription and periodic images, without raw audio inference. Only enable with trusted local weights and a non-sensitive desktop. The model server may retain inputs.

## Developer ID distribution

On a Mac with an Apple Developer ID Application certificate and private key installed, save notarization credentials to Keychain with the interactive command below. Use your own certificate name and team ID.

    xcrun notarytool store-credentials VYOM
    export VYOM_NOTARY_PROFILE=VYOM
    export VYOM_SIGN_IDENTITY="Developer ID Application: Your Name (TEAMID)"
    apps/mac/release.sh

The release script checks the identity and profile, runs the development build and tests, signs with hardened runtime and audio input entitlement, submits to Apple, staples and validates the ticket, checks Gatekeeper and prints the final archive checksum. Only distribute dist/VYOM-notarized.zip after a successful run. Never commit certificates, private keys or passwords. Ordinary GitHub builds remain ad hoc signed.

### Interpreting visual assessments

Ask about a visible goal, such as whether a chart has a legend. The model offers an unverified visual match, possible mismatch or unknown and supplies evidence and a suggestion. Malformed replies or missing evidence display unknown. A model can misread the screen. Its estimate never passes a workflow check, authorizes input or proves an external outcome.
