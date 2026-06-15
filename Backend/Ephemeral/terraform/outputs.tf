output "custom_domain_url" {
  description = "Public custom-domain URL served through Cloudflare, per HostControl. Use as EPHEMERAL_URL in the completions API."
  value       = "https://${var.ephemeral_hostname}/"
}

output "service_account_email" {
  description = "Runtime service account used by the Ephemeral service."
  value       = google_service_account.ephemeral.email
}

output "bucket_name" {
  description = "Storage bucket holding offloaded payloads."
  value       = google_storage_bucket.payloads.name
}

output "artifact_registry_repository" {
  description = "Artifact Registry repository for the Ephemeral container image."
  value       = google_artifact_registry_repository.ephemeral.name
}
