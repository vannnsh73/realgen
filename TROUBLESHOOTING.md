# RealGen CRM - Production Deployment Troubleshooting Guide

Common issues and solutions when deploying RealGen to production.

---

## Docker & Container Issues

### Issue: "Error response from daemon: driver failed programming external connectivity"

**Cause**: Port already in use or Docker daemon issue

**Solution**:
```bash
# Check if ports are in use
lsof -i :8000  # API port
lsof -i :3000  # Web port
lsof -i :5432  # Database port
lsof -i :6379  # Redis port

# Kill process using the port
kill -9 <PID>

# Or use different ports in docker-compose.yml
ports:
  - "8001:8000"  # Use 8001 instead of 8000
```

### Issue: "Container exits immediately with no error message"

**Cause**: Application crashing on startup

**Solution**:
```bash
# View full logs
docker-compose logs -f api

# Check if environment variables are set
docker-compose exec api env

# Check if database connection works
docker-compose exec api python -c "from app.core.database import SessionLocal; SessionLocal()"

# Check Python version compatibility
docker-compose exec api python --version  # Should be 3.12+
```

### Issue: "Out of memory error"

**Cause**: Services consuming too much memory

**Solution**:
```yaml
# In docker-compose.yml, add memory limits:
services:
  api:
    deploy:
      resources:
        limits:
          memory: 1G
        reservations:
          memory: 512M
  
  web:
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 256M
```

```bash
# Check current memory usage
docker stats

# Increase machine RAM or kill unnecessary containers
docker-compose down
docker system prune -a
```

### Issue: "Build fails with 'pip install' errors"

**Cause**: Missing system dependencies or package conflicts

**Solution**:
```dockerfile
# In Dockerfile, add missing dependencies:
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# For specific packages:
RUN pip install --upgrade pip wheel setuptools
```

```bash
# Test build locally
docker build -f apps/api/Dockerfile -t realgen-api:test apps/api/

# Check pip cache
docker run --rm realgen-api:test pip cache purge
```

---

## Database Issues

### Issue: "FATAL: Ident authentication failed for user 'realgen_user'"

**Cause**: PostgreSQL authentication configuration issue

**Solution**:
```bash
# Check PostgreSQL is running
docker-compose exec postgres psql -U postgres

# Create user if missing
docker-compose exec postgres psql -U postgres -c "CREATE USER realgen_user WITH PASSWORD 'password';"

# Grant permissions
docker-compose exec postgres psql -U postgres -c "ALTER ROLE realgen_user CREATEDB;"

# Test connection
docker-compose exec postgres psql -U realgen_user -d realgen_db
```

### Issue: "Connection refused - cannot connect to database"

**Cause**: Database service not running or port not exposed

**Solution**:
```bash
# Check if database is running
docker-compose ps postgres

# If not running, start it
docker-compose up -d postgres

# Wait for database to be ready
docker-compose exec postgres pg_isready

# Check connection string
echo $DATABASE_URL
# Should be: postgresql+psycopg2://user:password@postgres:5432/dbname
```

### Issue: "Password authentication failed"

**Cause**: Wrong credentials or special characters in password

**Solution**:
```bash
# Check environment variables
docker-compose exec api env | grep DATABASE

# If special characters in password, they must be URL-encoded
# ! = %21, @ = %40, # = %23, $ = %24, etc.

# Escape connection string
# postgresql+psycopg2://user:p%40ssw%23rd@host:5432/db

# Or use quotes in .env
DATABASE_URI="postgresql+psycopg2://user:password@host:5432/db"
```

### Issue: "Relation does not exist - table not found"

**Cause**: Database schema not initialized

**Solution**:
```bash
# Check if tables exist
docker-compose exec postgres psql -U realgen_user -d realgen_db -c "\dt"

# If no tables, initialize schema
docker-compose exec api python -c "from app.core.database import init_db; init_db()"

# Verify tables created
docker-compose exec postgres psql -U realgen_user -d realgen_db -c "\dt"
```

### Issue: "Disk space full"

**Cause**: Large database or logs consuming disk space

**Solution**:
```bash
# Check disk usage
df -h

# Check database size
docker-compose exec postgres psql -U realgen_user -d realgen_db -c "SELECT pg_size_pretty(pg_database_size('realgen_db'));"

# Check Docker volumes
docker system df

# Clean up old volumes
docker volume prune

# Clean up old images
docker image prune -a
```

---

## Redis Issues

### Issue: "Error: Connection refused - Redis not responding"

**Cause**: Redis service not running or auth failed

**Solution**:
```bash
# Check Redis is running
docker-compose ps redis

# Start if not running
docker-compose up -d redis

# Wait for Redis
docker-compose exec redis redis-cli ping

# Check auth token
docker-compose exec redis redis-cli -a your-redis-password ping
```

### Issue: "WRONGPASS invalid password"

**Cause**: Wrong Redis auth token

**Solution**:
```bash
# Check REDIS_URL in environment
echo $REDIS_URL

# Should be: redis://:password@redis:6379/0

# Test connection
docker-compose exec redis redis-cli -a your-password ping

# If auth changed, restart Redis
docker-compose down redis
docker-compose up -d redis
```

### Issue: "Redis running out of memory"

**Cause**: Cache not being cleared, too many keys

**Solution**:
```bash
# Check Redis memory usage
docker-compose exec redis redis-cli -a password INFO memory

# Get number of keys
docker-compose exec redis redis-cli -a password DBSIZE

# Clear specific keys
docker-compose exec redis redis-cli -a password FLUSHDB

# Configure memory eviction policy
docker-compose exec redis redis-cli -a password CONFIG SET maxmemory-policy allkeys-lru

# View current policy
docker-compose exec redis redis-cli -a password CONFIG GET maxmemory-policy
```

---

## Network & DNS Issues

### Issue: "Failed to resolve domain name"

**Cause**: DNS not configured or propagated

**Solution**:
```bash
# Test DNS resolution
nslookup yourdomain.com
dig yourdomain.com
host yourdomain.com

# Check DNS propagation
# https://dnschecker.org/

# View DNS records set in hosting provider
# Common records needed:
# A record: yourdomain.com -> load-balancer-ip
# A record: www.yourdomain.com -> load-balancer-ip

# Test from container
docker-compose exec api nslookup yourdomain.com
```

### Issue: "Connection timeout - cannot reach API"

**Cause**: Network/firewall issue or service not running

**Solution**:
```bash
# Check API is running
docker-compose ps api
docker-compose logs api -f

# Test locally
curl http://localhost:8000/api/v1/health

# Check firewall rules
# Allow port 80 and 443 inbound
# Allow outbound to all ports

# From inside container
docker-compose exec api curl http://api:8000/api/v1/health

# From web container
docker-compose exec web curl http://api:8000/api/v1/health
```

### Issue: "SSL certificate issues - ERR_CERT_AUTHORITY_INVALID"

**Cause**: Invalid or missing SSL certificate

**Solution**:
```bash
# Check certificate validity
openssl s_client -connect yourdomain.com:443 -showcerts

# If using Let's Encrypt
certbot certificates

# Renew certificate
certbot renew

# Check certificate in Nginx
docker-compose exec nginx cat /etc/nginx/ssl/fullchain.pem

# For AWS ACM
aws acm describe-certificate --certificate-arn arn:aws:acm:...

# For self-signed (development only)
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365
```

---

## Application Issues

### Issue: "401 Unauthorized - authentication failed"

**Cause**: Invalid JWT token or expired session

**Solution**:
```bash
# Check JWT_SECRET is set
docker-compose exec api env | grep JWT_SECRET

# Regenerate token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "password"}'

# Verify token in request
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:8000/api/v1/workspaces
```

### Issue: "CORS error - blocked by CORS policy"

**Cause**: Frontend domain not in CORS_ORIGINS

**Solution**:
```bash
# Check CORS_ORIGINS setting
docker-compose exec api env | grep CORS

# Should be: CORS_ORIGINS=["https://yourdomain.com","https://www.yourdomain.com"]

# Update in .env and restart
docker-compose restart api
```

### Issue: "404 Not Found on API endpoints"

**Cause**: Wrong API prefix or endpoint path

**Solution**:
```bash
# Check API prefix
docker-compose exec api env | grep API_V1_PREFIX

# Correct paths should be:
/api/v1/health
/api/v1/auth/login
/api/v1/workspaces
/api/v1/leads

# Check routes are registered
curl http://localhost:8000/docs  # View API documentation

# Check Nginx routing
docker-compose logs nginx

# Verify proxy configuration
docker-compose exec nginx cat /etc/nginx/nginx.conf
```

### Issue: "500 Internal Server Error"

**Cause**: Application exception or bug

**Solution**:
```bash
# View detailed error logs
docker-compose logs -f api

# Check error type in logs
# Look for traceback to identify issue

# Common causes:
# - Database connection error
# - Missing environment variable
# - Unhandled exception in code
# - API key error

# Check recent changes
git log --oneline -5

# Rollback if needed
git revert HEAD
docker-compose build api
docker-compose restart api
```

### Issue: "WhatsApp webhook not receiving messages"

**Cause**: Webhook URL not configured or verify token mismatch

**Solution**:
```bash
# Check webhook is accessible
curl https://yourdomain.com/api/v1/webhooks/whatsapp

# Verify token matches
docker-compose exec api env | grep WHATSAPP_VERIFY_TOKEN

# In Meta Business Platform:
# 1. Go to Settings > Webhook
# 2. Callback URL: https://yourdomain.com/api/v1/webhooks/whatsapp
# 3. Verify Token: (should match WHATSAPP_VERIFY_TOKEN)

# Test webhook manually
curl -X POST https://yourdomain.com/api/v1/webhooks/whatsapp \
  -H "Content-Type: application/json" \
  -d '{"object":"whatsapp_business_account","entry":[...]}'

# Check logs
docker-compose logs -f api | grep webhook
```

---

## Performance Issues

### Issue: "API responding slowly - high latency"

**Cause**: Database queries slow, missing indexes, or resource constraints

**Solution**:
```bash
# Check API response time
curl -w "Time: %{time_total}s\n" http://localhost:8000/api/v1/health

# Monitor resource usage
docker stats

# Enable query logging
docker-compose exec postgres psql -U postgres -d realgen_db -c "SET log_statement = 'all';"

# Check slow queries
docker-compose logs -f postgres | grep "duration"

# Analyze query performance
docker-compose exec postgres psql -U realgen_user -d realgen_db << EOF
EXPLAIN ANALYZE
SELECT * FROM leads WHERE created_at > NOW() - INTERVAL '7 days';
EOF

# Add indexes to slow queries
docker-compose exec postgres psql -U realgen_user -d realgen_db -c "CREATE INDEX idx_leads_created ON leads(created_at);"
```

### Issue: "Frontend loading slowly"

**Cause**: Large bundle size, missing caching, or slow API

**Solution**:
```bash
# Check bundle size
cd apps/web
npm run build

# View bundle analysis
npm run analyze  # If configured

# Enable compression in Nginx
docker-compose exec nginx grep -A 5 "gzip" /etc/nginx/nginx.conf

# Check asset caching headers
curl -I https://yourdomain.com/static/file.js

# Enable browser caching
# Add to Nginx:
add_header Cache-Control "public, max-age=3600";
```

### Issue: "High CPU usage"

**Cause**: CPU-intensive operations or infinite loops

**Solution**:
```bash
# Monitor CPU in real-time
docker stats --no-stream

# Check which container using most CPU
docker stats --format "table {{.Container}}\t{{.CPUPerc}}"

# Profile Python application
# Add to code:
import cProfile
import pstats
from pstats import SortKey

profiler = cProfile.Profile()
profiler.enable()
# ... your code ...
profiler.disable()
ps = pstats.Stats(profiler).sort_stats(SortKey.CUMULATIVE)
ps.print_stats()

# Or use py-spy
pip install py-spy
py-spy record -o profile.svg -- python app/main.py
```

---

## Monitoring & Logging

### Issue: "Not seeing logs in CloudWatch/Monitoring"

**Cause**: Logging not configured or permissions missing

**Solution**:
```bash
# For AWS CloudWatch
# 1. Verify log group exists
aws logs describe-log-groups

# 2. Check IAM permissions for ECS task role
# Should have: logs:CreateLogStream, logs:PutLogEvents

# 3. Verify logging configuration in ECS task definition
# awslogs-group should match log group name

# For DigitalOcean
docker-compose logs -f api

# For GCP Cloud Logging
gcloud logging read "resource.type=cloud_run_revision" --limit 50
```

### Issue: "Monitoring dashboard not updating"

**Cause**: Metrics not being collected or stale data

**Solution**:
```bash
# For AWS
# 1. Check CloudWatch agent is running
# 2. Verify metrics are being published
aws cloudwatch list-metrics --namespace AWS/ECS

# 3. Check recent metric data points
aws cloudwatch get-metric-statistics \
  --namespace AWS/ECS \
  --metric-name CPUUtilization \
  --dimensions Name=ServiceName,Value=realgen-api-service \
  --start-time 2024-01-01T00:00:00Z \
  --end-time 2024-01-01T01:00:00Z \
  --period 300 \
  --statistics Average

# 4. Refresh dashboard
# Sometimes browser cache causes old data to display
```

---

## Security Issues

### Issue: "Unauthorized API access - credentials exposed"

**Cause**: Secrets committed to git or exposed in logs

**Solution**:
```bash
# IMMEDIATE: Rotate all secrets
# 1. Generate new JWT_SECRET
# 2. Generate new database password
# 3. Regenerate API keys
# 4. Update in secrets manager

# Remove from git history
git filter-branch --tree-filter 'find . -name ".env" -delete' -- --all

# Force push (if safe)
git push --force-all

# Check what's exposed
git log --all --full-history -- .env

# Rotate credentials immediately
# Database: ALTER USER realgen_user WITH PASSWORD 'new_password';
# JWT: Update JWT_SECRET
# API Keys: Regenerate in Anthropic and Meta consoles
```

### Issue: "DDoS or high traffic attack"

**Cause**: Sudden spike in traffic

**Solution**:
```bash
# Temporary rate limiting
# In Nginx:
limit_req_zone $binary_remote_addr zone=general:10m rate=10r/s;
limit_req zone=general burst=20 nodelay;

# Block specific IP
# In Nginx:
geo $bad_ips {
    default 0;
    203.0.113.0/24 1;  # Block this range
    192.0.2.10 1;      # Block this IP
}

if ($bad_ips) { return 403; }

# Enable AWS Shield
# Check AWS Console > Shield > Activate DDoS Protection

# Increase resource limits temporarily
docker-compose up -d --scale api=5  # Scale to more instances
```

---

## Recovery & Rollback

### Issue: "Need to rollback to previous version"

**Cause**: Critical bug in new deployment

**Solution**:
```bash
# Using Git tags
git tag -a v1.0.0-prod -m "Production release"

# Rollback
git checkout v1.0.0-prod
docker-compose build
docker-compose restart

# Using Docker image tags
# List available versions
docker images realgen-api

# Run specific version
docker run -d realgen-api:v1.0.0

# Or update docker-compose.yml
image: realgen-api:v1.0.0
docker-compose up -d
```

### Issue: "Database corrupted or needs restore"

**Cause**: Data loss or corruption

**Solution**:
```bash
# List available backups
docker-compose exec postgres pg_list_backups

# Restore from backup
docker-compose exec postgres pg_restore -d realgen_db /backups/realgen_backup.dump

# Or from RDS
aws rds restore-db-instance-from-db-snapshot \
  --db-instance-identifier realgen-db-restored \
  --db-snapshot-identifier realgen-db-snapshot-20240101

# Verify restore successful
docker-compose exec postgres psql -U realgen_user -d realgen_db -c "SELECT COUNT(*) FROM leads;"
```

---

## Getting More Help

1. **Check Application Logs First**
   ```bash
   docker-compose logs -f api
   docker-compose logs -f web
   docker-compose logs -f postgres
   ```

2. **Enable Debug Mode**
   ```bash
   # In FastAPI
   DEBUG=true
   LOG_LEVEL=debug
   
   # View detailed logs
   docker-compose logs --tail 100 api
   ```

3. **Check Community Resources**
   - FastAPI: https://fastapi.tiangolo.com/
   - Docker: https://docs.docker.com/
   - PostgreSQL: https://www.postgresql.org/docs/
   - Redis: https://redis.io/documentation

4. **Open GitHub Issue**
   - Include error message
   - Include logs
   - Include docker-compose configuration (sanitized)

---

## Emergency Contacts

- **AWS Support**: https://console.aws.amazon.com/support/
- **Anthropic Support**: https://support.anthropic.com/
- **Meta Business**: https://developers.facebook.com/support/
- **System Administrator**: ________________
- **On-Call Engineer**: ________________

