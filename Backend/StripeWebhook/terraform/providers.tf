provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

provider "google-beta" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

provider "doppler" {
  doppler_token = var.doppler_token
}

provider "cloudflare" {
  api_token = var.cloudflare_api_token
}
