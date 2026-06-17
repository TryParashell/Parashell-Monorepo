locals {
  bucket_name = var.bucket_name != "" ? var.bucket_name : "${var.gcp_project_id}-${var.service_name}"

  required_services = [
    "run.googleapis.com",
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

resource "cloudflare_r2_bucket" "payloads" {
  account_id    = var.cloudflare_account_id
  name          = local.bucket_name
  location      = var.r2_location
  storage_class = "Standard"
}

resource "cloudflare_r2_bucket_lifecycle" "payloads" {
  account_id  = var.cloudflare_account_id
  bucket_name = cloudflare_r2_bucket.payloads.name

  rules = [
    {
      id      = "expire-offloaded-objects"
      enabled = true

      conditions = {
        prefix = var.object_prefix
      }

      delete_objects_transition = {
        condition = {
          max_age = var.object_ttl_days * 86400
          type    = "Age"
        }
      }

      abort_multipart_uploads_transition = {
        condition = {
          max_age = var.object_ttl_days * 86400
          type    = "Age"
        }
      }
    }
  ]
}

resource "google_service_account" "ephemeral" {
  project      = var.gcp_project_id
  account_id   = "${var.service_name}-sa"
  display_name = "Parashell Ephemeral offload (Cloud Run)"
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
        value = cloudflare_r2_bucket.payloads.name
      }

      env {
        name  = "R2_ACCOUNT_ID"
        value = var.cloudflare_account_id
      }

      env {
        name  = "R2_ACCESS_KEY_ID"
        value = var.r2_access_key_id
      }

      env {
        name  = "R2_SECRET_ACCESS_KEY"
        value = var.r2_secret_access_key
      }

      env {
        name  = "OBJECT_PREFIX"
        value = var.object_prefix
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
    cloudflare_r2_bucket.payloads,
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
