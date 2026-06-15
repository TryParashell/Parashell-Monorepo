locals {
  bucket_name = var.bucket_name != "" ? var.bucket_name : "${var.gcp_project_id}-${var.service_name}"

  required_services = [
    "run.googleapis.com",
    "storage.googleapis.com",
    "artifactregistry.googleapis.com",
    "iamcredentials.googleapis.com",
  ]
}

resource "google_project_service" "required" {
  for_each = toset(local.required_services)

  project            = var.gcp_project_id
  service            = each.value
  disable_on_destroy = false
}

import {
  to = google_artifact_registry_repository.ephemeral
  id = "projects/${var.gcp_project_id}/locations/${var.gcp_region}/repositories/${var.service_name}"
}

resource "google_artifact_registry_repository" "ephemeral" {
  project       = var.gcp_project_id
  location      = var.gcp_region
  repository_id = var.service_name
  format        = "DOCKER"
  description   = "Container images for the Parashell Ephemeral offload service."

  depends_on = [google_project_service.required]
}

data "google_artifact_registry_docker_image" "ephemeral" {
  project       = var.gcp_project_id
  location      = google_artifact_registry_repository.ephemeral.location
  repository_id = google_artifact_registry_repository.ephemeral.repository_id
  image_name    = "${var.image_name}:${var.image_tag}"
}

resource "google_storage_bucket" "payloads" {
  project                     = var.gcp_project_id
  name                        = local.bucket_name
  location                    = var.gcp_region
  force_destroy               = true
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age = var.object_ttl_days
    }
  }

  depends_on = [google_project_service.required]
}

resource "google_service_account" "ephemeral" {
  project      = var.gcp_project_id
  account_id   = "${var.service_name}-sa"
  display_name = "Parashell Ephemeral offload (Cloud Run)"
}

resource "google_storage_bucket_iam_member" "object_admin" {
  bucket = google_storage_bucket.payloads.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.ephemeral.email}"
}

resource "google_service_account_iam_member" "token_creator" {
  service_account_id = google_service_account.ephemeral.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "serviceAccount:${google_service_account.ephemeral.email}"
}

resource "google_cloud_run_v2_service" "ephemeral" {
  provider = google-beta

  project  = var.gcp_project_id
  name     = var.service_name
  location = var.gcp_region

  launch_stage         = "BETA"
  ingress              = "INGRESS_TRAFFIC_ALL"
  default_uri_disabled = true
  deletion_protection  = false

  template {
    service_account = google_service_account.ephemeral.email

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = data.google_artifact_registry_docker_image.ephemeral.self_link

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

      env {
        name  = "EPHEMERAL_BUCKET"
        value = google_storage_bucket.payloads.name
      }

      env {
        name  = "GCS_SIGNER_SA"
        value = google_service_account.ephemeral.email
      }

      env {
        name  = "URL_TTL_SECONDS"
        value = tostring(var.url_ttl_seconds)
      }

      env {
        name  = "MAX_PAYLOAD_BYTES"
        value = tostring(var.max_payload_bytes)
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
    google_storage_bucket_iam_member.object_admin,
    google_service_account_iam_member.token_creator,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  count    = var.allow_unauthenticated ? 1 : 0
  project  = var.gcp_project_id
  location = google_cloud_run_v2_service.ephemeral.location
  name     = google_cloud_run_v2_service.ephemeral.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "invokers" {
  for_each = var.allow_unauthenticated ? toset([]) : toset(var.invoker_members)
  project  = var.gcp_project_id
  location = google_cloud_run_v2_service.ephemeral.location
  name     = google_cloud_run_v2_service.ephemeral.name
  role     = "roles/run.invoker"
  member   = each.value
}

resource "google_cloud_run_domain_mapping" "ephemeral" {
  project  = var.gcp_project_id
  location = var.gcp_region
  name     = var.ephemeral_hostname

  metadata {
    namespace = var.gcp_project_id
  }

  spec {
    route_name = google_cloud_run_v2_service.ephemeral.name
  }
}

resource "cloudflare_dns_record" "ephemeral" {
  zone_id = var.cloudflare_zone_id
  name    = var.ephemeral_hostname
  type    = "CNAME"
  content = "ghs.googlehosted.com"
  proxied = true
  ttl     = 1

  depends_on = [google_cloud_run_domain_mapping.ephemeral]
}
