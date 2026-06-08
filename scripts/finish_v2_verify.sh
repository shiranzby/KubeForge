#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"
mkdir -p "${REPO_ROOT}/evidence"

echo "=== 4. Install Loki (with GKE standard-rwo PVC) + Alloy ==="
helm upgrade --install loki grafana/loki -n logging --create-namespace -f logging/loki-values.yaml --wait --timeout 6m
helm upgrade --install alloy grafana/alloy -n logging -f logging/alloy-values.yaml --wait --timeout 5m
kubectl -n logging get pods,pvc | tee evidence/12-logging.txt

echo "=== 5. Install Argo CD (Server-Side Apply for CRD size limit) ==="
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply --server-side --force-conflicts -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
kubectl -n argocd get pods | tee evidence/13-argocd.txt

echo "=== 6. Deploy V2 Go Microservice (Helm + HPA + PDB + NetworkPolicy + Gateway API) ==="
kubectl -n kubeforge delete ingress kubeforge-ingress --ignore-not-found
helm upgrade --install kubeforge-go deploy/helm/kube-forge -n kubeforge --set env.enableDebugFault=true --wait --timeout 5m
kubectl apply -f deploy/gateway/gateway-api.yaml
sleep 15
kubectl -n kubeforge get all,hpa,pdb,networkpolicy,gateway,httproute | tee evidence/14-v2-resources.txt

PF_PID=""
LOKI_PID=""
PROM_PID=""
cleanup_pf() { kill "${PF_PID:-}" "${LOKI_PID:-}" "${PROM_PID:-}" 2>/dev/null || true; }
trap cleanup_pf EXIT
# Verify Go endpoints via port-forward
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
sleep 4
curl -fsS -G "http://127.0.0.1:13100/loki/api/v1/query_range" --data-urlencode 'query={namespace="kubeforge"}' --data-urlencode 'limit=5' | jq '.status, (.data.result | length)' | tee evidence/18-loki-query.txt || true
kill $LOKI_PID 2>/dev/null || true

# Verify Prometheus rules & targets
kubectl -n monitoring port-forward svc/kube-prom-stack-kube-prome-prometheus 19090:9090 >/tmp/pf-prom.log 2>&1 &
PROM_PID=$!
sleep 4
curl -fsS "http://127.0.0.1:19090/api/v1/rules" | jq '.data.groups[] | select(.name=="kubeforge.rules") | {name, rules: [.rules[] | {name, state, health}]}' | tee evidence/19-prom-rules.txt || true
kill $PROM_PID 2>/dev/null || true

echo "=== FINISH V2 VERIFY COMPLETED ==="
