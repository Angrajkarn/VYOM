# Competitive Analysis: Autonomous Agent Platforms

**Date:** 2026-12-17
**Purpose:** Establish factual baseline for VYOM architecture decisions

---

## Executive Summary

| Platform | License | Architecture | Key Strength | Key Limitation |
|----------|---------|--------------|--------------|----------------|
| **OpenHands** | MIT | Event-stream + Docker sandbox + AgentSkills | SWE-Bench 26%, mature code agent | Heavy Docker dependency, limited multimodal |
| **browser-use** | MIT | CDP REPL + Pydantic AI | Stealth 97.6%, BrowserArena 91% | No sandbox, secrets exposure, local debug port unauthenticated |
| **Skyvern** | AGPL-3.0 | Vision LLM + Playwright swarm | No-code builder, 2FA/PM integration | AGPL viral, SQLite migration bugs, workflow conditionals WIP |
| **Stagehand** | MIT | TS/Python/Go SDKs on Playwright/CDP | Browser extension cuts latency, self-healing | Hosted features need Browserbase, local LLM needs OpenAI-compat |
| **Microsoft UFO** | MIT | Galaxy (DAG) + UFO² (Windows) | Speculative multi-action (51% fewer calls), UIA/Win32 hybrid | Galaxy "Active Development", cross-device WIP |
| **OpenClaw** | Apache-2.0 | Plugin SDK + resource manifests | Extensible runtime, compute workers | Auto-selection limits, 3-min context deadline, pi-tui vendoring |
| **UI-TARS** | Custom | RL-trained VLM | OSWorld 42.5%, ScreenSpotPro 61.6% | High compute, hallucination risk, misuse potential |
| **AutoGen** | MIT | Multi-agent conversation | Mature orchestration | Verbose, token-heavy, no built-in browser/computer |
| **LangGraph** | MIT | Stateful graph orchestration | Durable execution, streaming | No browser/computer primitives, steep learning curve |

---

## Detailed Findings

### 1. OpenHands (All Hands AI)
**Paper:** [arXiv:2407.16741](https://arxiv.org/html/2407.16741v3)
**Repo:** [OpenHands/openhands](https://github.com/OpenHands/openhands)

**Architecture:**
- Agent abstraction with event-stream state tracking
- Docker-sandboxed runtime (bash, IPython, Chromium via BrowserGym)
- Extensible AgentSkills library + multi-agent delegation

**Benchmarks (claimed):**
- SWE-Bench Lite: 26.0% (CodeActAgent v1.8, claude-3.5-sonnet)
- HumanEvalFix: 79.3% (gpt-4o)
- WebArena: 15.5% (BrowsingAgent v1.0, gpt-4o)
- GAIA: 32.1% (GPTSwarm v1.0)

**Limitations (from paper):**
- "Enhanced multi-modality support... enabling multi-modality in a principled way"
- "Stronger agents... Current agents still struggle with complex tasks"
- "Agent editing improvements... suffers a lot when editing long files"
- "Web browsing improvements"
- "Automatic workflow generation... currently requires substantial handcrafted workload"

**VYOM Relevance:** Strong code agent; weak browser/computer use. VYOM's local-first SQLite + FastAPI is lighter than Docker sandbox.

---

### 2. browser-use
**Repo:** [browser-use/browser-use](https://github.com/browser-use/browser-use)
**Paper:** [arXiv:2511.19477](https://arxiv.org/html/2511.19477v1)

**Architecture:**
- "The model, a REPL and CDP. That's the whole agent."
- Pydantic AI agent writes Python against raw Chrome DevTools Protocol
- Persistent REPL in browser context

**Key Features:**
- Stealth: 97.6% on Stealth Bench V2, #1 on BrowserArena (91%)
- Cloud browsers: CAPTCHA solving, proxy rotation
- MCP server, CLI, Python library, hosted Cloud API
- Accessibility-tree mode, action highlights

**Critical Security Limitations:**
- "Domain restrictions a guard for an aligned model, not a sandbox"
- "Secrets redaction not a sandbox: model-written Python can read the value"
- "Local debugging port on 127.0.0.1 unauthenticated — on a shared machine, other local users can attach"
- "Cloud browser live-view link grants control to anyone with the URL"

**VYOM Relevance:** Excellent CDP/Playwright integration patterns. VYOM must implement proper sandboxing, not just guards.

---

### 3. Skyvern
**Repo:** [skyvern-ai/skyvern](https://github.com/skyvern-ai/skyvern)

**Architecture:**
- "Swarm of agents" inspired by BabyAGI/AutoGPT
- Vision LLMs + Playwright mapping visual elements to actions

**Key Features:**
- AI-augmented Playwright: `page.act()`, `page.extract()`, `page.validate()`, `page.prompt()`
- No-code workflow builder (tasks, loops, extraction, downloads, email, HTTP)
- Layout-change resistant (no hardcoded XPaths)
- Browser tunneling (local Chrome with cookies/logins)
- 2FA (TOTP/email/SMS), password managers (Bitwarden, 1Password, LastPass)
- MCP, Zapier, Make.com, n8n integrations

**Limitations:**
- AGPL-3.0 (viral — incompatible with VYOM's Apache 2.0)
- Web UI excluded from pip install (requires Docker Compose)
- Workflow conditionals "Coming soon"
- Requires LLM API keys (no fully-local default)
- SQLite migration bug in v1.0.31

**VYOM Relevance:** Workflow builder UX patterns; browser tunneling approach. Avoid AGPL dependencies.

---

### 4. Stagehand
**Repo:** [browserbase/stagehand](https://github.com/browserbase/stagehand)

**Architecture:**
- Monorepo: TypeScript, Python, Go SDKs on Playwright/CDP
- Browser extension cuts round-trip latency
- Hybrid accessibility-tree trimming for token efficiency

**Key Features:**
- Self-healing `act`, `observe`, `extract`
- Deep locators for nested iframes/closed Shadow DOM
- OTel traces, Browserbase integration (2× faster than Playwright cloud)
- Persistent local contexts (cookies survive restarts)
- Search/Fetch without browser

**Limitations:**
- Local runs require Chrome installed
- Hosted features need Browserbase API key
- Local LLM usage requires OpenAI-compatible API key

**VYOM Relevance:** Accessibility-tree trimming, self-healing locators, extension architecture for latency reduction.

---

### 5. Microsoft UFO / UFO²
**Repo:** [microsoft/UFO](https://github.com/microsoft/UFO)
**Papers:** [arXiv:2402.07939](https://arxiv.org/html/2402.07939v5), UFO² research page

**Architecture:**
- **Galaxy**: Multi-device orchestration (ConstellationAgent → Task DAG → TaskOrchestrator)
- **UFO²**: Windows device agent (UIA, Win32, WinCOM, hybrid GUI + API)
- Unified Agent Interaction Protocol (AIP) over WebSocket

**Key Features:**
- Speculative multi-action: ~51% fewer LLM calls
- RAG knowledge substrate (docs, demos, traces)
- Capability-based device matching
- Formal concurrency safety

**Limitations:**
- Galaxy: "Active Development" — advanced device types, monitoring, performance optimization "In Development"
- Cross-device collaboration "Not Supported" in UFO²
- Mobile limited to Android
- Windows-only for UFO²

**VYOM Relevance:** Speculative execution pattern, DAG-based planning, RAG for tool knowledge, AIP protocol design.

---

### 6. OpenClaw
**Repo:** [openclaw/openclaw](https://github.com/openclaw/openclaw)
**Architecture Doc:** [agent-runtime-architecture.md](https://github.com/openclaw/openclaw/blob/main/docs/agent-runtime-attempt-loop.md)

**Architecture:**
- Built-in agent runtime under `src/agents/` (`@openclaw/agent-core`)
- Attempt loop, model selection, provider normalization, compaction, transcript wiring, session persistence
- Plugin SDK with resource manifests in `package.json`

**Key Features:**
- Resource manifests for extensions, skills, prompts, themes
- Runtime selection policy (built-in "openclaw", legacy aliases)
- Model runtime generations (snapshots, fork mutable stores)
- Compute workers: `WorkerTaskPool` with CPU admission limits

**Limitations:**
- Plugins must use documented SDK entrypoints (no `src/**` imports)
- `"auto"` selection never chooses harness based on provider/model prefix
- 3-minute local worker deadline for context reads
- Retries on superseded generations don't replay model requests/tools
- `@earendil-works/pi-tui` third-party dependency

**VYOM Relevance:** Plugin SDK architecture, resource manifests, compute worker pools, generation snapshots.

---

### 7. UI-TARS
**Repo:** [bytedance/UI-TARS](https://github.com/bytedance/UI-TARS)
**Paper:** [arXiv:2501.12326](https://arxiv.org/html/2501.12326v1)

**Architecture:**
- RL-trained vision-language model
- "Advanced reasoning enabled by reinforcement learning"

**Key Features:**
- Three prompt templates: `COMPUTER_USE`, `MOBILE_USE`, `GROUNDING`
- Desktop actions: clicks, drag, shortcuts, text input, scroll
- Mobile actions: `long_press`, `open_app`, `press_home`, `press_back`
- OSWorld: 42.5%, ScreenSpotPro: 61.6%, Poki games: 100% (14 titles)
- Inference-time scaling

**Limitations:**
- "Potentially be misused for unauthorized access"
- "Substantial computational resources"
- "Hallucination... inaccurate descriptions, misidentify GUI elements"
- "Not specifically optimized for game-based scenarios"

**VYOM Relevance:** Grounding prompt template, mobile actions taxonomy, RL approach for computer use.

---

### 8. Model Context Protocol (MCP)
**Standard:** [modelcontextprotocol.io](https://modelcontextprotocol.io)
**Python SDK:** [github.com/modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk)

**Architecture:**
- JSON-RPC 2.0 over stdio/HTTP
- Resources, Tools, Prompts primitives
- Agent ↔ Server communication standard

**VYOM Relevance:** VYOM's `connectors/mcp.py` already exists. Must extend to support agent-to-agent via MCP.

---

### 9. Agent-to-Agent (A2A) Protocol
**Repo:** [a2aproject/A2A](https://github.com/a2aproject/A2A)

**Architecture:**
- JSON-RPC 2.0 over HTTP(S)
- Agent Cards for discovery (capabilities, connection info)
- Opaque agents collaborate without exposing internal state
- Sync request/response, streaming (SSE), async push notifications
- Text, files, structured JSON data exchange

**VYOM Relevance:** Natural fit for VYOM's multi-agent orchestrator. Implement Agent Cards for tool/workflow discovery.

---

### 10. Benchmark Environments

| Benchmark | Focus | Tasks | Status |
|-----------|-------|-------|--------|
| **WebArena** | Realistic web environments | E-commerce, CMS, social, forums | Active |
| **WebArena-Infinity** | Evolving environments | Continuous evaluation | Active |
| **VisualWebArena** | Multimodal visual tasks | Visual reasoning | Active |
| **TheAgentCompany** | Corporate workflows | Simulated company | Active |
| **BrowserGym** | Browser interaction | MiniWoB++, WebShop | Active |
| **OSWorld** | Desktop OS interaction | Ubuntu VM, 369 tasks | Active |
| **SWE-bench** | Software engineering | Real GitHub issues | Active |

**VYOM Target:** Build regression suite using WebArena/BrowserGym for browser, OSWorld for desktop, custom for workflows.

---

## Identified Architectural Gaps (Opportunities for VYOM)

| Gap | Current State | VYOM Opportunity |
|-----|---------------|------------------|
| **Local-first + cloud hybrid** | Most require cloud APIs | VYOM already local-first; add optional cloud |
| **Deterministic-first execution** | Most default to LLM for everything | VYOM's compiler + verified tools lead |
| **True sandboxing** | browser-use: guards not sandboxes | VYOM: isolate browser/computer in containers/VMs |
| **Apache 2.0 ecosystem** | Skyvern AGPL, others MIT | VYOM: full Apache 2.0, no viral deps |
| **Unified browser + desktop** | UFO: Windows only; browser-use: web only | VYOM: cross-platform browser + computer |
| **Workflow-as-code + visual builder** | Skyvern: no-code only; UFO: DAG only | VYOM: both, interconvertible |
| **Model-agnostic router** | Most hardcode OpenAI/Anthropic | VYOM: unified provider interface |
| **Durable execution** | LangGraph/Temporal only | VYOM: SQLite WAL + worker pool already |
| **Security-first** | browser-use: debug port exposed | VYOM: RBAC, audit logs, prompt-injection detection |
| **Extensible plugin SDK** | OpenClaw: good but complex | VYOM: simpler manifests, sandboxed execution |

---

## Measurable Engineering Targets for VYOM

Based on competitive baseline:

| Metric | Baseline (Best Competitor) | VYOM Target | Rationale |
|--------|---------------------------|-------------|-----------|
| **Median execution latency (deterministic browser)** | Stagehand ~2s/action | **≤1s/action** | Extension architecture + accessibility tree |
| **Model calls per task (workflow)** | UFO 51% reduction via speculation | **≥60% reduction** | Deterministic tools + speculative planning |
| **Token consumption (repeated workflows)** | OpenHands baseline | **≥50% lower** | Workflow compilation + caching |
| **Task completion (controlled regression)** | WebArena 15.5% (OpenHands) | **≥95%** | Deterministic tools + verification |
| **Recovery success rate** | Not published | **≥90%** | Checkpointing + retry policies |
| **Unauthorized side effects** | browser-use: secrets exposure | **Zero** | Sandbox + trust boundaries |
| **Concurrent task throughput** | OpenHands: 1 Docker/task | **≥10x** | Shared browser pool + async workers |
| **Cold start (browser session)** | Playwright ~3-5s | **≤1s** | Persistent sessions + connection pooling |

---

## Source References

1. OpenHands: [arXiv:2407.16741](https://arxiv.org/html/2407.16741v3), [GitHub](https://github.com/OpenHands/openhands)
2. browser-use: [arXiv:2511.19477](https://arxiv.org/html/2511.19477v1), [GitHub](https://github.com/browser-use/browser-use)
3. Skyvern: [GitHub](https://github.com/skyvern-ai/skyvern)
4. Stagehand: [GitHub](https://github.com/browserbase/stagehand)
5. Microsoft UFO: [GitHub](https://github.com/microsoft/UFO), [arXiv:2402.07939](https://arxiv.org/html/2402.07939v5)
6. OpenClaw: [GitHub](https://github.com/openclaw/openclaw), [Architecture](https://github.com/openclaw/openclaw/blob/main/docs/agent-runtime-architecture.md)
7. UI-TARS: [GitHub](https://github.com/bytedance/UI-TARS), [arXiv:2501.12326](https://arxiv.org/html/2501.12326v1)
8. A2A Protocol: [GitHub](https://github.com/a2aproject/A2A)
9. WebArena: [webarena.dev](https://webarena.dev)
10. VYOM Repository: [Angrajkarn/VYOM](https://github.com/Angrajkarn/VYOM)
