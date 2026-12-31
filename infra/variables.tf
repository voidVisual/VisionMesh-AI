variable "aws_region" {
  description = "AWS region to deploy VisionMesh AI EC2 instance."
  type        = string
  default     = "ap-south-1"
}

variable "instance_name" {
  description = "EC2 instance name and PEM key name."
  type        = string
  default     = "visonmesh-ai"
}

variable "instance_type" {
  description = "Suitable instance size for 7 containers with YOLO26s (~2-3 GiB RAM under load)."
  type        = string
  default     = "t3.large"
}

variable "root_volume_gb" {
  description = "Root EBS size (7 images + artifacts + OS)."
  type        = number
  default     = 40
}

variable "pem_output_path" {
  description = "Local path to save the generated PEM private key."
  type        = string
  default     = "C:/Users/omgho/Downloads/visonmesh-ai.pem"
}
