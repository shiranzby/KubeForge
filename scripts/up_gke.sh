#!/usr/bin/env bash
set -euo pipefail

_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
REGION="${GCP_REGION:-us-central1}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
MODE="standard"
ENABLE_GMP=0

for arg in "$@"; do
  case "${arg}" in
    --mode=standard|--mode=core) MODE="standard" ;;
    --mode=fullstack|--mode=enterprise) MODE="fullstack" ;;
    --enable-gmp) ENABLE_GMP=1 ;;
    -h|--help)
      echo "Usage: $0 [--mode=standard|fullstack] [--enable-gmp]"
      echo "  standard  (default, alias: core)      : 2 x e2-standard-2 Spot (4 vCPU / 16 GiB RAM, ~11.8 GiB allocatable, UBUNTU_CONTAINERD) - Core + 1-2 labs incl. Rook-Ceph"
      echo "  fullstack (alias: enterprise)         : 2 x n2-standard-4 Spot (8 vCPU / 32 GiB RAM, ~26.45 GiB allocatable, UBUNTU_CONTAINERD) - all 7 layers (~17.4 GiB steady-state; avoids E2_CPUS=8 free-trial quota)"
      echo "  --enable-gmp                          : Enable Google Cloud Managed Service for Prometheus (disabled by default to avoid double-billing alongside in-cluster kube-prometheus-stack)"
      exit 0
      ;;
    *)
      echo "Unknown arg: ${arg}" >&2
      echo "Usage: $0 [--mode=standard|fullstack] [--enable-gmp]" >&2
      exit 1
      ;;
  esac
done

case "${MODE}" in
  standard)
    MACHINE_TYPE="${GKE_MACHINE_TYPE:-e2-standard-2}"
    NUM_NODES="${GKE_NUM_NODES:-2}"
    IMAGE_TYPE="${GKE_IMAGE_TYPE:-UBUNTU_CONTAINERD}"
    DISK_SIZE="${GKE_DISK_SIZE:-30}"
    EST_COST="~\$0.04/h (Spot)"
    ;;
  fullstack)
    MACHINE_TYPE="${GKE_MACHINE_TYPE:-n2-standard-4}"
    NUM_NODES="${GKE_NUM_NODES:-2}"
    IMAGE_TYPE="${GKE_IMAGE_TYPE:-UBUNTU_CONTAINERD}"
    DISK_SIZE="${GKE_DISK_SIZE:-50}"
    EST_COST="~\$0.08/h (Spot)"
    ;;
esac

echo "=== 1. Create GKE Zonal Cluster (${CLUSTER}, mode=${MODE}, ${NUM_NODES}x ${MACHINE_TYPE} Spot, ${IMAGE_TYPE}, GMP=${ENABLE_GMP}, est ${EST_COST}) ==="
echo "Topology: 1 Google-managed Control Plane (Zonal free tier) + ${NUM_NODES} Worker nodes in default-pool (managed from external k8s-mgr)."
GMP_FLAG="--no-enable-managed-prometheus"
if [[ "${ENABLE_GMP}" -eq 1 ]]; then
  GMP_FLAG="--enable-managed-prometheus"
fi
gcloud container clusters create "${CLUSTER}" \
  --project="${PROJECT}" \
  --zone="${ZONE}" \
  --network="k8s-learn-vpc" \
  --subnetwork="k8s-learn-subnet" \
  --enable-ip-alias \
  --cluster-secondary-range-name="gke-pods" \
  --services-secondary-range-name="gke-services" \
  --gateway-api=standard \
  --enable-network-policy \
  --workload-pool="${PROJECT}.svc.id.goog" \
  --image-type="${IMAGE_TYPE}" \
  --machine-type="${MACHINE_TYPE}" \
  --disk-type="pd-standard" \
  --disk-size="${DISK_SIZE}" \
  --num-nodes="${NUM_NODES}" \
  "${GMP_FLAG}" \
  --spot

echo "=== 2. Fetch kubeconfig & verify nodes ==="
gcloud container clusters get-credentials "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}"
kubectl get nodes -o wide

echo "Done! Tip: run 'bash scripts/pause_lab.sh' from your LOCAL Git Bash/WSL when finishing today to hibernate at \$0/h compute while keeping cluster state."
echo "Next step: deploy core stack or run 'bash scripts/lab_profile.sh list'."
