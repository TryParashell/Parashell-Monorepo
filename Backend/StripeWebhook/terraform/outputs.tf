output "webhook_url" {
  description = "Configure this URL as the Stripe webhook endpoint."
  value       = "https://${var.webhook_hostname}/"
}

output "service_account_email" {
  description = "Runtime service account used by the Cloud Run service."
  value       = google_service_account.webhook.email
}

output "firestore_database" {
  description = "Firestore database backing webhook idempotency."
  value       = google_firestore_database.this.name
}

output "artifact_registry_repository" {
  description = "Artifact Registry repository for the webhook container image."
  value       = google_artifact_registry_repository.webhook.name
}
