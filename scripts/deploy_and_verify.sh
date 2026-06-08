#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
REGION="${GCP_REGION:-us-central1}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"

cd "${REPO_ROOT}"
mkdir -p "${REPO_ROOT}/evidence"

echo "=== 0. Connect to GKE ==="
gcloud container clusters get-credentials "${CLUSTER}" --zone "${ZONE}" --project "${PROJECT}"
kubectl get nodes -o wide | tee evidence/01-nodes.txt
kubectl top nodes | tee evidence/02-top-nodes.txt || true

echo "=== 1. V1 Nginx Rollback & Ingress Verification ==="
kubectl apply -f deploy/base/v1-nginx.yaml
kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=180s
kubectl -n kubeforge get all,ingress -o wide | tee evidence/03-v1-deploy.txt

INGRESS_IP=$(kubectl -n kubeforge get ingress kubeforge-ingress -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
echo "INGRESS_IP=${INGRESS_IP}"
# Verify v1.0.1 via Ingress if currently on v1.0.1, or set v1.0.1 -> verify -> undo -> verify v1.0.0
REG="${REGION}-docker.pkg.dev/${PROJECT}/kube-forge"
kubectl -n kubeforge set image deployment/kubeforge-web web="${REG}/kubeforge-nginx:v1.0.1"
kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=180s
sleep 5
curl -fsS --retry 5 --retry-delay 3 --max-time 10 "http://${INGRESS_IP}/" | tee evidence/05-v1-update.txt || true

kubectl -n kubeforge rollout undo deployment/kubeforge-web
kubectl -n kubeforge rollout status deployment/kubeforge-web --timeout=180s
kubectl -n kubeforge rollout history deployment/kubeforge-web | tee evidence/06-v1-rollback.txt
sleep 10
curl -fsS --retry 8 --retry-delay 3 --max-time 10 "http://${INGRESS_IP}/" | tee evidence/06b-v1-rollback-http.txt || true

echo "=== 2. Three Core Fault Drills ==="
kubectl apply -f deploy/base/v1-faults.yaml
for i in $(seq 1 12); do
  OOM_REASON=$(kubectl -n kubeforge get pod fault-oom-pod -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}' 2>/dev/null || true)
  BAD_STATUS=$(kubectl -n kubeforge get pods -l app=fault-bad-image -o jsonpath='{.items[0].status.containerStatuses[0].state.waiting.reason}' 2>/dev/null || true)
  echo "Poll $i: OOM=${OOM_REASON} BAD=${BAD_STATUS}"
  if [ -n "$OOM_REASON" ] && { [ "$BAD_STATUS" = "ImagePullBackOff" ] || [ "$BAD_STATUS" = "ErrImagePull" ]; }; then
    break
  fi
  sleep 5
done
kubectl -n kubeforge get pods,svc | tee evidence/07-faults-status.txt
BAD_POD=$(kubectl -n kubeforge get pods -l app=fault-bad-image -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)
if [ -n "$BAD_POD" ]; then
  kubectl -n kubeforge describe pod "$BAD_POD" | tail -n 25 | tee evidence/08-fault-imagepull.txt || true
fi
kubectl -n kubeforge get pod fault-oom-pod -o jsonpath='{.status.containerStatuses[0]}' | jq . | tee evidence/09-fault-oom.txt || true
kubectl -n kubeforge describe svc fault-broken-svc | tee evidence/10-fault-svc.txt
kubectl -n kubeforge get endpointslices -l kubernetes.io/service-name=fault-broken-svc | tee -a evidence/10-fault-svc.txt
kubectl delete -f deploy/base/v1-faults.yaml --ignore-not-found

echo "=== 3. Install Prometheus + Grafana + Alertmanager ==="
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null 2>&1 || true
helm repo add grafana https://grafana.github.io/helm-charts >/dev/null 2>&1 || true
helm repo update >/dev/null
helm upgrade --install kube-prom-stack prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f monitoring/prom-stack-values.yaml --wait --timeout 8m
kubectl apply -f monitoring/prometheus-rules.yaml
kubectl -n monitoring get pods,prometheusrules | tee evidence/11-monitoring.txt

echo "=== 4. Install Loki + Alloy ==="
helm upgrade --install loki grafana/loki -n logging --create-namespace -f logging/loki-values.yaml --wait --timeout 5m
helm upgrade --install alloy grafana/alloy -n logging -f logging/alloy-values.yaml --wait --timeout 5m
kubectl -n logging get pods | tee evidence/12-logging.txt

echo "=== 5. Install Argo CD ==="
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --server-side --force-conflicts -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
kubectl -n argocd get pods | tee evidence/13-argocd.txt

echo "=== 6. Deploy V2 Go Microservice (Helm + HPA + PDB + NetworkPolicy + Gateway API) ==="
kubectl -n kubeforge delete ingress kubeforge-ingress --ignore-not-found
helm upgrade --install kubeforge-go deploy/helm/kube-forge -n kubeforge --set env.enableDebugFault=true --wait --timeout 5m
kubectl apply -f deploy/gateway/gateway-api.yaml
sleep 15
kubectl -n kubeforge get all,hpa,pdb,networkpolicy,ingress,gateway,httproute | tee evidence/14-v2-resources.txt

# Verify Go endpoints via port-forward
PF_PID=""
LOKI_PID=""
cleanup_pf() { kill "${PF_PID:-}" "${LOKI_PID:-}" 2>/dev/null || true; }
trap cleanup_pf EXIT
kubectl -n kubeforge port-forward svc/kubeforge-go 18080:80 >/tmp/pf-v2.log 2>&1 &
PF_PID=$!
sleep 3
{
  curl -fsS http://127.0.0.1:18080/
  echo "---"
  curl -fsS http://127.0.0.1:18080/api/items
  echo "---"
  curl -fsS http://127.0.0.1:18080/metrics | head -n 25
} | tee evidence/15-v2-http-metrics.txt

# Inject controlled 5xx fault and inspect JSON logs
{
  curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":80}'
  echo ""
  for i in 1 2 3 4 5; do
    curl -s -o /dev/null -w "code=%{http_code}\n" http://127.0.0.1:18080/api/items
  done
  curl -fsS -X POST http://127.0.0.1:18080/debug/fault -d '{"error_pct":0}'
  echo ""
} | tee evidence/16-v2-fault-log.txt

kill $PF_PID 2>/dev/null || true
sleep 8
kubectl -n kubeforge logs -l app=kubeforge-go --tail=20 | tee evidence/17-v2-json-logs.txt

# Verify Loki received logs
kubectl -n logging port-forward svc/loki 13100:3100 >/tmp/pf-loki.log 2>&1 &
LOKI_PID=$!
sleep 3
curl -fsS -G "http://127.0.0.1:13100/loki/api/v1/query_range" --data-urlencode 'query={namespace="kubeforge"}' --data-urlencode 'limit=5' | jq '.status, (.data.result | length)' | tee evidence/18-loki-query.txt || true
kill $LOKI_PID 2>/dev/null || true

echo "=== ALL DEPLOY & VERIFY STEPS COMPLETED ==="
