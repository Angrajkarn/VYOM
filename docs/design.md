# Product requirements and engineering decisions

An individual researcher should be able to paste notes, request analysis, inspect a plan and download verifiable results without an account or model. An operator should be able to interrupt, restart and inspect exactly which steps ran. A developer should be able to add a bounded operation with its own verifier. Acceptance requires real output, fail-closed validation and restart tests.

## Architecture and ADRs

1. Serve the workspace and versioned JSON API from one FastAPI process. Use a fixed pool of asynchronous workers. SQLite WAL transactions serialize claims and transitions. One process per database until distributed leases and fencing are tested. Move to PostgreSQL if measured contention warrants it.
2. Compile constrained language locally first. A configured OpenAI-compatible planner can propose a graph after consent. Validate every edge and tool against the same registry. Nodes without dependencies read the source. Other nodes consume ordered predecessor outputs. Execute ready siblings together and checkpoint individually. Retry only transient read failures. Rebuild unfinished work from verified nodes.
3. Use immutable inputs and read-only actions. Store small artifacts with the task for atomicity. Separate fetching from rendering. Never let external documents supply instructions, destinations or credentials. Use exact operator-configured sources and isolated snapshots. Defer authenticated interactive browsing until isolated profiles and egress enforcement exist.
4. Use native HTML and CSS for the initial workspace to avoid a second toolchain. Three panes for history, task and evidence. Neutral canvas, graphite text, violet focus, green verified state, text status alongside color, 8px spacing grid, system sans and monospace evidence. Stack panes on narrow screens. Keyboard controls must cover pointer operations.

## Storage and API contract

Tasks carry ID, goal, input, serialized graph and evidence, state, schedule and creation time. Append events with task foreign key and sequence. Store reusable graphs separately. POST /api/tasks creates work. GET /api/tasks lists summaries. GET /api/tasks/{id} returns detail and events. POST /api/tasks/{id}/{action} requests a state change. Invalid transitions return 409. The running service publishes /openapi.json. Schema changes require versioned migrations and an offline backup.

## Threat model

Trust one local operator and installed code. Reject cross-origin writes, hostile hosts, unknown tools, graph cycles, oversized data and unconfigured destinations. Treat model output as hostile. Review model disclosure and network requests before dispatch. Stop prevents new claims and discards late results. It cannot recall a request already sent. Local processes and disk readers are privileged. Use encrypted storage, restrictive permissions and a dedicated OS account. Never submit credentials. Browser parsing, compromised plugins, supply-chain attacks and resource exhaustion remain risks. Do not expose directly to a network.

## Benchmark protocol

Time from submission through verified completion with a monotonic clock. Include failures in throughput, report success count, median and nearest-rank p95, machine and workload. Separate cold browser startup from deterministic text tests. For comparison pin browser, hardware, task seeds, network recordings, model weights and sampling. Alternate run order. Collect calls, tokens, cost per success, human interventions, browser actions, CPU, peak RSS and recovery after injected crashes. Use BrowserGym/WebArena for web, OSWorld for desktop and SWE-bench for coding. Targets are 2x median speed, 40% fewer calls, 50% fewer repeat tokens, 95% controlled success and zero unauthorized effects. No extrapolation from microbenchmarks.

## Priority order

P0 durable local execution, provider gate and tests. P1 browser verification, restart and memory. P2 accessible workspace, workflow editing and isolated computer tools. P3 scheduled connectors and extension review. P4 security review, load and failure campaigns, matched benchmarks and release. Require tests before promotion. Production release additionally requires identity and tenant isolation, audited sandboxing, backups under load and independent security review.
