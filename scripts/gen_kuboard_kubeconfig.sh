#!/usr/bin/env bash
set -euo pipefail

# Generate static ServiceAccount Token + standalone kubeconfig for importing GKE into Kuboard v3.
# Never outputs raw tokens to git-tracked files; writes to /tmp/kuboard-gke.kubeconfig (chmod 600).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SA_MANIFEST="${REPO_ROOT}/deploy/kuboard/kuboard-sa.yaml"
OUT_KUBECONFIG="/tmp/kuboard-gke.kubeconfig"
OUT_VIEWER_KUBECONFIG="/tmp/kuboard-gke-viewer.kubeconfig"

echo "=== 1. Apply Kuboard RBAC ServiceAccounts & Token Secrets ==="
kubectl apply -f "${SA_MANIFEST}"

echo "=== 2. Wait for Token Controller to populate kuboard-admin-token & kuboard-viewer-token ==="
for i in $(seq 1 20); do
  TOK="$(kubectl -n kuboard get secret kuboard-admin-token -o jsonpath='{.data.token}' 2>/dev/null || true)"
  VTOK="$(kubectl -n kuboard get secret kuboard-viewer-token -o jsonpath='{.data.token}' 2>/dev/null || true)"
  if [ -n "${TOK}" ] && [ -n "${VTOK}" ]; then
    break
  fi
  sleep 2
done

APISERVER="$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')"
# Kuboard v3 frontend validator REQUIRES an explicit port (GKE omits :443 by default!)
if [[ "${APISERVER}" =~ ^https://[^:/]+$ ]]; then
  APISERVER="${APISERVER}:443"
fi
CA_CRT="$(kubectl -n kuboard get secret kuboard-admin-token -o jsonpath='{.data.ca\.crt}')"
ADMIN_TOKEN="$(kubectl -n kuboard get secret kuboard-admin-token -o jsonpath='{.data.token}' | base64 -d)"
VIEWER_TOKEN="$(kubectl -n kuboard get secret kuboard-viewer-token -o jsonpath='{.data.token}' | base64 -d)"

if [ -z "${APISERVER}" ] || [ -z "${CA_CRT}" ] || [ -z "${ADMIN_TOKEN}" ]; then
  echo "ERROR: failed to extract APISERVER / CA_CRT / ADMIN_TOKEN" >&2
  exit 1
fi

umask 077
cat > "${OUT_KUBECONFIG}" <<EOF
apiVersion: v1
kind: Config
clusters:
- name: k8s-learn-gke
  cluster:
    certificate-authority-data: ${CA_CRT}
    server: ${APISERVER}
contexts:
- name: kuboard-admin@k8s-learn-gke
  context:
    cluster: k8s-learn-gke
    user: kuboard-admin
current-context: kuboard-admin@k8s-learn-gke
users:
- name: kuboard-admin
  user:
    token: ${ADMIN_TOKEN}
EOF

cat > "${OUT_VIEWER_KUBECONFIG}" <<EOF
apiVersion: v1
kind: Config
clusters:
- name: k8s-learn-gke
  cluster:
    certificate-authority-data: ${CA_CRT}
    server: ${APISERVER}
contexts:
- name: kuboard-viewer@k8s-learn-gke
  context:
    cluster: k8s-learn-gke
    user: kuboard-viewer
current-context: kuboard-viewer@k8s-learn-gke
users:
- name: kuboard-viewer
  user:
    token: ${VIEWER_TOKEN}
EOF

echo "=== 3. Verify static kubeconfigs work without gke-gcloud-auth-plugin ==="
kubectl --kubeconfig="${OUT_KUBECONFIG}" auth can-i '*' '*' --all-namespaces >/dev/null && echo "Admin kubeconfig OK (*/* allowed)"
VIEWER_CAN_DEL="$(kubectl --kubeconfig="${OUT_VIEWER_KUBECONFIG}" auth can-i delete deployments -n kubeforge || true)"
VIEWER_CAN_GET="$(kubectl --kubeconfig="${OUT_VIEWER_KUBECONFIG}" auth can-i get pods -n kubeforge || true)"
echo "Viewer kubeconfig: get pods=${VIEWER_CAN_GET}, delete deployments=${VIEWER_CAN_DEL}"

echo ""
echo "Standalone kubeconfigs generated (mode 600, NOT in git):"
echo "  Admin : ${OUT_KUBECONFIG}"
echo "  Viewer: ${OUT_VIEWER_KUBECONFIG}"
echo "APISERVER: ${APISERVER}"
echo "Hint: In Kuboard v3 -> 添加集群 -> KubeConfig, paste contents of ${OUT_KUBECONFIG}"
echo "      (or use Token mode with APISERVER above + decoded kuboard-admin-token)."
