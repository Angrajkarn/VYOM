# Live guidance and independent evidence

## Browser audio and screen guidance

This opt-in feature runs in the web workspace on Windows and Mac. It uses [Realtime WebRTC](https://developers.openai.com/api/docs/guides/realtime-webrtc) for microphone audio and [image inputs](https://developers.openai.com/api/docs/guides/realtime-conversations) over the data channel. The desktop apps retain their separate local Ollama modes.

1. For a native web server launch, set VYOM_OPERATOR_TOKEN to a random printable ASCII secret of at least 32 characters and VYOM_REALTIME_KEY to a project key with access to gpt-realtime-2.1. Use private process environment variables. Do not commit credentials. The default Compose file does not pass these secrets.
2. Start the web workspace on localhost, sign in as operator using the operator token, then open **Live guidance**. Read the sharing notice, opt in and choose a non-sensitive window. Grant microphone access. Avoid sharing the guidance page itself.
3. Ask a question about what is visible. The browser sends microphone audio and at most one changed JPEG per second to OpenAI. It displays text replies. No system audio track, automatic actions or workspace tools are attached. API usage can incur charges.
4. Stop with Escape on the page, Stop, the browser sharing control or navigation away. The page also requests disconnection after five minutes. Closing capture cannot retract data already transmitted. Browser timers can be delayed in background tabs. Use provider billing limits.

The API key stays on the server and is used to exchange the browser offer for a session answer. The local application does not save recordings. Shots can miss brief changes and model statements can be wrong. Treat output as guidance. Browser tests use synthetic streams and a simulated peer. A paid end-to-end session requires a configured account.

## Check an external outcome

Use the named tool as the objective and put the record to inspect in Source. These read-only operations require network approval, are unavailable in local-only mode and should be run on demand. A successful read establishes a provider's reported state at observation time.

* **checkrun** uses the public GitHub API for a repository listed in VYOM_REPOS. Enter owner/repository, run ID and full lowercase commit SHA separated by spaces. It requires an exact repository, run URL, ID, commit, completed status and success conclusion. It does not certify deployments or the quality of a test.
* **checkrecord** uses the existing Gmail, Drive and Calendar metadata connectors with their operator, token and ID allowlists. Enter JSON with service, id and expect. Each supplied field must equal the returned value including type and array order. The identity alone is insufficient. Use visible metadata fields exposed by the selected service. No mail bodies or document contents are retrieved.

Example source inputs

    Angrajkarn/VYOM 50028722816 7f4500468b53734d4c78d918adfe850483208b99

    {"service":"calendar","id":"your-approved-event","expect":{"status":"confirmed"}}

A confirmed calendar event does not establish attendance. Mailbox labels do not establish recipient delivery. No verifier handles every real-world outcome.

## Testing a vision model

Install Pillow and start Ollama with local vision weights. Run `python -m benchmarks.vision --model gemma3:4b` from the repository root. The evaluation uses the desktop assessment prompt, deterministic temperature and eight synthetic cases. It scores visible matches, mismatches, unobservable outcomes and two-frame changes. Invalid replies count as misses. The JSON report includes timings and raw replies. The [vision workflow](https://github.com/Angrajkarn/VYOM/actions/workflows/vision.yml) runs when the evaluation changes and supports manual runs. It uses no desktop, microphone or API credentials. These cases do not estimate accuracy on arbitrary apps or assess the Realtime service.

### Measured limitations

[Vision evaluation 50028722838](https://github.com/Angrajkarn/VYOM/actions/runs/50028722838) used Ollama 0.40.23 and Gemma 3 4B (68ceab7e468a) on a GitHub-hosted CPU. Three of eight verdicts matched. Six single-image replies took 54.94–60.41 seconds. The model missed a visible Pending match, incorrectly treated a Draft screen as proof of non-delivery and incorrectly inferred a remote backup from Ready. Both two-image requests exceeded 100 seconds. Timeouts count as incorrect. This small synthetic test cannot establish production reliability.

The desktop apps now wait up to 150 seconds for vision replies, show response time and use just the newest image after a reply takes ten seconds or longer. This reduces work for slow models. It does not make their responses real time or improve their measured accuracy. A visual match remains unverified. Check the actual record or output before relying on any model interpretation.
