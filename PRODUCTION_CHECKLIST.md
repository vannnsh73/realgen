# RealGen Production Readiness Checklist

## Pre-Deployment Verification

### 1. Environment & Secrets
- [ ] All `.env` variables are set with production values
- [ ] `JWT_SECRET` is strong (32+ characters, random)
- [ ] Database credentials are secure
- [ ] Redis password is set
- [ ] WhatsApp API credentials are correct
- [ ] Anthropic API key is valid
- [ ] No secrets hardcoded in source code
- [ ] `.env` is in `.gitignore`

### 2. Code Quality
- [ ] No `print()` statements remain (use logging instead)
- [ ] No `console.log()` statements in frontend
- [ ] No `TODO` or `FIXME` comments related to production
- [ ] No debug code or commented-out code blocks
- [ ] All imports are used
- [ ] No hardcoded localhost URLs
- [ ] No hardcoded file paths

### 3. Security
- [ ] CORS origins restricted to production domain
- [ ] COOKIE_SECURE=true for production
- [ ] COOKIE_SAMESITE=strict
- [ ] API docs disabled in production (optional)
- [ ] Rate limiting configured
- [ ] CSRF protection enabled
- [ ] SQL injection prevention verified
- [ ] XSS protection in place
- [ ] No personal data in logs

### 4. Performance
- [ ] Database connection pooling configured
- [ ] Gunicorn workers optimized (4-8 for 2CPU)
- [ ] Static assets cached appropriately
- [ ] Images optimized and served from CDN
- [ ] Gzip compression enabled
- [ ] Database indexes created
- [ ] Query optimization completed
- [ ] Cache headers configured

### 5. Monitoring & Logging
- [ ] Application logging configured
- [ ] Error tracking set up (e.g., Sentry)
- [ ] Performance monitoring enabled
- [ ] Health check endpoints verified
- [ ] Log aggregation configured
- [ ] Alerts configured for errors

### 6. Testing
- [ ] All tests pass: `make test`
- [ ] Linting passes: `make lint`
- [ ] End-to-end tests with production data
- [ ] Load testing completed
- [ ] Database backup tested
- [ ] Rollback procedure tested

### 7. Infrastructure
- [ ] Docker images built and tested
- [ ] Docker registry configured
- [ ] SSL/TLS certificates installed
- [ ] Database backups configured
- [ ] Firewall rules configured
- [ ] Load balancer configured
- [ ] CDN configured for static assets

### 8. Database
- [ ] Migrations run successfully
- [ ] Indexes created and verified
- [ ] Connection pooling configured
- [ ] Backup strategy implemented
- [ ] Failover configured
- [ ] Query performance acceptable

### 9. Dependencies
- [ ] No development dependencies in production
- [ ] All dependencies pinned to specific versions
- [ ] Security updates applied
- [ ] License compliance verified
- [ ] Dependencies audit completed

### 10. Documentation
- [ ] DEPLOYMENT.md is complete and accurate
- [ ] Runbook created for common operations
- [ ] Incident response plan documented
- [ ] API documentation generated
- [ ] Architecture diagram updated

## Post-Deployment Verification

### 1. Health Checks
- [ ] API health endpoint responds: `/api/v1/health`
- [ ] Frontend loads without errors
- [ ] Database connections working
- [ ] Redis connection working
- [ ] Celery workers running

### 2. Functionality Tests
- [ ] User signup works
- [ ] User login works
- [ ] Lead creation works
- [ ] Workspace operations work
- [ ] WhatsApp integration works (if applicable)
- [ ] Email notifications work (if applicable)
- [ ] File uploads work (if applicable)

### 3. Performance
- [ ] Response times acceptable
- [ ] No slow queries in logs
- [ ] Memory usage stable
- [ ] CPU usage normal
- [ ] Disk space available

### 4. Security
- [ ] HTTPS enforced
- [ ] Sensitive headers present
- [ ] CORS working correctly
- [ ] Rate limiting enforced
- [ ] Authentication working
- [ ] Authorization checks passing

### 5. Monitoring
- [ ] Logs being collected
- [ ] Metrics being collected
- [ ] Alerts firing as expected
- [ ] Dashboard displays correctly
- [ ] Error tracking working

## Rollback Procedure

If issues are found post-deployment:

1. **Immediate Actions**
   ```bash
   # Stop the deployment
   docker-compose -f docker-compose.production.yml down
   
   # Restore previous database backup
   docker exec -i postgres psql -U postgres < backup.sql
   
   # Restore previous Docker images
   docker pull realgen-api:v1.0.0-stable
   docker pull realgen-web:v1.0.0-stable
   
   # Start with previous version
   docker-compose -f docker-compose.production.yml up -d
   ```

2. **Communicate Impact**
   - Notify stakeholders
   - Post status update
   - ETA for resolution

3. **Post-Incident**
   - Document what went wrong
   - Implement fixes
   - Add tests to prevent recurrence
   - Update runbook

## Performance Baselines

Set these after first deployment:

- **API Response Time**: _____ ms (p95)
- **Frontend Page Load**: _____ ms
- **Database Query Time**: _____ ms (p95)
- **Celery Task Time**: _____ ms (avg)
- **Memory Usage**: _____ MB
- **CPU Usage**: _____ %
- **Requests/Second**: _____
- **Error Rate**: _____ %

## Contacts & Escalation

- **On-Call Rotation**: _________________
- **Database Support**: _________________
- **Infrastructure Support**: _________________
- **Vendor Support (if applicable)**: _________________

## Sign-off

- [ ] Deployment Owner: _________________ Date: _______
- [ ] DevOps/Infrastructure: _________________ Date: _______
- [ ] Product/Business: _________________ Date: _______

---

**Deployment Date**: __________________
**Version Deployed**: __________________
**Approved By**: __________________
