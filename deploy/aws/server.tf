data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
}

locals {
  create_iam = var.instance_profile_name == ""
}

# Lets the server write backups to its own bucket, and nothing else.
resource "aws_iam_role" "server" {
  count = local.create_iam ? 1 : 0

  name_prefix = "${var.name}-server-"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "backups" {
  count = local.create_iam ? 1 : 0

  name = "backups"
  role = aws_iam_role.server[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = "arn:aws:s3:::${local.bucket}"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "arn:aws:s3:::${local.bucket}/*"
      },
    ]
  })
}

resource "aws_iam_instance_profile" "server" {
  count = local.create_iam ? 1 : 0

  name_prefix = "${var.name}-server-"
  role        = aws_iam_role.server[0].name
}

resource "aws_key_pair" "deploy" {
  key_name_prefix = "${var.name}-"
  public_key      = file(var.ssh_public_key_file)
}

resource "aws_instance" "server" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.server.id]
  key_name               = aws_key_pair.deploy.key_name
  iam_instance_profile   = local.create_iam ? aws_iam_instance_profile.server[0].name : var.instance_profile_name

  # Needed until the Elastic IP is attached, or the setup script has no internet.
  associate_public_ip_address = true

  user_data = templatefile("${path.module}/user-data.sh.tftpl", {
    k3s_version = var.k3s_version
  })
  user_data_replace_on_change = true

  metadata_options {
    http_tokens = "required"
    # Pods are one hop further away. The chart's network policies let only the
    # backup pod reach the metadata service.
    http_put_response_hop_limit = 2
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = 20
    encrypted   = true
  }

  tags = { Name = var.name }

  lifecycle {
    # A newer Ubuntu image must not replace the server and its database.
    ignore_changes = [ami, associate_public_ip_address]
  }

  depends_on = [aws_route_table_association.public]
}

# Keeps the address the same when a sandbox stops and starts the server.
resource "aws_eip" "server" {
  instance = aws_instance.server.id
  domain   = "vpc"

  tags = { Name = var.name }

  depends_on = [aws_internet_gateway.main]
}
