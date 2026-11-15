# RealGen CRM Production Deployment Guide

## Overview

This guide covers deploying RealGen CRM to production using Docker and Docker Compose. The deployment includes a FastAPI backend, Next.js frontend, Redis cache/broker, and Celery workers.

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- PostgreSQL 16+ (managed service or self-hosted)
- Redis 7+ (included in docker-compose)
- Environment variables configured (see Configuration section)

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  Production Deployment                  │
├─────────────────────────────────────────────────────────┤
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │   Nginx/LB   │  │              │  │              │   │
│  └───────┬──────┘  │              │  │              │   │
│          │         │              │  │              │   │
│  ┌──────▼──────┐  │              │  │              │   │
│  │ Next.js Web │  │ FastAPI API  │  │ Celery Tasks │   │
│  │  (3000)     │  │   (8000)     │  │              │   │
│  └──────┬──────┘  └──────┬───────┘  └──────┬───────┘   │
│         │                 │                  │            │
│         └─────────────────┼──────────────────┘            │
│                           │                               │
│                    ┌──────▼──────┐                        │
│                    │   Redis     │                        │
│                    │   (6379)    │                        │
│                    └──────┬──────┘                        │
│                           │                               │
│                    ┌──────▼──────────┐                    │
│                    │   PostgreSQL    │                    │
│                    │   (Database)    │                    │
│                    └─────────────────┘                    │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

## Configuration

### 1. Environment Variables

Create a `.env` file in the project root with the following variables:

```bash
# Database
DATABASE_URI=postgresql+psycopg2://user:password@db-host:5432/realgen?sslmode=require

# Redis
REDIS_URL=redis://:password@redis-host:6379/0
CELERY_BROKER_URL=redis://:password@redis-host:6379/0
CELERY_RESULT_BACKEND=redis://:password@redis-host:6379/0
REDIS_PASSWORD=your-secure-redis-password

# Security
JWT_SECRET=your-very-secure-random-secret-key-min-32-chars
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7
COOKIE_SECURE=true
COOKIE_SAMESITE=strict
COOKIE_DOMAIN=yourdomain.com

# CORS
CORS_ORIGINS=["https://yourdomain.com","https://www.yourdomain.com"]

# AI Service
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxx
AI_MODEL_NAME=claude-3-5-sonnet-20241022
LLM_PROVIDER=anthropic

# WhatsApp Integration
MESSAGING_PROVIDER=whatsapp_cloud
WHATSAPP_API_TOKEN=your-whatsapp-business-token
WHATSAPP_PHONE_NUMBER_ID=your-phone-number-id
WHATSAPP_VERIFY_TOKEN=your-webhook-verification-token
WHATSAPP_APP_SECRET=your-app-secret

# Frontend
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
INTERNAL_API_URL=http://api:8000
```

### 2. Generate JWT Secret

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Deployment Steps

### Option 1: Docker Compose (Single Server)

#### Build Images

```bash
docker-compose -f docker-compose.production.yml build
```

#### Start Services

```bash
docker-compose -f docker-compose.production.yml up -d
```

#### Verify Deployment

```bash
# Check service status
docker-compose -f docker-compose.production.yml ps

# View logs
docker-compose -f docker-compose.production.yml logs -f api web celery_worker

# Test API health
curl https://api.yourdomain.com/api/v1/health

# Test Frontend
curl https://yourdomain.com
```

#### Stop Services

```bash
docker-compose -f docker-compose.production.yml down
```

### Option 2: Kubernetes (Multi-Server)

Kubernetes manifests should be created for production deployments across multiple nodes:

1. Create deployment manifests for each service
2. Use ConfigMaps for environment variables
3. Use Secrets for sensitive data
4. Implement ingress for routing
5. Enable horizontal pod autoscaling

### Option 3: Manual Docker

If not using Docker Compose:

```bash
# Create network
docker network create realgen_network

# Start Redis
docker run -d --name redis \
  -e REDIS_PASSWORD=your-password \
  --network realgen_network \
  redis:7-alpine

# Build and run API
docker build -t realgen-api:latest ./apps/api
docker run -d --name api \
  -e DATABASE_URI=postgresql+psycopg2://... \
  -e REDIS_URL=redis://redis:6379/0 \
  --network realgen_network \
  -p 8000:8000 \
  realgen-api:latest

# Build and run Frontend
docker build -t realgen-web:latest ./apps/web
docker run -d --name web \
  -e NEXT_PUBLIC_API_URL=https://api.yourdomain.com \
  --network realgen_network \
  -p 3000:3000 \
  realgen-web:latest
```

## Post-Deployment

### 1. Database Setup

```bash
# Connect to the API container
docker exec -it api bash

# Run database migrations (if using alembic)
# alembic upgrade head

# Seed demo data (optional)
# python seed.py
```

### 2. SSL/TLS Configuration

Use a reverse proxy (Nginx, Traefik) or cloud provider's certificate service:

```bash
# Example Nginx configuration
upstream api {
    server api:8000;
}

upstream web {
    server web:3000;
}

server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://api;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://web;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 3. Health Checks

```bash
# API Health
curl -s https://api.yourdomain.com/api/v1/health | jq .

# Frontend Health
curl -s https://yourdomain.com | head -c 100

# Redis Health
docker exec redis redis-cli ping

# Celery Workers
docker exec api celery -A app.workers.celery_app inspect active
```

### 4. Monitoring & Logs

```bash
# View real-time logs
docker-compose -f docker-compose.production.yml logs -f

# View specific service logs
docker-compose -f docker-compose.production.yml logs -f api

# Export logs to file
docker-compose -f docker-compose.production.yml logs > deployment.log
```

## Scaling

### Horizontal Scaling

To scale specific services:

```bash
# Scale API workers
docker-compose -f docker-compose.production.yml up -d --scale api=3

# Scale Celery workers
docker-compose -f docker-compose.production.yml up -d --scale celery_worker=2
```

### Load Balancing

Configure your reverse proxy (Nginx, HAProxy, etc.) to distribute traffic:

```
api.yourdomain.com → load balancer → api:1, api:2, api:3
```

## Backup & Recovery

### Database Backup

```bash
# Backup PostgreSQL
docker exec postgres pg_dump -U postgres realgen > backup.sql

# Restore from backup
docker exec -i postgres psql -U postgres < backup.sql
```

### Redis Backup

```bash
# Redis auto-saves to RDB file in volume
docker volume inspect realgen_redis_data
```

## Troubleshooting

### Service Won't Start

```bash
# Check logs
docker-compose -f docker-compose.production.yml logs api

# Verify environment variables
docker exec api env | grep -E "DATABASE|REDIS"

# Test database connection
docker exec api psql $DATABASE_URI
```

### High Memory Usage

```bash
# Check container stats
docker stats

# Limit memory in compose or restart with memory limits
docker-compose -f docker-compose.production.yml up -d
```

### Database Connection Issues

1. Verify `DATABASE_URI` is correct
2. Check network connectivity to database host
3. Verify database user permissions
4. Check SSL mode settings

### Redis Connection Issues

1. Verify `REDIS_URL` format
2. Check Redis password is correct
3. Verify Redis service is running: `docker ps | grep redis`
4. Test connection: `docker exec redis redis-cli ping`

## Security Checklist

- [ ] JWT_SECRET is strong and unique
- [ ] All secrets are in `.env` and not in code
- [ ] CORS_ORIGINS restricted to your domain
- [ ] COOKIE_SECURE=true and COOKIE_SAMESITE=strict
- [ ] Database user has limited permissions
- [ ] Redis requires authentication
- [ ] All traffic uses HTTPS/SSL
- [ ] Firewall restricts access to database and Redis
- [ ] No debug logging in production
- [ ] API docs disabled in production (optional)

## Rollback Plan

If deployment fails:

```bash
# Stop current deployment
docker-compose -f docker-compose.production.yml down

# Restore previous image version
docker pull realgen-api:v1.0.0
docker-compose -f docker-compose.production.yml up -d
```

## Performance Optimization

### API Optimization

- Use gunicorn with appropriate worker count (4-8 for 2CPU)
- Enable connection pooling for database
- Cache frequently accessed data in Redis
- Use CDN for static assets

### Frontend Optimization

- Next.js automatic code splitting
- Image optimization with next/image
- Static site generation for public pages
- Service workers for offline support

### Database Optimization

- Add indexes on frequently queried fields
- Implement query result caching
- Use connection pooling (PgBouncer)
- Regular VACUUM and ANALYZE

## Next Steps

1. Set up CI/CD pipeline for automated deployments
2. Configure monitoring and alerting (Prometheus, Grafana)
3. Implement automated backups
4. Set up disaster recovery procedures
5. Configure rate limiting and DDoS protection
6. Implement request logging and analysis

## Support

For issues or questions:
1. Check logs: `docker-compose -f docker-compose.production.yml logs`
2. Verify environment configuration
3. Test connectivity and permissions
4. Review deployment checklist above

---

**Last Updated:** 2024
**RealGen CRM Version:** 0.1.0
