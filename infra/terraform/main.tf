terraform {
  required_version = ">= 1.6.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

locals {
  node_machine_type = var.mode == "fullstack" ? "n2-standard-4" : "e2-standard-2"
  node_disk_size_gb = var.mode == "fullstack" ? 50 : 30
}

resource "google_compute_network" "vpc" {
  name                    = "k8s-learn-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "subnet" {
  name                     = "k8s-learn-subnet"
  ip_cidr_range            = var.subnet_cidr
  region                   = var.region
  network                  = google_compute_network.vpc.id
  private_ip_google_access = true

  secondary_ip_range {
    range_name    = "gke-pods"
    ip_cidr_range = var.pods_cidr
  }
  secondary_ip_range {
    range_name    = "gke-services"
    ip_cidr_range = var.services_cidr
  }
}

# VPC Firewall Rules: IAP SSH, internal cluster traffic, and GCE L7/LB health checks
resource "google_compute_firewall" "allow_iap_ssh" {
  name      = "k8s-learn-allow-iap-ssh"
  network   = google_compute_network.vpc.name
  direction = "INGRESS"

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["iap-ssh"]
}

resource "google_compute_firewall" "allow_internal" {
  name      = "k8s-learn-allow-internal"
  network   = google_compute_network.vpc.name
  direction = "INGRESS"

  allow {
    protocol = "tcp"
  }
  allow {
    protocol = "udp"
  }
  allow {
    protocol = "icmp"
  }

  source_ranges = [var.subnet_cidr, var.pods_cidr, var.services_cidr]
}

resource "google_compute_firewall" "allow_gce_health_checks" {
  name      = "k8s-learn-allow-gce-hc"
  network   = google_compute_network.vpc.name
  direction = "INGRESS"

  allow {
    protocol = "tcp"
    ports    = ["80", "443", "8080", "10256"]
  }

  source_ranges = ["35.191.0.0/16", "130.211.0.0/22"]
}

resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "kube-forge"
  format        = "DOCKER"
  description   = "KubeForge OCI container registry"
}

# IAM ServiceAccounts & Workload Identity Binding
resource "google_service_account" "app_gsa" {
  account_id   = "kubeforge-app-gsa"
  display_name = "KubeForge Workload Identity App GSA"
}

resource "google_service_account" "mgr_sa" {
  account_id   = "k8s-mgr-sa"
  display_name = "KubeForge Manager VM Service Account"
}

resource "google_project_iam_member" "app_gsa_logging" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.app_gsa.email}"
}

resource "google_project_iam_member" "app_gsa_monitoring" {
  project = var.project_id
  role    = "roles/monitoring.metricWriter"
  member  = "serviceAccount:${google_service_account.app_gsa.email}"
}

resource "google_project_iam_member" "mgr_sa_ar_writer" {
  project = var.project_id
  role    = "roles/artifactregistry.writer"
  member  = "serviceAccount:${google_service_account.mgr_sa.email}"
}

resource "google_project_iam_member" "mgr_sa_gke_viewer" {
  project = var.project_id
  role    = "roles/container.clusterViewer"
  member  = "serviceAccount:${google_service_account.mgr_sa.email}"
}

# Bind KSA `kubeforge/kubeforge-wi-sa` (deploy/rbac/03-workload-identity.yaml) to app_gsa
resource "google_service_account_iam_member" "app_wi_binding" {
  service_account_id = google_service_account.app_gsa.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[kubeforge/kubeforge-wi-sa]"

  depends_on = [google_container_cluster.gke]
}

resource "google_container_cluster" "gke" {
  name                     = var.cluster_name
  location                 = var.zone
  network                  = google_compute_network.vpc.id
  subnetwork               = google_compute_subnetwork.subnet.id
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = false

  ip_allocation_policy {
    cluster_secondary_range_name  = "gke-pods"
    services_secondary_range_name = "gke-services"
  }

  network_policy {
    enabled  = true
    provider = "CALICO"
  }

  addons_config {
    network_policy_config {
      disabled = false
    }
  }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  gateway_api_config {
    channel = "CHANNEL_STANDARD"
  }
}

resource "google_container_node_pool" "default_pool" {
  name       = "default-pool"
  location   = var.zone
  cluster    = google_container_cluster.gke.name
  node_count = var.node_count

  node_config {
    spot         = var.spot
    machine_type = local.node_machine_type
    image_type   = "UBUNTU_CONTAINERD"
    disk_size_gb = local.node_disk_size_gb
    disk_type    = "pd-standard"
    # Lab default uses cluster-level cloud-platform scope constrained by IAM/Workload Identity.
    # For production, prefer a dedicated least-privilege node service_account email here.
    oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]

    workload_metadata_config {
      mode = "GKE_METADATA"
    }
  }
}

# Manager VM (k8s-mgr) running Jenkins CI & Kuboard v3 (private IP, accessed via IAP SSH)
resource "google_compute_instance" "mgr" {
  count        = var.enable_mgr_vm ? 1 : 0
  name         = "k8s-mgr"
  machine_type = var.mgr_machine_type
  zone         = var.zone
  tags         = ["k8s-mgr", "iap-ssh"]

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2404-lts-amd64"
      size  = var.mgr_disk_size_gb
      type  = "pd-balanced"
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.subnet.id
    # No external IP by default; use `gcloud compute ssh k8s-mgr --tunnel-through-iap`.
    # NOTE: private_ip_google_access only covers Google APIs. Running scripts/bootstrap_mgr.sh
    # (apt, GitHub, Docker Hub) requires either adding Cloud NAT to this VPC or temporarily
    # enabling `access_config {}` during initial bootstrap.
  }

  service_account {
    email  = google_service_account.mgr_sa.email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }

  metadata = {
    enable-oslogin = "TRUE"
  }
}
