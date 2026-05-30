provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

provider "doppler" {
  doppler_token = var.doppler_token
}
