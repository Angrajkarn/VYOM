# VYOM for Windows x64

See [Desktop goals](../../docs/desktop-goals.md) for natural-language planning, recovery and optional file checks.

Download the VYOM-Windows-x64 artifact from [Windows builds](https://github.com/Angrajkarn/VYOM/actions/workflows/windows.yml). Extract the ZIP. VYOM.exe is a self-contained, unsigned development binary for Windows 10 or 11 x64. Use a source build if blocked. Do not disable system protections. Run as a standard user.

To build from the repository root in PowerShell with the .NET 8 SDK installed, run

    dotnet publish apps/windows/VYOM.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -o dist
    .\dist\VYOM.exe

## Review a workflow

Open two disposable, non-minimized windows. Substitute their full window titles and accessible control names in these examples. Match names exactly, ignoring case.

    focus First window | verify Title | focus Second window | verify Draft
    focus Demo | click Reveal | verify Complete
    focus Example | set Draft = Test message

Select **Review workflow**. Verify the process IDs, values and order, then select **Allow once** within 30 seconds. Approval covers all steps. Ctrl+Alt+F12 or Stop cancels remaining work. A call already executing in another app may finish. Completed changes are not rolled back. Avoid sensitive data, purchases, messaging and destructive actions.

Each sequence starts with focus. Use up to 12 steps separated by a space, vertical bar and space. Every click requires a following verify step for a previously absent label in the same window. Set replaces the full value of a uniquely named, visible, writable non-password Edit control and reads it back. Verification checks accessible UI state, not whether an external service saved the change. Unavailable, ambiguous or protected controls and unexpected focus changes can stop the workflow. Apps using custom rendering may have no supported controls. The 60-second cancellation timer cannot interrupt a blocked Windows provider.

## Dictation and screen guidance

Install a Windows speech recognizer for the selected language and grant microphone permission. Start dictation clears the command box and places each recognized utterance there. Review ends dictation. Use Stop to finish listening. No spoken text automatically authorizes a workflow.

For optional guidance, run a trusted Ollama server with a locally installed image-capable model on 127.0.0.1 port 11434. Enter its model name and opt in before dictation. While the command box has text, VYOM sends that text and primary-screen images including its own panel to Ollama. Each reply appears as advice. It skips unchanged images and compares consecutive changed frames. Avoid private screens and cloud-backed models. Stop ends sampling. The server may retain submitted data.

The packaged --test mode launches two temporary test windows and exercises the workflow engine. Run only on an isolated desktop because it moves focus. The Windows app uses UI Automation and does not include the Mac drawing overlays or imprecise pointer control.

### Interpreting visual assessments

Ask about a visible goal, such as whether a chart has a legend. The model offers an unverified visual match, possible mismatch or unknown and supplies evidence and a suggestion. Malformed replies or missing evidence display unknown. A model can misread the screen. Its estimate never passes a workflow check, authorizes input or proves an external outcome.
