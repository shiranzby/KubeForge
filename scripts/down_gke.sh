#!/usr/bin/env bash
set -euo pipefail

_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
ZONE="${GCP_ZONE:-us-central1-a}"
REGION="${GCP_REGION:-us-central1}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== 1. Delete Kubernetes external LB & PVC resources first (avoid orphan billing) ==="
if gcloud container clusters describe "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
  gcloud container clusters get-credentials "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}"
  kubectl -n argocd delete application kubeforge-go --ignore-not-found || true
  for gns in $(kubectl get gateway,httproute,ingress -A --no-headers 2>/dev/null | awk '{print $1}' | sort -u); do
    kubectl -n "${gns}" delete gateway,httproute,ingress --all --ignore-not-found || true
  done
  kubectl -n kubeforge delete svc --all --ignore-not-found || true
  kubectl -n ingress-nginx delete svc --all --ignore-not-found || true
  kubectl -n istio-system delete svc --all --ignore-not-found || true
  kubectl -n logging delete statefulset loki --ignore-not-found || true
  for ns in logging ai-llm harbor middleware logging-efk tracing tekton-pipelines cattle-system default; do
    if [[ "${ns}" == "default" ]]; then
      kubectl get pvc -n default --no-headers 2>/dev/null | awk '/shared-ws/ {print $1}' | xargs -r kubectl -n default delete pvc --ignore-not-found || true
    else
      kubectl -n "${ns}" delete pvc --all --ignore-not-found || true
    fi
  done
  kubectl -n rook-ceph delete cephcluster rook-ceph --ignore-not-found --wait=false || true
  echo "Waiting 35s for GKE controllers to release L7/L4 Forwarding Rules & PVCs..."
  sleep 35
  echo "=== 2. Detach & delete any Rook-Ceph raw OSD disks ==="
  if [[ -f "${ROOT_DIR}/labs/02-rook-ceph/detach_gke_osd_disks.sh" ]]; then
    bash "${ROOT_DIR}/labs/02-rook-ceph/detach_gke_osd_disks.sh" || true
  fi
  echo "=== 3. Delete GKE cluster ${CLUSTER} ==="
  gcloud container clusters delete "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}" --quiet
else
  echo "Cluster ${CLUSTER} does not exist (already deleted)."
fi

echo "=== 4. Delete any leftover rook-osd-* disks ==="
if [[ -f "${ROOT_DIR}/labs/02-rook-ceph/detach_gke_osd_disks.sh" ]]; then
  bash "${ROOT_DIR}/labs/02-rook-ceph/detach_gke_osd_disks.sh" || true
fi

echo "=== 5. Check residual billable resources ==="
echo "--- Artifact Registry Images (free up to 0.5 GiB) ---"
gcloud artifacts docker images list "${REGION}-docker.pkg.dev/${PROJECT}/kube-forge" --include-tags || true

echo "Done! Next steps:"
echo "  1. Read-only audit (0 writes): python scripts/cleanup_gcp_api.py --project=${PROJECT}"
echo "  2. Guarded cleanup (requires explicit confirmation): python scripts/cleanup_gcp_api.py --apply --project=${PROJECT} --yes"
