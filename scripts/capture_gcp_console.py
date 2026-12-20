"""Capture live GCP Console screenshots from the user's logged-in Chrome Profile 8.

Only spawns and controls ONE dedicated helper Chrome window (recording its HWND in
a state file). Never touches or closes the user's existing Chrome windows.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

# CRITICAL DPI RULE: Set per-monitor DPI awareness BEFORE importing PIL.ImageGrab
ctypes.windll.shcore.SetProcessDpiAwareness(2)

import argparse
import json
import subprocess
import time
from pathlib import Path
from PIL import ImageGrab

CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE_DIR = "Profile 8"
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "images" / "raw"
STATE_FILE = Path(
    r"D:\T3Code\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\b0e3f619-fea0-4676-9cc1-e69fbf375249\scratch\helper_chrome_state.json"
)

PAGES = [
    (
        "01_billing_overview.png",
        "https://console.cloud.google.com/billing/0197E4-XXXXXX-XXXXXX?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "结算",
        12,
    ),
    (
        "01b_billing_credits.png",
        "https://console.cloud.google.com/billing/0197E4-XXXXXX-XXXXXX/credits?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "奖励",
        12,
    ),
    (
        "02_billing_budgets.png",
        "https://console.cloud.google.com/billing/0197E4-XXXXXX-XXXXXX/budgets?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "预算",
        12,
    ),
    (
        "03_vpc_network.png",
        "https://console.cloud.google.com/networking/networks/details/k8s-learn-vpc?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "VPC",
        12,
    ),
    (
        "04_artifact_registry.png",
        "https://console.cloud.google.com/artifacts/docker/k8s-learn-shy/us-central1/kube-forge?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "kube-forge",
        12,
    ),
    (
        "05_gce_instances.png",
        "https://console.cloud.google.com/compute/instances?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "虚拟机",
        13,
    ),
    (
        "06_gke_clusters.png",
        "https://console.cloud.google.com/kubernetes/list/overview?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "集群",
        13,
    ),
    (
        "07_gke_workloads.png",
        "https://console.cloud.google.com/kubernetes/workload/overview?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "工作负载",
        14,
    ),
    (
        "08_gke_gateways_services.png",
        "https://console.cloud.google.com/kubernetes/discovery?project=k8s-learn-shy&hl=zh-cn&chat=false",
        "网关",
        13,
    ),
]

CLEANUP_PAGE = (
    "09_cleanup_verified.png",
    "https://console.cloud.google.com/compute/instances?project=k8s-learn-shy&hl=zh-cn&chat=false",
    "虚拟机",
    13,
)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

SW_RESTORE = 9
VK_MENU = 0x12
VK_CONTROL = 0x11
VK_A = 0x41
VK_L = 0x4C
VK_V = 0x56
VK_RETURN = 0x0D
KEYEVENTF_KEYUP = 0x0002
WM_CLOSE = 0x0010


def get_chrome_hwnds() -> dict[int, str]:
    found: dict[int, str] = {}

    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls, 64)
                if cls.value == "Chrome_WidgetWin_1" and title:
                    found[int(hwnd)] = title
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


def ensure_rect(hwnd: int) -> wintypes.RECT:
    user32.ShowWindow(hwnd, SW_RESTORE)
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    # Keep on primary monitor at 1616x1016 (interior 1600x1008) for consistent DPI & non-black capture
    if rect.left < 0 or rect.top < 0 or rect.right > 2560 or rect.bottom > 1440 or abs(w - 1616) > 40 or abs(h - 1016) > 40:
        user32.MoveWindow(hwnd, 120, 60, 1616, 1016, True)
        time.sleep(0.4)
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect


def focus_window(hwnd: int) -> wintypes.RECT:
    rect = ensure_rect(hwnd)
    user32.keybd_event(VK_MENU, 0, 0, 0)
    user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    cur_tid = kernel32.GetCurrentThreadId()
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, fg_tid, True)
    user32.SetForegroundWindow(hwnd)
    user32.BringWindowToTop(hwnd)
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(cur_tid, fg_tid, False)
    time.sleep(0.35)
    return rect


def set_clipboard_text(text: str) -> None:
    subprocess.run(["clip.exe"], input=text.encode("utf-16le"), check=True)
    time.sleep(0.1)


def click_screen(sx: int, sy: int) -> None:
    user32.SetCursorPos(sx, sy)
    time.sleep(0.08)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.25)


def press_combo(mod: int, key: int) -> None:
    user32.keybd_event(mod, 0, 0, 0)
    user32.keybd_event(key, 0, 0, 0)
    user32.keybd_event(key, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(mod, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.2)


def navigate_and_wait(hwnd: int, url: str, expect_kw: str, wait_sec: int) -> None:
    old_title = get_title(hwnd)
    for attempt in range(2):
        rect = focus_window(hwnd)
        set_clipboard_text(url)
        # Click Chrome address bar directly (safe inside 1616x1016 window)
        click_screen(rect.left + 480, rect.top + 80)
        press_combo(VK_CONTROL, VK_A)
        press_combo(VK_CONTROL, VK_V)
        user32.keybd_event(VK_RETURN, 0, 0, 0)
        user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)

        # Poll up to 8s for title change / keyword
        matched = False
        for _ in range(16):
            time.sleep(0.5)
            t = get_title(hwnd)
            if (expect_kw and expect_kw in t) or (t != old_title and "Google Cloud" in t):
                matched = True
                break
        if matched:
            break
        print(f"  RETRY navigate attempt={attempt+1} url={url} title={get_title(hwnd)!r}", flush=True)

    time.sleep(wait_sec)


def grab_window(hwnd: int, out_path: Path) -> None:
    rect = focus_window(hwnd)
    bbox = (rect.left + 8, rect.top, rect.right - 8, rect.bottom - 8)
    img = ImageGrab.grab(bbox=bbox, all_screens=True)
    ext = img.getextrema()
    if all(lo == hi == 0 for lo, hi in ext):
        raise RuntimeError(f"Captured all-black image for {out_path.name} bbox={bbox}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"CAPTURED {out_path.name} size={img.size} bbox={bbox} title={get_title(hwnd)!r}", flush=True)


def spawn_helper(first_url: str) -> int:
    old = set(get_chrome_hwnds().keys())
    subprocess.Popen([
        CHROME_EXE,
        f"--profile-directory={PROFILE_DIR}",
        "--new-window",
        first_url,
    ])
    helper_hwnd = 0
    for _ in range(40):
        time.sleep(0.25)
        cur = get_chrome_hwnds()
        diff = [h for h in cur.keys() if h not in old]
        if diff:
            helper_hwnd = diff[0]
            break
    if not helper_hwnd:
        raise RuntimeError("Failed to detect newly spawned helper Chrome window")
    ensure_rect(helper_hwnd)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps({"helper_hwnd": helper_hwnd, "old_hwnds": sorted(old)}, indent=2),
        encoding="utf-8",
    )
    print(f"SPAWNED helper_hwnd={helper_hwnd}", flush=True)
    return helper_hwnd


def load_helper() -> int:
    data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    hwnd = int(data["helper_hwnd"])
    if not user32.IsWindow(hwnd):
        raise RuntimeError(f"Saved helper_hwnd={hwnd} is no longer valid")
    return hwnd


def close_helper() -> None:
    if not STATE_FILE.exists():
        print("No state file to close")
        return
    data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    hwnd = int(data["helper_hwnd"])
    old = set(data.get("old_hwnds", []))
    if hwnd in old:
        raise RuntimeError("Refusing to close pre-existing user Chrome window!")
    if user32.IsWindow(hwnd):
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        print(f"CLOSED helper_hwnd={hwnd}", flush=True)
    else:
        print(f"helper_hwnd={hwnd} already closed", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["pilot", "all", "close_learn_and_all", "single", "cleanup", "close"], required=True)
    parser.add_argument("--name", default="", help="filename for --mode single")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.mode == "pilot":
        fname, url, kw, wait_sec = PAGES[0]
        hwnd = spawn_helper(url)
        time.sleep(wait_sec)
        grab_window(hwnd, OUT_DIR / fname)
    elif args.mode == "close_learn_and_all":
        hwnd = load_helper()
        # Capture 01..08 cleanly; click Learn drawer X button if present at (1563,140) on 1600x1008
        for idx, (fname, url, kw, wait_sec) in enumerate(PAGES):
            navigate_and_wait(hwnd, url, kw, wait_sec)
            if idx == 0:
                rect = focus_window(hwnd)
                # Close Learn/Tutorials right drawer if it's still open (checked visually after)
                click_screen(rect.left + 8 + 1563, rect.top + 140)
                time.sleep(0.8)
            grab_window(hwnd, OUT_DIR / fname)
    elif args.mode == "all":
        hwnd = load_helper()
        for fname, url, kw, wait_sec in PAGES:
            navigate_and_wait(hwnd, url, kw, wait_sec)
            grab_window(hwnd, OUT_DIR / fname)
    elif args.mode == "single":
        hwnd = load_helper()
        for fname, url, kw, wait_sec in PAGES:
            if fname == args.name:
                navigate_and_wait(hwnd, url, kw, wait_sec)
                grab_window(hwnd, OUT_DIR / fname)
                return
        raise SystemExit(f"Unknown page {args.name}")
    elif args.mode == "cleanup":
        fname, url, kw, wait_sec = CLEANUP_PAGE
        hwnd = load_helper()
        navigate_and_wait(hwnd, url, kw, wait_sec)
        grab_window(hwnd, OUT_DIR / fname)
        close_helper()
    elif args.mode == "close":
        close_helper()


if __name__ == "__main__":
    main()
