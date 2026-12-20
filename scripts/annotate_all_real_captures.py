"""Batch-desensitize and annotate authentic real screenshots with PII blur, red boxes, and numbered pills.

Spec format (JSON list):
{
  "input": "docs/images/raw/real_gcp/03k_real_wi_sa_permissions.png",
  "output": "docs/images/03k_real_wi_sa_permissions_annotated.png",
  "blur_boxes": [[x1, y1, x2, y2, "MASK LABEL"], ...],  // normalized 0..1 OR pixel coords (>1)
  "annotations": [
    {"num": 1, "box": [nx1, ny1, nx2, ny2], "label": "说明标签", "arrow_from": [ax, ay], "arrow_to": [tx, ty], "label_pos": [lx, ly]}
  ],
  "auto_blur_gcp_avatar": true,  // blurs top-right GCP Console avatar & project selector menu cleanly
  "header_strip": "GCP Console 实拍 · 已脱敏"  // optional top caption ribbon
}
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    cands = (
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]
        if bold
        else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf"]
    )
    for p in cands:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def to_px(box: list, w: int, h: int) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = box[:4]
    if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 1.01:
        return (int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h))
    return (int(x1), int(y1), int(x2), int(y2))


def to_pt(pt: list, w: int, h: int) -> tuple[int, int]:
    x, y = pt[0], pt[1]
    if max(abs(x), abs(y)) <= 1.01:
        return (int(x * w), int(y * h))
    return (int(x), int(y))


def draw_arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], color: str = "#E11D48", width: int = 4, head_len: int = 16) -> None:
    draw.line([start, end], fill=(255, 255, 255, 225), width=width + 4)
    draw.line([start, end], fill=color, width=width)
    ang = math.atan2(end[1] - start[1], end[0] - start[0])
    p1 = (end[0] - head_len * math.cos(ang - math.pi / 6), end[1] - head_len * math.sin(ang - math.pi / 6))
    p2 = (end[0] - head_len * math.cos(ang + math.pi / 6), end[1] - head_len * math.sin(ang + math.pi / 6))
    draw.polygon([end, p1, p2], fill=color)


def blur_rect(img: Image.Image, box_px: tuple[int, int, int, int], mask_text: str = "") -> None:
    bx1, by1, bx2, by2 = max(0, box_px[0]), max(0, box_px[1]), min(img.width, box_px[2]), min(img.height, box_px[3])
    if bx2 <= bx1 or by2 <= by1:
        return
    crop = img.crop((bx1, by1, bx2, by2)).filter(ImageFilter.GaussianBlur(radius=16))
    img.paste(crop, (bx1, by1))
    d = ImageDraw.Draw(img)
    if mask_text:
        d.rectangle([bx1, by1, bx2, by2], fill=(15, 23, 42, 220))
        f = load_font(13, bold=False)
        tb = d.textbbox((0, 0), mask_text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        if tw + 8 <= bx2 - bx1 and th + 4 <= by2 - by1:
            d.text(((bx1 + bx2 - tw) // 2 - tb[0], (by1 + by2 - th) // 2 - tb[1]), mask_text, fill="#CBD5E1", font=f)


def process_one(spec: dict) -> None:
    inp = Path(spec["input"])
    if not inp.is_absolute():
        inp = ROOT / inp
    out = Path(spec["output"])
    if not out.is_absolute():
        out = ROOT / out

    img = Image.open(inp).convert("RGBA")
    if "crop" in spec:
        cx1, cy1, cx2, cy2 = to_px(spec["crop"], img.width, img.height)
        img = img.crop((cx1, cy1, cx2, cy2))

    # Downscale very large HiDPI captures smoothly to max width 1600
    if img.width > 1600:
        nh = int(img.height * (1600 / img.width))
        img = img.resize((1600, nh), Image.Resampling.LANCZOS)

    w, h = img.size

    if spec.get("auto_blur_gcp_avatar", False):
        # Detect the dark-green GCP account avatar circle in the top bar (works whether right drawer is open or closed!)
        px = img.load()
        y_hi = min(64, h)
        x_lo = int(w * 0.68)
        hits = []
        for yy in range(4, y_hi):
            for xx in range(x_lo, w - 2):
                r, g, b, _ = px[xx, yy]
                if r < 55 and g > 70 and g < 135 and b < 95 and (g - r) > 25:
                    hits.append((xx, yy))
        if len(hits) >= 40:
            xs = [p[0] for p in hits]
            ys = [p[1] for p in hits]
            blur_rect(img, (min(xs) - 6, min(ys) - 6, max(xs) + 6, max(ys) + 6), "")
        else:
            blur_rect(img, (w - 58, 4, w - 6, 52), "")

    for b in spec.get("blur_boxes", []):
        mtxt = str(b[4]) if len(b) >= 5 else ""
        blur_rect(img, to_px(b, w, h), mtxt)

    # Optional crisp header banner above screenshot (zero overlap with UI controls!)
    banner_h = 0
    header_strip = spec.get("header_strip", "")
    if header_strip:
        banner_h = 44
        canvas = Image.new("RGBA", (w, h + banner_h), (15, 23, 42, 255))
        bd = ImageDraw.Draw(canvas)
        bd.rectangle([0, 0, w, banner_h], fill=(15, 23, 42, 255))
        bd.rectangle([0, banner_h - 2, w, banner_h], fill=(14, 165, 233, 255))
        badge_f = load_font(14, bold=True)
        bd.rounded_rectangle([14, 9, 128, 35], radius=6, fill=(2, 132, 199, 255))
        bd.text((25, 12), "云端实拍标注", fill="#FFFFFF", font=badge_f)
        bd.text((142, 11), header_strip, fill="#E2E8F0", font=load_font(17, bold=True))
        rt = "已脱敏 · 零个人隐私"
        rf = load_font(13, bold=False)
        rb = bd.textbbox((0, 0), rt, font=rf)
        bd.text((w - (rb[2] - rb[0]) - 16, 13), rt, fill="#94A3B8", font=rf)
        canvas.paste(img, (0, banner_h))
        img = canvas

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    f_label = load_font(17, bold=True)
    f_badge = load_font(16, bold=True)

    for item in spec.get("annotations", []):
        color = item.get("color", "#E11D48")
        x1, y1, x2, y2 = to_px(item["box"], w, h)
        y1 += banner_h
        y2 += banner_h
        draw.rectangle([x1 - 2, y1 - 2, x2 + 2, y2 + 2], outline=(255, 255, 255, 225), width=3)
        draw.rectangle([x1, y1, x2, y2], fill=(225, 29, 72, 18), outline=color, width=3)

        num = str(item.get("num", ""))
        label = item.get("label", "")

        if num and "arrow_from" not in item:
            bx, by = max(16, x1), max(16 + banner_h, y1)
            draw.ellipse([bx - 14, by - 14, bx + 14, by + 14], fill=color, outline="#FFFFFF", width=2)
            nb = draw.textbbox((0, 0), num, font=f_badge)
            draw.text((bx - (nb[2] - nb[0]) // 2 - nb[0], by - (nb[3] - nb[1]) // 2 - nb[1]), num, fill="#FFFFFF", font=f_badge)

        if "arrow_from" in item:
            ax, ay = to_pt(item["arrow_from"], w, h)
            tx, ty = to_pt(item["arrow_to"], w, h)
            ay += banner_h
            ty += banner_h
            draw_arrow(draw, (ax, ay), (tx, ty), color=color, width=4, head_len=15)

        if label:
            tb = draw.textbbox((0, 0), label, font=f_label)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            badge_w = 32 if num else 0
            box_w = badge_w + tw + 24
            box_h = max(th + 14, 34)
            if "label_pos" in item:
                lx, ly = to_pt(item["label_pos"], w, h)
                ly += banner_h
            elif "arrow_from" in item:
                ax, ay = to_pt(item["arrow_from"], w, h)
                ay += banner_h
                lx = ax - box_w // 2
                ly = ay - box_h - 6
            else:
                lx, ly = x1, max(banner_h + 6, y1 - box_h - 6)
            lx = max(8, min(img.width - box_w - 8, lx))
            ly = max(banner_h + 6, min(img.height - box_h - 8, ly))
            draw.rounded_rectangle([lx, ly, lx + box_w, ly + box_h], radius=8, fill=(15, 23, 42, 238), outline=color, width=2)
            tx_pos = lx + 12
            if num:
                by_mid = ly + box_h // 2
                draw.ellipse([lx + 8, by_mid - 12, lx + 32, by_mid + 12], fill=color)
                nb = draw.textbbox((0, 0), num, font=f_badge)
                draw.text((lx + 20 - (nb[2] - nb[0]) // 2 - nb[0], by_mid - (nb[3] - nb[1]) // 2 - nb[1]), num, fill="#FFFFFF", font=f_badge)
                tx_pos = lx + badge_w + 10
            draw.text((tx_pos, ly + box_h // 2 - th // 2 - tb[1]), label, fill="#FFFFFF", font=f_label)

    # Bottom mini strip if notes exist
    out_img = Image.alpha_composite(img, overlay).convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    # Save crisp RGB PNG (quantize lightly ONLY if >480 KiB to stay well under Cloudflare Pages/fast-load budget)
    out_img.save(out, format="PNG", optimize=True, compress_level=9)
    if out.stat().st_size > 480 * 1024:
        q = out_img.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        q.save(out, format="PNG", optimize=True, compress_level=9)
    print(f"ANNOTATED {out.name} ({out_img.width}x{out_img.height}, {out.stat().st_size:,} B)", flush=True)


def main() -> None:
    specs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for s in specs:
        process_one(s)


if __name__ == "__main__":
    main()
