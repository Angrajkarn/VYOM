# Docker Deployment

Deploy VYOM using Docker Compose for production or development.

## Quick Start

```bash
# Build and start all services
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

## Services

| Service | Port | Description |
|---------|------|-------------|
| API | 8080 | FastAPI backend + WebSocket |
| Web | 3000 | Next.js frontend |
| Redis | 6379 | Caching & sessions |
| PostgreSQL* | 5432 | Production database (optional) |
| Temporal* | 7233/8233 | Durable workflows (optional) |

*Optional services - uncomment in compose.yaml

## Production Deployment

### 1. Prepare Environment

```bash
# Copy and configure environment
cp .env.example .env
# Edit .env with your API keys and secrets

# Create required directories
mkdir -p data logs config checkpoints plugins
```

### 2. SSL/TLS (Production)

For HTTPS, use a reverse proxy (nginx, Traefik, Caddy):

```yaml
# docker-compose.yml addition
services:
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

### 3. Build and Deploy

```bash
# Build images
docker compose build

# Start production
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Scale workers (if needed)
docker compose up -d --scale api=3
```

## Environment-Specific Configs

### Development
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up
```

### Production
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### CI/CD
```bash
# Build images
docker compose build

# Run tests in containers
docker compose run --rm api pytest tests/
docker compose run --rm web npm test
```

## Data Persistence

### Volumes
```yaml
volumes:
  vyom-data:      # SQLite DB, checkpoints, plugins
  vyom-logs:      # Application logs
  vyom-redis:     # Redis persistence
  vyom-postgres:  # PostgreSQL data (optional)
```

### Backup
```bash
# Backup SQLite
docker compose exec api sqlite3 /data/vyom.db .dump > backup.sql

# Backup volumes
docker run --rm -v vyom-data:/data -v $(pwd):/backup alpine tar czf /backup/vyom-data.tar.gz -C /data .
```

## Scaling

### Horizontal Scaling (API)
```bash
# Scale API workers
docker compose up -d --scale api=3

# With load balancer (nginx)
services:
  nginx:
    image: nginx:alpine
    ports: ["80:80", "443:443"]
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

### Worker Configuration
```yaml
# docker-compose.yml
services:
  api:
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: '2'
          memory: 2G
        reservations:
          cpus: '1'
          memory: 1G
```

## Monitoring

### Health Checks
```bash
# API health
curl http://localhost:8080/health

# Redis
docker compose exec redis redis-cli ping

# Database
docker compose exec api sqlite3 /data/vyom.db "PRAGMA integrity_check;"
```

### Logging
```bash
# View logs
docker compose logs -f api
docker compose logs -f web

# Structured logging (JSON)
docker compose logs --no-color api | jq .
```

## Updates

```bash
# Pull latest images
docker compose pull

# Rebuild and restart
docker compose up -d --build

# Zero-downtime (with load balancer)
docker compose up -d --no-deps --build api
```

## Troubleshooting

### Container Won't Start
```bash
# Check logs
docker compose logs api

# Inspect container
docker compose exec api bash

# Check resources
docker stats
```

### Database Issues
```bash
# Reset database (DESTRUCTIVE)
docker compose down -v
docker compose up -d
```

### Permission Issues
```bash
# Fix permissions
docker compose exec api chown -R vyom:vyom /app/data /app/logs
```

## Security

### Secrets Management
```bash
# Use Docker secrets (Swarm mode)
echo "your-secret" | docker secret create vyom_openai_key -

# Or use environment file (not committed)
docker compose --env-file .env.prod up -d
```

### Network Security
```yaml
services:
  api:
    networks:
      - internal
  web:
    networks:
      - internal
      - external
  redis:
    networks:
      - internal

networks:
  internal:
    internal: true
  external:
```

## Backup Strategy

### Automated Backups
```bash
#!/bin/bash
# backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
docker run --rm -v vyom-data:/data -v $(pwd)/backups:/backup alpine \
  tar czf /backup/vyom_${DATE}.tar.gz -C /data .
```

### Schedule (cron)
```cron
# Daily at 2 AM
0 2 * * * /path/to/backup.sh
```

## Rollback

```bash
# Rollback to previous image
docker compose down
docker tag vyom/api:previous vyom/api:latest
docker compose up -d
```

## Next Steps

- [Configuration](/getting-started/configuration.md) - Full configuration reference
- [Architecture](/architecture/overview.md) - System design
- [Security](/security/overview.md) - Security best practices