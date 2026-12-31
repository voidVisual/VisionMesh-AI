# Latest Ubuntu 24.04 LTS AMI (x86_64)
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# Generate SSH key pair and save PEM to local Downloads folder
resource "tls_private_key" "ssh" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "aws_key_pair" "visonmesh" {
  key_name   = var.instance_name
  public_key = tls_private_key.ssh.public_key_openssh
}

resource "local_sensitive_file" "pem_key" {
  content         = tls_private_key.ssh.private_key_pem
  filename        = var.pem_output_path
  file_permission = "0400"
}

# Single Security Group in AWS default VPC (no custom VPC created)
resource "aws_security_group" "visonmesh" {
  name        = "${var.instance_name}-sg"
  description = "Allow SSH, HTTP (80), UI (3000), and Gateway API (8000) for VisionMesh AI showcase"

  ingress {
    description = "SSH"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTP reverse proxy"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "Frontend UI"
    from_port   = 3000
    to_port     = 3000
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "Gateway API"
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "All outbound"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.instance_name}-sg"
  }
}

# Single EC2 instance hosting all 7 VisionMesh AI containers
resource "aws_instance" "visonmesh" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  key_name                    = aws_key_pair.visonmesh.key_name
  vpc_security_group_ids      = [aws_security_group.visonmesh.id]
  associate_public_ip_address = true
  user_data                   = file("${path.module}/user_data.sh")

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.root_volume_gb
    delete_on_termination = true
  }

  tags = {
    Name    = var.instance_name
    Project = "VisionMesh-AI"
    Managed = "Terraform"
  }
}
