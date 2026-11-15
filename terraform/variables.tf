# Terraform Variables

variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "production"
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Environment must be development, staging, or production."
  }
}

# Database variables
variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.small"
}

variable "db_allocated_storage" {
  description = "RDS allocated storage in GB"
  type        = number
  default     = 50
}

variable "db_password" {
  description = "RDS master password"
  type        = string
  sensitive   = true
  validation {
    condition     = length(var.db_password) >= 16
    error_message = "Database password must be at least 16 characters long."
  }
}

# Redis variables
variable "redis_node_type" {
  description = "ElastiCache Redis node type"
  type        = string
  default     = "cache.t3.small"
}

variable "redis_num_cache_nodes" {
  description = "Number of Redis cache nodes"
  type        = number
  default     = 2
  validation {
    condition     = var.redis_num_cache_nodes >= 2
    error_message = "Redis cluster must have at least 2 nodes for high availability."
  }
}

variable "redis_auth_token" {
  description = "Redis auth token"
  type        = string
  sensitive   = true
  validation {
    condition     = length(var.redis_auth_token) >= 16
    error_message = "Redis auth token must be at least 16 characters long."
  }
}

# Domain variables
variable "domain_name" {
  description = "Domain name for the application"
  type        = string
}

variable "domain_zone_id" {
  description = "Route53 hosted zone ID for the domain"
  type        = string
}

# ECR variables
variable "ecr_repository_api" {
  description = "ECR repository URI for API image"
  type        = string
}

variable "ecr_repository_web" {
  description = "ECR repository URI for Web image"
  type        = string
}

# Application variables
variable "realgen_env_vars" {
  description = "Environment variables for RealGen application"
  type        = map(string)
  sensitive   = true
  default = {
    API_V1_PREFIX           = "/api/v1"
    JWT_ALGORITHM           = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = "60"
    REFRESH_TOKEN_EXPIRE_DAYS   = "7"
    LLM_PROVIDER            = "anthropic"
    MESSAGING_PROVIDER      = "whatsapp_cloud"
  }
}

# Email for notifications
variable "alert_email" {
  description = "Email address for CloudWatch alerts"
  type        = string
}

# SSL Certificate variables
variable "certificate_domain" {
  description = "Domain for SSL certificate"
  type        = string
}

variable "certificate_subject_alternative_names" {
  description = "Subject alternative names for SSL certificate"
  type        = list(string)
  default     = []
}

# Tags
variable "project_tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Project     = "RealGen"
    ManagedBy   = "Terraform"
  }
}
