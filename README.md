# AETHER · VYOM

A local, single-user execution workspace for text analysis and approved read-only tools. Turn a short objective into a dependency graph, inspect the steps, run them against your data and download individual results. No model or paid account is required for built-in operations.

**Status — early implementation.** Completion means every selected operation passed its verifier. It does not certify that a free-form objective was fully understood. Review the graph before relying on a result. This release has no multi-user authorization, autonomous desktop input, arbitrary shell, outbound messaging or transaction tools.

## Start

On Linux with Python 3.12 and venv or uv installed, run `./start.sh`. Open http://127.0.0.1:8080. Alternatively run `docker compose up --build` for the CPU-only text workspace with a persistent volume. The minimal image omits Chromium and Tesseract. The HTML tool requires a host installation with working Chromium sandbox support. Host-only features are configured before starting the process.

1. Enter **Deduplicate then sort and count**.
2. Paste three lines containing beta, alpha and beta. Click **Plan**. Step 1 removes duplicates. Steps 2 and 3 each read the result of step 1.
3. Click **Run task**. Check for alpha followed by beta, two words, and a verified event for each operation. Download a result or edit as a new task.
4. Save a graph from the editor, or import [analysis.json](examples/analysis.json). Drag a tool into the plan or click it. Select the earlier steps to use as inputs. An explicit graph takes precedence over the objective. A future start time creates a one-shot schedule.

### Operations

| Tool | Input and result |
|---|---|
| count, keywords | Word, line and character counts or ten most frequent words |
| deduplicate, sort | Unique lines in first-seen order or lexicographic sort |
| links, headings, checksum | HTTP(S) strings, Markdown headings or SHA-256 |
| html | Pasted HTML → offline Chromium H1–H3 text checked against Python HTMLParser. Requires sandboxed Chromium on PATH. |
| page | Exact public UTF-8 HTML URL → source. Set AETHER_PAGES to comma-separated approved HTTPS URLs without queries, fragments or credentials. No redirects. Try “page then html”. |
| github | Public owner/repository → GitHub metadata checked against the requested identity. Set AETHER_REPOS to comma-separated names. |
| file | Basename → UTF-8 text. Set AETHER_INBOX to a dedicated, trusted directory on Linux. No subpaths or symlinks. |
| ocr | PNG basename → text and file digest. Requires the inbox and /usr/bin/tesseract. Digest and nonempty text are checked. Review transcription accuracy yourself. |

Source tools take the entire source field. Network, file and browser reads require approval, including approval again after a restart. Choose only read-only public pages that you control or are authorized to read. Use network-level egress rules. AETHER_TRUST_ENV=1 enables system HTTP proxy and certificate variables for page and GitHub reads. The operator controls these settings. No browser sessions, cookies or passwords are used.

### Optional planning

Set AETHER_MODEL_URL to an OpenAI-compatible base such as http://127.0.0.1:11434/v1 or an approved HTTPS endpoint. Set AETHER_MODEL to the installed model identifier. Inject AETHER_MODEL_KEY only if required, from a private process environment. Start the app after setting variables. Check the provider and weight licenses for your deployment. No model weights are bundled. An external model server may use a GPU.

The compiler matches operation keywords and separates stages at “then” or →. It can ignore unrecognized words. If a stage is unmatched and no graph is supplied, approval is required before sending the objective to the configured provider. Only compute operations are allowed in its response. Review and approve the returned graph separately. Source text, existing task results and memory are excluded from that request. Never put secrets in an objective.

## Operations and development

One Uvicorn process per database, two asynchronous worker loops. Set AETHER_DB for a custom SQLite path. The first run initializes schema v1. Later unknown schema versions fail closed. Use `python infrastructure/backup.py aether.db backup.db` to make an integrity-checked copy. To restore, stop the service and start with AETHER_DB pointing to a fresh copy of the backup at a new path. Do not mix old WAL files with restored data. Docker stores /data/aether.db in the state volume. Stop the service before copying the entire volume. Test restores on a disposable machine.

Use GET /health for liveness and /ready for database and worker checks. Emergency stop persists, pauses outstanding tasks and blocks submissions. Enable workers and resume each task explicitly. Already dispatched operations may finish. Inspect failed tasks before retrying. A retry keeps previously verified outputs.

After installation, activate .venv and install pytest and ruff with uv pip or pip. Run the following from the root.

```sh
python -m pytest -q
ruff check apps packages connectors tests benchmarks infrastructure
python -m benchmarks.local
AETHER_TEST_URL=http://127.0.0.1:8080 python tests/ui.py
python infrastructure/inventory.py
```

The UI test needs a running disposable instance and Chromium. The browser engine test requires sandbox support. CI uses AETHER_TEST_UNSANDBOXED=1 only for a fixed offline test fixture. The application always requests Chromium sandboxing. See [verification](docs/verification.md) for coverage and environment limits.

* [Research and competitor evidence](docs/research.md)
* [Requirements, architecture, decisions, threat model and roadmap](docs/design.md)
* [API and plugin development](docs/interfaces.md)
* [Python SBOM](docs/sbom.json) and [license inventory](docs/licenses.md)
* [Contributions](CONTRIBUTING.md), [security](SECURITY.md), [conduct](CODE_OF_CONDUCT.md) and [Apache 2.0 license](LICENSE)
