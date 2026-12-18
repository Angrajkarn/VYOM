# Architecture Overview

VYOM is built as a modular, extensible platform with clear separation of concerns.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        VYOM Platform                             │
├─────────────────────────────────────────────────────────────────┤
│  Frontend (Next.js 15)                                          │
│  ┌─────────────┐ ┌────────────────────┐ ┌──────────────────┐   │
│  │ Left Sidebar│ │ Main Workspace     │ │ Right Workspace  │   │
│  │ Tasks,      │ │ Composer, Plan,    │ │ Browser, Terminal│   │
│  │ Workflows   │ │ Results, Timeline  │ │ Files, Logs      │   │
│  └─────────────┘ └────────────────────┘ └──────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│  API Layer (FastAPI + WebSocket)                                │
│  ┌──────────┐ ┌──────────┐ ┌─────────┐ ┌──────────┐           │
│  │ Tasks    │ │ Workflows│ │ Connectors│ Security  │           │
│  └──────────┘ └──────────┘ └─────────┘ └──────────┘           │
├─────────────────────────────────────────────────────────────────┤
│  Core Runtime (Agent Core)                                      │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │ Planner  │ │ Router   │ │ Executor │ │ Memory   │          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │ Verifier │ │ Recovery │ │ Scheduler│ │ Security │          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
├─────────────────────────────────────────────────────────────────┤
│  Infrastructure                                                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │ SQLite   │ │ Redis    │ │ Temporal │ │ Plugin   │          │
│  │ (WAL)    │ │ (Cache)  │ │ (WF)     │ │ SDK      │          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
└─────────────────────────────────────────────────────────────────┘
```

## Core Design Principles

### 1. Local-First
- Runs entirely on your machine
- No mandatory cloud dependencies
- Local models via Ollama supported

### 2. Model-Agnostic
- Unified provider interface
- Dynamic routing based on task/cost/capability
- Supports OpenAI, Anthropic, Ollama, Gemini, local models

### 3. Deterministic-First
- Local compiler handles known patterns
- LLM only for ambiguous planning
- Verification on every step

### 4. Durable Execution
- SQLite WAL for persistence
- Checkpointing at each step
- Crash recovery with replay

### 5. Security-First
- Prompt injection detection
- Capability-based permissions
- Sandboxed tool execution
- Audit logging with hash chaining

## Module Overview

| Package | Responsibility |
|---------|----------------|
| `shared` | Core types, contracts, schemas |
| `agent-core` | Orchestration, planning, execution |
| `planner` | Local compiler + LLM planner |
| `model-router` | Multi-provider model routing |
| `browser-engine` | Hybrid browser automation |
| `computer-engine` | Cross-platform desktop automation |
| `verification` | Deterministic + LLM judge |
| `recovery` | Checkpointing, retries, replanning |
| `memory-engine` | 6-layer memory with RRF |
| `scheduler` | Cron, event bus, webhooks |
| `security` | Guard, audit, injection, sandbox |
| `plugin-sdk` | Extensibility framework |
| `connectors` | Pre-built integrations |

## Data Flow

```
User Input → Task Composer → Planner → Execution Plan (DAG)
                                    ↓
                            Executor (parallel groups)
                                    ↓
                            Verifier (per step)
                                    ↓
                            Recovery (on failure)
                                    ↓
                            Memory (store/retrieve)
                                    ↓
                            Results → Frontend (WebSocket)
```

## Deployment Topology

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│    API      │◀───▶│  Workers    │
│  (Next.js)  │     │  (FastAPI)  │     │  (x3+)      │
└─────────────┘     └──────┬──────┘     └─────────────┘
                           │
              ┌────────────┼────────────┐
                           ▼            ▼                    ▼
                    ┌──────────┐ ┌──────────┐ ┌──────────┐
                    │ SQLite   │ │ Redis    │ │ Temporal │
                    │ (WAL)    │ │ (Cache)  │ │ (Opt.)   │
                    └──────────┘ └──────────┘ └──────────┘
```

## Next Steps

- [Core Runtime](/architecture/core-runtime.md) - Agent core and planner
- [Browser Engine](/architecture/browser-engine.md) - Hybrid automation
- [Computer Engine](/architecture/computer-engine.md) - Desktop automation
- [Memory System](/architecture/memory.md) - Multi-layer memory
- [Scheduler](/architecture/scheduler.md) - Scheduling & events
- [Security](/security/overview.md) - Security architecture