# Validation record

Test environment was an x86-64 Linux Cloud workspace with Python 3.12.14, system Chromium and rootless Docker. The source baseline was Angrajkarn/VYOM main at f0749b6794907ed44322ff4354c2ac52fec162d3.

## Observed

* 19 tests passed with AETHER_TEST_UNSANDBOXED=1. Coverage includes graph limits, verification refusal, cancellation during a retry, provider request shape with a test double, suspect credential refusal, file traversal and symlinks, cross-origin writes, source prompt isolation, approvals across restart, memory deletion, a 100-task two-worker queue and forced process exit between steps. The last test reopened the SQLite file and verified that the first step ran only once. Starlette emitted a test-client deprecation warning for httpx.
* The Cloud host could not launch sandboxed Chromium because its SUID sandbox helper was misconfigured. The controlled browser fixture used an isolated offline context without Chromium sandboxing. Production code requires sandboxing. Do not infer untrusted-browser safety from this test.
* A separate Chromium test planned and executed a graph against Compose, checked sorted output and verified that a 375px viewport had no horizontal overflow. The container reached healthy state. The native startup script returned ready. Image build used a temporary trusted CA certificate via BuildKit secret id ca because this environment uses a TLS proxy. No certificate was baked into the image.
* Direct connector checks returned the expected GitHub repository identity, accepted a public example.com HTML document and recognized “AETHER 123” in a generated PNG. The online SQLite backup passed integrity_check.
* Ruff passed. CI configuration is included but has not run on GitHub.

## Local benchmark

[Machine-readable results](../benchmarks/results.json) cover 100 serial submissions of 300-line input through planning, SQLite insertion, one direct worker iteration and final readback. Assertions checked sort order and word count. All 100 passed. Median was 3.986 ms and nearest-rank p95 was 7.953 ms. Linux process_maxrss is KiB. No provider, browser, user intervention, HTTP transport or background worker polling was involved. The default idle worker poll interval is 150 ms. These numbers do not predict UI latency.

An earlier run measured 5.898 ms median and 11.086 ms p95. cProfile showed SQLite transaction exits dominating runtime. Grouping runnable-step start events into a transaction and adding queue and event indexes retained per-result commits. Single runs are sensitive to storage and scheduling variation.

## Release gates still open

No live model inference, provider-specific cost accounting, GPU test, third-party benchmark, independent security audit, cross-platform desktop automation, visual baseline testing or long-duration soak has been completed. The memory search is lexical and character-based. Browser support covers approved static reads and offline headings. OCR processes supplied screenshots. Connector extensions are trusted Python. No enterprise RBAC, encrypted vault, distributed scheduling, OAuth, MCP/A2A or public production release is included. See the [roadmap](design.md).
