data "doppler_secrets" "stripe" {
  project = var.doppler_project
  config  = var.doppler_config
}

locals {
  stripe_secret_key     = data.doppler_secrets.stripe.map["STRIPE_SECRET_KEY"]
  stripe_webhook_secret = data.doppler_secrets.stripe.map["STRIPE_WEBHOOK_SECRET"]
  database_url          = data.doppler_secrets.stripe.map["DATABASE_URL"]

  stripe_price_env = {
    STRIPE_FREE_PRICE_ID    = lookup(data.doppler_secrets.stripe.map, "STRIPE_FREE_PRICE_ID", "")
    STRIPE_PRO_PRICE_ID     = lookup(data.doppler_secrets.stripe.map, "STRIPE_PRO_PRICE_ID", "")
    STRIPE_POWER_PRICE_ID   = lookup(data.doppler_secrets.stripe.map, "STRIPE_POWER_PRICE_ID", "")
    STRIPE_ULTRA_PRICE_ID   = lookup(data.doppler_secrets.stripe.map, "STRIPE_ULTRA_PRICE_ID", "")
    STRIPE_OVERAGE_PRICE_ID = lookup(data.doppler_secrets.stripe.map, "STRIPE_OVERAGE_PRICE_ID", "")
  }

  plain_env = merge(local.stripe_price_env, {
    GCP_PROJECT_ID                     = var.gcp_project_id
    FIRESTORE_DATABASE_ID              = var.firestore_database_id
    IDEMPOTENCY_COLLECTION             = var.idempotency_collection
    IDEMPOTENCY_TTL_SECONDS            = tostring(var.idempotency_ttl_seconds)
    STRIPE_SIGNATURE_TOLERANCE_SECONDS = tostring(var.signature_tolerance_seconds)
  })

  required_services = [
    "run.googleapis.com",
    "firestore.googleapis.com",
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

resource "google_firestore_database" "this" {
  project = var.gcp_project_id
  name    = var.firestore_database_id

  location_id = var.firestore_location_id
  type        = "FIRESTORE_NATIVE"

  delete_protection_state           = "DELETE_PROTECTION_ENABLED"
  point_in_time_recovery_enablement = "POINT_IN_TIME_RECOVERY_ENABLED"
  deletion_policy                   = "ABANDON"

  lifecycle {
    prevent_destroy = true
  }

  depends_on = [google_project_service.required]
}

resource "google_firestore_field" "idempotency_ttl" {
  project    = var.gcp_project_id
  database   = google_firestore_database.this.name
  collection = var.idempotency_collection
  field      = "expires_at"

  ttl_config {}
}

resource "google_artifact_registry_repository" "webhook" {
  project       = var.gcp_project_id
  location      = var.gcp_region
  repository_id = var.service_name
  format        = "DOCKER"
  description   = "Container images for the Parashell Stripe webhook."

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret" "stripe_secret_key" {
  project   = var.gcp_project_id
  secret_id = "${var.service_name}-stripe-secret-key"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret_version" "stripe_secret_key" {
  secret      = google_secret_manager_secret.stripe_secret_key.id
  secret_data = local.stripe_secret_key
}

resource "google_secret_manager_secret" "stripe_webhook_secret" {
  project   = var.gcp_project_id
  secret_id = "${var.service_name}-stripe-webhook-secret"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret_version" "stripe_webhook_secret" {
  secret      = google_secret_manager_secret.stripe_webhook_secret.id
  secret_data = local.stripe_webhook_secret
}

resource "google_secret_manager_secret" "database_url" {
  project   = var.gcp_project_id
  secret_id = "${var.service_name}-database-url"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret_version" "database_url" {
  secret      = google_secret_manager_secret.database_url.id
  secret_data = local.database_url
}

resource "google_service_account" "webhook" {
  project      = var.gcp_project_id
  account_id   = "${var.service_name}-sa"
  display_name = "Parashell Stripe webhook (Cloud Run)"
}

resource "google_project_iam_member" "firestore_user" {
  project = var.gcp_project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.webhook.email}"
}

resource "google_secret_manager_secret_iam_member" "stripe_secret_key" {
  project   = var.gcp_project_id
  secret_id = google_secret_manager_secret.stripe_secret_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.webhook.email}"
}

resource "google_secret_manager_secret_iam_member" "stripe_webhook_secret" {
  project   = var.gcp_project_id
  secret_id = google_secret_manager_secret.stripe_webhook_secret.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.webhook.email}"
}

resource "google_secret_manager_secret_iam_member" "database_url" {
  project   = var.gcp_project_id
  secret_id = google_secret_manager_secret.database_url.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.webhook.email}"
}

resource "google_cloud_run_v2_service" "webhook" {
  provider = google-beta

  project  = var.gcp_project_id
  name     = var.service_name
  location = var.gcp_region

  launch_stage         = "BETA"
  ingress              = "INGRESS_TRAFFIC_ALL"
  default_uri_disabled = true

  template {
    service_account = google_service_account.webhook.email

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = var.container_image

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

      env {
        name = "STRIPE_SECRET_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.stripe_secret_key.secret_id
            version = "latest"
          }
        }
      }

      env {
        name = "STRIPE_WEBHOOK_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.stripe_webhook_secret.secret_id
            version = "latest"
          }
        }
      }

      env {
        name = "DATABASE_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.database_url.secret_id
            version = "latest"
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
    google_secret_manager_secret_iam_member.stripe_secret_key,
    google_secret_manager_secret_iam_member.stripe_webhook_secret,
    google_secret_manager_secret_iam_member.database_url,
    google_project_iam_member.firestore_user,
    google_firestore_database.this,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "public_invoker" {
  project  = var.gcp_project_id
  location = google_cloud_run_v2_service.webhook.location
  name     = google_cloud_run_v2_service.webhook.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_domain_mapping" "webhook" {
  project  = var.gcp_project_id
  location = var.gcp_region
  name     = var.webhook_hostname

  metadata {
    namespace = var.gcp_project_id
  }

  spec {
    route_name = google_cloud_run_v2_service.webhook.name
  }
}

resource "cloudflare_dns_record" "webhook" {
  zone_id = var.cloudflare_zone_id
  name    = var.webhook_hostname
  type    = "CNAME"
  content = "ghs.googlehosted.com"
  proxied = true
  ttl     = 1

  depends_on = [google_cloud_run_domain_mapping.webhook]
}

