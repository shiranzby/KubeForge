#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_gc_proj="$(gcloud config get-value project 2>/dev/null | tr -d '\r' || true)"
[[ "${_gc_proj}" == "(unset)" ]] && _gc_proj=""
PROJECT="${GCP_PROJECT:-${_gc_proj:-k8s-learn-shy}}"
REGION="${GCP_REGION:-us-central1}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
REG="${REGION}-docker.pkg.dev/${PROJECT}/kube-forge"

# Verified CLI versions (override via env vars when upgrading)
HELM_VER="${HELM_VER:-v3.16.4}"
TRIVY_VER="${TRIVY_VER:-0.58.1}"
YQ_VER="${YQ_VER:-v4.44.6}"
KIND_VER="${KIND_VER:-v0.25.0}"
TF_VER="${TF_VER:-1.9.8}"
ARGOCD_VER="${ARGOCD_VER:-v2.13.3}"

echo "=== Bootstrap k8s-mgr (REPO_ROOT=${REPO_ROOT}, PROJECT=${PROJECT}, REGION=${REGION}) ==="

# 1. Base OS packages & Docker Engine (+ Compose plugin)
if ! command -v docker >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq ca-certificates curl gnupg jq unzip git docker.io docker-compose-plugin || \
    sudo apt-get install -y -qq ca-certificates curl gnupg jq unzip git docker.io
  sudo systemctl enable --now docker
fi
if id -nG "${USER}" 2>/dev/null | grep -vq '\bdocker\b'; then
  sudo usermod -aG docker "${USER}" || true
  echo "[INFO] Added ${USER} to docker group (re-login to use docker without sudo)."
fi

# 2. Install kubectl + gke-gcloud-auth-plugin + helm + trivy + yq + kind + terraform + argocd
if ! command -v kubectl >/dev/null 2>&1; then
  KVER="${KUBECTL_VER:-$(curl -fsSL https://dl.k8s.io/release/stable.txt)}"
  curl -fsSL "https://dl.k8s.io/release/${KVER}/bin/linux/amd64/kubectl" -o /tmp/kubectl
  sudo install -m 0755 /tmp/kubectl /usr/local/bin/kubectl
  rm -f /tmp/kubectl
fi

if ! command -v gke-gcloud-auth-plugin >/dev/null 2>&1; then
  sudo mkdir -p /usr/share/keyrings
  curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo gpg --dearmor --yes -o /usr/share/keyrings/cloud.google.gpg
  echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list >/dev/null
  sudo apt-get update -qq
  sudo apt-get install -y -qq google-cloud-cli-gke-gcloud-auth-plugin
fi

if ! command -v helm >/dev/null 2>&1; then
  curl -fsSL "https://get.helm.sh/helm-${HELM_VER}-linux-amd64.tar.gz" -o /tmp/helm.tgz
  tar -xzf /tmp/helm.tgz -C /tmp
  sudo install -m 0755 /tmp/linux-amd64/helm /usr/local/bin/helm
  rm -rf /tmp/helm.tgz /tmp/linux-amd64
fi

if ! command -v trivy >/dev/null 2>&1; then
  curl -fsSL "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VER}/trivy_${TRIVY_VER}_Linux-64bit.tar.gz" -o /tmp/trivy.tgz
  tar -xzf /tmp/trivy.tgz -C /tmp trivy
  sudo install -m 0755 /tmp/trivy /usr/local/bin/trivy
  rm -f /tmp/trivy.tgz /tmp/trivy
fi

if ! command -v yq >/dev/null 2>&1; then
  curl -fsSL "https://github.com/mikefarah/yq/releases/download/${YQ_VER}/yq_linux_amd64" -o /tmp/yq
  sudo install -m 0755 /tmp/yq /usr/local/bin/yq
  rm -f /tmp/yq
fi

if ! command -v kind >/dev/null 2>&1; then
  curl -fsSL "https://kind.sigs.k8s.io/dl/${KIND_VER}/kind-linux-amd64" -o /tmp/kind
  sudo install -m 0755 /tmp/kind /usr/local/bin/kind
  rm -f /tmp/kind
fi

if ! command -v terraform >/dev/null 2>&1; then
  curl -fsSL "https://releases.hashicorp.com/terraform/${TF_VER}/terraform_${TF_VER}_linux_amd64.zip" -o /tmp/terraform.zip
  unzip -qo /tmp/terraform.zip -d /tmp
  sudo install -m 0755 /tmp/terraform /usr/local/bin/terraform
  rm -f /tmp/terraform.zip /tmp/terraform
fi

if ! command -v argocd >/dev/null 2>&1; then
  curl -fsSL "https://github.com/argoproj/argo-cd/releases/download/${ARGOCD_VER}/argocd-linux-amd64" -o /tmp/argocd
  sudo install -m 0755 /tmp/argocd /usr/local/bin/argocd
  rm -f /tmp/argocd
fi

# 3. Configure Artifact Registry Docker auth
sudo gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet
gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet

# 4. Build, Scan & Push V1 Nginx (v1.0.0 / v1.0.1) & V2 Go App (v2.0.0 / v2.1.0 / v2.2.0)
cd "${REPO_ROOT}"
sudo docker build --build-arg APP_VERSION=v1.0.0 --build-arg GIT_SHA=init100 -t "${REG}/kubeforge-nginx:v1.0.0" app-v1-nginx/
sudo docker build --build-arg APP_VERSION=v1.0.1 --build-arg GIT_SHA=roll101 -t "${REG}/kubeforge-nginx:v1.0.1" app-v1-nginx/
sudo trivy image --exit-code 0 --severity HIGH,CRITICAL "${REG}/kubeforge-nginx:v1.0.0" || true
sudo docker push "${REG}/kubeforge-nginx:v1.0.0"
sudo docker push "${REG}/kubeforge-nginx:v1.0.1"

for spec in "v2.0.0:gitops200" "v2.1.0:canary210" "v2.2.0:mesh220"; do
  ver="${spec%%:*}"
  sha="${spec##*:}"
  sudo docker build --build-arg APP_VERSION="${ver}" --build-arg GIT_SHA="${sha}" -t "${REG}/kubeforge-go:${ver}" app-go/
  sudo trivy image --exit-code 0 --severity HIGH,CRITICAL "${REG}/kubeforge-go:${ver}" || true
  sudo docker push "${REG}/kubeforge-go:${ver}"
done

# 5. List Artifact Registry images
gcloud artifacts docker images list "${REG}" --include-tags --format="table(package,version,tags)"

# 6. Start Jenkins LTS (+ Kuboard v3 if deploy/mgr/docker-compose.yaml is present)
COMPOSE_FILE="${REPO_ROOT}/deploy/mgr/docker-compose.yaml"
if [[ -f "${COMPOSE_FILE}" ]] && sudo docker compose version >/dev/null 2>&1; then
  echo "=== Starting management stack via docker compose (${COMPOSE_FILE}) ==="
  sudo docker compose -f "${COMPOSE_FILE}" up -d
else
  # Fallback when Docker Compose plugin or deploy/mgr/docker-compose.yaml is unavailable
  if ! sudo docker ps -a --format '{{.Names}}' | grep -qx jenkins; then
    sudo docker run -d --name jenkins --restart unless-stopped -p 127.0.0.1:8080:8080 -p 127.0.0.1:50000:50000 \
      -v jenkins_home:/var/jenkins_home -v /var/run/docker.sock:/var/run/docker.sock \
      jenkins/jenkins:lts-jdk17
  fi
fi

# 7. Check GKE cluster status (gracefully skipped in Ch 04 before GKE is created in Ch 05)
if gcloud container clusters describe "${CLUSTER}" --zone "${ZONE}" --project "${PROJECT}" \
  --format="value(status,currentMasterVersion,currentNodeCount)" 2>/dev/null; then
  echo "GKE cluster '${CLUSTER}' is reachable."
else
  echo "[INFO] GKE cluster '${CLUSTER}' not found yet (expected during Ch 04 minimal phase). Create it in Ch 05 with: bash scripts/up_gke.sh --mode=standard"
fi
