terraform {
  backend "s3" {
    bucket       = "atlas-market-tfstate"
    key          = "ingestion/terraform.tfstate"
    region       = "us-east-1"
    profile      = "atlas-admin"
    encrypt      = true
    use_lockfile = true
  }
}
