#!/usr/bin/env bash
set -euo pipefail

# KubeForge Zero-Cloud-Account Local Quickstart (T07)
# Runs Go API + Nginx frontend locally from the current commit without any GCP account,
# Artifact Registry credentials, or personal domain dependencies.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="check"
CLUSTER_NAME="${LOCAL_CLUSTER_NAME:-kubeforge-local}"
NS="${LOCAL_NAMESPACE:-kubeforge}"
GO_IMG="${LOCAL_GO_IMAGE:-kubeforge-go:local}"
NGINX_IMG="${LOCAL_NGINX_IMAGE:-kubeforge-nginx:local}"

usage() {
  cat <<'EOF'
Usage: bash scripts/local_quickstart.sh [--check-deps | --mode=docker | --mode=kind | --cleanup]
  --check-deps   Check required local tools (docker, go, kind, kubectl, helm) without making changes
  --mode=docker  Build kubeforge-go:local and run standalone smoke test on 127.0.0.1:18080 (4C/4G friendly)
  --mode=kind    Build local images, load into kind cluster 'kubeforge-local', deploy Helm chart with local overrides
  --cleanup      Remove standalone container or local kind cluster created by this script
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check-deps) MODE="check" ;;
    --mode=docker) MODE="docker" ;;
    --mode=kind) MODE="kind" ;;
    --cleanup) MODE="cleanup" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 1 ;;
  esac
  shift
done

check_tool() {
  local tool="$1"
  if command -v "${tool}" >/dev/null 2>&1; then
    echo "  [OK] ${tool} -> $(command -v "${tool}")"
    return 0
  fi
  echo "  [MISSING] ${tool}"
  return 1
}

if [[ "${MODE}" == "check" ]]; then
  echo "=== KubeForge Local Dependency Check (zero cloud credentials needed) ==="
  check_tool go || true
  check_tool docker || true
  check_tool kind || true
  check_tool kubectl || true
  check_tool helm || true
  echo "Tip: Run 'bash scripts/local_quickstart.sh --mode=docker' (minimal) or '--mode=kind' (full Helm smoke)."
  exit 0
fi

if [[ "${MODE}" == "cleanup" ]]; then
  echo "=== Cleaning local KubeForge quickstart resources ==="
  command -v docker >/dev/null 2>&1 && docker rm -f kubeforge-go-local >/dev/null 2>&1 || true
  command -v kind >/dev/null 2>&1 && kind delete cluster --name "${CLUSTER_NAME}" >/dev/null 2>&1 || true
  echo "Local cleanup done."
  exit 0
fi

if [[ "${MODE}" == "docker" ]]; then
  command -v docker >/dev/null 2>&1 || { echo "[ERROR] docker is required for --mode=docker" >&2; exit 1; }
  echo "=== Building ${GO_IMG} from current repo ==="
  docker build -t "${GO_IMG}" "${ROOT_DIR}/app-go"
  docker rm -f kubeforge-go-local >/dev/null 2>&1 || true
  docker run -d --name kubeforge-go-local -p 127.0.0.1:18080:8080 \
    -e ENABLE_DEBUG_FAULT=false -e REDIS_REQUIRED=false "${GO_IMG}"
  sleep 2
  echo "=== Verifying /healthz, /readyz, /api/items ==="
  curl -fsS http://127.0.0.1:18080/healthz && echo ""
  curl -fsS http://127.0.0.1:18080/readyz && echo ""
  curl -fsS http://127.0.0.1:18080/api/items && echo ""
  echo "Done! Clean up anytime with: bash scripts/local_quickstart.sh --cleanup"
  exit 0
fi

if [[ "${MODE}" == "kind" ]]; then
  for req in docker kind kubectl helm; do
    command -v "${req}" >/dev/null 2>&1 || { echo "[ERROR] Missing '${req}' for --mode=kind" >&2; exit 1; }
  done
  echo "=== [1/4] Build local images (no Artifact Registry required) ==="
  docker build -t "${GO_IMG}" "${ROOT_DIR}/app-go"
  docker build -t "${NGINX_IMG}" "${ROOT_DIR}/app-v1-nginx"
  echo "=== [2/4] Create/reuse kind cluster '${CLUSTER_NAME}' & load images ==="
  if ! kind get clusters | grep -qx "${CLUSTER_NAME}"; then
    kind create cluster --name "${CLUSTER_NAME}"
  fi
  kind load docker-image "${GO_IMG}" --name "${CLUSTER_NAME}"
  kind load docker-image "${NGINX_IMG}" --name "${CLUSTER_NAME}"
  echo "=== [3/4] Deploy Helm chart with local image overrides ==="
  helm upgrade --install kubeforge-go "${ROOT_DIR}/deploy/helm/kube-forge" \
    --namespace "${NS}" --create-namespace \
    --set image.repository="${GO_IMG%%:*}" \
    --set image.tag="${GO_IMG##*:}" \
    --set image.pullPolicy=IfNotPresent \
    --set frontend.image.repository="${NGINX_IMG%%:*}" \
    --set frontend.image.tag="${NGINX_IMG##*:}" \
    --set frontend.image.pullPolicy=IfNotPresent \
    --set ingress.enabled=false \
    --set networkPolicy.enabled=false \
    --set env.enableDebugFault=false \
    --set env.redisRequired=true \
    --wait --timeout=180s
  echo "=== [4/4] Verify Pods & EndpointSlice ==="
  kubectl -n "${NS}" get pods,svc,endpointslice
  echo "Note: kind default CNI does not enforce NetworkPolicy unless Calico/Cilium is installed; networkPolicy.enabled=false is used for local smoke."
  echo "Port-forward API: kubectl -n ${NS} port-forward svc/kubeforge-go 18080:80"
  echo "Clean up anytime: bash scripts/local_quickstart.sh --cleanup"
fi
