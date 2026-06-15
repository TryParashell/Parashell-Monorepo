output "custom_domain_url" {
  description = "Public custom-domain URL served through Cloudflare, per HostControl. Use as CORTEX_URL in the completions API."
  value       = "https://${var.cortex_hostname}/"
}

output "service_account_email" {
  description = "Runtime service account used by the Cortex service."
  value       = google_service_account.cortex.email
}

output "secret_ids" {
  description = "Secret Manager secret IDs created for the Cortex service."
  value       = { for k, v in google_secret_manager_secret.cortex : k => v.secret_id }
}

output "artifact_registry_repository" {
  description = "Artifact Registry repository for the Cortex container image."
  value       = google_artifact_registry_repository.cortex.name
}
