provider "google" {
  project     = var.gcp_project_id
  region      = var.gcp_region
  credentials = var.google_credentials
}

provider "google-beta" {
  project     = var.gcp_project_id
  region      = var.gcp_region
  credentials = var.google_credentials
}

provider "cloudflare" {
  api_token = var.cloudflare_api_token
}
