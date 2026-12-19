#!/usr/bin/env bash
# VYOM - Zero-Config Setup Script
# Run this once after cloning: ./scripts/setup.sh
# Or: curl -fsSL https://raw.githubusercontent.com/Angrajkarn/VYOM/main/scripts/setup.sh | bash

set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log() { echo -e "${BLUE}[SETUP]${NC} $*"; }
success() { echo -e "${GREEN}✓${NC} $*"; }
warn() { echo -e "${YELLOW}⚠${NC} $*"; }
error() { echo -e "${RED}✗${NC} $*"; }

# Detect OS
OS="$(uname -s)"
ARCH="$(uname -m)"

log "🚀 VYOM Zero-Config Setup"
log "OS: $OS $ARCH"

# Check requirements
check_requirements() {
    log "Checking requirements..."

    # Python 3.12+
    if ! command -v python3.12 &> /dev/null; then
        if command -v python3.11 &> /dev/null; then
            warn "Python 3.11 found (3.12 recommended)"
        else
            error "Python 3.12+ required. Install from python.org"
            exit 1
        fi
    else
        success "Python $(python3 --version)"
    fi

    # Node 22+
    if ! command -v node &> /dev/null; then
        error "Node.js 22+ required. Install from nodejs.org"
        exit 1
    fi
    NODE_VER=$(node -v | cut -d'v' -f2 | cut -d'.' -f1)
    if [ "$NODE_VER" -lt 20 ]; then
        warn "Node $NODE_VER detected. Node 22+ recommended."
    else
        success "Node $(node -v)"
    fi

    # Docker check
    if command -v docker &> /dev/null; then
        success "Docker $(docker --version | cut -d' ' -f3)"
    else
        warn "Docker not found. Some features unavailable."
    fi

    # Docker Compose
    if docker compose version &> /dev/null; then
        success "Docker Compose available"
    elif command -v docker-compose &> /dev/null; then
        success "Docker Compose available"
    else
        warn "Docker Compose not found"
    fi

    # Playwright
    if command -v playwright &> /dev/null; then
        success "Playwright installed"
    else
        warn "Playwright not installed. Run: playwright install chromium"
    fi
}

# Setup Python environment
setup_python() {
    log "Setting up Python environment..."

    if [ ! -d ".venv" ]; then
        log "Creating virtual environment..."
        python3 -m venv .venv
    fi

    source .venv/bin/activate

    log "Upgrading pip..."
    pip install --upgrade pip --quiet

    log "Installing Python dependencies..."
    pip install --upgrade pip --quiet
    pip install -r requirements.txt --quiet
    pip install -e ".[dev]" --quiet

    success "Python environment ready"
}

# Setup frontend
setup_frontend() {
    log "Setting up frontend..."
    cd apps/web

    if [ ! -d "node_modules" ]; then
        log "Installing npm dependencies..."
        npm ci --prefer-offline --no-audit 2>/dev/null || npm ci
    fi

    if ! command -v playwright &> /dev/null; then
        log "Installing Playwright..."
        npx playwright install --with-deps chromium 2>/dev/null || true
    fi

    cd ..
    success "Frontend ready"
}

# Create .env if missing
create_env() {
    if [ ! -f .env ]; then
        log "Creating .env from template..."
        cat > .env << 'EOF'
# VYOM Configuration
VYOM_LOG_LEVEL=INFO
VYOM_DB=./vyom.db
VYOM_LOG_LEVEL=INFO

# Model Providers (add your keys)
# VYOM_OPENAI_URL=https://api.openai.com/v1
# VYOM_OPENAI_KEY=sk-...
# VYOM_OPENAI_MODEL=gpt-4o-mini

# VYOM_ANTHROPIC_URL=https://api.anthropic.com
# VYOM_ANTHROPIC_KEY=sk-ant-...
# VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# VYOM_OLLAMA_URL=http://localhost:11434
# VYOM_OLLAMA_MODEL=llama3.1:8b

# VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
# VYOM_GEMINI_KEY=
# VYOM_GEMINI_MODEL=gemini-1.5-flash

# Connectors
GMAIL_CREDENTIALS_FILE=./credentials.json
GITHUB_TOKEN=
DRIVE_CREDENTIALS_FILE=./credentials.json
CALENDAR_CREDENTIALS_FILE=./credentials.json

# Security
ENCRYPTION_KEY=

# Redis
REDIS_URL=redis://localhost:6379/0

# PostgreSQL (optional)
# DATABASE_URL=postgresql://user:pass@localhost:5432/vyom
EOF
        success "Created .env template (add your API keys)"
    else
        success ".env already exists"
    fi
}

# Install pre-commit hooks
setup_git_hooks() {
    log "Setting up Git hooks..."

    cat > .git/hooks/pre-commit << 'EOF'
#!/usr/bin/env bash
# Pre-commit hook - runs on every commit

set -e

echo "🔍 Running pre-commit checks..."

# 1. Format check
echo "🔍 Checking formatting..."
ruff format --check . || {
    echo "❌ Formatting issues found. Run: ruff format ."
    exit 1
done

# 2. Lint
ruff check . || {
    echo "❌ Lint errors found. Run: ruff check --fix ."
    exit 1
}

# 3. Type check
echo "🔍 Type checking..."
mypy packages --ignore-missing-imports || {
    echo "❌ Type errors found"
    exit 1
}

# 3. Quick tests
echo "🧪 Running quick tests..."
python -m pytest tests/test_planner.py tests/test_model_router.py -x -q --tb=short 2>/dev/null || {
    echo "❌ Tests failed"
    exit 1
}

echo "✅ Pre-commit checks passed"
EOF
    chmod +x .git/hooks/pre-commit
    success "Git hooks installed"
}

# Create .env.example
create_env_example() {
    cat > .env.example << 'EOF'
# VYOM Configuration
# Copy to .env and fill in your values

# ============================================================
# MODEL PROVIDERS (at least one required)
# ============================================================

# OpenAI / Compatible (OpenAI, Together, Groq, OpenRouter, DeepSeek)
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-your-key-here
VYOM_OPENAI_MODEL=gpt-4o-mini

# Anthropic (Claude)
VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=
VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# Local Models (Ollama)
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Google Gemini
VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
VYOM_GEMINI_KEY=
VYOM_GEMINI_MODEL=gemini-1.5-flash

# ============================================================
# DATABASE & CACHE
# ============================================================
VYOM_DB=./vyom.db
REDIS_URL=redis://localhost:6379/0

# PostgreSQL (production)
# DATABASE_URL=postgresql://user:pass@localhost:5432/vyom

# Redis
REDIS_URL=redis://localhost:6379/0

# ============================================================
# CONNECTORS
# ============================================================
# Gmail / Google
GMAIL_CREDENTIALS_FILE=./credentials.json
GMAIL_TOKEN_FILE=./token_gmail.json

# Google Drive
DRIVE_CREDENTIALS_FILE=./credentials.json
DRIVE_TOKEN_FILE=./token_drive.json

# Google Calendar
CALENDAR_CREDENTIALS_FILE=./credentials.json
CALENDAR_TOKEN_FILE=./token_calendar.json

# GitHub
GITHUB_TOKEN=

# ============================================================
# SECURITY
# ============================================================
# Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ENCRYPTION_KEY=

# Audit logging
VYOM_AUDIT_LOG_PATH=./logs/audit.log

# ============================================================
# OPTIONAL: Local Models
# ============================================================
# VYOM_OLLAMA_URL=http://localhost:11434
# VYOM_OLLAMA_MODEL=llama3.1:8b

# ============================================================
# LOGGING
# ============================================================
VYOM_LOG_LEVEL=INFO
VYOM_LOG_FILE=./logs/vyom.log
EOF

# Main function
main() {
    echo -e "\n${BLUE}╔═══════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║         🚀 VYOM Zero-Config Setup                  ║${NC}"
    echo -e "${BLUE}╚═══════════════════════════════════════════════════╝${NC}"
    echo

    check_requirements
    setup_python
    setup_frontend
    create_env
    setup_git_hooks
    create_env_example

    echo
    echo -e "${GREEN}╔═══════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║  ✅ VYOM Setup Complete!                          ║${NC}"
    echo -ne "${GREEN}║  Edit .env with your API keys, then run:         ║${NC}\n"
    echo -e "${GREEN}║                                                    ║${NC}"
    echo -e "${GREEN}║    ${YELLOW}source .venv/bin/activate${NC}                        ║${NC}"
    echo -e "${GREEN}║    ${YELLOW}python -m apps.api.main${NC}                        ║${NC}"
    echo -e "${GREEN}║                                                    ║${NC}"
    echo -e "${GREEN}║  Or with Docker: ${YELLOW}docker compose up -d${NC}              ║${NC}"
    echo -e "${GREEN}╚═══════════════════════════════════════════════════╝${NC}"
    echo
    echo -e "${BLUE}Frontend: ${YELLOW}cd apps/web && npm run dev${NC} (http://localhost:3000)"
    echo -e "${BLUE}API:      ${YELLOW}http://localhost:8080/docs${NC}"
    echo -e "${BLUE}Frontend: ${YELLOW}http://localhost:3000${NC}"
    echo
}

main "$@"