#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-inspect}"
case "${MODE}" in
  flannel)
    echo "=== Installing Flannel (VXLAN default, subnet 10.244.0.0/16) ==="
    kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml
    kubectl -n kube-flannel rollout status ds/kube-flannel-ds --timeout=120s
    echo "Inspect VXLAN interface on each node with: docker exec cni-lab-worker ip -d link show flannel.1"
    ;;
  calico)
    echo "=== Installing Calico (Tigera Operator / manifest IPIP + NetworkPolicy) ==="
    kubectl apply -f https://raw.githubusercontent.com/projectcalico/calico/v3.29.1/manifests/calico.yaml
    kubectl -n kube-system rollout status ds/calico-node --timeout=180s
    echo "Inspect routes & tunl0 on each node with: docker exec cni-lab-worker ip route show"
    ;;
  inspect)
    echo "=== Active CNI Pods ==="
    kubectl get pods -A -o wide | grep -E "NAMESPACE|calico|flannel|cilium|netd|kube-proxy" || true
    echo "=== Node PodCIDRs ==="
    kubectl get nodes -o custom-columns="NAME:.metadata.name,PODCIDR:.spec.podCIDR,INTERNAL-IP:.status.addresses[0].address,OS:.status.nodeInfo.osImage"
    ;;
  *)
    echo "Usage: $0 {flannel|calico|inspect}"
    exit 1
    ;;
esac
