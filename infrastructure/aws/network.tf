data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "task" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }

  filter {
    name   = "availability-zone"
    values = var.task_subnet_azs
  }
}

resource "aws_security_group" "ingestion" {
  name        = "${var.project}-ingestion-sg"
  description = "Outbound only for ingestion Fargate tasks"
  vpc_id      = data.aws_vpc.default.id

  egress {
    description = "All outbound - ECR, S3, and the data provider APIs"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
