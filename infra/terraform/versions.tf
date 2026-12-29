terraform {
  required_version = "~> 1.15"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # State is local for now. To share it, create a versioned, encrypted bucket
  # and a lock table, uncomment this block and run `terraform init -migrate-state`.
  #
  # backend "s3" {
  #   bucket         = "<state-bucket>"
  #   key            = "code-review-agent/terraform.tfstate"
  #   region         = "<aws-region>"
  #   dynamodb_table = "<lock-table>"
  #   encrypt        = true
  # }
}
