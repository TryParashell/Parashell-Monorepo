terraform {
  required_version = ">= 1.7.0"

  cloud {
    organization = "org-BVPf2kNoZ6p8xJ7g"

    workspaces {
      name = "StripeWebhook"
    }
  }

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.13"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 6.13"
    }
    doppler = {
      source  = "DopplerHQ/doppler"
      version = "~> 1.7"
    }
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.0"
    }
  }
}
