variable "project_id" {
  description = "GCP project ID hosting the KubeForge learning cluster."
  type        = string
  default     = "k8s-learn-shy"
}

variable "region" {
  description = "GCP region for VPC subnet and Artifact Registry."
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "GCP zone for the zonal GKE cluster and optional k8s-mgr VM."
  type        = string
  default     = "us-central1-a"
}

variable "mode" {
  description = "Cluster sizing profile: 'standard' (e2-standard-2) or 'fullstack' (n2-standard-4)."
  type        = string
  default     = "standard"

  validation {
    condition     = contains(["standard", "fullstack"], var.mode)
    error_message = "mode must be either 'standard' or 'fullstack'."
  }
}

variable "cluster_name" {
  description = "Name of the GKE cluster."
  type        = string
  default     = "k8s-learn-gke"
}

variable "node_count" {
  description = "Number of worker nodes in the default node pool."
  type        = number
  default     = 2
}

variable "spot" {
  description = "Whether to use Spot VMs for the GKE node pool."
  type        = bool
  default     = true
}

variable "subnet_cidr" {
  description = "Primary CIDR range for the GKE VPC subnet."
  type        = string
  default     = "10.10.0.0/20"
}

variable "pods_cidr" {
  description = "Secondary CIDR range for GKE Pods."
  type        = string
  default     = "10.20.0.0/16"
}

variable "services_cidr" {
  description = "Secondary CIDR range for GKE Services."
  type        = string
  default     = "10.30.0.0/20"
}

variable "enable_mgr_vm" {
  description = "Provision the k8s-mgr management VM (Jenkins + Kuboard via IAP SSH)."
  type        = bool
  default     = true
}

variable "mgr_machine_type" {
  description = "Machine type for the k8s-mgr VM."
  type        = string
  default     = "e2-medium"
}

variable "mgr_disk_size_gb" {
  description = "Boot disk size (GB) for the k8s-mgr VM."
  type        = number
  default     = 30
}
