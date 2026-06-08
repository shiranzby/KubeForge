#!/usr/bin/env bash
set -euo pipefail

# Sets up a self-contained in-cluster GitOps demo so Argo CD tracks deploy/helm/kube-forge
# without requiring an external GitHub PAT.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
WORKDIR="/tmp/kube-forge-gitops-push"

echo "=== 1. Deploy lightweight git-server in namespace argocd ==="
kubectl apply -f "${REPO_ROOT}/deploy/argocd-git/incluster-git-server.yaml"
kubectl -n argocd rollout status deployment/git-server --timeout=120s

echo "=== 2. Port-forward git-server to 127.0.0.1:19418 ==="
kubectl -n argocd port-forward svc/git-server 19418:9418 >/tmp/pf-gitserver.log 2>&1 &
PF_PID=$!
trap 'kill "${PF_PID}" 2>/dev/null || true' EXIT
sleep 3

echo "=== 3. Push deploy/helm/kube-forge to git://127.0.0.1:19418/kube-forge-lab.git ==="
rm -rf "${WORKDIR}"
mkdir -p "${WORKDIR}/deploy/helm"
cp -r "${REPO_ROOT}/deploy/helm/kube-forge" "${WORKDIR}/deploy/helm/kube-forge"

cd "${WORKDIR}"
git init -b main
git config user.name "kubeforge-bot"
git config user.email "kubeforge-bot@local.lab"
git add .
git commit -m "feat: initial KubeForge 3-tier Helm chart v2.2.0"
git remote add origin "git://127.0.0.1:19418/kube-forge-lab.git"
git push -f -u origin main

kill "${PF_PID}" 2>/dev/null || true
trap - EXIT

echo "=== 4. Create Argo CD Application pointing to in-cluster git-server ==="
cat <<'EOF' | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: kubeforge-go
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: default
  source:
    repoURL: git://git-server.argocd.svc.cluster.local:9418/kube-forge-lab.git
    targetRevision: main
    path: deploy/helm/kube-forge
    helm:
      valueFiles:
        - values.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: kubeforge
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
EOF

echo "=== 5. Wait for Argo CD sync ==="
for i in $(seq 1 30); do
  STATUS="$(kubectl -n argocd get application kubeforge-go -o jsonpath='{.status.sync.status}/{.status.health.status}' 2>/dev/null || true)"
  echo "  [${i}] kubeforge-go: ${STATUS}"
  if [ "${STATUS}" = "Synced/Healthy" ]; then
    echo "Argo CD Application kubeforge-go is Synced/Healthy!"
    break
  fi
  sleep 5
done

kubectl -n kubeforge get deploy,sts,svc,hpa,pdb,networkpolicy,servicemonitor
