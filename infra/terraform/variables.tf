variable "region" {
  description = "AWS region"
  type        = string
}

variable "cluster_name" {
  description = "EKS cluster name, also used to prefix other resources"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "staging"
}

variable "github_actions_role_name" {
  description = "Existing IAM role that GitHub Actions assumes to deploy to the cluster"
  type        = string
  default     = "github-actions-ai-reviewer"
}

variable "db_password" {
  description = "RDS master password"
  type        = string
  sensitive   = true
}
