# Desktop goals in VYOM 0.6

Use goal mode for tasks that end in a visible label. Open the relevant applications and start a trusted local Ollama server with a vision model supporting JSON output. No model is bundled. Test first on synthetic documents and a desktop free of private information.

* **Mac** — In Preferences, enable sharing for goal requests, enter the model name, allow Accessibility and Screen Recording and turn off Observe only. Enter a request beginning with the word goal.
* **Windows** — Enter the local model name, enable screen sharing, enter a goal and choose Review workflow. Leave the target windows visible. The Windows agent uses exact accessible names.

For example, in a demo window with a Reveal button that changes to Complete, enter

    goal In Demo, reveal the result and check that Complete appears

A suitable proposal would read

    focus Demo | click Reveal | verify Complete

On Mac, Demo must match the application name. On Windows, it must match the window title. Check the steps, target and final label before approving. A model may choose the wrong label or unsafe action. Discard any plan that does not reflect the intended outcome. Never use sensitive workflows or irreversible actions.

## Execution and recovery

One approval covers the displayed sequence for up to 12 steps. The plan can switch between open applications. Model plans use focus, seek, click and verify. Use seek LABEL to reveal a control before clicking or verifying it. Mac checks the foreground window and scrolls down up to four times. Windows requests ScrollIntoView on one matching accessible control if needed. Unsupported or ambiguous targets stop the search. A click requires a following check for a newly visible label. The last step must be a check. Every label must be visible in two successive observations. Mac uses OCR plus process ownership. Windows uses UI Automation. The result reports the actual UI condition observed.

If a label fails to appear in time, VYOM can send one fresh screen and failure context to the local model. A replacement must preserve the final target name and label and avoid prior click names. It requires new approval. Ambiguous targets, permission failures and cancellation stop execution. Completed steps remain in effect. A new proposal never automatically replays a previous batch. Use Stop to cancel.

## File evidence

To verify an additional file effect, select **Require a saved file change** and choose an existing regular local file of at most 16 MiB when approving. The picker must close before approval expires. VYOM compares SHA-256 digests before and after execution. It requires the same nonempty changed content on two reads 250 ms apart within 12 attempts. The path comes from the picker. File bytes are never attached to model requests. A screen capture could still show file names or open contents.

An unrelated writer can change the same file. A changed digest cannot establish authorship or correctness. An unchanged save does not pass this check. Neither UI nor file observations prove remote delivery or permanent server state.

## What goes to the model

For each goal proposal, VYOM sends the request, a resized primary-screen image and up to 40 application names or window titles to the local Ollama chat endpoint. A recovery includes the earlier workflow and failed step. Use local weights only. Ollama may retain inputs or forward them if configured for a hosted model.

Optional live guidance samples the screen after speech recognition. After the first result, it checks again at least 600 ms after a reply, skips identical encoded images and supplies the previous and current images for a changed scene. Choose a model that accepts multiple images. Slow inference can miss transitions. Advice never authorizes action. Speech is transcribed locally. Raw microphone audio is not streamed to the model.

## Validation

Mac unit tests exercise the plan parser, alternate route limits, evidence parsing and file changes. Windows packaged tests inject deterministic planner output into two disposable windows, exercise a failed check and an alternate route, verify field writes and reject stale results. These tests do not benchmark a live vision model or verify arbitrary third-party apps.
