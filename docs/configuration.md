# VYOM operator guide

Run the native service with ./start.sh after setting the required variables. Optional integrations are disabled until configured. The minimal Compose image contains the text runtime. It does not inherit arbitrary host variables or provide access to host displays, inboxes or GPU services.

## Workflow controls

Import [review.json](../examples/review.json) and enter a list of lines. Run the task. Review the deduplicated input, then approve to compute independent line checksums and counts. A review node copies the reviewed input exactly. It cannot be passed by a model. External permissions may require a separate confirmation.

In **Execution settings**, choose priority, total runs, interval and deletion time. A successful run schedules exactly one successor in the same transaction as its final checkpoint. Delays start at completion. A fresh approval is needed for each sensitive run. Cancel the next run to stop the sequence. Failed tasks remain available for inspection and manual retry until their configured expiry. Expiry removes the finished task, events and cached vectors on the next cleanup cycle. Saved graphs and backup copies are independent.

## Planning and memory

Set VYOM_MODEL and VYOM_MODEL_URL. Supply VYOM_MODEL_KEY only through a private environment if required. The selected protocol appends its relative path to the base.

| VYOM_PROVIDER | Example base | Path |
|---|---|---|
| openai (default) | http://127.0.0.1:11434/v1 | /chat/completions |
| ollama | http://127.0.0.1:11434 | /api/chat |
| anthropic | https://api.anthropic.com/v1 | /messages |
| gemini | https://generativelanguage.googleapis.com/v1beta | /models/{model}:generateContent |

All modes use local compilation first. Balanced limits model output to 512 tokens. Deep reasoning allows 1536 tokens and optionally VYOM_MODEL_DEEP. Cost optimized allows 256 and optionally VYOM_MODEL_ECONOMY. Actual quality and cost depend on the selected model. Ultra fast disables model planning. Fully local restricts planning to loopback and rejects network tools. Ensure your local server itself performs inference locally.

Set VYOM_EMBED_MODEL to an installed Ollama embedding model for optional semantic retrieval. In Memory, opt in and confirm the query. VYOM sends the query and uncached goal and tool names for up to 100 recent completed tasks to http://127.0.0.1:11434/api/embed. It never includes source documents or outputs. A model-specific SQLite cache stores normalized vectors. Ranking combines cosine similarity with lexical relevance. Change the model name if replacing weights. No model downloads occur automatically.

## Desktop and browser

For Linux desktop previews install Xvfb with xvfb-run, xauth, dbus-run-session, Mousepad, xdotool, xclip and ImageMagick import. Set VYOM_DESKTOP=1. Choose desktop and supply plain text up to 8000 characters. After approval VYOM creates a temporary home, isolated X display and D-Bus session. It focuses the new editor, pastes text, reselects it, checks clipboard equality and returns a PNG. This protects the active display. It is not a virtual machine or an OS privilege boundary. Use a dedicated account. Run the optional test with VYOM_DESKTOP=1 python -m pytest tests/test_desktop.py.

For browser capture, install a system Chromium with its sandbox enabled. Use snapshot on HTML, or page then snapshot for an approved URL. The PNG covers the top 900 by 560 pixels. The accessibility output is limited to 100 named nodes. Scripts, service workers, subresources and browsing from the offline context are blocked. Large screenshots may exceed the output limit.

## Sources and integrations

* Set VYOM_PAGES to a comma-separated list of exact public HTTPS documents. Use research with up to 100 URLs, one per line. VYOM deduplicates URLs, fetches up to five at a time, extracts titles and H1 text, protects spreadsheet cells from formula prefixes and downloads a CSV with SHA-256 evidence. Verification checks provenance fields and coverage, not factual accuracy. Missing evidence fails the report. The existing 15-second step budget applies.
* Set VYOM_DATABASES to a JSON object mapping trusted aliases to SQLite files, for example `{"warehouse":"/data/catalog.db"}`. Use database with one alias. Only the first 500 table and view names are read. No task SQL is executed.
* Google tools require VYOM_OPERATOR_TOKEN plus a service-specific OAuth access token and exact comma-separated ID allowlist. Use VYOM_GMAIL_TOKEN and VYOM_GMAIL_IDS for message metadata, VYOM_DRIVE_TOKEN and VYOM_DRIVE_IDS for file metadata, or VYOM_CALENDAR_TOKEN and VYOM_CALENDAR_IDS for primary calendar event summaries. Use read-only scopes gmail.metadata, drive.metadata.readonly and calendar.events.readonly respectively. Supply one ID as the source. These tools do not send mail, download bodies or modify events. Obtain tokens separately and restart after rotation. The workspace stores returned metadata in the task.
* Set VYOM_DISABLED_TOOLS to comma-separated exact tool names to block them at graph validation and hide them from new plans. Existing workflows referencing a removed tool need editing before reuse.
* Run `python -m connectors.mcp` from the repository root in the installed environment for newline-delimited JSON-RPC over stdio. Configure the host to launch this command in that directory. It implements initialize, ping, tools/list and tools/call for seven pure transforms. Each call takes a single text string named text. No HTTP credentials, source connectors, task history or privileged tools are exposed through MCP.

## Permissions

The default is an unauthenticated single-operator loopback session. To require HTTP Basic authentication, configure VYOM_OPERATOR_TOKEN with at least 32 random ASCII characters. Use the username operator. Optionally set a different VYOM_VIEWER_TOKEN for the username viewer. Viewers can see all task inputs, outputs and history and cannot execute actions. Liveness and readiness remain public. Use only on loopback. HTTP Basic sends credentials on every request. Never expose the service directly to a network. Review [SECURITY.md](../SECURITY.md).
