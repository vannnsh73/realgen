# RealGen CRM - Production Deployment Checklist

## Phase 3 Deployment - WhatsApp & AI Qualification

Use this checklist to track your production deployment progress.

---

## Pre-Deployment Phase (1-2 weeks before)

### Application Readiness
- [ ] All tests pass locally
  ```bash
  cd apps/api && pytest tests/
  cd ../web && npm run lint
  ```
- [ ] No security vulnerabilities
  ```bash
  pip audit
  npm audit
  ```
- [ ] Code reviewed and merged to main
- [ ] Documentation is current
- [ ] Seed data configured for production

### Infrastructure Planning
- [ ] AWS/GCP/Azure account created
- [ ] Compute resources estimated (CPU, RAM, storage)
- [ ] Network architecture documented
- [ ] Disaster recovery plan created
- [ ] Backup strategy documented
- [ ] Scaling strategy defined

### Team Preparation
- [ ] Deployment team trained
- [ ] On-call rotations scheduled
- [ ] Incident response plan finalized
- [ ] Communication channels established
- [ ] Rollback procedures documented

---

## Week Before Deployment

### Domain & SSL Setup
- [ ] Domain registered (GoDaddy, Namecheap, etc.)
- [ ] Domain transferred to hosting provider
- [ ] DNS configured for hosting provider
- [ ] SSL certificate requested (Let's Encrypt or commercial)
- [ ] Certificate validation complete
- [ ] CNAME/A records verified

### Secrets Management
- [ ] Generate secure JWT secret
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(32))"
  ```
- [ ] Generate database password
- [ ] Generate Redis auth token
- [ ] Generate WhatsApp verify token
- [ ] Collect all third-party API keys:
  - [ ] Anthropic API key
  - [ ] WhatsApp Cloud API token
  - [ ] WhatsApp Phone Number ID
- [ ] Store all secrets in platform vault
  - [ ] AWS Secrets Manager
  - [ ] DigitalOcean environment variables
  - [ ] GCP Secret Manager

### Infrastructure Setup
- [ ] Create AWS/GCP/Azure project
- [ ] Set up billing and cost alerts
- [ ] Create VPC/network
- [ ] Create security groups/firewall rules
- [ ] Set up S3/Cloud Storage
- [ ] Create ECR/Artifact Registry
- [ ] Set up CloudWatch/Cloud Logging
- [ ] Create SNS/Pub/Sub for alerts
- [ ] Create RDS/Cloud SQL database
- [ ] Create ElastiCache/Memorystore Redis
- [ ] Configure database backups
- [ ] Test database restoration

### Container Registry Setup
- [ ] Create API repository
- [ ] Create Web repository
- [ ] Configure image retention policy
- [ ] Set up image scanning
- [ ] Configure auto-deletion of old images

### CI/CD Pipeline
- [ ] Create GitHub Actions workflows or GitLab CI/CD
- [ ] Configure AWS IAM roles for deployment
- [ ] Set up ECR push permissions
- [ ] Configure ECS deployment permissions
- [ ] Test CI/CD pipeline with staging deployment

---

## 48 Hours Before Deployment

### Final Testing
- [ ] Full integration test run
  ```bash
  docker-compose -f docker-compose.yml up
  # Run all tests
  curl http://localhost:8000/api/v1/health
  curl http://localhost:3000
  ```
- [ ] Database migration tested
- [ ] Backup/restore tested
- [ ] Monitoring dashboards verified
- [ ] Alert thresholds configured
- [ ] Load test performed (if applicable)

### Documentation
- [ ] Deployment runbook finalized
- [ ] Rollback procedures documented
- [ ] Emergency contact list updated
- [ ] Documentation links verified
- [ ] Screenshots/screenshots taken for reference

### Infrastructure Verification
- [ ] Database connections verified
- [ ] Redis connection verified
- [ ] Load balancer configured
- [ ] SSL certificate installed
- [ ] DNS propagation checked
- [ ] CloudFront cache configured (if using)

---

## Deployment Day

### Pre-Deployment (Morning)
- [ ] Team briefing conducted
- [ ] Status page created/updated
- [ ] Communication channels active
- [ ] On-call engineer present
- [ ] Rollback plan reviewed
- [ ] Monitoring dashboards open

### Build & Push Container Images
- [ ] Build API image
  ```bash
  docker build -t realgen-api:latest apps/api/
  docker tag realgen-api:latest [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
  docker push [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
  ```
- [ ] Build Web image
  ```bash
  docker build -t realgen-web:latest apps/web/
  docker tag realgen-web:latest [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-web:latest
  docker push [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-web:latest
  ```
- [ ] Verify images in registry
- [ ] Tag images with release version

### Infrastructure Deployment (with Terraform)
- [ ] Validate Terraform configuration
  ```bash
  cd terraform/
  terraform validate
  terraform plan -var-file=production.tfvars
  ```
- [ ] Review plan output for any unexpected changes
- [ ] Apply infrastructure changes
  ```bash
  terraform apply -var-file=production.tfvars
  ```
- [ ] Verify all resources created
- [ ] Note output values (RDS endpoint, Redis endpoint, etc.)

### Database Initialization
- [ ] Connect to RDS database
- [ ] Run database schema initialization
- [ ] Seed initial data (if needed)
- [ ] Verify tables created successfully
- [ ] Test database connection from API

### Application Deployment
- [ ] Deploy API service
- [ ] Deploy Web service
- [ ] Wait for services to start
- [ ] Check container logs for errors
- [ ] Verify health endpoints responding

### Post-Deployment Verification
- [ ] Check API health endpoint
  ```bash
  curl https://yourdomain.com/api/v1/health
  ```
- [ ] Check frontend loads
  ```bash
  curl https://yourdomain.com
  ```
- [ ] Verify SSL certificate
  ```bash
  openssl s_client -connect yourdomain.com:443
  ```
- [ ] Check DNS resolution
  ```bash
  nslookup yourdomain.com
  dig yourdomain.com
  ```
- [ ] Verify all services healthy
  ```bash
  # From AWS ECS console or:
  aws ecs describe-services --cluster realgen-cluster --services realgen-api-service realgen-web-service
  ```

### Configuration Verification
- [ ] Environment variables loaded correctly
- [ ] Database connection string valid
- [ ] Redis connection string valid
- [ ] API keys configured
- [ ] CORS origins correct
- [ ] SSL certificates valid

### Smoke Tests
- [ ] Can create account
  ```bash
  POST https://yourdomain.com/api/v1/auth/signup
  ```
- [ ] Can login
  ```bash
  POST https://yourdomain.com/api/v1/auth/login
  ```
- [ ] Can create workspace
  ```bash
  POST https://yourdomain.com/api/v1/workspaces
  ```
- [ ] Can view leads
  ```bash
  GET https://yourdomain.com/api/v1/leads
  ```
- [ ] AI qualification works
  ```bash
  POST https://yourdomain.com/api/v1/leads/qualify
  ```
- [ ] Can receive WhatsApp webhook
- [ ] Celery tasks running successfully

### Monitoring & Alerting
- [ ] CloudWatch dashboards showing data
- [ ] Alerts configured and active
- [ ] Log groups receiving logs
- [ ] No critical errors in logs
- [ ] Performance metrics within expected ranges

### Communication
- [ ] Status page updated to "operational"
- [ ] Team notified of successful deployment
- [ ] Customer notification (if applicable)
- [ ] Documentation updated
- [ ] Deployment completion recorded

---

## Post-Deployment (First 24 Hours)

### Continuous Monitoring
- [ ] Check dashboards every 15 minutes
- [ ] Review logs for errors
- [ ] Monitor error rates
- [ ] Check database performance
- [ ] Monitor Redis memory usage
- [ ] Check API response times

### First 24-Hour Tasks
- [ ] Monitor for any alerts
- [ ] Document any issues encountered
- [ ] Verify backup ran successfully
- [ ] Verify all scheduled tasks running
- [ ] Check email/notification delivery
- [ ] Verify WhatsApp webhook delivery
- [ ] Performance baseline established

### Scaling Adjustments
- [ ] Review CPU/memory utilization
- [ ] Adjust auto-scaling policies if needed
- [ ] Check load balancer distribution
- [ ] Verify database connection pool
- [ ] Monitor Redis performance

### Issue Resolution
- [ ] Document any issues found
- [ ] Create tickets for improvements
- [ ] Plan follow-up optimizations
- [ ] Update runbooks based on learnings

---

## Post-Deployment (First Week)

### Stability Verification
- [ ] No critical errors observed
- [ ] Performance stable
- [ ] All integrations working
- [ ] Database performing well
- [ ] Backup/restore tested again

### Optimization
- [ ] Database query optimization
- [ ] Cache hit rates analyzed
- [ ] API response times optimized
- [ ] Frontend load times analyzed
- [ ] Static asset caching configured

### Security Hardening
- [ ] Security scan completed
- [ ] WAF rules configured
- [ ] Rate limiting verified
- [ ] DDOS protection enabled
- [ ] SSL/TLS configuration audited

### Team Training
- [ ] Team trained on new deployment
- [ ] Monitoring dashboards explained
- [ ] Incident response procedures reviewed
- [ ] Scaling procedures documented

---

## Rollback Checklist (If Needed)

If critical issues occur:

- [ ] Activate incident response team
- [ ] Document issue in detail
- [ ] Take snapshots of current state
- [ ] Begin rollback to previous version
  ```bash
  # Revert to previous image version
  aws ecs update-service \
    --cluster realgen-cluster \
    --service realgen-api-service \
    --force-new-deployment
  ```
- [ ] Restore database from backup if needed
  ```bash
  # AWS RDS restore
  aws rds restore-db-instance-from-db-snapshot \
    --db-instance-identifier realgen-db-restored \
    --db-snapshot-identifier realgen-db-backup-20240101
  ```
- [ ] Verify rollback successful
- [ ] Post-incident review scheduled
- [ ] Root cause analysis performed
- [ ] Fixes implemented before retry

---

## Success Criteria

Deployment is considered successful when:

- ✅ All services healthy (AWS ECS status)
- ✅ API responding to requests (< 1s latency)
- ✅ Frontend loads successfully
- ✅ Database operations working
- ✅ Authentication flow working
- ✅ AI qualification working
- ✅ WhatsApp webhooks processing
- ✅ No critical errors in logs
- ✅ Monitoring dashboards active
- ✅ Backups configured
- ✅ Team can access production environment
- ✅ Customer can access application

---

## Post-Deployment Maintenance

### Daily
- [ ] Check monitoring dashboards
- [ ] Review error logs
- [ ] Verify automated backups completed
- [ ] Check system resource usage

### Weekly
- [ ] Review performance metrics
- [ ] Update documentation as needed
- [ ] Plan scaling adjustments
- [ ] Review security logs

### Monthly
- [ ] Full system security audit
- [ ] Database optimization
- [ ] Cost analysis and optimization
- [ ] Disaster recovery drill
- [ ] Dependency updates review

---

## Contacts & Resources

### Deployment Team
- Lead: _________________ Phone: _________ Email: _________
- Backup: ________________ Phone: _________ Email: _________

### Vendor Support
- AWS Support: https://console.aws.amazon.com/support/
- Anthropic Support: https://support.anthropic.com/
- Meta WhatsApp Support: https://www.facebook.com/help/

### Documentation
- API Docs: https://yourdomain.com/api/v1/docs
- Infrastructure: https://github.com/yourorg/realgen/terraform/
- Deployment Guide: ./DEPLOYMENT_GUIDE.md
- Runbooks: ./runbooks/

### Monitoring
- CloudWatch: https://console.aws.amazon.com/cloudwatch/
- Error Tracking: https://sentry.io/organizations/yourorg/
- Uptime Monitor: https://uptime.com/yourmonitor/

---

## Notes

Use this section to record any special circumstances or notes:

```
Date: ________________
Deployed By: _________
Deployment Time: _____
Any Issues: __________
Follow-up Items: _____
```

