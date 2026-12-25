"""Safe GCP lab inventory, plan generation, and guarded cleanup for KubeForge.

Safety defaults (T01):
  - Default / no-arg invocation is strictly READ-ONLY (zero POST/DELETE calls).
  - Deletion requires explicit `--apply --project <PROJECT_ID> --yes`.
  - Only explicitly lab-owned resources are eligible for cleanup:
      * GKE cluster matching `--cluster` (default: k8s-learn-gke)
      * Management VM matching `--vm` (default: k8s-mgr) [stop only, boot disk preserved]
      * Disks named `rook-osd-*` or `gke-<cluster>-*`, or carrying label `kubeforge-lab`
      * LB/IP resources whose name references `<cluster>` or `k8s-learn` or `kubeforge`
        (unless explicitly overridden inside a verified `--plan` file)
  - Unknown unattached disks (e.g., personal backup disks) and unrelated static IPs
    are ALWAYS protected and reported as SKIPPED.
  - Before deleting any disk, live state is re-read to abort if newly attached.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

DEFAULT_PROJECT = "k8s-learn-shy"
REGION = "us-central1"
ZONE = "us-central1-a"
CLUSTER = "k8s-learn-gke"
VM = "k8s-mgr"
PLAN_MAX_AGE_SECONDS = 1800  # 30 minutes

ApiFn = Callable[[str, str, dict | None], tuple[int, dict]]


def _gcloud_get(prop: str) -> str:
    try:
        out = subprocess.check_output(
            ["gcloud", "config", "get-value", prop],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).strip()
        return "" if out == "(unset)" else out
    except Exception:
        return ""


def _resolve_project(cli_project: str | None) -> tuple[str, str]:
    if cli_project and cli_project.strip():
        return cli_project.strip(), "--project"
    env_p = os.environ.get("GCP_PROJECT", "").strip()
    if env_p:
        return env_p, "env:GCP_PROJECT"
    gc_p = _gcloud_get("project")
    if gc_p:
        return gc_p, "gcloud:core/project"
    return "", "unset"


def _resolve_adc_path() -> str:
    env_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if env_path:
        return env_path
    if os.name == "nt":
        return os.path.expandvars(r"%APPDATA%\gcloud\application_default_credentials.json")
    return os.path.expanduser("~/.config/gcloud/application_default_credentials.json")


def _build_opener() -> urllib.request.OpenerDirector:
    proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if not proxy_url:
        addr = _gcloud_get("proxy/address")
        port = _gcloud_get("proxy/port")
        if addr and port:
            scheme = _gcloud_get("proxy/type") or "http"
            if scheme == "http_no_tunnel":
                scheme = "http"
            proxy_url = f"{scheme}://{addr}:{port}" if "://" not in addr else f"{addr}:{port}"
    if proxy_url:
        return urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    return urllib.request.build_opener()


def _fetch_token(opener: urllib.request.OpenerDirector) -> str:
    adc_path = _resolve_adc_path()
    with open(adc_path, encoding="utf-8") as f:
        adc = json.load(f)
    tok_req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=json.dumps({
            "client_id": adc["client_id"],
            "client_secret": adc["client_secret"],
            "refresh_token": adc["refresh_token"],
            "grant_type": "refresh_token",
        }).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.loads(opener.open(tok_req, timeout=15).read())["access_token"]


def make_http_api(opener: urllib.request.OpenerDirector, token: str) -> ApiFn:
    def _api(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Connection": "close"}
        raw = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=raw, method=method, headers=headers)
        try:
            resp = opener.open(req, timeout=60).read().decode(errors="ignore")
            return 200, json.loads(resp) if resp else {}
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="ignore")
            try:
                return e.code, json.loads(txt)
            except ValueError:
                return e.code, {"raw": txt}

    return _api


def _list_all_items(api_fn: ApiFn, url: str) -> tuple[list[dict], str | None]:
    items: list[dict] = []
    page_token: str | None = None
    for _ in range(50):
        sep = "&" if "?" in url else "?"
        paged_url = f"{url}{sep}pageToken={page_token}" if page_token else url
        code, resp = api_fn("GET", paged_url)
        if code != 200:
            return [], f"HTTP {code} listing {url}"
        items.extend(resp.get("items") or resp.get("clusters") or [])
        page_token = resp.get("nextPageToken")
        if not page_token:
            return items, None
    return items, f"pagination limit reached listing {url}"


def _is_lab_owned_net_resource(item: dict, cluster: str) -> tuple[bool, str]:
    name = (item.get("name") or "").lower()
    desc = (item.get("description") or "").lower()
    labels = item.get("labels") or {}
    if labels.get("kubeforge-lab") or labels.get("app") == "kubeforge":
        return True, "label:kubeforge-lab"
    markers = (cluster.lower(), "kubeforge", "k8s-learn")
    if any(m and m in name for m in markers):
        return True, f"name matches lab marker ({name})"
    if any(m and m in desc for m in markers):
        return True, f"description matches lab marker"
    return False, "protected: not tagged/named as KubeForge lab resource"


def _classify_disk(disk: dict, vm: str, cluster: str) -> tuple[str, str]:
    name = disk.get("name") or ""
    labels = disk.get("labels") or {}
    users = disk.get("users") or []
    desc = (disk.get("description") or "").lower()

    if name == vm:
        return "protect", f"boot disk for management VM '{vm}'"
    is_rook = name.startswith("rook-osd-")
    is_gke_disk = name.startswith(f"gke-{cluster}-") or (
        labels.get("goog-gke-volume") is not None and cluster.lower() in desc
    )
    is_labeled_lab = bool(labels.get("kubeforge-lab"))
    if not (is_rook or is_gke_disk or is_labeled_lab):
        return "protect", "unknown/unowned disk (backup or unrelated workload)"
    if is_rook:
        return "delete_rook" if users else "delete_disk", "lab Rook-Ceph OSD disk"
    if users:
        return "protect", f"still attached to {len(users)} VM(s)"
    return "delete_disk", "unattached lab-owned GKE/labeled disk"


def _sweep_specs(project: str, region: str, zone: str) -> list[tuple[str, str]]:
    return [
        ("global_forwardingRules", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/forwardingRules"),
        ("regional_forwardingRules", f"https://compute.googleapis.com/compute/v1/projects/{project}/regions/{region}/forwardingRules"),
        ("global_targetHttpProxies", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/targetHttpProxies"),
        ("global_targetHttpsProxies", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/targetHttpsProxies"),
        ("global_urlMaps", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/urlMaps"),
        ("global_backendServices", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/backendServices"),
        ("regional_backendServices", f"https://compute.googleapis.com/compute/v1/projects/{project}/regions/{region}/backendServices"),
        ("global_healthChecks", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/healthChecks"),
        ("zonal_NEGs", f"https://compute.googleapis.com/compute/v1/projects/{project}/zones/{zone}/networkEndpointGroups"),
        ("regional_addresses", f"https://compute.googleapis.com/compute/v1/projects/{project}/regions/{region}/addresses"),
        ("global_addresses", f"https://compute.googleapis.com/compute/v1/projects/{project}/global/addresses"),
    ]


def build_inventory_and_plan(
    api_fn: ApiFn,
    project: str,
    region: str,
    zone: str,
    cluster: str,
    vm: str,
) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    actions: list[dict[str, Any]] = []
    protected: list[dict[str, Any]] = []

    clusters, err = _list_all_items(api_fn, f"https://container.googleapis.com/v1/projects/{project}/locations/{zone}/clusters")
    if err:
        errors.append(err)
    for cl in clusters:
        cname = cl.get("name", "")
        if cname == cluster:
            actions.append({
                "kind": "gke_cluster_delete",
                "name": cname,
                "id": cl.get("id") or cl.get("selfLink") or cname,
                "selfLink": cl.get("selfLink", ""),
                "reason": f"matches target cluster '{cluster}'",
            })
        else:
            protected.append({"kind": "gke_cluster", "name": cname, "reason": "different cluster name"})

    instances, err = _list_all_items(api_fn, f"https://compute.googleapis.com/compute/v1/projects/{project}/zones/{zone}/instances")
    if err:
        errors.append(err)
    for inst in instances:
        iname = inst.get("name", "")
        status = inst.get("status", "")
        if iname == vm:
            if status == "RUNNING":
                actions.append({
                    "kind": "vm_stop",
                    "name": iname,
                    "id": inst.get("id") or iname,
                    "selfLink": inst.get("selfLink", ""),
                    "reason": f"stop lab VM '{vm}' (boot disk preserved)",
                })
            else:
                protected.append({"kind": "vm", "name": iname, "status": status, "reason": "already stopped"})
        else:
            protected.append({"kind": "vm", "name": iname, "status": status, "reason": "not target management VM"})

    for label, list_url in _sweep_specs(project, region, zone):
        items, err = _list_all_items(api_fn, list_url)
        if err:
            errors.append(err)
            continue
        for it in items:
            owned, reason = _is_lab_owned_net_resource(it, cluster)
            entry = {
                "kind": f"net_delete:{label}",
                "name": it.get("name", ""),
                "id": it.get("id") or it.get("selfLink") or it.get("name", ""),
                "selfLink": it.get("selfLink", ""),
                "reason": reason,
            }
            if owned:
                actions.append(entry)
            else:
                protected.append(entry)

    disks, err = _list_all_items(api_fn, f"https://compute.googleapis.com/compute/v1/projects/{project}/zones/{zone}/disks")
    if err:
        errors.append(err)
    for d in disks:
        dname = d.get("name", "")
        decision, reason = _classify_disk(d, vm, cluster)
        entry = {
            "kind": f"disk:{decision}",
            "name": dname,
            "id": d.get("id") or d.get("selfLink") or dname,
            "sizeGb": d.get("sizeGb"),
            "users": d.get("users") or [],
            "selfLink": d.get("selfLink", ""),
            "reason": reason,
        }
        if decision in ("delete_disk", "delete_rook"):
            actions.append(entry)
        else:
            protected.append(entry)

    plan = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "project": project,
        "region": region,
        "zone": zone,
        "cluster": cluster,
        "vm": vm,
        "actions": actions,
        "protected": protected,
        "listErrors": errors,
    }
    return plan, errors


def _validate_loaded_plan(plan: dict[str, Any], project: str, zone: str, cluster: str) -> str | None:
    if plan.get("schemaVersion") != 1:
        return "unsupported plan schemaVersion"
    if plan.get("project") != project:
        return f"plan project mismatch: plan={plan.get('project')} target={project}"
    if plan.get("zone") != zone or plan.get("cluster") != cluster:
        return "plan zone/cluster mismatch"
    if plan.get("listErrors"):
        return f"plan was generated with incomplete inventory: {plan['listErrors']}"
    gen_raw = plan.get("generatedAt")
    if not gen_raw:
        return "plan missing generatedAt timestamp"
    try:
        gen_dt = datetime.fromisoformat(gen_raw.replace("Z", "+00:00"))
    except ValueError:
        return f"invalid generatedAt timestamp: {gen_raw}"
    age = (datetime.now(timezone.utc) - gen_dt).total_seconds()
    if age > PLAN_MAX_AGE_SECONDS:
        return f"plan expired ({int(age)}s > {PLAN_MAX_AGE_SECONDS}s); regenerate read-only plan first"
    return None


def _wait_gke_op(api_fn: ApiFn, project: str, zone: str, op_name: str, sleep_fn: Callable[[float], None]) -> bool:
    url = f"https://container.googleapis.com/v1/projects/{project}/locations/{zone}/operations/{op_name}"
    for _ in range(90):
        _, r = api_fn("GET", url)
        st = r.get("status")
        if st == "DONE":
            return not bool(r.get("error"))
        sleep_fn(5)
    return False


def _wait_compute_op(api_fn: ApiFn, self_link: str, sleep_fn: Callable[[float], None]) -> bool:
    for _ in range(60):
        _, r = api_fn("GET", self_link)
        if r.get("status") == "DONE":
            return not bool(r.get("error"))
        sleep_fn(3)
    return False


def execute_plan(
    api_fn: ApiFn,
    plan: dict[str, Any],
    sleep_fn: Callable[[float], None] = time.sleep,
) -> tuple[int, list[str]]:
    project = plan["project"]
    zone = plan["zone"]
    vm = plan["vm"]
    cluster = plan["cluster"]
    results: list[str] = []
    failed = 0

    for act in plan.get("actions") or []:
        kind = act.get("kind", "")
        name = act.get("name", "")
        self_link = act.get("selfLink", "")

        if kind == "gke_cluster_delete":
            c, r = api_fn("DELETE", f"https://container.googleapis.com/v1/projects/{project}/locations/{zone}/clusters/{name}")
            if c == 404:
                results.append(f"SKIP cluster {name}: already deleted (404)")
            elif c == 200:
                ok = True if not r.get("name") else _wait_gke_op(api_fn, project, zone, r["name"], sleep_fn)
                results.append(f"{'DONE' if ok else 'FAIL'} cluster delete {name}")
                if not ok:
                    failed += 1
            else:
                results.append(f"FAIL cluster delete {name}: HTTP {c}")
                failed += 1

        elif kind == "vm_stop":
            c, r = api_fn("POST", f"https://compute.googleapis.com/compute/v1/projects/{project}/zones/{zone}/instances/{name}/stop", None)
            if c == 404:
                results.append(f"SKIP vm {name}: not found (404)")
            elif c == 200:
                ok = True if not r.get("selfLink") else _wait_compute_op(api_fn, r["selfLink"], sleep_fn)
                results.append(f"{'DONE' if ok else 'FAIL'} vm stop {name}")
                if not ok:
                    failed += 1
            else:
                results.append(f"FAIL vm stop {name}: HTTP {c}")
                failed += 1

        elif kind.startswith("net_delete:") and self_link:
            # Re-verify ownership live before deleting network resources
            gc, gr = api_fn("GET", self_link)
            if gc == 404:
                results.append(f"SKIP {kind} {name}: already deleted (404)")
                continue
            if gc != 200:
                results.append(f"FAIL re-read {kind} {name}: HTTP {gc}")
                failed += 1
                continue
            owned, reason = _is_lab_owned_net_resource(gr, cluster)
            if not owned:
                results.append(f"SKIP {kind} {name}: {reason}")
                continue
            dc, dr = api_fn("DELETE", self_link)
            if dc in (200, 204):
                ok = True if not dr.get("selfLink") else _wait_compute_op(api_fn, dr["selfLink"], sleep_fn)
                results.append(f"{'DONE' if ok else 'FAIL'} delete {kind} {name}")
                if not ok:
                    failed += 1
            else:
                results.append(f"FAIL delete {kind} {name}: HTTP {dc}")
                failed += 1

        elif kind in ("disk:delete_disk", "disk:delete_rook") and self_link:
            # Mandatory live re-read before disk deletion (guards against re-attachment or replacement!)
            gc, live_disk = api_fn("GET", self_link)
            if gc == 404:
                results.append(f"SKIP disk {name}: already deleted (404)")
                continue
            if gc != 200:
                results.append(f"FAIL re-read disk {name}: HTTP {gc}")
                failed += 1
                continue
            if act.get("id") and live_disk.get("id") and str(act["id"]) != str(live_disk["id"]):
                results.append(f"SKIP disk {name}: immutable disk ID changed since plan generation")
                failed += 1
                continue
            live_decision, live_reason = _classify_disk(live_disk, vm, cluster)
            if live_decision == "protect":
                results.append(f"SKIP disk {name}: {live_reason}")
                continue
            live_users = live_disk.get("users") or []
            if live_users and live_decision == "delete_rook":
                detach_ok = True
                for u in live_users:
                    inst_name = u.rsplit("/", 1)[-1]
                    dc, dr = api_fn(
                        "POST",
                        f"https://compute.googleapis.com/compute/v1/projects/{project}/zones/{zone}/instances/{inst_name}/detachDisk?deviceName={name}",
                        None,
                    )
                    if dc == 200:
                        if dr.get("selfLink") and not _wait_compute_op(api_fn, dr["selfLink"], sleep_fn):
                            detach_ok = False
                    else:
                        detach_ok = False
                if not detach_ok:
                    results.append(f"FAIL detach rook disk {name}")
                    failed += 1
                    continue
            elif live_users:
                results.append(f"SKIP disk {name}: newly attached before delete ({len(live_users)} user(s))")
                continue

            dc, dr = api_fn("DELETE", self_link)
            if dc in (200, 204):
                ok = True if not dr.get("selfLink") else _wait_compute_op(api_fn, dr["selfLink"], sleep_fn)
                results.append(f"{'DONE' if ok else 'FAIL'} delete disk {name}")
                if not ok:
                    failed += 1
            else:
                results.append(f"FAIL delete disk {name}: HTTP {dc}")
                failed += 1

    return failed, results


def _print_plan_summary(plan: dict[str, Any], source: str) -> None:
    print(f"=== KubeForge GCP Inventory & Cleanup Plan (project={plan['project']}, source={source}) ===")
    print(f"Zone: {plan['zone']} | Region: {plan['region']} | Cluster: {plan['cluster']} | VM: {plan['vm']}")
    print(f"Generated: {plan['generatedAt']}")
    print(f"Eligible cleanup actions ({len(plan['actions'])}):")
    if not plan["actions"]:
        print("  (none - zero lab-owned billable resources matched)")
    for a in plan["actions"]:
        print(f"  - [{a['kind']}] {a['name']} | {a['reason']}")
    print(f"Protected / retained resources ({len(plan['protected'])}):")
    for p in plan["protected"]:
        print(f"  - [{p['kind']}] {p['name']} | {p['reason']}")
    if plan.get("listErrors"):
        print("Inventory errors (write operations BLOCKED):")
        for e in plan["listErrors"]:
            print(f"  ! {e}")


def run_cli(
    argv: list[str] | None = None,
    api_fn: ApiFn | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only GCP lab resource auditor & guarded cleanup tool (ZERO writes by default)."
    )
    parser.add_argument("--project", default=None, help="Explicit GCP Project ID")
    parser.add_argument("--region", default=os.environ.get("GCP_REGION", REGION))
    parser.add_argument("--zone", default=os.environ.get("GCP_ZONE", ZONE))
    parser.add_argument("--cluster", default=os.environ.get("GKE_CLUSTER", CLUSTER))
    parser.add_argument("--vm", default=os.environ.get("GCP_MGR_VM", VM))
    parser.add_argument("--plan-out", default=None, help="Save read-only cleanup plan JSON to file")
    parser.add_argument("--plan", default=None, help="Load a previously generated cleanup plan JSON")
    parser.add_argument("--apply", action="store_true", help="Execute deletions (requires explicit --project and --yes)")
    parser.add_argument("--dry-run", action="store_true", help="Force read-only mode (already the default)")
    parser.add_argument("--yes", action="store_true", help="Confirm execution of eligible actions with --apply")
    args = parser.parse_args(argv)

    project, source = _resolve_project(args.project)
    if not project:
        print("[ERROR] No GCP project specified (pass --project <PROJECT_ID> or set GCP_PROJECT). Stopping read-only.", file=sys.stderr)
        parser.print_help(sys.stderr)
        return 2

    if args.apply and args.dry_run:
        print("[ERROR] Cannot combine --apply and --dry-run.", file=sys.stderr)
        return 2

    if args.apply:
        if source != "--project":
            print("[ERROR] --apply requires an explicit --project <PROJECT_ID> flag (implicit fallback refused).", file=sys.stderr)
            return 2
        if not args.yes:
            print("[ERROR] --apply requires explicit --yes confirmation after reviewing the read-only plan.", file=sys.stderr)
            return 2

    if api_fn is None:
        opener = _build_opener()
        token = _fetch_token(opener)
        api_fn = make_http_api(opener, token)

    if args.plan:
        plan_path = Path(args.plan)
        if not plan_path.exists():
            print(f"[ERROR] Plan file not found: {plan_path}", file=sys.stderr)
            return 2
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        err = _validate_loaded_plan(plan, project, args.zone, args.cluster)
        if err:
            print(f"[ERROR] Invalid plan: {err}", file=sys.stderr)
            return 2
    else:
        plan, list_errors = build_inventory_and_plan(api_fn, project, args.region, args.zone, args.cluster, args.vm)
        if list_errors and args.apply:
            _print_plan_summary(plan, source)
            print("[ERROR] Aborting --apply because inventory listing was incomplete.", file=sys.stderr)
            return 1

    _print_plan_summary(plan, source)

    if args.plan_out:
        out_p = Path(args.plan_out)
        out_p.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved read-only plan JSON to: {out_p}")

    if not args.apply or args.dry_run:
        print("READ-ONLY MODE: 0 write requests issued. Pass --apply --project <ID> --yes to execute eligible actions.")
        return 0 if not plan.get("listErrors") else 1

    failed, results = execute_plan(api_fn, plan, sleep_fn=sleep_fn)
    print("=== EXECUTION SUMMARY ===")
    for line in results:
        print("  " + line)
    if failed:
        print(f"[ERROR] Cleanup completed with {failed} failed/skipped-due-to-drift item(s).", file=sys.stderr)
        return 1
    print("Cleanup completed successfully (lab-owned targets processed; protected resources untouched).")
    return 0


def main() -> None:
    raise SystemExit(run_cli())


if __name__ == "__main__":
    main()
