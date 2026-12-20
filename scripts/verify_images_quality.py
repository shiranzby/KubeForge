#!/usr/bin/env python3
"""Decode and audit all 408+ PNGs in docs/images/ + verify bidirectional refs and zero banned strings/emojis."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "docs" / "images"
TUT_DIR = ROOT / "tutorials"

BANNED_RE = [
    (re.compile(r"64\s*[Gg][iI]?[Bb]?"), "64G"),
    (re.compile(r"n2-highmem", re.I), "n2-highmem"),
    (re.compile(r"--mode=heavy|\bheavy\b", re.I), "heavy"),
    (re.compile(r"architecture-panorama\.html", re.I), "architecture-panorama.html"),
    (re.compile(r"v3\.0", re.I), "v3.0"),
]
EMOJI_RE = re.compile(r"[\U00010000-\U0010ffff✨⚡🚀📊💾🤖⚠🔒🎯✅❌🔥💡🛠📦🎉👉]")


def main() -> int:
    errors: list[str] = []
    imgs = sorted(IMG_DIR.glob("*.png"))
    if len(imgs) < 400:
        errors.append(f"Expected >=400 PNGs, got {len(imgs)}")

    # 1. Decode every PNG, check integrity, size, dimensions
    bad_dims = []
    oversized = []
    tiny = []
    for p in imgs:
        sz = p.stat().st_size
        if sz > 550 * 1024:
            oversized.append((p.name, sz))
        if sz < 10 * 1024:
            tiny.append((p.name, sz))
        try:
            with Image.open(p) as im:
                im.load()
                w, h = im.size
                if w < 1000 or h < 360:
                    bad_dims.append((p.name, w, h))
        except Exception as e:
            errors.append(f"Corrupt PNG {p.name}: {e}")
    if bad_dims:
        errors.append(f"Unexpected dimensions ({len(bad_dims)}): {bad_dims[:10]}")
    if oversized:
        errors.append(f"Oversized >550KiB ({len(oversized)}): {oversized[:10]}")
    if tiny:
        errors.append(f"Suspiciously small <10KiB ({len(tiny)}): {tiny[:10]}")

    # 2. Bidirectional reference check across tutorials
    disk_names = {p.name for p in imgs}
    ref_names: set[str] = set()
    for md in sorted(TUT_DIR.glob("[0-9][0-9]-*.md")):
        txt = md.read_text(encoding="utf-8")
        for m in re.finditer(r"docs/images/([A-Za-z0-9_.-]+\.png)", txt):
            ref_names.add(m.group(1))
    unreferenced = sorted(disk_names - ref_names)
    missing = sorted(ref_names - disk_names)
    if unreferenced:
        errors.append(f"Unreferenced PNGs ({len(unreferenced)}): {unreferenced[:10]}")
    if missing:
        errors.append(f"Missing referenced PNGs ({len(missing)}): {missing[:10]}")

    # 3. Hygiene scan: banned terms & AI emojis across specs + tutorials + docs/*.md
    scan_files = (
        list(sorted(TUT_DIR.glob("[0-9][0-9]-*.md")))
        + list(sorted((ROOT / "docs").glob("*.md")))
        + [ROOT / "README.md", ROOT / "GCP云原生K8s完整实战图文教程.md"]
        + list(sorted((ROOT / "scripts" / "specs").glob("*.json")))
        + list(sorted((ROOT / "scripts").glob("*.sh")))
    )
    for f in scan_files:
        txt = f.read_text(encoding="utf-8")
        for rx, lbl in BANNED_RE:
            m = rx.search(txt)
            if m:
                errors.append(f"BANNED [{lbl}] in {f.relative_to(ROOT)}: {m.group(0)!r}")
        em = EMOJI_RE.findall(txt)
        if em:
            errors.append(f"EMOJI {sorted(set(em))} in {f.relative_to(ROOT)} ({len(em)} hits)")

    total_mib = sum(p.stat().st_size for p in imgs) / 1024 / 1024
    print(f"IMAGES: {len(imgs)} decoded OK | TOTAL: {total_mib:.2f} MiB | MAX: {max(p.stat().st_size for p in imgs)/1024:.1f} KiB | REFS: {len(ref_names)}/{len(disk_names)}")
    if errors:
        for e in errors:
            print("ISSUE:", e)
        return 1
    print("IMAGE & HYGIENE QUALITY PASS: 0 corrupt, 0 unreferenced, 0 banned strings, 0 emojis!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
