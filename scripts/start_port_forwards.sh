#!/usr/bin/env bash
set -euo pipefail

# KubeForge Idempotent Background Port-Forward Manager (run on k8s-mgr or machine with kubectl access)
# Binds strictly to 127.0.0.1 for safe SSH -L tunneling (6 core cluster pf + 12 optional lab pf).
# NOTE: :10088 (Kuboard v3) and :8080 (Jenkins LTS) run directly as Docker containers on k8s-mgr.
# Usage:
#   bash scripts/start_port_forwards.sh            # start/ensure all deployed services
#   bash scripts/start_port_forwards.sh --status   # show active port-forwards
#   bash scripts/start_port_forwards.sh --stop     # stop all managed port-forwards

ACTION="${1:-start}"

# Format: "<name>|<namespace>|<service>|<local_port>|<remote_port>|<tier>"
FORWARDS=(
  # Core 6 cluster-forwarded ports (total 8 core with host :10088 Kuboard & :8080 Jenkins)
  "grafana|monitoring|kube-prom-stack-grafana|13000|80|core"
  "kubeforge-go|kubeforge|kubeforge-go|18080|80|core"
  "kubeforge-frontend|kubeforge|kubeforge-frontend|18086|80|core"
  "argocd|argocd|argocd-server|18443|443|core"
  "prometheus|monitoring|kube-prom-stack-kube-prome-prometheus|19090|9090|core"
  "alertmanager|monitoring|kube-prom-stack-kube-prome-alertmanager|19093|9093|core"
  # Optional 12 lab ports (total 20 ports with 8 core above)
  "ceph-dashboard|rook-ceph|rook-ceph-mgr-dashboard|17000|7000|optional"
  "rabbitmq|middleware|rabbitmq|15672|15672|optional"
  "kafka-ui|middleware|kafka-ui|18082|8080|optional"
  "harbor|harbor|harbor|18085|80|optional"
  "rancher|cattle-system|rancher|18444|443|optional"
  "tekton|tekton-pipelines|tekton-dashboard|19097|9097|optional"
  "kiali|istio-system|kiali|20001|20001|optional"
  "kibana|logging-efk|kibana|15601|5601|optional"
  "skywalking|tracing|skywalking-ui|18088|8080|optional"
  "pinpoint|tracing|pinpoint-web|18089|8080|optional"
  "open-webui|ai-llm|open-webui|18090|8080|optional"
  "ollama|ai-llm|ollama|11434|11434|optional"
)

port_listening() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -tln 2>/dev/null | grep -qE "127\.0\.0\.1:${port}[[:space:]]|:${port}[[:space:]]"
    return $?
  elif command -v lsof >/dev/null 2>&1; then
    lsof -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1
    return $?
  fi
  return 1
}

is_pid_alive() {
  local pidfile="$1"
  [[ -f "${pidfile}" ]] || return 1
  local pid
  pid="$(cat "${pidfile}" 2>/dev/null || true)"
  [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null
}

case "${ACTION}" in
  --stop)
    stopped=0
    for entry in "${FORWARDS[@]}"; do
      IFS='|' read -r name _ _ lport _ _ <<< "${entry}"
      pidfile="/tmp/pf-${name}.pid"
      if is_pid_alive "${pidfile}"; then
        kill "$(cat "${pidfile}")" 2>/dev/null || true
        stopped=$((stopped + 1))
      fi
      rm -f "${pidfile}"
    done
    echo "Stopped ${stopped} managed port-forward process(es)."
    exit 0
    ;;
  --status)
    printf "%-20s %-10s %-18s %-12s %s\n" "NAME" "TIER" "LOCAL" "STATE" "TARGET"
    for entry in "${FORWARDS[@]}"; do
      IFS='|' read -r name ns svc lport rport tier <<< "${entry}"
      pidfile="/tmp/pf-${name}.pid"
      state="stopped"
      if is_pid_alive "${pidfile}"; then
        state="pid:$(cat "${pidfile}")"
      elif port_listening "${lport}"; then
        state="listening"
      fi
      printf "%-20s %-10s 127.0.0.1:%-8s %-12s %s/svc/%s:%s\n" "${name}" "${tier}" "${lport}" "${state}" "${ns}" "${svc}" "${rport}"
    done
    exit 0
    ;;
  start|--start)
    ;;
  -h|--help)
    echo "Usage: $0 [start | --status | --stop]"
    exit 0
    ;;
  *)
    echo "Unknown action: ${ACTION}" >&2
    exit 1
    ;;
esac

if ! command -v kubectl >/dev/null 2>&1; then
  echo "ERROR: kubectl not found." >&2
  exit 1
fi

started=0
running=0
skipped=0
for entry in "${FORWARDS[@]}"; do
  IFS='|' read -r name ns svc lport rport tier <<< "${entry}"
  pidfile="/tmp/pf-${name}.pid"
  logfile="/tmp/pf-${name}.log"

  if is_pid_alive "${pidfile}" || port_listening "${lport}"; then
    echo "[OK]   ${name} (${tier}) already forwarding 127.0.0.1:${lport}"
    running=$((running + 1))
    continue
  fi

  if ! kubectl get ns "${ns}" >/dev/null 2>&1; then
    skipped=$((skipped + 1))
    continue
  fi
  if ! kubectl -n "${ns}" get svc "${svc}" >/dev/null 2>&1; then
    skipped=$((skipped + 1))
    continue
  fi

  nohup kubectl -n "${ns}" port-forward --address 127.0.0.1 "svc/${svc}" "${lport}:${rport}" >"${logfile}" 2>&1 &
  pf_pid=$!
  echo "${pf_pid}" > "${pidfile}"
  echo "[START] ${name} (${tier}): 127.0.0.1:${lport} -> ${ns}/svc/${svc}:${rport} (pid=${pf_pid}, log=${logfile})"
  started=$((started + 1))
done

echo "=== Summary: started=${started}, already_running=${running}, skipped_not_deployed=${skipped} ==="
echo "Check status: bash scripts/start_port_forwards.sh --status"
echo "Stop all    : bash scripts/start_port_forwards.sh --stop"
