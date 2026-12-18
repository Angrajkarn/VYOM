# VYOM Documentation Summary

Complete documentation index for the VYOM Autonomous Agent Platform.

## Documentation Structure

```
docs/
├── SUMMARY.md                    # This file
├── README.md                     # Main project readme
├── CHANGELOG.md                  # Version history
├── getting-started/
│   ├── installation.md
│   ├── quickstart.md
│   ├── configuration.md
│   └── docker.md
├── architecture/
│   ├── overview.md
│   ├── core-runtime.md
│   ├── browser-engine.md
│   ├── computer-engine.md
│   ├── memory.md
│   ├── scheduler.md
│   ├── verification.md
│   ├── recovery.md
├── api/
│   ├── core-types.md
│   ├── planner.md
│   ├── model-router.md
│   ├── browser-engine.md
│   ├── memory.md
│   ├── scheduler.md
│   ├── agent-core.md
│   ├── verification.md
│   ├── recovery.md
│   ├── connector.md
│   ├── workflow.md
│   ├── agent-core.md
│   ├── memory.md
│   ├── plugin-sdk.md
├── connectors/
│   ├── overview.md
│   ├── gmail.md
│   ├── github.md
│   ├── drive.md
│   ├── calendar.md
├── frontend/
│   ├── overview.md
│   ├── workflow-builder.md
│   ├── workspace.md
├── connectors/
│   ├── gmail.md
│   ├── github.md
│   ├── drive.md
│   ├── calendar.md
├── examples/
│   ├── basic.md
│   ├── web-research.md
│   ├── file-processing.md
│   ├── desktop-automation.md
│   ├── calendar-automation.md
│   ├── github-automation.md
├── plugins/
│   ├── overview.md
│   ├── creating-tools.md
│   ├── creating-connectors.md
│   ├── sandbox.md
├── security/
│   ├── overview.md
│   ├── prompt-injection.md
│   ├── sandbox.md
├── scheduling/
│   ├── overview.md
│   ├── cron.md
│   ├── events.md
│   ├── webhooks.md
├── plugins/
│   ├── creating-tools.md
│   ├── creating-connectors.md
│   ├── sandbox.md
├── deployment/
│   ├── guide.md
├── contributing/
│   ├── setup.md
│   ├── style.md
│   ├── testing.md
│   ├── pr.md
├── examples/
│   ├── basic.md
│   ├── web-research.md
│   ├── file-processing.md
│   ├── desktop-automation.md
│   ├── calendar-automation.md
│   ├── github-automation.md
├── deployment/
│   ├── guide.md
├── CONTRIBUTING.md
├── CHANGELOG.md
└── LICENSE
```

## Quick Navigation

### Getting Started
- [Installation](/getting-started/installation.md) - System requirements and setup
- [Quick Start](/getting-started/quickstart.md) - Run your first task in 5 minutes
- [Configuration](/getting-started/configuration.md) - All configuration options
- [Docker Deployment](/getting-started/docker.md) - Containerized deployment

### Architecture
- [Overview](/architecture/overview.md) - System architecture overview
- [Core Runtime](/architecture/core-runtime.md) - Agent core, planner, router
- [Browser Engine](/architecture/browser-engine.md) - Hybrid browser automation
- [Computer Engine](/architecture/computer-engine.md) - Desktop automation
- [Memory System](/architecture/memory.md) - 6-layer memory architecture
- [Scheduler](/architecture/scheduler.md) - Cron, events, webhooks
- [Verification](/architecture/verification.md) - Dual-layer verification
- [Recovery](/architecture/recovery.md) - Checkpointing, retries, replanning

### API Reference
- [Core Types](/api/core-types.md) - Core type definitions
- [Planner](/api/planner.md) - Structured planner API
- [Model Router](/api/model-router.md) - Multi-provider routing
- [Browser Engine](/api/browser-engine.md) - Hybrid browser automation
- [Memory](/api/memory.md) - Multi-layer memory system
- [Scheduler](/api/scheduler.md) - Scheduling & events
- [Agent Core](/api/agent-core.md) - Agent orchestration
- [Verification](/api/verification.md) - Dual-layer verification
- [Recovery](/api/recovery.md) - Recovery agent & checkpoints
- [Connectors](/api/connector.md) - Connector framework
- [Workflow](/api/workflow.md) - Workflow engine
- [Agent Core](/api/agent-core.md) - Core orchestration
- [Memory](/api/memory.md) - Memory system API
- [Plugin SDK](/api/plugin-sdk.md) - Plugin development

### Connectors
- [Overview](/connectors/overview.md) - Connector framework
- [Gmail](/connectors/gmail.md) - Gmail API
- [GitHub](/connectors/github.md) - GitHub API
- [Google Drive](/connectors/drive.md) - Drive API
- [Calendar](/connectors/calendar.md) - Calendar API

### Frontend
- [Overview](/frontend/overview.md) - Three-pane workspace
- [Workflow Builder](/frontend/workflow-builder.md) - Visual editor
- [Workspace](/frontend/workspace.md) - Three-pane layout

### Examples
- [Basic](/examples/basic.md) - Simple tasks
- [Web Research](/examples/web-research.md) - Web scraping & research
- [File Processing](/examples/file-processing.md) - File operations
- [Desktop Automation](/examples/desktop-automation.md) - Computer use
- [Calendar Automation](/examples/calendar-automation.md) - Calendar tasks
- [GitHub Automation](/examples/github-automation.md) - GitHub operations

### Plugins
- [Overview](/plugins/overview.md) - Plugin system
- [Creating Tools](/plugins/creating-tools.md) - Tool development
- [Creating Connectors](/plugins/creating-connectors.md) - Connector development
- [Sandbox](/plugins/sandbox.md) - Plugin sandboxing

### Security
- [Overview](/security/overview.md) - Security architecture
- [Prompt Injection](/security/prompt-injection.md) - Injection detection
- [Sandbox](/security/sandbox.md) - Plugin sandboxing

### Deployment
- [Guide](/deployment/guide.md) - Docker, Kubernetes, production

### Contributing
- [Setup](/contributing/setup.md) - Development environment
- [Style](/contributing/style.md) - Code style guide
- [Testing](/contributing/testing.md) - Testing guidelines
- [Pull Requests](/contributing/pr.md) - PR process

## Quick Links

| Topic | Link |
|-------|------|
| Quick Start | [getting-started/quickstart.md](getting-started/quickstart.md) |
| Architecture | [architecture/overview.md](architecture/overview.md) |
| API Reference | [api/core-types.md](api/core-types.md) |
| Connectors | [connectors/overview.md](connectors/overview.md) |
| Frontend | [frontend/overview.md](frontend/overview.md) |
| Examples | [examples/basic.md](examples/basic.md) |
| Deployment | [deployment/guide.md](deployment/guide.md) |
| Security | [security/overview.md](security/overview.md) |
| Contributing | [contributing/setup.md](contributing/setup.md) |

## Quick Start Commands

```bash
# Clone and setup
git clone https://github.com/Angrajkarn/VYOM.git
cd VYOM
pip install -r requirements.txt
playwright install chromium

# Start backend
python -m apps.api.main

# Start frontend (separate terminal)
cd apps/web && npm install && npm run dev
```

## Support

- **Issues**: [GitHub Issues](https://github.com/Angrajkarn/VYOM/issues)
- **Discussions**: [GitHub Discussions](https://github.com/Angrajkarn/VYOM/discussions)
- **Security**: security@vyom.dev
- **Documentation**: [docs/](docs/)

## License

Apache 2.0 - See [LICENSE](../LICENSE) for details.