# RealGen CRM - Quick Start Deployment Guide

## 5-Minute Deployment Overview

This guide takes you from development to production in the fastest way possible using Docker Compose and a cloud hosting provider.

---

## Option 1: DigitalOcean (Easiest - Recommended for First-Time)

### Step 1: Create a DigitalOcean Account
1. Go to https://www.digitalocean.com/
2. Sign up and add payment method
3. Create a project for RealGen

### Step 2: Set Up Docker Droplet
```bash
# Create a droplet with Docker pre-installed
# Dashboard > Create Droplet > Choose Ubuntu 22.04 LTS
# Select: Docker pre-installed
# Size: $24/month (4GB RAM, 2vCPU) minimum
# Region: Select closest to your users
# Authentication: SSH key
```

### Step 3: Connect to Droplet
```bash
# SSH into your droplet
ssh root@your-droplet-ip

# Update system
apt-get update && apt-get upgrade -y

# Install Docker Compose
apt-get install docker-compose -y

# Clone your repository
cd /opt
git clone https://github.com/yourusername/realgen.git
cd realgen
```

### Step 4: Configure Environment
```bash
# Copy production env template
cp .env.production .env

# Edit with your secrets
nano .env

# Required values:
# JWT_SECRET=<generate-with-python-command>
# POSTGRES_PASSWORD=<strong-password>
# REDIS_PASSWORD=<strong-password>
# ANTHROPIC_API_KEY=<from-console.anthropic.com>
# WHATSAPP_API_TOKEN=<from-meta-business>
# CORS_ORIGINS=["https://yourdomain.com"]
```

### Step 5: Deploy with Docker Compose
```bash
# Create .env for docker-compose
cat > .env.docker << EOF
ENVIRONMENT=production
POSTGRES_USER=realgen_user
POSTGRES_PASSWORD=your-secure-password
POSTGRES_DB=realgen_db
REDIS_PASSWORD=your-redis-password
EOF

# Start services
docker-compose -f docker-compose.yml up -d

# Wait for services to start (1-2 minutes)
sleep 30

# Check status
docker-compose ps

# View logs
docker-compose logs -f api
```

### Step 6: Configure Domain
```bash
# In DigitalOcean Networking
# 1. Add domain
# 2. Create A record pointing to droplet IP
# 3. Wait 15 minutes for DNS propagation

# Test DNS
nslookup yourdomain.com
```

### Step 7: Set Up SSL with Let's Encrypt
```bash
# Install Certbot
apt-get install certbot -y

# Get certificate
certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com

# Certificate will be at:
# /etc/letsencrypt/live/yourdomain.com/fullchain.pem
# /etc/letsencrypt/live/yourdomain.com/privkey.pem

# Update nginx.conf with paths
# Then restart nginx in docker-compose
```

### Step 8: Verify Deployment
```bash
# Test API
curl https://yourdomain.com/api/v1/health

# Test frontend
curl https://yourdomain.com

# View real-time logs
docker-compose logs -f

# Access dashboard
# https://yourdomain.com
```

### Step 9: Set Up Automated Backups
```bash
# DigitalOcean Dashboard > Backups > Enable weekly backups
# Cost: Adds 20% to droplet cost (recommended)

# Alternatively, manual backup:
docker exec realgen-db pg_dump -U realgen_user realgen_db | gzip > backup_$(date +%Y%m%d).sql.gz
```

---

## Option 2: AWS (More Powerful - Better for Scale)

### Step 1: Create AWS Account
1. Go to https://aws.amazon.com/
2. Sign up for AWS account
3. Create IAM user with deployment permissions

### Step 2: Deploy with Terraform
```bash
# Install Terraform
curl https://releases.hashicorp.com/terraform/1.6.0/terraform_1.6.0_linux_amd64.zip -o terraform.zip
unzip terraform.zip
sudo mv terraform /usr/local/bin/

# Clone repo
git clone https://github.com/yourusername/realgen.git
cd realgen/terraform

# Create production variables
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values

# Initialize Terraform
terraform init

# Plan deployment
terraform plan -var-file=terraform.tfvars

# Deploy infrastructure
terraform apply -var-file=terraform.tfvars
# Review plan, type "yes" to confirm
```

### Step 3: Build and Push Docker Images
```bash
# Authenticate with AWS ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com

# Build and push API
docker build -t realgen-api:latest apps/api/
docker tag realgen-api:latest [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest
docker push [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-api:latest

# Build and push Web
docker build -t realgen-web:latest apps/web/
docker tag realgen-web:latest [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-web:latest
docker push [ACCOUNT_ID].dkr.ecr.us-east-1.amazonaws.com/realgen-web:latest
```

### Step 4: Deploy to ECS
```bash
# Update task definitions with image URIs from terraform output
aws ecs update-service \
  --cluster realgen-cluster \
  --service realgen-api-service \
  --force-new-deployment

aws ecs update-service \
  --cluster realgen-cluster \
  --service realgen-web-service \
  --force-new-deployment

# Monitor deployment
aws ecs describe-services \
  --cluster realgen-cluster \
  --services realgen-api-service realgen-web-service
```

### Step 5: Configure DNS
```bash
# Get ALB DNS from terraform output
terraform output alb_dns_name

# In Route53:
# 1. Create A record
# 2. Alias to ALB
# 3. Set routing policy to "Simple routing"
```

### Step 6: Verify Deployment
```bash
# Wait 2-3 minutes for services to be healthy
sleep 120

# Check health
curl https://yourdomain.com/api/v1/health

# View logs
aws logs tail /ecs/realgen-api --follow
```

---

## Option 3: Google Cloud Run (Serverless - Lowest Setup)

### Step 1: Create GCP Project
```bash
# Install gcloud CLI
# https://cloud.google.com/sdk/docs/install

gcloud auth login
gcloud projects create realgen-prod --name="RealGen CRM"
gcloud config set project realgen-prod
```

### Step 2: Enable Required APIs
```bash
gcloud services enable \
  container.googleapis.com \
  run.googleapis.com \
  sqladmin.googleapis.com \
  redis.googleapis.com
```

### Step 3: Set Up Cloud SQL
```bash
# Create PostgreSQL instance
gcloud sql instances create realgen-db \
  --database-version=POSTGRES_15 \
  --tier=db-f1-micro \
  --region=us-central1

# Create database
gcloud sql databases create realgen_db \
  --instance=realgen-db

# Create user
gcloud sql users create realgen_user \
  --instance=realgen-db \
  --password=strong-secure-password
```

### Step 4: Set Up Memorystore Redis
```bash
gcloud redis instances create realgen-redis \
  --size=2 \
  --region=us-central1 \
  --redis-version=7.0
```

### Step 5: Deploy API
```bash
# Build and push to Artifact Registry
gcloud builds submit \
  --tag gcr.io/realgen-prod/realgen-api apps/api/

# Deploy to Cloud Run
gcloud run deploy realgen-api \
  --image gcr.io/realgen-prod/realgen-api \
  --platform managed \
  --region us-central1 \
  --set-env-vars=DATABASE_URI=postgresql://...,REDIS_URL=redis://...
```

### Step 6: Deploy Web
```bash
# Build and push
gcloud builds submit \
  --tag gcr.io/realgen-prod/realgen-web apps/web/

# Deploy
gcloud run deploy realgen-web \
  --image gcr.io/realgen-prod/realgen-web \
  --platform managed \
  --region us-central1 \
  --set-env-vars=NEXT_PUBLIC_API_URL=https://realgen-api-xxxxx.a.run.app
```

### Step 7: Configure Custom Domain
```bash
# Add domain mapping
gcloud run domain-mappings create \
  --domain=yourdomain.com \
  --service=realgen-web

# Update DNS with provided CNAME
```

---

## Verify Your Deployment (Any Platform)

### 1. Test API
```bash
# Health check
curl https://yourdomain.com/api/v1/health
# Response: {"status": "ok"}

# API documentation
open https://yourdomain.com/api/v1/docs
```

### 2. Test Frontend
```bash
# Open in browser
open https://yourdomain.com

# Should load login page
```

### 3. Test Authentication
```bash
# Create account
curl -X POST https://yourdomain.com/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@yourdomain.com",
    "password": "secure-password-123",
    "full_name": "Admin User"
  }'

# Login
curl -X POST https://yourdomain.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@yourdomain.com",
    "password": "secure-password-123"
  }'
```

### 4. Monitor Application
```bash
# DigitalOcean: docker-compose logs -f
# AWS: aws logs tail /ecs/realgen-api --follow
# GCP: gcloud run logs read realgen-api --limit 50
```

---

## Post-Deployment Checklist

- [ ] Domain resolves correctly
- [ ] SSL certificate valid (green lock in browser)
- [ ] API health check passes
- [ ] Frontend loads
- [ ] Can create account
- [ ] Can login
- [ ] Database backups configured
- [ ] Monitoring alerts configured
- [ ] Email notifications working
- [ ] WhatsApp webhook configured

---

## Troubleshooting

### "Connection refused to database"
```bash
# Check database is running
# DigitalOcean: docker-compose exec postgres psql -U realgen_user -d realgen_db
# AWS: aws rds describe-db-instances --query 'DBInstances[0].DBInstanceStatus'
# GCP: gcloud sql instances describe realgen-db --format='value(state)'

# Verify connection string in environment
# Format: postgresql://username:password@host:port/database
```

### "API returning 500 errors"
```bash
# View logs
# DigitalOcean: docker-compose logs -f api
# AWS: aws logs tail /ecs/realgen-api --follow
# GCP: gcloud run logs read realgen-api

# Check environment variables
# DigitalOcean: docker-compose exec api env | grep DATABASE
# AWS: Check ECS task definition environment
# GCP: Check Cloud Run environment variables
```

### "Frontend showing blank page"
```bash
# Clear cache
# Ctrl+Shift+Delete (or Cmd+Shift+Delete on Mac)

# Check browser console
# F12 > Console tab
# Look for errors

# Verify API URL
# Should match NEXT_PUBLIC_API_URL environment variable
```

### "SSL certificate errors"
```bash
# Verify certificate installed
# openssl s_client -connect yourdomain.com:443 -showcerts

# Renew certificate (Let's Encrypt auto-renews monthly)
# certbot renew --dry-run  # Test
# certbot renew  # Actual renewal

# For AWS/GCP, certificate should auto-renew
```

---

## Cost Estimates (Monthly)

### DigitalOcean
- Basic Droplet (4GB, 2vCPU): $24
- Database: Included
- Redis: Included
- Backups: $5
- Bandwidth: Included (1TB)
- **Total: ~$30-40/month**

### AWS
- EC2 (t3.small): $20
- RDS PostgreSQL (db.t3.micro): $30
- ElastiCache Redis: $20
- Data Transfer: ~$5
- ALB: $16
- **Total: ~$90-100/month** (includes redundancy)

### Google Cloud
- Cloud Run (1M requests): ~$5
- Cloud SQL (db-f1-micro): ~$20
- Memorystore Redis: ~$20
- **Total: ~$50-60/month**

---

## Next Steps After Deployment

1. **Set Up Monitoring**
   - Create CloudWatch/Datadog/New Relic dashboard
   - Configure alerts for errors and latency
   - Set up uptime monitoring

2. **Configure WhatsApp Integration**
   - Set webhook URL: `https://yourdomain.com/api/v1/webhooks/whatsapp`
   - Verify webhook token
   - Test message sending

3. **Set Up CI/CD Pipeline**
   - Create GitHub Actions workflow
   - Automate testing and deployment
   - See DEPLOYMENT_GUIDE.md for full setup

4. **Scale Application**
   - Monitor metrics for 1 week
   - Adjust auto-scaling policies
   - Optimize database queries
   - Add caching layer if needed

5. **Secure Application**
   - Enable rate limiting
   - Configure WAF rules
   - Set up DDOS protection
   - Regular security audits

---

## Getting Help

- **Terraform Issues**: `terraform validate` and `terraform plan`
- **Docker Issues**: `docker-compose logs service-name`
- **Database Issues**: Connect directly and check logs
- **Deployment Issues**: See DEPLOYMENT_GUIDE.md
- **Architecture Questions**: See project documentation

---

## Success! 🎉

Your RealGen CRM is now deployed to production. 

- **Frontend**: https://yourdomain.com
- **API Docs**: https://yourdomain.com/api/v1/docs
- **Monitor**: Check your platform's dashboard (DigitalOcean/AWS/GCP)
- **Support**: See DEPLOYMENT_GUIDE.md for detailed documentation

Happy deploying!
