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
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        time.sleep(0.25)
        try:
            tabs = json.loads(opener.open(f"http://127.0.0.1:{port}/json", timeout=3).read().decode())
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

        # 5. #v-arch equal-height alignment + 5 full vector dataflow SVGs + zero kubeadm block + 33-node SVG text-fit check
        set_vp(cdp, 1440, 900)
        arch = cdp.eval("""(async () => {
          switchView('arch');
          await new Promise(r => setTimeout(r, 200));
          const c = document.getElementById('archCanvasCard').getBoundingClientRect();
          const i = document.getElementById('inspectorBox').getBoundingClientRect();
          const dfSvgs = [...document.querySelectorAll('#flowCardsBox .df-diagram-svg')];
          const dfBoxCounts = dfSvgs.map(s => s.querySelectorAll('rect').length);
          const evBtns = document.querySelectorAll('#flowCardsBox .df-ev-btn').length;
          const panoOverflows = [];
          document.querySelectorAll('#panoSvg .node').forEach(g => {
            const bg = g.querySelector('rect.bg');
            if (!bg) return;
            const maxX = parseFloat(bg.getAttribute('x')) + parseFloat(bg.getAttribute('width')) - 4;
            g.querySelectorAll('text').forEach(tx => {
              const bb = tx.getBBox();
              if (bb.x + bb.width > maxX + 1.5) panoOverflows.push({ id: g.dataset.id, text: tx.textContent, over: Math.round(bb.x + bb.width - maxX) });
            });
          });
          return {
            nodes: document.querySelectorAll('#panoSvg .node').length,
            canvasTop: Math.round(c.top), canvasH: Math.round(c.height),
            insTop: Math.round(i.top), insH: Math.round(i.height),
            flowCards: document.querySelectorAll('#flowCardsBox .df-card').length,
            dfSvgCount: dfSvgs.length, dfBoxCounts, evBtns,
            panoOverflows,
            hasKubeadmSection: document.getElementById('v-arch').innerText.includes('本地 kubeadm'),
          };
        })()""")
        print("ARCH:", json.dumps(arch, ensure_ascii=False))
        assert arch["nodes"] == 33 and arch["flowCards"] == 5 and arch["dfSvgCount"] == 5 and not arch["hasKubeadmSection"], arch
        assert all(cnt >= 5 for cnt in arch["dfBoxCounts"]), arch
        assert abs(arch["canvasTop"] - arch["insTop"]) <= 2, arch
        assert abs(arch["canvasH"] - arch["insH"]) <= 3, arch
        if arch["panoOverflows"]:
            print("WARN/OVERFLOW IN PANO SVG:", arch["panoOverflows"])
        cdp.eval("document.getElementById('flowCardsBox').scrollIntoView({behavior:'instant', block:'start'});")
        time.sleep(0.25)
        shot_df = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "qa-dataflows.png").write_bytes(base64.b64decode(shot_df["result"]["data"]))

        # 6. #v-sizing 3 subtabs + sliding pill + draggable K8s topology graph + cards/table + kubeadm migration
        sizing = cdp.eval("""(async () => {
          switchView('sizing');
          setSizingTab('topology');
          setPlaceMode('graph');
          await new Promise(r => setTimeout(r, 260));
          const topoNodes = document.querySelectorAll('#topoSvg .topo-node').length;
          const topoEdges = document.querySelectorAll('#topoSvg .topo-edge').length;
          // Drag test on t-gosvc (+80px, +45px) via PointerEvent
          const svg = document.getElementById('topoSvg');
          const nd = svg.querySelector('.topo-node[data-tid="t-gosvc"]');
          const beforeT = nd.getAttribute('transform');
          const beforeEdge = svg.querySelector('.topo-edge[data-from="t-gosvc"]')?.getAttribute('d');
          const r = nd.getBoundingClientRect();
          const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
          nd.dispatchEvent(new PointerEvent('pointerdown', { clientX: cx, clientY: cy, bubbles: true, pointerId: 1 }));
          nd.dispatchEvent(new PointerEvent('pointermove', { clientX: cx + 80, clientY: cy + 45, bubbles: true, pointerId: 1 }));
          nd.dispatchEvent(new PointerEvent('pointerup', { clientX: cx + 80, clientY: cy + 45, bubbles: true, pointerId: 1 }));
          await new Promise(r => setTimeout(r, 80));
          const afterT = nd.getAttribute('transform');
          const afterEdge = svg.querySelector('.topo-edge[data-from="t-gosvc"]')?.getAttribute('d');
          document.getElementById('topoResetBtn').click();
          await new Promise(r => setTimeout(r, 80));
          const resetT = svg.querySelector('.topo-node[data-tid="t-gosvc"]')?.getAttribute('transform');

          // Sliding pill check across 3 #sizingSubtabs
          const sl = document.getElementById('sizingSubSlider');
          const getX = () => sl.style.transform;
          const x0 = getX();
          setPlaceMode('cards');
          await new Promise(r => setTimeout(r, 80));
          const cardsInit = document.querySelectorAll('#placementMount .comp-group').length;
          const cardItems = document.querySelectorAll('#placementMount .ccard').length;
          setPlaceMode('table');
          const rows = document.querySelectorAll('#placementMount .place-tbl tbody tr').length;
          setPlaceMode('graph');

          document.querySelector('#sizingSubtabs [data-stab="calc"]').click();
          await new Promise(r => setTimeout(r, 120));
          const x1 = getX();
          const calcActive = document.getElementById('sp-calc').classList.contains('active');
          const has64 = document.getElementById('v-sizing').innerText.includes('64G');
          document.querySelector('#sizingSubtabs [data-stab="migrate"]').click();
          await new Promise(r => setTimeout(r, 120));
          const x2 = getX();
          const migActive = document.getElementById('sp-migrate').classList.contains('active');
          const migSteps = document.querySelectorAll('#migNavList button').length;
          document.querySelector('#sizingSubtabs [data-stab="topology"]').click();
          await new Promise(r => setTimeout(r, 200));
          return { topoNodes, topoEdges, beforeT, afterT, resetT, edgeMoved: beforeEdge !== afterEdge, x0, x1, x2, cardsInit, cardItems, rows, calcActive, has64, migActive, migSteps };
        })()""")
        print("SIZING & TOPO:", json.dumps(sizing, ensure_ascii=False))
        assert sizing["topoNodes"] >= 20 and sizing["topoEdges"] >= 24, sizing
        assert sizing["beforeT"] != sizing["afterT"] and sizing["edgeMoved"] and sizing["resetT"] == sizing["beforeT"], sizing
        assert sizing["x0"] != sizing["x1"] and sizing["x1"] != sizing["x2"], sizing
        assert sizing["cardsInit"] >= 4 and sizing["cardItems"] >= 12 and sizing["rows"] >= 10 and not sizing["has64"], sizing
        assert sizing["calcActive"] and sizing["migActive"] and sizing["migSteps"] == 8, sizing
        shot_topo = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "qa-topology.png").write_bytes(base64.b64decode(shot_topo["result"]["data"]))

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

        # Desktop collapsible sidebars + toolbar alignment + font-size + #fileDrawer + #panoModal
        set_vp(cdp, 1440, 900)
        reader_fx = cdp.eval("""(async () => {
          openVolume('05');
          await new Promise(r => setTimeout(r, 260));
          const cinLinks = [...document.querySelectorAll('.chapter-inline-nav a')];
          const tops = cinLinks.map(a => Math.round(a.getBoundingClientRect().top));
          const rnavLinks = [...document.querySelectorAll('#readerNav a, #readerNav button')].map(a => Math.round(a.getBoundingClientRect().top));
          // Toolbar height & top alignment on desktop
          const bSearch = document.querySelector('.brt-search').getBoundingClientRect();
          const bSel = document.querySelector('#courseReader .cselect-btn').getBoundingClientRect();
          const bExp = document.getElementById('exportMdBtn').getBoundingClientRect();
          // Desktop sidebar collapse toggle
          const lay = document.querySelector('.book-chapter-layout');
          document.getElementById('toggleTocSidebarBtn').click();
          const tocCol = lay.classList.contains('toc-collapsed');
          document.getElementById('toggleOutlineSidebarBtn').click();
          const outCol = lay.classList.contains('outline-collapsed');
          document.getElementById('toggleTocSidebarBtn').click();
          document.getElementById('toggleOutlineSidebarBtn').click();
          // File drawer check
          openFileDrawer('docs/artifacts-and-manifests.md');
          await new Promise(r => setTimeout(r, 240));
          const fdOpen = document.getElementById('fileDrawerMask').classList.contains('open');
          const fdLen = (document.getElementById('fdBody')?.innerText || '').length;
          const fdLeft1440 = Math.round(document.querySelector('.file-drawer').getBoundingClientRect().left);
          closeFileDrawer();
          await new Promise(r => setTimeout(r, 150));
          window.scrollTo({ top: 1500, behavior: 'instant' });
          const sy0 = Math.round(window.scrollY);
          openPanoModal('traffic');
          await new Promise(r => setTimeout(r, 150));
          const modalOpen = document.getElementById('panoModal').classList.contains('open');
          const frame = document.getElementById('svgFrame');
          const panoHScroll1440 = frame.scrollWidth - frame.clientWidth;
          closePanoModal();
          await new Promise(r => setTimeout(r, 140));
          const sy1 = Math.round(window.scrollY);
          return {
            cinCount: cinLinks.length, cinTops: tops, rnavTops: rnavLinks,
            dAlign: { sH: Math.round(bSearch.height), selH: Math.round(bSel.height), expH: Math.round(bExp.height), selTop: Math.round(bSel.top), expTop: Math.round(bExp.top) },
            tocCol, outCol, fdOpen, fdLen, fdLeft1440, modalOpen, panoHScroll1440, sy0, sy1
          };
        })()""")
        print("READER FX:", reader_fx)
        assert reader_fx["cinCount"] >= 2 and reader_fx["cinCount"] % 2 == 0 and abs(reader_fx["cinTops"][0] - reader_fx["cinTops"][1]) <= 4, reader_fx
        if reader_fx["cinCount"] == 4:
            assert abs(reader_fx["cinTops"][2] - reader_fx["cinTops"][3]) <= 4, reader_fx
        assert abs(reader_fx["dAlign"]["selH"] - reader_fx["dAlign"]["expH"]) <= 1, reader_fx
        assert abs(reader_fx["dAlign"]["selTop"] - reader_fx["dAlign"]["expTop"]) <= 1, reader_fx
        assert reader_fx["tocCol"] and reader_fx["outCol"], reader_fx
        assert reader_fx["fdOpen"] and reader_fx["fdLen"] > 200 and reader_fx["fdLeft1440"] >= 400, reader_fx
        assert reader_fx["modalOpen"] and reader_fx["panoHScroll1440"] <= 2 and abs(reader_fx["sy0"] - reader_fx["sy1"]) <= 2, reader_fx

        # 780x900 narrow window check: #panoModal 2x3 tabs slider visible & ZERO horizontal scroll! + #fileDrawer left gap at 820px!
        set_vp(cdp, 780, 900)
        p780 = cdp.eval("""(async () => {
          openVolume('02');
          await new Promise(r => setTimeout(r, 150));
          openPanoModal('all');
          await new Promise(r => setTimeout(r, 600));
          const sl = document.getElementById('flowSlider').getBoundingClientRect();
          const act = document.querySelector('#flowTabs .ftab.active').getBoundingClientRect();
          const slStyle = getComputedStyle(document.getElementById('flowSlider'));
          const fr = document.getElementById('svgFrame');
          return {
            slDisp: slStyle.display, slOp: slStyle.opacity, slW: Math.round(sl.width), slH: Math.round(sl.height),
            actW: Math.round(act.width), actH: Math.round(act.height), actLeft: Math.round(act.left), slLeft: Math.round(sl.left),
            hScroll: fr.scrollWidth - fr.clientWidth
          };
        })()""")
        print("PANO MODAL 780px:", p780)
        assert p780["slDisp"] != "none" and float(p780["slOp"]) > 0.5 and abs(p780["slW"] - p780["actW"]) <= 2 and abs(p780["slLeft"] - p780["actLeft"]) <= 2, p780
        assert p780["hScroll"] <= 2, f"Panorama still scrolls horizontally at 780px: {p780}"
        shot_pm = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "qa-pano-modal-780.png").write_bytes(base64.b64decode(shot_pm["result"]["data"]))
        cdp.eval("closePanoModal();")

        set_vp(cdp, 820, 900)
        fd820 = cdp.eval("""(async () => {
          openFileDrawer('docs/artifacts-and-manifests.md');
          await new Promise(r => setTimeout(r, 380));
          const left = Math.round(document.querySelector('.file-drawer').getBoundingClientRect().left);
          const el = document.elementFromPoint(30, 400);
          return { left, maskHit: el && el.id === 'fileDrawerMask', innerW: window.innerWidth };
        })()""")
        shot_fd = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "qa-drawer-820.png").write_bytes(base64.b64decode(shot_fd["result"]["data"]))
        fd_closed = cdp.eval("""(async () => {
          const m = document.getElementById('fileDrawerMask');
          m.dispatchEvent(new PointerEvent('pointerdown', { clientX: 30, clientY: 400, bubbles: true }));
          m.dispatchEvent(new PointerEvent('pointerup', { clientX: 30, clientY: 400, bubbles: true }));
          await new Promise(r => setTimeout(r, 200));
          return !m.classList.contains('open');
        })()""")
        print("FILE DRAWER 820px:", fd820, "CLOSED_BY_BACKDROP:", fd_closed)
        assert fd820["left"] >= 180 and fd820["maskHit"] and fd_closed, (fd820, fd_closed)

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

        # 11. Scrolled mobile / 175%-zoom / tablet drawer regression gate (with desktop sidebars pre-collapsed!)
        set_vp(cdp, 1440, 900)
        cdp.eval("""(async () => {
          openVolume('00');
          await new Promise(r => setTimeout(r, 200));
          const lay = document.querySelector('.book-chapter-layout');
          if (!lay.classList.contains('toc-collapsed')) document.getElementById('toggleTocSidebarBtn').click();
          if (!lay.classList.contains('outline-collapsed')) document.getElementById('toggleOutlineSidebarBtn').click();
          await new Promise(r => setTimeout(r, 80));
        })()""")

        for vw, vh, is_mob, save_shots in [(680, 900, False, True), (390, 844, True, False)]:
            set_vp(cdp, vw, vh, mobile=is_mob)
            drw_ch = cdp.eval("""(async () => {
              openVolume('00');
              await new Promise(r => setTimeout(r, 260));
              window.scrollTo({ top: 1400, behavior: 'instant' });
              await new Promise(r => setTimeout(r, 150));
              const cvCount = document.querySelectorAll('[data-shiran-cv]').length;
              const mainCv = getComputedStyle(document.getElementById('mainContainer')).contentVisibility;
              const syBefore = Math.round(window.scrollY);
              document.getElementById('mrhChaptersBtn').click();
              await new Promise(r => setTimeout(r, 380));
              const nav = document.getElementById('book-chapter-nav');
              const nr = nav.getBoundingClientRect();
              const hit = document.elementFromPoint(120, 260);
              const chCount = nav.querySelectorAll('.chapter-link').length;
              return {
                cvCount, mainCv, syBefore, syAfter: Math.round(window.scrollY),
                top: Math.round(nr.top), left: Math.round(nr.left), w: Math.round(nr.width), h: Math.round(nr.height),
                hitInside: !!(hit && nav.contains(hit)), hitTag: hit ? hit.tagName + '#' + hit.id : 'null',
                chCount, op: getComputedStyle(nav).opacity, vis: getComputedStyle(nav).visibility,
              };
            })()""")
            print(f"DRAWER CHAPTERS {vw}x{vh}:", drw_ch)
            assert drw_ch["cvCount"] == 0 and drw_ch["mainCv"] == "visible", drw_ch
            assert 56 <= drw_ch["top"] <= 62 and drw_ch["left"] == 0 and drw_ch["w"] >= 240 and drw_ch["h"] >= 400, drw_ch
            assert drw_ch["hitInside"] and drw_ch["chCount"] == 24 and float(drw_ch["op"]) >= 0.99 and drw_ch["vis"] == "visible", drw_ch
            if save_shots:
                shot_mc = cdp.send("Page.captureScreenshot", {"format": "png"})
                (ROOT / "scratch" / "qa-mobile-chapters-scrolled.png").write_bytes(base64.b64decode(shot_mc["result"]["data"]))

            # 1-tap switch directly from Chapters to Outline while Chapters drawer is still open!
            drw_out = cdp.eval("""(async () => {
              document.getElementById('mrhOutlineBtn').click();
              await new Promise(r => setTimeout(r, 380));
              const nav = document.getElementById('book-chapter-nav');
              const ctx = document.getElementById('book-reader-context');
              const nr = nav.getBoundingClientRect();
              const cr = ctx.getBoundingClientRect();
              const hit = document.elementFromPoint(window.innerWidth - 100, 260);
              const tocLinks = ctx.querySelectorAll('#readerTocLinks a').length;
              return {
                navClosed: !nav.classList.contains('is-mobile-open') || nr.right <= 0 || getComputedStyle(nav).visibility === 'hidden',
                top: Math.round(cr.top), right: Math.round(cr.right), innerW: window.innerWidth,
                w: Math.round(cr.width), h: Math.round(cr.height),
                hitInside: !!(hit && ctx.contains(hit)), hitTag: hit ? hit.tagName + '#' + hit.id : 'null',
                tocLinks, op: getComputedStyle(ctx).opacity, vis: getComputedStyle(ctx).visibility,
              };
            })()""")
            print(f"DRAWER OUTLINE {vw}x{vh}:", drw_out)
            assert drw_out["navClosed"], drw_out
            assert 56 <= drw_out["top"] <= 62 and abs(drw_out["right"] - drw_out["innerW"]) <= 2 and drw_out["w"] >= 240 and drw_out["h"] >= 400, drw_out
            assert drw_out["hitInside"] and drw_out["tocLinks"] >= 6 and float(drw_out["op"]) >= 0.99 and drw_out["vis"] == "visible", drw_out
            if save_shots:
                shot_mo = cdp.send("Page.captureScreenshot", {"format": "png"})
                (ROOT / "scratch" / "qa-mobile-outline-scrolled.png").write_bytes(base64.b64decode(shot_mo["result"]["data"]))

            # Click a TOC item inside Outline drawer -> closes drawer & scrolls to heading
            toc_jump = cdp.eval("""(async () => {
              const target = document.querySelectorAll('#readerTocLinks a')[2];
              const hid = target.dataset.hid;
              target.click();
              await new Promise(r => setTimeout(r, 450));
              const hTop = Math.round(document.getElementById(hid).getBoundingClientRect().top);
              return {
                panelOpen: document.body.classList.contains('book-panel-open'),
                backdropOpen: document.getElementById('bookBackdrop').classList.contains('open'),
                hid, hTop,
              };
            })()""")
            print(f"OUTLINE JUMP {vw}x{vh}:", toc_jump)
            assert not toc_jump["panelOpen"] and not toc_jump["backdropOpen"], toc_jump

        # Tablet 1024x800 (881..1180px): outline drawer anchored below topbar
        set_vp(cdp, 1024, 800, mobile=False)
        tab_out = cdp.eval("""(async () => {
          openVolume('00');
          await new Promise(r => setTimeout(r, 220));
          window.scrollTo({ top: 1400, behavior: 'instant' });
          await new Promise(r => setTimeout(r, 120));
          document.getElementById('openOutlineBtn').click();
          await new Promise(r => setTimeout(r, 380));
          const ctx = document.getElementById('book-reader-context');
          const cr = ctx.getBoundingClientRect();
          const hit = document.elementFromPoint(1024 - 100, 260);
          const openOk = !!(hit && ctx.contains(hit)) && Math.round(cr.top) >= 56 && Math.round(cr.top) <= 62;
          document.getElementById('bookBackdrop').click();
          await new Promise(r => setTimeout(r, 280));
          return {
            top: Math.round(cr.top), right: Math.round(cr.right), openOk,
            closedAfterBackdrop: !document.body.classList.contains('book-panel-open'),
          };
        })()""")
        print("TABLET 1024x800 OUTLINE:", tab_out)
        assert tab_out["openOk"] and tab_out["closedAfterBackdrop"], tab_out

        # Restore desktop sidebar expanded state before final checks
        set_vp(cdp, 1440, 900)
        cdp.eval("""(() => {
          const lay = document.querySelector('.book-chapter-layout');
          lay.classList.remove('toc-collapsed', 'outline-collapsed');
          document.getElementById('toggleTocSidebarBtn').textContent = '收起目录';
          document.getElementById('toggleOutlineSidebarBtn').textContent = '收起大纲';
        })()""")

        # 12. Mobile 390x844 reader check: sticky topbar + aligned body-portal font select + real font change + drawer gap + zero overflow
        set_vp(cdp, 390, 844, mobile=True)
        mob = cdp.eval("""(async () => {
          openVolume('02');
          await new Promise(r => setTimeout(r, 260));
          const mrh = document.getElementById('mobileReaderHead');
          const mrhStyle = mrh ? getComputedStyle(mrh).display : 'missing';
          const cinLinks = [...document.querySelectorAll('.chapter-inline-nav a')].map(a => Math.round(a.getBoundingClientRect().top));
          const scrollWReader = document.documentElement.scrollWidth;
          // Alignment check: YAML btn | font .cselect-btn | export .md btn
          const btns = [...document.querySelectorAll('.book-reader-toolbar .btn, .book-reader-toolbar .cselect-btn')].filter(el => el.getBoundingClientRect().width > 0);
          const rects = btns.map(el => ({ t: Math.round(el.getBoundingClientRect().top), h: Math.round(el.getBoundingClientRect().height), txt: el.innerText.trim() }));
          // Open body-portal font select menu
          const fsBtn = document.querySelector('#courseReader .cselect-btn');
          fsBtn.click();
          await new Promise(r => setTimeout(r, 150));
          const menu = document.querySelector('body > .cselect-menu.open');
          const mr = menu ? menu.getBoundingClientRect() : { height: 0, width: 0, top: 0, left: 0 };
          const opt = menu?.querySelector('[data-v="18.5px"]');
          const or = opt ? opt.getBoundingClientRect() : null;
          const hitEl = or ? document.elementFromPoint(or.left + or.width / 2, or.top + or.height / 2) : null;
          const optHitOk = !!(hitEl && opt && (hitEl === opt || opt.contains(hitEl)));
          const menuZ = menu ? Number(getComputedStyle(menu).zIndex) : 0;
          return { mrhStyle, cinLinks, scrollWReader, rects, menuH: Math.round(mr.height), menuZ, optHitOk, inBody: !!(menu && menu.parentElement === document.body) };
        })()""")
        shot_m = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "qa-font-mobile.png").write_bytes(base64.b64decode(shot_m["result"]["data"]))
        font_changed = cdp.eval("""(async () => {
          document.querySelector('body > .cselect-menu.open [data-v="18.5px"]').click();
          await new Promise(r => setTimeout(r, 220));
          const big = getComputedStyle(document.getElementById('readerBody')).fontSize;
          applyReadingFontSize('15px');
          await new Promise(r => setTimeout(r, 100));
          return big;
        })()""")
        mob_home = cdp.eval("""(() => {
          switchView('home');
          return {
            scrollW: document.documentElement.scrollWidth,
            mbnCount: document.querySelectorAll('#mobileBottomNav .mbn-btn').length,
          };
        })()""")
        print("MOBILE 390px:", mob, "FONT_18_5:", font_changed, "HOME:", mob_home)
        assert mob["mrhStyle"] != "none" and mob["scrollWReader"] <= 391, mob
        assert mob["inBody"] and mob["menuH"] >= 110 and mob["menuZ"] >= 9000 and mob["optHitOk"], mob
        assert all(abs(r["h"] - mob["rects"][0]["h"]) <= 1 and abs(r["t"] - mob["rects"][0]["t"]) <= 1 for r in mob["rects"]), mob
        assert font_changed == "18.5px", f"Font size did not change: {font_changed}"
        assert len(mob["cinLinks"]) >= 2 and mob["cinLinks"][1] > mob["cinLinks"][0] + 10, f"Mobile inline nav not stacked 1/row: {mob}"
        assert mob_home["scrollW"] <= 391 and mob_home["mbnCount"] == 5, mob_home

        # 13. Verify T06 scope filter, T10 zero-spoiler blind drill, T15 section resume & clear, T17 exact filename search
        set_vp(cdp, 1440, 900)
        new_feats = cdp.eval("""(async () => {
          // T06: arch scope filter
          switchView('arch');
          await new Promise(r => setTimeout(r, 120));
          setArchScope('core');
          const coreActive = document.querySelectorAll('#panoSvg .node:not(.dimmed)').length;
          setArchScope('elective');
          const elecActive = document.querySelectorAll('#panoSvg .node:not(.dimmed)').length;
          setArchScope('all');
          const allActive = document.querySelectorAll('#panoSvg .node:not(.dimmed)').length;

          // T10: blind drill zero-spoiler before reveal + hints + reveal + variant toggle
          openBlindDrill(3); // INC-04 canary blind spot
          await new Promise(r => setTimeout(r, 150));
          const bodyBefore = document.getElementById('blindDrillBody').innerText;
          const noRevealBefore = !bodyBefore.includes('本变体根因结论');
          stepBlindHint();
          const bodyHint = document.getElementById('blindDrillBody').innerText;
          const hintShown = bodyHint.includes('提示 1/3');
          revealBlindAnswer();
          const bodyAfter = document.getElementById('blindDrillBody').innerText;
          const revealedOk = bodyAfter.includes('本变体根因结论') && bodyAfter.includes('最小止损与修复步骤');
          toggleBlindVariant();
          const varReset = !document.getElementById('blindDrillBody').innerText.includes('本变体根因结论');
          closeBlindDrill();

          // T15: section-level resume + clear
          localStorage.removeItem('kf_reading_pos_v5');
          localStorage.removeItem('kf_last_vol_v4');
          syncCatalogProgress();
          const firstVisitBtn = document.getElementById('resumeReadingBtn').textContent;
          openVolume('06', { headingText: '探针' });
          await new Promise(r => setTimeout(r, 200));
          backToCourseCatalog();
          syncCatalogProgress();
          const savedBtn = document.getElementById('resumeReadingBtn').textContent;
          const clearVis = getComputedStyle(document.getElementById('clearResumeBtn')).display !== 'none';
          clearReadingPos();
          const afterClearBtn = document.getElementById('resumeReadingBtn').textContent;

          // T17: exact filename search ranks file first
          openCmd();
          const inp = document.getElementById('cmdInput');
          inp.value = 'cleanup_gcp_api.py';
          inp.dispatchEvent(new Event('input', { bubbles: true }));
          await new Promise(r => setTimeout(r, 80));
          const topCleanup = document.querySelector('#cmdList .cmd-item-title')?.innerText || '';
          inp.value = '_helpers.tpl';
          inp.dispatchEvent(new Event('input', { bubbles: true }));
          await new Promise(r => setTimeout(r, 80));
          const topHelpers = document.querySelector('#cmdList .cmd-item-title')?.innerText || '';
          inp.value = 'OOMKilled';
          inp.dispatchEvent(new Event('input', { bubbles: true }));
          await new Promise(r => setTimeout(r, 80));
          const oomHits = document.querySelectorAll('#cmdList .cmd-item').length;
          closeCmd();

          return { coreActive, elecActive, allActive, noRevealBefore, hintShown, revealedOk, varReset, firstVisitBtn, savedBtn, clearVis, afterClearBtn, topCleanup, topHelpers, oomHits };
        })()""")
        print("T06/T10/T15/T17 CHECK:", json.dumps(new_feats, ensure_ascii=False))
        assert new_feats["allActive"] == 33 and 10 <= new_feats["coreActive"] <= 20 and new_feats["coreActive"] + new_feats["elecActive"] == 33, new_feats
        assert new_feats["noRevealBefore"] and new_feats["hintShown"] and new_feats["revealedOk"] and new_feats["varReset"], new_feats
        assert "起步" in new_feats["firstVisitBtn"] and "继续上次学习" in new_feats["savedBtn"] and new_feats["clearVis"] and "起步" in new_feats["afterClearBtn"], new_feats
        assert "cleanup_gcp_api.py" in new_feats["topCleanup"] and "_helpers.tpl" in new_feats["topHelpers"] and new_feats["oomHits"] >= 3, new_feats

        # Save visual proof of blind drill modal
        cdp.eval("switchView('course'); openBlindDrill(3);")
        time.sleep(0.25)
        shot_bd = cdp.send("Page.captureScreenshot", {"format": "png"})
        (ROOT / "scratch" / "qa-blind-drill.png").write_bytes(base64.b64decode(shot_bd["result"]["data"]))
        cdp.eval("closeBlindDrill();")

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
