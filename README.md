# RealGen CRM - Production Deployment

**RealGen** is an automation-first CRM for independent real estate brokers and small agencies (1 to 10 agents) in tier-2 Indian cities.

## Quick Start

### For Local Development

```bash
# Install dependencies
make install

# Start all services (API, Worker, Web)
make dev

# Run tests
make test

# Run linter
make lint

# Seed demo data
make seed
```

### For Production Deployment

See [DEPLOYMENT.md](./DEPLOYMENT.md) for complete production setup instructions.

## Project Structure

```
realgen/
├── apps/
│   ├── api/              # FastAPI backend
│   │   ├── app/
│   │   │   ├── core/     # Config, database, security
│   │   │   ├── models/   # SQLAlchemy models
│   │   │   ├── routers/  # API endpoints
│   │   │   ├── schemas/  # Pydantic schemas
│   │   │   ├── services/ # Business logic
│   │   │   └── workers/  # Celery tasks
│   │   ├── tests/        # Unit and integration tests
│   │   ├── Dockerfile    # Production image
│   │   ├── requirements.txt      # Production dependencies
│   │   └── requirements-dev.txt  # Development dependencies
│   └── web/              # Next.js frontend
│       ├── src/
│       │   ├── app/      # Pages and layouts
│       │   ├── components/
│       │   ├── hooks/    # Custom React hooks
│       │   └── lib/      # Utilities
│       ├── Dockerfile    # Production image
│       └── package.json
├── docker-compose.production.yml  # Production deployment
├── DEPLOYMENT.md         # Deployment guide
├── OPTIMIZATION.md       # Performance optimizations
├── PRODUCTION_CHECKLIST.md # Pre-launch checklist
└── .env.example          # Environment template
```

## Technology Stack

### Backend
- **Framework**: FastAPI 0.115+
- **ORM**: SQLAlchemy 2.0+
- **Database**: PostgreSQL 16+
- **Cache/Queue**: Redis 7+
- **Task Queue**: Celery 5.4+
- **Auth**: JWT + httpOnly cookies
- **Validation**: Pydantic v2
- **Server**: Gunicorn + Uvicorn

### Frontend
- **Framework**: Next.js 14+ (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS + shadcn/ui
- **State**: TanStack Query (React Query)
- **Drag & Drop**: dnd-kit
- **Icons**: lucide-react

### Infrastructure
- **Containerization**: Docker
- **Orchestration**: Docker Compose
- **CI/CD**: Ready for GitHub Actions, GitLab CI, etc.

## Key Features

- **Multi-tenant SaaS**: Complete workspace isolation
- **Lead Management**: Intake, qualification, assignment
- **WhatsApp Integration**: Automated lead capture
- **AI-Powered**: Claude-powered lead qualification
- **Task Management**: Team collaboration
- **Audit Logging**: Compliance and accountability
- **Real-time Updates**: WebSocket-ready architecture

## Environment Variables

Create a `.env` file with the following (see `.env.example` for template):

```bash
# Database (PostgreSQL for production)
DATABASE_URI=postgresql+psycopg2://user:pass@host:5432/realgen?sslmode=require

# Redis
REDIS_URL=redis://:password@localhost:6379/0

# Security
JWT_SECRET=your-secure-random-secret-32-chars-min
COOKIE_SECURE=true
COOKIE_SAMESITE=strict
CORS_ORIGINS=["https://yourdomain.com"]

# AI Service (Claude)
ANTHROPIC_API_KEY=sk-ant-...
AI_MODEL_NAME=claude-3-5-sonnet-20241022

# Messaging (WhatsApp)
MESSAGING_PROVIDER=whatsapp_cloud
WHATSAPP_API_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
WHATSAPP_VERIFY_TOKEN=...

# Frontend
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
```

## API Documentation

Once running, API docs are available at:
- **Swagger**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

Main endpoints:
- `POST /api/v1/auth/signup` - Create account
- `POST /api/v1/auth/login` - Login
- `GET /api/v1/leads` - List leads
- `POST /api/v1/leads` - Create lead
- `GET /api/v1/workspaces` - List workspaces
- `POST /api/v1/webhooks/whatsapp` - WhatsApp webhook

## Testing

```bash
# Run all tests
make test

# Run specific test
pytest tests/test_leads.py

# Run with coverage
pytest --cov=app tests/
```

## Linting & Formatting

```bash
# Run linter
make lint

# Format code (if configured)
ruff check app --fix
```

## Database Migrations

When using Alembic for schema changes:

```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback to previous
alembic downgrade -1
```

## Deployment

### Docker Compose (Single Server)

```bash
docker-compose -f docker-compose.production.yml up -d
```

### Kubernetes

See [DEPLOYMENT.md](./DEPLOYMENT.md) - Kubernetes section for manifests.

### Cloud Platforms

- **AWS**: ECS, RDS, ElastiCache, ALB
- **GCP**: Cloud Run, Cloud SQL, Cloud Memorystore
- **Azure**: App Service, SQL Database, Cache for Redis
- **DigitalOcean**: App Platform, Managed Database

## Performance & Optimization

See [OPTIMIZATION.md](./OPTIMIZATION.md) for:
- Database indexing and query optimization
- Caching strategies
- Horizontal scaling
- Monitoring and metrics
- Load testing recommendations

## Security

- All secrets managed via environment variables
- JWT authentication with httpOnly cookies
- CORS restrictions for production
- Rate limiting ready
- SQL injection prevention via Pydantic/SQLAlchemy
- XSS protection in Next.js
- CSRF tokens supported
- No PII in logs

See security section in [DEPLOYMENT.md](./DEPLOYMENT.md).

## Production Checklist

Before deploying to production, verify items in [PRODUCTION_CHECKLIST.md](./PRODUCTION_CHECKLIST.md):
- Environment configuration
- Security settings
- Performance optimization
- Testing complete
- Monitoring configured
- Backup strategy ready

## Troubleshooting

### API won't start
```bash
docker logs api
# Check DATABASE_URI and REDIS_URL
```

### Database connection fails
```bash
# Test connection
psql $DATABASE_URI
```

### Redis connection fails
```bash
# Test Redis
redis-cli -u $REDIS_URL ping
```

See [DEPLOYMENT.md](./DEPLOYMENT.md) - Troubleshooting section for more.

## Architecture Overview

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ HTTPS
       ▼
┌──────────────┐      ┌────────────┐
│  Next.js Web ├──────┤   Nginx    │
├──────────────┤      │   (LB)     │
│  Tailwind UI │      └──────┬─────┘
│  React Query │             │ HTTP
└──────┬───────┘             ▼
       │              ┌──────────────┐
       │              │  FastAPI API │
       │              │  (gunicorn)  │
       │              └──────┬───────┘
       │                     │
       └─────────────────────┼─────────┐
                             │         │
                      ┌──────▼────┐ ┌──▼──────┐
                      │ PostgreSQL│ │  Redis  │
                      │ (Primary) │ │ (Cache) │
                      └───────────┘ └────┬────┘
                                         │
                                    ┌────▼────┐
                                    │  Celery │
                                    │ Workers │
                                    └─────────┘
```

## Monitoring & Logging

Recommended tools:
- **Metrics**: Prometheus
- **Visualization**: Grafana
- **Error Tracking**: Sentry
- **Logs**: ELK Stack or similar
- **Uptime**: UptimeRobot

## Support & Contributing

- **Issues**: Report bugs via issue tracker
- **Documentation**: See `/docs` directory
- **Design System**: See `/docs/design`
- **PRD**: See `/docs/PRD.md`

## License

Proprietary - All rights reserved

---

**Version**: 0.1.0
**Last Updated**: 2024
**For latest deployment info, see DEPLOYMENT.md**
