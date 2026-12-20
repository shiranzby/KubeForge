"""Build clean static dist/ directory for Cloudflare Pages (kubeforge-sre-docs -> sre.shydev.cc.cd)."""
from __future__ import annotations

import shutil
from pathlib import Path
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

# Public-deploy screenshot desensitization boxes (x1, y1, x2, y2 on 1600x1008 PNGs)
PUBLIC_BLUR_BOXES = {
    "01_billing_overview_annotated.png": [
        (64, 10, 326, 40),      # browser tab email snippet
        (536, 58, 1445, 94),    # URL billing ID & org ID
        (18, 286, 240, 318),    # sidebar billing email
        (0, 976, 1140, 1008),   # bottom-left hover URL preview
    ],
    "01b_billing_credits_annotated.png": [
        (536, 58, 1445, 94),    # URL billing ID & org ID
        (18, 286, 240, 318),    # sidebar billing email
    ],
    "03a_iam_principals_annotated.png": [
        (420, 960, 1020, 1008), # personal email row & display name
    ],
}


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    (DIST / "docs" / "images").mkdir(parents=True)

    # Copy main entry HTML & compiled static data bundles
    shutil.copy2(ROOT / "index.html", DIST / "index.html")
    shutil.copy2(ROOT / "docs" / "course-data.js", DIST / "docs" / "course-data.js")
    for extra_js in ("interview-data.js", "manifests-data.js", "shiran-theme-v5.iife.js"):
        src_js = ROOT / "docs" / extra_js
        if src_js.exists():
            shutil.copy2(src_js, DIST / "docs" / extra_js)
    shutil.copy2(ROOT / "docs" / "architecture-panorama.html", DIST / "docs" / "architecture-panorama.html")

    # Copy all annotated & poster PNGs in docs/images (no raw/), blurring personal IDs for public site
    imgs = sorted((ROOT / "docs" / "images").glob("*.png"))
    for img in imgs:
        out_path = DIST / "docs" / "images" / img.name
        if img.name in PUBLIC_BLUR_BOXES:
            im = Image.open(img).convert("RGB")
            for box in PUBLIC_BLUR_BOXES[img.name]:
                region = im.crop(box).filter(ImageFilter.GaussianBlur(radius=10))
                im.paste(region, box)
            im.save(out_path, optimize=True)
        else:
            shutil.copy2(img, out_path)

    # Clean SVG favicon
    favicon = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2563eb"/><stop offset=".6" stop-color="#8b5cf6"/><stop offset="1" stop-color="#06b6d4"/></linearGradient></defs><rect width="64" height="64" rx="16" fill="url(#g)"/><text x="32" y="42" text-anchor="middle" fill="#fff" font-family="Arial,sans-serif" font-weight="800" font-size="28">KF</text></svg>"""
    (DIST / "favicon.svg").write_text(favicon, encoding="utf-8")

    # Cloudflare Pages security & cache headers
    headers = """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  X-Frame-Options: SAMEORIGIN

/
  Cache-Control: public, max-age=0, must-revalidate

/index.html
  Cache-Control: public, max-age=0, must-revalidate

/docs/images/*
  Cache-Control: public, max-age=3600, must-revalidate

/docs/*.js
  Cache-Control: public, max-age=0, must-revalidate
"""
    (DIST / "_headers").write_text(headers, encoding="utf-8")

    # Check total size and max single file (<25MiB CF Pages limit)
    max_file = max(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    total_sz = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print(f"BUILT dist/: {len(imgs)} images, total={total_sz / 1024 / 1024:.2f} MiB, max_file={max_file / 1024 / 1024:.2f} MiB")
    assert max_file < 24 * 1024 * 1024, "File exceeds Cloudflare Pages 25 MiB limit!"


if __name__ == "__main__":
    main()
