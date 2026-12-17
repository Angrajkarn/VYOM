# Validation record

## Mac companion

[Mac 0.4 development run 50019044381](https://github.com/Angrajkarn/VYOM/actions/runs/50019044381) passed seven Swift tests and the app checks. Median parse and target lookup took 2959 ns for linear, 1625 ns for indexed and 209 ns for fast indexed. The synthetic command-to-overlay test took 617.65 ms median with full OCR and 5.25 ms with reuse. Its p95 remained high at 680.61 ms with reuse. This run used a fixed three-second expiration. Subsequent builds renew the deadline only on verified matching images and check that an idle index is released. See [benchmark definitions](../benchmarks/README.md) and the corresponding build log for each revision.

[macOS runner 50014757626](https://github.com/Angrajkarn/VYOM/actions/runs/50014757626) launched the ad hoc signed application, checked its panel, screen overlay and Stop behavior, and located a rendered Settings label with Apple Vision. It timed 10,000 verified commands per method on an unchanged 100-label screen. Linear lookup measured 2833 ns median and 3791 ns p95. Indexed lookup measured 1500 ns median and 2042 ns p95. Both measurements include parsing and exclude recognition, index construction, inference, app interaction and user confirmation. No Skydive trials were available. See the [paired protocol](../benchmarks/README.md).

Live microphone use, physical user takeover, device-specific Accessibility permissions, delivery into real apps and local model inference require additional testing.

## Web workspace baseline

Test environment was an x86-64 Linux Cloud workspace with Python 3.12.14, system Chromium and rootless Docker. The source baseline was Angrajkarn/VYOM main at 26158940cc2989f00f502eee436df1b3ad04e42a.

## Observed

* 37 tests passed with VYOM_DESKTOP=1 and VYOM_TEST_UNSANDBOXED=1. Coverage includes graph limits, verification refusal, cancellation during a retry, provider request shape with a test double, suspect credential refusal, file traversal and symlinks, cross-origin writes, source prompt isolation, approvals across restart, memory deletion, a 100-task two-worker queue and forced process exit between steps. The last test reopened the SQLite file and verified that the first step ran only once. Starlette emitted a test-client deprecation warning for httpx.
* The Cloud host could not launch sandboxed Chromium because its SUID sandbox helper was misconfigured. The controlled browser fixture used an isolated offline context without Chromium sandboxing. Production code requires sandboxing. Do not infer untrusted-browser safety from this test.
* A separate Chromium test planned and executed a graph against Compose, checked sorted output and verified that a 375px viewport had no horizontal overflow. The container reached healthy state. The native startup script returned ready. Image build used a temporary trusted CA certificate via BuildKit secret id ca because this environment uses a TLS proxy. No certificate was baked into the image.
* Direct connector checks returned the expected GitHub repository identity, accepted a public example.com HTML document and recognized the text in a generated PNG. The online SQLite backup passed integrity_check.
* The new tests cover v1 migration, durable review, conditions, iteration, recurrence, role separation, disabled operations, deduplicated triggers, CSV extraction, SQLite catalog, MCP stdio and embedding cache deletion. Ollama, Gemini, Anthropic, OpenAI-compatible planning, embeddings and Google API formats were checked with test doubles. No live account authorization or inference was tested.
* The native desktop test used a real isolated Xvfb session and Mousepad with clipboard comparison and screenshot validation. A full workspace test approved the preview in Chromium and verified the visible image. The Compose test covers text tasks and mid-workflow approval without desktop dependencies.
* Ruff passed. The preceding main revision also passed GitHub Actions.

## Local benchmark

[Machine-readable results](../benchmarks/results.json) cover 100 serial submissions of 300-line input through planning, SQLite insertion, one direct worker iteration and final readback. Assertions checked sort order and word count. All 100 passed. Median was 5.171 ms and nearest-rank p95 was 11.081 ms. The prior release recorded 3.986 ms and 7.953 ms. This run was slower and coincided with a container build. The measurements do not isolate the cause. Linux process_maxrss is KiB. No provider, browser, user intervention, HTTP transport or background worker polling was involved. The default idle worker poll interval is 150 ms. These numbers do not predict UI latency.

An earlier run measured 5.898 ms median and 11.086 ms p95. cProfile showed SQLite transaction exits dominating runtime. Grouping runnable-step start events into a transaction and adding queue and event indexes retained per-result commits. Single runs are sensitive to storage and scheduling variation.

## Release gates still open

No live model inference, provider-specific cost accounting, GPU test, third-party benchmark, independent security audit, cross-platform desktop automation, visual baseline testing or long-duration soak has been completed. See the [full coverage checklist](coverage.md) for remaining release gates.
