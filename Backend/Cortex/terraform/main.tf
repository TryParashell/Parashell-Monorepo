locals {
  secrets = {
    OPENROUTER_API_KEY  = var.openrouter_api_key
    LANGFUSE_PUBLIC_KEY = var.langfuse_public_key
    LANGFUSE_SECRET_KEY = var.langfuse_secret_key
  }

  plain_env = {
    LANGFUSE_HOST       = var.langfuse_host
    CORTEX_PRESET       = var.cortex_preset
    CORTEX_PROMPT_NAME  = var.cortex_prompt_name
    CORTEX_PROMPT_LABEL = var.cortex_prompt_label
  }

  required_services = [
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "artifactregistry.googleapis.com",
  ]
}

resource "google_project_service" "required" {
  for_each = toset(local.required_services)

  project            = var.gcp_project_id
  service            = each.value
  disable_on_destroy = false
}

import {
  to = google_artifact_registry_repository.cortex
  id = "projects/${var.gcp_project_id}/locations/${var.gcp_region}/repositories/${var.service_name}"
}

resource "google_artifact_registry_repository" "cortex" {
  project       = var.gcp_project_id
  location      = var.gcp_region
  repository_id = var.service_name
  format        = "DOCKER"
  description   = "Container images for the Parashell Cortex code-screening service."

  depends_on = [google_project_service.required]
}

data "google_artifact_registry_docker_image" "cortex" {
  project       = var.gcp_project_id
  location      = google_artifact_registry_repository.cortex.location
  repository_id = google_artifact_registry_repository.cortex.repository_id
  image_name    = "${var.image_name}:${var.image_tag}"
}

resource "google_secret_manager_secret" "cortex" {
  for_each  = local.secrets
  project   = var.gcp_project_id
  secret_id = "${var.service_name}-${lower(replace(each.key, "_", "-"))}"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret_version" "cortex" {
  for_each    = local.secrets
  secret      = google_secret_manager_secret.cortex[each.key].id
  secret_data = each.value
}

resource "google_service_account" "cortex" {
  project      = var.gcp_project_id
  account_id   = "${var.service_name}-sa"
  display_name = "Parashell Cortex code screening (Cloud Run)"
}

resource "google_secret_manager_secret_iam_member" "cortex" {
  for_each  = local.secrets
  project   = var.gcp_project_id
  secret_id = google_secret_manager_secret.cortex[each.key].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cortex.email}"
}

resource "google_cloud_run_v2_service" "cortex" {
  provider = google-beta

  project  = var.gcp_project_id
  name     = var.service_name
  location = var.gcp_region

  launch_stage         = "BETA"
  ingress              = "INGRESS_TRAFFIC_ALL"
  default_uri_disabled = true
  deletion_protection  = false

  template {
    service_account = google_service_account.cortex.email

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = data.google_artifact_registry_docker_image.cortex.self_link

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true
      }

      dynamic "env" {
        for_each = local.plain_env
        content {
          name  = env.key
          value = env.value
        }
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

      startup_probe {
        http_get {
          path = "/healthz"
          port = 8080
        }
        initial_delay_seconds = 2
        period_seconds        = 5
        timeout_seconds       = 3
        failure_threshold     = 5
      }

      liveness_probe {
        http_get {
          path = "/healthz"
          port = 8080
        }
        period_seconds  = 30
        timeout_seconds = 3
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_version.cortex,
    google_secret_manager_secret_iam_member.cortex,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  count    = var.allow_unauthenticated ? 1 : 0
  project  = var.gcp_project_id
  location = google_cloud_run_v2_service.cortex.location
  name     = google_cloud_run_v2_service.cortex.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "invokers" {
  for_each = var.allow_unauthenticated ? toset([]) : toset(var.invoker_members)
  project  = var.gcp_project_id
  location = google_cloud_run_v2_service.cortex.location
  name     = google_cloud_run_v2_service.cortex.name
  role     = "roles/run.invoker"
  member   = each.value
}

resource "google_cloud_run_domain_mapping" "cortex" {
  project  = var.gcp_project_id
  location = var.gcp_region
  name     = var.cortex_hostname

  metadata {
    namespace = var.gcp_project_id
  }

  spec {
    route_name = google_cloud_run_v2_service.cortex.name
  }
}

resource "cloudflare_dns_record" "cortex" {
  zone_id = var.cloudflare_zone_id
  name    = var.cortex_hostname
  type    = "CNAME"
  content = "ghs.googlehosted.com"
  proxied = true
  ttl     = 1

  depends_on = [google_cloud_run_domain_mapping.cortex]
}
