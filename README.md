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
- **Self-healing Selectors** with automatic fallback on DOM changes
- **Screenshot Diff Detection** for visual verification
- **Shadow DOM & iframe** support
- **Network Interception** & request/response capture

### 🖥️ Desktop Automation (Computer Use)
- **Cross-platform**: Linux (AT-SPI2), Windows (UIA), macOS (AX API)
- **Input Simulation**: click, type, drag, scroll, key press, hotkeys
- **Screen Capture** with multiple backends (mss, pillow, gnome-screenshot, grim)
- **Vision Model Fallback** for visual grounding
- **Accessibility Tree** navigation

### 🔌 Integrations (Pre-built Connectors)
| Connector | Capabilities | Auth |
|-----------|-------------|------|
| **Gmail** | read, send, search, labels, attachments | OAuth2 |
| **GitHub** | repos, issues, PRs, Actions, search, files | Bearer token |
| **Google Drive** | files, folders, permissions, search, upload/download | OAuth2 |
| **Google Calendar** | events, calendars, free/busy, ACL | OAuth2 |
| **GitHub** | repos, issues, PRs, Actions, search | Bearer token |

### 🛡️ Security & Compliance
- **Prompt Injection Detection**: 40+ patterns across 9 attack types
- **Security Guard**: Network/filesystem allowlists, resource limits, approval gates
- **Audit Logger**: Immutable logs with SHA-256 hash chaining
- **Plugin Sandbox**: In-process + subprocess isolation with resource limits
- **Secret Management**: Multiple providers (file, env, Vault) with encryption
- **Network Controls**: Allowlist/denylist with CIDR support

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
│   └── agent-core/    # Core orchestration
├── packages/scheduler/  # Scheduler, cron, event bus
├── packages/security/   # Security guard, audit, injection, sandbox, secrets
├── packages/plugin-sdk/  # Plugin system
├── connectors/         # Pre-built integrations
│   ├── gmail/
│   ├── github/
│   ├── drive/
│   └── calendar/
├── packages/scheduler/  # Scheduler, cron, event bus
├── packages/security/   # Security guard, audit, injection, sandbox, secrets
├── packages/plugin-sdk/  # Plugin system
├── packages/agent-core/  # Core orchestration
├── connectors/         # Pre-built integrations
│   ├── gmail/
│   ├── github/
│   ├── drive/
│   └── calendar/
├── packages/scheduler/   # Scheduler, cron, event bus
├── packages/security/    # Security guard, audit, injection, sandbox, secrets
├── packages/plugin-sdk/  # Plugin system
├── packages/agent-core/  # Core orchestration
├── connectors/          # Pre-built integrations
├── infrastructure/      # Docker, k8s, terraform
├── apps/api/            # FastAPI entry point
├── apps/web/            # Next.js 15 frontend
├── tests/               # Unit, integration, e2e tests
└── docs/                # Documentation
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

# 3. Configure environment
cp .env.example .env
# Edit .env with your API keys (see Configuration section)

# 4. Start backend
python -m apps.api.main
# → API at http://localhost:8080/docs

# 5. Frontend (separate terminal)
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

### Environment Configuration

```bash
# Copy example and configure
cp .env.example .env

# Required for cloud models
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

# Optional local models
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Database
VYOM_DB=./vyom.db

# Logging
VYOM_LOG_LEVEL=INFO
```

### Model Providers

| Provider | Configuration |
|----------|---------------|
| **OpenAI / Compatible** | `VYOM_OPENAI_URL`, `VYOM_OPENAI_KEY`, `VYOM_OPENAI_MODEL` |
| **Anthropic** | `VYOM_ANTHROPIC_URL`, `VYOM_ANTHROPIC_KEY`, `VYOM_ANTHROPIC_MODEL` |
| **Local (Ollama)** | `VYOM_OLLAMA_URL`, `VYOM_OLLAMA_MODEL` |
| **Google Gemini** | `VYOM_GEMINI_URL`, `VYOM_GEMINI_KEY`, `VYOM_GEMINI_MODEL` |

---

## 🎯 Usage Examples

### Basic Task Execution

```python
from packages.agent_core import create_agent_core
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode

# Define tools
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

### Workflow Definition (JSON)

```json
{
  "name": "Daily Competitor Research",
  "description": "Research competitors and generate daily report",
  "trigger": {"type": "schedule", "cron_expression": "0 6 * * *"},
  "variables": {"competitors": ["OpenAI", "Anthropic", "Google"]},
  "steps": [
    {"id": "step_1", "tool": "research", "config": {"query": "AI funding 2024"}, "depends_on": []},
    {"id": "step_2", "tool": "extract", "config": {"selector": ".funding-data"}, "depends_on": ["step_1"]},
    {"id": "step_3", "tool": "transform", "depends_on": ["step_1"]},
    {"id": "step_4", "tool": "file", "config": {"path": "report_{{date}}.md"}, "depends_on": ["step_2"]}
  ]
}
```

---

## 🐳 Docker Deployment (Production)

### Services
| Service | Port | Description |
|---------|------|-------------|
| `vyom-api` | 8080 | FastAPI backend + WebSocket |
| `vyom-web` | 3000 | Next.js frontend |
| `vyom-db` | 5432 | PostgreSQL (or SQLite) |
| `vyom-redis` | 6379 | Redis for caching/sessions |
| `vyom-temporal` | 7233 | Temporal for durable workflows |

### Deployment

```bash
# Build images
docker compose build

# Start services
docker compose up -d

# View logs
docker compose logs -f

# Scale workers
docker compose up -d --scale vyom-worker=3
```

### Kubernetes (Production)

```bash
# Apply manifests
kubectl apply -f infrastructure/k8s/

# Check status
kubectl get pods -n vyom

# Scale workers
kubectl scale deployment vyom-worker --replicas=5
```

---

## 🔧 Configuration Reference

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

### Security Configuration

```bash
# Network controls
VYOM_NETWORK_ALLOWLIST=api.openai.com,api.anthropic.com
VYOM_NETWORK_DENYLIST=192.168.1.0/24

# Filesystem
VYOM_FILESYSTEM_ROOTS=/app/data,/tmp/vyom

# Approval gates
VYOM_REQUIRE_APPROVAL_FOR=research,file,desktop

# Secrets
ENCRYPTION_KEY=base64-encoded-32-byte-key
```

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=packages --cov-report=html --cov-fail-under=80

# Run specific test modules
pytest tests/test_planner.py -v
pytest tests/test_browser.py -v
pytest tests/test_memory.py -v

# E2E tests (requires running services)
pytest tests/e2e/ -v
```

### Test Coverage Targets
| Component | Target |
|-----------|--------|
| Core packages | ≥ 80% |
| Planner | ≥ 85% |
| Browser engine | ≥ 75% |
| Memory engine | ≥ 80% |

---

## 🔧 Development Setup

```bash
# Install dev dependencies
pip install -e ".[dev]"
npm install -g prettier

# Pre-commit hooks
pre-commit install

# Run linting
ruff check .
ruff format --check .

# Type checking
mypy packages/

# Run tests
pytest tests/ -v
```

---

## 🔒 Security

### Reporting Vulnerabilities
Email: **security@vyom.dev** (PGP key available)

### Security Features
- Prompt injection detection (40+ patterns)
- Network allowlist/denylist
- Filesystem sandboxing
- Secret redaction in logs
- Audit logging with hash chaining
- Plugin sandboxing (subprocess isolation)

### Security Contacts
- **Security Email**: security@vyom.dev
- **PGP Key**: Available on request

---

## 📊 Monitoring & Observability

### Metrics (Prometheus)
```
vyom_tasks_total{status="completed"} 1234
vyom_tasks_total{status="failed"} 12
vyom_step_duration_seconds_bucket{le="1"} 450
vyom_model_calls_total{model="gpt-4o-mini"} 15000
vyom_active_tasks 3
```

### Health Checks
```
GET /health     # Liveness
GET /ready      # Readiness
GET /metrics    # Prometheus metrics
```

---

## 🤝 Contributing

1. **Fork** the repository
2. **Create** feature branch: `git checkout -b feature/amazing-feature`
3. **Commit** changes: `git commit -m 'Add amazing feature'`
4. **Push** branch: `git push origin feature/amazing-feature`
5. **Open** Pull Request

### Development Setup
```bash
# Install dev dependencies
pip install -e ".[dev]"
npm install -g prettier

# Pre-commit hooks
pre-commit install

# Run linting
ruff check .
mypy packages/

# Run tests
pytest tests/ -v
```

### Code Style
- **Python**: Ruff (linting), Ruff Format (formatting), MyPy (type checking)
- **TypeScript**: ESLint + Prettier, strict mode
- **Commits**: Conventional Commits

---

## 📄 License

Apache 2.0 - see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

Inspired by and built upon the work of:
- **OpenHands** - Agent runtime patterns
- **browser-use** - Browser automation
- **Skyvern** - Vision-based automation
- **Stagehand** - Browser automation framework
- **Microsoft UFO** - Desktop automation
- **OpenClaw** - Plugin architecture
- **Microsoft UFO** - Desktop automation
- **OpenClaw** - Plugin architecture

Built with: **FastAPI**, **Next.js**, **Playwright**, **React Flow**, **xterm.js**, **Zustand**, **Tailwind CSS**

---

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/Angrajkarn/VYOM/issues)
- **Discussions**: [GitHub Discussions](https://github.com/Angrajkarn/VYOM/discussions)
- **Security**: security@vyom.dev (PGP key available)
- **Discord**: [VYOM Community](https://discord.gg/vyom)

---

<div align="center">
  <strong>VYOM</strong> — Your autonomous agent operating system.<br>
  Built for developers, by developers. 🚀
</div>