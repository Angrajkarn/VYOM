# Original brief coverage · Web 0.2 and desktop 0.5

Use this as a release checklist. Each row maps to sections of the original brief. A passing local test establishes only the behavior it checks.

| Brief | Working scope and evidence | Remaining work |
|---|---|---|
| 1–4, 25 · Research and product | [Research notes](research.md), local-first execution and [architecture](design.md) | Measure competing systems under identical conditions. |
| 5 · Agent architecture | Deterministic compiler, optional model plans, dependency validation, parallel stages, verifiers, bounded retries and source evidence | Hierarchical decomposition, critical path scheduling, adaptive replanning from observations and independent factual cross-checking |
| 6 · Browser | Approved HTTPS reads, isolated offline Playwright rendering, heading comparison, CDP accessibility tree and PNG capture in tests/test_browser.py | Authenticated sessions, live navigation and interactions, multi-tab restoration, dynamic selector recovery, screenshot differences, transfers and real-time network view |
| 7 · Computer use | Optional Linux Xvfb editor and [Mac companion](../apps/mac/README.md) with live capture, speech, annotated overlays, reviewed app control and takeover and [Windows companion](../apps/windows/README.md) with reviewed workflows and UI Automation | Permissioned Mac field testing, richer multi-app planning, remote desktops and sandboxed terminal |
| 8 · Execution efficiency | Deterministic path, saved graph reuse, asynchronous stages, task timeline, Prometheus metrics and indexed text targeting on unchanged live frames and fingerprint checks for repeated captures | Incremental observations, provider pooling, measured inference caching, adaptive budgets, cost attribution and trace export |
| 9 · Models | OpenAI-compatible, native Ollama, Anthropic and Gemini planning protocols with five selectable policies | Live provider and model license checks, hardware-aware routing, vision grounding, dedicated Research and Computer Use modes |
| 10 · Memory | Checkpoints, history, expiring tasks, named graphs, lexical search and optional local Ollama vectors | Preference and application-state memory, user namespaces, retention for backup copies, large-scale vector index |
| 11 · Durability | SQLite migration, crash recovery, pause, cancel, stop, priority, review, scheduled repeats, deduplicated event triggers and failed task inspection | Distributed claims and leases, independent dead-letter processing, cron calendars, idempotency for external writes |
| 12 · Plugins | Python tool registry, seven stdio MCP transforms, GitHub, SQLite and allowlisted Google metadata connectors | Managed OAuth consent and refresh, third-party isolation, signing and dependency review, MCP client, A2A, TypeScript SDK, OpenAPI import and marketplace |
| 13–14 · Workspace | Task history, status filters, editor, drag-to-add, dependency checkboxes, JSON import/export, text conditions, per-line iteration, manual review, screenshots, downloads, themes | Free-form graph canvas, conditional branches, variables, error paths, notifications, streaming views, conversational redirection and formal accessibility review |
| 15 · Security | Optional operator and viewer credentials, endpoint restrictions, disabled tools, source data isolation, suspicious text warnings, global stop | Identity federation, encrypted credential vault, tenant separation, tamper-evident auditing, sandbox review and vulnerability scanning |
| 16–17 · Stack | Python modular monolith, lightweight web client, SQLite and Docker, separated by responsibility | Split services only when workload measurements justify them. The suggested stack is optional. |
| 18–19 · Evaluation | [Test record](verification.md), crash injection, provider contracts, desktop smoke test, local benchmark | BrowserGym, WebArena, OSWorld and SWE-bench comparisons, sustained concurrency and chaos tests, independent adversarial evaluation, visual baselines |
| 20–21 · Deployment and community | Local launch, Compose, CI artifact, health checks, backup utility, Apache 2.0, Python inventory and contribution policies | Full container SBOM, dependency scanning, GPU and clustered deployment tests, signed release and recovery drills |
| 22–24 · Delivery | Working components span phases 0–7. This is a development release. | Production release depends on completing and validating outstanding safety, reliability and benchmark gates. |

## Next priorities

1. Test live model routing and a sandboxed interactive browser with controlled sites and evidence-based action checks.
2. Add identity-scoped storage, encrypted credentials and isolated plugin execution before enabling write-capable connectors.
3. Test distributed recovery, benchmark equivalent workloads and publish independently reproducible results.
