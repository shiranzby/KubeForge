"""Capture 11 authentic full-resolution screenshots of the KubeForge Portal and GitHub repo."""
from __future__ import annotations

import functools
import http.server
import socketserver
import threading
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs/images/raw/real_portal"
PROXY = "http://127.0.0.1:17890"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        pass


def start_server() -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def wait_idle(page, sec: float = 1.0) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    time.sleep(sec)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    httpd, port = start_server()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # Local portal context (no proxy needed)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
            page = ctx.new_page()

            # 1. Home overview
            page.goto(f"{base}/#home", wait_until="domcontentloaded")
            wait_idle(page, 1.2)
            page.screenshot(path=str(OUT_DIR / "00e_real_portal_home.png"))
            print("SAVED 00e_real_portal_home.png", flush=True)

            # 2. Vol 00 + #panoModal opened on traffic flow + kubeforge-go selected
            page.goto(f"{base}/#course", wait_until="domcontentloaded")
            wait_idle(page, 0.8)
            page.evaluate("() => { if (typeof openVol === 'function') openVol('00'); }")
            wait_idle(page, 0.9)
            page.evaluate("""() => {
                if (typeof openPanoModal === 'function') openPanoModal('traffic');
                if (typeof selectNode === 'function') selectNode('go');
            }""")
            time.sleep(0.8)
            page.screenshot(path=str(OUT_DIR / "00f_real_pano_modal.png"))
            print("SAVED 00f_real_pano_modal.png", flush=True)
            page.evaluate("() => { if (typeof closePanoModal === 'function') closePanoModal(); }")
            time.sleep(0.3)

            # 3. Shydoc 3-column sticky reader (Vol 06 scrolled to Mermaid/YAML)
            page.evaluate("() => { if (typeof openVol === 'function') openVol('06'); }")
            wait_idle(page, 0.8)
            page.evaluate("""() => {
                const svg = document.querySelector('#docBody .mmd-box, #docBody pre');
                if (svg) svg.scrollIntoView({block: 'center'});
                else window.scrollTo(0, 1800);
            }""")
            time.sleep(0.6)
            page.screenshot(path=str(OUT_DIR / "00g_real_sticky_reader.png"))
            print("SAVED 00g_real_sticky_reader.png", flush=True)

            # 4. Interview bank filter (CNI 网络与 Ceph 存储)
            page.evaluate("() => { if (typeof switchView === 'function') switchView('interview'); }")
            wait_idle(page, 0.8)
            page.evaluate("""() => {
                const pills = Array.from(document.querySelectorAll('#ivDomains button, .iv-pill, [data-domain]'));
                const hit = pills.find(el => el.textContent.includes('CNI'));
                if (hit) hit.click();
            }""")
            time.sleep(0.6)
            page.screenshot(path=str(OUT_DIR / "23g_real_interview_filter.png"))
            print("SAVED 23g_real_interview_filter.png", flush=True)

            # 5. Interview bank self-test mask (enable mask, reveal 1st card, leave 2nd blurred)
            page.evaluate("""() => {
                const pills = Array.from(document.querySelectorAll('#ivDomains button, .iv-pill, [data-domain]'));
                const allBtn = pills.find(el => el.textContent.includes('全部'));
                if (allBtn) allBtn.click();
                const maskBtn = document.getElementById('ivMaskBtn') || document.querySelector('[onclick*="Mask"], [id*="mask"]');
                if (maskBtn) maskBtn.click();
            }""")
            time.sleep(0.5)
            page.evaluate("""() => {
                const card = document.querySelector('.iv-card .iv-ans, .iv-ans-mask, .iv-blurred');
                if (card) card.click();
                const first = document.querySelector('.iv-card');
                if (first) first.scrollIntoView({block: 'start'});
            }""")
            time.sleep(0.4)
            page.screenshot(path=str(OUT_DIR / "23h_real_interview_mask.png"))
            print("SAVED 23h_real_interview_mask.png", flush=True)

            # 6. Ctrl+K global search modal with query "403"
            page.evaluate("() => { if (typeof switchView === 'function') switchView('course'); }")
            time.sleep(0.4)
            page.evaluate("""() => {
                if (typeof openSearchModal === 'function') openSearchModal();
                const inp = document.getElementById('searchInput') || document.querySelector('.search-modal input, #cmdInput');
                if (inp) { inp.value = '403'; inp.dispatchEvent(new Event('input', {bubbles: true})); }
            }""")
            time.sleep(0.6)
            page.screenshot(path=str(OUT_DIR / "23i_real_ctrl_k_search.png"))
            print("SAVED 23i_real_ctrl_k_search.png", flush=True)
            page.keyboard.press("Escape")
            time.sleep(0.3)

            # 7. Sizing calculator & 1+1+2 node placement
            page.evaluate("() => { if (typeof switchView === 'function') switchView('sizing'); }")
            wait_idle(page, 0.8)
            page.screenshot(path=str(OUT_DIR / "23j_real_sizing_calc.png"))
            print("SAVED 23j_real_sizing_calc.png", flush=True)

            # 8. Architecture 5 flows view (#arch)
            page.evaluate("() => { if (typeof switchView === 'function') switchView('arch'); }")
            wait_idle(page, 0.8)
            page.evaluate("""() => {
                const btns = Array.from(document.querySelectorAll('.flow-tab, [data-flow]'));
                const hit = btns.find(b => b.dataset.flow === 'traffic' || b.textContent.includes('流量'));
                if (hit) hit.click();
            }""")
            time.sleep(0.7)
            page.screenshot(path=str(OUT_DIR / "23k_real_arch_flows.png"))
            print("SAVED 23k_real_arch_flows.png", flush=True)

            # 9. Vol 23 STAR resume templates
            page.evaluate("() => { if (typeof switchView === 'function') switchView('course'); if (typeof openVol === 'function') openVol('23'); }")
            wait_idle(page, 0.9)
            page.evaluate("""() => {
                const hs = Array.from(document.querySelectorAll('#docBody h2, #docBody h3'));
                const hit = hs.find(h => h.textContent.includes('STAR') || h.textContent.includes('简历'));
                if (hit) hit.scrollIntoView({block: 'start'});
            }""")
            time.sleep(0.5)
            page.screenshot(path=str(OUT_DIR / "23l_real_resume_star.png"))
            print("SAVED 23l_real_resume_star.png", flush=True)
            ctx.close()

            # GitHub public pages context (via local proxy)
            gctx = browser.new_context(
                viewport={"width": 1440, "height": 900},
                device_scale_factor=1.5,
                proxy={"server": PROXY},
            )
            gpage = gctx.new_page()
            gpage.goto("https://github.com/shiranzby/KubeForge/blob/main/docs/postmortems/01-three-core-faults.md", wait_until="domcontentloaded", timeout=30000)
            wait_idle(gpage, 2.0)
            gpage.screenshot(path=str(OUT_DIR / "10o_real_github_postmortem.png"))
            print("SAVED 10o_real_github_postmortem.png", flush=True)

            gpage.goto("https://github.com/shiranzby/KubeForge", wait_until="domcontentloaded", timeout=30000)
            wait_idle(gpage, 2.0)
            gpage.screenshot(path=str(OUT_DIR / "11p_real_github_repo.png"))
            print("SAVED 11p_real_github_repo.png", flush=True)
            gctx.close()

            browser.close()
    finally:
        httpd.shutdown()
    print("PORTAL_CAPTURES_DONE", flush=True)


if __name__ == "__main__":
    main()
