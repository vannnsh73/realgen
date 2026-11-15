# RealGen CRM - Deployment Quick Reference Card

**Print this or keep in a browser tab during deployment.**

---

## 🚀 Quick Commands

### Docker Compose (DigitalOcean)
```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f api
docker-compose logs -f web

# Stop services
docker-compose down

# Health check
curl http://localhost:8000/api/v1/health
curl http://localhost:3000

# Database access
docker-compose exec postgres psql -U realgen_user -d realgen_db

# Redis access
docker-compose exec redis redis-cli -a password
```

### AWS Terraform
```bash
# Initialize
cd terraform/
terraform init

# Plan
terraform plan -var-file=production.tfvars

# Deploy
terraform apply -var-file=production.tfvars

# Destroy (if needed)
terraform destroy -var-file=production.tfvars

# View outputs
terraform output
```

### Docker Image Building
```bash
# Build images
docker build -t realgen-api:latest apps/api/
docker build -t realgen-web:latest apps/web/

# Push to AWS ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com

docker tag realgen-api:latest [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
docker push [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
```

---

## 🔑 Required Secrets

```
JWT_SECRET=                    # python -c "import secrets; print(secrets.token_urlsafe(32))"
POSTGRES_PASSWORD=             # Use strong password (16+ chars)
REDIS_PASSWORD=                # Use strong password (16+ chars)
DATABASE_URI=                  # postgresql+psycopg2://user:pass@host:5432/db
REDIS_URL=                     # redis://:password@host:6379/0
ANTHROPIC_API_KEY=             # From console.anthropic.com
WHATSAPP_API_TOKEN=            # From Meta Business Platform
WHATSAPP_PHONE_NUMBER_ID=      # From WhatsApp settings
WHATSAPP_VERIFY_TOKEN=         # Create your own secure token
CORS_ORIGINS=                  # ["https://yourdomain.com"]
NEXT_PUBLIC_API_URL=           # https://yourdomain.com
```

---

## ✅ Pre-Deployment Checklist

- [ ] All secrets generated
- [ ] .env.production filled out
- [ ] Domain registered
- [ ] DNS provider configured
- [ ] Account created (DO/AWS/GCP)
- [ ] Backups plan documented
- [ ] Team briefed
- [ ] Status page prepared

---

## 📊 Architecture Quick View

```
Domain (yourdomain.com)
         ↓
      Nginx (HTTPS)
      ├─ Rate limiting
      ├─ Security headers
      └─ SSL/TLS termination
         ↓
    Load Balancer
    ├─ /api/* → API
    └─ /* → Frontend
         ↓
    ┌────┴────┐
    ↓         ↓
   API       Web
 (8000)    (3000)
    ├────────┤
    ↓        ↓
PostgreSQL  Redis
   (DB)    (Cache)
```

---

## 🚨 Common Issues

| Issue | Quick Fix |
|-------|-----------|
| Port in use | `lsof -i :8000` then `kill -9 <PID>` |
| DB connection failed | Check DATABASE_URI in .env |
| API 500 error | `docker-compose logs api` |
| Frontend blank | Check NEXT_PUBLIC_API_URL |
| SSL certificate error | Check domain DNS resolution |
| Redis not responding | `docker-compose restart redis` |
| Out of memory | `docker stats` to check usage |

See **TROUBLESHOOTING.md** for detailed solutions.

---

## 📈 Monitoring Quick Links

### DigitalOcean
- Dashboard: https://cloud.digitalocean.com/
- Logs: SSH into droplet, then `docker-compose logs -f`

### AWS
- CloudWatch: https://console.aws.amazon.com/cloudwatch/
- ECS: https://console.aws.amazon.com/ecs/
- RDS: https://console.aws.amazon.com/rds/
- Logs: `aws logs tail /ecs/realgen-api --follow`

### Google Cloud
- Cloud Console: https://console.cloud.google.com/
- Cloud Run: https://console.cloud.google.com/run
- Logs: `gcloud logging read --limit 50`

---

## 🔍 Health Checks

```bash
# API health
curl https://yourdomain.com/api/v1/health
# Response: {"status": "ok"}

# Database
curl -X POST https://yourdomain.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "test@test.com", "password": "test"}'

# Frontend
curl https://yourdomain.com | grep -q "<!DOCTYPE" && echo "OK"

# SSL certificate
openssl s_client -connect yourdomain.com:443 -showcerts

# DNS
nslookup yourdomain.com
```

---

## 📱 WhatsApp Webhook

**Endpoint**: `https://yourdomain.com/api/v1/webhooks/whatsapp`

**In Meta Business Platform:**
1. Settings → Webhook
2. Callback URL: `https://yourdomain.com/api/v1/webhooks/whatsapp`
3. Verify Token: (your WHATSAPP_VERIFY_TOKEN)
4. Subscribe to: messages webhook

**Test webhook:**
```bash
curl -X POST https://yourdomain.com/api/v1/webhooks/whatsapp \
  -H "Content-Type: application/json" \
  -d '{"object":"whatsapp_business_account"}'
```

---

## 🔄 Deployment Commands (By Platform)

### DigitalOcean
```bash
# 1. SSH into droplet
ssh root@droplet-ip

# 2. Clone and setup
cd /opt && git clone repo && cd realgen
cp .env.production .env
# Edit .env

# 3. Deploy
docker-compose up -d

# 4. Monitor
docker-compose logs -f
```

### AWS
```bash
# 1. Deploy infrastructure
cd terraform
terraform apply -var-file=production.tfvars

# 2. Build images
docker build -t realgen-api apps/api/
docker build -t realgen-web apps/web/

# 3. Push to ECR
aws ecr get-login-password --region us-east-1 | docker login ...
docker push [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-api

# 4. Deploy to ECS
aws ecs update-service --cluster realgen-cluster \
  --service realgen-api-service --force-new-deployment
```

### GCP
```bash
# 1. Create project
gcloud projects create realgen-prod

# 2. Deploy API
gcloud run deploy realgen-api \
  --source ./apps/api \
  --region us-central1

# 3. Deploy Web
gcloud run deploy realgen-web \
  --source ./apps/web \
  --region us-central1

# 4. Configure domain
gcloud run domain-mappings create --domain yourdomain.com
```

---

## 📊 Performance Targets

| Metric | Target | Check Command |
|--------|--------|---------------|
| API Response | < 500ms | `curl -w "%{time_total}s" ...` |
| Frontend Load | < 2s | Browser DevTools timing |
| Database Query | < 100ms | Enable query logging |
| Error Rate | < 0.1% | CloudWatch metrics |
| Uptime | > 99.9% | Monitoring dashboard |

---

## 🔐 Security Checklist

- [ ] HTTPS enabled (green lock)
- [ ] CORS restricted to your domain
- [ ] Rate limiting enabled
- [ ] Security headers present
- [ ] Database encrypted at rest
- [ ] Secrets not in git
- [ ] Backups configured
- [ ] Monitoring alerts active

---

## 📞 During Deployment

**Keep These Open:**
1. DEPLOYMENT_CHECKLIST.md (follow steps)
2. TROUBLESHOOTING.md (for issues)
3. Your platform dashboard (monitor)
4. SSH/terminal (for commands)
5. Status page (update team)

**Key Contacts:**
- Lead: _______________
- Backup: _______________
- DB Admin: _______________
- On-Call: _______________

---

## ✅ Verification Steps (Do These After Deployment)

```bash
# 1. Check services running
docker-compose ps
# OR
aws ecs describe-services --cluster realgen-cluster

# 2. API health
curl https://yourdomain.com/api/v1/health

# 3. Frontend
open https://yourdomain.com

# 4. Authentication
# Try login with test account

# 5. Database
# Try creating a lead

# 6. Logs
docker-compose logs -f
# OR
aws logs tail /ecs/realgen-api --follow

# 7. Monitoring
# Check dashboard for metrics

# 8. WhatsApp
# Test webhook is receiving
```

---

## 🎯 Post-Deployment (First 24 Hours)

1. **Hour 0-1**: Monitor for errors, test core functionality
2. **Hour 1-6**: Check performance metrics, verify backups
3. **Hour 6-12**: Optimize any slow queries, test scaling
4. **Hour 12-24**: Full system test, stress test if needed
5. **Day 2+**: Scheduled monitoring, plan improvements

---

## 📝 Emergency Contacts

| Role | Name | Phone | Email |
|------|------|-------|-------|
| Deployment Lead | | | |
| Database Admin | | | |
| DevOps Engineer | | | |
| On-Call | | | |

---

## 🆘 Emergency Procedures

**If API won't start:**
```bash
docker-compose logs api
# Check environment: DATABASE_URI, REDIS_URL
# Check database is up: docker-compose ps postgres
```

**If database won't connect:**
```bash
docker-compose exec postgres pg_isready
# Check PASSWORD matches POSTGRES_PASSWORD
# Check host is 'postgres' (not localhost)
```

**If frontend won't load:**
```bash
# Check API_URL is correct
docker-compose exec web env | grep API_URL
# Check CORS is configured
docker-compose logs api | grep CORS
```

**If services keep crashing:**
```bash
docker-compose logs
# Look for error stack traces
# Check resource limits: docker stats
# Increase memory if needed
```

---

## 💰 Cost Monitoring

### DigitalOcean
- Check: https://cloud.digitalocean.com/account/billing

### AWS
- Check: https://console.aws.amazon.com/cost
- Estimate: Terraform output `deployment_cost`
- Set budget alert: Console → Billing → Budget Alerts

### GCP
- Check: https://console.cloud.google.com/billing
- Monitor: Cloud Console → Billing

---

## 📚 Documentation Map

| Task | Document |
|------|----------|
| Understand deployment | DEPLOYMENT_README.md |
| Quick 5-min setup | QUICK_START_DEPLOYMENT.md |
| Reference guide | DEPLOYMENT_GUIDE.md |
| Deployment day | DEPLOYMENT_CHECKLIST.md |
| Fix issues | TROUBLESHOOTING.md |
| Quick answers | This file |

---

## 🎉 Success Indicators

✅ You're good when:
- Domain resolves
- SSL certificate valid
- API responds with 200
- Frontend loads
- Can login
- Database operations work
- No critical errors in logs
- Monitoring shows data
- Team can access

---

## ⏱️ Timeline Summary

| Phase | Time | Owner |
|-------|------|-------|
| Pre-deployment | 1-2 weeks | Team |
| Deployment day | 2-3 hours | Lead + Engineer |
| First 24 hours | Continuous | On-call |
| Week 1 | Daily review | DevOps |
| Month 1+ | Weekly review | Team |

---

**REMEMBER: When in doubt, check TROUBLESHOOTING.md or review deployment logs.**

**Print this card and keep it handy during deployment! 📋**
