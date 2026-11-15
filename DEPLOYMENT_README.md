# RealGen CRM - Production Deployment Package

Complete deployment infrastructure and documentation for deploying RealGen CRM Phase 3 (WhatsApp & AI Qualification) to production.

---

## 📦 What's Included

### Docker & Container Configuration
- **`docker-compose.yml`** - Complete multi-service orchestration with PostgreSQL, Redis, FastAPI, Next.js, Nginx, and Celery
- **`apps/api/Dockerfile`** - Multi-stage build for optimized FastAPI image
- **`apps/web/Dockerfile`** - Multi-stage build for optimized Next.js image
- **`nginx.conf`** - Production-grade Nginx configuration with SSL/TLS, security headers, rate limiting

### Environment & Configuration
- **`.env.production`** - Production environment template with all required variables
- **`terraform.tfvars.example`** - Example Terraform variables for AWS deployment

### Infrastructure as Code (Terraform)
Complete AWS infrastructure provisioning:
- **`terraform/main.tf`** - VPC, subnets, internet gateways, security groups
- **`terraform/rds.tf`** - PostgreSQL database with backups and monitoring
- **`terraform/ecs.tf`** - ECS cluster, services, task definitions, auto-scaling
- **`terraform/redis.tf`** - ElastiCache Redis with security and monitoring
- **`terraform/networking.tf`** - Route53 DNS, ACM certificates, CloudFront
- **`terraform/monitoring.tf`** - CloudWatch dashboards, alarms, SNS topics
- **`terraform/variables.tf`** - All configurable variables
- **`terraform/outputs.tf`** - Infrastructure outputs

### Documentation
- **`QUICK_START_DEPLOYMENT.md`** - 5-minute deployment for DigitalOcean, AWS, or GCP
- **`DEPLOYMENT_GUIDE.md`** - Comprehensive deployment guide (50+ pages)
  - Pre-deployment checklist
  - Infrastructure setup (AWS, DigitalOcean, GCP)
  - Database configuration
  - Environment setup
  - Docker deployment
  - CI/CD pipeline setup
  - Monitoring & logging
  - SSL/TLS configuration
  - Scaling considerations
- **`DEPLOYMENT_CHECKLIST.md`** - Phase-by-phase checklist for deployment day
- **`TROUBLESHOOTING.md`** - Common issues and solutions

---

## 🚀 Quick Start

### Choose Your Platform

#### Option 1: DigitalOcean (Easiest - $30-40/month)
```bash
# 1. Create droplet with Docker
# 2. SSH into droplet and run:
git clone https://github.com/yourusername/realgen.git
cd realgen
cp .env.production .env
# Edit .env with your secrets
docker-compose up -d

# 3. Configure domain and SSL
# 4. Done!
```

#### Option 2: AWS (Most Powerful - $90-100/month)
```bash
# 1. Set up AWS account and CLI
# 2. Deploy infrastructure:
cd terraform/
terraform init
terraform plan -var-file=production.tfvars
terraform apply -var-file=production.tfvars

# 3. Build and push images:
docker build -t realgen-api:latest apps/api/
docker push [ACCOUNT].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
# (same for web)

# 4. Deploy to ECS
aws ecs update-service --cluster realgen-cluster --service realgen-api-service --force-new-deployment
```

#### Option 3: Google Cloud Run (Simplest - $50-60/month)
```bash
# 1. Create GCP project
gcloud projects create realgen-prod

# 2. Deploy services:
gcloud run deploy realgen-api --source ./apps/api --region us-central1
gcloud run deploy realgen-web --source ./apps/web --region us-central1

# 3. Configure custom domain
# 4. Done!
```

**See `QUICK_START_DEPLOYMENT.md` for detailed steps.**

---

## 📋 Deployment Files Overview

### For Docker Compose Deployment (DigitalOcean/Self-Hosted)

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Main orchestration file - defines all services |
| `nginx.conf` | Web server config with SSL, rate limiting, security headers |
| `.env.production` | Environment variables template |
| `QUICK_START_DEPLOYMENT.md` | Quick 5-minute guide |
| `DEPLOYMENT_GUIDE.md` | Comprehensive reference |

### For Terraform Deployment (AWS)

| File | Purpose |
|------|---------|
| `terraform/main.tf` | VPC, networking, security groups |
| `terraform/rds.tf` | Database setup with backups |
| `terraform/ecs.tf` | Container orchestration |
| `terraform/redis.tf` | Caching layer |
| `terraform/networking.tf` | DNS, SSL certificates |
| `terraform/monitoring.tf` | CloudWatch alerts, dashboards |
| `terraform/variables.tf` | Configuration parameters |
| `terraform/terraform.tfvars.example` | Example values |

### Documentation Files

| File | Purpose |
|------|---------|
| `DEPLOYMENT_README.md` | This file - overview of all resources |
| `QUICK_START_DEPLOYMENT.md` | 5-minute deployment guide |
| `DEPLOYMENT_GUIDE.md` | 50+ page comprehensive guide |
| `DEPLOYMENT_CHECKLIST.md` | Day-of deployment checklist |
| `TROUBLESHOOTING.md` | Problem solving guide |

---

## 🔑 Key Features

### Security
- ✅ SSL/TLS with Let's Encrypt
- ✅ Security headers (HSTS, CSP, X-Frame-Options)
- ✅ Rate limiting per IP
- ✅ Non-root containers
- ✅ Secrets management (Secrets Manager, Parameter Store)
- ✅ Database encryption at rest
- ✅ Redis auth tokens

### High Availability
- ✅ Multi-AZ deployment (AWS)
- ✅ RDS Multi-AZ with automatic failover
- ✅ Redis cluster with failover
- ✅ Application auto-scaling
- ✅ Load balancing

### Monitoring & Logging
- ✅ CloudWatch dashboards
- ✅ Automated alerts
- ✅ Centralized logging
- ✅ Performance metrics
- ✅ Error tracking

### Backup & Recovery
- ✅ Automatic database backups (30 days retention)
- ✅ Backup testing procedures
- ✅ Disaster recovery documentation
- ✅ Quick restore procedures

### CI/CD Ready
- ✅ GitHub Actions workflow
- ✅ GitLab CI/CD pipeline
- ✅ Automated testing
- ✅ Auto deployment on push

---

## 📊 Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                        Internet                         │
└─────────────────────────────────────────────────────────┘
                            │
                   Domain: yourdomain.com
                            │
        ┌───────────────────┴───────────────────┐
        │                                       │
   ┌────▼─────┐                         ┌──────▼──────┐
   │   Nginx   │ (SSL/TLS Termination)  │  Nginx      │
   │ Reverse   │ (Rate Limiting)        │ Load        │
   │ Proxy     │ (Security Headers)     │ Balancer    │
   └────┬─────┘                         └──────┬──────┘
        │                                      │
   ┌────┴──────────────────────────────────────┴────┐
   │                  VPC / Network                 │
   │                                                │
   │  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
   │  │   API    │  │   Web    │  │  Celery  │    │
   │  │ FastAPI  │  │  Next.js │  │  Worker  │    │
   │  │          │  │          │  │          │    │
   │  │(8000)    │  │(3000)    │  │(8000)    │    │
   │  └────┬─────┘  └────┬─────┘  └────┬─────┘    │
   │       │             │             │          │
   │  ┌────┴─────────────┴─────────────┴────┐    │
   │  │       PostgreSQL (RDS)              │    │
   │  │  - realgen_db                       │    │
   │  │  - Backups (30 days)               │    │
   │  │  - Multi-AZ failover               │    │
   │  └─────────────────────────────────────┘    │
   │                                              │
   │  ┌───────────────────────────────────────┐  │
   │  │    Redis (ElastiCache)                │  │
   │  │  - Cache layer                        │  │
   │  │  - Message broker (Celery)           │  │
   │  └───────────────────────────────────────┘  │
   │                                              │
   └──────────────────────────────────────────────┘
        │                                    │
    ┌───▼───┐                          ┌────▼──────┐
    │ Route │                          │ CloudWatch│
    │ 53    │                          │ Logging   │
    │ DNS   │                          │ Alerts    │
    └───────┘                          └───────────┘
```

---

## 🛠️ Tech Stack

### Backend
- **Framework**: FastAPI 0.115+
- **Server**: Uvicorn with Gunicorn
- **Database**: PostgreSQL 15+
- **Cache**: Redis 7+
- **Task Queue**: Celery
- **Python**: 3.12+

### Frontend
- **Framework**: Next.js 14+
- **Runtime**: Node.js 20+
- **Language**: TypeScript
- **Styling**: Tailwind CSS

### Infrastructure
- **Containers**: Docker
- **Orchestration**: Docker Compose or ECS
- **IaC**: Terraform
- **Reverse Proxy**: Nginx
- **DNS**: Route53 or DigitalOcean DNS
- **SSL**: Let's Encrypt (Certbot)

### Monitoring
- **Metrics**: CloudWatch / DataDog
- **Logging**: CloudWatch Logs / ELK
- **Alerting**: SNS / PagerDuty
- **APM**: (optional) New Relic / Datadog

---

## 📚 Documentation Structure

```
realgen/
├── DEPLOYMENT_README.md          ← START HERE
├── QUICK_START_DEPLOYMENT.md     ← For fast deployment
├── DEPLOYMENT_GUIDE.md           ← Comprehensive reference
├── DEPLOYMENT_CHECKLIST.md       ← Day-of deployment
├── TROUBLESHOOTING.md            ← Problem solving
├── docker-compose.yml            ← Docker config
├── nginx.conf                    ← Web server config
├── .env.production               ← Environment template
└── terraform/                    ← Infrastructure as Code
    ├── main.tf
    ├── rds.tf
    ├── ecs.tf
    ├── redis.tf
    ├── networking.tf
    ├── monitoring.tf
    ├── variables.tf
    ├── outputs.tf
    └── terraform.tfvars.example
```

---

## 🔄 Deployment Workflow

### 1. Preparation (1-2 weeks before)
- [ ] Read `DEPLOYMENT_GUIDE.md` pre-deployment section
- [ ] Follow pre-deployment checklist
- [ ] Set up accounts (AWS/DigitalOcean/GCP)
- [ ] Generate secrets and API keys
- [ ] Configure domain and DNS

### 2. Quick Deployment (Choose one)
- **For DigitalOcean**: Follow `QUICK_START_DEPLOYMENT.md` Option 1
- **For AWS**: Follow `QUICK_START_DEPLOYMENT.md` Option 2
- **For GCP**: Follow `QUICK_START_DEPLOYMENT.md` Option 3

### 3. Deployment Day
- [ ] Follow `DEPLOYMENT_CHECKLIST.md`
- [ ] Deploy services
- [ ] Run smoke tests
- [ ] Monitor for first 24 hours

### 4. Production Operations
- [ ] Monitor dashboards
- [ ] Keep backups configured
- [ ] Plan scaling as needed
- [ ] Refer to `TROUBLESHOOTING.md` if issues arise

---

## 🆘 Troubleshooting

Common issues and solutions are documented in `TROUBLESHOOTING.md`.

**Quick links:**
- Docker issues → Search "Docker & Container Issues"
- Database errors → Search "Database Issues"
- Network problems → Search "Network & DNS Issues"
- Performance issues → Search "Performance Issues"

---

## 📞 Support

### Before Opening an Issue
1. Check `TROUBLESHOOTING.md`
2. Review deployment logs: `docker-compose logs -f`
3. Check CloudWatch/platform logs
4. Verify environment variables are set correctly

### Getting Help
- **Terraform issues**: Run `terraform validate && terraform plan`
- **Docker issues**: Run `docker-compose logs` for specific service
- **API issues**: Check `/api/v1/docs` Swagger UI
- **Database issues**: Connect directly and verify connectivity

---

## 🎯 Next Steps After Deployment

### Immediate (First Day)
1. [ ] Monitor application health
2. [ ] Verify all integrations working
3. [ ] Test critical user flows
4. [ ] Set up monitoring alerts
5. [ ] Document any issues

### Short-term (First Week)
1. [ ] Optimize database queries
2. [ ] Configure caching strategy
3. [ ] Set up CI/CD pipeline
4. [ ] Train team on operations
5. [ ] Plan scaling if needed

### Long-term (Month 1+)
1. [ ] Implement advanced monitoring
2. [ ] Set up disaster recovery drills
3. [ ] Optimize costs
4. [ ] Plan for growth
5. [ ] Schedule security audit

---

## 📊 Cost Estimates

### Minimal (Development/Testing)
- DigitalOcean Basic: ~$30/month
- All-in-one droplet

### Standard (Production)
- DigitalOcean: ~$50-100/month
- AWS: ~$100-150/month
- GCP: ~$80-120/month

### High Availability (Recommended for Production)
- AWS with RDS Multi-AZ: ~$150-250/month
- Includes redundancy and auto-failover

---

## 🔐 Security Considerations

✅ Implemented:
- SSL/TLS encryption in transit
- Database encryption at rest
- Non-root containers
- Security headers
- Rate limiting
- CORS protection
- Secret management

⚠️ Additional steps for mature deployment:
- Enable WAF (Web Application Firewall)
- Set up DDoS protection
- Implement request signing
- Regular security audits
- Penetration testing

---

## 📄 File Descriptions

### Main Configuration Files

**`docker-compose.yml`**
- Orchestrates 7 services (PostgreSQL, Redis, API, Web, Celery, Nginx)
- Development-friendly with volume mounts
- Can be used for production with minimal changes
- Includes health checks and dependencies

**`nginx.conf`**
- Production-grade web server configuration
- Handles SSL/TLS termination
- Implements security best practices (HSTS, CSP, etc.)
- Rate limiting per IP
- Reverse proxy configuration
- Can be used on any platform (AWS, DigitalOcean, etc.)

**`.env.production`**
- Template for all production environment variables
- Includes extensive documentation
- Covers database, Redis, JWT, AI services, messaging
- Ready to copy and customize

### Terraform Files

**Infrastructure as Code for AWS:**
- Complete production setup
- Multi-AZ redundancy
- Auto-scaling
- Monitoring and alerting
- Security best practices
- Easy to customize and version control

---

## 🚀 Deployment Platforms Supported

| Platform | Recommended Use | Complexity | Cost |
|----------|-----------------|-----------|------|
| **Docker Compose** | Development, testing, simple production | Low | Variable |
| **DigitalOcean** | Small to medium production | Low | $$ |
| **AWS (ECS)** | Scalable production, enterprise | Medium | $$$ |
| **AWS (Lambda/Fargate)** | Serverless, variable load | Medium | $ |
| **Google Cloud Run** | Serverless, simple setup | Low | $ |
| **Kubernetes** | Large scale, complex setup | High | $$$ |

---

## 📞 Questions?

1. **Is this production-ready?** Yes, all components follow production best practices.
2. **Can I use this for development?** Yes, use docker-compose locally.
3. **How do I customize it?** Edit config files and Terraform variables.
4. **What if I need help?** Check TROUBLESHOOTING.md or refer to platform documentation.
5. **How do I scale?** AWS and GCP support auto-scaling; see DEPLOYMENT_GUIDE.md.

---

## ✅ Deployment Verification Checklist

After deployment, verify these items:

- [ ] Domain resolves: `nslookup yourdomain.com`
- [ ] SSL works: `openssl s_client -connect yourdomain.com:443`
- [ ] API responds: `curl https://yourdomain.com/api/v1/health`
- [ ] Frontend loads: Open `https://yourdomain.com` in browser
- [ ] Can authenticate: Log in with test account
- [ ] Database connected: Can create/read data
- [ ] Redis working: Celery tasks processing
- [ ] WhatsApp webhook: Configured and receiving
- [ ] Backups running: Verify backup schedule
- [ ] Monitoring active: Dashboards updating

---

## 🎉 Success!

Your RealGen CRM is now ready for production deployment. Choose your platform and follow the appropriate quick-start guide:

- **DigitalOcean?** → `QUICK_START_DEPLOYMENT.md` Option 1
- **AWS?** → `QUICK_START_DEPLOYMENT.md` Option 2  
- **GCP?** → `QUICK_START_DEPLOYMENT.md` Option 3

Happy deploying! 🚀

---

**Last Updated**: January 2024  
**Version**: 1.0.0  
**For**: RealGen CRM Phase 3 - WhatsApp & AI Qualification
