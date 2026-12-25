"""Compile all 24 Markdown tutorials into docs/course-data.js and bundle repo manifests into docs/manifests-data.js."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TUT_DIR = ROOT / "tutorials"
OUT_JS = ROOT / "docs" / "course-data.js"
OUT_MANIFESTS_JS = ROOT / "docs" / "manifests-data.js"
INDEX_HTML = ROOT / "index.html"

MANIFEST_MAX_BYTES = 120 * 1024
MANIFEST_DIRS = [
    "deploy", "argocd", "jenkins", "labs", "monitoring", "logging",
    "operator", "app-go", "app-v1-nginx", "infra",
]
MANIFEST_TEXT_EXTS = {
    ".yaml", ".yml", ".tpl", ".json", ".toml", ".tf", ".tfvars", ".hcl",
    ".go", ".mod", ".sum", ".sh", ".ps1", ".py", ".js", ".ts",
    ".html", ".css", ".conf", ".cfg", ".ini", ".md", ".txt", ".env",
}
MANIFEST_EXCLUDE_NAMES = {
    "course-data.js", "interview-data.js", "manifests-data.js",
    "shiran-theme-v5.iife.js", "AUTODEV_REPORT.md",
}

META = {
    "00": ("总览篇", "P0", "35m", "7层全景 · 5大数据流 · 9大ADR · 三档弹性规格 · kubeadm迁云", "总纲", "L1–L7"),
    "01": ("底座篇", "P0", "75m", "赠金领取 · 结算账号 · 8大API · 200 HKD预算护栏 · 6题问答", "G0", "L1"),
    "02": ("底座篇", "P0", "60m", "VPC 三段CIDR · 防火墙 · IAP · 7端口SSH隧道 · 6题问答", "G0–G1", "L1"),
    "03": ("底座篇", "P0", "90m", "GCP IAM · K8s RBAC · 403/400真坑 · Workload Identity · 7题问答", "G1–G6", "L1"),
    "04": ("底座篇", "P0", "105m", "k8s-mgr 管理机 · Artifact Registry · Trivy · Digest · 6题问答", "G1–G3", "L1/L5"),
    "05": ("底座篇", "P0", "95m", "GKE 1.36 Spot 4C16G/8C32G · 0节点隔夜休眠恢复 · 8题问答", "G0–G1", "L1"),
    "06": ("核心闭环篇", "P0", "120m", "Nginx→Go→Redis · Helm · 三探针 · HPA · NetPol", "G4–G7", "L3"),
    "07": ("核心闭环篇", "P0", "105m", "GCE Ingress · NEG · Gateway API 90/10 金丝雀", "V3", "L4"),
    "08": ("核心闭环篇", "P0", "120m", "Jenkins V1→V2 · Helm · Argo CD GitOps · 漂移自愈", "G3–G6", "L5"),
    "09": ("核心闭环篇", "P0", "120m", "Prometheus · Alertmanager · Grafana 512Mi · Loki", "G5–G7", "L6"),
    "10": ("核心闭环篇", "P0", "105m", "排障决策树 · 8大故障注入 · 9段式 Postmortem", "G5–G7", "L6"),
    "11": ("核心闭环篇", "P0", "60m", "日常启停SOP · $0零残留销毁 · Terraform · 20道真题", "G8", "L1"),
    "12": ("核心闭环篇", "P0", "90m", "Kuboard v3 (:10088) · Token+:443 · viewer 403", "G1–G8", "L5"),
    "13": ("网络存储与中间件篇", "P1", "90m", "Flannel VXLAN/Host-GW · Calico IPIP/BGP · GKE对决", "P1", "L2"),
    "14": ("网络存储与中间件篇", "P1", "120m", "Rook-Ceph · Ubuntu内核 · RBD/CephFS/RGW · Dashboard", "P1", "L2"),
    "15": ("网络存储与中间件篇", "P1", "120m", "RabbitMQ 3节点HA · ZooKeeper+Kafka 3-Broker · KRaft", "P1", "L3"),
    "16": ("DevOps与服务网格篇", "P2", "105m", "Operator原理 · ServiceHealthCheck CRD · Go控制器", "P2", "L3"),
    "17": ("DevOps与服务网格篇", "P1", "105m", "Harbor+Trivy · Rancher v2.9 多集群治理", "P1", "L5"),
    "18": ("DevOps与服务网格篇", "P2", "90m", "Tekton Pipelines · Kaniko 无特权构建 · GitOps协同", "P2", "L5"),
    "19": ("DevOps与服务网格篇", "P2", "120m", "NGINX Ingress Header灰度 · Istio mTLS · Kiali", "P2", "L4"),
    "20": ("可观测与大模型篇", "P1", "120m", "ELFK: Filebeat→Kafka→Logstash→ES→Kibana", "P1", "L6"),
    "21": ("可观测与大模型篇", "P2", "105m", "SkyWalking OAP/UI · Pinpoint HBase · OTel联动", "P2", "L6"),
    "22": ("可观测与大模型篇", "P2", "105m", "Ollama qwen2.5:0.5b · Open WebUI · vLLM GPU蓝图 · 10题问答", "P2", "L7"),
    "23": ("可观测与大模型篇", "P0", "150m", "三档简历STAR模板 · 1/3/5分钟演讲稿 · 105道连环追问宝典", "面试", "L1–L7"),
}


def strip_emoji(s: str) -> str:
    return re.sub(r"[\U00010000-\U0010ffff✨⚡🚀📊💾🤖⚠️🔒🎯✅❌🔥💡🛠📦🎉]+", "", s).strip()


def mask_pii(s: str) -> str:
    """Mask personal GCP identifiers before publishing into public docs/course-data.js."""
    s = re.sub(r"[A-Za-z0-9._%+-]+@gmail\.com", "<YOUR_GCP_EMAIL>", s)
    s = re.sub(r"\b[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}\b", "0197E4-XXXXXX-XXXXXX", s)
    s = re.sub(r"\b713879\d{6}\b", "<PROJECT_NUMBER>", s)
    return s


def extract_toc(raw_md: str) -> list[dict]:
    toc: list[dict] = []
    in_fence = False
    for line in raw_md.splitlines():
        if re.match(r"^\s*```", line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        hm = re.match(r"^(#{2,3})\s+(.+)$", line)
        if hm:
            lv = len(hm.group(1))
            txt = strip_emoji(hm.group(2).strip()).replace("`", "")
            toc.append({"level": lv, "text": txt})
    return toc


def is_text_file(path: Path) -> bool:
    if path.stat().st_size > MANIFEST_MAX_BYTES:
        return False
    raw = path.read_bytes()
    return b"\x00" not in raw[:4096]


def build_manifests_bundle() -> tuple[int, str]:
    files: list[Path] = []
    for dname in MANIFEST_DIRS:
        dp = ROOT / dname
        if not dp.exists():
            continue
        for p in sorted(dp.rglob("*")):
            if not p.is_file() or p.name in MANIFEST_EXCLUDE_NAMES:
                continue
            if p.suffix.lower() in MANIFEST_TEXT_EXTS or p.name.startswith(("Dockerfile", "Jenkinsfile", "Makefile")):
                files.append(p)
    for pat in ("*.sh", "*.ps1", "*.py"):
        for sp in sorted((ROOT / "scripts").glob(pat)):
            if sp.name in ("cleanup_gcp_api.py", "verify_manifests_and_rules.py", "test_cleanup_gcp_api.py") or sp.suffix in (".sh", ".ps1"):
                files.append(sp)
    if (ROOT / ".env.example").exists():
        files.append(ROOT / ".env.example")
    if (ROOT / "docs").exists():
        files.extend(p for p in sorted((ROOT / "docs").glob("*.md")) if p.name not in MANIFEST_EXCLUDE_NAMES)
        if (ROOT / "docs" / "postmortems").exists():
            files.extend(sorted((ROOT / "docs" / "postmortems").glob("*.md")))
    if (ROOT / "evidence").exists():
        files.extend(sorted((ROOT / "evidence").glob("*.txt")))

    seen: set[str] = set()
    manifests: dict[str, str] = {}
    for p in files:
        if not p.is_file() or p.name in MANIFEST_EXCLUDE_NAMES:
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        if not is_text_file(p):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = p.read_text(encoding="utf-8", errors="ignore")
        manifests[rel] = mask_pii(text)

    mig_path = ROOT / "docs" / "kubeadm-to-cloud-migration.md"
    art_path = ROOT / "docs" / "artifacts-and-manifests.md"
    mig_md = mask_pii(mig_path.read_text(encoding="utf-8")) if mig_path.exists() else ""
    art_md = mask_pii(art_path.read_text(encoding="utf-8")) if art_path.exists() else ""

    lines = [
        f"window.KUBEFORGE_MANIFESTS = {json.dumps(manifests, ensure_ascii=False)};",
        f"window.KUBEFORGE_MIGRATION_MD = {json.dumps(mig_md, ensure_ascii=False)};",
        f"window.KUBEFORGE_ARTIFACTS_MD = {json.dumps(art_md, ensure_ascii=False)};",
    ]
    OUT_MANIFESTS_JS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    m_sha8 = hashlib.sha256(OUT_MANIFESTS_JS.read_bytes()).hexdigest()[:8]
    return len(manifests), m_sha8


def main() -> None:
    items = []
    for path in sorted(TUT_DIR.glob("[0-9][0-9]-*.md")):
        m = re.match(r"^(\d{2})-(.+)\.md$", path.name)
        if not m:
            continue
        num = m.group(1)
        raw_md = path.read_text(encoding="utf-8")
        h1_m = re.search(r"^#\s+(.+)$", raw_md, re.M)
        title = h1_m.group(1).strip() if h1_m else m.group(2)
        title = re.sub(r"^第\s*\d{2}\s*册[：:]\s*", "", title)
        title = title.replace("`", "")
        norm_md = re.sub(r"\.\./docs/images/", "docs/images/", raw_md)
        norm_md = mask_pii(norm_md)
        imgs = sorted(set(re.findall(r"docs/images/([A-Za-z0-9_.-]+\.png)", norm_md)))
        phase, prio, duration, keywords, gate, layer = META.get(num, ("进阶篇", "P1", "90m", "", "", "L3"))
        toc = extract_toc(raw_md)
        items.append({
            "num": num,
            "file": path.name,
            "title": title,
            "phase": phase,
            "prio": prio,
            "duration": duration,
            "keywords": keywords,
            "gate": gate,
            "layer": layer,
            "lines": len(raw_md.splitlines()),
            "images": imgs,
            "headings": [x["text"] for x in toc if x["level"] == 2][:20],
            "toc": toc,
            "md": norm_md,
        })
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(items, ensure_ascii=False)
    OUT_JS.write_text(f"window.KUBEFORGE_COURSE = {payload};\n", encoding="utf-8")
    sha8 = hashlib.sha256(OUT_JS.read_bytes()).hexdigest()[:8]
    m_count, m_sha8 = build_manifests_bundle()
    if INDEX_HTML.exists():
        html = INDEX_HTML.read_text(encoding="utf-8")
        new_html, n1 = re.subn(r"course-data\.js(?:\?v=[0-9a-f]{8})?", f"course-data.js?v={sha8}", html)
        if "manifests-data.js" in new_html:
            new_html, _ = re.subn(r"manifests-data\.js(?:\?v=[0-9a-f]{8})?", f"manifests-data.js?v={m_sha8}", new_html)
        if n1 > 0 and new_html != html:
            INDEX_HTML.write_text(new_html, encoding="utf-8")
    print(f"WROTE {OUT_JS} ({len(items)} volumes, {OUT_JS.stat().st_size:,} bytes, v={sha8})")
    print(f"WROTE {OUT_MANIFESTS_JS} ({m_count} files, {OUT_MANIFESTS_JS.stat().st_size:,} bytes, v={m_sha8})")


if __name__ == "__main__":
    main()
