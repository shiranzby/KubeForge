#!/usr/bin/env python3
"""Extract structured interview Q&As from tutorials/01..23-*.md into docs/interview-data.js.

- Recovers all 105 Vol 23 headings (Q01-Q105, including 简述/介绍/！ headings)
- Terminates Q&A zone cleanly at closing callouts (下课省钱/恭喜你/导航) so zero text pollutes followup
- Splits follow-up into followup_q and followup_a so self-test mask hides BOTH main and follow-up answers
- Sentence-boundary truncation (never slices mid-word) + PII masking (email / billing ID / project number)
- Auto-stamps interview-data.js?v=<sha8> into index.html
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TUT_DIR = ROOT / "tutorials"
OUT_JS = ROOT / "docs" / "interview-data.js"
INDEX_HTML = ROOT / "index.html"

DOMAIN_BY_VOL = {
    "01": "底座 IAM·RBAC·GKE",
    "02": "底座 IAM·RBAC·GKE",
    "03": "底座 IAM·RBAC·GKE",
    "04": "CI/CD·Harbor·Tekton·GitOps",
    "05": "底座 IAM·RBAC·GKE",
    "06": "微服务·中间件·Operator",
    "07": "网关 Ingress·Istio 灰度",
    "08": "CI/CD·Harbor·Tekton·GitOps",
    "09": "监控·日志 PLG/ELFK·APM",
    "10": "故障排障与 AIOps",
    "11": "总架构与选型",
    "12": "CI/CD·Harbor·Tekton·GitOps",
    "13": "CNI 网络与 Ceph 存储",
    "14": "CNI 网络与 Ceph 存储",
    "15": "微服务·中间件·Operator",
    "16": "微服务·中间件·Operator",
    "17": "CI/CD·Harbor·Tekton·GitOps",
    "18": "CI/CD·Harbor·Tekton·GitOps",
    "19": "网关 Ingress·Istio 灰度",
    "20": "监控·日志 PLG/ELFK·APM",
    "21": "监控·日志 PLG/ELFK·APM",
    "22": "故障排障与 AIOps",
}


def mask_pii(s: str) -> str:
    s = re.sub(r"[A-Za-z0-9._%+-]+@gmail\.com", "<YOUR_GCP_EMAIL>", s)
    s = re.sub(r"\b[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}\b", "0197E4-XXXXXX-XXXXXX", s)
    s = re.sub(r"\b713879\d{6}\b", "<PROJECT_NUMBER>", s)
    return s


def trim_sentence(s: str, limit: int) -> str:
    if len(s) <= limit:
        return s
    cut = s[:limit]
    for sep in ("。", "；", "！", ".", ";"):
        pos = cut.rfind(sep)
        if pos >= int(limit * 0.55):
            return cut[: pos + 1]
    return cut.rstrip(" ，,、；;") + "…"


def guess_level(q: str, a: str) -> str:
    txt = q + " " + a
    if any(k in txt for k in ["脑裂", "KRaft", "Informer", "Reconcile", "HBase", "PagedAttention", "mTLS", "ADR", "MTTR", "BGP", "蓝图", "架构", "权衡", "为何不用", "取舍", "死锁", "PD 分离"]):
        return "架构深挖"
    if any(k in txt for k in ["403", "OOM", "137", "探针", "Ingress", "Gateway", "Helm", "Argo", "Trivy", "Kaniko", "Loki", "Kafka", "Ceph", "Istio", "HPA", "StatefulSet", "NetworkPolicy", "Workload Identity"]):
        return "进阶高频"
    return "基础必考"


def guess_domain(vol: str, q: str) -> str:
    ql = q.lower()
    if any(k in ql for k in ["kuboard", "rancher", "harbor", "trivy", "tekton", "kaniko", "argocd", "argo cd", "gitops", "jenkins", "digest"]):
        return "CI/CD·Harbor·Tekton·GitOps"
    if any(k in ql for k in ["flannel", "calico", "cni", "vxlan", "bgp", "ipip", "rook", "ceph", "rbd", "cephfs", "rgw", "osd", "storageclass", "csi"]):
        return "CNI 网络与 Ceph 存储"
    if any(k in ql for k in ["ingress", "gateway", "httproute", "neg", "istio", "envoy", "mtls", "canary", "灰度", "kiali", "virtualservice", "destinationrule", "metallb"]):
        return "网关 Ingress·Istio 灰度"
    if any(k in ql for k in ["prometheus", "promql", "grafana", "alertmanager", "loki", "alloy", "elk", "elfk", "filebeat", "logstash", "kibana", "skywalking", "pinpoint", "traceparent", "sw8", "opentelemetry", "otel"]):
        return "监控·日志 PLG/ELFK·APM"
    if any(k in ql for k in ["ollama", "vllm", "keda", "aiops", "llm", "大模型", "postmortem", "oomkilled", "crashloop", "imagepull", "排障", "fault", "137"]):
        return "故障排障与 AIOps"
    if any(k in ql for k in ["etcd", "audit log", "kubeadm", "iam", "rbac", "vpc", "cidr", "gke", "spot", "休眠", "赠金", "预算", "节点池", "workload identity", "kubeconfig", "cordon", "drain"]):
        return "底座 IAM·RBAC·GKE"
    if vol != "23":
        return DOMAIN_BY_VOL.get(vol, "总架构与选型")
    if any(k in ql for k in ["pod", "deployment", "statefulset", "daemonset", "rabbitmq", "kafka", "zookeeper", "kraft", "operator", "crd", "探针", "qos", "hpa", "redis", "pdb", "networkpolicy", "pv、pvc", "storageclass"]):
        return "微服务·中间件·Operator"
    return "总架构与选型"


def _compact_fence(m: re.Match) -> str:
    body = m.group(1).strip()
    lines = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        return ""
    snippet = " ; ".join(lines)
    if len(snippet) > 180:
        snippet = snippet[:177].rstrip(" ;") + "…"
    return f" `{snippet}` "


def clean_md(s: str) -> str:
    # Preserve short fenced code blocks as concise inline `cmd` snippets instead of deleting them
    s = re.sub(r"```[a-zA-Z0-9_-]*\s*\n(.*?)```", _compact_fence, s, flags=re.S)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    # Keep inline backtick code spans intact for technical clarity
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s, flags=re.S)
    s = re.sub(r"\*\*", "", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", s)
    s = re.sub(r"(?:\s*---+\s*)+$", "", s)
    s = re.sub(r"(?m)^\s*[-*•>]\s+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*---+\s*$", "", s).strip()
    return mask_pii(s)


def strip_outer_quotes(s: str) -> str:
    s = s.strip()
    while len(s) >= 2 and s[0] == "「" and s[-1] == "」":
        s = s[1:-1].strip()
    return s


def clean_question(s: str) -> str:
    s = clean_md(s)
    for _ in range(3):
        s = re.sub(r"^(?:[：:\.\-\*\s]+|Q\d+[\.、:：\s]*|第?\d+[\.、:：\s]+|题\s*\d+[：:\s]*|问题?\s*\d+[：:\s]*)", "", s)
    return s.strip(" ：:*`")


def clean_answer(s: str) -> str:
    s = clean_md(s)
    s = re.sub(r"^(?:[-*•>\s]*(?:标准满分回答|满分答法|参考答法|标准答法|追问满分答法|回答要点|满分要点|追问要点|答)[：:\s]*)+", "", s)
    s = strip_outer_quotes(s.lstrip("：: ").rstrip(" -"))
    return re.sub(r"(?:\s*---+\s*)+$", "", s).strip()


def split_followup(raw_fu: str) -> tuple[str, str]:
    txt = raw_fu.strip()
    if not txt:
        return "", ""
    # Match bold/plain answer markers FIRST before falling back to '?' splitting
    m = re.search(
        r"(?:^|\n|\s)[-•*]?\s*(?:\*\*)?(?:回答要点|追问满分答法|追问要点|标准满分回答|标准答法|参考答法|满分要点|答)(?:\*\*)?[：:]\s*(.+)",
        txt,
        re.S,
    )
    if m:
        fq = clean_answer(txt[: m.start()].strip())
        fa = clean_answer(m.group(1).strip())
        return trim_sentence(fq, 260), trim_sentence(fa, 520)
    # Fallback: split at '?' followed by substantive answer text
    qm = re.search(r"^(.+?[？?])\s*(.{16,})$", clean_answer(txt))
    if qm:
        return trim_sentence(qm.group(1).strip(), 260), trim_sentence(qm.group(2).strip(), 520)
    return trim_sentence(clean_answer(txt), 360), ""


CLOSING_RE = re.compile(r"(?:下课省钱操作|恭喜你走完|下一册\s*(?:→|->)|返回总目录|本册到此|实验结束清理)")


def extract_from_file(path: Path) -> list[dict]:
    vol = path.name[:2]
    if vol == "00":
        return []
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    items: list[dict] = []

    in_qa_zone = False
    cur_q = ""
    cur_is_explicit_qnum = False
    cur_buf: list[str] = []

    def flush() -> None:
        nonlocal cur_q, cur_buf, cur_is_explicit_qnum
        if not cur_q:
            return
        filtered = [ln for ln in cur_buf if not re.match(r"^\s*---+\s*$", ln) and not ln.strip().startswith("![")]
        # Trim any trailing closing callout lines
        cut_idx = len(filtered)
        for i, ln in enumerate(filtered):
            if CLOSING_RE.search(ln):
                cut_idx = i
                break
        body = "\n".join(filtered[:cut_idx]).strip()
        if len(body) < 20:
            cur_q, cur_buf, cur_is_explicit_qnum = "", [], False
            return
        fu_q, fu_a, fu_full = "", "", ""
        ans = body
        fm = re.search(r"\*{0,2}(?:面试官连环追问|面试官追问|连环追问|追问满分答法|二追|追问)\*{0,2}[：:]\*{0,2}\s*(.+)", body, re.S)
        if fm:
            fu_q, fu_a = split_followup(fm.group(1))
            fu_full = f"{fu_q} {fu_a}".strip()
            ans = body[: fm.start()].strip()
        ans_clean = trim_sentence(clean_answer(ans), 920)
        q_clean = clean_question(cur_q)
        bad_prefixes = ("第 ", "本册", "自检", "总结", "实验结束", "清理顺序", "附录", "延伸阅读")
        if len(q_clean) < 8 or len(ans_clean) < 24 or q_clean.startswith(bad_prefixes) or q_clean.endswith(("清单", "模板", "对照表", "清理顺序")):
            cur_q, cur_buf, cur_is_explicit_qnum = "", [], False
            return
        if not cur_is_explicit_qnum and not any(ch in q_clean for ch in ("？", "?", "！", "!", "如何", "为什么", "怎么", "区别", "解释", "对比", "复盘", "设计", "什么", "哪些", "讲清", "怎样", "简述", "介绍")):
            cur_q, cur_buf, cur_is_explicit_qnum = "", [], False
            return
        items.append({
            "vol": vol,
            "domain": guess_domain(vol, q_clean),
            "level": guess_level(q_clean, ans_clean),
            "q": q_clean,
            "a": ans_clean,
            "followup": fu_full,
            "followup_q": fu_q,
            "followup_a": fu_a,
        })
        cur_q, cur_buf, cur_is_explicit_qnum = "", [], False

    in_fence = False
    fence_lines = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("```"):
            if not in_fence:
                in_fence = True
                fence_lines = 0
                if cur_q:
                    cur_buf.append(ln)
            else:
                in_fence = False
                if cur_q:
                    cur_buf.append(ln)
            continue
        if in_fence:
            if cur_q and fence_lines < 8:
                cur_buf.append(ln)
            fence_lines += 1
            continue
        if re.match(r"^##\s+", s):
            flush()
            if vol == "23":
                in_qa_zone = bool(re.search(r"域|篇|问答|真题|题|架构深挖|百题|Q\d+", s)) and not any(k in s for k in ["简历", "演讲", "逐字稿", "自检", "总结", "如何防御", "开场", "收官"])
            else:
                in_qa_zone = any(k in s for k in ["面试真题", "面试问答", "高频面试", "高频真题", "面试题"])
            continue
        if not in_qa_zone:
            continue
        # Stop swallowing post-Q&A closing blocks
        if CLOSING_RE.search(s):
            flush()
            in_qa_zone = False
            continue
        if re.match(r"^---+$", s):
            # Look ahead to see if next non-empty line is a closing callout or navigation
            nxt = next((lines[j].strip() for j in range(idx + 1, min(len(lines), idx + 4)) if lines[j].strip()), "")
            if not nxt or CLOSING_RE.search(nxt) or nxt.startswith("> **"):
                flush()
                if CLOSING_RE.search(nxt):
                    in_qa_zone = False
            continue
        hm = re.match(r"^#{3,4}\s+(Q\d+[\.、:：\s]*|\d+[\.、:：\s]+|题\s*\d+[：:\s]*|问题?\s*\d+[：:\s]*)(.+)$", s)
        hm_q = re.match(r"^#{3,4}\s+([^#]+(?:？|\?|！).*)$", s)
        bm = re.match(r"^\*\*(?:Q\d+[\.、:：\s]*|问题?\s*\d+[：:\s]*|\d+[\.、]\s*)(.+?)\*\*(.*)$", s)
        if hm:
            flush()
            cur_q = hm.group(2)
            cur_is_explicit_qnum = True
            continue
        if hm_q and not s.startswith(("### 本域", "### 说明", "### 提示")):
            flush()
            cur_q = hm_q.group(1)
            cur_is_explicit_qnum = False
            continue
        if bm and ("？" in bm.group(1) or "?" in bm.group(1) or re.match(r"^\*\*Q\d+", s)):
            flush()
            cur_q = bm.group(1)
            cur_is_explicit_qnum = bool(re.match(r"^\*\*Q\d+", s))
            rest = bm.group(2).strip().lstrip("：: ")
            if rest:
                cur_buf.append(rest)
            continue
        tm = re.match(r"^\|\s*\d+\s*\|\s*([^|]+(?:？|\?)[^|]*)\|\s*([^|]+)\|", s)
        if tm and not s.startswith("| ---"):
            flush()
            q_c = clean_question(tm.group(1))
            a_c = trim_sentence(clean_answer(tm.group(2)), 920)
            if len(q_c) >= 8 and len(a_c) >= 20:
                items.append({
                    "vol": vol,
                    "domain": guess_domain(vol, q_c),
                    "level": guess_level(q_c, a_c),
                    "q": q_c,
                    "a": a_c,
                    "followup": "",
                    "followup_q": "",
                    "followup_a": "",
                })
            continue
        if cur_q and s:
            cur_buf.append(re.sub(r"^>\s*", "", s))
    flush()
    return items


def _norm_q(s: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]", "", s.lower())


def _is_near_dup(a: str, b: str) -> bool:
    if a == b:
        return True
    if not a or not b:
        return False
    # Fast bigram Jaccard + SequenceMatcher check
    ba = {a[i : i + 2] for i in range(max(1, len(a) - 1))}
    bb = {b[i : i + 2] for i in range(max(1, len(b) - 1))}
    jac = len(ba & bb) / max(1, len(ba | bb))
    if jac >= 0.78:
        return True
    if jac >= 0.50 and SequenceMatcher(None, a, b).ratio() >= 0.78:
        return True
    return False


def main() -> None:
    all_q: list[dict] = []
    norm_keys: list[str] = []
    deduped_pairs: list[tuple[str, str]] = []
    files = sorted(TUT_DIR.glob("[0-9][0-9]-*.md"), key=lambda p: (0 if p.name.startswith("23-") else 1, p.name))
    for p in files:
        for it in extract_from_file(p):
            key = _norm_q(it["q"])
            if not key:
                continue
            dup_idx = next((i for i, k in enumerate(norm_keys) if _is_near_dup(key, k)), None)
            if dup_idx is not None:
                prev = all_q[dup_idx]
                prev_score = len(prev["a"]) + len(prev["followup_a"])
                cur_score = len(it["a"]) + len(it["followup_a"])
                deduped_pairs.append((f"V{prev['vol']}:{prev['q'][:28]}", f"V{it['vol']}:{it['q'][:28]}"))
                if cur_score > prev_score:
                    all_q[dup_idx] = it
                    norm_keys[dup_idx] = key
                continue
            norm_keys.append(key)
            all_q.append(it)
    all_q.sort(key=lambda x: (x["vol"], x["domain"]))
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_JS.write_text(f"window.KUBEFORGE_INTERVIEW = {json.dumps(all_q, ensure_ascii=False)};\n", encoding="utf-8")
    sha8 = hashlib.sha256(OUT_JS.read_bytes()).hexdigest()[:8]
    if "--no-stamp" not in sys.argv and INDEX_HTML.exists():
        html = INDEX_HTML.read_text(encoding="utf-8")
        new_html, n = re.subn(r"interview-data\.js(?:\?v=[0-9a-f]{8})?", f"interview-data.js?v={sha8}", html)
        if n > 0 and new_html != html:
            INDEX_HTML.write_text(new_html, encoding="utf-8")
    by_dom: dict[str, int] = {}
    by_vol: dict[str, int] = {}
    for x in all_q:
        by_dom[x["domain"]] = by_dom.get(x["domain"], 0) + 1
        by_vol[x["vol"]] = by_vol.get(x["vol"], 0) + 1
    bad = [
        x for x in all_q
        if x["q"].startswith(("：", ":", ".", "-", "*"))
        or "---" in x["a"]
        or "**" in x["a"]
        or "**" in x["followup"]
        or "下课省钱" in x["followup"]
        or "恭喜你走完" in x["followup"]
        or re.search(r"(?:追问要点|回答要点|追问满分答法|标准答法|参考答法)", x.get("followup_a", ""))
        or re.search(r"(?:追问要点|回答要点|追问满分答法|标准答法|参考答法)", x.get("followup_q", ""))
        or (x["a"].startswith("「") and x["a"].endswith("」"))
    ]
    print(f"WROTE {OUT_JS} ({len(all_q)} questions, vol23={by_vol.get('23', 0)}, bad={len(bad)}, deduped={len(deduped_pairs)}, v={sha8})")
    if deduped_pairs:
        print("DEDUPED:", deduped_pairs)
    print("BY_DOMAIN:", by_dom)
    print("BY_VOL:", dict(sorted(by_vol.items())))
    if bad:
        for b in bad[:8]:
            print("BAD SAMPLE:", b["vol"], b["q"][:35], "|FQ:", b["followup_q"][:35], "|FA:", b["followup_a"][:35])


if __name__ == "__main__":
    main()
