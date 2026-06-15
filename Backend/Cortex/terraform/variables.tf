variable "gcp_project_id" {
  type        = string
  description = "Target Google Cloud project ID for Cloud Run and Secret Manager."
}

variable "gcp_region" {
  type        = string
  description = "Region for the Cloud Run service."
  default     = "us-central1"
}

variable "service_name" {
  type        = string
  description = "Name of the Cloud Run service."
  default     = "cortex"
}

variable "image_name" {
  type        = string
  description = "Container image name (without registry/repo prefix or tag)."
  default     = "cortex"
}

variable "image_tag" {
  type        = string
  description = "Container image tag to deploy. Terraform resolves this tag to its current digest so re-pushing the same tag still rolls out a new revision."
  default     = "latest"
}

variable "openrouter_api_key" {
  type        = string
  description = "OpenRouter API key. Synced from Doppler as TF_VAR_openrouter_api_key."
  sensitive   = true
}

variable "langfuse_public_key" {
  type        = string
  description = "Langfuse public key. Synced from Doppler as TF_VAR_langfuse_public_key."
  sensitive   = true
}

variable "langfuse_secret_key" {
  type        = string
  description = "Langfuse secret key. Synced from Doppler as TF_VAR_langfuse_secret_key."
  sensitive   = true
}

variable "langfuse_host" {
  type        = string
  description = "Langfuse API host."
  default     = "https://cloud.langfuse.com"
}

variable "cortex_preset" {
  type        = string
  description = "OpenRouter preset slug used for Cortex inference."
}

variable "cortex_prompt_name" {
  type        = string
  description = "Langfuse prompt name to load."
  default     = "Cortex"
}

variable "cortex_prompt_label" {
  type        = string
  description = "Langfuse prompt label to load."
  default     = "production"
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
  description = "IAM members granted run.invoker when the service is not public. Include the completions API runtime service account."
  default     = []
}

variable "cortex_hostname" {
  type        = string
  description = "Public hostname mapped to the Cortex Cloud Run service and proxied by Cloudflare. Source of truth: HostControl (hostcontrol.parashell.cloud)."
  default     = "api-cortex.parashell.cloud"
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
