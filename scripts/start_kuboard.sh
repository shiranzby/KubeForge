#!/usr/bin/env bash
set -euo pipefail

# Start Kuboard v3 on k8s-mgr securely bound to localhost (access via SSH tunnel -L 10088:127.0.0.1:10088).
# Domestic China mirror fallback: swr.cn-east-2.myhuaweicloud.com/kuboard/kuboard:v3
IMAGE="${KUBOARD_IMAGE:-eipwork/kuboard:v3}"
FALLBACK_IMAGE="swr.cn-east-2.myhuaweicloud.com/kuboard/kuboard:v3"
CONTAINER_NAME="kuboard"
VOLUME_NAME="kuboard_data"

INTERNAL_IP="$(hostname -I | awk '{print $1}')"
if [ -z "${INTERNAL_IP}" ]; then
  echo "ERROR: could not detect internal VPC IP" >&2
  exit 1
fi

echo "=== 1. Ensure Docker volume ${VOLUME_NAME} exists ==="
sudo docker volume create "${VOLUME_NAME}" >/dev/null

echo "=== 2. Pull Kuboard v3 image (${IMAGE}) ==="
if ! sudo docker pull "${IMAGE}"; then
  echo "Primary image failed, trying fallback ${FALLBACK_IMAGE}..."
  IMAGE="${FALLBACK_IMAGE}"
  sudo docker pull "${IMAGE}"
fi

echo "=== 3. Recreate ${CONTAINER_NAME} container ==="
sudo docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true

# Bind Web UI strictly to 127.0.0.1:10088 (avoid port 10080 which Chrome blocks with ERR_UNSAFE_PORT!).
# Bind Agent Server port 10081 strictly to internal VPC IP.
sudo docker run -d \
  --restart=unless-stopped \
  --name="${CONTAINER_NAME}" \
  -p 127.0.0.1:10088:80/tcp \
  -p "${INTERNAL_IP}:10081:10081/tcp" \
  -e KUBOARD_ENDPOINT="http://127.0.0.1:10088" \
  -e KUBOARD_AGENT_SERVER_TCP_PORT="10081" \
  -v "${VOLUME_NAME}:/data" \
  "${IMAGE}"

echo "=== 4. Wait for Kuboard v3 HTTP readiness ==="
for i in $(seq 1 30); do
  if curl -fsS -o /dev/null "http://127.0.0.1:10088/"; then
    echo "Kuboard v3 is UP! (attempt ${i})"
    break
  fi
  sleep 2
done

sudo docker ps --filter "name=^/${CONTAINER_NAME}$"
echo ""
echo "Access via SSH tunnel:"
echo "  ssh -i <key> -L 10088:127.0.0.1:10088 <VM_USER>@<MGR_PUBLIC_IP>"
echo "  Browser URL: http://127.0.0.1:10088"
echo "  Default login: admin / Kuboard123 (change password immediately after first login!)"
