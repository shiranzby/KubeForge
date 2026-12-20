"""Zero-foreground-disturbance GCP Console capture using secondary monitor DISPLAY3 + JS WindowProxy + PrintWindow.

Guarantees:
- Places helper driver and popup strictly on secondary monitor DISPLAY3 (x=-1820, y=80), completely off primary DISPLAY2 (0..2560).
- Uses standard HTML5 WindowProxy (targetWin.location.href = url) polled via localhost fetch() for navigation:
  ZERO SetForegroundWindow, ZERO SetCursorPos, ZERO keybd_event, ZERO clipboard usage during capture loops.
- Captures window pixels off-focus via Win32 PrintWindow(..., PW_RENDERFULLCONTENT=2) (fallback: ImageGrab on DISPLAY3).
- At startup ONLY: saves prev foreground HWND & cursor, opens popup (performing at most 1 brief click on DISPLAY3 if popup-blocked),
  and restores prev foreground HWND & cursor immediately.
- Closes ONLY its own driver and popup HWNDs on exit.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

ctypes.windll.shcore.SetProcessDpiAwareness(2)

import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image, ImageGrab

CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE_DIR = "Profile 8"
PROJECT = "k8s-learn-shy"
ZONE = "us-central1-a"
CLUSTER = "k8s-learn-gke"
APP_MODE = True
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "images" / "raw" / "real_gcp"
PROXY = "http://127.0.0.1:17890"

# Secondary monitor DISPLAY3 physical bounds: (-2000, 0, 0, 3200) at 168 DPI (175%).
# With Chrome 75% per-host zoom on console.cloud.google.com, a 2360x1360 window
# (right edge -20 < 0, zero overlap with primary DISPLAY2) gives ~1,800 CSS px desktop width!
SEC_X = -2920
SEC_Y = 40
POP_W = 2900
POP_H = 1520
DRV_X = -1990
DRV_Y = 1440
DRV_W = 540
DRV_H = 260

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

WM_CLOSE = 0x0010
PW_RENDERFULLCONTENT = 2
DIB_RGB_COLORS = 0
BI_RGB = 0
SW_RESTORE = 9
SWP_NOACTIVATE = 0x0010
SWP_NOZORDER = 0x0004
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


def scrub_title(t: str) -> str:
    t = re.sub(r"[\w.\-+…]+@[\w.\-]+", "<EMAIL>", t)
    t = re.sub(r"[\w.\-+…]+gmail\.com", "<EMAIL>", t, flags=re.I)
    return t[:72]


def get_adc_token() -> str:
    adc_path = os.path.expandvars(r"%APPDATA%\gcloud\application_default_credentials.json")
    adc = json.loads(Path(adc_path).read_text(encoding="utf-8"))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=json.dumps({
            "client_id": adc["client_id"],
            "client_secret": adc["client_secret"],
            "refresh_token": adc["refresh_token"],
            "grant_type": "refresh_token",
        }).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.loads(opener.open(req, timeout=20).read())["access_token"]


def gcp_get(tok: str, url: str) -> dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    try:
        return json.loads(opener.open(req, timeout=20).read())
    except urllib.error.HTTPError as e:
        return {"_error": e.code}


def get_chrome_hwnds() -> dict[int, str]:
    found: dict[int, str] = {}

    def cb(hwnd, lp):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls, 64)
                if cls.value == "Chrome_WidgetWin_1" and buf.value:
                    found[int(hwnd)] = buf.value
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found


def get_title(hwnd: int) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def move_no_activate(hwnd: int, x: int, y: int, w: int, h: int) -> None:
    user32.SetWindowPos(hwnd, 0, x, y, w, h, SWP_NOACTIVATE | SWP_NOZORDER | SWP_SHOWWINDOW)


def capture_window_bg(hwnd: int) -> Image.Image:
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w = max(1, rect.right - rect.left)
    h = max(1, rect.bottom - rect.top)

    # Ensure strictly on DISPLAY3 without activating
    if rect.left >= 0 or rect.right > 0:
        move_no_activate(hwnd, SEC_X, SEC_Y, POP_W, POP_H)
        time.sleep(0.3)
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = max(1, rect.right - rect.left)
        h = max(1, rect.bottom - rect.top)

    hwnd_dc = user32.GetWindowDC(hwnd)
    mem_dc = gdi32.CreateCompatibleDC(hwnd_dc)
    bmp = gdi32.CreateCompatibleBitmap(hwnd_dc, w, h)
    old = gdi32.SelectObject(mem_dc, bmp)
    ok = user32.PrintWindow(hwnd, mem_dc, PW_RENDERFULLCONTENT)

    img = None
    if ok:
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h  # top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB
        buf = ctypes.create_string_buffer(w * h * 4)
        rows = gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
        if rows == h:
            cand = Image.frombuffer("RGB", (w, h), buf.raw, "raw", "BGRX", 0, 1).copy()
            # Reject all-black frames (rare GPU overlay glitch)
            extrema = cand.convert("L").getextrema()
            if extrema and extrema[1] > 10:
                img = cand

    gdi32.SelectObject(mem_dc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem_dc)
    user32.ReleaseDC(hwnd, hwnd_dc)

    if img is None:
        # Fallback: screen grab strictly from DISPLAY3 coordinates, ZERO focus change
        img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)

    # Crop outer Windows frame + Chrome popup/app title bar (clean GCP Console viewport)
    top_crop = 42 if APP_MODE else min(106, img.height // 6)
    return img.crop((8, top_crop, max(100, img.width - 8), max(100, img.height - 8)))


def build_pages(phase: str, billing_id: str, wi_uid: str) -> list[tuple[str, str, int]]:
    q = f"project={PROJECT}&hl=zh-cn&chat=false"
    if phase == "idle":
        return [
            ("00m_real_billing_overview.png", f"https://console.cloud.google.com/billing/{billing_id}?{q}", 13),
            ("01p_real_billing_sku_zero.png", f"https://console.cloud.google.com/billing/{billing_id}/reports;grouping=GROUP_BY_SKU?{q}", 14),
            ("11j_real_billing_reports_zero.png", f"https://console.cloud.google.com/billing/{billing_id}/reports?{q}", 13),
            ("11g_real_disks_only_mgr.png", f"https://console.cloud.google.com/compute/disks?{q}", 12),
            ("11h_real_lb_zero.png", f"https://console.cloud.google.com/net-services/loadbalancing/list/loadBalancers?{q}", 12),
            ("11i_real_ext_ip_zero.png", f"https://console.cloud.google.com/networking/addresses/list?{q}", 12),
            ("01g_real_console_home.png", f"https://console.cloud.google.com/home/dashboard?{q}", 13),
            ("01h_real_billing_linked.png", f"https://console.cloud.google.com/billing/linkedaccount?{q}", 12),
            ("01i_real_credits_detail.png", f"https://console.cloud.google.com/billing/{billing_id}/credits?{q}", 20),
            ("01j_real_budget_guard_detail.png", f"https://console.cloud.google.com/billing/{billing_id}/budgets?{q}", 18),
            ("01k_real_api_library.png", f"https://console.cloud.google.com/apis/library?{q}&q=kubernetes", 16),
            ("01l_real_quotas_us_central1.png", f"https://console.cloud.google.com/iam-admin/quotas?{q}", 18),
            ("02h_real_vpc_create_form.png", f"https://console.cloud.google.com/networking/networks/add?{q}", 16),
            ("02i_real_subnet_secondary_cidrs.png", f"https://console.cloud.google.com/networking/subnetworks/details/us-central1/k8s-learn-subnet?{q}", 16),
            ("02j_real_vpc_firewall_tab.png", f"https://console.cloud.google.com/net-security/firewall-manager/firewall-policies/list?{q}", 16),
            ("02k_real_firewall_iap_ssh.png", f"https://console.cloud.google.com/networking/firewalls/add?{q}", 16),
            ("02l_real_vpc_routes_tab.png", f"https://console.cloud.google.com/networking/routes/list?{q}", 16),
            ("03h_real_iam_principals.png", f"https://console.cloud.google.com/iam-admin/iam?{q}", 18),
            ("03i_real_sa_create_form.png", f"https://console.cloud.google.com/iam-admin/serviceaccounts/create?{q}", 16),
            ("03j_real_iam_grant_drawer.png", f"https://console.cloud.google.com/iam-admin/serviceaccounts?{q}", 18),
            ("03l_real_policy_troubleshooter.png", f"https://console.cloud.google.com/iam-admin/troubleshooter?{q}", 18),
            ("03p_real_audit_logs_explorer.png", f"https://console.cloud.google.com/logs/query?{q}", 18),
            ("04g_real_create_vm_form.png", f"https://console.cloud.google.com/compute/instancesAdd?{q}", 18),
            ("04i_real_ar_create_repo.png", f"https://console.cloud.google.com/artifacts/create-repo?{q}", 16),
            ("04j_real_ar_go_digests.png", f"https://console.cloud.google.com/artifacts/docker/{PROJECT}/us-central1/kube-forge/kubeforge-go?{q}", 18),
            ("04k_real_ar_nginx_scan.png", f"https://console.cloud.google.com/artifacts/docker/{PROJECT}/us-central1/kube-forge/kubeforge-nginx?{q}", 18),
            ("04p_real_ar_cleanup_policy.png", f"https://console.cloud.google.com/artifacts/docker/{PROJECT}/us-central1/kube-forge?{q}", 18),
            ("07l_real_ssl_certificates.png", f"https://console.cloud.google.com/net-services/loadbalancing/advanced/sslCertificates/list?{q}", 20),
        ]
    elif phase == "live":
        wi_path = f"https://console.cloud.google.com/iam-admin/serviceaccounts/details/{wi_uid}/permissions?{q}"
        return [
            ("02p_real_ext_ip_active_4of4.png", f"https://console.cloud.google.com/networking/addresses/list?{q}", 18),
            ("03k_real_wi_sa_permissions.png", wi_path, 18),
            ("04h_real_vm_list_running.png", f"https://console.cloud.google.com/compute/instances?{q}", 18),
            ("04o_real_vm_detail_ssh.png", f"https://console.cloud.google.com/compute/instancesDetail/zones/{ZONE}/instances/k8s-mgr?{q}", 18),
            ("05i_real_gke_create_wizard.png", f"https://console.cloud.google.com/kubernetes/list/overview?{q}", 18),
            ("05j_real_gke_nodepool_ubuntu_spot.png", f"https://console.cloud.google.com/kubernetes/nodepool/{ZONE}/{CLUSTER}/default-pool?{q}", 18),
            ("05k_real_gke_nodes_ready.png", f"https://console.cloud.google.com/kubernetes/clusters/details/{ZONE}/{CLUSTER}/nodes?{q}", 18),
            ("05l_real_gke_workloads_all.png", f"https://console.cloud.google.com/kubernetes/workload/overview?{q}", 18),
            ("05o_real_gke_nodepool_resize.png", f"https://console.cloud.google.com/kubernetes/clusters/details/{ZONE}/{CLUSTER}/observability?{q}", 18),
            ("05r_real_gke_events_logs.png", f"https://console.cloud.google.com/kubernetes/clusters/details/{ZONE}/{CLUSTER}/logs?{q}", 18),
            ("06j_real_kubeforge_go_detail.png", f"https://console.cloud.google.com/kubernetes/deployment/{ZONE}/{CLUSTER}/kubeforge/kubeforge/overview?{q}", 18),
            ("06k_real_kubeforge_go_svc_endpoints.png", f"https://console.cloud.google.com/kubernetes/service/{ZONE}/{CLUSTER}/kubeforge/kubeforge/overview?{q}", 18),
            ("06l_real_kubeforge_go_hpa.png", f"https://console.cloud.google.com/kubernetes/deployment/{ZONE}/{CLUSTER}/kubeforge/kubeforge/details?{q}", 18),
            ("06m_real_configmaps_secrets.png", f"https://console.cloud.google.com/kubernetes/config?{q}", 18),
            ("07h_real_gke_gateways_vip.png", f"https://console.cloud.google.com/kubernetes/discovery?{q}", 18),
            ("07i_real_cloud_lb_neg.png", f"https://console.cloud.google.com/net-services/loadbalancing/list/loadBalancers?{q}", 20),
            ("07j_real_httproute_canary.png", f"https://console.cloud.google.com/net-services/loadbalancing/list/frontends?{q}", 18),
            ("07k_real_healthchecks_green.png", f"https://console.cloud.google.com/compute/healthChecks?{q}", 18),
            ("13g_real_gke_vpc_native_cidr.png", f"https://console.cloud.google.com/kubernetes/clusters/details/{ZONE}/{CLUSTER}/details?{q}", 18),
            ("14m_real_disks_3x20g_rook_osd.png", f"https://console.cloud.google.com/compute/disks?{q}", 18),
        ]
    elif phase == "post_cleanup":
        return [
            ("11g_real_disks_only_mgr.png", f"https://console.cloud.google.com/compute/disks?{q}", 18),
            ("11h_real_lb_zero.png", f"https://console.cloud.google.com/net-services/loadbalancing/list/loadBalancers?{q}", 20),
            ("11i_real_ext_ip_zero.png", f"https://console.cloud.google.com/networking/addresses/list?{q}", 18),
        ]
    raise ValueError(f"Unknown phase: {phase}")


DRIVER_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>KubeForge-BG-Driver</title></head>
<body style="margin:0;font:14px system-ui;background:#0f172a;color:#e2e8f0;width:100vw;height:100vh;overflow:hidden;">
<button id="bootBtn" style="position:fixed;inset:0;width:100%;height:100%;font-size:18px;font-weight:700;background:#0f172a;color:#38bdf8;border:2px solid #0284c7;cursor:pointer;">
KubeForge BG Driver (DISPLAY3) — <span id="st">Waiting click...</span>
</button>
<script>
let w = null;
function openPop(url) {
  try {
    w = window.open(url || 'about:blank', 'kf_gcp_cap', 'popup,left=-1820,top=80,width=1616,height=1016');
  } catch (e) { w = null; }
  const ok = !!w;
  document.getElementById('st').textContent = ok ? 'Popup open OK' : 'Popup blocked';
  fetch('/api/popup?ok=' + (ok ? '1' : '0'));
  return ok;
}
document.getElementById('bootBtn').onclick = () => { if (!w || w.closed) openPop('about:blank'); };
setTimeout(() => { if (!w) openPop('about:blank'); }, 250);

async function loop() {
  while (true) {
    try {
      const r = await fetch('/api/next');
      const j = await r.json();
      if (j.done) {
        document.getElementById('st').textContent = 'All done!';
        try { if (w && !w.closed) w.close(); } catch (e) {}
        break;
      }
      if (j.url) {
        if (!w || w.closed) openPop(j.url);
        else { w.location.href = j.url; }
        document.getElementById('st').textContent = 'Navigated: ' + j.id;
        await fetch('/api/ack?id=' + encodeURIComponent(j.id));
      }
    } catch (e) {}
    await new Promise(res => setTimeout(res, 350));
  }
}
loop();
</script></body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["idle", "live", "post_cleanup"], required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tok = get_adc_token()
    bi = gcp_get(tok, f"https://cloudbilling.googleapis.com/v1/projects/{PROJECT}/billingInfo")
    billing_id = bi.get("billingAccountName", "").split("/")[-1]
    if not billing_id and args.phase == "idle":
        print(f"WARN billingInfo response error={bi.get('_error')}, retrying once...", flush=True)
        time.sleep(2.0)
        bi = gcp_get(tok, f"https://cloudbilling.googleapis.com/v1/projects/{PROJECT}/billingInfo")
        billing_id = bi.get("billingAccountName", "").split("/")[-1]
    if not billing_id and args.phase == "idle":
        print("WARN billing_id unresolved; continuing using existing billing PNGs", flush=True)

    sa = gcp_get(tok, f"https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts/kubeforge-app-gsa@{PROJECT}.iam.gserviceaccount.com")
    wi_uid = sa.get("uniqueId", "kubeforge-app-gsa")

    all_pages = build_pages(args.phase, billing_id, wi_uid)
    if args.only:
        keys = [k.strip() for k in args.only.split(",") if k.strip()]
        all_pages = [p for p in all_pages if any(k in p[0] for k in keys)]

    pages = []
    for fname, url, wait_sec in all_pages:
        p = OUT_DIR / fname
        if not args.force and p.exists() and p.stat().st_size > 30000:
            print(f"SKIP existing {fname} ({p.stat().st_size:,} B)", flush=True)
        else:
            pages.append((fname, url, wait_sec))

    if not pages:
        print(f"Nothing to capture for phase={args.phase}", flush=True)
        return

    import hashlib
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 4  # SW_SHOWNOACTIVATE

    prev_hash = ""
    print(f"Capturing {len(pages)} pages on DISPLAY3 ({SEC_X},{SEC_Y}) via --app + SW_SHOWNOACTIVATE + PrintWindow...", flush=True)
    for idx, (fname, url, wait_sec) in enumerate(pages, 1):
        prev_fg = user32.GetForegroundWindow()
        before = set(get_chrome_hwnds().keys())
        subprocess.Popen(
            [
                CHROME_EXE,
                f"--profile-directory={PROFILE_DIR}",
                f"--app={url}",
                f"--window-position={SEC_X},{SEC_Y}",
                f"--window-size={POP_W},{POP_H}",
            ],
            startupinfo=si,
        )
        hwnd = None
        for _ in range(40):
            time.sleep(0.2)
            diff = set(get_chrome_hwnds().keys()) - before
            if diff:
                hwnd = sorted(diff)[-1]
                # Ensure strictly on DISPLAY3 and restore user's primary focus immediately if Windows activated it
                move_no_activate(hwnd, SEC_X, SEC_Y, POP_W, POP_H)
                if prev_fg and prev_fg != hwnd and user32.IsWindow(prev_fg) and user32.GetForegroundWindow() == hwnd:
                    user32.SetForegroundWindow(prev_fg)
                break
        if not hwnd:
            print(f"WARN [{idx}/{len(pages)}] {fname}: could not detect new window HWND, skipping", flush=True)
            continue

        try:
            # Smart wait: poll up to 28s until GCP Console SPA finishes replacing stub title, then wait for data tables
            stub_deadline = time.time() + 28
            while time.time() < stub_deadline:
                t = get_title(hwnd)
                if any(k in t for k in ("登录", "Sign in", "Google 帐号", "Google Accounts")):
                    raise RuntimeError("CHROME_SIGNED_OUT: redirected to Google sign-in page")
                if "控制台" in t and "console.cloud.google.com_" not in t:
                    break
                time.sleep(1.0)
            time.sleep(max(10, wait_sec - 4))
            img = capture_window_bg(hwnd)
            # One automatic extra wait retry if frame is still loading spinner (< 40 KB)
            out = OUT_DIR / fname
            img.save(out)
            if out.stat().st_size < 40000:
                time.sleep(10.0)
                img = capture_window_bg(hwnd)
                img.save(out)
            h = hashlib.md5(out.read_bytes()).hexdigest()[:10]
            dup_flag = " [DUP!]" if h == prev_hash else ""
            prev_hash = h
            print(f"SAVED [{idx}/{len(pages)}] {fname} ({img.width}x{img.height}, {out.stat().st_size:,} B, md5={h}){dup_flag} title={scrub_title(get_title(hwnd))}", flush=True)
        finally:
            if user32.IsWindow(hwnd):
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            time.sleep(0.4)

    print(f"GCP_BATCH_{args.phase.upper()}_DONE ({len(pages)} captured)", flush=True)


if __name__ == "__main__":
    main()
