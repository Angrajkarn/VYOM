# Configuration

Complete reference for all VYOM configuration options.

## Environment Variables

### Model Providers

#### OpenAI / Compatible (OpenAI, Together, Groq, OpenRouter, DeepSeek)
```bash
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini
```

#### Anthropic (Claude)
```bash
VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=sk-ant-...
VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022
```

#### Local Models (Ollama)
```bash
VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b
```

#### Google Gemini
```bash
VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
VYOM_GEMINI_KEY=your-key
VYOM_GEMINI_MODEL=gemini-1.5-flash
```

### Database
```bash
# SQLite (default)
VYOM_DB=./vyom.db

# PostgreSQL (production)
VYOM_DB=postgresql://user:pass@localhost:5432/vyom
```

### Redis (Caching/Sessions)
```bash
REDIS_URL=redis://localhost:6379
```

### Logging
```bash
VYOM_LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR
```

## Connector Credentials

### Gmail / Google (OAuth2)
1. Create project in [Google Cloud Console](https://console.cloud.google.com)
2. Enable Gmail API, Drive API, Calendar API
3. Create OAuth 2.0 credentials
4. Download as `credentials.json`
```bash
GMAIL_CREDENTIALS_FILE=./credentials.json
GMAIL_TOKEN_FILE=./token_gmail.json

DRIVE_CREDENTIALS_FILE=./credentials.json
DRIVE_TOKEN_FILE=./token_drive.json

CALENDAR_CREDENTIALS_FILE=./credentials.json
CALENDAR_TOKEN_FILE=./token_calendar.json
```

### GitHub
```bash
GITHUB_TOKEN=ghp_your-personal-access-token
```

## Security Configuration

```bash
# Encryption key for secrets (generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
ENCRYPTION_KEY=your-base64-key

# Network controls
VYOM_NETWORK_ALLOWLIST=api.openai.com,api.anthropic.com
VYOM_NETWORK_DENYLIST=192.168.1.0/24

# Filesystem
VYOM_FILESYSTEM_ROOTS=/app/data,/tmp/vyom
```

## Execution Modes

Control planner behavior:
```bash
# Default: balanced (local + LLM)
VYOM_DEFAULT_MODE=balanced

# Modes:
# ultra_fast      - Deterministic only, no LLM
# balanced        - Local compiler + LLM for planning
# deep_reasoning  - Extended LLM reasoning
# research        - Multi-source research
# computer_use    - Desktop/browser automation
# fully_local     - Only local models
# cost_optimized  - Minimize API costs
```

## Connector-Specific

### Gmail
```bash
GMAIL_CREDENTIALS_FILE=./credentials.json
GMAIL_TOKEN_FILE=./token_gmail.json
```

### GitHub
```bash
GITHUB_TOKEN=ghp_your-token
```

### Google Drive
```bash
DRIVE_CREDENTIALS_FILE=./credentials.json
DRIVE_TOKEN_FILE=./token_drive.json
```

### Google Calendar
```bash
CALENDAR_CREDENTIALS_FILE=./credentials.json
CALENDAR_TOKEN_FILE=./token_calendar.json
```

### GitHub
```bash
GITHUB_TOKEN=ghp_your-token
```

## Docker Compose Override

Create `docker-compose.override.yml` for local development:

```yaml
services:
  api:
    environment:
      - VYOM_LOG_LEVEL=DEBUG
      - VYOM_DB=/data/vyom.db
    volumes:
      - ./config:/config:ro
      - ./data:/data
    ports:
      - "8080:8080"

  web:
    ports:
      - "3000:3000"
    volumes:
      - ./apps/web:/app
      - /app/node_modules
```

## Full Example `.env`

```bash
# =============================================================================
# MODEL PROVIDERS
# =============================================================================
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=sk-ant-...
VYOM_ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

VYOM_OLLAMA_URL=http://localhost:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

VYOM_GEMINI_URL=https://generativelanguage.googleapis.com
VYOM_GEMINI_KEY=...
VYOM_GEMINI_MODEL=gemini-1.5-flash

# =============================================================================
# DATABASE & CACHE
# =============================================================================
VYOM_DB=./vyom.db
REDIS_URL=redis://localhost:6379

# =============================================================================
# LOGGING
# =============================================================================
VYOM_LOG_LEVEL=INFO

# =============================================================================
# CONNECTORS
# =============================================================================
GMAIL_CREDENTIALS_FILE=./credentials.json
GMAIL_TOKEN_FILE=./token_gmail.json

DRIVE_CREDENTIALS_FILE=./credentials.json
DRIVE_TOKEN_FILE=./token_drive.json

CALENDAR_CREDENTIALS_FILE=./credentials.json
CALENDAR_TOKEN_FILE=./token_calendar.json

GITHUB_TOKEN=ghp_...

# =============================================================================
# SECURITY
# =============================================================================
ENCRYPTION_KEY=your-base64-key
VYOM_AUDIT_LOG_PATH=./logs/audit.log

# =============================================================================
# EXECUTION MODE
# =============================================================================
VYOM_DEFAULT_MODE=balanced
```