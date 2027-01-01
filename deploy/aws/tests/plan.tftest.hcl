# Plans against a fake AWS, so these tests need no account.
mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["us-east-1a"] }
  }
}

# All set here, because tests also read a local terraform.tfvars.
variables {
  admin_cidr            = "203.0.113.7/32"
  web_cidrs             = []
  instance_profile_name = ""
  create_registry       = true
  backup_bucket         = ""
  ssh_public_key_file   = "tests/example.pub"
}

run "private_by_default" {
  command = plan

  assert {
    condition     = join(",", keys(aws_vpc_security_group_ingress_rule.http)) == "203.0.113.7/32"
    error_message = "Only the administrator should reach the site by default."
  }
  assert {
    condition     = aws_vpc_security_group_ingress_rule.ssh.cidr_ipv4 == "203.0.113.7/32"
    error_message = "Only the administrator should reach SSH."
  }
  assert {
    condition     = length(aws_iam_role.server) == 1
    error_message = "A role should be created when no profile is given."
  }
}

run "uses_an_existing_profile_without_creating_iam" {
  command = plan

  variables {
    instance_profile_name = "LabInstanceProfile"
  }

  assert {
    condition     = aws_instance.server.iam_instance_profile == "LabInstanceProfile"
    error_message = "The given profile should be used."
  }
  assert {
    condition     = length(aws_iam_role.server) + length(aws_iam_role_policy.backups) + length(aws_iam_instance_profile.server) == 0
    error_message = "Nothing in IAM should be created."
  }
}

run "uses_an_existing_bucket" {
  command = plan

  variables {
    backup_bucket = "my-bucket"
  }

  assert {
    condition     = length(aws_s3_bucket.backups) == 0 && aws_s3_bucket_public_access_block.backups.bucket == "my-bucket"
    error_message = "The given bucket should be used and kept private."
  }
}

run "works_without_a_registry" {
  command = plan

  variables {
    create_registry = false
  }

  assert {
    condition     = length(aws_ecr_repository.app) == 0 && output.image_repository == ""
    error_message = "No registry should be created."
  }
}

run "rejects_ssh_from_anywhere" {
  command = plan

  variables {
    admin_cidr = "0.0.0.0/0"
  }

  expect_failures = [var.admin_cidr]
}
