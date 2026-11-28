#!/usr/bin/env python3
"""export_nanopubs.py — 把已核验的 nanopubs.json 导出成结构化交付件。

产出（--out）：
  nanopublications.jsonl  一行一条，按 NP 编号稳定排序；含稳定 id 与逐条核验状态
  claims.csv              断言/三元组/置信度/锚点摘要
  evidence.csv            证据行：锚点/页码/quote/support/本地匹配结果
  provenance.json         来源指纹、抽取方式、核验状态、TriG 四图结构核验、IRI 表
  nanopublications.trig   四图 TriG 本地草稿（head/assertion/provenance/pubinfo）
  report.md               人读导出报告（含 T01–T10 结构核验与人工确认项）

硬约束：
  * 必须读 verification.json；没有核验结果 → blocking，导出仍可做（供排错），
    但状态不可能是 success。
  * TriG 是本地草稿：identifier 未注册、未计算 trusty URI；DOI/URL 已知时用真实 IRI，
    未知实体一律 literal/bnode，不造实体 IRI。
  * 所有 literal 走同一转义函数；写出后再从磁盘读回跑一遍结构核验（不信任写出器）。

用法：
  python3 export_nanopubs.py --work /app/work --out /app/output [--case case.json]
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

import nanopub_lib as N

CSV_CLAIMS = ["claim_id", "nanopub_id", "assertion", "claim_type", "subject", "predicate",
              "predicate_surface", "object", "polarity", "modality", "confidence_level",
              "confidence_basis", "status", "anchor_ids", "pages", "dup_of",
              "conflict_group", "source_candidate_id"]
CSV_EVIDENCE = ["nanopub_id", "evidence_index", "anchor_id", "page", "quote", "support",
                "covers", "fig_table_ref", "why_not_shorter", "quote_match",
                "page_ok", "note"]


def log(msg):
    sys.stderr.write(f"[export] {msg}\n")


def stable_nps(nps):
    arr = [np for np in (nps.get("nanopublications") or []) if isinstance(np, dict)]
    return sorted(arr, key=lambda x: N.natural_id_key(x))


def evidence_rows(nps, paper):
    idx = N.anchor_index(paper) if isinstance(paper, dict) else {}
    rows = []
    for np in stable_nps(nps):
        for i, e in enumerate(np.get("evidence") or []):
            if not isinstance(e, dict):
                continue
            aid = str(e.get("anchor_id") or "")
            rec = idx.get(aid)
            quote = str(e.get("quote") or "")
            m = N.quote_match(quote, (rec or {}).get("text") or "") if rec else "no_anchor"
            page_ok = None
            if rec and isinstance(rec.get("page"), int):
                try:
                    page_ok = rec["page"] <= int(e.get("page")) <= (rec.get("page_end") or rec["page"])
                except (TypeError, ValueError):
                    page_ok = False
            note = ""
            if not rec:
                note = "anchor 不存在"
            elif m == "fail":
                note = "quote 不在该锚点内"
            elif page_ok is False:
                note = "页码与锚点不符"
            rows.append({
                "nanopub_id": np.get("id"),
                "evidence_index": i,
                "anchor_id": aid,
                "page": e.get("page"),
                "quote": quote,
                "support": e.get("support"),
                "covers": "|".join(str(c) for c in (e.get("covers") or [])),
                "fig_table_ref": e.get("fig_table_ref") if e.get("fig_table_ref") is not None else "",
                "why_not_shorter": e.get("why_not_shorter") if e.get("why_not_shorter") is not None else "",
                "quote_match": m,
                "page_ok": "" if page_ok is None else ("true" if page_ok else "false"),
                "note": note,
            })
    return rows


def export(work, out, case_path=None, generated_at=None):
    work = os.path.abspath(work)
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    paper = N.load_json(os.path.join(work, "paper.json"))
    nps = N.load_json(os.path.join(work, "nanopubs.json"))
    verification = N.load_json(os.path.join(work, "verification.json"))
    case = N.load_json(case_path) if case_path else {}
    if not isinstance(case, dict) or not case:
        case = (paper or {}).get("case") or {}
    if not isinstance(case, dict):
        case = {}
    case_id = (case.get("case_id") or (paper or {}).get("case", {}).get("case_id")
               or (nps or {}).get("case_id") or "UNKNOWN")
    generated_at = generated_at or N.now_iso()

    blocking = []
    if not isinstance(paper, dict):
        blocking.append("paper.json 缺失：没有可核对的原文")
    if not isinstance(nps, dict):
        blocking.append("nanopubs.json 缺失：没有可导出的断言")
    if not isinstance(verification, dict):
        blocking.append("verification.json 缺失：导出必须基于核验结果")

    nplist = stable_nps(nps) if isinstance(nps, dict) else []
    src = {}
    if isinstance(nps, dict) and isinstance(nps.get("source"), dict):
        src = dict(nps["source"])
    src.setdefault("source_id", "SRC1")
    if isinstance(paper, dict):
        psrc = paper.get("source") or {}
        src.setdefault("material_path", psrc.get("path"))
        src.setdefault("sha256", psrc.get("sha256"))
    meta = (paper or {}).get("meta") or {} if isinstance(paper, dict) else {}

    # TriG 只在有断言时生成；结构核验同时跑内存文本与磁盘回读
    trig_text = None
    trig_report = {"ok": False, "checks": [], "error": "no_assertions"}
    iri_map = []
    if nplist:
        trig_text, trig_report, iri_map = N.build_trig(
            nplist, src, case_id, generated_at,
            verification_status=(verification or {}).get("status", "missing"))
        trig_path = os.path.join(out, "nanopublications.trig")
        with open(trig_path, "w", encoding="utf-8") as fh:
            fh.write(trig_text)
        with open(trig_path, encoding="utf-8") as fh:
            disk = fh.read()
        disk_report = N.check_trig(disk)
        trig_report = {"memory": trig_report, "disk": disk_report,
                       "ok": bool(trig_report.get("ok") and disk_report.get("ok")),
                       "checks": disk_report.get("checks") or [],
                       "counts": disk_report.get("counts") or {},
                       "iris": disk_report.get("iris") or {}}
    else:
        trig_path = os.path.join(out, "nanopublications.trig")
        if os.path.isfile(trig_path):
            os.remove(trig_path)

    # nanopublications.jsonl（稳定排序、一行一条）
    jl_rows = []
    for np in nplist:
        iri = next((x for x in iri_map if x.get("id") == np.get("id")), {})
        ev = np.get("evidence") or []
        jl_rows.append({
            "schema": "nanopublication/record/v1",
            "id": np.get("id"),
            "case_id": case_id,
            "iri": iri.get("np"),
            "assertion": np.get("assertion"),
            "claim_type": np.get("claim_type"),
            "source_candidate_id": np.get("source_candidate_id"),
            "derived_from": np.get("derived_from"),
            "subject": np.get("subject"),
            "predicate": np.get("predicate"),
            "predicate_surface": np.get("predicate_surface"),
            "object": np.get("object"),
            "qualifiers": np.get("qualifiers"),
            "polarity": np.get("polarity"),
            "modality": np.get("modality"),
            "evidence": ev,
            "provenance": np.get("provenance"),
            "confidence": np.get("confidence"),
            "status": np.get("status"),
            "dup_of": np.get("dup_of"),
            "conflict_group": np.get("conflict_group"),
            "evidence_summary": {
                "n_evidence": len(ev),
                "anchor_ids": [e.get("anchor_id") for e in ev if isinstance(e, dict)],
                "pages": [e.get("page") for e in ev if isinstance(e, dict)],
            },
        })
    N.dump_jsonl(os.path.join(out, "nanopublications.jsonl"), jl_rows)

    # claims.csv
    claims = []
    for np in nplist:
        ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
        claims.append({
            "claim_id": np.get("id"),
            "nanopub_id": np.get("id"),
            "assertion": np.get("assertion"),
            "claim_type": np.get("claim_type"),
            "subject": (np.get("subject") or {}).get("text"),
            "predicate": np.get("predicate"),
            "predicate_surface": np.get("predicate_surface"),
            "object": (np.get("object") or {}).get("text"),
            "polarity": np.get("polarity"),
            "modality": np.get("modality"),
            "confidence_level": (np.get("confidence") or {}).get("level"),
            "confidence_basis": (np.get("confidence") or {}).get("basis"),
            "status": np.get("status"),
            "anchor_ids": "|".join(str(e.get("anchor_id")) for e in ev),
            "pages": "|".join(str(e.get("page")) for e in ev),
            "dup_of": np.get("dup_of") if np.get("dup_of") is not None else "",
            "conflict_group": np.get("conflict_group") if np.get("conflict_group") is not None else "",
            "source_candidate_id": np.get("source_candidate_id"),
        })
    with open(os.path.join(out, "claims.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_CLAIMS, lineterminator="\n")
        w.writeheader()
        for row in claims:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_CLAIMS})

    ev_rows = evidence_rows(nps, paper) if isinstance(nps, dict) else []
    with open(os.path.join(out, "evidence.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_EVIDENCE, lineterminator="\n")
        w.writeheader()
        for row in ev_rows:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_EVIDENCE})

    # 导出状态：只有核验 pass 且输入 status=success 才是 success
    v_status = (verification or {}).get("status")
    in_status = (nps or {}).get("status") if isinstance(nps, dict) else None
    if blocking:
        status, reason = "failed", "；".join(blocking)
    elif not nplist:
        status, reason = "failed", "没有任何 nanopublication 可导出"
    elif v_status == "pass" and in_status == "success" and trig_report.get("ok"):
        status, reason = "success", ""
    elif v_status in ("pass", "partial") and in_status in ("success", "partial"):
        status = "partial"
        reason = ("；".join((verification or {}).get("major_failures") or [])
                  or (str((nps or {}).get("status_reason") or "").strip()
                      if in_status == "partial" else "")
                  or ("" if trig_report.get("ok") else "TriG 四图结构核验未通过")
                  or "核验或输入声明为 partial")
    else:
        status = "failed"
        reason = ("核验未通过：" + "；".join((verification or {}).get("blocking_failures") or [])) \
            if (verification or {}).get("blocking_failures") else \
            f"verification={v_status!r}, nanopubs.status={in_status!r}"

    provenance = {
        "schema": N.SCHEMA_EXPORT,
        "case_id": case_id,
        "generated_at": generated_at,
        "export_status": status,
        "status_reason": reason,
        "source": {
            "source_id": src.get("source_id"),
            "title": src.get("title") or meta.get("title"),
            "authors": src.get("authors") or meta.get("authors") or [],
            "year": src.get("year") if src.get("year") is not None else meta.get("year"),
            "version": src.get("version"),
            "version_type": src.get("version_type"),
            "doi": src.get("doi") or meta.get("doi"),
            "arxiv": src.get("arxiv") or meta.get("arxiv"),
            "url": src.get("url") or meta.get("url"),
            "venue": src.get("venue") or meta.get("venue"),
            "material_path": src.get("material_path"),
            "sha256": src.get("sha256"),
        },
        "extraction": "agent_assertion_extraction",
        "verification": {
            "status": v_status,
            "overall": (verification or {}).get("overall"),
            "blocking_failures": (verification or {}).get("blocking_failures") or [],
            "major_failures": (verification or {}).get("major_failures") or [],
        },
        "trig_wellformedness": {
            "ok": bool(trig_report.get("ok")),
            "standard": "https://nanopub.net/guidelines/working_draft/ (4 graphs, 10 conditions)",
            "checks": trig_report.get("checks") or [],
            "counts": trig_report.get("counts") or {},
        },
        "local_identifier_policy": {
            "registered": False,
            "trusty_uri": False,
            "note": "本地草稿 IRI（https://w3id.org/np/local/...）：未注册、未计算 trusty URI、"
                    "不声称可解析；DOI/URL 仅作为 prov:wasDerivedFrom 的已知 IRI 记录。",
        },
        "nanopublications": iri_map,
        "counts": {"nanopublications": len(nplist), "claims": len(claims),
                   "evidence": len(ev_rows)},
    }
    N.dump_json(os.path.join(out, "provenance.json"), provenance)

    report = render_report(case_id, status, reason, nplist, ev_rows, verification,
                           trig_report, provenance)
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(report)

    log(f"exported status={status} nps={len(nplist)} trig_ok={trig_report.get('ok')}")
    return {
        "status": status,
        "status_reason": reason,
        "case_id": case_id,
        "nanopublications": len(nplist),
        "claims": len(claims),
        "evidence": len(ev_rows),
        "trig_ok": bool(trig_report.get("ok")),
        "trig": trig_report,
        "provenance": provenance,
        "files": ["nanopublications.jsonl", "claims.csv", "evidence.csv",
                  "provenance.json", "report.md"]
                 + (["nanopublications.trig"] if nplist else []),
        "generated_at": generated_at,
    }


def render_report(case_id, status, reason, nplist, ev_rows, verification, trig, prov):
    v = verification or {}
    L = [f"# nanopublication 导出报告 — {case_id}", ""]
    L.append(f"- 导出状态：**{status}**" + (f"（{reason}）" if reason else ""))
    L.append(f"- 核验状态：**{v.get('status', 'missing')}**"
             f" · 机械一致性 {((v.get('overall') or {}).get('value'))}"
             f"（{(v.get('overall') or {}).get('kind')}）")
    L.append(f"- 断言 {len(nplist)} 条 · 证据行 {len(ev_rows)} 行")
    L.append("- TriG 是**本地草稿**：identifier 未注册、未计算 trusty URI，"
             "`https://w3id.org/np/local/...` 不可解析。")
    L.append("")
    if status != "success":
        L.append("> 非 success：本报告仍导出供排错；`result.json` 不会把本次运行写成成功。")
        if v.get("blocking_failures"):
            L.append("> blocking: " + "；".join(v["blocking_failures"]))
        L.append("")
    L.append("## 断言与证据")
    L.append("")
    L.append("| id | predicate | polarity/modality | 断言 | 锚点/页码 | 本地引文核对 |")
    L.append("|-|-|-|-|-|-|")
    for np in nplist:
        npid = np.get("id")
        ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
        pos = ", ".join(f"{e.get('anchor_id')} p.{e.get('page')}" for e in ev)
        checks = ", ".join(sorted({r["quote_match"] + ("/page_ok" if r["page_ok"] == "true"
                                                      else ("/page_bad" if r["page_ok"] == "false" else ""))
                                   for r in ev_rows if r["nanopub_id"] == npid})) or "—"
        L.append(f"| `{npid}` | `{np.get('predicate')}` | {np.get('polarity')}/"
                 f"{np.get('modality')} | {str(np.get('assertion') or '').replace('|', '/')} | "
                 f"{pos} | {checks} |")
    L.append("")
    L.append("## TriG 四图结构核验（官方 working draft 的 10 条）")
    L.append("")
    L.append(f"- 总体：**{'PASS' if trig.get('ok') else 'FAIL'}**"
             f"（quads={((trig.get('counts') or {}).get('quads'))}）")
    L.append("")
    L.append("| 条件 | 结果 | 细节 |")
    L.append("|-|-|-|")
    for c in trig.get("checks") or []:
        L.append(f"| {c['id']} {c['name']} | {'PASS' if c['ok'] else '**FAIL**'} | "
                 f"{str(c.get('detail') or '').replace('|', '/')[:160]} |")
    L.append("")
    iris = trig.get("iris") or {}
    if iris.get("N"):
        L.append(f"- N=`{iris.get('N')}`")
        L.append(f"- H=`{iris.get('H')}` · A=`{iris.get('A')}`")
        L.append(f"- P=`{iris.get('P')}` · I=`{iris.get('I')}`")
        L.append("")
    L.append("## 来源与 provenance")
    L.append("")
    s = prov.get("source") or {}
    L.append(f"- 论文：{s.get('title')} · {s.get('year')}")
    L.append(f"- DOI：`{s.get('doi')}` · arXiv：`{s.get('arxiv')}` · version：`{s.get('version')}`")
    L.append(f"- 材料：`{s.get('material_path')}` · sha256 `{s.get('sha256')}`")
    L.append(f"- 抽取：`{prov.get('extraction')}`；DOI/URL 放在 provenance 的 "
             f"`prov:wasDerivedFrom`，抽取者放 pubinfo 的 `dct:creator`。")
    L.append("")
    L.append("## 必须人工确认")
    L.append("")
    for h in v.get("human_review") or []:
        L.append(f"- {h.get('item')}")
    if not v.get("human_review"):
        L.append("- 无核验结果：本次导出没有人工确认清单，需先跑 verify_nanopubs.py。")
    return "\n".join(L)


def main(argv=None):
    N.ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="导出 nanopublication 结构化交付件")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--case", default="")
    ap.add_argument("--generated-at", default="", help="固定时间戳（自测用；默认当前时间）")
    args = ap.parse_args(argv)
    res = export(args.work, args.out, args.case or None, args.generated_at or None)
    print(__import__("json").dumps({k: res[k] for k in
                                    ("status", "case_id", "nanopublications", "claims",
                                     "evidence", "trig_ok", "status_reason")},
                                   ensure_ascii=False))
    return 0 if res["status"] == "success" else (1 if res["status"] == "partial" else 2)


if __name__ == "__main__":
    sys.exit(main())
