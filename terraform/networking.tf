# Networking and DNS configuration

# ACM Certificate for SSL/TLS
resource "aws_acm_certificate" "main" {
  domain_name       = var.domain_name
  validation_method = "DNS"

  subject_alternative_names = concat(
    ["*.${var.domain_name}"],
    var.certificate_subject_alternative_names
  )

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name = "realgen-certificate"
  }
}

# DNS validation records for ACM certificate
resource "aws_route53_record" "cert_validation" {
  for_each = {
    for dvo in aws_acm_certificate.main.domain_validation_options : dvo.domain_name => {
      name   = dvo.resource_record_name
      type   = dvo.resource_record_type
      value  = dvo.resource_record_value
    }
  }

  allow_overwrite = true
  name            = each.value.name
  records         = [each.value.value]
  ttl             = 60
  type            = each.value.type
  zone_id         = var.domain_zone_id
}

# Wait for certificate validation
resource "aws_acm_certificate_validation" "main" {
  certificate_arn = aws_acm_certificate.main.arn

  timeouts {
    create = "5m"
  }

  depends_on = [aws_route53_record.cert_validation]
}

# Route53 DNS record for ALB
resource "aws_route53_record" "main" {
  zone_id = var.domain_zone_id
  name    = var.domain_name
  type    = "A"

  alias {
    name                   = aws_lb.main.dns_name
    zone_id                = aws_lb.main.zone_id
    evaluate_target_health = true
  }
}

# Route53 DNS record for www subdomain
resource "aws_route53_record" "www" {
  zone_id = var.domain_zone_id
  name    = "www.${var.domain_name}"
  type    = "A"

  alias {
    name                   = aws_lb.main.dns_name
    zone_id                = aws_lb.main.zone_id
    evaluate_target_health = true
  }
}

# CloudFront distribution for static assets (optional, for better performance)
resource "aws_cloudfront_distribution" "main" {
  enabled = false  # Set to true to enable CDN

  origin {
    domain_name = aws_lb.main.dns_name
    origin_id   = "realgen-alb"

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    allowed_methods = ["GET", "HEAD"]
    cached_methods = ["GET", "HEAD"]

    forwarded_values {
      query_string = false

      cookies {
        forward = "none"
      }
    }

    target_origin_id       = "realgen-alb"
    viewer_protocol_policy = "redirect-to-https"
    compress               = true
    default_ttl            = 3600
    max_ttl                = 86400
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    acm_certificate_arn      = aws_acm_certificate.main.arn
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"
  }

  tags = {
    Name = "realgen-cdn"
  }
}

# Network ACLs for additional security
resource "aws_network_acl" "main" {
  vpc_id = aws_vpc.main.id

  # Allow inbound HTTPS
  ingress {
    protocol       = "tcp"
    rule_no        = 100
    action         = "allow"
    cidr_block     = "0.0.0.0/0"
    from_port      = 443
    to_port        = 443
  }

  # Allow inbound HTTP (for redirect)
  ingress {
    protocol       = "tcp"
    rule_no        = 110
    action         = "allow"
    cidr_block     = "0.0.0.0/0"
    from_port      = 80
    to_port        = 80
  }

  # Allow ephemeral ports for return traffic
  ingress {
    protocol       = "tcp"
    rule_no        = 120
    action         = "allow"
    cidr_block     = "0.0.0.0/0"
    from_port      = 1024
    to_port        = 65535
  }

  # Allow all outbound traffic
  egress {
    protocol       = "-1"
    rule_no        = 100
    action         = "allow"
    cidr_block     = "0.0.0.0/0"
    from_port      = 0
    to_port        = 0
  }

  tags = {
    Name = "realgen-nacl"
  }
}
