"""Cross-file YAML/Helm/ServiceMonitor/SLO rule regression gate + mutation negative tests (T03/T04/T05/T09/T13/T24)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML is required for verify_manifests_and_rules.py", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent


def evaluate_slo_window(stable_ok: int, stable_err: int, canary_ok: int, canary_err: int, canary_scraped: bool = True, monthly_budget_reqs: int = 1_000_000, slo: float = 0.999) -> dict:
    allowed_ratio = 1.0 - slo
    budget_errors = monthly_budget_reqs * allowed_ratio
    canary_total = canary_ok + canary_err
    stable_total = stable_ok + stable_err
    total_reqs = stable_total + (canary_total if canary_scraped else 0)
    total_err = stable_err + (canary_err if canary_scraped else 0)

    global_rate = (total_err / total_reqs) if total_reqs > 0 else None
    canary_rate = (canary_err / canary_total) if (canary_scraped and canary_total > 0) else None
    burn_rate = (global_rate / allowed_ratio) if global_rate is not None else 0.0
    budget_used_pct = (total_err / budget_errors * 100.0) if budget_errors > 0 else 0.0

    return {
        "total_reqs": total_reqs,
        "total_err": total_err,
        "global_rate": global_rate,
        "canary_rate": canary_rate,
        "burn_rate": burn_rate,
        "budget_errors": budget_errors,
        "budget_used_pct": budget_used_pct,
        "fire_global_5pct": (global_rate is not None and global_rate > 0.05),
        "fire_canary_5pct": (canary_scraped and canary_rate is not None and canary_rate > 0.05),
        "fire_canary_absent": (not canary_scraped),
        "fire_fast_burn": (burn_rate > 14.4),
    }


def validate_repo_configs(
    values_data: dict,
    app_tpl: str,
    sm_tpl: str,
    canary_docs: list[dict],
    overlay_docs: list[dict],
    rules_doc: dict,
) -> list[str]:
    errs: list[str] = []

    # 1. Helm values safety defaults (T03 & T05)
    env_cfg = values_data.get("env", {})
    if str(env_cfg.get("enableDebugFault", "")).lower() != "false":
        errs.append("values.yaml: env.enableDebugFault must default to 'false'")
    if str(env_cfg.get("redisRequired", "")).lower() != "true":
        errs.append("values.yaml: env.redisRequired must default to 'true'")
    sm_cfg = values_data.get("serviceMonitor", {})
    if "forceRender" not in sm_cfg:
        errs.append("values.yaml: serviceMonitor.forceRender toggle missing")

    # 2. Stable Service monitor & track labels (T04)
    if 'kubeforge.io/monitor: "true"' not in app_tpl or "track: stable" not in app_tpl:
        errs.append("templates/app.yaml: missing kubeforge.io/monitor: \"true\" or track: stable label")

    # 3. ServiceMonitor selector, targetLabels & forceRender CRD guard (T04/T05)
    if 'kubeforge.io/monitor: "true"' not in sm_tpl:
        errs.append("templates/servicemonitor.yaml: must select kubeforge.io/monitor: \"true\" to scrape both stable & canary")
    if "forceRender" not in sm_tpl or "Capabilities.APIVersions.Has" not in sm_tpl:
        errs.append("templates/servicemonitor.yaml: missing forceRender or CRD Capabilities guard")
    if "- track" not in sm_tpl:
        errs.append("templates/servicemonitor.yaml: missing targetLabels entry for 'track'")

    # 4. Canary YAML defaults, Service labels & HTTPRoute backendRefs port alignment (T03/T04/T13)
    canary_deploy = next((d for d in canary_docs if d.get("kind") == "Deployment"), None)
    canary_svc = next((d for d in canary_docs if d.get("kind") == "Service"), None)
    http_route = next((d for d in canary_docs if d.get("kind") == "HTTPRoute"), None)
    if not (canary_deploy and canary_svc and http_route):
        errs.append("02-httproute-canary.yaml: missing Deployment, Service, or HTTPRoute")
        return errs

    c_env = {e["name"]: str(e.get("value", "")).lower() for e in canary_deploy["spec"]["template"]["spec"]["containers"][0].get("env", [])}
    if c_env.get("ENABLE_DEBUG_FAULT") != "false":
        errs.append("02-httproute-canary.yaml: default ENABLE_DEBUG_FAULT must be 'false' (use 03-canary-fault-overlay.yaml for drills)")
    if c_env.get("REDIS_REQUIRED") != "true":
        errs.append("02-httproute-canary.yaml: default REDIS_REQUIRED must be 'true' to match stable")

    svc_labels = canary_svc.get("metadata", {}).get("labels", {})
    if str(svc_labels.get("kubeforge.io/monitor", "")).lower() != "true" or svc_labels.get("track") != "canary":
        errs.append("02-httproute-canary.yaml: Service kubeforge-go-canary missing kubeforge.io/monitor='true' or track='canary'")

    svc_port = canary_svc["spec"]["ports"][0]["port"]
    valid_backends = {"kubeforge-go": 80, "kubeforge-go-canary": svc_port, "kubeforge-frontend": 80}
    for rule in http_route.get("spec", {}).get("rules", []):
        for ref in rule.get("backendRefs", []):
            bname = ref.get("name")
            bport = ref.get("port")
            if bname not in valid_backends or valid_backends[bname] != bport:
                errs.append(f"02-httproute-canary.yaml: invalid backendRef {bname}:{bport} (expected one of {valid_backends})")

    # 5. Fault overlay explicitly opts in to drill flags (T03)
    ov_deploy = next((d for d in overlay_docs if d.get("kind") == "Deployment"), None)
    if not ov_deploy:
        errs.append("03-canary-fault-overlay.yaml: missing Deployment")
    else:
        o_env = {e["name"]: str(e.get("value", "")).lower() for e in ov_deploy["spec"]["template"]["spec"]["containers"][0].get("env", [])}
        if o_env.get("ENABLE_DEBUG_FAULT") != "true":
            errs.append("03-canary-fault-overlay.yaml: drill overlay must set ENABLE_DEBUG_FAULT='true'")

    # 6. PrometheusRule required alerts (T09/T24)
    alert_names = {
        r.get("alert")
        for g in rules_doc.get("spec", {}).get("groups", [])
        for r in g.get("rules", [])
        if r.get("alert")
    }
    for req in ("KubeForgeHighErrorRate", "KubeForgeCanaryHighErrorRate", "KubeForgeCanaryMetricsAbsent", "KubeForgeSLOBurnRateFast"):
        if req not in alert_names:
            errs.append(f"prometheus-rules.yaml: missing alert '{req}'")

    return errs


def main() -> int:
    values_data = yaml.safe_load((ROOT / "deploy/helm/kube-forge/values.yaml").read_text(encoding="utf-8"))
    app_tpl = (ROOT / "deploy/helm/kube-forge/templates/app.yaml").read_text(encoding="utf-8")
    sm_tpl = (ROOT / "deploy/helm/kube-forge/templates/servicemonitor.yaml").read_text(encoding="utf-8")
    canary_docs = [d for d in yaml.safe_load_all((ROOT / "deploy/gateway/02-httproute-canary.yaml").read_text(encoding="utf-8")) if d]
    overlay_docs = [d for d in yaml.safe_load_all((ROOT / "deploy/gateway/03-canary-fault-overlay.yaml").read_text(encoding="utf-8")) if d]
    rules_doc = yaml.safe_load((ROOT / "monitoring/prometheus-rules.yaml").read_text(encoding="utf-8"))

    errs = validate_repo_configs(values_data, app_tpl, sm_tpl, canary_docs, overlay_docs, rules_doc)
    if errs:
        for e in errs:
            print("ERROR:", e, file=sys.stderr)
        return 1

    # Negative mutation self-tests (prove validator actually catches real misconfigurations!)
    bad_canary = copy.deepcopy(canary_docs)
    bad_canary[2]["spec"]["rules"][0]["backendRefs"][0]["name"] = "typo-backend"
    assert any("invalid backendRef" in e for e in validate_repo_configs(values_data, app_tpl, sm_tpl, bad_canary, overlay_docs, rules_doc))

    bad_label = copy.deepcopy(canary_docs)
    bad_label[1]["metadata"]["labels"].pop("kubeforge.io/monitor", None)
    assert any("kubeforge.io/monitor" in e for e in validate_repo_configs(values_data, app_tpl, sm_tpl, bad_label, overlay_docs, rules_doc))

    bad_fault = copy.deepcopy(canary_docs)
    for env in bad_fault[0]["spec"]["template"]["spec"]["containers"][0]["env"]:
        if env["name"] == "ENABLE_DEBUG_FAULT":
            env["value"] = "true"
    assert any("ENABLE_DEBUG_FAULT" in e for e in validate_repo_configs(values_data, app_tpl, sm_tpl, bad_fault, overlay_docs, rules_doc))

    # T09/T24 synthetic SLO & canary alert table checks
    s_ok = evaluate_slo_window(900, 0, 100, 0, True)
    assert s_ok["total_err"] == 0 and not s_ok["fire_global_5pct"] and not s_ok["fire_canary_5pct"] and not s_ok["fire_canary_absent"]

    s_canary = evaluate_slo_window(900, 0, 80, 20, True)
    assert abs(s_canary["global_rate"] - 0.02) < 1e-9
    assert abs(s_canary["canary_rate"] - 0.20) < 1e-9
    assert abs(s_canary["budget_errors"] - 1000.0) < 1e-6
    assert abs(s_canary["budget_used_pct"] - 2.0) < 1e-6
    assert abs(s_canary["burn_rate"] - 20.0) < 1e-6
    assert not s_canary["fire_global_5pct"], "Global 5% rule MUST remain silent on 2% blended error"
    assert s_canary["fire_canary_5pct"], "Canary rule MUST fire on 20% canary error"
    assert s_canary["fire_fast_burn"], "Fast burn rule MUST fire at 20x > 14.4x"

    s_absent = evaluate_slo_window(900, 0, 100, 0, False)
    assert s_absent["fire_canary_absent"] and not s_absent["fire_canary_5pct"]

    s_zero = evaluate_slo_window(0, 0, 0, 0, True)
    assert s_zero["global_rate"] is None and s_zero["canary_rate"] is None and not s_zero["fire_global_5pct"]

    print("MANIFESTS & SLO RULES PASS: Helm/Gateway/Overlay/ServiceMonitor labels & 3 mutation tests + 4 SLO scenarios verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
