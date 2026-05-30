variable "gcp_project_id" {
  type        = string
  description = "Target Google Cloud project ID for Cloud Run and Firestore."
}

variable "gcp_region" {
  type        = string
  description = "Region for the Cloud Run service and Firestore database."
  default     = "us-central1"
}

variable "service_name" {
  type        = string
  description = "Name of the Cloud Run service."
  default     = "stripewebhook"
}

variable "image_name" {
  type        = string
  description = "Container image name (without registry/repo prefix or tag)."
  default     = "stripewebhook"
}

variable "image_tag" {
  type        = string
  description = "Container image tag to deploy. Terraform resolves this tag to its current digest so re-pushing the same tag still rolls out a new revision."
  default     = "latest"
}

variable "firestore_database_id" {
  type        = string
  description = "Firestore database ID. Use \"(default)\" for the default database."
  default     = "(default)"
}

variable "firestore_location_id" {
  type        = string
  description = "Firestore location, e.g. nam5 (multi-region US) or a regional location like us-central1."
  default     = "nam5"
}

variable "idempotency_collection" {
  type        = string
  description = "Firestore collection used for webhook idempotency records."
  default     = "stripe_webhook_events"
}

variable "idempotency_ttl_seconds" {
  type        = number
  description = "Lifetime of idempotency records before Firestore TTL deletes them."
  default     = 2592000

  validation {
    condition     = var.idempotency_ttl_seconds >= 3600
    error_message = "idempotency_ttl_seconds must be at least 3600 (one hour)."
  }
}

variable "signature_tolerance_seconds" {
  type        = number
  description = "Maximum allowed age of a Stripe webhook signature, in seconds."
  default     = 300

  validation {
    condition     = var.signature_tolerance_seconds > 0 && var.signature_tolerance_seconds <= 3600
    error_message = "signature_tolerance_seconds must be between 1 and 3600."
  }
}

variable "min_instances" {
  type        = number
  description = "Minimum number of Cloud Run instances kept warm."
  default     = 0
}

variable "max_instances" {
  type        = number
  description = "Maximum number of Cloud Run instances."
  default     = 10
}

variable "stripe_secret_key" {
  type        = string
  description = "Stripe secret API key. Synced from Doppler as TF_VAR_stripe_secret_key."
  sensitive   = true
}

variable "stripe_webhook_secret" {
  type        = string
  description = "Stripe webhook signing secret. Synced from Doppler as TF_VAR_stripe_webhook_secret."
  sensitive   = true
}

variable "database_url" {
  type        = string
  description = "Postgres connection string for the users lookup. Synced from Doppler as TF_VAR_database_url."
  sensitive   = true
}

variable "stripe_free_price_id" {
  type        = string
  description = "Stripe price ID for the Hobby/free plan. Synced from Doppler as TF_VAR_stripe_free_price_id."
}

variable "stripe_pro_price_id" {
  type        = string
  description = "Stripe price ID for the Pro plan. Synced from Doppler as TF_VAR_stripe_pro_price_id."
}

variable "stripe_power_price_id" {
  type        = string
  description = "Stripe price ID for the Power plan. Synced from Doppler as TF_VAR_stripe_power_price_id."
}

variable "stripe_ultra_price_id" {
  type        = string
  description = "Stripe price ID for the Ultra plan. Synced from Doppler as TF_VAR_stripe_ultra_price_id."
}

variable "stripe_overage_price_id" {
  type        = string
  description = "Stripe price ID for metered overage. Synced from Doppler as TF_VAR_stripe_overage_price_id."
}

variable "webhook_hostname" {
  type        = string
  description = "Public hostname for the webhook, mapped to Cloud Run and proxied by Cloudflare."
  default     = "webhook-one.parashell.cloud"
}

variable "cloudflare_zone_id" {
  type        = string
  description = "Cloudflare zone ID for the parashell.cloud domain."
}

variable "cloudflare_api_token" {
  type        = string
  description = "Cloudflare API token with DNS edit permission on the zone. Provide via TF_VAR_cloudflare_api_token or an HCP Terraform sensitive variable."
  sensitive   = true
}

variable "google_credentials" {
  type        = string
  description = "GCP service account key JSON used by the Google providers during remote HCP runs. Synced from Doppler as TF_VAR_google_credentials."
  sensitive   = true
}

variable "doppler_project" {
  type        = string
  description = "Doppler project name injected by the Doppler HCP Terraform integration as workspace metadata."
  default     = ""
}

variable "doppler_config" {
  type        = string
  description = "Doppler config name injected by the Doppler HCP Terraform integration as workspace metadata."
  default     = ""
}

variable "doppler_environment" {
  type        = string
  description = "Doppler environment identifier injected by the Doppler HCP Terraform integration as workspace metadata."
  default     = ""
}

variable "doppler_enclave_project" {
  type        = string
  description = "Legacy Doppler project alias injected by the Doppler HCP Terraform integration as workspace metadata."
  default     = ""
}

variable "doppler_enclave_config" {
  type        = string
  description = "Legacy Doppler config alias injected by the Doppler HCP Terraform integration as workspace metadata."
  default     = ""
}

variable "container_image" {
  type        = string
  description = "Externally supplied container image reference. Unused by this configuration, which resolves the image digest from Artifact Registry; declared to accept the value injected into the workspace without warnings."
  default     = ""
}
