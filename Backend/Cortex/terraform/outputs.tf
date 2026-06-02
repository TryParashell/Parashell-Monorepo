output "service_url" {
  description = "Public URL of the deployed Cortex Cloud Run service."
  value       = google_cloud_run_v2_service.cortex.uri
}

output "service_account_email" {
  description = "Runtime service account used by the Cortex service."
  value       = google_service_account.cortex.email
}

output "secret_ids" {
  description = "Secret Manager secret IDs created for the Cortex service."
  value       = { for k, v in google_secret_manager_secret.cortex : k => v.secret_id }
}
