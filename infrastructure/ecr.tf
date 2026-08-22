resource "aws_ecr_repository" "ingestion" {
  name = "atlas_market_ingestion"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = false
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  lifecycle {
    prevent_destroy = true
  }
}

import {
  to = aws_ecr_repository.ingestion
  id = "atlas_market_ingestion"
}
