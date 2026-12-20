#!/usr/bin/env python3
"""Comprehensive headless Chrome CDP verification of KubeForge portal across all 12 UX directives and all 24 volumes."""
from __future__ import annotations

import base64
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def find_free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class CDPClient:
    def __init__(self, ws_url: str):
        u = urlparse(ws_url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=25)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\n"
            f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        self.next_id = 1
        self.events: list[dict] = []

    def send(self, method: str, params: dict | None = None) -> dict:
        cid = self.next_id
        self.next_id += 1
        payload = json.dumps({"id": cid, "method": method, "params": params or {}}).encode()
        hdr = bytearray([0x81])
        n = len(payload)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr.extend(struct.pack("!H", n))
        else:
            hdr.append(0x80 | 127)
            hdr.extend(struct.pack("!Q", n))
        mask = os.urandom(4)
        hdr.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(hdr) + masked)
        while True:
            msg = json.loads(self._recv())
            if msg.get("id") == cid:
                return msg
            self.events.append(msg)

    def _recv(self) -> str:
        def recvn(k: int) -> bytes:
            d = b""
            while len(d) < k:
                chunk = self.sock.recv(k - len(d))
                if not chunk:
                    raise EOFError
                d += chunk
            return d

        b1, b2 = recvn(2)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack("!H", recvn(2))[0]
        elif n == 127:
            n = struct.unpack("!Q", recvn(8))[0]
        return recvn(n).decode("utf-8", errors="replace")

    def eval(self, js: str):
        r = self.send("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
        if r.get("result", {}).get("exceptionDetails"):
            raise RuntimeError(f"JS exception in eval: {r['result']['exceptionDetails']}")
        return r.get("result", {}).get("result", {}).get("value")

    def close(self):
        self.sock.close()


def attach_cdp(port: int, match_str: str = "index.html") -> str:
    for _ in range(60):
        time.sleep(0.25)
        try:
            tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=3).read().decode())
            for tab in tabs:
                if tab.get("type") == "page" and match_str in tab.get("url", ""):
                    return tab["webSocketDebuggerUrl"]
        except Exception:
            pass
    raise RuntimeError("Could not attach to headless Chrome CDP")


def set_vp(cdp: CDPClient, w: int, h: int, mobile: bool = False):
    cdp.send("Emulation.setDeviceMetricsOverride", {
        "width": w, "height": h, "deviceScaleFactor": 2 if mobile else 1, "mobile": mobile,
    })
    time.sleep(0.22)


def main() -> int:
    http_port = find_free_port()
    cdp_port = find_free_port()
    prof = ROOT / "scratch" / "cdp_prof_qa"
    shutil.rmtree(prof, ignore_errors=True)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(ROOT), **kw)
        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", http_port), QuietHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    url = f"http://127.0.0.1:{http_port}/index.html#home"
    proc = subprocess.Popen(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
         f"--remote-debugging-port={cdp_port}", "--window-size=1440,900",
         f"--user-data-dir={prof}", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        ws = attach_cdp(cdp_port)
        cdp = CDPClient(ws)
        cdp.send("Runtime.enable")
        cdp.send("Network.enable")
        time.sleep(2.0)

        # 1. Capture fresh 1440x900 desktop homepage preview (light clean #2563eb)
        set_vp(cdp, 1440, 900)
        shot = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "docs" / "portal-preview.png").write_bytes(base64.b64decode(shot["result"]["data"]))

        # 2. Verify #home metrics, bundles, zero legacy cards
        home_check = cdp.eval("""(() => ({
          tabs: [...document.querySelectorAll('.tn-btn')].map(b => b.dataset.view),
          mbn: [...document.querySelectorAll('.mbn-btn')].map(b => b.dataset.view),
          hasCoreCards: document.body.innerText.includes('核心主题章节直达'),
          statQs: document.getElementById('statQs')?.textContent,
          courseCount: (window.KUBEFORGE_COURSE || []).length,
          interviewCount: (window.KUBEFORGE_INTERVIEW || []).length,
          manifestCount: Object.keys(window.KUBEFORGE_MANIFESTS || {}).length,
          totalImgs: (window.KUBEFORGE_COURSE || []).reduce((s,v)=>s+v.images.length,0),
          brandBg: getComputedStyle(document.documentElement).getPropertyValue('--brand').trim(),
          hasShiranTheme: !!window.ShiranTheme,
        }))()""")
        print("HOME:", json.dumps(home_check, ensure_ascii=False))
        assert home_check["tabs"] == ["home", "arch", "sizing", "course", "interview"], home_check
        assert home_check["mbn"] == ["home", "arch", "sizing", "course", "interview"], home_check
        assert not home_check["hasCoreCards"]
        assert home_check["courseCount"] == 24 and home_check["interviewCount"] >= 250
        assert home_check["manifestCount"] >= 100
        assert home_check["brandBg"].lower() == "#2563eb", home_check
        assert home_check["hasShiranTheme"], "ShiranTheme v5.0 failed to load"

        # 3. Orthogonal Light/Dark x Paper matrix check
        theme_check = cdp.eval("""(async () => {
          const pBtn = document.getElementById('paperToggleBtn');
          pBtn.click();
          const s1 = { theme: document.documentElement.dataset.theme, paper: document.documentElement.dataset.paper };
          const bgPaperLight = getComputedStyle(document.body).backgroundColor;
          // Toggle Dark via ShiranTheme / theme-button
          const tb = document.getElementById('kfThemeBtn');
          tb.click();
          await new Promise(r => setTimeout(r, 120));
          const s2 = { theme: document.documentElement.dataset.theme, paper: document.documentElement.dataset.paper };
          const bgPaperDark = getComputedStyle(document.body).backgroundColor;
          // Turn paper off while keeping dark
          pBtn.click();
          const s3 = { theme: document.documentElement.dataset.theme, paper: document.documentElement.dataset.paper };
          const bgCleanDark = getComputedStyle(document.body).backgroundColor;
          // Reset back to Light + clean
          tb.click();
          await new Promise(r => setTimeout(r, 120));
          const s4 = { theme: document.documentElement.dataset.theme, paper: document.documentElement.dataset.paper };
          return { s1, s2, s3, s4, bgPaperLight, bgPaperDark, bgCleanDark };
        })()""")
        print("THEME MATRIX:", json.dumps(theme_check, ensure_ascii=False))
        assert theme_check["s1"]["paper"] == "true" and theme_check["s1"]["theme"] == "light", theme_check
        assert theme_check["s2"]["paper"] == "true" and theme_check["s2"]["theme"] == "dark", theme_check
        assert theme_check["s3"]["paper"] == "false" and theme_check["s3"]["theme"] == "dark", theme_check
        assert theme_check["s4"]["paper"] == "false" and theme_check["s4"]["theme"] == "light", theme_check
        assert theme_check["bgPaperLight"] != theme_check["bgPaperDark"] != theme_check["bgCleanDark"], theme_check

        # 4. Unified 880px breakpoint (ZERO dead-nav gap) + fluid full-width container check
        set_vp(cdp, 900, 800)
        v900 = cdp.eval("""(() => ({
          topNav: getComputedStyle(document.getElementById('topNav')).display,
          mbn: getComputedStyle(document.getElementById('mobileBottomNav')).display,
          scrollW: document.documentElement.scrollWidth,
        }))()""")
        set_vp(cdp, 850, 800)
        v850 = cdp.eval("""(() => ({
          topNav: getComputedStyle(document.getElementById('topNav')).display,
          mbn: getComputedStyle(document.getElementById('mobileBottomNav')).display,
          scrollW: document.documentElement.scrollWidth,
        }))()""")
        set_vp(cdp, 2560, 1440)
        v2560 = cdp.eval("""(() => ({
          containerW: Math.round(document.getElementById('mainContainer').getBoundingClientRect().width),
          innerW: window.innerWidth,
        }))()""")
        print("NAV 900/850 & FLUID 2560:", v900, v850, v2560)
        assert v900["topNav"] != "none" and v900["mbn"] == "none" and v900["scrollW"] <= 901, v900
        assert v850["topNav"] == "none" and v850["mbn"] != "none" and v850["scrollW"] <= 851, v850
        assert v2560["containerW"] >= 2400, f"Container still locked by max-width: {v2560}"

        # 5. #v-arch equal-height alignment + 5 illustrated flow cards + zero kubeadm block
        set_vp(cdp, 1440, 900)
        arch = cdp.eval("""(async () => {
          switchView('arch');
          await new Promise(r => setTimeout(r, 150));
          const c = document.getElementById('archCanvasCard').getBoundingClientRect();
          const i = document.getElementById('inspectorBox').getBoundingClientRect();
          return {
            nodes: document.querySelectorAll('#panoSvg .node').length,
            canvasTop: Math.round(c.top), canvasH: Math.round(c.height),
            insTop: Math.round(i.top), insH: Math.round(i.height),
            flowCards: document.querySelectorAll('#flowCardsBox .df-card').length,
            hasKubeadmSection: document.getElementById('v-arch').innerText.includes('本地 kubeadm'),
          };
        })()""")
        print("ARCH:", arch)
        assert arch["nodes"] == 33 and arch["flowCards"] == 5 and not arch["hasKubeadmSection"], arch
        assert abs(arch["canvasTop"] - arch["insTop"]) <= 2, arch
        assert abs(arch["canvasH"] - arch["insH"]) <= 3, arch
        shot_arch = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "arch-qa.png").write_bytes(base64.b64decode(shot_arch["result"]["data"]))

        # 6. #v-sizing 3 subtabs + host filter + card/table toggle + kubeadm migration workbench
        sizing = cdp.eval("""(async () => {
          switchView('sizing');
          await new Promise(r => setTimeout(r, 120));
          const cardsInit = document.querySelectorAll('#placementMount .comp-group').length;
          const cardItems = document.querySelectorAll('#placementMount .ccard').length;
          setPlaceMode('table');
          const rows = document.querySelectorAll('#placementMount .place-tbl tbody tr').length;
          setPlaceMode('cards');
          document.querySelector('#sizingSubtabs [data-stab="calc"]').click();
          await new Promise(r => setTimeout(r, 80));
          const calcActive = document.getElementById('sp-calc').classList.contains('active');
          const has64 = document.getElementById('v-sizing').innerText.includes('64G');
          document.querySelector('#sizingSubtabs [data-stab="migrate"]').click();
          await new Promise(r => setTimeout(r, 80));
          const migActive = document.getElementById('sp-migrate').classList.contains('active');
          const migSteps = document.querySelectorAll('#migNavList button').length;
          return { cardsInit, cardItems, rows, calcActive, has64, migActive, migSteps };
        })()""")
        print("SIZING:", sizing)
        assert sizing["cardsInit"] >= 4 and sizing["cardItems"] >= 12 and sizing["rows"] >= 10 and not sizing["has64"], sizing
        assert sizing["calcActive"] and sizing["migActive"] and sizing["migSteps"] == 8, sizing

        # 7. #courseLib single-row filter-bar at 1440px
        filter_bar = cdp.eval("""(async () => {
          switchView('course');
          backToCourseCatalog();
          await new Promise(r => setTimeout(r, 120));
          const fb = document.querySelector('#courseLib .filter-bar');
          const pills = document.getElementById('phasePills').getBoundingClientRect();
          const right = fb.querySelector('.filter-right').getBoundingClientRect();
          return {
            fbH: Math.round(fb.getBoundingClientRect().height),
            pillsCy: Math.round(pills.top + pills.height / 2),
            rightCy: Math.round(right.top + right.height / 2),
            listRows: document.querySelectorAll('#courseGrid .dir-row').length,
          };
        })()""")
        print("FILTER BAR:", filter_bar)
        assert filter_bar["listRows"] == 24, filter_bar
        assert abs(filter_bar["pillsCy"] - filter_bar["rightCy"]) <= 8, f"filter-bar wrapped into multiple rows: {filter_bar}"

        # 8. Ctrl+K palette (all 24 vols when empty; <mark class="cmd-hit"> on "docker")
        cmdk = cdp.eval("""(async () => {
          document.getElementById('openCmdBtn').click();
          await new Promise(r => setTimeout(r, 100));
          const emptyCount = document.querySelectorAll('#cmdList .cmd-item').length;
          const inp = document.getElementById('cmdInput');
          inp.value = 'docker';
          inp.dispatchEvent(new Event('input', { bubbles: true }));
          await new Promise(r => setTimeout(r, 180));
          const hitItems = document.querySelectorAll('#cmdList .cmd-item').length;
          const marks = document.querySelectorAll('#cmdList mark.cmd-hit').length;
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
          await new Promise(r => setTimeout(r, 100));
          return { emptyCount, hitItems, marks };
        })()""")
        print("CTRL+K:", cmdk)
        assert cmdk["emptyCount"] >= 24 and cmdk["hitItems"] >= 5 and cmdk["marks"] >= 3, cmdk

        # 9. Edge-pinned 3-col reader at 1920x1080 & 2560x1440 + #panoModal + #fileDrawer + inline nav
        for vw, vh in [(1920, 1080), (2560, 1440)]:
            set_vp(cdp, vw, vh)
            pin = cdp.eval("""(async () => {
              openVolume('00');
              await new Promise(r => setTimeout(r, 250));
              window.scrollTo({ top: 1800, behavior: 'instant' });
              await new Promise(r => setTimeout(r, 80));
              const lr = document.getElementById('book-chapter-nav').getBoundingClientRect();
              const rr = document.getElementById('book-reader-context').getBoundingClientRect();
              const cin = document.querySelector('.chapter-inline-nav');
              const links = cin ? [...cin.querySelectorAll('a')].map(a => Math.round(a.getBoundingClientRect().top)) : [];
              return { innerW: window.innerWidth, leftX: Math.round(lr.left), rightEdge: Math.round(rr.right), leftTop: Math.round(lr.top), rightTop: Math.round(rr.top), cinTops: links };
            })()""")
            print(f"PIN {vw}:", pin)
            assert pin["leftX"] <= 24, f"TOC not flush left at {vw}: {pin}"
            assert pin["rightEdge"] >= pin["innerW"] - 24, f"Outline not flush right at {vw}: {pin}"
            assert 50 <= pin["leftTop"] <= 150 and 50 <= pin["rightTop"] <= 150, pin

        # Inline prev/next single-row check on vol 05 at 1440px + #panoModal scroll restore + #fileDrawer
        set_vp(cdp, 1440, 900)
        reader_fx = cdp.eval("""(async () => {
          openVolume('05');
          await new Promise(r => setTimeout(r, 260));
          const cinLinks = [...document.querySelectorAll('.chapter-inline-nav a')];
          const tops = cinLinks.map(a => Math.round(a.getBoundingClientRect().top));
          const rnavLinks = [...document.querySelectorAll('#readerNav a, #readerNav button')].map(a => Math.round(a.getBoundingClientRect().top));
          openFileDrawer('docs/artifacts-and-manifests.md');
          await new Promise(r => setTimeout(r, 150));
          const fdOpen = document.getElementById('fileDrawerMask').classList.contains('open');
          const fdLen = (document.getElementById('fdBody')?.innerText || '').length;
          closeFileDrawer();
          await new Promise(r => setTimeout(r, 100));
          window.scrollTo({ top: 1500, behavior: 'instant' });
          const sy0 = Math.round(window.scrollY);
          openPanoModal('traffic');
          await new Promise(r => setTimeout(r, 120));
          const modalOpen = document.getElementById('panoModal').classList.contains('open');
          closePanoModal();
          await new Promise(r => setTimeout(r, 120));
          const sy1 = Math.round(window.scrollY);
          return { cinCount: cinLinks.length, cinTops: tops, rnavTops: rnavLinks, fdOpen, fdLen, modalOpen, sy0, sy1 };
        })()""")
        print("READER FX:", reader_fx)
        assert reader_fx["cinCount"] >= 2 and reader_fx["cinCount"] % 2 == 0 and abs(reader_fx["cinTops"][0] - reader_fx["cinTops"][1]) <= 4, reader_fx
        if reader_fx["cinCount"] == 4:
            assert abs(reader_fx["cinTops"][2] - reader_fx["cinTops"][3]) <= 4, reader_fx
        assert reader_fx["fdOpen"] and reader_fx["fdLen"] > 200, reader_fx
        assert reader_fx["modalOpen"] and abs(reader_fx["sy0"] - reader_fx["sy1"]) <= 2, reader_fx

        # Capture 1920x1080 edge-pinned reader in Dark + Paper mode AND #courseLib filter bar screenshot
        set_vp(cdp, 1440, 900)
        cdp.eval("switchView('course'); backToCourseCatalog();")
        time.sleep(0.2)
        shot_fb = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "catalog-qa.png").write_bytes(base64.b64decode(shot_fb["result"]["data"]))

        set_vp(cdp, 1920, 1080)
        cdp.eval("openVolume('00'); document.getElementById('paperToggleBtn').click(); document.getElementById('kfThemeBtn').click();")
        time.sleep(0.95)
        shot_dp = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "reader-1920-dark-paper-qa.png").write_bytes(base64.b64decode(shot_dp["result"]["data"]))
        # Restore Light + Clean
        cdp.eval("document.getElementById('paperToggleBtn').click(); document.getElementById('kfThemeBtn').click();")
        time.sleep(0.75)

        # 10. Audit ALL 24 volumes (00..23): 0 Mermaid fallbacks, 0 raw blockquote leaks, exact prev/next adjacency, no ** in TOC
        all_vols = cdp.eval("""(async () => {
          const issues = [];
          const list = window.KUBEFORGE_COURSE;
          for (let idx = 0; idx < list.length; idx++) {
            const v = list[idx];
            openVolume(v.num);
            await new Promise(r => setTimeout(r, 80));
            const badMermaid = [...document.querySelectorAll('#readerBody .mermaid-card')].filter(el => el.innerText.includes('图表渲染失败') || !el.querySelector('svg')).length;
            const bqText = [...document.querySelectorAll('#readerBody blockquote')].map(b => b.innerText).join('\\n');
            const rawPipe = bqText.includes('| --- |') || bqText.includes('|---|');
            const rawGt = /(^|\\n)\\s*&gt;\\s/.test(bqText);
            const brokenRepoChip = [...document.querySelectorAll('#readerBody .repo-ref')].filter(el => el.tagName === 'SPAN' && !el.onclick && !el.getAttribute('onclick')).length;
            const totalMermaid = document.querySelectorAll('#readerBody .mermaid-card svg').length;
            const navs = document.querySelectorAll('#readerBody .chapter-inline-nav');
            const prevA = navs[0]?.querySelector('a.cin-prev');
            const nextA = navs[0]?.querySelector('a.cin-next');
            const expPrev = idx === 0 ? null : '#vol-' + String(idx - 1).padStart(2, '0');
            const expNext = idx === list.length - 1 ? null : '#vol-' + String(idx + 1).padStart(2, '0');
            const gotPrev = prevA ? prevA.getAttribute('href') : null;
            const gotNext = nextA ? nextA.getAttribute('href') : null;
            const badNav = navs.length < 1 || gotPrev !== expPrev || gotNext !== expNext;
            const tocStars = (document.getElementById('readerTocLinks')?.innerText || '').includes('**');
            if (badMermaid || rawPipe || rawGt || brokenRepoChip || badNav || tocStars) {
              issues.push({ id: v.id, badMermaid, rawPipe, rawGt, brokenRepoChip, badNav, gotPrev, expPrev, gotNext, expNext, tocStars, totalMermaid });
            }
          }
          return { count: list.length, issues };
        })()""")
        print("ALL 24 VOLUMES AUDIT:", json.dumps(all_vols, ensure_ascii=False))
        assert all_vols["count"] == 24 and len(all_vols["issues"]) == 0, all_vols

        # 11. Mobile 390x844 reader check: sticky < | 章节 大纲 | 🔍 topbar + 1/row inline nav + zero overflow
        set_vp(cdp, 390, 844, mobile=True)
        mob = cdp.eval("""(async () => {
          openVolume('05');
          await new Promise(r => setTimeout(r, 220));
          const mrh = document.getElementById('mobileReaderHead');
          const mrhStyle = mrh ? getComputedStyle(mrh).display : 'missing';
          const cinLinks = [...document.querySelectorAll('.chapter-inline-nav a')].map(a => Math.round(a.getBoundingClientRect().top));
          const scrollWReader = document.documentElement.scrollWidth;
          // Also capture mobile reader preview screenshot for review
          return { mrhStyle, cinLinks, scrollWReader };
        })()""")
        shot_m = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "mobile-reader-qa.png").write_bytes(base64.b64decode(shot_m["result"]["data"]))
        mob_home = cdp.eval("""(() => {
          switchView('home');
          return {
            scrollW: document.documentElement.scrollWidth,
            mbnCount: document.querySelectorAll('#mobileBottomNav .mbn-btn').length,
          };
        })()""")
        print("MOBILE 390px:", mob, mob_home)
        assert mob["mrhStyle"] != "none" and mob["scrollWReader"] <= 391, mob
        assert len(mob["cinLinks"]) >= 2 and mob["cinLinks"][1] > mob["cinLinks"][0] + 10, f"Mobile inline nav not stacked 1/row: {mob}"
        assert mob_home["scrollW"] <= 391 and mob_home["mbnCount"] == 5, mob_home

        # Runtime console exceptions / failed HTTP requests
        errs = [e for e in cdp.events if e.get("method") == "Runtime.exceptionThrown"]
        bad_http = [
            (e["params"]["response"]["url"], e["params"]["response"]["status"])
            for e in cdp.events
            if e.get("method") == "Network.responseReceived" and e["params"]["response"]["status"] >= 400
        ]
        print("JS_EXCEPTIONS:", len(errs), "BAD_HTTP:", bad_http)
        assert len(errs) == 0, errs
        assert len(bad_http) == 0, bad_http

        cdp.close()
        print("FULL 12-ITEM + 24-VOLUME CDP QA PASS!")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        srv.shutdown()
        shutil.rmtree(prof, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
