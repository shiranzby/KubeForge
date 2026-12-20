#!/usr/bin/env python3
"""High-DPI Radar-Blueprint Course Visual & Annotated-UI Renderer for KubeForge.

Supports 8 reusable templates producing crisp, quantized 1600px PNG figures (zero AI emojis, zero CJK tofu):
  1. arch_flow           : Layered architecture / datapath / lifecycle flow diagram
  2. terminal_board      : Dark terminal window with real evidence text + red boxes + numbered callouts
  3. yaml_anatomy        : Syntax-highlighted YAML/Go code with right-hand line-range explanation cards
  4. comparison_matrix   : Multi-column visual comparison cards (sizing, kubeadm vs GKE, pause vs destroy)
  5. webui_walkthrough   : Realistic Web Console / IDE browser chrome + auto-zone red boxes + beginner click steps
  6. topology_allocation : Master / k8s-mgr / Worker physical node placement + DaemonSet strip + disks & ports
  7. step_guide          : 2x2 / 1x4 / 2x3 numbered beginner visual SOP cards
  8. master_panorama     : Full 7-layer dark-blueprint architecture panorama (00_master_architecture_panorama.png)

Usage:
  python scripts/render_course_diagrams.py <spec.json> [<spec2.json> ...]
  python scripts/render_course_diagrams.py --smoke-foundation
  python scripts/render_course_diagrams.py --regen-legacy
  python scripts/render_course_diagrams.py --smoke-new
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "docs" / "images"
EVID_DIR = ROOT / "evidence"

FONT_CN_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_CN_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_MONO = r"C:\Windows\Fonts\consola.ttf"
FONT_MONO_B = r"C:\Windows\Fonts\consolab.ttf"

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def fnt(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


def pick_mono_or_cn(text: Any, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Use Microsoft YaHei whenever text contains non-ASCII chars (CJK, ↔, →, ·) to eliminate tofu."""
    s = str(text)
    if any(ord(c) > 127 for c in s):
        return fnt(FONT_CN_BOLD if bold else FONT_CN_REG, size)
    return fnt(FONT_MONO_B if bold else FONT_MONO, size)


def save_png(im: Image.Image, out: Path) -> Path:
    """Save crisp diagram PNGs with lossless RGB optimize=True (zero thin-bar quantization distortion)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    if im.mode != "RGB":
        im = im.convert("RGB")
    im.save(out, format="PNG", optimize=True, compress_level=9)
    return out


PALETTE = {
    "bg": "#eef4fa",
    "grid": "#dce8f5",
    "surface": "#ffffff",
    "ink": "#0f172a",
    "ink2": "#334155",
    "muted": "#64748b",
    "border": "#cbd5e1",
    "brand": "#0284c7",
    "brand_soft": "#e0f2fe",
    "red": "#dc2626",
    "red_soft": "#fef2f2",
    "term_bg": "#0b1120",
    "term_bar": "#131c31",
    "term_border": "#24324d",
    "term_ink": "#e2e8f0",
    "term_muted": "#7c8fa8",
}

ACCENTS = {
    "blue": ("#2563eb", "#eff6ff", "#bfdbfe"),
    "sky": ("#0284c7", "#f0f9ff", "#bae6fd"),
    "violet": ("#7c3aed", "#f5f3ff", "#ddd6fe"),
    "emerald": ("#059669", "#ecfdf5", "#a7f3d0"),
    "amber": ("#d97706", "#fffbeb", "#fde68a"),
    "rose": ("#e11d48", "#fff1f2", "#fecdd3"),
    "cyan": ("#0891b2", "#ecfeff", "#a5f3fc"),
    "slate": ("#475569", "#f8fafc", "#cbd5e1"),
}


def draw_radar_canvas(w: int, h: int, title: str, subtitle: str, tag: str = "KubeForge") -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    im = Image.new("RGB", (w, h), PALETTE["bg"])
    dr = ImageDraw.Draw(im)
    for x in range(0, w, 32):
        dr.line([(x, 0), (x, h)], fill=PALETTE["grid"], width=1)
    for y in range(0, h, 32):
        dr.line([(0, y), (w, y)], fill=PALETTE["grid"], width=1)
    dr.rectangle([0, 0, w, 6], fill=PALETTE["brand"])
    dr.rectangle([0, 6, w, 108], fill="#ffffff")
    dr.line([(0, 108), (w, 108)], fill="#cbd5e1", width=2)
    pill_f = fnt(FONT_CN_BOLD, 16)
    pw = dr.textlength(tag, font=pill_f) + 28
    dr.rounded_rectangle([40, 24, 40 + pw, 54], radius=15, fill=PALETTE["brand_soft"], outline="#7dd3fc", width=2)
    dr.text((54, 29), tag, font=pill_f, fill=PALETTE["brand"])
    title_f = fnt(FONT_CN_BOLD, 27)
    max_tw = w - (40 + pw + 18) - 40
    if dr.textlength(title, font=title_f) > max_tw:
        title_f = fnt(FONT_CN_BOLD, 23)
    dr.text((40 + pw + 18, 23), title, font=title_f, fill=PALETTE["ink"])
    sub_f = fnt(FONT_CN_REG, 17)
    dr.text((40, 67), subtitle, font=sub_f, fill=PALETTE["muted"])
    return im, dr, 128


def wrap_text(dr: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Word-boundary aware wrapper: keeps ASCII words/IDs/flags intact while wrapping CJK smoothly."""
    import re
    token_re = re.compile(r"[A-Za-z0-9_./:@#+-]+|\s+|.")
    lines: list[str] = []
    for raw in str(text).split("\n"):
        if raw == "":
            lines.append("")
            continue
        cur = ""
        for tok in token_re.findall(raw):
            if tok.isspace() and not cur:
                continue
            test = cur + tok
            if dr.textlength(test, font=font) <= max_w:
                cur = test
                continue
            if cur:
                lines.append(cur.rstrip())
                cur = ""
            if tok.isspace():
                continue
            if dr.textlength(tok, font=font) <= max_w:
                cur = tok
            else:
                # Very long single token: hard-split only when token itself exceeds entire line width
                for ch in tok:
                    if cur and dr.textlength(cur + ch, font=font) > max_w:
                        lines.append(cur)
                        cur = ch
                    else:
                        cur += ch
        if cur:
            lines.append(cur.rstrip())
    return lines or [""]


def draw_footer(dr: ImageDraw.ImageDraw, w: int, h: int, text: str) -> None:
    dr.line([(40, h - 48), (w - 40, h - 48)], fill="#cbd5e1", width=1)
    dr.text((40, h - 38), text, font=fnt(FONT_CN_REG, 15), fill=PALETTE["muted"])
    right = "KubeForge Cloud-Native & SRE Engineering"
    rw = dr.textlength(right, font=fnt(FONT_MONO, 14))
    dr.text((w - 40 - rw, h - 36), right, font=fnt(FONT_MONO, 14), fill="#94a3b8")


def draw_arrow(dr: ImageDraw.ImageDraw, p1: tuple[int, int], p2: tuple[int, int], color: str, width: int = 4, label: str = "") -> None:
    x1, y1 = p1
    x2, y2 = p2
    dr.line([p1, p2], fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    ah = 12
    pts = [
        (x2, y2),
        (x2 - ah * math.cos(ang - 0.45), y2 - ah * math.sin(ang - 0.45)),
        (x2 - ah * math.cos(ang + 0.45), y2 - ah * math.sin(ang + 0.45)),
    ]
    dr.polygon(pts, fill=color)
    if label:
        mx, my = (x1 + x2) // 2, (y1 + y2) // 2
        lf = fnt(FONT_CN_BOLD, 14)
        tw = dr.textlength(label, font=lf) + 16
        dr.rounded_rectangle([mx - tw / 2, my - 13, mx + tw / 2, my + 13], radius=8, fill="#ffffff", outline=color, width=2)
        dr.text((mx - tw / 2 + 8, my - 9), label, font=lf, fill=color)


def draw_badge(dr: ImageDraw.ImageDraw, cx: int, cy: int, idx: int | str, bg: str = "#dc2626", r: int = 15) -> None:
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bg, outline="#ffffff", width=3)
    txt = str(idx)
    bf = fnt(FONT_CN_BOLD, 15)
    bb = dr.textbbox((0, 0), txt, font=bf)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    dr.text((cx - tw / 2, cy - th / 2 - 2), txt, font=bf, fill="#ffffff")


def render_arch_flow(spec: dict[str, Any]) -> Path:
    w = int(spec.get("width", 1600))
    rows = spec.get("rows", [])
    note = spec.get("note", "")
    row_hs = [int(row.get("height", 150)) for row in rows]
    gap_y = int(spec.get("row_gap", 68))
    h = 152 + sum(row_hs) + gap_y * max(0, len(rows) - 1) + (116 if note else 64)

    im, dr, y0 = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "架构图解"))
    node_centers: dict[str, tuple[int, int, int, int]] = {}
    y = y0 + 14
    for r_idx, row in enumerate(rows):
        rh = row_hs[r_idx]
        lbl = row.get("label", "")
        left_pad = 40
        if lbl:
            accent_key = row.get("accent", "slate")
            ac, bg_s, bd = ACCENTS.get(accent_key, ACCENTS["slate"])
            dr.rounded_rectangle([32, y - 10, w - 32, y + rh + 10], radius=14, fill=bg_s, outline=bd, width=2)
            dr.rounded_rectangle([46, y + 6, 178, y + rh - 6], radius=10, fill=ac)
            lf = fnt(FONT_CN_BOLD, 17)
            ll = wrap_text(dr, lbl, lf, 114)
            ly = y + (rh - len(ll) * 26) // 2
            for line in ll:
                lw = dr.textlength(line, font=lf)
                dr.text((46 + (132 - lw) / 2, ly), line, font=lf, fill="#ffffff")
                ly += 26
            left_pad = 196
        nodes = row.get("nodes", [])
        n = max(1, len(nodes))
        avail_w = w - left_pad - 52
        default_gap = 86 if any(a.get("label") for a in spec.get("arrows", [])) else 24
        gap_x = int(row.get("gap_x", default_gap))
        nw = (avail_w - gap_x * (n - 1)) // n
        for i, node in enumerate(nodes):
            x1 = left_pad + i * (nw + gap_x)
            x2 = x1 + nw
            ny1, ny2 = y + 4, y + rh - 4
            ac, bg_s, bd = ACCENTS.get(node.get("accent", row.get("accent", "blue")), ACCENTS["blue"])
            dr.rounded_rectangle([x1 + 3, ny1 + 4, x2 + 3, ny2 + 4], radius=12, fill="#d4e0ec")
            dr.rounded_rectangle([x1, ny1, x2, ny2], radius=12, fill="#ffffff", outline=ac, width=3 if node.get("highlight") else 2)
            dr.rounded_rectangle([x1, ny1, x2, ny1 + 10], radius=4, fill=ac)
            badge_w = 0
            if node.get("badge"):
                bf = fnt(FONT_CN_BOLD, 12)
                badge_w = dr.textlength(node["badge"], font=bf) + 16
                dr.rounded_rectangle([x2 - badge_w - 10, ny1 + 16, x2 - 10, ny1 + 38], radius=7, fill=bg_s, outline=bd, width=1)
                dr.text((x2 - badge_w - 2, ny1 + 19), node["badge"], font=bf, fill=ac)
            tf = fnt(FONT_CN_BOLD, 18 if nw < 340 else 19)
            title_max = max(100, nw - 28 - (badge_w + 10 if badge_w else 0))
            tlines = wrap_text(dr, node["title"], tf, title_max)
            ty = ny1 + 18
            for tl in tlines[:2]:
                dr.text((x1 + 14, ty), tl, font=tf, fill=PALETTE["ink"])
                ty += 24
            bf_body = fnt(FONT_CN_REG, 14 if nw < 300 else 15)
            blines = wrap_text(dr, node.get("body", ""), bf_body, nw - 28)
            by = ty + 6
            for bl in blines[:5]:
                if by + 20 > ny2 - 6:
                    break
                dr.text((x1 + 14, by), bl, font=bf_body, fill=PALETTE["ink2"])
                by += 21
            if node.get("id"):
                node_centers[node["id"]] = (x1, ny1, x2, ny2)
            if node.get("num"):
                draw_badge(dr, x1 + 6, ny1 + 6, node["num"], bg=PALETTE["red"], r=14)
        y += rh + gap_y

    for ar in spec.get("arrows", []):
        a = node_centers.get(ar["from"])
        b = node_centers.get(ar["to"])
        if not a or not b:
            continue
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        ac = ACCENTS.get(ar.get("accent", "blue"), ACCENTS["blue"])[0]
        ar_col = ar.get("color", ac)
        if abs((ay1 + ay2) - (by1 + by2)) < 30:
            span_gap = (bx1 - ax2) if ax2 <= bx1 else (ax1 - bx2)
            if span_gap > 140:
                ax_mid, bx_mid = (ax1 + ax2) // 2, (bx1 + bx2) // 2
                y_arc = max(ay2, by2) + 18
                dr.line([(ax_mid, ay2 + 2), (ax_mid, y_arc), (bx_mid, y_arc)], fill=ar_col, width=4)
                draw_arrow(dr, (bx_mid, y_arc), (bx_mid, by2 + 2), color=ar_col, width=4)
                if ar.get("label"):
                    lf = fnt(FONT_CN_BOLD, 14)
                    tw = dr.textlength(ar["label"], font=lf) + 16
                    mx = (ax_mid + bx_mid) // 2
                    dr.rounded_rectangle([mx - tw / 2, y_arc - 13, mx + tw / 2, y_arc + 13], radius=8, fill="#ffffff", outline=ar_col, width=2)
                    dr.text((mx - tw / 2 + 8, y_arc - 9), ar["label"], font=lf, fill=ar_col)
                continue
            if ax2 <= bx1:
                p1, p2 = (ax2 + 2, (ay1 + ay2) // 2), (bx1 - 2, (by1 + by2) // 2)
            else:
                p1, p2 = (ax1 - 2, (ay1 + ay2) // 2), (bx2 + 2, (by1 + by2) // 2)
        else:
            if ay2 <= by1:
                p1, p2 = ((ax1 + ax2) // 2, ay2 + 2), ((bx1 + bx2) // 2, by1 - 2)
            else:
                p1, p2 = ((ax1 + ax2) // 2, ay1 - 2), ((bx1 + bx2) // 2, by2 + 2)
        draw_arrow(dr, p1, p2, color=ar_col, width=4, label=ar.get("label", ""))

    if note:
        ny = h - 104
        dr.rounded_rectangle([40, ny, w - 40, ny + 44], radius=10, fill="#fffbeb", outline="#f59e0b", width=2)
        dr.text((58, ny + 11), "核心结论：" + note, font=fnt(FONT_CN_BOLD, 15), fill="#92400e")

    draw_footer(dr, w, h, spec.get("footer", "实证来源：KubeForge 架构与 GCP GKE 1.36 实测记录"))
    return save_png(im, IMG_DIR / spec["output"])


def load_evidence_lines(ev_file: str, start: int = 1, end: int = 30, max_chars: int = 92) -> list[str]:
    fp = EVID_DIR / ev_file
    if not fp.exists():
        return [f"# (missing evidence file: {ev_file})"]
    raw = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
    picked = raw[max(0, start - 1):end]
    out = []
    for ln in picked:
        s = ln.replace("\t", "  ").rstrip()
        if len(s) > max_chars:
            s = s[: max_chars - 3] + "..."
        out.append(s)
    return out


def render_terminal_board(spec: dict[str, Any]) -> Path:
    w = int(spec.get("width", 1600))
    lines = spec.get("lines")
    if not lines and spec.get("evidence"):
        ev = spec["evidence"]
        lines = load_evidence_lines(ev["file"], ev.get("start", 1), ev.get("end", 28), ev.get("max_chars", 90))
    lines = lines or []
    lh = 28
    term_x1, term_x2 = 40, 1080
    side_x1, side_x2 = 1110, w - 40
    term_y1 = 140
    term_body_h = max(240, len(lines) * lh + 34)
    callouts = spec.get("callouts", [])
    side_h = 0
    tmp_dr = ImageDraw.Draw(Image.new("RGB", (w, 100)))
    for c in callouts:
        bl = wrap_text(tmp_dr, c["text"], fnt(FONT_CN_REG, 15), side_x2 - side_x1 - 36)
        side_h += 44 + len(bl) * 22 + 16
    content_h = max(term_body_h + 44, side_h)
    h = term_y1 + content_h + 92

    im, dr, _ = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "实测终端标注"))
    term_y2 = term_y1 + term_body_h + 42
    dr.rounded_rectangle([term_x1 + 4, term_y1 + 5, term_x2 + 4, term_y2 + 5], radius=14, fill="#cbd5e1")
    dr.rounded_rectangle([term_x1, term_y1, term_x2, term_y2], radius=14, fill=PALETTE["term_bg"], outline=PALETTE["term_border"], width=2)
    dr.rounded_rectangle([term_x1, term_y1, term_x2, term_y1 + 40], radius=14, fill=PALETTE["term_bar"])
    dr.rectangle([term_x1, term_y1 + 26, term_x2, term_y1 + 40], fill=PALETTE["term_bar"])
    for idx, col in enumerate(["#ef4444", "#f59e0b", "#10b981"]):
        cx = term_x1 + 24 + idx * 22
        dr.ellipse([cx - 6, term_y1 + 14, cx + 6, term_y1 + 26], fill=col)
    ttitle = spec.get("term_title", "<VM_USER>@k8s-mgr: ~/k8s-learn-gcp")
    dr.text((term_x1 + 98, term_y1 + 10), ttitle, font=pick_mono_or_cn(ttitle, 15), fill="#94a3b8")

    ty = term_y1 + 54
    for i, ln in enumerate(lines, start=1):
        dr.text((term_x1 + 12, ty + 2), f"{i:2d}", font=fnt(FONT_MONO, 13), fill="#475569")
        col = "#e2e8f0"
        s = ln.lstrip()
        if s.startswith("$ ") or s.startswith("#!/"):
            col = "#38bdf8"
        elif s.startswith("#"):
            col = "#64748b"
        elif any(k in ln for k in ["ERROR", "Error", "Failed", "Pending", "OOMKilled", "BackOff", "137", "CrashLoop", "ConnectionLoss", "403"]):
            col = "#fb7185"
        elif any(k in ln for k in ["HEALTH_OK", "Healthy", "Succeeded", "Running", "Ready", "200 OK", "ollama_ok", "PASS", "Synced"]):
            col = "#34d399"
        elif any(k in ln for k in ["WARNING", "Degraded", "OutOfSync", "Terminating"]):
            col = "#fbbf24"
        lf = pick_mono_or_cn(ln, 15)
        dr.text((term_x1 + 44, ty), ln, font=lf, fill=col)
        ty += lh

    sy = term_y1
    for ci, c in enumerate(callouts, start=1):
        ls = int(c.get("line_start", 1))
        le = int(c.get("line_end", ls))
        num = c.get("num", ci)
        by1 = term_y1 + 50 + (ls - 1) * lh
        by2 = min(term_y1 + 50 + le * lh + 2, term_y2 - 8)
        dr.rounded_rectangle([term_x1 + 38, by1, term_x2 - 14, by2], radius=6, outline=PALETTE["red"], width=3)
        draw_badge(dr, term_x2 - 14, (by1 + by2) // 2, num, bg=PALETTE["red"], r=14)
        cf = fnt(FONT_CN_REG, 15)
        bl = wrap_text(dr, c["text"], cf, side_x2 - side_x1 - 36)
        ch = 44 + len(bl) * 22 + 10
        dr.rounded_rectangle([side_x1, sy, side_x2, sy + ch], radius=12, fill="#ffffff", outline=PALETTE["red"], width=2)
        dr.rounded_rectangle([side_x1, sy, side_x2, sy + 36], radius=10, fill=PALETTE["red_soft"])
        draw_badge(dr, side_x1 + 22, sy + 18, num, bg=PALETTE["red"], r=13)
        dr.text((side_x1 + 42, sy + 8), c.get("title", f"关键点 {num}"), font=fnt(FONT_CN_BOLD, 16), fill="#991b1b")
        cy = sy + 44
        for line in bl:
            dr.text((side_x1 + 16, cy), line, font=cf, fill=PALETTE["ink2"])
            cy += 22
        draw_arrow(dr, (side_x1 - 2, sy + 20), (term_x2 + 2, (by1 + by2) // 2), color=PALETTE["red"], width=3)
        sy += ch + 14

    if spec.get("note"):
        ny = h - 86
        dr.rounded_rectangle([40, ny, w - 40, ny + 36], radius=9, fill="#ecfdf5", outline="#10b981", width=2)
        dr.text((56, ny + 8), "验证结论：" + spec["note"], font=fnt(FONT_CN_BOLD, 15), fill="#065f46")

    draw_footer(dr, w, h, spec.get("footer", "输出摘自项目真实 evidence/ 记录（已脱敏，无模拟伪造）"))
    return save_png(im, IMG_DIR / spec["output"])


def render_yaml_anatomy(spec: dict[str, Any]) -> Path:
    w = int(spec.get("width", 1600))
    code_lines = spec.get("lines", [])
    callouts = spec.get("callouts", [])
    lh = 27
    cx1, cx2 = 40, 990
    sx1, sx2 = 1026, w - 40
    cy1 = 140
    code_h = max(240, len(code_lines) * lh + 32)
    tmp_dr = ImageDraw.Draw(Image.new("RGB", (w, 100)))
    side_h = 0
    for c in callouts:
        bl = wrap_text(tmp_dr, c["text"], fnt(FONT_CN_REG, 15), sx2 - sx1 - 36)
        side_h += 42 + len(bl) * 22 + 16
    h = cy1 + max(code_h + 44, side_h) + 92

    im, dr, _ = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "配置逐行解剖"))
    cy2 = cy1 + code_h + 42
    dr.rounded_rectangle([cx1, cy1, cx2, cy2], radius=14, fill="#0f172a", outline="#334155", width=2)
    dr.rounded_rectangle([cx1, cy1, cx2, cy1 + 38], radius=14, fill="#1e293b")
    dr.rectangle([cx1, cy1 + 24, cx2, cy1 + 38], fill="#1e293b")
    flabel = spec.get("file_label", "manifest.yaml")
    dr.text((cx1 + 18, cy1 + 10), flabel, font=pick_mono_or_cn(flabel, 15, bold=True), fill="#38bdf8")

    y = cy1 + 52
    for i, ln in enumerate(code_lines, start=1):
        dr.text((cx1 + 12, y + 2), f"{i:2d}", font=fnt(FONT_MONO, 13), fill="#475569")
        col = "#e2e8f0"
        s = ln.lstrip()
        lf = pick_mono_or_cn(ln, 15)
        if s.startswith("#"):
            col = "#94a3b8"
        elif ":" in ln and not s.startswith("- ") and not any(ord(c) > 127 for c in ln.split(":", 1)[0]):
            k, v = ln.split(":", 1)
            dr.text((cx1 + 44, y), k + ":", font=fnt(FONT_MONO, 15), fill="#7dd3fc")
            kw = dr.textlength(k + ":", font=fnt(FONT_MONO, 15))
            dr.text((cx1 + 44 + kw, y), v, font=pick_mono_or_cn(v, 15), fill="#a7f3d0" if v.strip() else "#e2e8f0")
            y += lh
            continue
        elif s.startswith("- "):
            col = "#fde68a"
        dr.text((cx1 + 44, y), ln, font=lf, fill=col)
        y += lh

    sy = cy1
    for ci, c in enumerate(callouts, start=1):
        ls, le = int(c.get("line_start", 1)), int(c.get("line_end", 1))
        ac, bg_s, bd = ACCENTS.get(c.get("accent", "blue"), ACCENTS["blue"])
        by1 = cy1 + 48 + (ls - 1) * lh
        by2 = min(cy2 - 8, cy1 + 48 + le * lh + 2)
        dr.rounded_rectangle([cx1 + 38, by1, cx2 - 12, by2], radius=6, outline=ac, width=3)
        draw_badge(dr, cx2 - 12, (by1 + by2) // 2, ci, bg=ac, r=13)
        cf = fnt(FONT_CN_REG, 15)
        bl = wrap_text(dr, c["text"], cf, sx2 - sx1 - 32)
        ch = 40 + len(bl) * 22 + 10
        dr.rounded_rectangle([sx1, sy, sx2, sy + ch], radius=12, fill="#ffffff", outline=ac, width=2)
        dr.rounded_rectangle([sx1, sy, sx2, sy + 34], radius=10, fill=bg_s)
        draw_badge(dr, sx1 + 20, sy + 17, ci, bg=ac, r=12)
        dr.text((sx1 + 38, sy + 7), c.get("title", f"字段 {ci}"), font=fnt(FONT_CN_BOLD, 16), fill=ac)
        yy = sy + 42
        for line in bl:
            dr.text((sx1 + 14, yy), line, font=cf, fill=PALETTE["ink2"])
            yy += 22
        draw_arrow(dr, (sx1 - 2, sy + 18), (cx2 + 2, (by1 + by2) // 2), color=ac, width=3)
        sy += ch + 14

    if spec.get("note"):
        ny = h - 86
        dr.rounded_rectangle([40, ny, w - 40, ny + 36], radius=9, fill="#eff6ff", outline="#3b82f6", width=2)
        dr.text((56, ny + 8), "避坑提示：" + spec["note"], font=fnt(FONT_CN_BOLD, 15), fill="#1e40af")

    draw_footer(dr, w, h, spec.get("footer", "完整清单见仓库对应 YAML / Go 源码路径"))
    return save_png(im, IMG_DIR / spec["output"])


def render_comparison_matrix(spec: dict[str, Any]) -> Path:
    w = int(spec.get("width", 1600))
    cols = spec.get("columns", [])
    n = max(1, len(cols))
    gap = 22
    cw = (w - 80 - gap * (n - 1)) // n
    tmp_dr = ImageDraw.Draw(Image.new("RGB", (w, 100)))
    max_body_h = 0
    for col in cols:
        bh = 0
        for sec in col.get("items", []):
            kl = wrap_text(tmp_dr, sec["v"], fnt(FONT_CN_REG, 15), cw - 36)
            bh += 26 + len(kl) * 22 + 12
        max_body_h = max(max_body_h, bh)
    h = 148 + 108 + max_body_h + (96 if spec.get("note") else 54)

    im, dr, y0 = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "选型对照矩阵"))
    cy = y0 + 12
    for i, col in enumerate(cols):
        x1 = 40 + i * (cw + gap)
        x2 = x1 + cw
        ac, bg_s, bd = ACCENTS.get(col.get("accent", "blue"), ACCENTS["blue"])
        ch = 96 + max_body_h
        dr.rounded_rectangle([x1 + 3, cy + 4, x2 + 3, cy + ch + 4], radius=14, fill="#d4e0ec")
        dr.rounded_rectangle([x1, cy, x2, cy + ch], radius=14, fill="#ffffff", outline=ac, width=3 if col.get("recommended") else 2)
        dr.rounded_rectangle([x1, cy, x2, cy + 84], radius=13, fill=ac)
        dr.rectangle([x1, cy + 68, x2, cy + 84], fill=ac)
        badge_w = 0
        if col.get("badge"):
            bf = fnt(FONT_CN_BOLD, 12)
            badge_w = dr.textlength(col["badge"], font=bf) + 14
            dr.rounded_rectangle([x2 - badge_w - 12, cy + 12, x2 - 12, cy + 34], radius=7, fill="#ffffff")
            dr.text((x2 - badge_w - 5, cy + 15), col["badge"], font=bf, fill=ac)
        tf = fnt(FONT_CN_BOLD, 19 if n >= 4 else 21)
        tmax = cw - 32 - (badge_w + 10 if badge_w else 0)
        tshow = col["title"]
        while dr.textlength(tshow, font=tf) > tmax and len(tshow) > 4:
            tshow = tshow[:-1]
        dr.text((x1 + 18, cy + 16), tshow, font=tf, fill="#ffffff")
        dr.text((x1 + 18, cy + 49), col.get("sub", ""), font=fnt(FONT_CN_REG, 15), fill="#e0f2fe")
        yy = cy + 98
        for item in col.get("items", []):
            dr.text((x1 + 18, yy), item["k"], font=fnt(FONT_CN_BOLD, 15), fill=ac)
            yy += 24
            vl = wrap_text(dr, item["v"], fnt(FONT_CN_REG, 15), cw - 36)
            for line in vl:
                dr.text((x1 + 18, yy), line, font=fnt(FONT_CN_REG, 15), fill=PALETTE["ink2"])
                yy += 22
            dr.line([(x1 + 18, yy + 4), (x2 - 18, yy + 4)], fill="#e2e8f0", width=1)
            yy += 12

    if spec.get("note"):
        ny = h - 94
        dr.rounded_rectangle([40, ny, w - 40, ny + 40], radius=10, fill="#fffbeb", outline="#f59e0b", width=2)
        dr.text((56, ny + 9), "选型建议：" + spec["note"], font=fnt(FONT_CN_BOLD, 15), fill="#92400e")

    draw_footer(dr, w, h, spec.get("footer", "KubeForge 科学弹性规格与架构决策参考"))
    return save_png(im, IMG_DIR / spec["output"])


def render_webui_walkthrough(spec: dict[str, Any]) -> Path:
    """Realistic Web Console / Middleware UI browser mockup with auto-zone red boxes & click callouts."""
    w = int(spec.get("width", 1600))
    bx1, bx2 = 38, 1086
    sx1, sx2 = 1118, w - 38
    by1 = 138
    is_dark = spec.get("theme", "light") == "dark"
    ac, ac_soft, ac_bd = ACCENTS.get(spec.get("accent", "sky"), ACCENTS["sky"])

    # Colors for simulated browser app
    app_bg = "#0f172a" if is_dark else "#f8fafc"
    card_bg = "#1e293b" if is_dark else "#ffffff"
    card_bd = "#334155" if is_dark else "#dbe4ee"
    side_bg = "#111827" if is_dark else "#eef2f7"
    txt_main = "#f1f5f9" if is_dark else "#0f172a"
    txt_sub = "#94a3b8" if is_dark else "#475569"
    row_alt = "#172033" if is_dark else "#f8fafc"

    panels = spec.get("panels", [])
    sidebar = spec.get("sidebar", [])
    kpis = spec.get("kpis", [])
    callouts = spec.get("callouts", [])

    # Estimate right-side callouts height
    tmp_dr = ImageDraw.Draw(Image.new("RGB", (w, 100)))
    side_h = 0
    for c in callouts:
        bl = wrap_text(tmp_dr, c["text"], fnt(FONT_CN_REG, 14), sx2 - sx1 - 32)
        extra = 22 if c.get("action") else 0
        side_h += 40 + len(bl) * 20 + extra + 18

    # Estimate workspace panels height
    ws_h = 56  # app bar + breadcrumbs
    if kpis:
        ws_h += 92
    for p in panels:
        kind = p.get("kind", "table")
        if kind == "table":
            ws_h += 44 + 32 + len(p.get("rows", [])) * 34 + 18
        elif kind == "form":
            ws_h += 44 + len(p.get("fields", [])) * 38 + 20
        elif kind == "query":
            ws_h += 44 + 42 + max(3, len(p.get("result_lines", []))) * 24 + (64 if p.get("bars") else 0) + 20
        elif kind == "cards":
            n_c = max(1, len(p.get("cards", [])))
            rows_c = (n_c + 2) // 3
            ws_h += 44 + rows_c * 92 + 16
        elif kind == "topology":
            ws_h += 44 + 136 + 16
        elif kind == "code":
            ws_h += 44 + len(p.get("lines", [])) * 24 + 24
        ws_h += 14
    ws_h = max(ws_h, 460, side_h - 82)
    chrome_h = 80
    by2 = by1 + chrome_h + ws_h
    h = max(by2, by1 + side_h) + (88 if spec.get("note") else 62)

    im, dr, _ = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "界面分区导览"))

    zones: dict[str, tuple[int, int, int, int]] = {}
    # Browser outer frame
    dr.rounded_rectangle([bx1 + 4, by1 + 5, bx2 + 4, by2 + 5], radius=14, fill="#cbd5e1")
    dr.rounded_rectangle([bx1, by1, bx2, by2], radius=14, fill=app_bg, outline="#94a3b8", width=2)
    # Browser chrome top bar
    dr.rounded_rectangle([bx1, by1, bx2, by1 + 40], radius=14, fill="#e2e8f0")
    dr.rectangle([bx1, by1 + 26, bx2, by1 + 40], fill="#e2e8f0")
    for idx, col in enumerate(["#ef4444", "#f59e0b", "#10b981"]):
        dr.ellipse([bx1 + 18 + idx * 20, by1 + 14, bx1 + 30 + idx * 20, by1 + 26], fill=col)
    # Address bar
    ux1, uy1, ux2, uy2 = bx1 + 92, by1 + 7, bx2 - 178, by1 + 33
    dr.rounded_rectangle([ux1, uy1, ux2, uy2], radius=7, fill="#ffffff", outline="#cbd5e1", width=1)
    url_txt = spec.get("url", "http://127.0.0.1:10088/")
    uf = pick_mono_or_cn(url_txt, 13)
    while dr.textlength(url_txt, font=uf) > (ux2 - ux1 - 24) and len(url_txt) > 10:
        url_txt = url_txt[:-1]
    dr.text((ux1 + 12, uy1 + 6), url_txt, font=uf, fill="#334155")
    zones["url"] = (ux1, uy1, ux2, uy2)
    # Honest mockup pill in chrome
    mock_txt = "字段与结构拆解图"
    dr.rounded_rectangle([bx2 - 166, by1 + 8, bx2 - 16, by1 + 32], radius=6, fill="#f1f5f9", outline="#cbd5e1", width=1)
    dr.text((bx2 - 154, by1 + 12), mock_txt, font=fnt(FONT_CN_BOLD, 12), fill="#475569")

    # App header strip
    ah1, ah2 = by1 + 40, by1 + 80
    dr.rectangle([bx1 + 1, ah1, bx2 - 1, ah2], fill=ac)
    app_name = spec.get("app_name", "Console")
    dr.text((bx1 + 18, ah1 + 9), app_name, font=fnt(FONT_CN_BOLD, 18), fill="#ffffff")
    if spec.get("header_badge"):
        hb = spec["header_badge"]
        hbf = fnt(FONT_CN_BOLD, 12)
        hbw = dr.textlength(hb, font=hbf) + 16
        dr.rounded_rectangle([bx2 - hbw - 18, ah1 + 9, bx2 - 18, ah1 + 31], radius=6, fill="#ffffff")
        dr.text((bx2 - hbw - 10, ah1 + 12), hb, font=hbf, fill=ac)
    zones["header"] = (bx1 + 2, ah1, bx2 - 2, ah2)

    # Optional sidebar
    sb_w = 186 if sidebar else 0
    wx1 = bx1 + 14 + sb_w
    wx2 = bx2 - 16
    if sidebar:
        dr.rectangle([bx1 + 1, ah2, bx1 + sb_w, by2 - 2], fill=side_bg)
        dr.line([(bx1 + sb_w, ah2), (bx1 + sb_w, by2 - 2)], fill=card_bd, width=1)
        zones["sidebar"] = (bx1 + 6, ah2 + 8, bx1 + sb_w - 6, min(by2 - 12, ah2 + 16 + len(sidebar) * 34))
        sy_nav = ah2 + 14
        for idx, item in enumerate(sidebar):
            is_act = item.startswith("*") or idx == spec.get("active_nav", -1)
            label = item.lstrip("*").strip()
            if is_act:
                dr.rounded_rectangle([bx1 + 8, sy_nav, bx1 + sb_w - 8, sy_nav + 28], radius=6, fill=ac_soft if not is_dark else ac)
                dr.rectangle([bx1 + 8, sy_nav + 4, bx1 + 12, sy_nav + 24], fill=ac if not is_dark else "#ffffff")
                dr.text((bx1 + 20, sy_nav + 5), label, font=fnt(FONT_CN_BOLD, 13), fill=ac if not is_dark else "#ffffff")
                zones[f"nav:{idx}"] = (bx1 + 8, sy_nav, bx1 + sb_w - 8, sy_nav + 28)
                zones["nav_active"] = zones[f"nav:{idx}"]
            else:
                dr.text((bx1 + 20, sy_nav + 5), label, font=fnt(FONT_CN_REG, 13), fill=txt_sub)
                zones[f"nav:{idx}"] = (bx1 + 8, sy_nav, bx1 + sb_w - 8, sy_nav + 28)
            sy_nav += 34

    # Breadcrumbs
    wy = ah2 + 12
    bc = spec.get("breadcrumbs", f"{app_name}  /  总览")
    dr.text((wx1, wy), bc, font=pick_mono_or_cn(bc, 13), fill=txt_sub)
    wy += 28

    # KPI row
    if kpis:
        kn = len(kpis)
        kgap = 12
        kw = (wx2 - wx1 - kgap * (kn - 1)) // kn
        zones["kpi"] = (wx1, wy, wx2, wy + 76)
        for i, kp in enumerate(kpis):
            kx1 = wx1 + i * (kw + kgap)
            kx2 = kx1 + kw
            kac = ACCENTS.get(kp.get("accent", spec.get("accent", "sky")), ACCENTS["sky"])[0]
            dr.rounded_rectangle([kx1, wy, kx2, wy + 76], radius=9, fill=card_bg, outline=card_bd, width=1)
            dr.rectangle([kx1, wy + 8, kx1 + 4, wy + 68], fill=kac)
            dr.text((kx1 + 14, wy + 9), kp.get("label", ""), font=fnt(FONT_CN_REG, 12), fill=txt_sub)
            vf = pick_mono_or_cn(kp.get("value", ""), 20, bold=True)
            vtxt = str(kp.get("value", ""))
            if dr.textlength(vtxt, font=vf) > kw - 24:
                vf = pick_mono_or_cn(vtxt, 16, bold=True)
            dr.text((kx1 + 14, wy + 30), vtxt, font=vf, fill=txt_main)
            if kp.get("sub"):
                dr.text((kx1 + 14, wy + 55), kp["sub"], font=fnt(FONT_CN_REG, 11), fill=kac)
            zones[f"kpi:{i}"] = (kx1, wy, kx2, wy + 76)
        wy += 90

    # Panels
    for pi, p in enumerate(panels):
        kind = p.get("kind", "table")
        pt = p.get("title", "")
        py1 = wy
        if kind == "table":
            rows = p.get("rows", [])
            headers = p.get("headers", [])
            ncols = max(1, len(headers) if headers else (len(rows[0]) if rows else 1))
            inner_w = wx2 - wx1 - 24
            # Content-weighted column widths so long names never get truncated evenly
            tmp_tf = fnt(FONT_CN_BOLD, 12)
            col_scores = []
            for ci in range(ncols):
                mx = dr.textlength(str(headers[ci]) if ci < len(headers) else "", font=tmp_tf) + 18
                for row in rows:
                    if ci < len(row):
                        sv = str(row[ci])
                        mx = max(mx, dr.textlength(sv, font=pick_mono_or_cn(sv, 12)) + 16)
                col_scores.append(max(68.0, min(mx, inner_w * 0.52)))
            total_sc = sum(col_scores)
            col_ws = [max(60, int(inner_w * sc / total_sc)) for sc in col_scores]
            col_ws[-1] += inner_w - sum(col_ws)
            col_xs = [wx1 + 12]
            for cw_i in col_ws[:-1]:
                col_xs.append(col_xs[-1] + cw_i)

            # Pre-wrap cells (up to 2 lines if needed) for dynamic row height
            wrapped_rows = []
            row_hs = []
            for row in rows:
                wcells = []
                max_ln = 1
                for ci in range(ncols):
                    sv = str(row[ci]) if ci < len(row) else ""
                    cf_t = pick_mono_or_cn(sv, 12)
                    cw_avail = col_ws[ci] - 12
                    if dr.textlength(sv, font=cf_t) <= cw_avail:
                        wcells.append([sv])
                    else:
                        # Try 11px then wrap up to 2 lines
                        cf_s = pick_mono_or_cn(sv, 11)
                        wl = wrap_text(dr, sv, cf_s, cw_avail)
                        if len(wl) > 2:
                            last = wl[1]
                            while len(last) > 2 and dr.textlength(last + "…", font=cf_s) > cw_avail:
                                last = last[:-1]
                            wl = [wl[0], last + "…"]
                        wcells.append(wl)
                        max_ln = max(max_ln, len(wl))
                wrapped_rows.append(wcells)
                row_hs.append(32 if max_ln == 1 else 44)

            ph = 40 + 30 + sum(row_hs) + 12
            dr.rounded_rectangle([wx1, py1, wx2, py1 + ph], radius=9, fill=card_bg, outline=card_bd, width=1)
            dr.text((wx1 + 14, py1 + 10), pt, font=fnt(FONT_CN_BOLD, 14), fill=txt_main)
            if p.get("btn"):
                bf = fnt(FONT_CN_BOLD, 12)
                bw = dr.textlength(p["btn"], font=bf) + 18
                dr.rounded_rectangle([wx2 - bw - 12, py1 + 8, wx2 - 12, py1 + 31], radius=6, fill=ac)
                dr.text((wx2 - bw - 3, py1 + 11), p["btn"], font=bf, fill="#ffffff")
                zones[f"panel:{pi}:btn"] = (wx2 - bw - 12, py1 + 8, wx2 - 12, py1 + 31)
            ty = py1 + 38
            dr.rectangle([wx1 + 12, ty, wx2 - 12, ty + 28], fill=side_bg)
            for ci, hd in enumerate(headers):
                dr.text((col_xs[ci] + 6, ty + 6), str(hd), font=fnt(FONT_CN_BOLD, 12), fill=txt_sub)
            ty += 30
            for ri, wcells in enumerate(wrapped_rows):
                rh_i = row_hs[ri]
                if ri == p.get("highlight_row", -1):
                    dr.rectangle([wx1 + 12, ty, wx2 - 12, ty + rh_i], fill="#fef2f2" if not is_dark else "#3b1520")
                elif ri % 2 == 1:
                    dr.rectangle([wx1 + 12, ty, wx2 - 12, ty + rh_i], fill=row_alt)
                dr.line([(wx1 + 12, ty + rh_i), (wx2 - 12, ty + rh_i)], fill=card_bd, width=1)
                for ci, wl in enumerate(wcells):
                    sv_full = " ".join(wl)
                    vc = txt_main
                    if any(k in sv_full for k in ["Healthy", "Running", "Synced", "ACTIVE", "OK", "Ready", "up", "Pass"]):
                        vc = "#059669" if not is_dark else "#34d399"
                    elif any(k in sv_full for k in ["403", "OOM", "Error", "Failed", "FIRING", "OutOfSync", "CrashLoop", "Pending", "Degraded"]):
                        vc = "#dc2626" if not is_dark else "#fb7185"
                    if len(wl) == 1:
                        dr.text((col_xs[ci] + 6, ty + (rh_i - 16) // 2), wl[0], font=pick_mono_or_cn(wl[0], 12), fill=vc)
                    else:
                        dr.text((col_xs[ci] + 6, ty + 5), wl[0], font=pick_mono_or_cn(wl[0], 11), fill=vc)
                        dr.text((col_xs[ci] + 6, ty + 23), wl[1], font=pick_mono_or_cn(wl[1], 11), fill=vc)
                zones[f"row:{pi}:{ri}"] = (wx1 + 12, ty, wx2 - 12, ty + rh_i)
                ty += rh_i
            wy += ph + 14
        elif kind == "form":
            fields = p.get("fields", [])
            ph = 40 + len(fields) * 38 + 14
            dr.rounded_rectangle([wx1, py1, wx2, py1 + ph], radius=9, fill=card_bg, outline=card_bd, width=1)
            dr.text((wx1 + 14, py1 + 10), pt, font=fnt(FONT_CN_BOLD, 14), fill=txt_main)
            fy = py1 + 40
            for fi, fld in enumerate(fields):
                dr.text((wx1 + 16, fy + 7), fld.get("k", ""), font=fnt(FONT_CN_BOLD, 13), fill=txt_sub)
                fx1 = wx1 + 168
                fx2 = wx2 - (108 if fld.get("btn") else 18)
                dr.rounded_rectangle([fx1, fy, fx2, fy + 29], radius=6, fill=app_bg, outline=card_bd, width=1)
                fv = str(fld.get("v", ""))
                dr.text((fx1 + 10, fy + 6), fv, font=pick_mono_or_cn(fv, 12), fill=txt_main)
                if fld.get("btn"):
                    dr.rounded_rectangle([fx2 + 8, fy, wx2 - 16, fy + 29], radius=6, fill=ac)
                    dr.text((fx2 + 20, fy + 6), fld["btn"], font=fnt(FONT_CN_BOLD, 12), fill="#ffffff")
                zones[f"field:{pi}:{fi}"] = (wx1 + 12, fy, wx2 - 12, fy + 30)
                fy += 38
            wy += ph + 14
        elif kind == "query":
            rlines = p.get("result_lines", [])
            has_bars = bool(p.get("bars"))
            ph = 40 + 40 + max(3, len(rlines)) * 24 + (64 if has_bars else 0) + 14
            dr.rounded_rectangle([wx1, py1, wx2, py1 + ph], radius=9, fill=card_bg, outline=card_bd, width=1)
            dr.text((wx1 + 14, py1 + 10), pt, font=fnt(FONT_CN_BOLD, 14), fill=txt_main)
            qy = py1 + 38
            dr.rounded_rectangle([wx1 + 14, qy, wx2 - 96, qy + 32], radius=6, fill="#0b1120" if is_dark else "#f1f5f9", outline=ac, width=1)
            qt = str(p.get("query", ""))
            qf = pick_mono_or_cn(qt, 13)
            while dr.textlength(qt, font=qf) > (wx2 - wx1 - 128) and len(qt) > 5:
                qt = qt[:-1]
            dr.text((wx1 + 24, qy + 7), qt, font=qf, fill="#38bdf8" if is_dark else "#0369a1")
            dr.rounded_rectangle([wx2 - 88, qy, wx2 - 14, qy + 32], radius=6, fill=ac)
            dr.text((wx2 - 80, qy + 7), "Execute", font=fnt(FONT_CN_BOLD, 12), fill="#ffffff")
            zones[f"query:{pi}"] = (wx1 + 12, qy, wx2 - 12, qy + 34)
            ry = qy + 42
            if has_bars:
                bars = p["bars"]
                max_v = max([b.get("v", 1) for b in bars] + [1])
                bw_bar = max(16, (wx2 - wx1 - 48) // max(1, len(bars)) - 8)
                for bi, b in enumerate(bars):
                    bh = int(40 * (b.get("v", 0) / max_v))
                    bx_b = wx1 + 22 + bi * (bw_bar + 8)
                    bac = ACCENTS.get(b.get("accent", "sky"), ACCENTS["sky"])[0]
                    dr.rounded_rectangle([bx_b, ry + 42 - bh, bx_b + bw_bar, ry + 42], radius=3, fill=bac)
                    dr.text((bx_b, ry + 45), str(b.get("k", "")), font=fnt(FONT_CN_REG, 10), fill=txt_sub)
                ry += 64
            for ln in rlines:
                dr.text((wx1 + 18, ry), str(ln), font=pick_mono_or_cn(ln, 12), fill=txt_main if "ERR" not in str(ln) else "#ef4444")
                ry += 24
            wy += ph + 14
        elif kind == "cards":
            cards = p.get("cards", [])
            rows_c = (max(1, len(cards)) + 2) // 3
            ph = 40 + rows_c * 90 + 12
            dr.rounded_rectangle([wx1, py1, wx2, py1 + ph], radius=9, fill=card_bg, outline=card_bd, width=1)
            dr.text((wx1 + 14, py1 + 10), pt, font=fnt(FONT_CN_BOLD, 14), fill=txt_main)
            cw_c = (wx2 - wx1 - 48) // 3
            for ci, cd in enumerate(cards):
                rr, cc = divmod(ci, 3)
                cx_1 = wx1 + 14 + cc * (cw_c + 10)
                cy_1 = py1 + 40 + rr * 88
                cac, cbg, cbd = ACCENTS.get(cd.get("accent", "blue"), ACCENTS["blue"])
                dr.rounded_rectangle([cx_1, cy_1, cx_1 + cw_c, cy_1 + 78], radius=8, fill=app_bg if is_dark else cbg, outline=cac, width=1)
                dr.text((cx_1 + 10, cy_1 + 10), cd.get("title", ""), font=fnt(FONT_CN_BOLD, 13), fill=txt_main)
                dr.text((cx_1 + 10, cy_1 + 32), cd.get("sub", ""), font=fnt(FONT_CN_REG, 12), fill=txt_sub)
                if cd.get("status"):
                    dr.text((cx_1 + 10, cy_1 + 54), cd["status"], font=fnt(FONT_CN_BOLD, 11), fill=cac)
                zones[f"card:{pi}:{ci}"] = (cx_1, cy_1, cx_1 + cw_c, cy_1 + 78)
            wy += ph + 14
        elif kind == "topology":
            nodes = p.get("nodes", [])
            ph = 176
            dr.rounded_rectangle([wx1, py1, wx2, py1 + ph], radius=9, fill=card_bg, outline=card_bd, width=1)
            dr.text((wx1 + 14, py1 + 10), pt, font=fnt(FONT_CN_BOLD, 14), fill=txt_main)
            nn = max(1, len(nodes))
            ngap = 32
            nw_t = (wx2 - wx1 - 48 - ngap * (nn - 1)) // nn
            ny_t = py1 + 50
            for ni, nd in enumerate(nodes):
                nx1 = wx1 + 24 + ni * (nw_t + ngap)
                nx2 = nx1 + nw_t
                nac, nbg, nbd = ACCENTS.get(nd.get("accent", "blue"), ACCENTS["blue"])
                dr.rounded_rectangle([nx1, ny_t, nx2, ny_t + 96], radius=10, fill=app_bg if is_dark else nbg, outline=nac, width=2)
                dr.text((nx1 + 10, ny_t + 14), nd.get("label", ""), font=fnt(FONT_CN_BOLD, 13), fill=txt_main)
                for li, sub_l in enumerate(wrap_text(dr, nd.get("sub", ""), fnt(FONT_CN_REG, 11), nw_t - 18)[:3]):
                    dr.text((nx1 + 10, ny_t + 38 + li * 17), sub_l, font=fnt(FONT_CN_REG, 11), fill=txt_sub)
                if ni < nn - 1:
                    draw_arrow(dr, (nx2 + 2, ny_t + 48), (nx2 + ngap - 2, ny_t + 48), color=nac, width=3)
                zones[f"topo:{pi}:{ni}"] = (nx1, ny_t, nx2, ny_t + 96)
            wy += ph + 14
        elif kind == "code":
            clines = p.get("lines", [])
            ph = 40 + len(clines) * 24 + 18
            dr.rounded_rectangle([wx1, py1, wx2, py1 + ph], radius=9, fill="#0b1120", outline="#334155", width=1)
            dr.text((wx1 + 14, py1 + 10), pt, font=fnt(FONT_CN_BOLD, 13), fill="#38bdf8")
            cy_l = py1 + 40
            for ln in clines:
                dr.text((wx1 + 16, cy_l), str(ln), font=pick_mono_or_cn(ln, 12), fill="#e2e8f0")
                cy_l += 24
            wy += ph + 14
        zones[f"panel:{pi}"] = (wx1, py1, wx2, wy - 14)

    # Right-side numbered callouts + red boxes
    sy = by1
    for ci, c in enumerate(callouts, start=1):
        num = c.get("num", ci)
        zkey = c.get("zone")
        if zkey and zkey in zones:
            rx1, ry1, rx2, ry2 = zones[zkey]
        elif c.get("target_pct"):
            px1, py1_p, px2, py2_p = c["target_pct"]
            rx1 = int(bx1 + (bx2 - bx1) * px1)
            ry1 = int(by1 + (by2 - by1) * py1_p)
            rx2 = int(bx1 + (bx2 - bx1) * px2)
            ry2 = int(by1 + (by2 - by1) * py2_p)
        else:
            rx1, ry1, rx2, ry2 = zones.get(f"panel:{min(ci - 1, max(0, len(panels) - 1))}", (wx1, ah2 + 12, wx2, ah2 + 100))
        dr.rounded_rectangle([rx1 - 2, ry1 - 2, rx2 + 2, ry2 + 2], radius=6, outline=PALETTE["red"], width=3)
        badge_cx = min(rx2 + 2, bx2 - 14)
        badge_cy = ry1 - 4 if ("query:" in str(zkey) or "row:" in str(zkey) or ":btn" in str(zkey)) else max(ry1 + 10, (ry1 + ry2) // 2)
        draw_badge(dr, badge_cx, badge_cy, num, bg=PALETTE["red"], r=13)

        cf = fnt(FONT_CN_REG, 14)
        bl = wrap_text(dr, c["text"], cf, sx2 - sx1 - 30)
        extra_h = 34 if c.get("action") else 0
        ch = 40 + len(bl) * 20 + extra_h + 12
        dr.rounded_rectangle([sx1, sy, sx2, sy + ch], radius=12, fill="#ffffff", outline=PALETTE["red"], width=2)
        dr.rounded_rectangle([sx1, sy, sx2, sy + 34], radius=10, fill=PALETTE["red_soft"])
        draw_badge(dr, sx1 + 20, sy + 17, num, bg=PALETTE["red"], r=12)
        dr.text((sx1 + 38, sy + 7), c.get("title", f"步骤 {num}"), font=fnt(FONT_CN_BOLD, 15), fill="#991b1b")
        cy = sy + 40
        for line in bl:
            dr.text((sx1 + 14, cy), line, font=cf, fill=PALETTE["ink2"])
            cy += 20
        if c.get("action"):
            act_txt = f"操作：{c['action']}"
            af = fnt(FONT_CN_BOLD, 12)
            act_max_w = (sx2 - sx1) - 36
            if dr.textlength(act_txt, font=af) > act_max_w:
                while len(act_txt) > 6 and dr.textlength(act_txt + "…", font=af) > act_max_w:
                    act_txt = act_txt[:-1]
                act_txt += "…"
            dr.rounded_rectangle([sx1 + 12, cy + 4, sx2 - 12, cy + 28], radius=5, fill="#f0f9ff", outline="#bae6fd", width=1)
            dr.text((sx1 + 18, cy + 8), act_txt, font=af, fill="#0369a1")
        # Route connector cleanly to ITS OWN target badge (never force all arrows onto bx2-10!)
        src_pt = (sx1 - 2, sy + 18)
        dst_x = min(rx2 + 2, bx2 - 14)
        dst_y = badge_cy
        if zkey == "url":
            ch_y = by1 - 8
            lane_x = bx2 + 12
            pts = [src_pt, (lane_x, sy + 18), (lane_x, ch_y), ((rx1 + rx2) // 2, ch_y), ((rx1 + rx2) // 2, ry1 - 2)]
            for k_i in range(len(pts) - 1):
                dr.line([pts[k_i], pts[k_i + 1]], fill=PALETTE["red"], width=2)
            draw_arrow(dr, pts[-2], pts[-1], color=PALETTE["red"], width=2)
        elif rx2 >= bx2 - 220:
            draw_arrow(dr, src_pt, (dst_x + 12, dst_y), color=PALETTE["red"], width=3)
        else:
            # Left/center target (sidebar, nav:*, kpi:0/1, card:*:0/1): route cleanly via a non-overlapping channel
            ch_y = ah2 + 5 if ("nav" in str(zkey) or zkey == "sidebar") else (max(ah2 + 6, ry1 - 8))
            lane_x = bx2 + 12 + ((ci - 1) * 4)
            pts = [src_pt, (lane_x, sy + 18), (lane_x, ch_y), (badge_cx, ch_y), (badge_cx, max(ch_y, ry1 - 12) if dst_y > ch_y else dst_y)]
            for k_i in range(len(pts) - 1):
                dr.line([pts[k_i], pts[k_i + 1]], fill=PALETTE["red"], width=2)
            draw_arrow(dr, pts[-2], pts[-1], color=PALETTE["red"], width=2)
        sy += ch + 14

    if spec.get("note"):
        ny = h - 82
        dr.rounded_rectangle([38, ny, w - 38, ny + 34], radius=8, fill="#ecfdf5", outline="#10b981", width=2)
        dr.text((54, ny + 7), "初学者通关检查：" + spec["note"], font=fnt(FONT_CN_BOLD, 14), fill="#065f46")

    draw_footer(dr, w, h, spec.get("footer", "字段与结构拆解图 · 配合【云端实拍标注】对照阅读（与本册命令及端口映射 1:1 对应）"))
    return save_png(im, IMG_DIR / spec["output"])


def render_topology_allocation(spec: dict[str, Any]) -> Path:
    """Cluster physical Master / k8s-mgr / Worker placement diagram with DaemonSet strip & disks."""
    w = int(spec.get("width", 1600))
    cols = spec.get("columns", [])
    daemonsets = spec.get("daemonsets", [])
    ingress_bar = spec.get("ingress_bar", "")
    bottom_compare = spec.get("bottom_compare", "")

    n = max(1, len(cols))
    gap = 18
    cw = (w - 80 - gap * (n - 1)) // n
    tmp_dr = ImageDraw.Draw(Image.new("RGB", (w, 100)))

    def col_height(c: dict[str, Any]) -> int:
        hh = 86  # header
        for g in c.get("groups", []):
            hh += 26 + len(g.get("pods", [])) * 46 + 10
        if c.get("disks"):
            hh += 26 + len(c["disks"]) * 24 + 8
        return hh + 14

    max_ch = max([col_height(c) for c in cols] + [300])
    ds_h = 84 if daemonsets else 0
    ing_h = 54 if ingress_bar else 0
    bc_h = 58 if bottom_compare else 0
    note_h = 50 if spec.get("note") else 0
    h = 140 + ing_h + max_ch + ds_h + bc_h + note_h + 62

    im, dr, y0 = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "节点放置拓扑"))
    y = y0 + 8
    if ingress_bar:
        dr.rounded_rectangle([40, y, w - 40, y + 40], radius=10, fill="#0f172a", outline="#38bdf8", width=2)
        dr.text((58, y + 10), ingress_bar, font=pick_mono_or_cn(ingress_bar, 15, bold=True), fill="#e0f2fe")
        y += ing_h

    for i, c in enumerate(cols):
        x1 = 40 + i * (cw + gap)
        x2 = x1 + cw
        ac, bg_s, bd = ACCENTS.get(c.get("accent", "blue"), ACCENTS["blue"])
        dr.rounded_rectangle([x1 + 3, y + 4, x2 + 3, y + max_ch + 4], radius=14, fill="#d4e0ec")
        dr.rounded_rectangle([x1, y, x2, y + max_ch], radius=14, fill="#ffffff", outline=ac, width=2)
        dr.rounded_rectangle([x1, y, x2, y + 76], radius=13, fill=ac)
        dr.rectangle([x1, y + 60, x2, y + 76], fill=ac)
        if c.get("badge"):
            bf = fnt(FONT_CN_BOLD, 11)
            bw = dr.textlength(c["badge"], font=bf) + 12
            dr.rounded_rectangle([x2 - bw - 10, y + 10, x2 - 10, y + 29], radius=6, fill="#ffffff")
            dr.text((x2 - bw - 4, y + 12), c["badge"], font=bf, fill=ac)
        dr.text((x1 + 14, y + 11), c.get("title", ""), font=fnt(FONT_CN_BOLD, 17), fill="#ffffff")
        dr.text((x1 + 14, y + 36), c.get("role", ""), font=fnt(FONT_CN_REG, 12), fill="#e0f2fe")
        dr.text((x1 + 14, y + 54), c.get("spec", ""), font=pick_mono_or_cn(c.get("spec", ""), 11), fill="#bae6fd")

        gy = y + 86
        for g in c.get("groups", []):
            gac, gbg, gbd = ACCENTS.get(g.get("accent", c.get("accent", "slate")), ACCENTS["slate"])
            dr.text((x1 + 14, gy), g.get("label", ""), font=fnt(FONT_CN_BOLD, 12), fill=gac)
            gy += 22
            for pod in g.get("pods", []):
                pac, pbg, pbd = ACCENTS.get(pod.get("accent", g.get("accent", "blue")), ACCENTS["blue"])
                dr.rounded_rectangle([x1 + 12, gy, x2 - 12, gy + 40], radius=7, fill=pbg, outline=pbd, width=1)
                dr.rectangle([x1 + 12, gy + 6, x1 + 16, gy + 34], fill=pac)
                pn = str(pod.get("name", ""))
                dr.text((x1 + 24, gy + 4), pn, font=pick_mono_or_cn(pn, 12, bold=True), fill=PALETTE["ink"])
                pm = str(pod.get("meta", ""))
                dr.text((x1 + 24, gy + 21), pm, font=pick_mono_or_cn(pm, 11), fill=PALETTE["muted"])
                gy += 46
            gy += 6
        if c.get("disks"):
            dy = y + max_ch - (26 + len(c["disks"]) * 24 + 10)
            dr.line([(x1 + 12, dy - 6), (x2 - 12, dy - 6)], fill="#e2e8f0", width=1)
            dr.text((x1 + 14, dy), "持久化磁盘 / 卷挂载", font=fnt(FONT_CN_BOLD, 12), fill="#475569")
            dy += 22
            for dk in c["disks"]:
                dr.rounded_rectangle([x1 + 12, dy, x2 - 12, dy + 20], radius=4, fill="#f1f5f9", outline="#cbd5e1", width=1)
                dr.text((x1 + 18, dy + 2), dk, font=pick_mono_or_cn(dk, 11), fill="#334155")
                dy += 24
    y += max_ch + 12

    if daemonsets:
        dr.rounded_rectangle([40, y, w - 40, y + 72], radius=10, fill="#ecfeff", outline="#0891b2", width=2)
        dr.text((54, y + 8), "跨双 Worker 自动全节点覆盖 · DaemonSets（每台工作节点各运行 1 份）", font=fnt(FONT_CN_BOLD, 13), fill="#155e75")
        dn = len(daemonsets)
        dw = (w - 108 - (dn - 1) * 10) // dn
        for di, ds in enumerate(daemonsets):
            dx1 = 54 + di * (dw + 10)
            dr.rounded_rectangle([dx1, y + 32, dx1 + dw, y + 63], radius=6, fill="#ffffff", outline="#67e8f9", width=1)
            dr.text((dx1 + 8, y + 36), ds["name"], font=pick_mono_or_cn(ds["name"], 11, bold=True), fill="#0e7490")
            dr.text((dx1 + 8, y + 50), ds.get("meta", ""), font=fnt(FONT_CN_REG, 10), fill="#475569")
        y += ds_h

    if bottom_compare:
        dr.rounded_rectangle([40, y, w - 40, y + 46], radius=10, fill="#f5f3ff", outline="#8b5cf6", width=2)
        dr.text((56, y + 12), bottom_compare, font=pick_mono_or_cn(bottom_compare, 14, bold=True), fill="#5b21b6")
        y += bc_h

    if spec.get("note"):
        dr.rounded_rectangle([40, y, w - 40, y + 38], radius=9, fill="#fffbeb", outline="#f59e0b", width=2)
        dr.text((56, y + 9), "关键原则：" + spec["note"], font=fnt(FONT_CN_BOLD, 14), fill="#92400e")

    draw_footer(dr, w, h, spec.get("footer", "对齐 docs/architecture.md：1 Google-managed Master + 1 k8s-mgr + 2 Workers"))
    return save_png(im, IMG_DIR / spec["output"])


def render_step_guide(spec: dict[str, Any]) -> Path:
    """2x2 / 1x4 / 2x3 numbered beginner visual SOP cards."""
    w = int(spec.get("width", 1600))
    steps = spec.get("steps", [])
    layout = spec.get("layout", "2x2")
    cols_n = 4 if layout == "1x4" else (3 if layout == "2x3" else 2)
    rows_n = math.ceil(len(steps) / cols_n)
    gap = 20
    cw = (w - 80 - gap * (cols_n - 1)) // cols_n
    card_h = int(spec.get("card_height", 232 if cols_n == 2 else 268))
    h = 148 + rows_n * card_h + (rows_n - 1) * gap + (62 if spec.get("note") else 24) + 52

    im, dr, y0 = draw_radar_canvas(w, h, spec["title"], spec.get("subtitle", ""), spec.get("tag", "操作流程 SOP"))
    for idx, st in enumerate(steps):
        rr, cc = divmod(idx, cols_n)
        x1 = 40 + cc * (cw + gap)
        x2 = x1 + cw
        sy1 = y0 + 10 + rr * (card_h + gap)
        sy2 = sy1 + card_h
        ac, bg_s, bd = ACCENTS.get(st.get("accent", "blue"), ACCENTS["blue"])
        dr.rounded_rectangle([x1 + 3, sy1 + 4, x2 + 3, sy2 + 4], radius=14, fill="#d4e0ec")
        dr.rounded_rectangle([x1, sy1, x2, sy2], radius=14, fill="#ffffff", outline=ac, width=2)
        dr.rounded_rectangle([x1, sy1, x2, sy1 + 48], radius=13, fill=bg_s)
        dr.rectangle([x1, sy1 + 34, x2, sy1 + 48], fill=bg_s)
        draw_badge(dr, x1 + 28, sy1 + 24, st.get("num", idx + 1), bg=ac, r=15)
        dr.text((x1 + 52, sy1 + 12), st.get("title", ""), font=fnt(FONT_CN_BOLD, 17 if cols_n == 2 else 15), fill=PALETTE["ink"])
        if st.get("badge"):
            bf = fnt(FONT_CN_BOLD, 11)
            bw = dr.textlength(st["badge"], font=bf) + 12
            dr.rounded_rectangle([x2 - bw - 12, sy1 + 13, x2 - 12, sy1 + 35], radius=6, fill=ac)
            dr.text((x2 - bw - 6, sy1 + 16), st["badge"], font=bf, fill="#ffffff")
        yy = sy1 + 58
        if st.get("where"):
            dr.text((x1 + 16, yy), f"位置：{st['where']}", font=fnt(FONT_CN_BOLD, 12), fill=ac)
            yy += 22
        for ln in wrap_text(dr, st.get("desc", ""), fnt(FONT_CN_REG, 14), cw - 32)[:3]:
            dr.text((x1 + 16, yy), ln, font=fnt(FONT_CN_REG, 14), fill=PALETTE["ink2"])
            yy += 20
        if st.get("cmd"):
            yy += 4
            cl = wrap_text(dr, st["cmd"], pick_mono_or_cn(st["cmd"], 12), cw - 46)[:2]
            box_h = len(cl) * 19 + 14
            dr.rounded_rectangle([x1 + 16, yy, x2 - 16, yy + box_h], radius=7, fill="#0f172a")
            cy = yy + 7
            for line in cl:
                dr.text((x1 + 24, cy), line, font=pick_mono_or_cn(line, 12), fill="#38bdf8")
                cy += 19
        if st.get("verify"):
            vy = sy2 - 36
            dr.rounded_rectangle([x1 + 14, vy, x2 - 14, sy2 - 10], radius=6, fill="#ecfdf5", outline="#a7f3d0", width=1)
            dr.text((x1 + 22, vy + 5), f"验收：{st['verify']}", font=fnt(FONT_CN_BOLD, 12), fill="#065f46")

    if spec.get("note"):
        ny = h - 94
        dr.rounded_rectangle([40, ny, w - 40, ny + 36], radius=9, fill="#fffbeb", outline="#f59e0b", width=2)
        dr.text((56, ny + 8), "初学者提醒：" + spec["note"], font=fnt(FONT_CN_BOLD, 14), fill="#92400e")

    draw_footer(dr, w, h, spec.get("footer", "KubeForge · 分步实战操作卡片（先看懂位置与预期，再动手敲命令）"))
    return save_png(im, IMG_DIR / spec["output"])


def render_master_panorama(spec: dict[str, Any] | None = None) -> Path:
    """Regenerate 00_master_architecture_panorama.png with clean 24-vol / 1+1+2 topology (zero v3.0 / 64G)."""
    w, h = 1600, 1240
    im = Image.new("RGB", (w, h), "#070f1d")
    dr = ImageDraw.Draw(im)
    # Subtle dark blueprint grid
    for x in range(0, w, 40):
        dr.line([(x, 0), (x, h)], fill="#0d1a2e", width=1)
    for y in range(0, h, 40):
        dr.line([(0, y), (w, y)], fill="#0d1a2e", width=1)
    # Top gradient accent bar
    dr.rectangle([0, 0, w, 6], fill="#38bdf8")

    # Header
    dr.text((40, 28), "KubeForge · 七层企业级云原生全栈总架构全景图", font=fnt(FONT_CN_BOLD, 34), fill="#f8fafc")
    dr.text((40, 74), "覆盖：VPC/IAM/RBAC · Flannel/Calico · Rook-Ceph · RabbitMQ/Kafka/Redis · Operator · Harbor/Rancher/Kuboard · Tekton/Argo CD · NGINX/Istio · Prometheus/Loki/ELFK/SkyWalking/Pinpoint · Ollama AIOps", font=fnt(FONT_CN_REG, 14), fill="#94a3b8")
    dr.rounded_rectangle([1195, 32, 1398, 66], radius=17, fill="#112240", outline="#38bdf8", width=2)
    dr.text((1213, 39), "24 册 (00-23) · 24 组件", font=fnt(FONT_CN_BOLD, 14), fill="#bae6fd")
    dr.rounded_rectangle([1412, 32, 1560, 66], radius=17, fill="#064e3b", outline="#34d399", width=2)
    dr.text((1428, 39), "赠金 · 闲置 $0.00", font=fnt(FONT_CN_BOLD, 14), fill="#a7f3d0")

    # Outer GCP Cloud boundary
    dr.rounded_rectangle([36, 114, 1564, 1152], radius=16, fill="#0a1628", outline="#1e3a5f", width=2)
    dr.text((56, 128), "Google Cloud: k8s-learn-shy (200 HKD 预算护栏 · 闲置 $0.00)", font=fnt(FONT_CN_BOLD, 15), fill="#38bdf8")
    dr.text((1000, 128), "VPC: k8s-learn-vpc (us-central1) | 1 托管 Master + 1 k8s-mgr + 2 Workers", font=fnt(FONT_CN_REG, 14), fill="#94a3b8")

    # Top entry actors
    actors = [
        ("公网用户 / 灰度测试 / 压测", "HTTPS · X-Canary · traceparent", "P0", "#059669"),
        ("研发提交 · Git 源码仓 & GitOps 仓", "Webhook · PR 变更 · git revert 秒回", "P0", "#059669"),
        ("SRE 工程师 · 7 端口 SSH -L 隧道", "后台零公网暴露 · Kuboard :10088", "P0", "#059669"),
    ]
    ax_w = 486
    for i, (t, s, prio, pcol) in enumerate(actors):
        x1 = 56 + i * (ax_w + 15)
        dr.rounded_rectangle([x1, 160, x1 + ax_w, 224], radius=10, fill="#111f36", outline="#334155", width=2)
        dr.text((x1 + 16, 170), t, font=fnt(FONT_CN_BOLD, 17), fill="#f1f5f9")
        dr.text((x1 + 16, 196), s, font=fnt(FONT_CN_REG, 13), fill="#94a3b8")
        dr.rounded_rectangle([x1 + ax_w - 46, 168, x1 + ax_w - 10, 188], radius=6, fill="#064e3b", outline=pcol, width=1)
        dr.text((x1 + ax_w - 38, 170), prio, font=fnt(FONT_CN_BOLD, 12), fill="#a7f3d0")

    def draw_layer_band(y1: int, y2: int, tag_title: str, tag_sub: str, col: str, bg: str, cards: list[tuple[str, str, str, str]], cols_grid: int | None = None) -> None:
        dr.rounded_rectangle([56, y1, 1544, y2], radius=12, fill=bg, outline=col, width=2)
        dr.rounded_rectangle([56, y1, 214, y2], radius=12, fill=col)
        dr.rectangle([198, y1, 214, y2], fill=col)
        t_lines = wrap_text(dr, tag_title, fnt(FONT_CN_BOLD, 18), 140)
        ly = y1 + (y2 - y1 - len(t_lines) * 26 - 24) // 2
        for tl in t_lines:
            tw = dr.textlength(tl, font=fnt(FONT_CN_BOLD, 18))
            dr.text((56 + (158 - tw) / 2, ly), tl, font=fnt(FONT_CN_BOLD, 18), fill="#ffffff")
            ly += 26
        sw = dr.textlength(tag_sub, font=fnt(FONT_CN_REG, 12))
        dr.text((56 + (158 - sw) / 2, ly + 4), tag_sub, font=fnt(FONT_CN_REG, 12), fill="#e2e8f0")

        nc = cols_grid or len(cards)
        nr = math.ceil(len(cards) / nc)
        gx, gy = 14, 12
        cw_l = (1302 - gx * (nc - 1)) // nc
        ch_l = ((y2 - y1 - 24) - gy * (nr - 1)) // nr
        for idx, (ct, cs, cp, cpc) in enumerate(cards):
            rr, cc = divmod(idx, nc)
            cx1 = 228 + cc * (cw_l + gx)
            cy1 = y1 + 12 + rr * (ch_l + gy)
            dr.rounded_rectangle([cx1, cy1, cx1 + cw_l, cy1 + ch_l], radius=9, fill="#0f1d33", outline="#334155", width=1)
            dr.text((cx1 + 14, cy1 + 11), ct, font=fnt(FONT_CN_BOLD, 16), fill="#f8fafc")
            dr.text((cx1 + 14, cy1 + 37), cs, font=fnt(FONT_CN_REG, 12), fill="#94a3b8")
            dr.rounded_rectangle([cx1 + cw_l - 44, cy1 + 9, cx1 + cw_l - 10, cy1 + 29], radius=6, fill="#0b1728", outline=cpc, width=1)
            dr.text((cx1 + cw_l - 35, cy1 + 11), cp, font=fnt(FONT_CN_BOLD, 11), fill=cpc)

    draw_layer_band(242, 336, "L4 网关与网格", "第 07 / 19 册", "#7c3aed", "#16112b", [
        ("GCE Ingress & Gateway API", "gke-l7 · NEG 直连 · 90/10 金丝雀 · 第 07 册", "P0", "#34d399"),
        ("NGINX Ingress Canary 灰度", "canary-by-header / Cookie / 20% · 第 19 册", "P1", "#38bdf8"),
        ("Istio Service Mesh + Kiali", "istiod + Envoy STRICT mTLS · 熔断 · :20001", "P2", "#c084fc"),
    ])
    draw_layer_band(352, 514, "L3 微服务中间件", "第 06 / 15 / 16 册", "#b45309", "#1d150b", [
        ("kubeforge-frontend (Nginx ×2)", "UID 101 · 静态托管 · /api 反代 · 第 06 册", "P0", "#34d399"),
        ("kubeforge-go v2.2.0 (HPA 2..5)", "UID 10001 · 三探针 · trace_id · /metrics", "P0", "#34d399"),
        ("kubeforge-redis (StatefulSet)", ":6379 · Secret 密码 · NetPol 隔离", "P0", "#34d399"),
        ("RabbitMQ 3 节点 HA 集群", ":5672/:15672 · Erlang Cookie · 第 15 册", "P1", "#38bdf8"),
        ("ZooKeeper + Kafka 3-Broker / KRaft", ":9092 · 削峰解耦总线 · 第 15 / 20 册", "P1", "#38bdf8"),
        ("Custom Go Operator (CRD)", "ServiceHealthCheck (shc) · 15s · 第 16 册", "P2", "#c084fc"),
    ], cols_grid=3)
    draw_layer_band(530, 692, "L5 交付与治理", "第 04/08/12/17/18 册", "#1d4ed8", "#0c1931", [
        ("Jenkins LTS (:8080)", "V1→V2 CI · 跑在 k8s-mgr · 第 08 册", "P0", "#34d399"),
        ("Tekton + Kaniko (:19097)", "无特权 CRD 构建 · 第 18 册", "P2", "#c084fc"),
        ("Artifact Registry (AR)", "0.5Gi 免费 · sha256 · 约 40MB", "P0", "#34d399"),
        ("Harbor 仓库 (:18085)", "Trivy 扫描 · 阻断 · 第 17 册", "P1", "#38bdf8"),
        ("Argo CD v3.6.7 (:18443)", "Pull GitOps · 漂移自愈 · 第 08 册", "P0", "#34d399"),
        ("Kuboard v3 中文面板 (:10088)", "避 10080 · Admin/Viewer 双SA · 第 12 册", "P0", "#34d399"),
        ("Rancher v2.9 (:18444)", "多集群治理 · SSO / Fleet · 第 17 册", "P1", "#38bdf8"),
    ], cols_grid=4)
    draw_layer_band(708, 868, "L6 可观测 APM", "第 09 / 10 / 20 / 21 册", "#0e7490", "#081c24", [
        ("Prometheus + Alertmanager + Grafana", ":19090 / :19093 / :13000 · 已修 512Mi OOM", "P0", "#34d399"),
        ("轻量日志 PLG: Alloy → Loki", "低基数标签 · 5Gi PVC · LogQL 联动 · 第 09 册", "P0", "#34d399"),
        ("企业日志 ELFK: Filebeat→Kafka→LS→ES→Kibana", "削峰填谷 · 倒排全文索引 · :15601 · 第 20 册", "P1", "#38bdf8"),
        ("全链路 APM: SkyWalking (:18088) & Pinpoint", "W3C traceparent / sw8 · HBase · 第 21 册", "P2", "#c084fc"),
    ], cols_grid=2)
    draw_layer_band(884, 976, "L7 AI / LLM", "第 22 册 AIOps", "#be123c", "#210e19", [
        ("POST /api/ai/diagnose 网关", "告警入参 → 离线规则兜底 · 第 22 册", "P2", "#c084fc"),
        ("Ollama + Open WebUI (CPU 实测)", "qwen2.5:0.5b · :11434 / :18090 · 第 22 册", "P2", "#c084fc"),
        ("GPU 生产蓝图: vLLM + KEDA", "NVIDIA L4 · CephFS RWX · 人工审批护栏", "P2", "#c084fc"),
    ])
    draw_layer_band(992, 1084, "L2 网络与存储", "第 13 / 14 册", "#047857", "#071f18", [
        ("Flannel (CNI)", "VXLAN / Host-GW · 无 NetPol · 第 13 册", "P1", "#38bdf8"),
        ("Calico (CNI)", "IPIP / BGP · NetPol 标杆 · 第 13 册", "P1", "#38bdf8"),
        ("GCE PD (standard-rwo)", "托管云盘 CSI · RWO · 第 09 册", "P0", "#34d399"),
        ("Rook-Ceph (:17000)", "3×20G 裸盘 · RBD / CephFS / RGW", "P1", "#38bdf8"),
    ])
    draw_layer_band(1100, 1140, "L1 云底座与权限", "第 01 / 02 / 03 / 05 册", "#475569", "#111827", [
        ("VPC 三段 CIDR · 防火墙 · IAP (10.10/10.20/10.30)", "最小暴露 · 第 02 册", "P0", "#34d399"),
        ("GCP IAM + Workload Identity + RBAC", "SA 最小权限 · 403 避坑 · 第 03 册", "P0", "#34d399"),
        ("GKE 1.36 Spot + k8s-mgr (1+1+2 拓扑)", "4C16G / 8C32G Ubuntu 24.04 · $0 关停", "P0", "#34d399"),
    ])
    # Fix L1 cards text y spacing for compact 40px band -> actually redraw slightly taller L1 below:
    dr.rectangle([0, 1094, w, h], fill="#070f1d")
    dr.rounded_rectangle([36, 1090, 1564, 1188], radius=12, fill="#0a1628", outline="#1e3a5f", width=2)
    draw_layer_band(1096, 1182, "L1 云底座与权限", "第 01/02/03/05 册", "#475569", "#111827", [
        ("VPC 三段 CIDR + 防火墙 + IAP", "10.10 / 10.20 / 10.30 · 最小暴露 · 第 02 册", "P0", "#34d399"),
        ("GCP IAM + Workload Identity + RBAC", "serviceAccountUser / 403 避坑 · 第 03 册", "P0", "#34d399"),
        ("GKE 1.36 Spot (1+1+2 节点)", "standard 4C/16G / fullstack 8C/32G · Ubuntu 24.04", "P0", "#34d399"),
    ])

    # Bottom bus legend
    legend = [
        ("流量 / 灰度 / mTLS", "#a855f7"),
        ("CI/CD + GitOps", "#34d399"),
        ("指标 / 双轨日志 / APM", "#38bdf8"),
        ("Rook-Ceph / 云盘 I/O", "#f59e0b"),
        ("LLM AIOps 诊断", "#fb7185"),
    ]
    lx = 56
    for ltxt, lcol in legend:
        dr.line([(lx, 1212), (lx + 34, 1212)], fill=lcol, width=4)
        dr.text((lx + 42, 1202), ltxt, font=fnt(FONT_CN_BOLD, 13), fill="#cbd5e1")
        lx += int(dr.textlength(ltxt, font=fnt(FONT_CN_BOLD, 13))) + 72
    dr.text((1040, 1202), "优先级：  P0 必会核心    P1 企业进阶    P2 架构差异化", font=fnt(FONT_CN_BOLD, 13), fill="#94a3b8")

    # Side bus highlight rails matching legend colors
    dr.line([(46, 286), (46, 1038)], fill="#a855f7", width=4)  # Traffic/mTLS/Storage rail left
    dr.line([(1554, 420), (1554, 820)], fill="#34d399", width=4)  # GitOps rail right
    dr.line([(1554, 720), (1554, 940)], fill="#38bdf8", width=4)  # Telemetry/AIOps rail right

    out_name = spec["output"] if spec and spec.get("output") else "00_master_architecture_panorama.png"
    return save_png(im, IMG_DIR / out_name)


def render_00a_topology() -> Path:
    """Replace stale 00a (64GiB/n2-highmem-4/v3.0) with accurate 1 Master + 1 k8s-mgr + 2 Workers topology."""
    spec = {
        "output": "00a_kubeforge_arch_status_annotated.png",
        "title": "KubeForge 真实集群节点布局与 24 组件物理放置总览",
        "subtitle": "1 Google-managed Master + 1 集群外管理机 k8s-mgr + 2 台 Spot Worker (Ubuntu 24.04 · standard 4C16G / fullstack 8C32G)",
        "tag": "集群拓扑实景",
        "ingress_bar": "公网入口：Gateway / Ingress HTTPS (仅 80/443)    |    管理入口：k8s-mgr 7 端口 SSH -L 隧道 (10088/13000/18085/18443/18444/19090/19097)",
        "columns": [
            {
                "title": "GKE Control Plane",
                "role": "Google 全托管 · Zonal 单可用区",
                "spec": "Free Tier $74.40/月抵扣 · 不可 SSH",
                "accent": "slate",
                "badge": "托管 Master",
                "groups": [
                    {"label": "控制面核心组件", "accent": "slate", "pods": [
                        {"name": "kube-apiserver", "meta": "TLS :443 · Audit Log · Admission", "accent": "slate"},
                        {"name": "etcd (托管多副本)", "meta": "0 节点休眠时 100% 保留对象", "accent": "slate"},
                        {"name": "scheduler / controller-mgr", "meta": "调度 / HPA / 控制器调谐", "accent": "slate"},
                        {"name": "cloud-controller-manager", "meta": "VPC-Native Alias IP & GCE NEG", "accent": "sky"},
                    ]},
                ],
                "disks": ["托管 etcd 状态卷 (Google 维护)", "Cloud Logging 控制面审计流"],
            },
            {
                "title": "k8s-mgr (管理机)",
                "role": "集群外独立 VM · e2-medium",
                "spec": "2 vCPU / 4 GiB · 无业务流量",
                "accent": "blue",
                "badge": "独立控制端",
                "groups": [
                    {"label": "Docker 工具栈 (不占 GKE RAM)", "accent": "blue", "pods": [
                        {"name": "Kuboard v3.5.2.9", "meta": "127.0.0.1:10088 (避 10080 拦截)", "accent": "blue"},
                        {"name": "Jenkins LTS", "meta": "127.0.0.1:8080 · CI 流水线", "accent": "blue"},
                        {"name": "Harbor / Rancher", "meta": ":18085 / :18444 按册按需启", "accent": "violet"},
                        {"name": "gcloud / kubectl / helm / trivy", "meta": "统一运维与扫描 CLI 跳板", "accent": "sky"},
                    ]},
                ],
                "disks": ["30GB pd-standard 系统与工具盘", "jenkins_home & kuboard_data 卷"],
            },
            {
                "title": "worker-node-1 (Spot)",
                "role": "us-central1-a · UBUNTU_CONTAINERD",
                "spec": "e2-standard-2 (4C16G) / -4 (8C32G)",
                "accent": "emerald",
                "badge": "Worker A",
                "groups": [
                    {"label": "无状态与网关 (反亲和分散)", "accent": "emerald", "pods": [
                        {"name": "kubeforge-frontend / go", "meta": "UID 101 / 10001 · HPA 2..5", "accent": "emerald"},
                        {"name": "istiod / ingress-nginx", "meta": "Gateway / Header 灰度 / mTLS", "accent": "violet"},
                    ]},
                    {"label": "有状态与可观测主分片", "accent": "amber", "pods": [
                        {"name": "redis-0 / rabbitmq-0 / zk-0", "meta": "StatefulSet · 有序身份与 PVC", "accent": "amber"},
                        {"name": "prometheus / grafana (512Mi)", "meta": "RED 指标看板 + Alertmanager", "accent": "cyan"},
                        {"name": "rook-ceph-mon-a / osd-0", "meta": "Ubuntu 原生 rbd/ceph 内核", "accent": "emerald"},
                    ]},
                ],
                "disks": ["50GB pd-standard 系统盘", "rook-osd 20GB 裸盘 ×1-2 (按册)"],
            },
            {
                "title": "worker-node-2 (Spot)",
                "role": "us-central1-a · UBUNTU_CONTAINERD",
                "spec": "e2-standard-2 (4C16G) / -4 (8C32G)",
                "accent": "emerald",
                "badge": "Worker B",
                "groups": [
                    {"label": "无状态与控制器 (反亲和热备)", "accent": "emerald", "pods": [
                        {"name": "kubeforge-frontend / go", "meta": "单点故障时无损承接流量", "accent": "emerald"},
                        {"name": "argocd-server / tekton / shc", "meta": "GitOps 同步 + Go Operator", "accent": "blue"},
                    ]},
                    {"label": "日志 / APM / AI 推理分片", "accent": "rose", "pods": [
                        {"name": "rabbitmq-1 / kafka-0", "meta": "3 副本消息削峰高可用分片", "accent": "amber"},
                        {"name": "loki / elasticsearch / kibana", "meta": "双轨日志 PLG vs ELFK", "accent": "cyan"},
                        {"name": "skywalking-oap / ollama 0.5b", "meta": "Trace 追踪 + 397MB 本地 LLM", "accent": "rose"},
                    ]},
                ],
                "disks": ["50GB pd-standard 系统盘", "loki 5Gi / es 10Gi PVC (按册)"],
            },
        ],
        "daemonsets": [
            {"name": "calico-node", "meta": "L3/L4 NetPol", "accent": "emerald"},
            {"name": "alloy (日志)", "meta": "容器 JSON 采集", "accent": "cyan"},
            {"name": "filebeat (ELFK)", "meta": "送入 Kafka 削峰", "accent": "cyan"},
            {"name": "node-exporter", "meta": "CPU/内存/盘指标", "accent": "sky"},
            {"name": "kube-proxy", "meta": "Service 转发规则", "accent": "slate"},
            {"name": "gke-metrics-agent", "meta": "托管监控代理", "accent": "slate"},
            {"name": "csi-rbd/cephfs", "meta": "存储挂载驱动", "accent": "amber"},
        ],
        "bottom_compare": "本地 kubeadm 1:1 映射：3 自管 Master (Keepalived+HAProxy+etcd)  +  1 Ops 跳板机  +  3 Worker 节点  <->  GKE 托管控制面 + 1 k8s-mgr + 2 Workers",
        "note": "全量 24 组件同时在线真实工作集约 22-26 GiB（fullstack 8C/32G 完美覆盖）；日常分节学习用 standard 4C/16G 即可省下约 50% 算力费。",
        "footer": "对齐 docs/architecture.md（1 托管 Master + 1 k8s-mgr + 2 Workers · 全栈 24 册统一标准）",
    }
    return render_topology_allocation(spec)


DISPATCH = {
    "arch_flow": render_arch_flow,
    "terminal_board": render_terminal_board,
    "yaml_anatomy": render_yaml_anatomy,
    "comparison_matrix": render_comparison_matrix,
    "webui_walkthrough": render_webui_walkthrough,
    "topology_allocation": render_topology_allocation,
    "step_guide": render_step_guide,
    "master_panorama": render_master_panorama,
}


def render_specs(specs: list[dict[str, Any]]) -> list[Path]:
    outs = []
    for sp in specs:
        fn = DISPATCH[sp["type"]]
        p = fn(sp)
        outs.append(p)
        print(f"RENDERED {p.name} ({p.stat().st_size:,} B)")
    return outs


SMOKE_FOUNDATION_SPECS = [
    {
        "type": "comparison_matrix",
        "output": "00b_three_tier_sizing_matrix.png",
        "title": "科学三档弹性集群规格矩阵：按学习阶段精准匹配算力",
        "subtitle": "全部 24 个组件同时常驻真实工作集约 22-26 GiB；分节学习用 4C/16G 即可兼顾流畅与极低账单",
        "tag": "弹性规格",
        "columns": [
            {
                "title": "Minimal · 零集群底座",
                "sub": "仅 k8s-mgr + 本地 kind",
                "accent": "slate",
                "badge": "GKE $0",
                "items": [
                    {"k": "节点配置", "v": "1 x e2-medium (2 vCPU / 4 GiB)\n无托管 GKE Worker 节点"},
                    {"k": "适用册号", "v": "第 00-04、13、23 册\n(架构/账号/VPC/IAM/Flannel/面试)"},
                    {"k": "预估费用", "v": "约 $0.02/h（关机后 $0/h）"},
                    {"k": "启动命令", "v": "resume_lab.sh --chapter 01"},
                ],
            },
            {
                "title": "Standard · 分节实战",
                "sub": "2 x e2-standard-2 Spot",
                "accent": "emerald",
                "badge": "默认推荐",
                "recommended": True,
                "items": [
                    {"k": "节点配置", "v": "4 vCPU / 16 GiB RAM\n实际可分配 ~11.8 GiB\nUBUNTU_CONTAINERD"},
                    {"k": "适用册号", "v": "90% 课程章节（05-12、14-22）\nCore + 任意 1-2 个进阶实验"},
                    {"k": "预估费用", "v": "约 $0.04/h（配合 0 节点休眠）"},
                    {"k": "启动命令", "v": "up_gke.sh --mode=standard"},
                ],
            },
            {
                "title": "Full-Stack · 全栈联调",
                "sub": "2 x n2-standard-4 Spot",
                "accent": "blue",
                "badge": "24 组件同跑",
                "items": [
                    {"k": "节点配置", "v": "8 vCPU / 32 GiB RAM\n实际可分配 ~27.0 GiB\nUBUNTU_CONTAINERD"},
                    {"k": "适用册号", "v": "第 21 册双 APM 全量压测\n七层全栈 24 组件同时在线"},
                    {"k": "预估费用", "v": "约 $0.08/h（零内存冗余浪费）"},
                    {"k": "启动命令", "v": "up_gke.sh --mode=fullstack"},
                ],
            },
        ],
        "note": "默认统一选用 UBUNTU_CONTAINERD 镜像，从 Core 平滑切入第 14 册 Rook-Ceph 无需重建集群。",
    },
    {
        "type": "comparison_matrix",
        "output": "00c_kubeadm_vs_gke_bridge.png",
        "title": "本地 kubeadm 学习者上云全景迁移对照表",
        "subtitle": "把你在本地 VMware / VirtualBox 里学过的概念，1:1 映射到公有云托管集群与企业生产环境",
        "tag": "平滑迁云",
        "columns": [
            {
                "title": "控制面与节点",
                "sub": "Master / Worker 托管边界",
                "accent": "sky",
                "items": [
                    {"k": "本地 kubeadm", "v": "自管 etcdctl 快照与静态 Pod\n手写证书轮换与 HA VIP (Keepalived)"},
                    {"k": "GCP GKE 1.36", "v": "控制面 Google 全托管（Zonal 免费）\n只需管理 Worker 节点池与 Spot"},
                    {"k": "排障差异", "v": "无法 SSH Master；通过 Cloud Audit\nLog 与控制面事件排查调度问题"},
                ],
            },
            {
                "title": "网络与入口网关",
                "sub": "CNI / LoadBalancer / Ingress",
                "accent": "violet",
                "items": [
                    {"k": "本地 kubeadm", "v": "Flannel VXLAN / Calico BGP\nMetalLB (<pending> 需配地址池)"},
                    {"k": "GCP GKE 1.36", "v": "VPC-Native IP Alias 零封装直通\nGCE Gateway API + NEG 直达 Pod"},
                    {"k": "面试加分点", "v": "讲清三段 CIDR 避免与公司内网\n或 Cloud SQL VPC 对等网段冲突"},
                ],
            },
            {
                "title": "存储与身份权限",
                "sub": "StorageClass / IAM / RBAC",
                "accent": "emerald",
                "items": [
                    {"k": "本地 kubeadm", "v": "NFS / Longhorn / Rook-Ceph\n仅 K8s RBAC + 静态 kubeconfig"},
                    {"k": "GCP GKE 1.36", "v": "standard-rwo 云盘 + Ubuntu Rook\nGCP IAM + Workload Identity 免密钥"},
                    {"k": "最常见真坑", "v": "节点 SA 缺 AR Reader 拉镜像 403\nCOS 缺 rbd 内核模块致 Ceph 失败"},
                ],
            },
        ],
        "note": "学完本项目同时具备自建 kubeadm 底层原理 + 公有云托管 GKE/ACK/EKS 生产实战双重视角。",
        "footer": "KubeForge · kubeadm <-> GKE 迁移对照（第 02/03/05/13/14/19 册含逐项速查框）",
    },
    {
        "type": "arch_flow",
        "output": "05d_hibernate_zero_node_flow.png",
        "title": "隔夜 0 节点休眠 vs 跨周彻底销毁：省钱不丢实验进度闭环",
        "subtitle": "利用 Zonal GKE 控制面免费额度，连续学习期保留 100% 集群对象状态，算力费用归 $0/h",
        "tag": "生命周期",
        "rows": [
            {
                "label": "日常下课\n(隔夜休眠)",
                "accent": "emerald",
                "height": 150,
                "nodes": [
                    {"id": "p1", "title": "检查/清理 LB 规则", "badge": "pause_lab.sh", "body": "检测活跃 Rook 防误清\n--detach-lb 删所有 LB\n避免 $0.025/h 规则计费", "accent": "emerald", "num": 1},
                    {"id": "p2", "title": "节点池缩至 0 台", "badge": "etcd 保留", "body": "gcloud container clusters\nresize --num-nodes=0\nNS/CRD/Helm/RBAC 全留", "accent": "blue", "num": 2},
                    {"id": "p3", "title": "停止管理机 k8s-mgr", "badge": "盘数据持久化", "body": "instances stop k8s-mgr\n保留 jenkins_home 与\nkuboard_data Docker 卷", "accent": "emerald", "num": 3},
                ],
            },
            {
                "label": "次日上课\n(2分钟恢复)",
                "accent": "blue",
                "height": 150,
                "nodes": [
                    {"id": "r1", "title": "拉起 k8s-mgr", "badge": "resume_lab.sh", "body": "从本机 Git Bash 执行!\n启动获取新临时公网 IP\n无需重装 Helm/Trivy/CLI", "accent": "blue", "num": 4},
                    {"id": "r2", "title": "节点池 0 -> 2 台", "badge": "约 90 秒", "body": "读取 currentNodeCount\n若已销毁则按 --chapter\n自动建 4C/16G 集群", "accent": "blue", "num": 5},
                    {"id": "r3", "title": "刷新隧道继续实战", "badge": "tunnel_helper", "body": "自动输出统一 7 端口\nSSH -L (10088/13000/..)\nKuboard/Grafana 秒连", "accent": "blue", "num": 6},
                ],
            },
        ],
        "arrows": [
            {"from": "p1", "to": "p2", "label": "确认"},
            {"from": "p2", "to": "p3", "label": "归零"},
            {"from": "p3", "to": "r1", "label": "次日唤醒", "color": "#0284c7"},
            {"from": "r1", "to": "r2", "label": "扩缩"},
            {"from": "r2", "to": "r3", "label": "就绪"},
        ],
        "note": "必须在【本机 Git Bash / WSL】执行 pause_lab.sh（切勿在 k8s-mgr 内运行）；停超 3 天请彻底销毁归零。",
        "footer": "KubeForge · 隔夜 0 节点休眠与次日恢复闭环（第 05 / 11 册详述）",
    },
    {
        "type": "terminal_board",
        "output": "05e_resume_chapter_terminal_annotated.png",
        "title": "分节学习一键休眠与次日恢复脚本执行演示",
        "subtitle": "对照 pause_lab.sh 与 resume_lab.sh --chapter 14 的标准输出，新手零记忆负担",
        "tag": "脚本实操",
        "term_title": "bash · pause_lab.sh / resume_lab.sh",
        "lines": [
            "$ bash scripts/pause_lab.sh --detach-lb",
            "=== [1/4] Inspect billable LoadBalancers / Ingress / Gateway ===",
            "No billable LoadBalancer Services detected.",
            "=== [2/4] Hibernate GKE worker pool (default-pool) -> 0 nodes ===",
            "Resizing k8s-learn-gke... done.  (etcd state 100% preserved!)",
            "=== [4/4] Stop management VM k8s-mgr ===",
            "Stopping instance(s) k8s-mgr... done.",
            "",
            "$ bash scripts/resume_lab.sh --chapter 14",
            "=== [1/4] Start management VM k8s-mgr ===",
            "k8s-mgr external IP: <Ephemeral_IP>",
            "=== [2/4] Resume or create GKE cluster (target mode=standard) ===",
            "Hibernated cluster found (0 nodes). Scaling default-pool back to 2 nodes...",
            "=== [3/4] Refresh kubeconfig & verify nodes ===",
            "node/gke-k8s-learn-gke-...-hppv   Ready   v1.36.6-gke.1146000",
            "node/gke-k8s-learn-gke-...-s4hn   Ready   v1.36.6-gke.1146000",
            "=== [4/4] Windows SSH 7-Port Tunnel Helper ===",
            "  powershell -ExecutionPolicy Bypass -File scripts/tunnel_helper.ps1",
        ],
        "callouts": [
            {"line_start": 1, "line_end": 7, "title": "隔夜休眠清理", "text": "自动检测并清理收费的 LoadBalancer 规则，节点缩 0 并停管理机，次日无需重装环境。"},
            {"line_start": 9, "line_end": 13, "title": "按册智能选档", "text": "自动为第 14 册匹配 standard (4C/16G) 规格，并检测是否已有 0 节点休眠集群可秒级唤醒。"},
            {"line_start": 14, "line_end": 18, "title": "一键隧道续接", "text": "节点 Ready 后直接运行 PowerShell 隧道脚本，Kuboard/Grafana/Argo CD 即刻恢复访问。"},
        ],
        "note": "本图展示 scripts/pause_lab.sh 与 resume_lab.sh 标准控制流；真实销毁日志见 evidence/ 与 docs/cost-and-destroy.md。",
    },
]


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: render_course_diagrams.py --smoke-foundation | --regen-legacy | <spec.json> ...")
        sys.exit(1)
    if sys.argv[1] == "--smoke-foundation":
        render_specs(SMOKE_FOUNDATION_SPECS)
        return
    if sys.argv[1] == "--regen-legacy":
        p1 = render_master_panorama()
        print(f"RENDERED {p1.name} ({p1.stat().st_size:,} B)")
        p2 = render_00a_topology()
        print(f"RENDERED {p2.name} ({p2.stat().st_size:,} B)")
        render_specs(SMOKE_FOUNDATION_SPECS)
        for nm in ["r13.json", "r16.json", "r22.json", "r24.json"]:
            sp = json.loads((ROOT / "scripts" / "specs" / nm).read_text(encoding="utf-8"))
            render_specs(sp if isinstance(sp, list) else [sp])
        return
    for arg in sys.argv[1:]:
        p = Path(arg)
        specs = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(specs, dict):
            specs = [specs]
        render_specs(specs)


if __name__ == "__main__":
    main()
