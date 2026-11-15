# Monitoring and alerting configuration

# SNS Topic for alerts
resource "aws_sns_topic" "alerts" {
  name = "realgen-alerts"

  tags = {
    Name = "realgen-alerts"
  }
}

# SNS Topic subscription for email
resource "aws_sns_topic_subscription" "alerts_email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# CloudWatch Dashboard
resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "realgen-dashboard"

  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric"
        properties = {
          metrics = [
            ["AWS/RDS", "CPUUtilization", { stat = "Average", label = "Database CPU" }],
            ["AWS/ElastiCache", "EngineCPUUtilization", { stat = "Average", label = "Redis CPU" }],
            ["AWS/ECS", "CPUUtilization", { stat = "Average", label = "ECS CPU" }]
          ]
          period = 300
          stat   = "Average"
          region = var.aws_region
          title  = "Compute Resources"
          yAxis = {
            left = {
              min = 0
              max = 100
            }
          }
        }
      },
      {
        type = "metric"
        properties = {
          metrics = [
            ["AWS/ApplicationELB", "TargetResponseTime", { stat = "Average", label = "Response Time" }],
            ["AWS/ApplicationELB", "RequestCount", { stat = "Sum", label = "Requests" }],
            ["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", { stat = "Sum", label = "5xx Errors" }]
          ]
          period = 300
          stat   = "Average"
          region = var.aws_region
          title  = "Load Balancer Metrics"
        }
      },
      {
        type = "metric"
        properties = {
          metrics = [
            ["AWS/RDS", "DatabaseConnections", { stat = "Average", label = "DB Connections" }],
            ["AWS/RDS", "FreeStorageSpace", { stat = "Average", label = "Free Storage (bytes)" }]
          ]
          period = 300
          stat   = "Average"
          region = var.aws_region
          title  = "Database Metrics"
        }
      },
      {
        type = "log"
        properties = {
          query   = "fields @timestamp, @message | stats count() as error_count by @message | filter @message like /ERROR/"
          region  = var.aws_region
          title   = "API Errors"
        }
      }
    ]
  })
}

# CloudWatch Alarms for ALB
resource "aws_cloudwatch_metric_alarm" "alb_target_response_time" {
  alarm_name          = "realgen-alb-high-response-time"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "TargetResponseTime"
  namespace           = "AWS/ApplicationELB"
  period              = 300
  statistic           = "Average"
  threshold           = 1.0
  alarm_description   = "Alert when response time exceeds 1 second"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
  }
}

resource "aws_cloudwatch_metric_alarm" "alb_unhealthy_targets" {
  alarm_name          = "realgen-alb-unhealthy-targets"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "UnHealthyHostCount"
  namespace           = "AWS/ApplicationELB"
  period              = 300
  statistic           = "Average"
  threshold           = 0
  alarm_description   = "Alert when there are unhealthy targets"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    LoadBalancer   = aws_lb.main.arn_suffix
    TargetGroup    = aws_lb_target_group.api.arn_suffix
  }
}

resource "aws_cloudwatch_metric_alarm" "alb_http_errors" {
  alarm_name          = "realgen-alb-http-5xx-errors"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "HTTPCode_Target_5XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 300
  statistic           = "Sum"
  threshold           = 10
  alarm_description   = "Alert when 5xx errors exceed 10 in 5 minutes"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
  }
}

# CloudWatch Alarms for ECS
resource "aws_cloudwatch_metric_alarm" "ecs_api_cpu" {
  alarm_name          = "realgen-ecs-api-high-cpu"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/ECS"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "Alert when ECS API CPU exceeds 80%"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    ClusterName = aws_ecs_cluster.main.name
    ServiceName = aws_ecs_service.api.name
  }
}

resource "aws_cloudwatch_metric_alarm" "ecs_api_memory" {
  alarm_name          = "realgen-ecs-api-high-memory"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "MemoryUtilization"
  namespace           = "AWS/ECS"
  period              = 300
  statistic           = "Average"
  threshold           = 85
  alarm_description   = "Alert when ECS API memory exceeds 85%"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    ClusterName = aws_ecs_cluster.main.name
    ServiceName = aws_ecs_service.api.name
  }
}

resource "aws_cloudwatch_metric_alarm" "ecs_api_tasks" {
  alarm_name          = "realgen-ecs-api-task-failures"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = 2
  metric_name         = "RunningCount"
  namespace           = "AWS/ECS"
  period              = 300
  statistic           = "Average"
  threshold           = 2
  alarm_description   = "Alert when running API tasks drop below 2"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    ClusterName = aws_ecs_cluster.main.name
    ServiceName = aws_ecs_service.api.name
  }
}

# CloudWatch Log Insights queries (for manual execution)
resource "aws_cloudwatch_log_group" "insights" {
  name              = "/realgen/insights"
  retention_in_days = 7

  tags = {
    Name = "realgen-insights"
  }
}

# S3 bucket for application uploads and backups
resource "aws_s3_bucket" "realgen" {
  bucket = "realgen-app-${data.aws_caller_identity.current.account_id}"

  tags = {
    Name = "realgen-app-bucket"
  }
}

resource "aws_s3_bucket_versioning" "realgen" {
  bucket = aws_s3_bucket.realgen.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "realgen" {
  bucket = aws_s3_bucket.realgen.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "realgen" {
  bucket = aws_s3_bucket.realgen.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Lifecycle rule for backing up old versions
resource "aws_s3_bucket_lifecycle_configuration" "realgen" {
  bucket = aws_s3_bucket.realgen.id

  rule {
    id     = "delete-old-versions"
    status = "Enabled"

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }

  rule {
    id     = "archive-old-files"
    status = "Enabled"

    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }

    transition {
      days          = 60
      storage_class = "GLACIER"
    }
  }
}

# Data source for current AWS account
data "aws_caller_identity" "current" {}

# Secrets Manager for application environment variables
resource "aws_secretsmanager_secret" "realgen_env" {
  name                    = "realgen/production/env"
  recovery_window_in_days = 7
  description             = "Environment variables for RealGen production deployment"

  tags = {
    Name = "realgen-env"
  }
}

resource "aws_secretsmanager_secret_version" "realgen_env" {
  secret_id = aws_secretsmanager_secret.realgen_env.id
  secret_string = jsonencode(merge(
    var.realgen_env_vars,
    {
      database_uri           = "postgresql+psycopg2://${aws_db_instance.postgres.username}:${var.db_password}@${aws_db_instance.postgres.endpoint}/${aws_db_instance.postgres.db_name}?sslmode=require"
      redis_url              = "redis://:${var.redis_auth_token}@${aws_elasticache_cluster.redis.cache_nodes[0].address}:${aws_elasticache_cluster.redis.port}/0"
      next_public_api_url    = "https://${var.domain_name}"
      internal_api_url       = "http://realgen-api-service:8000"
    }
  ))
}

# CloudWatch Log Group for application logs
resource "aws_cloudwatch_log_group" "realgen_app" {
  name              = "/realgen/application"
  retention_in_days = 30

  tags = {
    Name = "realgen-app-logs"
  }
}
