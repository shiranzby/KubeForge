#!/usr/bin/env bash
set -euo pipefail

# KubeForge Chapter-Aware Resume Script
# IMPORTANT: Run this script from your LOCAL workstation (Git Bash / WSL / macOS),
# NOT from inside k8s-mgr (which may be TERMINATED).
# Restores k8s-mgr VM, wakes hibernated 0-node GKE cluster (or creates right-sized
# tier for --chapter NN if deleted), refreshes kubeconfig, starts port-forwards
# on k8s-mgr, detects empty git-server/detached LB, and prints SSH tunnel command.

_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
POOL="${GKE_NODE_POOL:-}"
VM_USER="${VM_USER:-${USER:-ubuntu}}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_k8s_learn}"
REMOTE_REPO_DIR="${REMOTE_REPO_DIR:-~/k8s-learn-gcp}"
CHAPTER=""
MODE=""
DRY_RUN=0
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --chapter) CHAPTER="${2:-}"; shift 2 ;;
    --mode=*) MODE="${1#*=}"; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help)
      echo "Usage: $0 [--chapter 00..23] [--mode=minimal|standard|fullstack] [--dry-run]"
      echo "Env vars: GCP_PROJECT, GCP_ZONE, GKE_CLUSTER, GKE_NODE_POOL, VM_USER, SSH_KEY, REMOTE_REPO_DIR"
      exit 0
      ;;
    *) echo "Unknown arg: $1" >&2; exit 1 ;;
  esac
done

# Pick minimum scientific tier based on chapter number
if [[ -z "${MODE}" ]]; then
  case "${CHAPTER}" in
    00|01|02|03|04|13|23) MODE="minimal" ;;
    21) MODE="fullstack" ;;
    *) MODE="standard" ;;
  esac
fi

OPT_FLAG=""
if [[ -n "${CHAPTER}" ]] && [[ "${CHAPTER}" =~ ^[0-9]+$ ]]; then
  CH_NUM=$((10#${CHAPTER}))
  if [[ "${CH_NUM}" -ge 14 && "${CH_NUM}" -le 22 ]]; then
    OPT_FLAG=" -WithOptionalPorts"
  fi
fi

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

echo "=== [1/5] Start management VM k8s-mgr (project=${PROJECT}) ==="
run gcloud compute instances start k8s-mgr --zone="${ZONE}" --project="${PROJECT}" --quiet
MGR_IP="<MGR_EXTERNAL_IP>"
if [[ "${DRY_RUN}" -eq 0 ]]; then
  MGR_IP="$(gcloud compute instances describe k8s-mgr --zone="${ZONE}" --project="${PROJECT}" --format='value(networkInterfaces[0].accessConfigs[0].natIP)')"
  echo "k8s-mgr external IP (ephemeral — changes after every stop/start!): ${MGR_IP}"
fi

if [[ "${MODE}" == "minimal" ]]; then
  echo "Chapter ${CHAPTER:-00-04/13/23} uses 'minimal' mode (k8s-mgr only / local kind). GKE stays off at \$0/h!"
  echo "SSH command: ssh -i \"${SSH_KEY}\" ${VM_USER}@${MGR_IP}"
  exit 0
fi

echo "=== [2/5] Resume or create GKE cluster (target mode=${MODE}) ==="
if gcloud container clusters describe "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
  POOL="$(detect_pool)"
  # Use currentNodeCount (live count), NOT immutable initialNodeCount!
  CUR_NODES="$(gcloud container clusters describe "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}" --format='value(currentNodeCount)' 2>/dev/null || echo 0)"
  CUR_NODES="${CUR_NODES:-0}"
  if [[ "${CUR_NODES}" -eq 0 ]]; then
    echo "Hibernated cluster found (0 live nodes). Scaling pool '${POOL}' back to 2 nodes (etcd state preserved)..."
    run gcloud container clusters resize "${CLUSTER}" --node-pool="${POOL}" --num-nodes=2 --zone="${ZONE}" --project="${PROJECT}" --quiet
  else
    echo "Cluster already running with ${CUR_NODES} live node(s) in pool '${POOL}'."
  fi
else
  echo "Cluster '${CLUSTER}' not found. Creating right-sized '${MODE}' cluster..."
  run bash "${ROOT_DIR}/scripts/up_gke.sh" --mode="${MODE}"
fi

echo "=== [3/5] Refresh kubeconfig, verify nodes & check ephemeral drift ==="
run gcloud container clusters get-credentials "${CLUSTER}" --zone="${ZONE}" --project="${PROJECT}"
if [[ "${DRY_RUN}" -eq 0 ]]; then
  kubectl wait --for=condition=Ready nodes --all --timeout=180s
  kubectl get nodes -o wide
  kubectl get pods -n kubeforge 2>/dev/null || true

  # Detect empty in-cluster argocd/git-server (ephemeral emptyDir lost after node hibernate!)
  if kubectl -n argocd get deploy git-server >/dev/null 2>&1; then
    GIT_REFS="$(kubectl -n argocd exec deploy/git-server -- sh -c 'git --git-dir=/srv/git/kube-forge-lab.git show-ref 2>/dev/null || true' 2>/dev/null || true)"
    if [[ -z "${GIT_REFS}" ]]; then
      echo "[HINT] argocd/git-server repo is empty (normal after 0-node hibernate). Restore with:"
      echo "       bash scripts/setup_argocd_gitops_demo.sh"
    fi
  fi

  # Detect detached LoadBalancer / Gateway services (e.g. after pause_lab.sh --detach-lb)
  GW_COUNT="$(kubectl -n kubeforge get gateway --no-headers 2>/dev/null | wc -l | tr -d ' ' || echo 0)"
  if [[ "${GW_COUNT}" -eq 0 ]]; then
    echo "[HINT] No Gateway found in namespace 'kubeforge'. If paused with --detach-lb, restore with:"
    echo "       kubectl apply -f deploy/gateway/gateway-api.yaml"
  fi
  LB_COUNT="$(kubectl get svc -A --field-selector spec.type=LoadBalancer --no-headers 2>/dev/null | wc -l | tr -d ' ' || echo 0)"
  if [[ "${LB_COUNT}" -eq 0 ]]; then
    echo "[INFO] 0 external LoadBalancer Services currently attached (good for FinOps; re-apply ingress-nginx/gateway if lab needs LB)."
  fi
fi

echo "=== [4/5] Start idempotent kubectl port-forwards on k8s-mgr ==="
SSH_OPTS=(-o StrictHostKeyChecking=accept-new -o ConnectTimeout=10)
if [[ -f "${SSH_KEY}" ]]; then
  SSH_OPTS+=(-i "${SSH_KEY}")
fi
if [[ "${DRY_RUN}" -eq 0 ]]; then
  if ssh "${SSH_OPTS[@]}" "${VM_USER}@${MGR_IP}" "bash ${REMOTE_REPO_DIR}/scripts/start_port_forwards.sh" 2>/dev/null; then
    echo "Port-forwards refreshed on k8s-mgr."
  else
    echo "[WARN] Could not auto-start port-forwards via SSH on ${VM_USER}@${MGR_IP}. Run manually inside k8s-mgr:"
    echo "       bash ${REMOTE_REPO_DIR}/scripts/start_port_forwards.sh"
  fi
else
  echo "+ ssh ${VM_USER}@${MGR_IP} \"bash ${REMOTE_REPO_DIR}/scripts/start_port_forwards.sh\""
fi

echo "=== [5/5] Windows/Local SSH Tunnel Helper (8 Core + 12 Optional = 20 Ports) ==="
echo "NOTE: Ephemeral IP changes on every VM restart; run:"
echo "  powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1 -Project ${PROJECT} -User ${VM_USER} -KeyPath \"${SSH_KEY}\"${OPT_FLAG}"
echo "Core 8 ports    : 10088 Kuboard | 8080 Jenkins | 13000 Grafana | 18080 kubeforge-go | 18086 kubeforge-frontend | 18443 Argo CD | 19090 Prometheus | 19093 Alertmanager"
echo "Optional 12     : 17000 Ceph | 15672 RabbitMQ | 18082 Kafka UI | 18085 Harbor | 18444 Rancher | 19097 Tekton | 20001 Kiali | 15601 Kibana | 18088 SkyWalking | 18089 Pinpoint | 18090 Open WebUI | 11434 Ollama"
if [[ -n "${CHAPTER}" ]]; then
  echo "Chapter ${CHAPTER} tip: check the matching profile in 'bash scripts/lab_profile.sh list'."
fi
