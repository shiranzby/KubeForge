output "mode" {
  description = "Selected cluster sizing profile."
  value       = var.mode
}

output "node_machine_type" {
  description = "Resolved GKE worker node machine type."
  value       = local.node_machine_type
}

output "cluster_name" {
  description = "GKE cluster name."
  value       = google_container_cluster.gke.name
}

output "cluster_endpoint" {
  description = "GKE control plane endpoint."
  value       = google_container_cluster.gke.endpoint
  sensitive   = true
}

output "vpc_network" {
  description = "VPC network name."
  value       = google_compute_network.vpc.name
}

output "subnet_name" {
  description = "VPC subnet name."
  value       = google_compute_subnetwork.subnet.name
}

output "artifact_registry_url" {
  description = "Artifact Registry Docker repository base URL."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}

output "app_gsa_email" {
  description = "Workload Identity GCP ServiceAccount email for kubeforge/kubeforge-wi-sa."
  value       = google_service_account.app_gsa.email
}

output "mgr_sa_email" {
  description = "ServiceAccount email attached to k8s-mgr VM."
  value       = google_service_account.mgr_sa.email
}

output "mgr_vm_name" {
  description = "Name of the provisioned k8s-mgr VM (null when disabled)."
  value       = var.enable_mgr_vm ? google_compute_instance.mgr[0].name : null
}

output "mgr_iap_ssh_command" {
  description = "Command to tunnel Jenkins (8080) and Kuboard (10088) from k8s-mgr via IAP."
  value       = var.enable_mgr_vm ? "gcloud compute ssh ${google_compute_instance.mgr[0].name} --zone=${var.zone} --tunnel-through-iap -- -L 8080:127.0.0.1:8080 -L 10088:127.0.0.1:10088" : null
}
