"""Annotate GCP Console screenshots with red rectangles, arrows, and step badges."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    color: str = "#FF1E1E",
    width: int = 5,
    head_len: int = 18,
) -> None:
    draw.line([start, end], fill=(255, 255, 255, 210), width=width + 4)
    draw.line([start, end], fill=color, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    p1 = (
        end[0] - head_len * math.cos(angle - math.pi / 6),
        end[1] - head_len * math.sin(angle - math.pi / 6),
    )
    p2 = (
        end[0] - head_len * math.cos(angle + math.pi / 6),
        end[1] - head_len * math.sin(angle + math.pi / 6),
    )
    draw.polygon([end, p1, p2], fill=color)


def annotate_one(spec: dict) -> None:
    img = Image.open(spec["input"]).convert("RGBA")
    # Optional desensitization blur/mask boxes BEFORE drawing red annotations
    for box in spec.get("blur_boxes", []):
        from PIL import ImageFilter
        bx1, by1, bx2, by2 = box[:4]
        bx1, by1 = max(0, bx1), max(0, by1)
        bx2, by2 = min(img.width, bx2), min(img.height, by2)
        if bx2 > bx1 and by2 > by1:
            crop = img.crop((bx1, by1, bx2, by2)).filter(ImageFilter.GaussianBlur(radius=14))
            img.paste(crop, (bx1, by1))
            if len(box) >= 5 and box[4]:
                d_mask = ImageDraw.Draw(img)
                d_mask.rectangle([bx1, by1, bx2, by2], fill=(20, 24, 34, 210))
                mf = _load_font(15)
                tb = d_mask.textbbox((0, 0), str(box[4]), font=mf)
                d_mask.text(
                    ((bx1 + bx2) // 2 - (tb[2] - tb[0]) // 2 - tb[0], (by1 + by2) // 2 - (tb[3] - tb[1]) // 2 - tb[1]),
                    str(box[4]), fill="#CBD5E1", font=mf,
                )
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font_label = _load_font(19)
    font_badge = _load_font(18)

    for item in spec.get("annotations", []):
        color = item.get("color", "#FF1E1E")
        x1, y1, x2, y2 = item["box"]
        # Subtle white outer halo + bold 5px red rectangle
        draw.rectangle([x1 - 2, y1 - 2, x2 + 2, y2 + 2], outline=(255, 255, 255, 220), width=3)
        draw.rectangle([x1, y1, x2, y2], fill=(255, 30, 30, 22), outline=color, width=4)

        num = str(item.get("num", ""))
        label = item.get("label", "")
        if "arrow_from" in item:
            ax, ay = item["arrow_from"]
            tx, ty = item.get("arrow_to", [(x1 + x2) // 2, y1])
            _draw_arrow(draw, (ax, ay), (tx, ty), color=color, width=5)

            if label:
                bbox = draw.textbbox((0, 0), label, font=font_label)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                pad_x, pad_y = 12, 8
                badge_w = 34 if num else 0
                box_w = badge_w + tw + pad_x * 2
                box_h = max(th + pad_y * 2, 40)

                if "label_pos" in item:
                    lx, ly = item["label_pos"]
                else:
                    lx = ax - box_w // 2
                    ly = ay - box_h - 6 if ay <= ty else ay + 6
                lx = max(10, min(img.width - box_w - 10, lx))
                ly = max(10, min(img.height - box_h - 10, ly))

                draw.rounded_rectangle(
                    [lx, ly, lx + box_w, ly + box_h],
                    radius=10,
                    fill=(18, 22, 32, 238),
                    outline=color,
                    width=3,
                )
                tx_pos = lx + pad_x
                if num:
                    by_mid = ly + box_h // 2
                    draw.ellipse([lx + 9, by_mid - 13, lx + 35, by_mid + 13], fill=color)
                    nb = draw.textbbox((0, 0), num, font=font_badge)
                    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
                    draw.text((lx + 22 - nw // 2 - nb[0], by_mid - nh // 2 - nb[1]), num, fill="#FFFFFF", font=font_badge)
                    tx_pos = lx + badge_w + pad_x
                tb = draw.textbbox((0, 0), label, font=font_label)
                draw.text((tx_pos, ly + box_h // 2 - (tb[3] - tb[1]) // 2 - tb[1]), label, fill="#FFFFFF", font=font_label)
        elif num:
            draw.ellipse([x1 - 16, y1 - 16, x1 + 16, y1 + 16], fill=color, outline="#FFFFFF", width=2)
            nb = draw.textbbox((0, 0), num, font=font_badge)
            draw.text((x1 - (nb[2] - nb[0]) // 2 - nb[0], y1 - (nb[3] - nb[1]) // 2 - nb[1]), num, fill="#FFFFFF", font=font_badge)

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out_path = Path(spec["output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, quality=95)
    print(f"SAVED {out_path.name} ({out.size[0]}x{out.size[1]})")


def main() -> None:
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if isinstance(data, list):
        for spec in data:
            annotate_one(spec)
    else:
        annotate_one(data)


if __name__ == "__main__":
    main()
