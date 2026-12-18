# VYOM Documentation

Welcome to **VYOM** (Sanskrit: व्योम, "sky/space") — an open-source, local-first, model-agnostic autonomous agent operating system that executes complex multi-step tasks across browsers, desktop applications, terminals, APIs, and files through natural language instructions — with verifiable outcomes, durable execution, and enterprise-grade security.

## Quick Links

- [Installation](/getting-started/installation.md)
- [Quick Start](/getting-started/quickstart.md)
- [Configuration](/getting-started/configuration.md)
- [Docker Deployment](/getting-started/docker.md)

## Architecture Overview

VYOM is built as a modular, extensible platform with clear separation of concerns:

- **Core Runtime**: FastAPI + SQLite with async workers
- **Planner**: Local compiler + LLM fallback with parallel execution
- **Model Router**: Dynamic multi-provider routing (OpenAI, Anthropic, Ollama, Gemini)
- **Browser Engine**: Hybrid strategies (Playwright → CDP → a11y → Vision)
- **Computer Engine**: Cross-platform desktop automation (Linux/Windows/macOS)
- **Verification**: Dual-layer (deterministic + LLM judge)
- **Recovery**: Checkpointing, retries, replanning
- **Memory**: 6-layer system with hybrid retrieval

## Connectors

Pre-built integrations for popular services:

- [Gmail](connectors/gmail.md) - OAuth2, messages, labels, attachments
- [GitHub](connectors/github.md) - Repos, issues, PRs, Actions, search
- [Google Drive](connectors/drive.md) - Files, folders, permissions, search
- [Google Calendar](connectors/calendar.md) - Events, free/busy, ACL, webhooks

## Frontend

Modern three-pane workspace built with Next.js 15, React Flow, xterm.js

## Security First

- Prompt injection detection (40+ patterns)
- Audit logging with hash chaining
- Plugin sandboxing (in-process + subprocess)
- Secret management (file/env/Vault)

## Quick Start

```bash
# Clone and install
git clone https://github.com/Angrajkarn/VYOM.git
cd VYOM
pip install -r requirements.txt
playwright install chromium

# Start backend
python -m apps.api.main

# Start frontend (separate terminal)
cd apps/web && npm install && npm run dev
```

Visit `http://localhost:3000` to access the workspace.

## License

Apache 2.0 - see [LICENSE](../LICENSE) for details.