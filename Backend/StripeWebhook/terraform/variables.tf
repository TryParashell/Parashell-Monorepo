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

variable "container_image" {
  type        = string
  description = "Fully qualified container image, e.g. us-central1-docker.pkg.dev/PROJECT/REPO/stripe-webhook:TAG."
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

variable "doppler_project" {
  type        = string
  description = "Doppler project that holds the Stripe application secrets."
  default     = "stripe-webhook"
}

variable "doppler_config" {
  type        = string
  description = "Doppler config (environment) to read secrets from, e.g. prd."
  default     = "prd"
}

variable "doppler_token" {
  type        = string
  description = "Doppler service token used to read secrets. Provide via TF_VAR_doppler_token or an HCP Terraform sensitive variable."
  sensitive   = true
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
