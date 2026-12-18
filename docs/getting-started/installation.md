# Installation

## Prerequisites

- **Python 3.12+**
- **Node.js 22+**
- **Docker** (optional, for containerized deployment)
- **Playwright Chromium** (for browser automation)
- **Git**

## Quick Installation

```bash
# Clone repository
git clone https://github.com/Angrajkarn/VYOM.git
cd VYOM

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Install frontend dependencies
cd apps/web && npm install && cd ../..

# Start backend
python -m apps.api.main

# Start frontend (in separate terminal)
cd apps/web && npm run dev
```

## Development Setup

```bash
# Install development dependencies
pip install -e ".[dev]"
npm install -g prettier

# Install pre-commit hooks
pre-commit install

# Run linting
ruff check .
mypy packages/

# Run tests
pytest tests/ -v
```

## Docker Installation

```bash
# Build and start all services
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

## System Requirements

### Minimum
- **CPU**: 2 cores
- **RAM**: 4 GB
- **Disk**: 5 GB free space

### Recommended
- **CPU**: 4+ cores
- **RAM**: 16 GB
- **Disk**: 20 GB free space (for browser profiles, caches, models)

### GPU (Optional)
- NVIDIA GPU with CUDA for local model acceleration
- 8 GB+ VRAM for 7B-13B models

## Environment Configuration

Copy the example environment file and configure:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```bash
# Model providers (at least one required)
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

# Or use local models
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Database
VYOM_DB=./vyom.db

# Optional: Connectors
GMAIL_CREDENTIALS_FILE=./credentials.json
GITHUB_TOKEN=ghp_...
```

## Verification

```bash
# Test backend
curl http://localhost:8080/health

# Test frontend
open http://localhost:3000

# Run tests
pytest tests/ -v
```

## Troubleshooting

### Playwright Issues
```bash
# Reinstall browsers
playwright install --with-deps chromium
```

### Port Conflicts
```bash
# Change ports in .env or docker-compose.yml
VYOM_API_PORT=8081
VYOM_WEB_PORT=3001
```

### Permission Issues (Linux/macOS)
```bash
# Fix permissions
chmod +x scripts/*.sh
sudo chown -R $USER:$USER ~/.cache/playwright
```

## Next Steps

- [Quick Start](/getting-started/quickstart.md) - Run your first task
- [Configuration](/getting-started/configuration.md) - Detailed configuration options
- [Docker Deployment](/getting-started/docker.md) - Production deployment