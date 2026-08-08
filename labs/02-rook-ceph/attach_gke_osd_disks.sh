#!/usr/bin/env bash
set -euo pipefail

PROJECT="${GCP_PROJECT:-k8s-learn-shy}"
ZONE="${GCP_ZONE:-us-central1-a}"
CLUSTER="${GKE_CLUSTER:-k8s-learn-gke}"
DISK_SIZE="${ROOK_OSD_SIZE_GB:-20}"

echo "=== 1. Discover GKE worker nodes ==="
mapfile -t NODES < <(kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}')
echo "Nodes: ${NODES[*]}"

if [[ "${#NODES[@]}" -lt 2 ]]; then
  echo "Need at least 2 GKE worker nodes!"
  exit 1
fi

# Create & attach 3 raw unformatted disks: rook-osd-1 -> node0, rook-osd-2 -> node1, rook-osd-3 -> node0
TARGETS=("${NODES[0]}" "${NODES[1]}" "${NODES[0]}")
for i in 1 2 3; do
  DISK="rook-osd-${i}"
  NODE="${TARGETS[$((i-1))]}"
  if ! gcloud compute disks describe "${DISK}" --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
    echo "Creating raw disk ${DISK} (${DISK_SIZE}GB pd-standard)..."
    gcloud compute disks create "${DISK}" --size="${DISK_SIZE}GB" --type="pd-standard" --zone="${ZONE}" --project="${PROJECT}"
  fi
  USERS="$(gcloud compute disks describe "${DISK}" --zone="${ZONE}" --project="${PROJECT}" --format='value(users)')"
  if [[ -z "${USERS}" ]]; then
    echo "Attaching ${DISK} -> ${NODE} (device-name=${DISK})..."
    gcloud compute instances attach-disk "${NODE}" --disk="${DISK}" --device-name="${DISK}" --zone="${ZONE}" --project="${PROJECT}"
  else
    echo "${DISK} already attached: ${USERS}"
  fi
done
echo "Done! Raw disks visible inside nodes under /dev/disk/by-id/google-rook-osd-{1,2,3}"
