#!/usr/bin/env bash
set -euo pipefail

# KubeForge One-Click Namespace Health & Troubleshooting Doctor (Vol 10)
# Usage:
#   bash scripts/ops-doctor.sh [namespace]   # defaults to 'kubeforge'
#   bash scripts/ops-doctor.sh --all         # summarizes all namespaces

NS="${1:-kubeforge}"
ALL_MODE=0
if [[ "${NS}" == "--all" || "${NS}" == "-A" ]]; then
  ALL_MODE=1
elif [[ "${NS}" == "-h" || "${NS}" == "--help" ]]; then
  echo "Usage: $0 [namespace | --all]"
  exit 0
fi

if ! command -v kubectl >/dev/null 2>&1; then
  echo "ERROR: kubectl not found in PATH." >&2
  exit 1
fi

echo "================================================================"
echo "KubeForge Ops Doctor | $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
echo "Context: $(kubectl config current-context 2>/dev/null || echo 'unknown')"
echo "Target : $( [[ ${ALL_MODE} -eq 1 ]] && echo 'ALL namespaces' || echo "namespace/${NS}" )"
echo "================================================================"

echo "--- [1/7] Nodes & Resource Pressure ---"
kubectl get nodes -o custom-columns='NAME:.metadata.name,STATUS:.status.conditions[?(@.type=="Ready")].status,POOL:.metadata.labels.cloud\.google\.com/gke-nodepool,ZONE:.metadata.labels.topology\.kubernetes\.io/zone,CPU:.status.allocatable.cpu,MEM:.status.allocatable.memory,OS:.status.nodeInfo.osImage' || true
kubectl top nodes 2>/dev/null || echo "  (metrics-server unavailable; skipping top nodes)"

if [[ "${ALL_MODE}" -eq 1 ]]; then
  echo "--- [2/7] Non-Running / High-Restart Pods (All Namespaces) ---"
  kubectl get pods -A --no-headers | awk '$4 != "Running" && $4 != "Completed" || $5 ~ /^[1-9]/ {print}' || true
  echo "--- [3/7] Recent Warning Events (All Namespaces) ---"
  kubectl get events -A --field-selector type=Warning --sort-by='.lastTimestamp' 2>/dev/null | tail -n 25 || true
  echo "--- [4/7] Services Without Ready Endpoints / EndpointSlices ---"
  kubectl get endpointslices -A -o custom-columns='NS:.metadata.namespace,SVC:.metadata.labels.kubernetes\.io/service-name,ADDRS:.endpoints[*].addresses[*]' 2>/dev/null | awk 'NR==1 || $3 == "<none>" || $3 == "" {print}' || true
  echo "--- [5/7] PVCs (All Namespaces) ---"
  kubectl get pvc -A || true
  echo "--- [6/7] ResourceQuotas (All Namespaces) ---"
  kubectl get resourcequota -A || true
  echo "--- [7/7] Top Pods (All Namespaces) ---"
  kubectl top pods -A --sort-by=memory 2>/dev/null | head -n 20 || echo "  (metrics-server unavailable)"
  exit 0
fi

if ! kubectl get ns "${NS}" >/dev/null 2>&1; then
  echo "[WARN] Namespace '${NS}' does not exist in current cluster." >&2
  exit 0
fi

echo "--- [2/7] Pods & Restarts (${NS}) ---"
kubectl -n "${NS}" get pods -o wide || true
kubectl -n "${NS}" get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}:ready={.ready},restarts={.restartCount},waiting={.state.waiting.reason},term={.state.terminated.reason} {end}{"\n"}{end}' 2>/dev/null || true

echo "--- [3/7] Container Probes (${NS}) ---"
kubectl -n "${NS}" get pods -o custom-columns='POD:.metadata.name,CONTAINERS:.spec.containers[*].name,LIVENESS:.spec.containers[*].livenessProbe.httpGet.path,READINESS:.spec.containers[*].readinessProbe.httpGet.path,STARTUP:.spec.containers[*].startupProbe.httpGet.path' || true

echo "--- [4/7] Services, Endpoints & EndpointSlices (${NS}) ---"
kubectl -n "${NS}" get svc -o wide || true
kubectl -n "${NS}" get endpoints || true
kubectl -n "${NS}" get endpointslices 2>/dev/null || true

echo "--- [5/7] PVCs & Storage (${NS}) ---"
kubectl -n "${NS}" get pvc 2>/dev/null || echo "  (none)"

echo "--- [6/7] ResourceQuota & LimitRange (${NS}) ---"
kubectl -n "${NS}" get resourcequota,limitrange 2>/dev/null || echo "  (none)"

echo "--- [7/7] Recent Events & Top Pods (${NS}) ---"
kubectl -n "${NS}" get events --sort-by='.lastTimestamp' 2>/dev/null | tail -n 25 || true
kubectl -n "${NS}" top pods 2>/dev/null || echo "  (metrics-server unavailable; skipping top pods)"
