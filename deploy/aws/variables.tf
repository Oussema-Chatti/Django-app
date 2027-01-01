variable "region" {
  description = "AWS region. Sandboxes often allow only us-east-1 or us-west-2."
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Prefix for the names of all resources."
  type        = string
  default     = "fintrack"
}

variable "admin_cidr" {
  description = "Your own IP address as a /32, such as 203.0.113.7/32. Only it can use SSH."
  type        = string

  validation {
    condition     = can(cidrhost(var.admin_cidr, 0)) && try(tonumber(split("/", var.admin_cidr)[1]), 0) >= 24
    error_message = "Use a small IPv4 range, such as 203.0.113.7/32."
  }
}

variable "web_cidrs" {
  description = "Who can open the site. Empty means only admin_cidr, because the site uses plain HTTP."
  type        = list(string)
  default     = []
}

variable "instance_type" {
  description = "Server size. The app needs about 2 GB, so 4 GB leaves room for Kubernetes."
  type        = string
  default     = "t3.medium"
}

variable "instance_profile_name" {
  description = "Existing instance profile, for sandboxes that forbid creating IAM roles (such as LabInstanceProfile or myS3Role in AWS Academy). Empty creates a minimal one."
  type        = string
  default     = ""
}

variable "create_registry" {
  description = "Keep images in ECR. Turn off where ECR is not allowed: deploy.sh then sends them over SSH."
  type        = bool
  default     = true
}

variable "backup_bucket" {
  description = "Existing S3 bucket for backups, for labs where Terraform cannot manage one. Empty creates it."
  type        = string
  default     = ""
}

variable "ssh_public_key_file" {
  description = "Public half of the SSH key used to deploy."
  type        = string
  default     = ".local/ssh_key.pub"
}

variable "k3s_version" {
  description = "k3s release to install."
  type        = string
  default     = "v1.37.4+k3s1"
}
