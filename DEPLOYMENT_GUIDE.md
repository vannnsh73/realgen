# RealGen CRM - Production Deployment Guide

## Phase 3: WhatsApp & AI Qualification - Deployment Strategy

This guide covers deploying the RealGen CRM application to production with containerization, CI/CD pipeline, and infrastructure setup.

---

## Table of Contents

1. [Pre-Deployment Checklist](#pre-deployment-checklist)
2. [Infrastructure Setup](#infrastructure-setup)
3. [Database Configuration](#database-configuration)
4. [Environment Configuration](#environment-configuration)
5. [Docker Build & Deployment](#docker-build--deployment)
6. [CI/CD Pipeline Setup](#cicd-pipeline-setup)
7. [Monitoring & Logging](#monitoring--logging)
8. [SSL/HTTPS Configuration](#ssltls-configuration)
9. [Deployment Platforms](#deployment-platforms)
10. [Post-Deployment](#post-deployment)

---

## Pre-Deployment Checklist

Before deploying to production, ensure:

### Application Readiness
- [ ] All tests pass locally (`pytest` for backend, tests for frontend)
- [ ] Seed data is configured for production
- [ ] API documentation is up-to-date (`/api/v1/docs`)
- [ ] Environment variables are properly configured
- [ ] Database migrations are tested

### Infrastructure Readiness
- [ ] Domain name is registered and DNS configured
- [ ] SSL/TLS certificates are ready (or set up Let's Encrypt)
- [ ] Database server is provisioned and accessible
- [ ] Redis cache is deployed and healthy
- [ ] Container registry (Docker Hub, ECR, GCR) is set up
- [ ] Monitoring tools are configured (Sentry, DataDog, etc.)

### Security Readiness
- [ ] JWT secret is securely generated and stored
- [ ] All API keys (Claude, WhatsApp) are in secure vaults
- [ ] Database credentials are not in code
- [ ] SSL/TLS is configured properly
- [ ] Rate limiting is enabled
- [ ] CORS origins are restricted to your domain
- [ ] Security headers are configured in Nginx

### Team Readiness
- [ ] Deployment runbooks are documented
- [ ] Team members know how to access logs
- [ ] Rollback procedures are documented
- [ ] Incident response plan is in place

---

## Infrastructure Setup

### Option 1: AWS (Recommended for Production)

#### Services Required:
- **ECS (Elastic Container Service)** - Run Docker containers
- **RDS (Relational Database Service)** - PostgreSQL database
- **ElastiCache** - Redis cache
- **ALB (Application Load Balancer)** - SSL/TLS termination
- **S3** - Store container images (via ECR)
- **Route 53** - DNS management
- **CloudWatch** - Logging and monitoring

#### Setup Steps:

```bash
# 1. Create ECR repository for images
aws ecr create-repository --repository-name realgen-api
aws ecr create-repository --repository-name realgen-web

# 2. Create RDS PostgreSQL instance
aws rds create-db-instance \
  --db-instance-identifier realgen-db \
  --db-instance-class db.t3.micro \
  --engine postgres \
  --master-username admin \
  --master-user-password [SECURE_PASSWORD] \
  --allocated-storage 20

# 3. Create ElastiCache Redis cluster
aws elasticache create-cache-cluster \
  --cache-cluster-id realgen-redis \
  --engine redis \
  --cache-node-type cache.t3.micro

# 4. Create VPC and security groups
aws ec2 create-security-group \
  --group-name realgen-sg \
  --description "RealGen CRM security group"
```

### Option 2: DigitalOcean (Cost-Effective)

#### Services Required:
- **App Platform** - Managed application hosting
- **Managed Databases** - PostgreSQL
- **Redis** - Managed cache
- **Spaces** - S3-compatible storage
- **DNS** - Domain management

#### Setup via DigitalOcean Dashboard:
1. Create App from GitHub/Container Registry
2. Add PostgreSQL database service
3. Add Redis cache service
4. Configure environment variables
5. Set up auto-deploy from GitHub

### Option 3: Google Cloud Platform (GCP)

#### Services Required:
- **Cloud Run** - Serverless container deployment
- **Cloud SQL** - PostgreSQL database
- **Memorystore** - Redis cache
- **Cloud Load Balancing** - SSL termination
- **Cloud Monitoring** - Logging and metrics

---

## Database Configuration

### PostgreSQL Setup

#### 1. Create Production Database

```bash
# Connect to PostgreSQL
psql -h your-db-host -U postgres

# Create database and user
CREATE DATABASE realgen_prod;
CREATE USER realgen_user WITH PASSWORD 'strong-secure-password';
GRANT CONNECT ON DATABASE realgen_prod TO realgen_user;
\c realgen_prod
GRANT ALL PRIVILEGES ON SCHEMA public TO realgen_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL PRIVILEGES ON TABLES TO realgen_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL PRIVILEGES ON SEQUENCES TO realgen_user;
```

#### 2. Initialize Schema

```bash
# Run FastAPI startup to initialize database schema
python app/main.py  # This runs lifespan context that calls init_db()
```

#### 3. Backup Strategy

```bash
# Daily backup
0 2 * * * pg_dump -h localhost -U realgen_user realgen_prod | gzip > /backups/realgen_$(date +\%Y\%m\%d).sql.gz

# Test restores weekly
pg_restore -U realgen_user -d realgen_test_restore /backups/realgen_latest.sql.gz
```

---

## Environment Configuration

### 1. Generate Secure Secrets

```bash
# Generate JWT secret
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Generate Redis password
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Generate database password
python -c "import secrets; print(secrets.token_urlsafe(16))"
```

### 2. Create `.env.production`

Use the provided `.env.production` template. Fill in:

```bash
# Critical values to configure:
JWT_SECRET=<secure-random-key>
POSTGRES_PASSWORD=<secure-random-password>
REDIS_PASSWORD=<secure-random-password>
ANTHROPIC_API_KEY=<from-console.anthropic.com>
WHATSAPP_API_TOKEN=<from-meta-business-platform>
WHATSAPP_PHONE_NUMBER_ID=<from-whatsapp-settings>
WHATSAPP_VERIFY_TOKEN=<secure-random-token>
WHATSAPP_APP_SECRET=<from-meta-app-settings>
CORS_ORIGINS=["https://yourdomain.com","https://www.yourdomain.com"]
```

### 3. Store in Platform Secrets Management

**AWS Secrets Manager:**
```bash
aws secretsmanager create-secret \
  --name realgen/production \
  --secret-string file://.env.production
```

**DigitalOcean App Platform:**
- Use dashboard to add env vars and encrypted secrets

**Google Cloud Secrets:**
```bash
gcloud secrets create realgen-env --data-file=.env.production
```

---

## Docker Build & Deployment

### 1. Build Docker Images Locally (Testing)

```bash
# Build API image
docker build -t realgen-api:latest ./apps/api

# Build Web image
docker build -t realgen-web:latest ./apps/web

# Test with docker-compose
docker-compose -f docker-compose.yml up -d

# Run tests
docker exec realgen-api pytest tests/
docker exec realgen-web npm run lint
```

### 2. Push to Container Registry

**AWS ECR:**
```bash
# Authenticate
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com

# Tag and push
docker tag realgen-api:latest [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
docker push [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest

docker tag realgen-web:latest [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-web:latest
docker push [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-web:latest
```

**Docker Hub:**
```bash
docker login
docker tag realgen-api:latest your-docker-user/realgen-api:latest
docker push your-docker-user/realgen-api:latest

docker tag realgen-web:latest your-docker-user/realgen-web:latest
docker push your-docker-user/realgen-web:latest
```

### 3. Deploy with Docker Compose

```bash
# Create .env file with production values
cp .env.production .env

# Pull latest images
docker-compose pull

# Start services
docker-compose up -d

# Check status
docker-compose ps
docker-compose logs -f

# Verify health
curl http://localhost:8000/api/v1/health
curl http://localhost:3000
```

---

## CI/CD Pipeline Setup

### GitHub Actions Workflow

Create `.github/workflows/deploy.yml`:

```yaml
name: Deploy to Production

on:
  push:
    branches:
      - main
  workflow_dispatch:

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  build-and-push:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    steps:
      - uses: actions/checkout@v3

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v2

      - name: Log in to Container Registry
        uses: docker/login-action@v2
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push API image
        uses: docker/build-push-action@v4
        with:
          context: ./apps/api
          push: true
          tags: |
            ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/api:${{ github.sha }}
            ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/api:latest

      - name: Build and push Web image
        uses: docker/build-push-action@v4
        with:
          context: ./apps/web
          push: true
          tags: |
            ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/web:${{ github.sha }}
            ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}/web:latest

  deploy:
    needs: build-and-push
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v3

      - name: Deploy to production
        env:
          DEPLOY_KEY: ${{ secrets.DEPLOY_KEY }}
          DEPLOY_HOST: ${{ secrets.DEPLOY_HOST }}
          DEPLOY_USER: ${{ secrets.DEPLOY_USER }}
        run: |
          mkdir -p ~/.ssh
          echo "$DEPLOY_KEY" > ~/.ssh/deploy_key
          chmod 600 ~/.ssh/deploy_key
          ssh-keyscan -H $DEPLOY_HOST >> ~/.ssh/known_hosts
          
          ssh -i ~/.ssh/deploy_key $DEPLOY_USER@$DEPLOY_HOST << 'EOF'
            cd /opt/realgen
            docker-compose pull
            docker-compose up -d
            docker-compose exec -T api pytest tests/
          EOF

      - name: Slack notification
        if: always()
        uses: slackapi/slack-github-action@v1
        with:
          payload: |
            {
              "text": "Deployment ${{ job.status }}",
              "blocks": [
                {
                  "type": "section",
                  "text": {
                    "type": "mrkdwn",
                    "text": "*Deployment ${{ job.status }}*\n${{ github.repository }}: ${{ github.ref }}"
                  }
                }
              ]
            }
        env:
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK }}
```

### GitLab CI/CD Pipeline

Create `.gitlab-ci.yml`:

```yaml
stages:
  - test
  - build
  - deploy

variables:
  DOCKER_TLS_CERTDIR: ""
  REGISTRY: registry.gitlab.com
  IMAGE_API: $REGISTRY/$CI_PROJECT_PATH/api
  IMAGE_WEB: $REGISTRY/$CI_PROJECT_PATH/web

test_backend:
  stage: test
  image: python:3.12
  script:
    - cd apps/api
    - pip install -r requirements.txt pytest pytest-asyncio
    - pytest tests/
  only:
    - merge_requests
    - main

build_api:
  stage: build
  image: docker:latest
  services:
    - docker:dind
  script:
    - docker login -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD $CI_REGISTRY
    - docker build -t $IMAGE_API:latest -t $IMAGE_API:$CI_COMMIT_SHA ./apps/api
    - docker push $IMAGE_API:latest
    - docker push $IMAGE_API:$CI_COMMIT_SHA
  only:
    - main

build_web:
  stage: build
  image: docker:latest
  services:
    - docker:dind
  script:
    - docker login -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD $CI_REGISTRY
    - docker build -t $IMAGE_WEB:latest -t $IMAGE_WEB:$CI_COMMIT_SHA ./apps/web
    - docker push $IMAGE_WEB:latest
    - docker push $IMAGE_WEB:$CI_COMMIT_SHA
  only:
    - main

deploy_production:
  stage: deploy
  image: alpine:latest
  script:
    - apk add --no-cache openssh-client
    - eval $(ssh-agent -s)
    - echo "$DEPLOY_KEY" | ssh-add -
    - mkdir -p ~/.ssh
    - ssh-keyscan -H $DEPLOY_HOST >> ~/.ssh/known_hosts
    - ssh -o StrictHostKeyChecking=no root@$DEPLOY_HOST "cd /opt/realgen && docker-compose pull && docker-compose up -d"
  only:
    - main
  when: manual
```

---

## Monitoring & Logging

### Application Logs

**CloudWatch (AWS):**
```bash
# View logs
aws logs tail /realgen/api --follow
aws logs tail /realgen/web --follow

# Set up log groups
aws logs create-log-group --log-group-name /realgen/api
aws logs create-log-group --log-group-name /realgen/web
```

**ELK Stack (Self-hosted):**
```yaml
# Add to docker-compose.yml
elasticsearch:
  image: docker.elastic.co/elasticsearch/elasticsearch:8.0.0
  environment:
    - discovery.type=single-node
  volumes:
    - elastic_data:/usr/share/elasticsearch/data

logstash:
  image: docker.elastic.co/logstash/logstash:8.0.0
  volumes:
    - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf

kibana:
  image: docker.elastic.co/kibana/kibana:8.0.0
  ports:
    - "5601:5601"
```

### Error Tracking

**Sentry Setup:**

```bash
# Install Sentry SDK
pip install sentry-sdk

# Add to requirements.txt
sentry-sdk==1.40.0
```

**In `apps/api/app/main.py`:**
```python
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlAlchemyIntegration

sentry_sdk.init(
    dsn=settings.SENTRY_DSN,
    integrations=[
        FastApiIntegration(),
        SqlAlchemyIntegration(),
    ],
    traces_sample_rate=0.1,
    environment=settings.ENVIRONMENT,
)
```

### Metrics & Monitoring

**Prometheus & Grafana:**

```python
# Add to requirements.txt
prometheus-client==0.20.0

# Add metrics to FastAPI
from prometheus_client import Counter, Histogram

request_count = Counter(
    'realgen_requests_total',
    'Total requests',
    ['method', 'endpoint']
)

request_duration = Histogram(
    'realgen_request_duration_seconds',
    'Request duration in seconds',
    ['method', 'endpoint']
)

@app.middleware("http")
async def add_metrics(request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    
    request_count.labels(
        method=request.method,
        endpoint=request.url.path
    ).inc()
    
    request_duration.labels(
        method=request.method,
        endpoint=request.url.path
    ).observe(duration)
    
    return response

# Expose metrics endpoint
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
```

---

## SSL/TLS Configuration

### Let's Encrypt (Free SSL/TLS)

#### With Nginx:

```bash
# Install Certbot
sudo apt-get install certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com

# Auto-renewal
sudo certbot renew --quiet  # Add to cron: 0 12 * * * certbot renew --quiet
```

#### With Docker (Recommended):

Create `certbot-init.sh`:
```bash
#!/bin/bash

docker run --rm \
  -v ./certbot/conf:/etc/letsencrypt \
  -v ./certbot/www:/var/www/certbot \
  -p 80:80 \
  certbot/certbot certonly --standalone \
  -d yourdomain.com \
  -d www.yourdomain.com \
  --email admin@yourdomain.com \
  --agree-tos
```

#### Update nginx.conf:
```nginx
ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
```

#### Auto-renewal in Docker Compose:
```yaml
certbot:
  image: certbot/certbot
  volumes:
    - ./certbot/conf:/etc/letsencrypt
    - ./certbot/www:/var/www/certbot
  entrypoint: "/bin/sh -c 'trap exit TERM; while :; do certbot renew --quiet; sleep 12h & wait $!; done;'"
```

---

## Deployment Platforms

### AWS ECS Deployment

**Create ECS Task Definition (`task-definition.json`):**

```json
{
  "family": "realgen-api",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "containerDefinitions": [
    {
      "name": "realgen-api",
      "image": "[ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "essential": true,
      "environment": [
        {
          "name": "ENVIRONMENT",
          "value": "production"
        }
      ],
      "secrets": [
        {
          "name": "JWT_SECRET",
          "valueFrom": "arn:aws:secretsmanager:us-east-1:[ACCOUNT_ID]:secret:realgen/jwt:jwt_secret::"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/realgen-api",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

**Deploy:**
```bash
# Register task definition
aws ecs register-task-definition --cli-input-json file://task-definition.json

# Update service
aws ecs update-service \
  --cluster realgen-cluster \
  --service realgen-api \
  --force-new-deployment
```

### DigitalOcean App Platform

**Create `app.yaml`:**

```yaml
name: realgen-crm
services:
  - name: api
    github:
      branch: main
      repo: your-org/realgen
    build_command: |
      pip install -r requirements.txt
    http_port: 8000
    envs:
      - key: ENVIRONMENT
        value: production
      - key: DATABASE_URI
        scope: RUN_AND_BUILD_TIME
        value: ${db.connection_string}
    health_check:
      http_path: /api/v1/health

  - name: web
    github:
      branch: main
      repo: your-org/realgen
    build_command: npm run build
    http_port: 3000
    envs:
      - key: NEXT_PUBLIC_API_URL
        value: https://yourdomain.com

databases:
  - name: db
    engine: PG
    version: "15"
    production: true
```

### Google Cloud Run

```bash
# Build and deploy API
gcloud run deploy realgen-api \
  --source ./apps/api \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars=ENVIRONMENT=production,DATABASE_URI=[CONNECTION_STRING]

# Build and deploy Web
gcloud run deploy realgen-web \
  --source ./apps/web \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars=NEXT_PUBLIC_API_URL=https://realgen-api-[HASH].a.run.app
```

---

## Post-Deployment

### 1. Health Checks

```bash
# Check API health
curl https://api.yourdomain.com/api/v1/health

# Check Web frontend
curl https://yourdomain.com

# Check database connectivity
curl https://api.yourdomain.com/api/v1/workspaces

# Check logs for errors
docker-compose logs -f api
docker-compose logs -f web
```

### 2. Database Initialization

```bash
# Login to seed initial data
POST https://api.yourdomain.com/api/v1/auth/login
{
  "email": "admin@yourdomain.com",
  "password": "initial-password"
}

# Create first workspace
POST https://api.yourdomain.com/api/v1/workspaces
{
  "name": "Initial Workspace"
}
```

### 3. Configure WhatsApp Webhook

In Meta Business Platform:
1. Go to WhatsApp > Settings > Webhook
2. Set callback URL: `https://yourdomain.com/api/v1/webhooks/whatsapp`
3. Set verify token: (same as `WHATSAPP_VERIFY_TOKEN`)
4. Subscribe to messages webhook

### 4. Test Integration

```bash
# Test AI qualification
POST https://api.yourdomain.com/api/v1/leads
{
  "name": "Test Lead",
  "email": "test@example.com",
  "phone": "+1234567890"
}

# Check Celery tasks
docker-compose logs celery_worker -f
```

### 5. Backup Configuration

```bash
# Database daily backup
0 2 * * * pg_dump -h [host] -U [user] realgen_prod | gzip > /backups/realgen_$(date +\%Y\%m\%d).sql.gz

# Keep 30 days of backups
find /backups -name "realgen_*.sql.gz" -mtime +30 -delete

# Weekly restore test
0 3 * * 0 pg_restore -h [host] -U [user] -d realgen_test /backups/realgen_latest.sql.gz
```

### 6. Monitoring Setup

- [ ] CloudWatch/Datadog dashboards created
- [ ] Alerts configured for:
  - API errors (4xx, 5xx)
  - High latency (>1s)
  - Database connection issues
  - Redis connection issues
  - Disk space low
  - Memory usage high
- [ ] Escalation policy configured

---

## Troubleshooting

### API won't start
```bash
# Check database connection
docker-compose exec api python -c "from app.core.database import SessionLocal; SessionLocal()"

# Check environment variables
docker-compose exec api env | grep DATABASE

# View full logs
docker-compose logs api
```

### Frontend build fails
```bash
# Clear cache
docker system prune -a

# Rebuild
docker-compose build --no-cache web

# Check Node version
docker-compose exec web node --version
```

### High memory usage
```bash
# Check memory limits
docker stats

# Increase in docker-compose.yml
services:
  api:
    deploy:
      resources:
        limits:
          memory: 2G
```

---

## Rollback Procedure

```bash
# Tag current version before deployment
git tag -a v1.0.0-prod -m "Production release"
git push origin v1.0.0-prod

# If issues occur, roll back:
git checkout v1.0.0-prod
docker-compose build
docker-compose up -d

# Verify
curl https://api.yourdomain.com/api/v1/health
```

---

## Scaling Considerations

### Horizontal Scaling
```yaml
# Scale API workers
docker-compose up -d --scale api=3

# Use Nginx to load balance
upstream api_backend {
  server api:8000;
  server api_2:8000;
  server api_3:8000;
}
```

### Database Scaling
- RDS read replicas for read-heavy operations
- Implement connection pooling (PgBouncer)
- Archive old data to separate storage

### Redis Scaling
- ElastiCache cluster mode for high availability
- Redis Sentinel for automatic failover

---

## Next Steps

1. **Test Deployment**: Run through full deployment in staging first
2. **Automate**: Set up CI/CD pipeline before deploying to production
3. **Monitor**: Configure monitoring and alerts before going live
4. **Document**: Keep runbooks updated for your team
5. **Plan**: Schedule regular training on deployment procedures

---

## Support & Resources

- [Docker Documentation](https://docs.docker.com/)
- [FastAPI Production Deployment](https://fastapi.tiangolo.com/deployment/)
- [Next.js Production Deployment](https://nextjs.org/docs/deployment)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Redis Documentation](https://redis.io/documentation)
- [Nginx Documentation](https://nginx.org/en/docs/)

