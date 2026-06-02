locals {
  secrets = {
    OPENROUTER_API_KEY  = var.openrouter_api_key
    LANGFUSE_PUBLIC_KEY = var.langfuse_public_key
    LANGFUSE_SECRET_KEY = var.langfuse_secret_key
  }
}

resource "google_project_service" "run" {
  service            = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "secretmanager" {
  service            = "secretmanager.googleapis.com"
  disable_on_destroy = false
}

resource "google_secret_manager_secret" "cortex" {
  for_each  = local.secrets
  secret_id = "${var.service_name}-${lower(replace(each.key, "_", "-"))}"

  replication {
    auto {}
  }

  depends_on = [google_project_service.secretmanager]
}

resource "google_secret_manager_secret_version" "cortex" {
  for_each    = local.secrets
  secret      = google_secret_manager_secret.cortex[each.key].id
  secret_data = each.value
}

resource "google_service_account" "cortex" {
  account_id   = "${var.service_name}-runtime"
  display_name = "Cortex Cloud Run runtime"
}

resource "google_secret_manager_secret_iam_member" "cortex" {
  for_each  = local.secrets
  secret_id = google_secret_manager_secret.cortex[each.key].id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cortex.email}"
}

resource "google_cloud_run_v2_service" "cortex" {
  name                = var.service_name
  location            = var.region
  deletion_protection = false
  ingress             = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.cortex.email

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = var.image

      ports {
        container_port = 8080
      }

      env {
        name  = "LANGFUSE_HOST"
        value = var.langfuse_host
      }

      env {
        name  = "CORTEX_PRESET"
        value = var.cortex_preset
      }

      env {
        name  = "CORTEX_PROMPT_NAME"
        value = var.cortex_prompt_name
      }

      env {
        name  = "CORTEX_PROMPT_LABEL"
        value = var.cortex_prompt_label
      }

      dynamic "env" {
        for_each = local.secrets
        content {
          name = env.key
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.cortex[env.key].secret_id
              version = "latest"
            }
          }
        }
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }

      startup_probe {
        http_get {
          path = "/healthz"
        }
        initial_delay_seconds = 5
        period_seconds        = 10
        failure_threshold     = 3
      }

      liveness_probe {
        http_get {
          path = "/healthz"
        }
        period_seconds    = 30
        failure_threshold = 3
      }
    }
  }

  depends_on = [
    google_project_service.run,
    google_secret_manager_secret_version.cortex,
    google_secret_manager_secret_iam_member.cortex,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  count    = var.allow_unauthenticated ? 1 : 0
  name     = google_cloud_run_v2_service.cortex.name
  location = google_cloud_run_v2_service.cortex.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "invokers" {
  for_each = var.allow_unauthenticated ? toset([]) : toset(var.invoker_members)
  name     = google_cloud_run_v2_service.cortex.name
  location = google_cloud_run_v2_service.cortex.location
  role     = "roles/run.invoker"
  member   = each.value
}
