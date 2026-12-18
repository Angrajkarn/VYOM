# Development Setup

Guide to setting up VYOM for development.

## Prerequisites

- **Python 3.12+**
- **Node.js 22+**
- **Docker** (optional, for containerized development)
- **Playwright** browsers
- **Git**

## Quick Start

```bash
# Clone repository
git clone https://github.com/Angrajkarn/VYOM.git
cd VYOM

# Backend setup
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e ".[dev]"

# Install Playwright browsers
playwright install chromium

# Frontend setup
cd apps/web && npm install && cd ../..

# Start development servers
# Terminal 1: Backend
python -m apps.api.main

# Terminal 2: Frontend
cd apps/web && npm run dev
```

## Development Tools

### Code Quality
```bash
# Linting
ruff check .
ruff check --fix .

# Type checking
mypy packages/

# Formatting
ruff format .
```

### Testing
```bash
# All tests
pytest tests/ -v

# Specific test file
pytest tests/test_planner.py -v

# With coverage
pytest tests/ --cov=packages --cov-report=html

# Watch mode
pytest tests/ -v --watch
```

### Pre-commit Hooks
```bash
# Install
pre-commit install

# Run manually
pre-commit run --all-files
```

## IDE Configuration

### VS Code (Recommended)
```json
// .vscode/settings.json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/.venv/bin/python",
  "python.linting.enabled": true,
  "python.linting.ruffEnabled": true,
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": {
    "source.fixAll.ruff": "explicit",
    "source.organizeImports": "explicit"
  },
  "typescript.tsdk": "apps/web/node_modules/typescript/lib",
  "editor.codeActionsOnSave": {
    "source.fixAll.eslint": "explicit"
  }
}
```

### PyCharm
- Set Python interpreter to `.venv/bin/python`
- Enable Ruff: Settings → Tools → External Tools → Ruff
- Enable MyPy: Settings → Languages → Python → MyPy

## Project Structure

```
VYOM/
├── apps/
│   ├── api/           # FastAPI backend
│   └── web/           # Next.js frontend
├── packages/
│   ├── shared/        # Shared types & contracts
│   ├── agent-core/    # Orchestration
│   ├── planner/       # Planning engine
│   ├── model-router/  # Model routing
│   ├── browser-engine/# Browser automation
│   ├── computer-engine/# Desktop automation
│   ├── verification/  # Verification agent
│   ├── recovery/      # Recovery agent
│   ├── memory-engine/ # Memory system
│   ├── scheduler/     # Scheduling
│   ├── security/      # Security & audit
│   └── plugin-sdk/    # Plugin framework
├── connectors/        # Pre-built integrations
├── apps/api/          # FastAPI entry point
├── apps/web/          # Next.js frontend
├── infrastructure/    # Docker, k8s, terraform
├── docs/              # Documentation
└── tests/             # Test suite
```

## Running Tests

```bash
# All tests
pytest tests/ -v

# Specific categories
pytest tests/test_planner.py -v
pytest tests/test_model_router.py -v
pytest tests/test_browser.py -v

# With coverage
pytest tests/ --cov=packages --cov-report=term-missing

# Parallel execution
pytest tests/ -n auto
```

## Debugging

### Backend Debugging
```python
# In VS Code launch.json
{
  "type": "python",
  "request": "launch",
  "name": "Debug API",
  "module": "apps.api.main",
  "cwd": "${workspaceFolder}",
  "env": {
    "VYOM_LOG_LEVEL": "DEBUG"
  }
}
```

### Frontend Debugging
```bash
# In browser dev tools
# React DevTools for component inspection
# Network tab for API calls
# Console for errors
```

### Remote Debugging (Docker)
```dockerfile
# Dockerfile.debug
FROM vyom/backend:latest
RUN pip install debugpy
CMD ["python", "-m", "debugpy", "--listen", "0.0.0.0:5678", "--wait-for-client", "-m", "apps.api.main"]
```

## Environment Variables

### Development .env
```bash
# Copy and customize
cp .env.example .env

# Required for development
VYOM_LOG_LEVEL=DEBUG
VYOM_DB=./vyom.db

# Model providers (at least one)
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Optional: Cloud providers
# VYOM_OPENAI_KEY=sk-...
# VYOM_ANTHROPIC_KEY=sk-ant-...
```

## Git Workflow

### Branch Naming
```
feature/description     # New feature
fix/description         # Bug fix
docs/description        # Documentation
refactor/description    # Refactoring
test/description        # Test improvements
```

### Commit Messages
```
type(scope): description

Types:
  feat:     New feature
  fix:      Bug fix
  docs:     Documentation
  style:    Formatting
  refactor: Code restructuring
  test:     Tests
  chore:    Maintenance

Example:
feat(planner): add parallel execution groups
fix(browser): fix selector healing on dynamic content
docs(api): add connector documentation
```

### Pull Request Process
1. Create feature branch from `main`
2. Make changes with tests
3. Run linting and tests locally
4. Push and create PR
5. CI passes → Review → Merge

## Troubleshooting

### Common Issues

**Playwright not found**
```bash
playwright install chromium
playwright install-deps chromium
```

**Port already in use**
```bash
# Kill process on port 8080
lsof -ti:8080 | xargs kill -9

# Or change port in .env
VYOM_API_PORT=8081
```

**Module not found**
```bash
# Reinstall in development mode
pip install -e .
```

**Database locked**
```bash
# Remove lock file
rm vyom.db-wal vyom.db-shm
```

**Frontend build fails**
```bash
cd apps/web
rm -rf node_modules package-lock.json
npm install
```

### Performance Issues
```bash
# Profile backend
python -m cProfile -o profile.stats -m apps.api.main
# Analyze: python -m pstats profile.stats

# Profile frontend
npm run build --profile
```

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs:
1. Lint & type check
2. Backend tests
3. Frontend tests
4. Build Docker images
5. Security scan (Trivy, Bandit)
6. Deploy on release

## Useful Commands

```bash
# Reset database
rm vyom.db && python -m apps.api.main

# Clear caches
rm -rf .pytest_cache .mypy_cache .ruff_cache

# Update dependencies
pip install --upgrade -r requirements.txt
cd apps/web && npm update

# Generate docs
mkdocs build --strict
mkdocs serve
```

## Getting Help

- GitHub Issues: Bug reports, feature requests
- GitHub Discussions: Questions, ideas
- Documentation: `/docs` folder or mkdocs serve
- Code examples: `/examples` folder