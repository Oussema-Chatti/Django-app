output "url" {
  value = "http://${aws_eip.server.public_ip}"
}

output "server_ip" {
  value = aws_eip.server.public_ip
}

output "instance_id" {
  value = aws_instance.server.id
}

output "region" {
  value = var.region
}

output "image_repository" {
  description = "Empty when there is no registry."
  value       = var.create_registry ? aws_ecr_repository.app[0].repository_url : ""
}

output "backup_bucket" {
  value = local.bucket
}
