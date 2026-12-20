#!/usr/bin/env python3
"""Verify all 24 KubeForge tutorials for completeness, >=15 PNGs/vol, >=400 total PNGs, Q&As, balanced fences, links, zero banned terms, and zero secret/PII leaks."""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TUT_DIR = ROOT / "tutorials"
IMG_DIR = ROOT / "docs" / "images"

SECRET_PATTERNS = [
    (r"AIza[0-9A-Za-z\-_]{35}", "Google API Key"),
    (r"ya29\.[0-9A-Za-z\-_]{20,}", "Google OAuth Access Token"),
    (r"1//[0-9A-Za-z\-_]{20,}", "Google OAuth Refresh Token"),
    (r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----", "Private Key"),
    (r"ghp_[0-9A-Za-z]{30,}", "GitHub PAT"),
    (r"eyJhbGciOi[0-9A-Za-z\-_]{20,}\.[0-9A-Za-z\-_]{20,}\.[0-9A-Za-z\-_]{10,}", "Real JWT Token"),
    (r"cfut_[0-9A-Za-z]{30,}", "Cloudflare API Token"),
]

# SHA-256 digests of forbidden personal identifiers (no plaintext PII stored in this script)
PII_TOKEN_HASHES = {
    "78d5e71386da9b36d08961290e724e30fe69fdc8606a6a376beafb701b7d83a1": "Personal Email Local-Part Leak",
    "0192a2cc8d307eb301f20a9ea642beb149b886f0cae49d1c35677667307a9b04": "Personal Billing Account ID",
    "d5e0e8735c14bc7d1e2978f602139d775897cc823bfed5897013e7ce78139632": "Personal GCP Org ID",
}

PII_CANDIDATE_PATTERNS = [
    r"\b[A-Za-z0-9._%+-]+@gmail\.com\b",
    r"\b[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}\b",
    r"\b[0-9]{11,12}\b",
    r"\b[A-Za-z0-9._%+-]{8,24}\b",
]

BANNED_PATTERNS = [
    (r"64\s*[Gg][iI]?[Bb]?", "Legacy 64G sizing"),
    (r"n2-highmem", "Legacy n2-highmem machine"),
    (r"--mode=heavy", "Legacy --mode=heavy flag"),
    (r"\bheavy\b", "Legacy heavy mode"),
    (r"architecture-panorama\.html", "Offline panorama html ref"),
    (r"v3\.0", "Legacy v3.0 label"),
]

# Known harmless placeholder/example lines to skip during secret check
ALLOW_SUBSTRS = ["<REDACTED>", "REDACTED", "EXAMPLE", "example.com", "placeholder", "xxxx"]

def main() -> int:
    errors: list[str] = []
    files = sorted(TUT_DIR.glob("[0-9][0-9]-*.md"))
    nums = [f.name[:2] for f in files]
    expected = [f"{i:02d}" for i in range(24)]
    if nums != expected:
        errors.append(f"Expected volumes 00..23, got: {nums}")

    referenced_imgs: set[str] = set()
    total_lines = 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        lines = text.splitlines()
        total_lines += len(lines)
        if len(lines) < 600:
            errors.append(f"{f.name}: only {len(lines)} lines (min 600)")
        vol_imgs: set[str] = set()
        # Balanced code fences
        fence_count = sum(1 for ln in lines if re.match(r"^\s*```", ln))
        if fence_count % 2 != 0:
            errors.append(f"{f.name}: unbalanced code fences ({fence_count})")
        # Image references
        for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", text):
            target = m.group(1).strip()
            if target.startswith("http"):
                continue
            resolved = (f.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{f.name}: missing image {target} -> {resolved}")
            elif resolved.parent == IMG_DIR.resolve():
                referenced_imgs.add(resolved.name)
                vol_imgs.add(resolved.name)
        if len(vol_imgs) < 15:
            errors.append(f"{f.name}: only {len(vol_imgs)} unique PNGs (min 15)")
        if f.name[:2] != "00" and not re.search(r"## .*面试|## .*真题", text):
            errors.append(f"{f.name}: missing Interview Q&A section")
        # Relative links to .md and repo artifact paths
        repo_prefixes = (
            "../deploy/", "../labs/", "../docs/", "../scripts/",
            "../argocd/", "../jenkins/", "../monitoring/", "../logging/",
            "../operator/", "../infra/", "../app-go/", "../app-v1-nginx/",
            "../evidence/",
        )
        for m in re.finditer(r"(?<!!)\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)", text):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "file://", "#")):
                continue
            if not (target.endswith(".md") or target.startswith(repo_prefixes)):
                continue
            resolved = (f.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{f.name}: broken relative link {target}")

    all_imgs = {p.name for p in IMG_DIR.glob("*.png")}
    unreferenced = sorted(all_imgs - referenced_imgs)
    if unreferenced:
        errors.append(f"Unreferenced images in docs/images ({len(unreferenced)}): {unreferenced}")
    if len(all_imgs) < 400:
        errors.append(f"Only {len(all_imgs)} total PNGs (target >= 400)")

    # Secret scan across repo text files
    scan_dirs = ["tutorials", "docs", "labs", "operator", "scripts", "evidence", "deploy", "app-go", "infra", "jenkins", "argocd", "monitoring", "logging", "app-v1-nginx"]
    scan_files = [ROOT / "index.html", ROOT / "README.md", ROOT / "GCP云原生K8s完整实战图文教程.md"]
    for d in scan_dirs:
        dp = ROOT / d
        if dp.exists():
            scan_files.extend(
                p for p in dp.rglob("*")
                if p.is_file() and (
                    p.suffix in {".md",".yaml",".yml",".sh",".go",".py",".js",".html",".txt",".json",".conf",".tf"}
                    or p.name in {"Dockerfile", "Jenkinsfile.v1", "Jenkinsfile.v2"}
                )
            )
    for p in scan_files:
        if not p.exists() or p.name in {"course-data.js", "shiran-theme-v5.iife.js", "interview-data.js", "manifests-data.js", "AUTODEV_REPORT.md"}:
            continue
        raw = p.read_text(encoding="utf-8", errors="ignore")
        for pat, label in SECRET_PATTERNS:
            for m in re.finditer(pat, raw):
                snippet = m.group(0)
                if any(a.lower() in snippet.lower() for a in ALLOW_SUBSTRS):
                    continue
                errors.append(f"SECRET HIT [{label}] in {p.relative_to(ROOT)}: {snippet[:24]}...")
        for pat in PII_CANDIDATE_PATTERNS:
            for m in re.finditer(pat, raw):
                tok = m.group(0)
                if any(a.lower() in tok.lower() for a in ALLOW_SUBSTRS):
                    continue
                cand = tok.split("@", 1)[0] if "@gmail.com" in tok.lower() else tok
                dig = hashlib.sha256(cand.encode("utf-8")).hexdigest()
                if dig in PII_TOKEN_HASHES:
                    errors.append(f"PII HIT [{PII_TOKEN_HASHES[dig]}] in {p.relative_to(ROOT)} (sha256={dig[:12]}...)")
        if p.parent == TUT_DIR or p in {ROOT / "README.md", ROOT / "GCP云原生K8s完整实战图文教程.md"} or p.parent == ROOT / "docs":
            for pat, label in BANNED_PATTERNS:
                m = re.search(pat, raw, re.I)
                if m:
                    errors.append(f"BANNED [{label}] in {p.relative_to(ROOT)}: {m.group(0)!r}")

    print(f"VOLUMES: {len(files)} / 24 | TOTAL LINES: {total_lines:,} | IMAGES REFERENCED: {len(referenced_imgs)} / {len(all_imgs)}")
    if errors:
        for e in errors:
            print("ERROR:", e)
        return 1
    print("AUDIT PASS: 0 errors, 0 broken links, 0 secret leaks!")
    return 0

if __name__ == "__main__":
    sys.exit(main())
