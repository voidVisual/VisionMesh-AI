output "instance_id" {
  value = aws_instance.visonmesh.id
}

output "instance_name" {
  value = var.instance_name
}

output "public_ip" {
  value = aws_instance.visonmesh.public_ip
}

output "ui_url" {
  value = "http://${aws_instance.visonmesh.public_ip}"
}

output "ui_port_3000_url" {
  value = "http://${aws_instance.visonmesh.public_ip}:3000"
}

output "api_docs_url" {
  value = "http://${aws_instance.visonmesh.public_ip}/docs"
}

output "pem_key_path" {
  value = local_sensitive_file.pem_key.filename
}

output "ssh_command" {
  value = "ssh -i \"${local_sensitive_file.pem_key.filename}\" ubuntu@${aws_instance.visonmesh.public_ip}"
}
