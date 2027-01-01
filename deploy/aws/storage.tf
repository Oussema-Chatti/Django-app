# force_delete and force_destroy let "terraform destroy" remove everything. Turn
# them off before keeping real data here.
resource "aws_ecr_repository" "app" {
  count = var.create_registry ? 1 : 0

  name                 = var.name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  count = var.create_registry ? 1 : 0

  repository = aws_ecr_repository.app[0].name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 5 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 5
      }
      action = { type = "expire" }
    }]
  })
}

# New buckets are private and encrypted by default. The public access block also
# stops a later policy from opening this one.
locals {
  bucket = var.backup_bucket == "" ? aws_s3_bucket.backups[0].bucket : var.backup_bucket
}

resource "aws_s3_bucket" "backups" {
  count = var.backup_bucket == "" ? 1 : 0

  bucket_prefix = "${var.name}-backups-"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "backups" {
  bucket = local.bucket

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "backups" {
  bucket = local.bucket

  rule {
    id     = "expire-old-backups"
    status = "Enabled"

    filter {}

    expiration {
      days = 30
    }
  }
}
