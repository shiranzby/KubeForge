#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
REGION="${GCP_REGION:-us-central1}"
ACTION="${1:-list}"
PROFILE="${2:-all}"

# Verified Helm chart versions (override via env vars when upgrading)
ROOK_CHART_VER="${ROOK_CHART_VER:-v1.15.6}"
HARBOR_CHART_VER="${HARBOR_CHART_VER:-1.16.1}"
CERTMGR_CHART_VER="${CERTMGR_CHART_VER:-v1.16.2}"
RANCHER_CHART_VER="${RANCHER_CHART_VER:-2.9.3}"
INGRESS_NGINX_CHART_VER="${INGRESS_NGINX_CHART_VER:-4.11.3}"

usage() {
  cat <<'EOF'
Usage:
  bash scripts/lab_profile.sh list
  bash scripts/lab_profile.sh up <profile>
  bash scripts/lab_profile.sh down <profile>

Profiles (toggle independently to stay within standard 4C/16G or fullstack 8C/32G!):
  cni         - ~0.1 GiB | CNI inspector (Vol 13: Flannel/Calico vs GKE, supports kind minimal mode)
  storage     - ~3.0 GiB | Rook-Ceph Operator + RBD/CephFS/RGW (Vol 14, UBUNTU_CONTAINERD + 3x20G raw OSD disks)
  middleware  - ~2.5 GiB | RabbitMQ 3-node cluster + ZooKeeper + Kafka 3-broker (Vol 15)
  operator    - ~0.1 GiB | Custom ServiceHealthCheck CRD + Go Operator (Vol 16)
  harbor      - ~1.8 GiB | Harbor Registry + Trivy Helm release (Vol 17)
  rancher     - ~1.8 GiB | cert-manager + Rancher v2.9 Helm release (Vol 17)
  tekton      - ~1.2 GiB | Tekton Pipelines + Dashboard + demo PipelineRun (Vol 18)
  traffic     - ~1.8 GiB | NGINX Ingress Canary + Istio Service Mesh + Kiali (Vol 19, +1 LB IP)
  efk         - ~3.2 GiB | Elasticsearch + Kibana + Filebeat -> Kafka -> Logstash (Vol 20, requires 'middleware' Kafka!)
  tracing     - ~3.6 GiB | Apache SkyWalking OAP/UI + Pinpoint APM (Vol 21; HBase memory intensive)
  llm         - ~2.0 GiB | Ollama (qwen2.5:0.5b) + Open WebUI AIOps lab (Vol 22)

Recommended Cluster Tiers (scripts/up_gke.sh — 1 managed Master + 1 external k8s-mgr + 2 Workers):
  --mode=standard   : 2 x e2-standard-2 Spot (4C / 16G, ~11.8 GiB allocatable, UBUNTU_CONTAINERD) -> Core + 1-2 labs
  --mode=fullstack  : 2 x n2-standard-4 Spot (8C / 32G, ~26.45 GiB allocatable, UBUNTU_CONTAINERD) -> All 7 layers (~17.4G live working set)
EOF
}

# Compute FREE memory = sum(node.status.allocatable.memory) - sum(non-terminated pod container requests)
check_mem_budget() {
  local need_gib="$1"
  local label="$2"
  if ! command -v kubectl >/dev/null 2>&1; then
    return 0
  fi
  local alloc_raw req_raw
  alloc_raw="$(kubectl get nodes -o jsonpath='{range .items[*]}{.status.allocatable.memory}{"\n"}{end}' 2>/dev/null || true)"
  if [[ -z "${alloc_raw}" ]]; then
    return 0
  fi
  req_raw="$(kubectl get pods -A --field-selector=status.phase!=Succeeded,status.phase!=Failed -o go-template='{{range .items}}{{$c := 0}}{{range .spec.containers}}{{if .resources.requests.memory}}{{.resources.requests.memory}}{{"\n"}}{{end}}{{end}}{{end}}' 2>/dev/null || true)"

  local stats alloc_gib req_gib free_gib
  stats="$(ALLOC_RAW="${alloc_raw}" REQ_RAW="${req_raw}" awk '
    function to_mib(val,    num) {
      if (val == "") return 0
      if (val ~ /Ki$/) { sub(/Ki$/, "", val); return val / 1024 }
      if (val ~ /Mi$/) { sub(/Mi$/, "", val); return val + 0 }
      if (val ~ /Gi$/) { sub(/Gi$/, "", val); return val * 1024 }
      if (val ~ /Ti$/) { sub(/Ti$/, "", val); return val * 1024 * 1024 }
      if (val ~ /K$/)  { sub(/K$/, "", val);  return val / 1000 }
      if (val ~ /M$/)  { sub(/M$/, "", val);  return val * 1000 / 1024 }
      if (val ~ /G$/)  { sub(/G$/, "", val);  return val * 1000 * 1000 / 1024 }
      num = val + 0
      return num / (1024 * 1024)
    }
    BEGIN {
      n = split(ENVIRON["ALLOC_RAW"], a, "\n")
      for (i = 1; i <= n; i++) alloc += to_mib(a[i])
      m = split(ENVIRON["REQ_RAW"], r, "\n")
      for (j = 1; j <= m; j++) req += to_mib(r[j])
      printf "%.1f %.1f %.1f\n", alloc/1024, req/1024, (alloc - req)/1024
    }
  ')"
  read -r alloc_gib req_gib free_gib <<< "${stats}"
  echo "[Pre-flight] Allocatable: ${alloc_gib} GiB | Requested: ${req_gib} GiB | Free: ${free_gib} GiB | Profile '${label}' needs ~${need_gib} GiB"
  if awk -v f="${free_gib}" -v n="${need_gib}" 'BEGIN { exit !(f < n + 0.5) }'; then
    echo "[WARN] Free schedulable RAM (${free_gib} GiB) is below '${label}' estimate (~${need_gib} GiB + 0.5 GiB headroom)." >&2
    echo "       Consider running 'bash scripts/lab_profile.sh down <other>' or scaling to --mode=fullstack (8C/32G)." >&2
  fi
}

case "${ACTION}" in
  list)
    usage
    ;;
  up)
    case "${PROFILE}" in
      cni)
        check_mem_budget 0.1 cni
        bash "${ROOT_DIR}/labs/01-cni/install-flannel-vs-calico.sh" inspect
        ;;
      storage)
        check_mem_budget 3.0 storage
        bash "${ROOT_DIR}/labs/02-rook-ceph/attach_gke_osd_disks.sh"
        helm repo add rook-release https://charts.rook.io/release --force-update
        helm upgrade --install rook-ceph rook-release/rook-ceph -n rook-ceph --create-namespace --version "${ROOK_CHART_VER}" \
          --set csi.enableRbdDriver=true --set csi.enableCephfsDriver=true --wait
        kubectl apply -f "${ROOT_DIR}/labs/02-rook-ceph/cluster-gke-ubuntu.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/02-rook-ceph/storageclass-rbd.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/02-rook-ceph/storageclass-cephfs.yaml"
        ;;
      middleware)
        check_mem_budget 2.5 middleware
        kubectl apply -f "${ROOT_DIR}/labs/03-middleware/rabbitmq-statefulset.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/03-middleware/zookeeper-kafka-statefulset.yaml"
        ;;
      operator)
        check_mem_budget 0.1 operator
        kubectl apply -f "${ROOT_DIR}/operator/crd-servicehealthcheck.yaml"
        kubectl apply -f "${ROOT_DIR}/operator/deploy-operator.yaml"
        kubectl apply -f "${ROOT_DIR}/operator/sample-shc.yaml"
        ;;
      harbor)
        check_mem_budget 1.8 harbor
        helm repo add harbor https://helm.goharbor.io --force-update
        helm upgrade --install harbor harbor/harbor -n harbor --create-namespace --version "${HARBOR_CHART_VER}" -f "${ROOT_DIR}/labs/04-harbor-rancher/harbor-values.yaml" --timeout 10m
        ;;
      rancher)
        check_mem_budget 1.8 rancher
        echo "[NOTE] Rancher v2.9 (${RANCHER_CHART_VER}) official support matrix covers K8s 1.27-1.31; importing GKE 1.36 is for lab governance demo only (use Rancher v2.10+/v2.11+ in production)."
        helm repo add jetstack https://charts.jetstack.io --force-update
        helm repo add rancher-latest https://releases.rancher.com/server-charts/latest --force-update
        helm upgrade --install cert-manager jetstack/cert-manager -n cert-manager --create-namespace --version "${CERTMGR_CHART_VER}" --set crds.enabled=true --wait
        helm upgrade --install rancher rancher-latest/rancher -n cattle-system --create-namespace --version "${RANCHER_CHART_VER}" -f "${ROOT_DIR}/labs/04-harbor-rancher/rancher-values.yaml" --timeout 10m
        ;;
      tekton)
        check_mem_budget 1.2 tekton
        kubectl apply -f https://storage.googleapis.com/tekton-releases/pipeline/latest/release.yaml
        kubectl apply -f https://storage.googleapis.com/tekton-releases/dashboard/latest/release.yaml
        kubectl -n tekton-pipelines rollout status deploy/tekton-pipelines-controller --timeout=180s
        kubectl -n tekton-pipelines rollout status deploy/tekton-pipelines-webhook --timeout=180s
        kubectl apply -f "${ROOT_DIR}/labs/05-tekton/tekton-pipeline.yaml"
        ;;
      traffic)
        check_mem_budget 1.8 traffic
        # Pre-flight check: regional external IPv4 quota (e.g. free trial IN_USE_ADDRESSES limit=4)
        if command -v gcloud >/dev/null 2>&1; then
          QUOTA_LINE="$(gcloud compute regions describe "${REGION}" --project="${PROJECT}" --format='value(quotas[metric=IN_USE_ADDRESSES].usage,quotas[metric=IN_USE_ADDRESSES].limit)' 2>/dev/null || true)"
          if [[ -n "${QUOTA_LINE}" ]]; then
            echo "[Pre-flight] Regional IN_USE_ADDRESSES quota (${REGION}): ${QUOTA_LINE}"
            read -r ip_used ip_limit <<< "${QUOTA_LINE}"
            if [[ -n "${ip_used:-}" && -n "${ip_limit:-}" ]] && awk -v u="${ip_used}" -v l="${ip_limit}" 'BEGIN { exit !(u >= l) }'; then
              echo "[WARN] Regional IP quota appears exhausted (${ip_used}/${ip_limit}). Release an unused LB/VM IP before provisioning ingress-nginx LoadBalancer!" >&2
            fi
          fi
        fi
        # Ensure canary backend service exists for nginx-ingress-canary.yaml
        if command -v kubectl >/dev/null 2>&1 && ! kubectl -n kubeforge get svc kubeforge-go-canary >/dev/null 2>&1; then
          if [[ -f "${ROOT_DIR}/deploy/gateway/02-httproute-canary.yaml" ]]; then
            echo "[INFO] kubeforge-go-canary not found; applying deploy/gateway/02-httproute-canary.yaml..."
            kubectl apply -f "${ROOT_DIR}/deploy/gateway/02-httproute-canary.yaml"
          else
            echo "[WARN] Service 'kubeforge-go-canary' missing in namespace 'kubeforge'; Canary Ingress backend will return 503 until created." >&2
          fi
        fi
        echo "[NOTE] Community kubernetes/ingress-nginx retired March 2026; retained here for legacy comparison. Prefer Gateway API (HTTPRoute) or Istio for greenfield production."
        helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx --force-update
        helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx -n ingress-nginx --create-namespace --version "${INGRESS_NGINX_CHART_VER}" --set controller.service.type=LoadBalancer --wait
        kubectl apply -f "${ROOT_DIR}/labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/06-traffic-istio-nginx/nginx-ingress-canary.yaml"
        echo "To enable Istio + Kiali, install istioctl profile=demo (use ClusterIP gateway to save IP quota!) and apply labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml"
        ;;
      efk)
        check_mem_budget 3.2 efk
        if command -v kubectl >/dev/null 2>&1 && ! kubectl -n middleware get svc kafka >/dev/null 2>&1; then
          echo "[WARN] Kafka Service 'kafka.middleware.svc.cluster.local:9092' not found!" >&2
          echo "       Logstash/Filebeat buffer pipeline depends on middleware Kafka. Run 'bash scripts/lab_profile.sh up middleware' first." >&2
        fi
        kubectl apply -f "${ROOT_DIR}/labs/07-efk-elfk/elasticsearch-kibana.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/07-efk-elfk/filebeat-daemonset.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/07-efk-elfk/logstash-pipeline.yaml"
        ;;
      tracing)
        check_mem_budget 3.6 tracing
        kubectl apply -f "${ROOT_DIR}/labs/08-tracing-skywalking-pinpoint/skywalking.yaml"
        kubectl apply -f "${ROOT_DIR}/labs/08-tracing-skywalking-pinpoint/pinpoint.yaml"
        ;;
      llm)
        check_mem_budget 2.0 llm
        kubectl apply -f "${ROOT_DIR}/labs/09-llm-aiops/ollama-deployment.yaml"
        kubectl -n ai-llm rollout status deploy/ollama --timeout=240s
        kubectl -n ai-llm exec deploy/ollama -- ollama pull qwen2.5:0.5b
        ;;
      *)
        usage
        exit 1
        ;;
    esac
    ;;
  down)
    case "${PROFILE}" in
      storage)
        kubectl delete -f "${ROOT_DIR}/labs/02-rook-ceph/demo-rwx-pods.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/labs/02-rook-ceph/object-store-rgw.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/labs/02-rook-ceph/storageclass-cephfs.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/labs/02-rook-ceph/storageclass-rbd.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/labs/02-rook-ceph/cluster-gke-ubuntu.yaml" --ignore-not-found || true
        helm uninstall rook-ceph -n rook-ceph || true
        kubectl delete ns rook-ceph --ignore-not-found || true
        bash "${ROOT_DIR}/labs/02-rook-ceph/detach_gke_osd_disks.sh"
        ;;
      middleware)
        kubectl delete ns middleware --ignore-not-found || true
        ;;
      operator)
        kubectl delete -f "${ROOT_DIR}/operator/sample-shc.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/operator/deploy-operator.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/operator/crd-servicehealthcheck.yaml" --ignore-not-found || true
        ;;
      harbor)
        helm uninstall harbor -n harbor || true
        kubectl delete ns harbor --ignore-not-found || true
        ;;
      rancher)
        helm uninstall rancher -n cattle-system || true
        kubectl delete ns cattle-system --ignore-not-found || true
        helm uninstall cert-manager -n cert-manager || true
        kubectl delete ns cert-manager --ignore-not-found || true
        ;;
      cni)
        echo "GKE VPC-Native CNI & Calico are cluster-managed; nothing to uninstall."
        ;;
      tekton)
        kubectl delete -f "${ROOT_DIR}/labs/05-tekton/tekton-pipeline.yaml" --ignore-not-found || true
        # volumeClaimTemplate generates dynamic PVC names like <run>-shared-ws-<hash>; clean any orphaned matches
        kubectl get pvc -A --no-headers 2>/dev/null | awk '/shared-ws/ {print $1, $2}' | while read -r pns pname; do
          kubectl -n "${pns}" delete pvc "${pname}" --ignore-not-found || true
        done
        kubectl delete pvc --all -n tekton-pipelines --ignore-not-found || true
        echo "NOTE: Confirm no orphaned 'shared-ws' PVC remains: kubectl get pvc -A | grep shared-ws"
        kubectl delete ns tekton-pipelines tekton-pipelines-resolvers --ignore-not-found || true
        ;;
      traffic)
        kubectl delete -f "${ROOT_DIR}/labs/06-traffic-istio-nginx/nginx-ingress-canary.yaml" --ignore-not-found || true
        kubectl delete -f "${ROOT_DIR}/labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml" --ignore-not-found || true
        kubectl delete ns kubeforge-mesh --ignore-not-found || true
        # Delete istio-ingressgateway Service first to release any cloud LoadBalancer forwarding rule cleanly
        kubectl -n istio-system delete svc istio-ingressgateway --ignore-not-found || true
        kubectl delete ns istio-system --ignore-not-found || true
        helm uninstall ingress-nginx -n ingress-nginx || true
        kubectl delete ns ingress-nginx --ignore-not-found || true
        ;;
      efk)
        kubectl delete ns logging-efk --ignore-not-found || true
        ;;
      tracing)
        kubectl delete ns tracing --ignore-not-found || true
        ;;
      llm)
        kubectl -n ai-llm delete pvc --all --ignore-not-found || true
        kubectl delete ns ai-llm --ignore-not-found || true
        ;;
      *)
        usage
        exit 1
        ;;
    esac
    ;;
  *)
    usage
    exit 1
    ;;
esac
