#!/usr/bin/env python3
"""assemble_result.py — 把解析/候选/核验/导出组装成 result.json 与全套交付件。

契约优先：case.json 的 output_contract.fields 里的**原字段名**逐个保留（字符串列表或
对象 schema 都尽量提取），并写 contract_mapping 说明每个字段由哪一块满足；
无法映射的字段显式写 `_unmapped` + why，不静默留空。

产出（--out）：
  result.json / result.md
  nanopublications.jsonl / claims.csv / evidence.csv / provenance.json / report.md
  nanopublications.trig（有断言时）
  verification.json / verify_report.md（若 work 里有）
  paper.json / digest.md / full.md / anchors.csv / candidates.jsonl / candidates.md / nanopubs.json
  artifacts_manifest.json

诚实失败：缺 nanopubs 或解析失败 → status=failed + handoff.status=blocked +
接管文件清单；不编造断言、不把失败写成成功。

用法：
  python3 assemble_result.py --work /app/work --out /app/output --case /input/case.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
import shutil
import sys

import export_nanopubs
import nanopub_lib as N

FIELD_MAP = [
    (r"^(nanopublications?|nanopubs?|assertions?|assertion_?list|claims?|statements?|triples?|knowledge|knowledge_?graph|knowledge_?points?)$",
     "nanopublications", "断言/知识数组（含 id/三元组/证据/置信度/状态）"),
    (r"^(evidence(_?index)?|anchors?|quotes?|proofs?|locators?)$",
     "evidence_index", "证据索引（锚点/页码/quote/本地匹配结果）"),
    (r"^(source_?metadata|metadata|paper_?metadata|bibliographic)$",
     "source_metadata", "论文书目元数据（DOI/arXiv/版本/年份/venue）"),
    (r"^(source|paper_?source)$", "source", "冻结契约的 source{}（书目来源）"),
    (r"^(sources|input_?files?|materials?)$", "sources", "输入材料与解析来源"),
    (r"^(provenance|extraction_?provenance)$", "provenance", "抽取来源与本地 IRI 表"),
    (r"^(verification|verify|checks|validation|self_?check)$",
     "verification", "机械核验结果"),
    (r"^(status|run_?status|outcome)$", "status", "运行状态字符串"),
    (r"^(status_?reason|reason)$", "status_reason", "状态原因"),
    (r"^(uncertaint(y|ies)|caveats?|limits?)$", "uncertainties", "不确定项"),
    (r"^(conflicts?|contradictions?)$", "conflicts", "冲突声明"),
    (r"^(answer|final_?answer|response|output|result_?text|content)$", "answer", "答案正文"),
    (r"^(report|report_?md|markdown|human_?report)$", "report", "人读报告"),
    (r"^(next_?actions?|next_?steps?|follow_?up|todo)$", "next_actions", "下一步"),
    (r"^(takeover|handoff_?takeover|take_?over)$", "takeover", "接管信息（= handoff.takeover）"),
    (r"^(handoff|blocked_?info)$", "handoff", "交接信息"),
    (r"^(change_?log|changelog|revision_?notes)$", "change_log", "变更记录"),
    (r"^(coverage|scope)$", "coverage", "覆盖范围声明"),
    (r"^(case_?id|id)$", "case_id", "输入标识"),
    (r"^(title|doi|arxiv|url|year|authors?|venue|version|version_?type)$",
     "source_metadata_field", "书目元数据字段"),
    (r"^(counts?|stats?|metrics|numbers)$", "counts", "计数与机械指标"),
]


def log(msg):
    sys.stderr.write(f"[assemble] {msg}\n")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_field(name):
    return re.sub(r"[^a-z0-9_]", "", str(name).lower().replace("-", "_").replace(" ", "_"))


def classify(field):
    f = norm_field(field)
    for pat, key, desc in FIELD_MAP:
        if re.match(pat, f):
            return key, desc
    for kw, key, desc in (
        ("nanopub", "nanopublications", "断言（近似映射）"),
        ("assertion", "nanopublications", "断言（近似映射）"),
        ("evidence", "evidence_index", "证据（近似映射）"),
        ("anchor", "evidence_index", "证据锚点（近似映射）"),
        ("source", "sources", "来源（近似映射）"),
        ("provenance", "provenance", "抽取来源（近似映射）"),
        ("verif", "verification", "核验（近似映射）"),
        ("status", "status", "状态（近似映射）"),
        ("uncertain", "uncertainties", "不确定性（近似映射）"),
        ("conflict", "conflicts", "冲突（近似映射）"),
        ("answer", "answer", "答案（近似映射）"),
        ("report", "report", "报告（近似映射）"),
        ("next", "next_actions", "下一步（近似映射）"),
        ("handoff", "handoff", "交接（近似映射）"),
    ):
        if kw in f:
            return key, desc
    return None, None


FIELD_NAME_KEYS = ("name", "field", "id", "key", "property")


def _field_name(entry):
    """从合同条目里取字段名；取不到返回 None（不把整个 dict 变成字段名）。"""
    if isinstance(entry, str):
        s = entry.strip()
        return s or None
    if isinstance(entry, dict):
        for k in FIELD_NAME_KEYS:
            v = entry.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return None


def contract_entries(contract):
    """解析 output_contract → (names, invalid_entries)。

    支持：{"fields": [str | {"name"/"field"/"id"/"key"/"property": ...}]}、
    {"fields": {name: schema}}、以及把 output_contract 自身当字段表。
    条目无有效名或字段名重复时，返回 invalid_entries 显式记录，不造字段。
    """
    invalid = []
    if not isinstance(contract, dict):
        if isinstance(contract, list):
            names = []
            seen = set()
            for i, x in enumerate(contract):
                n = _field_name(x)
                if not n:
                    invalid.append({"index": i, "entry": x,
                                    "why": "条目没有可识别的字段名（name/field/id/key/property）"})
                elif n in seen:
                    invalid.append({"index": i, "entry": x, "why": f"字段名重复: {n}"})
                else:
                    names.append(n)
                    seen.add(n)
            return names, invalid
        return [], [{"index": None, "entry": contract,
                     "why": "output_contract 既不是对象也不是数组"}]
    fields = contract.get("fields")
    if isinstance(fields, list):
        names, seen = [], set()
        for i, x in enumerate(fields):
            n = _field_name(x)
            if not n:
                invalid.append({"index": i, "entry": x,
                                "why": "条目没有可识别的字段名（name/field/id/key/property）"})
            elif n in seen:
                invalid.append({"index": i, "entry": x, "why": f"字段名重复: {n}"})
            else:
                names.append(n)
                seen.add(n)
        return names, invalid
    if isinstance(fields, dict):
        return [str(k) for k in fields.keys()], invalid
    # 没有 fields：把 output_contract 自身当字段表（排除说明性键）
    skip = {"schema", "description", "notes", "version", "fields"}
    return [str(k) for k in contract.keys() if str(k) not in skip], invalid


def contract_fields(contract):
    """兼容入口：只要字段名列表（丢弃显式记录的无效条目）。"""
    return contract_entries(contract)[0]


def build_evidence_index(nps, paper):
    idx = N.anchor_index(paper) if isinstance(paper, dict) else {}
    out = []
    for np in (nps or {}).get("nanopublications") or []:
        if not isinstance(np, dict):
            continue
        for i, e in enumerate(np.get("evidence") or []):
            if not isinstance(e, dict):
                continue
            aid = str(e.get("anchor_id") or "")
            rec = idx.get(aid) or {}
            m = N.quote_match(str(e.get("quote") or ""), rec.get("text") or "") if rec else "no_anchor"
            page_ok = None
            if rec and isinstance(rec.get("page"), int):
                try:
                    page_ok = rec["page"] <= int(e.get("page")) <= (rec.get("page_end") or rec["page"])
                except (TypeError, ValueError):
                    page_ok = False
            out.append({
                "claim_id": np.get("id"),
                "evidence_index": i,
                "anchor_id": aid,
                "anchor_kind": rec.get("kind"),
                "page": e.get("page"),
                "page_ok": page_ok,
                "sid": rec.get("sid"),
                "quote": e.get("quote"),
                "quote_match": m,
                "support": e.get("support"),
                "covers": e.get("covers"),
                "fig_table_ref": e.get("fig_table_ref"),
                "why_not_shorter": e.get("why_not_shorter"),
                "excerpt": N.norm_ws(rec.get("text") or "")[:200],
            })
    return out


def build_answer(case_id, status, status_reason, nps, ev_index, verification, paper,
                 paper_ok, nps_ok):
    meta = (paper or {}).get("meta") or {} if isinstance(paper, dict) else {}
    src = (paper or {}).get("source") or {} if isinstance(paper, dict) else {}
    L = [f"# nanopublication 抽取结果 — {case_id}", ""]
    L.append(f"- 运行状态：**{status}**" + (f"（{status_reason}）" if status_reason else ""))
    if isinstance(paper, dict):
        L.append(f"- 论文：{meta.get('title')} · {meta.get('year')} · "
                 f"DOI `{meta.get('doi')}` · arXiv `{meta.get('arxiv')}`"
                 f"{(' v' + str(meta.get('arxiv_version'))) if meta.get('arxiv_version') else ''}")
        L.append(f"- 材料：{os.path.basename(src.get('path') or '')} · "
                 f"{src.get('pages')} 页 · sha256 `{str(src.get('sha256'))[:16]}…`")
    v = verification or {}
    L.append(f"- 核验：{v.get('status', 'missing')} · 机械一致性 "
             f"{((v.get('overall') or {}).get('value'))}"
             f"（{((v.get('overall') or {}).get('kind'))}，不是真值概率）")
    L.append("")
    if not (paper_ok and nps_ok):
        L.append("## 为什么没有结构化断言")
        L.append("")
        L.append(status_reason or "输入不完整。")
        L.append("")
        L.append("本次没有生成任何 nanopublication；不要从标题、领域标签或常识补造。")
        L.append("")
    nplist = [np for np in (nps or {}).get("nanopublications") or [] if isinstance(np, dict)]
    if nplist:
        L.append("## 断言（每条都可回到原文锚点）")
        L.append("")
        L.append("| id | 类型 | 断言 | subject → predicate → object | 证据 | 置信 |")
        L.append("|-|-|-|-|-|-|")
        for np in nplist:
            ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
            loc = ", ".join(f"{e.get('anchor_id')} p.{e.get('page')}" for e in ev)
            subj = (np.get("subject") or {}).get("text")
            obj = (np.get("object") or {}).get("text")
            c = np.get("confidence") or {}
            L.append(f"| `{np.get('id')}` | {np.get('claim_type')} | "
                     f"{str(np.get('assertion') or '').replace('|', '/')} | "
                     f"{subj} → `{np.get('predicate')}` → {obj} | {loc} | "
                     f"{c.get('level')}/{c.get('basis')} |")
        L.append("")
        L.append("### 引文（quote 是单锚点内连续原文）")
        L.append("")
        for np in nplist:
            L.append(f"- **{np.get('id')}**（{np.get('polarity')}/{np.get('modality')}）：")
            for e in np.get("evidence") or []:
                if not isinstance(e, dict):
                    continue
                L.append(f"  - `{e.get('anchor_id')}` p.{e.get('page')}："
                         f"“{N.norm_ws(e.get('quote') or '')}”（{e.get('support')}）")
        L.append("")
    L.append("## 状态、边界与人工确认")
    L.append("")
    if status != "success":
        L.append(f"- 非 success 原因：{status_reason or '见 verification.json'}")
    for h in v.get("human_review") or []:
        L.append(f"- 人工确认：{h.get('item')}")
    for u in (nps or {}).get("uncertainties") or []:
        if isinstance(u, dict):
            L.append(f"- 不确定：{u.get('kind') or u.get('item')}："
                     f"{u.get('detail') or u.get('reason') or ''}")
    if isinstance(paper, dict):
        for u in (paper.get("uncertainties") or [])[:12]:
            L.append(f"- 解析不确定：{u.get('kind')}：{u.get('reason') or u}")
    L.append("")
    L.append("## 复核入口")
    L.append("")
    L.append("- `verification.json` / `verify_report.md`：逐项机械核验与人工确认清单")
    L.append("- `evidence.csv` / `evidence_index`：锚点、页码、quote 与本地匹配结果")
    L.append("- `nanopublications.jsonl`：一行一条，稳定 id，可直接入库")
    L.append("- `nanopublications.trig`：四图本地草稿（未注册、未算 trusty URI）")
    L.append("- `paper.json` / `full.md` / `anchors.csv`：解析证据，可逐条回查")
    return "\n".join(L)


def main(argv=None):
    N.ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="组装 result.json 与全部交付件")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--case", default="")
    ap.add_argument("--generated-at", default="", help="固定时间戳（自测用）")
    args = ap.parse_args(argv)
    work = os.path.abspath(args.work)
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    gen = args.generated_at or N.now_iso()

    paper = N.load_json(os.path.join(work, "paper.json"))
    nps = N.load_json(os.path.join(work, "nanopubs.json"))
    verification = N.load_json(os.path.join(work, "verification.json"))
    case = N.load_json(args.case) if args.case else {}
    if not isinstance(case, dict) or not case:
        case = (paper or {}).get("case") or {} if isinstance(paper, dict) else {}
    if not isinstance(case, dict):
        case = {}
    case_id = (case.get("case_id") or (paper or {}).get("case", {}).get("case_id")
               or (nps or {}).get("case_id") or "UNKNOWN")
    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}
    fields, invalid_contract_entries = contract_entries(contract)
    if not fields and not invalid_contract_entries:
        fields = ["nanopublications", "evidence_index", "sources", "verification",
                  "status", "uncertainties", "conflicts", "answer", "next_actions", "handoff"]

    paper_ok = isinstance(paper, dict)
    nps_ok = isinstance(nps, dict) and bool(nps.get("nanopublications") is not None)
    has_nps = bool([x for x in ((nps or {}).get("nanopublications") or [])
                    if isinstance(x, dict)]) if nps_ok else False

    # 导出（读 verification.json；失败也尽量产出可排错文件）
    export_res = {"status": "failed", "status_reason": "未执行导出", "trig_ok": False,
                  "provenance": {}, "nanopublications": 0, "claims": 0, "evidence": 0,
                  "files": [], "trig": {}}
    if nps_ok:
        try:
            export_res = export_nanopubs.export(work, out, args.case or None, gen)
        except Exception as exc:  # 导出异常不掩盖：写进状态
            export_res = dict(export_res, status="failed",
                              status_reason=f"导出异常: {exc!r}"[:300])

    # 运行状态（只有核验 pass 且输入 success 且导出成功才是 success）
    v_status = (verification or {}).get("status") if isinstance(verification, dict) else None
    in_status = (nps or {}).get("status") if nps_ok else None
    paper_status = str((paper or {}).get("status") or "").strip() if paper_ok else ""
    paper_paras = [p for p in ((paper or {}).get("paragraphs") or []) if isinstance(p, dict)] \
        if paper_ok else []
    paper_reason = str((paper or {}).get("status_reason") or "").strip() if paper_ok else ""
    # paper.json 存在但没有可用正文（解析 status!=ok 或 paragraphs 为空）：
    # 根因在解析层，不能被"nanopubs 缺失"盖掉。
    paper_unusable = bool(paper_ok and (paper_status not in ("", "ok") or not paper_paras))
    if not paper_ok:
        status = "failed"
        status_reason = "paper.json 缺失或不可读：没有可核对的原文，未生成断言。"
    elif paper_unusable:
        status = "failed"
        # 原文原因优先写清楚，再补"未生成断言"这一层结果
        if paper_reason:
            status_reason = (f"paper.json 解析失败（{paper_status or 'status 缺失'}）："
                             f"{paper_reason}")
        else:
            status_reason = (f"paper.json 未产出可用正文（status={paper_status or 'unknown'}，"
                             f"paragraphs={len(paper_paras)}）：没有可核对的原文，未生成断言。")
        extra = []
        if not nps_ok:
            extra.append("nanopubs.json 未生成：没有 Agent 抽取结果，未编造断言。")
        elif not has_nps:
            extra.append("nanopublications 为空：没有可导出的断言。")
        if extra:
            status_reason = status_reason + "；" + "；".join(extra)
    elif not nps_ok:
        status = "failed"
        status_reason = "nanopubs.json 缺失或不可读：没有 Agent 抽取结果，未编造断言。"
    elif not has_nps:
        status = "failed"
        status_reason = (nps.get("status_reason")
                         or "nanopublications 为空：没有可导出的断言。")
    elif not isinstance(verification, dict):
        status = "failed"
        status_reason = "verification.json 缺失：未核验的结果不能算成功。"
    elif v_status == "pass" and in_status == "success" and export_res.get("status") == "success":
        status = "success"
        status_reason = ""
    elif v_status in ("pass", "partial") and in_status in ("success", "partial"):
        status = "partial"
        status_reason = ("；".join((verification or {}).get("major_failures") or [])
                         or export_res.get("status_reason")
                         or "存在待人工确认项，见 verification.json")
    else:
        status = "failed"
        status_reason = ("核验 blocking：" + "；".join(
            (verification or {}).get("blocking_failures") or [])) if \
            isinstance(verification, dict) and (verification or {}).get("blocking_failures") else \
            (export_res.get("status_reason") or f"verification={v_status!r}, "
             f"nanopubs.status={in_status!r}")

    ev_index = build_evidence_index(nps, paper) if nps_ok else []
    src = (paper or {}).get("source") or {} if paper_ok else {}
    meta = (paper or {}).get("meta") or {} if paper_ok else {}
    ns = (nps or {}).get("source") or {} if nps_ok else {}
    sources = {
        "input_files": [os.path.abspath(p) for p in (src.get("materials") or [])],
        "primary": src.get("path"),
        "sha256": src.get("sha256"),
        "pages": src.get("pages"),
        "backend": src.get("backend"),
        "kind": src.get("kind"),
        "layout": src.get("layout"),
        "task_source": (os.path.abspath(args.case) if args.case else
                        ("case.json" if case.get("case_id") else "paper.json")),
        "materials": src.get("materials") or [],
    }
    source_metadata = {
        "source_id": ns.get("source_id", "SRC1"),
        "title": ns.get("title") or meta.get("title"),
        "authors": ns.get("authors") or meta.get("authors") or [],
        "year": ns.get("year") if ns.get("year") is not None else meta.get("year"),
        "year_source": meta.get("year_source"),
        "copyright_year": meta.get("copyright_year"),
        "version": ns.get("version"),
        "version_type": ns.get("version_type"),
        "doi": ns.get("doi") or meta.get("doi"),
        "doi_source": meta.get("doi_source"),
        "arxiv": ns.get("arxiv") or meta.get("arxiv"),
        "arxiv_version": meta.get("arxiv_version"),
        "url": ns.get("url") or meta.get("url"),
        "venue": ns.get("venue") or meta.get("venue"),
        "material_path": ns.get("material_path") or src.get("path"),
        "sha256": ns.get("sha256") or src.get("sha256"),
        "coverage": (nps or {}).get("coverage") if nps_ok else None,
    }
    source = {
        "source_id": source_metadata.get("source_id"),
        "title": source_metadata.get("title"),
        "authors": source_metadata.get("authors") or [],
        "year": source_metadata.get("year"),
        "version": source_metadata.get("version"),
        "version_type": source_metadata.get("version_type"),
        "doi": source_metadata.get("doi"),
        "arxiv": source_metadata.get("arxiv"),
        "url": source_metadata.get("url"),
        "venue": source_metadata.get("venue"),
        "material_path": source_metadata.get("material_path"),
        "sha256": source_metadata.get("sha256"),
    }
    coverage = (nps or {}).get("coverage") if nps_ok else None
    nplist = [np for np in ((nps or {}).get("nanopublications") or []) if isinstance(np, dict)] \
        if nps_ok else []
    provenance = export_res.get("provenance") or {
        "schema": N.SCHEMA_EXPORT, "case_id": case_id, "export_status": "failed",
        "status_reason": export_res.get("status_reason"),
        "source": source_metadata, "extraction": "agent_assertion_extraction",
    }

    uncertainties = []
    if nps_ok:
        for u in nps.get("uncertainties") or []:
            uncertainties.append(u if isinstance(u, dict) else {"item": str(u)})
    if paper_ok:
        for u in paper.get("uncertainties") or []:
            uncertainties.append({"kind": "parse:" + str(u.get("kind")),
                                  "item": "解析", "detail": str(u.get("reason") or u)})
    if isinstance(verification, dict):
        for u in verification.get("human_review") or []:
            uncertainties.append({"kind": "human_review", "item": u.get("id"),
                                  "detail": u.get("item")})
    conflicts = list((nps or {}).get("conflicts") or []) if nps_ok else []

    # 根因优先级：paper 可读 = 存在 + status==ok + paragraphs 非空。不可读时该做的是
    # 先修材料（加密/损坏/无文字层），而不是让人去"撰写 nanopubs"或"按章节记笔记"。
    paper_readable = bool(paper_ok and paper_status == "ok" and paper_paras)
    paper_unreadable = not paper_readable
    next_actions = []
    if paper_unreadable:
        if not paper_ok:
            repair = ("先确认材料是否加密或损坏（PDF 打不开/需密码/文本抽取为空都算）；"
                      "换无密码、未损坏的文件，或提供带文字层的 PDF/纯文本版，再重跑 parse_paper.py")
        else:
            repair = ("先确认 PDF 是否加密/损坏或无文字层：提供带文字层 PDF 或文本版"
                      "（扫描件走 --ocr on）后重跑 parse_paper.py")
        next_actions.append({"source": "input", "action": repair})

    def _push_action(src, act):
        s = str(act)
        if not s or any(x["action"] == s for x in next_actions):
            return
        next_actions.append({"source": src, "action": s})

    for a in (paper.get("next_actions") or []) if paper_ok else []:
        _push_action("parse", a)
    if isinstance(verification, dict):
        for a in verification.get("advice") or []:
            _push_action(f"verify:{a.get('check')}", a.get("fix"))
    if not nps_ok and paper_readable:
        _push_action("handoff",
                     "按 paper.json/digest.md/anchors.csv 人工或模型撰写 "
                     "nanopubs.json（冻结契约见 SKILL.md），再跑 verify_nanopubs.py")
    if status == "failed" and not next_actions:
        next_actions.append({"source": "status", "action": status_reason or "检查输入与核验结果"})

    human_review = [h.get("item") for h in (verification or {}).get("human_review") or []] \
        if isinstance(verification, dict) else []
    if not human_review:
        human_review = ["断言方向是否真是 subject→object",
                        "中文改写与原文是否语义等价",
                        "单条断言是否只含一个可判真假的事实"]
    handoff_status = {"success": "complete", "partial": "partial"}.get(status, "blocked")
    takeover_files = [f for f in ("paper.json", "digest.md", "full.md", "anchors.csv",
                                  "candidates.jsonl", "candidates.md", "nanopubs.json",
                                  "verification.json", "verify_report.md", "report.md")
                      if os.path.isfile(os.path.join(out, f))
                      or os.path.isfile(os.path.join(work, f))]
    if paper_unreadable:
        next_agent_hint = ("先修输入：确认材料是否加密/损坏或无文字层，提供带文字层 PDF 或文本版"
                           "（扫描件走 --ocr on）后重跑 parse_paper.py；在此之前没有可核对的正文。")
    else:
        next_agent_hint = ("先读 digest.md/anchors.csv，再用 candidates.jsonl 里的 candidate_id 与 "
                           "anchor_id 写 nanopubs.json；写完先跑 verify_nanopubs.py 再 export/assemble。")
    handoff = {
        "status": handoff_status,
        "verification_status": v_status,
        "export_status": export_res.get("status"),
        "next_suggestion": next_actions[0]["action"] if next_actions else
        ("无阻塞项：result.json 可交给下游；语义准确性按 human_review 抽检。"),
        "next_agent_hint": next_agent_hint,
        "for_human": human_review,
        "takeover": {
            "reason": status_reason,
            "where": "verification.json / verify_report.md / report.md 的失败明细",
            "files": takeover_files,
            "what_to_do": next_actions,
        },
    }

    change_log = [
        {"step": "parse", "what": "论文 → 章节树/段落锚点/图表公式/参考文献/元数据",
         "evidence": "paper.json, digest.md, full.md, anchors.csv"},
        {"step": "candidates", "what": "段落 → 可引用候选句（不拆解断言）",
         "evidence": "candidates.jsonl, candidates.md"},
        {"step": "nanopubs", "what": "Agent 依据候选句写结构化断言（外部步骤）",
         "evidence": "nanopubs.json"},
        {"step": "verify", "what": "锚点/引文/数字/谓词/极性/情态/条件/因果/重复/置信度核验",
         "evidence": "verification.json, verify_report.md"},
        {"step": "export", "what": "导出 JSONL/CSV/provenance/TriG（四图结构核验）",
         "evidence": "nanopublications.jsonl, claims.csv, evidence.csv, provenance.json, "
                     "nanopublications.trig, report.md"},
        {"step": "assemble", "what": "按 output_contract 组装 result.json 与产物清单",
         "evidence": "result.json, result.md, artifacts_manifest.json"},
    ]
    answer = build_answer(case_id, status, status_reason, nps, ev_index, verification,
                          paper, paper_ok, nps_ok)
    counts = {
        "nanopublications": len(nplist),
        "claims": len(nplist),
        "evidence": len(ev_index),
        "candidates": len(N.load_jsonl(os.path.join(work, "candidates.jsonl"))),
        "uncertainties": len(uncertainties),
        "conflicts": len(conflicts),
    }
    report_md = ""
    rp = os.path.join(out, "report.md")
    if os.path.isfile(rp):
        report_md = open(rp, encoding="utf-8").read()

    result = {
        "schema": N.SCHEMA_RESULT,
        "case_id": case_id,
        "task": (paper.get("task") if paper_ok else "") or case.get("task") or "",
        "status": status,
        "status_reason": status_reason,
        "nanopublications": nplist,
        "claims": nplist,                      # 与 nanopublications 同一数组（契约要求）
        "evidence_index": ev_index,
        "sources": sources,
        "source_metadata": source_metadata,
        "source": source,
        "coverage": coverage,
        "provenance": provenance,
        "verification": verification if isinstance(verification, dict) else {
            "status": "missing", "blocking_failures": [],
            "major_failures": [], "checks": [], "human_review": [],
            "overall": {"value": 0.0, "kind": "mechanical_ratio",
                        "note": "没有核验结果"},
        },
        "uncertainties": uncertainties,
        "conflicts": conflicts,
        "output_contract": contract or {"fields": fields},
        "contract_mapping": {},
        "change_log": change_log,
        "next_actions": next_actions,
        "handoff": handoff,
        "takeover": handoff["takeover"],
        "answer": answer,
        "report": report_md,
        "counts": counts,
        "verification_summary": {
            "status": v_status,
            "overall": (verification or {}).get("overall") if isinstance(verification, dict) else None,
            "blocking_failures": (verification or {}).get("blocking_failures")
            if isinstance(verification, dict) else [],
            "major_failures": (verification or {}).get("major_failures")
            if isinstance(verification, dict) else [],
        },
    }

    # ---- 合同字段逐个落位（保留原字段名）
    srcmap = {
        "nanopublications": nplist,
        "evidence_index": ev_index,
        "sources": sources,
        "source_metadata": source_metadata,
        "source": source,
        "coverage": coverage,
        "provenance": provenance,
        "verification": result["verification"],
        "status": status,
        "status_reason": status_reason,
        "uncertainties": uncertainties,
        "conflicts": conflicts,
        "answer": answer,
        "report": report_md,
        "next_actions": next_actions,
        "handoff": handoff,
        "takeover": handoff["takeover"],
        "change_log": change_log,
        "coverage": (nps or {}).get("coverage") if nps_ok else None,
        "case_id": case_id,
        "counts": counts,
    }
    for f in fields:
        key, desc = classify(f)
        if key == "source_metadata_field":
            mfield = norm_field(f)
            val = source_metadata.get(mfield)
            if val is None and mfield == "authors":
                val = source_metadata.get("authors")
            result[str(f)] = val
            result["contract_mapping"][str(f)] = {
                "field": str(f), "source": f"source_metadata.{mfield}", "meaning": desc,
                "satisfied": val is not None,
                "reason": None if val is not None else f"论文未提供 {mfield}（null）",
            }
        elif key and key in srcmap and srcmap[key] is not None:
            result[str(f)] = srcmap[key]
            result["contract_mapping"][str(f)] = {
                "field": str(f), "source": key, "meaning": desc, "satisfied": True,
                "evidence": "见对应顶层块与 artifacts_manifest.json",
            }
        else:
            result[str(f)] = {
                "_unmapped": True,
                "why": "case.json 声明的字段不在本 Skill 的语义映射表内；"
                       "未静默留空，也未编造内容。",
                "contract_field": str(f),
                "nearest_fields": [k for k in srcmap if key and key[:4] in k][:5]
                or ["nanopublications", "evidence_index", "verification", "sources", "answer"],
            }
            result["contract_mapping"][str(f)] = {
                "field": str(f), "source": None, "meaning": None, "satisfied": False,
                "reason": "无法确定该字段的语义来源；完整结果见 nanopublications/"
                          "evidence_index/verification/answer。",
            }

    # 合同里取不出字段名的条目：显式记录，不造字段、不生成 dict 字符串键
    result["contract_invalid_fields"] = invalid_contract_entries
    if invalid_contract_entries:
        result["contract_mapping"]["_invalid_fields"] = {
            "field": None, "source": None, "meaning": None, "satisfied": False,
            "reason": f"{len(invalid_contract_entries)} 个 output_contract 条目没有可识别的"
                      f"字段名（或字段名重复）；已在 contract_invalid_fields 逐条记录，"
                      f"未生成字段、未编造内容。",
            "count": len(invalid_contract_entries),
        }

    # ---- 写工件
    N.dump_json(os.path.join(out, "result.json"), result)
    with open(os.path.join(out, "result.md"), "w", encoding="utf-8") as fh:
        fh.write(answer)
    copies = ["verification.json", "verify_report.md", "paper.json", "digest.md",
              "full.md", "anchors.csv", "candidates.jsonl", "candidates.md", "nanopubs.json"]
    for name in copies:
        s = os.path.join(work, name)
        if os.path.isfile(s):
            shutil.copyfile(s, os.path.join(out, name))
    # 必写但可能为空的导出件（失败也保留）
    for name, header in (("claims.csv", export_nanopubs.CSV_CLAIMS),
                         ("evidence.csv", export_nanopubs.CSV_EVIDENCE)):
        p = os.path.join(out, name)
        if not os.path.isfile(p):
            with open(p, "w", encoding="utf-8", newline="") as fh:
                csv.writer(fh, lineterminator="\n").writerow(header)
    if not os.path.isfile(os.path.join(out, "nanopublications.jsonl")):
        open(os.path.join(out, "nanopublications.jsonl"), "w", encoding="utf-8").close()
    if not os.path.isfile(os.path.join(out, "provenance.json")):
        N.dump_json(os.path.join(out, "provenance.json"), provenance)
    if not os.path.isfile(os.path.join(out, "report.md")):
        with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(f"# 导出未执行\n\n状态：{status}\n\n原因：{status_reason}\n")

    arts = []
    for name in sorted(os.listdir(out)):
        p = os.path.join(out, name)
        if os.path.isfile(p) and name != "artifacts_manifest.json":
            arts.append({"path": name, "bytes": os.path.getsize(p), "sha256": sha256(p),
                         "role": role_of(name)})
    manifest = {
        "schema": "nanopublication/artifacts/v1",
        "case_id": case_id,
        "generated_at": gen,
        "result_status": status,
        "verification_status": v_status,
        "export_status": export_res.get("status"),
        "trig_wellformed": bool(export_res.get("trig_ok")),
        "counts": counts,
        "contract_fields": fields,
        "contract_satisfied": sum(1 for v in result["contract_mapping"].values()
                                  if v.get("satisfied")),
        "contract_invalid_fields": len(invalid_contract_entries),
        "artifacts": arts,
        "entrypoint": "result.json",
        "note": "所有文本工件 UTF-8；result.json 是唯一机器入口；"
                "nanopublications.trig 是未注册的本地草稿。",
    }
    N.dump_json(os.path.join(out, "artifacts_manifest.json"), manifest)
    summary = {
        "status": status, "case_id": case_id, "verification": v_status,
        "export": export_res.get("status"), "nanopublications": len(nplist),
        "evidence": len(ev_index),
        "contract_fields": len(fields),
        "contract_satisfied": manifest["contract_satisfied"],
        "trig_ok": bool(export_res.get("trig_ok")),
        "artifacts": len(arts) + 1, "out": out,
    }
    print(__import__("json").dumps(summary, ensure_ascii=False))
    log(f"result.json written: status={status} nps={len(nplist)} "
        f"contract={manifest['contract_satisfied']}/{len(fields)}")
    return 0 if status in ("success", "partial") else 2


def role_of(name):
    return {
        "result.json": "machine entrypoint",
        "result.md": "human answer",
        "nanopublications.jsonl": "records",
        "claims.csv": "claims",
        "evidence.csv": "evidence",
        "provenance.json": "provenance",
        "report.md": "export report",
        "verification.json": "verification",
        "verify_report.md": "verification report",
        "artifacts_manifest.json": "manifest",
        "paper.json": "parse artifact",
        "digest.md": "parse artifact",
        "full.md": "parse artifact",
        "anchors.csv": "parse artifact",
        "candidates.jsonl": "candidate artifact",
        "candidates.md": "candidate artifact",
        "nanopubs.json": "agent input snapshot",
        "nanopublications.trig": "trig draft",
    }.get(name, "artifact")


if __name__ == "__main__":
    sys.exit(main())
