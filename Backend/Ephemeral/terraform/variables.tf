variable "gcp_project_id" {
  type        = string
  description = "Target Google Cloud project ID for Cloud Run and Cloud Storage."
}

variable "gcp_region" {
  type        = string
  description = "Region for the Cloud Run service and storage bucket."
  default     = "us-central1"
}

variable "service_name" {
  type        = string
  description = "Name of the Cloud Run service."
  default     = "ephemeral"
}

variable "image_name" {
  type        = string
  description = "Container image name (without registry/repo prefix or tag)."
  default     = "ephemeral"
}

variable "image_tag" {
  type        = string
  description = "Container image tag to deploy. Terraform resolves this tag to its current digest so re-pushing the same tag still rolls out a new revision."
  default     = "latest"
}

variable "bucket_name" {
  type        = string
  description = "Name of the R2 bucket holding offloaded payloads. Unique within the Cloudflare account. Defaults to <project>-<service> when empty."
  default     = ""
}

variable "object_ttl_days" {
  type        = number
  description = "Age in days after which offloaded objects are deleted by the R2 bucket lifecycle rule."
  default     = 1

  validation {
    condition     = var.object_ttl_days >= 1
    error_message = "object_ttl_days must be at least 1."
  }
}

variable "object_prefix" {
  type        = string
  description = "Key prefix applied to stored objects and scoped by the R2 lifecycle rule."
  default     = "tmp/00000000-0000-0000-0000-000000000000"
}

variable "cloudflare_account_id" {
  type        = string
  description = "Cloudflare account ID that owns the R2 bucket."
}

variable "r2_location" {
  type        = string
  description = "R2 bucket location hint (e.g. WNAM, ENAM, WEUR, EEUR, APAC)."
  default     = "WNAM"
}

variable "r2_access_key_id" {
  type        = string
  description = "R2 S3 API access key ID used by the Ephemeral service to store payloads and sign URLs."
  sensitive   = true
}

variable "r2_secret_access_key" {
  type        = string
  description = "R2 S3 API secret access key used by the Ephemeral service to store payloads and sign URLs."
  sensitive   = true
}

variable "url_ttl_seconds" {
  type        = number
  description = "Lifetime of generated presigned read URLs, in seconds."
  default     = 3600

  validation {
    condition     = var.url_ttl_seconds > 0 && var.url_ttl_seconds <= 604800
    error_message = "url_ttl_seconds must be between 1 and 604800."
  }
}

variable "max_payload_bytes" {
  type        = number
  description = "Maximum decoded payload size accepted by the offload endpoint, in bytes."
  default     = 26214400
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

variable "allow_unauthenticated" {
  type        = bool
  description = "Whether to allow public unauthenticated invocations of the service."
  default     = false
}

variable "invoker_members" {
  type        = list(string)
  description = "IAM members granted run.invoker when the service is not public. Include the LiteLLM API runtime service account."
  default     = []
}

variable "google_credentials" {
  type        = string
  description = "GCP service account key JSON used by the Google provider during remote HCP runs. Shared with the StripeWebhook deployment credentials."
  sensitive   = true
}

variable "ephemeral_hostname" {
  type        = string
  description = "Public hostname mapped to the Ephemeral Cloud Run service and proxied by Cloudflare."
  default     = "api-ephemeral.parashell.cloud"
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
