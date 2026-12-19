# VYOM - Autonomous Agent Operating System

<p align="center">
  <img src="https://img.shields.io/badge/version-0.1.0-blue.svg" alt="Version"/>
  <img src="https://img.shields.io/badge/license-Apache%202.0-green.svg" alt="License"/>
  <img src="https://img.shields.io/badge/python-3.12+-blue.svg" alt="Python"/>
  <img src="https://img.shields.io/badge/node-22+-green.svg" alt="Node.js"/>
  <img src="https://img.shields.io/badge/license-Apache%202.0-orange.svg" alt="License"/>
  <img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"/>
  <img src="https://img.shields.io/badge/coverage-80%25+-brightgreen.svg" alt="Coverage"/>
  <img src="https://img.shields.io/badge/docker-ready-blue.svg" alt="Docker"/>
  <img src="https://img.shields.io/badge/kubernetes-ready-blue.svg" alt="Kubernetes"/>
</p>

<p align="center">
  <strong>VYOM</strong> (Sanskrit: व्योम, "sky/space") — An open-source, local-first, model-agnostic autonomous agent operating system that executes complex multi-step tasks across browsers, desktop applications, terminals, APIs, and files through natural language instructions — with verifiable outcomes, durable execution, and enterprise-grade security.
</p>

---

## 🌟 Core Capabilities

### 🤖 Core Agent Capabilities
| Capability | Description |
|------------|-------------|
| **Structured Planner** | Hybrid local compiler + LLM fallback with parallel execution groups |
| **Model Router** | Dynamic model selection across OpenAI, Anthropic, Ollama, Gemini + compatibles |
| **Hybrid Browser Engine** | Strategy chain: Playwright DOM → CDP → Accessibility Tree → Vision → Computer Use |
| **Verification Agent** | Dual-layer (deterministic + LLM judge) for every action |
| **Recovery Agent** | 6 strategies: retry, alt selector, alt strategy, checkpoint restore, skip, replan |
| **Multi-Layer Memory** | Working, episodic, semantic, procedural, preference, app_state with RRF retrieval |

### 🌐 Browser Automation
- **Strategy Chain**: Playwright DOM → CDP → Accessibility Tree → Vision → Computer Use
- **Self-healing Selectors** with automatic fallback
- **Screenshot Diff Detection** for visual verification
- **Shadow DOM & iframe** support

### 🖥️ Desktop Automation (Computer Use)
- **Cross-platform**: Linux (AT-SPI2), Windows (UIA), macOS (AX API)
- **Input Simulation**: click, type, drag, scroll, key press, hotkeys
- **Screen Capture** with multiple backends (mss, pillow, gnome-screenshot, grim, screencapture)
- **Vision Model Fallback** for visual grounding

### 🎬 Media Engine (NEW)
| Module | Capabilities |
|--------|--------------|
| **Photo Editor** | Filters, transforms, batch processing, watermarks, thumbnails, format conversion |
| **Video Editor** | Transcode, trim, concat, extract frames/audio, subtitles, GIF creation, thumbnails |
| **Audio Processor** | Convert, trim, concat, volume, speed, normalize, silence removal, waveforms |

### 🔌 Integrations (Pre-built Connectors)
| Connector | Capabilities | Auth |
|-----------|-------------|------|
| **Gmail** | read, send, search, labels, attachments | OAuth2 |
| **GitHub** | repos, issues, PRs, Actions, search | Bearer token |
| **Google Drive** | files, folders, permissions, search, upload/download | OAuth2 |
| **Google Calendar** | events, calendars, free/busy, ACL, webhooks | OAuth2 |

### 🛡️ Security & Compliance
- **Prompt Injection Detection**: 40+ patterns across 9 attack types
- **Security Guard**: Network/filesystem allowlists, resource limits, approval gates
- **Audit Logger**: Immutable logs with SHA-256 hash chaining
- **Plugin Sandbox**: In-process + subprocess isolation with resource limits
- **Secret Management**: Multiple providers (file, env, Vault) with encryption

### 📅 Scheduling & Events
- Cron-based schedules with timezone support
- Event bus with wildcard subscriptions and JSONPath filters
- Webhook triggers with signature verification
- Event-driven workflow triggers

### 🎨 Visual Workflow Builder
- React Flow-based drag-and-drop editor
- Node types: trigger, tool, condition, loop, variable, transform, notification
- Parallel execution groups, variables, conditionals, loops
- Import/export JSON workflows

### 🖥️ Modern Frontend (Next.js 15)
- Three-pane workspace: sidebar, main canvas, right panel
- Real-time execution timeline with WebSocket streaming
- Live browser view, terminal (xterm.js), file explorer, logs, tool inspector
- Dark/light themes, keyboard shortcuts, responsive design

---

## 🏗 Architecture

```
VYOM/
├── apps/
│   ├── api/           # FastAPI backend + WebSocket server
│   ├── web/           # Next.js 15 frontend
│   └── desktop/       # Tauri desktop app (planned)
├── packages/
│   ├── shared/        # Core types, contracts, schemas
│   ├── agent-core/    # Orchestration, planner, executor
│   ├── model-router/  # Multi-provider model routing
│   ├── planner/       # Structured planner (local + LLM)
│   ├── browser-engine/# Hybrid browser automation
│   ├── computer-engine/# Cross-platform desktop automation
│   ├── verification/  # Dual-layer verification
│   ├── recovery/      # Recovery agent + checkpoints
│   ├── memory-engine/ # Multi-layer memory + retrieval
│   ├── scheduler/     # Scheduler, cron, event bus
│   ├── security/      # Guard, audit, injection, sandbox, secrets
│   ├── plugin-sdk/    # Plugin manifest, registry, sandbox
│   ├── media-engine/  # Photo, video, audio processing
│   ├── agent-core/    # Core orchestration
│   ├── scheduler/     # Scheduler, cron, event bus
│   ├── security/      # Guard, audit, injection, sandbox, secrets
│   ├── plugin-sdk/    # Plugin manifest, registry, sandbox
│   ├── media-engine/  # Photo, video, audio processing
│   ├── agent-core/    # Core orchestration
│   ├── scheduler/     # Scheduler, cron, event bus
├── connectors/        # Pre-built integrations
│   ├── gmail/
│   ├── github/
│   ├── drive/
│   └── calendar/
├── packages/scheduler/# Scheduler, cron, event bus
├── packages/security/ # Security guard, audit, injection, sandbox, secrets
├── packages/plugin-sdk/ # Plugin system
├── packages/agent-core/  # Core orchestration
├── connectors/        # Pre-built integrations
│   ├── gmail/
│   ├── github/
│   ├── drive/
│   └── calendar/
├── packages/scheduler/  # Scheduler, cron, event bus
├── packages/security/  # Security guard, audit, injection, sandbox, secrets
├── packages/plugin-sdk/  # Plugin system
├── packages/agent-core/  # Core orchestration
├── connectors/        # Pre-built integrations
├── infrastructure/    # Docker, k8s, terraform
├── apps/api/          # FastAPI entry point
├── apps/web/          # Next.js 15 frontend
└── tests/             # Unit, integration, e2e tests
```

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.12+**
- **Node.js 22+**
- **Docker** (optional, for containerized deployment)

### Quick Start

```bash
# 1. Clone repository
git clone https://github.com/Angrajkarn/VYOM.git
cd VYOM

# 2. Backend setup
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium

# 3. Frontend setup
cd apps/web && npm install && cd ../..

# 5. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 6. Start backend
python -m apps.api.main
# → API at http://localhost:8080/docs

# 5. Start frontend (separate terminal)
cd apps/web && npm install && npm run dev
# → Frontend at http://localhost:3000
```

### Docker Deployment (Production)

```bash
# Build and start all services
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

---

## 🔧 Configuration

### Model Providers

```bash
# OpenAI / Compatible (Together, Groq, OpenRouter, DeepSeek)
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

# Anthropic
VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=sk-ant-...
VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# Local (Ollama)
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Google Gemini
VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
VYOM_GEMINI_KEY=...
VYOM_GEMINI_MODEL=gemini-1.5-flash
```

### Connectors Configuration

```bash
# Gmail / Google
GMAIL_CREDENTIALS_FILE=./credentials.json
GMAIL_TOKEN_FILE=./token_gmail.json

# GitHub
GITHUB_TOKEN=ghp_...

# Google Drive
DRIVE_CREDENTIALS_FILE=./credentials.json
DRIVE_TOKEN_FILE=./token_drive.json

# Google Calendar
CALENDAR_CREDENTIALS_FILE=./credentials.json
CALENDAR_TOKEN_FILE=./token_calendar.json
```

---

## 🎯 Usage Examples

### Basic Task Execution

```python
from packages.agent_core import create_agent_core
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode

tools = {
    "research": ToolSpec(
        name="research",
        description="Research approved URLs",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"urls": {"type": "array"}}},
        output_schema={"type": "object"},
    ),
    "count": ToolSpec(
        name="count",
        description="Count words, lines, characters",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object"},
        output_schema={"type": "object"},
        deterministic=True,
    ),
}

# Create agent
agent = create_agent_core(tools=tools)
await agent.initialize()

# Create and execute plan
plan = await agent.create_plan(
    objective="Research 10 AI companies and count total employees",
    source="",
    mode=ExecutionMode.RESEARCH,
)

result = await agent.execute_plan(plan, tool_executor=my_executor)
```

### Media Processing Examples

```python
from packages.media_engine import create_media_processor

# Photo processing
processor = create_media_processor()
result = await processor.photo.process(
    "input.jpg",
    {"resize": {"width": 800}, "filters": ["grayscale", "sharpen"]}
)

# Video processing
result = await processor.video.transcode(
    "input.mp4",
    "output.mp4",
    {"codec": "h264", "crf": 23, "preset": "medium"}
)

# Audio processing
result = await processor.audio.convert(
    "input.wav",
    "output.mp3",
    {"bitrate": "192k", "sample_rate": 44100}
)
```

---

## 🐳 Docker Deployment (Production)

```bash
# Build and start all services
docker compose up -d

# View logs
docker compose logs -f

# Scale workers
docker compose up -d --scale vyom-worker=3
```

### Services
| Service | Port | Description |
|---------|------|-------------|
| API | 8080 | FastAPI backend + WebSocket |
| Web | 3000 | Next.js frontend |
| PostgreSQL | 5432 | Primary database |
| Redis | 6379 | Cache & sessions |
| Temporal | 7233 | Durable workflows (optional) |

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=packages --cov-report=html --cov-fail-under=80

# E2E tests (requires running services)
pytest tests/e2e/ -v
```

---

## 🔒 Security

- **Prompt Injection Detection**: 40+ patterns
- **Network Allowlist/Denylist**: Domain/IP control
- **Filesystem Sandboxing**: Path restrictions
- **Audit Logging**: SHA-256 hash chaining
- **Secret Management**: Encrypted storage, Vault integration
- **Plugin Sandbox**: Subprocess isolation with resource limits

---

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit changes: `git commit -m 'Add amazing feature'`
4. Push branch: `git push origin feature/amazing-feature`
5. Open Pull Request

### Development Setup
```bash
pip install -e ".[dev]"
npm install -g prettier
pre-commit install
```

---

## 📄 License

Apache 2.0 - see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

Inspired by: OpenHands, browser-use, Skyvern, Stagehand, Microsoft UFO, OpenClaw

Built with: **FastAPI**, **Next.js**, **Playwright**, **React Flow**, **xterm.js**, **Zustand**, **Tailwind CSS**

---

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/Angrajkarn/VYOM/issues)
- **Discussions**: [GitHub Discussions](https://github.com/Angrajkarn/VYOM/discussions)
- **Security**: security@vyom.dev (PGP key available)

---

<div align="center">
  <strong>VYOM</strong> — Your autonomous agent operating system.<br>
  Built for developers, by developers. 🚀
</div>