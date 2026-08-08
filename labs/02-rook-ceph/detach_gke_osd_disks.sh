#!/usr/bin/env bash
set -euo pipefail

PROJECT="${GCP_PROJECT:-k8s-learn-shy}"
ZONE="${GCP_ZONE:-us-central1-a}"

for i in 1 2 3; do
  DISK="rook-osd-${i}"
  if gcloud compute disks describe "${DISK}" --zone="${ZONE}" --project="${PROJECT}" >/dev/null 2>&1; then
    USERS="$(gcloud compute disks describe "${DISK}" --zone="${ZONE}" --project="${PROJECT}" --format='value(users)')"
    if [[ -n "${USERS}" ]]; then
      INST="$(basename "${USERS%%;*}")"
      echo "Detaching ${DISK} from ${INST}..."
      gcloud compute instances detach-disk "${INST}" --disk="${DISK}" --zone="${ZONE}" --project="${PROJECT}" || true
    fi
    echo "Deleting ${DISK}..."
    gcloud compute disks delete "${DISK}" --zone="${ZONE}" --project="${PROJECT}" --quiet || true
  fi
done
echo "All rook-osd-* disks cleaned!"
