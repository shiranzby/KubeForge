"""Delete GKE cluster k8s-learn-gke, stop GCE VM k8s-mgr, and sweep orphan billable resources."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

DEFAULT_PROJECT = "k8s-learn-shy"
REGION = "us-central1"
ZONE = "us-central1-a"
CLUSTER = "k8s-learn-gke"
VM = "k8s-mgr"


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


def _resolve_project(cli_project: str | None) -> str:
    if cli_project:
        return cli_project
    env_p = os.environ.get("GCP_PROJECT", "").strip()
    if env_p:
        return env_p
    gc_p = _gcloud_get("project")
    if gc_p:
        return gc_p
    print(f"[INFO] Falling back to default project '{DEFAULT_PROJECT}' (override via --project or GCP_PROJECT).", flush=True)
    return DEFAULT_PROJECT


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
            print(f"[INFO] Using proxy from gcloud config: {proxy_url}", flush=True)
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


PROJECT = DEFAULT_PROJECT
opener = _build_opener()
TOK = ""


def api(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
    headers = {"Authorization": f"Bearer {TOK}", "Content-Type": "application/json"}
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


def wait_gke_op(op_name: str) -> None:
    url = f"https://container.googleapis.com/v1/projects/{PROJECT}/locations/{ZONE}/operations/{op_name}"
    for i in range(90):
        c, r = api("GET", url)
        st = r.get("status")
        if i % 4 == 0 or st == "DONE":
            print(f"  GKE_OP[{i}] {c} status={st} msg={r.get('statusMessage')}", flush=True)
        if st == "DONE":
            if r.get("error"):
                raise RuntimeError(f"GKE delete failed: {r['error']}")
            return
        time.sleep(5)
    raise RuntimeError("GKE delete timeout")


def wait_compute_op(self_link: str, label: str) -> None:
    for i in range(60):
        c, r = api("GET", self_link)
        st = r.get("status")
        if st == "DONE":
            if r.get("error"):
                print(f"  {label} ERR: {r['error']}", flush=True)
            else:
                print(f"  {label}: DONE", flush=True)
            return
        time.sleep(3)
    print(f"  {label}: TIMEOUT", flush=True)


def main() -> None:
    global PROJECT, REGION, ZONE, CLUSTER, VM, opener, TOK
    parser = argparse.ArgumentParser(description="Delete GKE cluster, stop k8s-mgr VM, and sweep orphan GCP resources.")
    parser.add_argument("--project", default=None, help="GCP Project ID (fallback: GCP_PROJECT env -> gcloud config -> k8s-learn-shy)")
    parser.add_argument("--region", default=os.environ.get("GCP_REGION", REGION))
    parser.add_argument("--zone", default=os.environ.get("GCP_ZONE", ZONE))
    parser.add_argument("--cluster", default=os.environ.get("GKE_CLUSTER", CLUSTER))
    parser.add_argument("--vm", default=os.environ.get("GCP_MGR_VM", VM))
    args = parser.parse_args()

    PROJECT = _resolve_project(args.project)
    REGION = args.region
    ZONE = args.zone
    CLUSTER = args.cluster
    VM = args.vm
    opener = _build_opener()
    TOK = _fetch_token(opener)
    print(f"=== Cleanup target: project={PROJECT} zone={ZONE} cluster={CLUSTER} vm={VM} ===", flush=True)

    # 1. Delete GKE cluster
    print("=== 1. Deleting GKE cluster k8s-learn-gke ===", flush=True)
    c, r = api("DELETE", f"https://container.googleapis.com/v1/projects/{PROJECT}/locations/{ZONE}/clusters/{CLUSTER}")
    print("DELETE_GKE:", c, r.get("name", r), flush=True)
    if c == 200 and r.get("name"):
        wait_gke_op(r["name"])

    # 2. Stop GCE VM k8s-mgr
    print("=== 2. Stopping GCE VM k8s-mgr ===", flush=True)
    c, r = api("POST", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/zones/{ZONE}/instances/{VM}/stop")
    print("STOP_VM:", c, r.get("name", r), flush=True)
    if c == 200 and r.get("selfLink"):
        wait_compute_op(r["selfLink"], "STOP_VM")

    # 3. Sweep orphan resources (forwarding rules, target http proxies, url maps, backend services, health checks, NEGs, extra disks, static IPs)
    sweep_specs = [
        ("global forwardingRules", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/forwardingRules"),
        ("regional forwardingRules", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/regions/{REGION}/forwardingRules"),
        ("global targetHttpProxies", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/targetHttpProxies"),
        ("global targetHttpsProxies", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/targetHttpsProxies"),
        ("global urlMaps", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/urlMaps"),
        ("global backendServices", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/backendServices"),
        ("regional backendServices", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/regions/{REGION}/backendServices"),
        ("global healthChecks", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/healthChecks"),
        ("zonal NEGs", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/zones/{ZONE}/networkEndpointGroups"),
        ("regional addresses", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/regions/{REGION}/addresses"),
        ("global addresses", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/addresses"),
    ]
    print("=== 3. Sweeping orphan LB/IP resources ===", flush=True)
    for label, list_url in sweep_specs:
        c, r = api("GET", list_url)
        items = r.get("items") or []
        if items:
            print(f"  Found {len(items)} {label}: {[x.get('name') for x in items]}", flush=True)
            for it in items:
                if it.get("selfLink"):
                    dc, dr = api("DELETE", it["selfLink"])
                    print(f"    DELETE {it['name']} -> {dc}", flush=True)
                    if dc == 200 and dr.get("selfLink"):
                        wait_compute_op(dr["selfLink"], f"del-{it['name']}")
        else:
            print(f"  {label}: 0", flush=True)

    # Check unattached disks and rook-osd-* disks (keep k8s-mgr boot disk ONLY!)
    print("=== 4. Checking disks (only k8s-mgr boot disk should remain) ===", flush=True)
    c, r = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/zones/{ZONE}/disks")
    for d in r.get("items") or []:
        name = d.get("name", "")
        users = d.get("users") or []
        print(f"  DISK {name} size={d.get('sizeGb')}GB users={len(users)}", flush=True)
        if name.startswith("rook-osd-") and users:
            for u in users:
                inst_name = u.rsplit("/", 1)[-1]
                dc, dr = api(
                    "POST",
                    f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/zones/{ZONE}/instances/{inst_name}/detachDisk?deviceName={name}",
                )
                print(f"    DETACH {name} from {inst_name} -> {dc}", flush=True)
                if dc == 200 and dr.get("selfLink"):
                    wait_compute_op(dr["selfLink"], f"detach-{name}")
            users = []
        if name != VM and not users:
            dc, dr = api("DELETE", d["selfLink"])
            print(f"    DELETE orphan disk {name} -> {dc}", flush=True)
            if dc == 200 and dr.get("selfLink"):
                wait_compute_op(dr["selfLink"], f"del-disk-{name}")

    # Final inventory check
    print("=== 5. FINAL INVENTORY CHECK ===", flush=True)
    _, cl = api("GET", f"https://container.googleapis.com/v1/projects/{PROJECT}/locations/{ZONE}/clusters")
    print("CLUSTERS:", [x.get("name") for x in cl.get("clusters") or []], flush=True)
    _, inst = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/zones/{ZONE}/instances")
    print("INSTANCES:", [(x.get("name"), x.get("status")) for x in inst.get("items") or []], flush=True)
    _, dks = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/zones/{ZONE}/disks")
    print("DISKS:", [(x.get("name"), x.get("sizeGb"), len(x.get("users") or [])) for x in dks.get("items") or []], flush=True)
    _, gfr = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/forwardingRules")
    print("GLOBAL_FWD_RULES:", [x.get("name") for x in gfr.get("items") or []], flush=True)
    _, rfr = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/regions/{REGION}/forwardingRules")
    print("REGIONAL_FWD_RULES:", [x.get("name") for x in rfr.get("items") or []], flush=True)
    _, gip = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/global/addresses")
    print("GLOBAL_ADDRS:", [x.get("name") for x in gip.get("items") or []], flush=True)
    _, rip = api("GET", f"https://compute.googleapis.com/compute/v1/projects/{PROJECT}/regions/{REGION}/addresses")
    print("REGIONAL_ADDRS:", [x.get("name") for x in rip.get("items") or []], flush=True)


if __name__ == "__main__":
    main()
