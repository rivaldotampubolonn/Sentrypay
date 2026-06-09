variable "project_name" {
  description = "Name prefix for all SentryPay-Nexus resources"
  type        = string
  default     = "sentrypay-nexus"
}

variable "aws_region" {
  description = "Target AWS region"
  type        = string
  default     = "us-east-1"
}

variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.50.0.0/16"
}

variable "public_subnet_cidr" {
  description = "CIDR block for public subnet"
  type        = string
  default     = "10.50.1.0/24"
}

variable "private_subnet_cidr" {
  description = "CIDR block for private subnet"
  type        = string
  default     = "10.50.2.0/24"
}

variable "db_name" {
  description = "RDS database name"
  type        = string
  default     = "sentrypay"
}

variable "db_username" {
  description = "RDS master username"
  type        = string
  default     = "sentrypay_admin"
}

variable "db_password" {
  description = "RDS master password"
  type        = string
  sensitive   = true
}
