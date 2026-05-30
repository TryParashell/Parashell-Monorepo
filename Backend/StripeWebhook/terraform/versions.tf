terraform {
  required_version = ">= 1.7.0"

  cloud {
    organization = "Parashell"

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
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.0"
    }
  }
}
