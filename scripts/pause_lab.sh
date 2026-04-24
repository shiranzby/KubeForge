#!/usr/bin/env bash
set -euo pipefail

# KubeForge Overnight Zero-Node Hibernate Script (Mode A)
# IMPORTANT: Run this script from your LOCAL workstation (Git Bash / WSL / macOS),
# NOT from inside k8s-mgr — otherwise stopping k8s-mgr terminates your SSH session mid-run!
# Keeps Zonal GKE control plane ($0 Free Tier) and ALL etcd state intact
# (Namespaces, CRDs, Helm Releases, RBAC, Argo CD Apps), while scaling worker
# nodes to 0 and stopping k8s-mgr VM so compute & ephemeral IP cost drops to $0/h!

_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
POOL="${GKE_NODE_POOL:-}"
DETACH_LB=0
FORCE_WIPE_ROOK=0
DRY_RUN=0

for arg in "$@"; do
  case "${arg}" in
    --detach-lb) DETACH_LB=1 ;;
    --force-wipe-rook) FORCE_WIPE_ROOK=1 ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help)
      echo "Usage: $0 [--detach-lb] [--force-wipe-rook] [--dry-run]"
      echo "  --detach-lb       : Delete ALL LoadBalancer Services across all namespaces (plus Gateway/HTTPRoute/Ingress)"
      echo "  --force-wipe-rook : Acknowledge that scaling to 0 destroys ephemeral /var/lib/rook MON DB on nodes"
      echo "  --dry-run         : Print commands without modifying GCP resources"
      exit 0
      ;;
    *) echo "Unknown flag: ${arg}" >&2; exit 1 ;;
  esac
done

run() {
  echo "+ $*"
  if [[ "${DRY_RUN}" -eq 0 ]]; then
    "$@"
  fi
}

detect_pool() {
  if [[ -n "${POOL}" ]]; then
    echo "${POOL}"
    return 0
  fi
  local found
  found="$(gcloud container node-pools list --cluster="${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}" --format='value(name)' 2>/dev/null | head -n 1 || true)"
  echo "${found:-default-pool}"
}

echo "=== [1/5] Safety check: active Rook-Ceph cluster ==="
if command -v kubectl >/dev/null 2>&1 && kubectl cluster-info >/dev/null 2>&1; then
  CEPH_CLUSTERS="$(kubectl -n rook-ceph get cephcluster --no-headers 2>/dev/null || true)"
  if [[ -n "${CEPH_CLUSTERS}" ]]; then
    echo "[ERROR] Active CephCluster detected in namespace 'rook-ceph':"
    echo "${CEPH_CLUSTERS}"
    echo "Scaling worker nodes to 0 destroys ephemeral /var/lib/rook MON DB and leaves rook-osd-* disks detached (~$2.40/mo)."
    echo "Recommended: run 'bash scripts/lab_profile.sh down storage' first."
    if [[ "${FORCE_WIPE_ROOK}" -ne 1 ]]; then
      echo "Aborting pause to protect Ceph data. Re-run with --force-wipe-rook ONLY if you intend to wipe Rook-Ceph." >&2
      exit 2
    fi
    echo "[WARN] --force-wipe-rook set: proceeding despite active CephCluster."
  fi
fi

echo "=== [2/5] Inspect billable LoadBalancers / Ingress / Gateway (all namespaces) ==="
if command -v kubectl >/dev/null 2>&1 && kubectl cluster-info >/dev/null 2>&1; then
  # NOTE: --field-selector spec.type=LoadBalancer requires Kubernetes >= 1.31 (supported on GKE 1.36).
  LB_SVCS="$(kubectl get svc -A --field-selector spec.type=LoadBalancer -o custom-columns=NS:.metadata.namespace,NAME:.metadata.name,IP:.status.loadBalancer.ingress[0].ip --no-headers 2>/dev/null || true)"
  if [[ -n "${LB_SVCS}" ]]; then
    echo "Detected LoadBalancer Services (each GCP LB Forwarding Rule costs ~\$0.025/h):"
    echo "${LB_SVCS}"
    if [[ "${DETACH_LB}" -eq 1 ]]; then
      echo "Removing Gateway/HTTPRoute/Ingress and ALL LoadBalancer Services across ALL namespaces..."
      for gns in $(kubectl get gateway,httproute,ingress -A --no-headers 2>/dev/null | awk '{print $1}' | sort -u); do
        run kubectl -n "${gns}" delete gateway,httproute,ingress --all --ignore-not-found
      done
      while read -r svc_ns svc_name _; do
        [[ -z "${svc_ns}" || -z "${svc_name}" ]] && continue
        run kubectl -n "${svc_ns}" delete svc "${svc_name}" --ignore-not-found
      done <<< "${LB_SVCS}"
    else
      echo "TIP: Re-run with --detach-lb if pausing >12h (watch out for ingress-nginx, istio-system, harbor, cattle-system!)."
    fi
  else
    echo "No billable LoadBalancer Services detected."
  fi
  echo "Remaining PVCs across all namespaces (pd-standard costs ~\$0.04/GiB-month even when nodes=0!):"
  kubectl get pvc -A 2>/dev/null || echo "  (none or kubectl unavailable)"
  echo "Snapshot active namespaces before scaling to 0:"
  kubectl get ns --no-headers | awk '{print "  ns/"$1}' || true
fi

echo "=== [3/5] Hibernate GKE worker pool -> 0 nodes (keeps etcd state!) ==="
if gcloud container clusters describe "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
  POOL="$(detect_pool)"
  run gcloud container clusters resize "${CLUSTER}" \
    --node-pool="${POOL}" \
    --num-nodes=0 \
    --zone="${ZONE}" \
    --project="${PROJECT}" \
    --quiet
else
  echo "Cluster '${CLUSTER}' does not exist (already torn down)."
fi

echo "=== [4/5] Check persistent disks (avoid silent monthly billing) ==="
gcloud compute disks list --project="${PROJECT}" --filter="zone:(${ZONE})" \
  --format="table(name,sizeGb,type.basename(),users.len():label=ATTACHED)" || true
echo "NOTE: Zonal pd-standard PVCs cost ~\$0.04/GiB-month (e.g. 5Gi Loki/Ollama ~\$0.20/mo each; 3x20Gi rook-osd-* ~\$2.40/mo)."

echo "=== [5/5] Stop management VM k8s-mgr (keeps jenkins_home & kuboard_data!) ==="
if gcloud compute instances describe k8s-mgr --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
  run gcloud compute instances stop k8s-mgr --zone="${ZONE}" --project="${PROJECT}" --quiet
fi

echo "=== PAUSE COMPLETE ==="
echo "Next study session, restore in ~2 minutes from your LOCAL machine:"
echo "  bash scripts/resume_lab.sh --chapter <NN>"
