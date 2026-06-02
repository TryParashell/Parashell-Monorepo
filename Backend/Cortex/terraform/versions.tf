terraform {
  required_version = ">= 1.9.0"

  cloud {
    organization = "parashell"

    workspaces {
      name = "cortex"
    }
  }

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.12.0, < 7.0.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
