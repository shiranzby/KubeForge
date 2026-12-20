"""Generate 100px ruler-grid overlays in scratch dir for precision coordinate reading."""
from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "docs" / "images" / "raw"
DST_DIR = Path(
    r"D:\T3Code\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\b0e3f619-fea0-4676-9cc1-e69fbf375249\scratch\grid"
)


def make_grid(img_path: Path) -> Path:
    img = Image.open(img_path).convert("RGBA")
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    w, h = img.size
    for x in range(0, w, 100):
        draw.line([(x, 0), (x, h)], fill=(0, 120, 255, 110), width=1)
        draw.rectangle([x + 2, 2, x + 42, 20], fill=(0, 0, 0, 170))
        draw.text((x + 5, 4), str(x), fill=(255, 255, 0, 255), font=font)
    for y in range(0, h, 100):
        draw.line([(0, y), (w, y)], fill=(0, 120, 255, 110), width=1)
        draw.rectangle([2, y + 2, 42, y + 20], fill=(0, 0, 0, 170))
        draw.text((5, y + 4), str(y), fill=(255, 255, 0, 255), font=font)
    for x in range(50, w, 100):
        draw.line([(x, 0), (x, h)], fill=(0, 200, 255, 45), width=1)
    for y in range(50, h, 100):
        draw.line([(0, y), (w, y)], fill=(0, 200, 255, 45), width=1)
    out = Image.alpha_composite(img, overlay).convert("RGB")
    DST_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DST_DIR / img_path.name
    out.save(out_path)
    return out_path


def main() -> None:
    names = sys.argv[1:] or sorted(p.name for p in SRC_DIR.glob("*.png"))
    for n in names:
        p = SRC_DIR / n
        if p.exists():
            print("GRID:", make_grid(p))


if __name__ == "__main__":
    main()
