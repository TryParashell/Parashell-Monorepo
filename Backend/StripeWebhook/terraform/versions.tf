terraform {
  required_version = ">= 1.7.0"

  cloud {
    organization = "parashell"

    workspaces {
      name = "stripe-webhook-prod"
    }
  }

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.13"
    }
    doppler = {
      source  = "DopplerHQ/doppler"
      version = "~> 1.7"
    }
  }
}
