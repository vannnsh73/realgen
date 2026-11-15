# RealGen Production Optimization Guide

## Overview

This guide details optimizations applied to RealGen for production deployment.

## Backend Optimizations (Python/FastAPI)

### 1. Dependency Management

**What was done:**
- Separated production dependencies from development dependencies
- Created `requirements.txt` with only production packages
- Created `requirements-dev.txt` for development tools
- Removed: pytest, pytest-asyncio, pytest-mock, ruff, mypy, honcho
- Added: gunicorn for production WSGI server

**Production Dependencies:**
- fastapi (web framework)
- uvicorn (async server)
- pydantic (data validation)
- sqlalchemy (ORM)
- psycopg2-binary (PostgreSQL driver)
- pyjwt (authentication)
- passlib + bcrypt (password hashing)
- celery + redis (async tasks)
- python-multipart (file uploads)
- httpx (HTTP client)
- gunicorn (production server)

### 2. Application Server

**Configuration:**
```bash
gunicorn app.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
```

**Worker Count Logic:**
- Formula: `(2 × CPU_CORES) + 1`
- Minimum: 4 workers
- For 2 CPU cores: 5 workers recommended (using 4 as conservative)
- Adjust based on memory constraints

### 3. Database Optimization

**Connection Pooling:**
```python
# SQLAlchemy pool configuration (recommended in production)
pool_pre_ping=True  # Verify connections before using
pool_recycle=3600   # Recycle connections after 1 hour
pool_size=20        # Connections per pool
max_overflow=10     # Additional overflow connections
```

**Index Optimization:**
- Indexes created on frequently queried fields:
  - `workspace_id` (tenant isolation queries)
  - `phone` (lead lookups)
  - `email` (user lookups)
  - `source` (lead filtering)
  - `assigned_to` (agent queries)

**Query Optimization:**
- Eager loading for related fields to prevent N+1 queries
- Proper use of `select()` statements
- Filtering at database level, not in application

### 4. Caching Strategy

**Redis Usage:**
- Celery broker and result backend
- Session storage (if implemented)
- Rate limiting cache
- Frequent query results

**Configuration:**
```python
# Recommended Redis settings
REDIS_URL=redis://:password@redis-host:6379/0
REDIS_SOCKET_CONNECT_TIMEOUT=5
REDIS_SOCKET_KEEPALIVE=True
REDIS_SOCKET_KEEPALIVE_OPTIONS={...}
```

### 5. Async Task Processing

**Celery Configuration:**
- Worker processes background tasks
- Reduces main API response time
- Handles long-running operations:
  - WhatsApp message sending
  - Email notifications
  - Data exports
  - AI qualification

**Worker Scaling:**
```bash
# Scale based on task volume
docker-compose -f docker-compose.production.yml up -d --scale celery_worker=4
```

### 6. Logging

**Current Status:**
- Seed script uses `print()` (acceptable for one-time setup)
- Evaluation script uses `print()` (acceptable for development tool)
- Routers and services use proper error handling

**Recommendations for future enhancement:**
```python
import logging
logger = logging.getLogger(__name__)

# Replace print() with:
logger.info("Message")
logger.warning("Warning")
logger.error("Error")
```

### 7. Debug Settings

**Security Checks:**
- Debug mode disabled in production (ENVIRONMENT=production)
- Docs disabled in production (optional via settings)
- Error responses don't leak stack traces
- Secrets not in configuration (use .env)

## Frontend Optimizations (Next.js)

### 1. Dependency Management

**Build-only Dependencies (removed from production):**
- @types/node, @types/react, @types/react-dom
- typescript
- postcss
- tailwindcss
- autoprefixer
- eslint
- eslint-config-next

**Production Dependencies:**
- react
- react-dom
- next
- @tanstack/react-query (data fetching)
- @dnd-kit/* (drag-and-drop)
- lucide-react (icons)
- tailwind-merge (utility class merging)
- clsx (conditional classes)

### 2. Build Optimization

**Next.js Optimizations:**
```javascript
// next.config.js - Production optimizations
{
  swcMinify: true,           // SWC-based minification
  compress: true,            // Gzip compression
  productionBrowserSourceMaps: false,  // No source maps in production
  reactStrictMode: false,    // Disable in production if needed
  experimental: {
    optimizePackageImports: ["lucide-react"],  // Tree shaking
  }
}
```

### 3. Code Splitting

**Automatic:**
- Each page becomes separate bundle
- Shared components batched
- Dynamic imports for large components

**Manual:**
```typescript
// Lazy load components
const HeavyComponent = dynamic(() => import('./heavy'), {
  loading: () => <LoadingSpinner />,
  ssr: false
});
```

### 4. Image Optimization

- Use `next/image` component
- Automatic WebP/AVIF conversion
- Responsive image serving
- Lazy loading enabled by default

### 5. Static Content

**Recommended:**
- Generate static pages for public content
- Use ISR (Incremental Static Regeneration) for semi-dynamic content
- Cache static assets in CDN
- Add appropriate cache headers

### 6. Console Statements

**Status:**
- No `console.log()` statements found in current code
- Already production-ready

## Docker Optimizations

### 1. Multi-Stage Builds

**API Dockerfile:**
- Build stage: Install dependencies, create wheels
- Runtime stage: Only runtime dependencies
- Result: 60-70% smaller final image

**Frontend Dockerfile:**
- Build stage: Install all deps, build Next.js
- Runtime stage: Only production node_modules
- Result: ~400MB reduction

### 2. Image Size Reduction

**Base Images:**
- API: `python:3.12-slim` (~180MB)
- Web: `node:20-alpine` (~170MB)

**Techniques:**
- Multi-stage builds
- Remove package manager caches
- Include only necessary runtime tools
- Use alpine variants where possible

### 3. Security in Docker

**Best Practices Implemented:**
- Non-root user (appuser, uid 1000)
- Minimal runtime dependencies
- Health checks enabled
- Read-only filesystems (future)

**Example:**
```dockerfile
RUN useradd -m -u 1000 appuser
USER appuser
```

## Docker Compose Optimization

### 1. Service Configuration

**Health Checks:**
- All services have health checks
- Proper startup order with dependencies
- Automatic restart on failure

**Network Isolation:**
- Internal network for service communication
- Only necessary ports exposed
- No service-to-service internet access

### 2. Volume Management

**Data Persistence:**
- Redis data in named volume
- Database in managed service (recommended)
- Log volumes not persisted (use logs aggregation)

### 3. Environment Configuration

**Separation:**
- `.env` for secrets
- docker-compose.production.yml for infrastructure
- .env.example for reference

## Performance Benchmarks

### API

**Expected Performance (per service):**
- Health check: < 10ms
- Login: 100-200ms
- Lead creation: 150-300ms
- Lead retrieval: 50-100ms
- List leads (paginated): 100-200ms

**Load Testing:**
- Target: 100+ requests/second per instance
- Scaling: Add workers for additional load
- Horizontal scaling with load balancer

### Frontend

**Expected Performance:**
- First Contentful Paint: < 1.5s
- Largest Contentful Paint: < 2.5s
- Cumulative Layout Shift: < 0.1
- Time to Interactive: < 3.5s

**Bundle Size:**
- Main bundle: < 150KB gzipped
- Vendor bundle: < 100KB gzipped

## Scaling Strategy

### Horizontal Scaling

```bash
# Scale API to 3 instances
docker-compose -f docker-compose.production.yml up -d --scale api=3

# Scale workers to 2 instances
docker-compose -f docker-compose.production.yml up -d --scale celery_worker=2
```

### Load Balancing

Use reverse proxy (Nginx, HAProxy, Traefik):
```nginx
upstream api {
    server api:8000;
    server api:8000;  # scales to multiple containers
    server api:8000;
}
```

### Database Scaling

**Read Replicas:**
- Use read replicas for read-heavy operations
- Configure read-only connection for reporting queries
- Monitor replication lag

**Caching Layer:**
- Redis for session storage
- Query result caching
- Rate limiting cache

## Monitoring Recommendations

### Metrics to Track

1. **Application Metrics**
   - Request count and duration
   - Error rate and types
   - Celery task duration and failures

2. **Infrastructure Metrics**
   - CPU usage per container
   - Memory usage per container
   - Disk I/O
   - Network bandwidth

3. **Database Metrics**
   - Connection pool usage
   - Query count and duration
   - Slow query log
   - Index hit ratio

4. **Business Metrics**
   - Leads created
   - Users active
   - API calls per customer
   - Task completion rate

### Tools

- **Metrics**: Prometheus
- **Visualization**: Grafana
- **Error Tracking**: Sentry
- **Log Aggregation**: ELK Stack or similar
- **Uptime Monitoring**: UptimeRobot, Pingdom

## Maintenance Tasks

### Daily
- Monitor error logs
- Check service health
- Review performance metrics

### Weekly
- Database maintenance (VACUUM, ANALYZE)
- Security updates review
- Backup verification

### Monthly
- Performance tuning
- Dependency updates
- Capacity planning review
- Cost optimization

### Quarterly
- Security audit
- Disaster recovery drill
- Load testing
- Architecture review

---

**Last Updated**: 2024
**RealGen Version**: 0.1.0
