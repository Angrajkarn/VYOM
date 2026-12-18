# Deployment Guide

Complete guide for deploying VYOM in various environments.

## Quick Start

```bash
# Using Docker Compose (recommended)
docker compose up -d

# Or with production overrides
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Prerequisites

- Docker 24+ and Docker Compose 2.20+
- 4GB+ RAM (8GB+ recommended)
- 10GB+ disk space
- Linux/macOS/Windows (WSL2)

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Nginx/Traefik │────▶│    VYOM API     │────▶│    PostgreSQL   │
│   (Reverse Proxy)│     │   (FastAPI)     │     │   (Optional)    │
└─────────────────┘     └────────┬────────┘     └─────────────────┘
                                 │
                    ┌────────────┴────────────┐
                    ▼                         ▼
              ┌───────────────┐       ┌───────────────┐
              │     Redis     │       │   Chromium    │
              │  (Sessions)   │       │  (Playwright) │
              └───────────────┘       └───────────────┘
```

## Environment Configuration

### Required Variables

```bash
# Database
DATABASE_URL=postgresql://user:pass@postgres:5432/vyom

# Redis
REDIS_URL=redis://redis:6379/0

# Model Providers (at least one required)
VYOM_OPENAI_URL=https://api.openai.com/v1
VYOM_OPENAI_KEY=sk-...
VYOM_OPENAI_MODEL=gpt-4o-mini

# Optional providers
VYOM_ANTHROPIC_URL=https://api.anthropic.com
VYOM_ANTHROPIC_KEY=sk-ant-...
VYOM_OLLAMA_URL=http://ollama:11434
VYOM_OLLAMA_MODEL=llama3.1:8b

# Security
ENCRYPTION_KEY=base64-encoded-32-byte-key
VYOM_AUDIT_LOG_PATH=/var/log/vyom/audit.log

# Connectors
GMAIL_CREDENTIALS_FILE=/config/credentials.json
GITHUB_TOKEN=ghp_...
```

### Production Secrets

```bash
# Generate encryption key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# Use Docker secrets
echo "your-secret" | docker secret create vyom_encryption_key -
```

## Docker Compose Files

### Base (docker-compose.yml)
```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8080:8080"
    environment:
      - VYOM_DB=postgresql://postgres:password@postgres:5432/vyom
      - VYOM_LOG_LEVEL=INFO
    depends_on:
      - postgres
      - redis
    volumes:
      - vyom-data:/data
      - vyom-logs:/logs
    restart: unless-stopped

  web:
    build: ./apps/web
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://api:8080
    depends_on:
      - api
    restart: unless-stopped

  postgres:
    image: postgres:16-alpine
    environment:
      - POSTGRES_DB=vyom
      - POSTGRES_USER=vyom
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
    volumes:
      - vyom-postgres:/var/lib/postgresql/data
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    volumes:
      - vyom-redis:/data
    restart: unless-stopped

volumes:
  vyom-data:
  vyom-logs:
  vyom-postgres:
```

### Production Override (docker-compose.prod.yml)
```yaml
version: '3.8'

services:
  api:
    environment:
      - VYOM_LOG_LEVEL=WARNING
      - VYOM_DB=postgresql://postgres:${POSTGRES_PASSWORD}@postgres:5432/vyom
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 4G
        replicas: 3
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3

  web:
    environment:
      - NEXT_PUBLIC_API_URL=https://api.yourdomain.com
    deploy:
      replicas: 2

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      - api
      - web
```

## Nginx Configuration

```nginx
# nginx.conf
events {
    worker_connections 1024;
}

http {
    upstream api {
        server api:8080;
    }
    
    upstream web {
        server web:3000;
    }
    
    server {
        listen 80;
        server_name yourdomain.com;
        return 301 https://$server_name$request_uri;
    }
    
    server {
        listen 443 ssl http2;
        server_name yourdomain.com;
        
        ssl_certificate /etc/nginx/certs/fullchain.pem;
        ssl_certificate_key /etc/nginx/certs/privkey.pem;
        
        location /api/ {
            proxy_pass http://api;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
        
        location / {
            proxy_pass http://web;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            
            # WebSocket support
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
        }
    }
}
```

## Kubernetes Deployment

### Namespace
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: vyom
```

### Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vyom-api
  namespace: vyom
spec:
  replicas: 3
  selector:
    matchLabels:
      app: vyom-api
  template:
    metadata:
      labels:
        app: vyom-api
    spec:
      containers:
      - name: api
        image: vyom/api:latest
        ports:
        - containerPort: 8080
        envFrom:
        - configMapRef:
            name: vyom-config
        - secretRef:
            name: vyom-secrets
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8080
          initialDelaySeconds: 10
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: vyom-api
  namespace: vyom
spec:
  selector:
    app: vyom-api
  ports:
  - port: 8080
    targetPort: 8080
  type: ClusterIP
```

### ConfigMap
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: vyom-config
  namespace: vyom
data:
  VYOM_LOG_LEVEL: "INFO"
  VYOM_DEFAULT_MODE: "balanced"
  VYOM_OLLAMA_URL: "http://ollama:11434"
  VYOM_OLLAMA_MODEL: "llama3.1:8b"
```

### Secret
```yaml
apiVersion: v1
kind: Secret
metadata:
  name: vyom-secrets
  namespace: vyom
type: Opaque
stringData:
  VYOM_OPENAI_KEY: "sk-..."
  VYOM_ANTHROPIC_KEY: "sk-ant-..."
  VYOM_GEMINI_KEY: "..."
  GITHUB_TOKEN: "ghp_..."
  POSTGRES_PASSWORD: "secure-password"
  ENCRYPTION_KEY: "base64-encoded-32-byte-key"
```

## Health Checks

```bash
# API health
curl http://localhost:8080/health
# {"alive": true}

# API readiness
curl http://localhost:8080/ready
# {"ready": true}

# Frontend
curl http://localhost:3000
```

## Monitoring

### Prometheus Metrics
```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'vyom-api'
    static_configs:
      - targets: ['api:8080']
```

### Key Metrics
- `vyom_tasks_completed_total`
- `vyom_tasks_failed_total`
- `vyom_step_duration_seconds`
- `vyom_model_calls_total`
- `vyom_tokens_total`
- `vyom_active_tasks`
- `vyom_queue_depth`

## Logging

### Structured Logging
```json
{
  "timestamp": "2024-01-15T10:30:00.123Z",
  "level": "INFO",
  "logger": "vyom.agent_core",
  "message": "Plan executed successfully",
  "plan_id": "abc123",
  "duration_ms": 1250,
  "steps_completed": 5
}
```

### Log Aggregation
```yaml
# Fluent Bit config
[SERVICE]
    Flush        5
    Log_Level    info
    Daemon       Off

[INPUT]
    Name              tail
    Path              /var/log/vyom/*.log
    Parser            json
    Tag               vyom.*

[OUTPUT]
    Name            elasticsearch
    Host            elasticsearch
    Port            9200
    Index           vyom-logs
    Type            _doc
```

## Backup & Restore

### Backup
```bash
#!/bin/bash
# backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
docker run --rm \
  -v vyom-data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/vyom_${DATE}.tar.gz -C /data .
```

### Restore
```bash
#!/bin/bash
# restore.sh
docker run --rm \
  -v vyom-data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar xzf /backup/vyom_20240115_020000.tar.gz -C /data
```

### Automated Backup (Cron)
```yaml
# CronJob
apiVersion: batch/v1
kind: CronJob
metadata:
  name: vyom-backup
  namespace: vyom
spec:
  schedule: "0 2 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: backup
            image: alpine
            command: ["/bin/sh", "-c", "tar czf /backup/vyom_$(date +\%Y\%m\%d_\%H\%M\%S).tar.gz -C /data ."]
            volumeMounts:
            - name: data
              mountPath: /data
            - name: backup
              mountPath: /backup
        restartPolicy: OnFailure
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: vyom-data
      - name: backup
        persistentVolumeClaim:
          claimName: vyom-backups
```

## Scaling

### Horizontal Scaling (API)
```bash
# Docker Compose
docker compose up -d --scale api=3

# Kubernetes
kubectl scale deployment vyom-api --replicas=5 -n vyom
```

### Vertical Scaling
```yaml
resources:
  limits:
    cpus: '4'
    memory: 8Gi
  requests:
    cpus: '2'
    memory: 2Gi
```

## Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| API won't start | Check `docker compose logs api` |
| Database connection failed | Verify PostgreSQL is running and credentials |
| Playwright errors | Run `playwright install-deps chromium` |
| Memory issues | Increase container memory limits |
| Port conflicts | Change ports in docker-compose.yml |

### Debug Commands
```bash
# View logs
docker compose logs -f api

# Execute commands in container
docker compose exec api bash

# Check database
docker compose exec postgres psql -U vyom -d vyom

# Check Redis
docker compose exec redis redis-cli INFO
```

## Security Checklist

- [ ] Change default passwords
- [ ] Use strong encryption key
- [ ] Enable TLS/SSL
- [ ] Configure firewall rules
- [ ] Enable audit logging
- [ ] Regular security updates
- [ ] Backup encryption keys
- [ ] Monitor audit logs
- [ ] Rotate secrets regularly
- [ ] Network segmentation