variable "project_id" {
  type        = string
  description = "Google Cloud project ID that hosts the Cortex service."
}

variable "region" {
  type        = string
  description = "Google Cloud region for the Cloud Run service."
  default     = "us-central1"
}

variable "service_name" {
  type        = string
  description = "Name of the Cloud Run service."
  default     = "cortex"
}

variable "image" {
  type        = string
  description = "Fully qualified container image URI deployed to Cloud Run."
}

variable "openrouter_api_key" {
  type        = string
  description = "OpenRouter API key sourced from HCP Vault Secrets."
  sensitive   = true
}

variable "langfuse_public_key" {
  type        = string
  description = "Langfuse public key sourced from HCP Vault Secrets."
  sensitive   = true
}

variable "langfuse_secret_key" {
  type        = string
  description = "Langfuse secret key sourced from HCP Vault Secrets."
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
  description = "Minimum number of Cloud Run instances."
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
  description = "IAM members granted run.invoker when the service is not public."
  default     = []
}
