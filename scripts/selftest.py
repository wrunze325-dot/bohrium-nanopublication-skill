#!/usr/bin/env python3
"""selftest.py — 用内置合成论文跑完整链路，并注入缺陷验证核验规则真的会抓。

链路：parse_paper → make_candidates →（内置 7 条合规断言）nanopubs.json →
      verify_nanopubs → export_nanopubs → assemble_result。

测试至少 20 项，其中至少 14 项是缺陷注入；正向样例必须 pass（不能被自己的规则误杀）。
报告写到 --out/selftest_report.json；全部通过才 rc=0。

用法：python3 selftest.py --out /app/output [--keep]
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import os
import shutil
import sys
import time

import nanopub_lib as N
import parse_paper
import make_candidates
import verify_nanopubs
import export_nanopubs
import assemble_result

CASE_ID = "SELFTEST-001"
GEN_AT = "2024-01-01T00:00:00+00:00"

SAMPLE_MD = """# Sparse Attention for Long-Context Retrieval: A Synthetic Study

A. Example, B. Sample

arXiv:2401.01234v3

This document is synthetic and written for self-testing only. DOI: 10.1234/synthetic.2024.001. https://example.org/synthetic-paper

© 2024 Example Society. Proceedings of the Synthetic Conference on Language Models.

## Abstract

We propose SparseFormer, a sparse attention encoder for long-context retrieval. On the Synthetic Retrieval Benchmark, SparseFormer outperforms the dense baseline by 12.4% in accuracy.

## 1 Introduction

Long-context retrieval is limited by quadratic attention cost. Prior work reduces cost with chunking or sparse attention. SparseFormer builds on a transformer encoder.

## 2 Method

We use a transformer encoder with block-sparse attention and a learned routing gate. The model was evaluated on the Synthetic Retrieval Benchmark. Training used 4.5 million document pairs.

## 3 Results

Accuracy increased by 12.4% compared with the dense baseline. Latency decreased from 11.7 ms to 8.2 ms under the same batch size. Retrieval accuracy is associated with document length in the benchmark. SparseFormer does not generalize to out-of-domain samples in our preliminary tests.

Figure 1: Retrieval accuracy of SparseFormer versus the dense baseline on the Synthetic Retrieval Benchmark.

## 4 Conclusion

Sparse attention can match dense retrieval accuracy at lower latency. However, the method may fail on out-of-domain data.

## References

[1] A. Example. Sparse attention. Journal of Synthetic Results, 2023.
"""

CASE = {
    "case_id": CASE_ID,
    "task": "从论文抽取可锚定的科研断言并导出 nanopublication 草稿",
    "output_contract": {
        "fields": ["nanopublications", "claims", "evidence", "sources",
                   "source_metadata", "provenance", "verification", "status",
                   "uncertainties", "conflicts", "answer", "report",
                   "next_actions", "handoff", "title", "doi",
                   "custom_mystery_field"]
    },
}


class Rec:
    def __init__(self):
        self.rows = []

    def add(self, tid, name, kind, ok, detail=""):
        self.rows.append({"id": tid, "name": name, "kind": kind,
                          "ok": bool(ok), "detail": str(detail)[:900]})
        return bool(ok)

    def expect(self, tid, name, kind, cond, detail=""):
        return self.add(tid, name, kind, cond, detail)

    @property
    def failed(self):
        return [r for r in self.rows if not r["ok"]]


def run_quiet(fn, argv):
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        rc = fn(argv)
        out = sys.stdout.getvalue()
    finally:
        sys.stdout = old
    return rc, out


def write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def find_cand(cands, needle):
    for c in cands:
        if needle in c["text"]:
            return c
    raise KeyError(f"candidate not found: {needle!r}")


def make_np(cid, cand, sha, *, assertion, claim_type, pred, surface, subj, obj,
            quals=None, polarity="affirm", modality="asserted",
            level="high", basis="text_explicit", support="direct",
            covers=None, quote=None, why=""):
    return {
        "id": cid,
        "assertion": assertion,
        "claim_type": claim_type,
        "source_candidate_id": cand["candidate_id"],
        "derived_from": [cand["candidate_id"]],
        "subject": {"text": subj, "id": None},
        "predicate": pred,
        "predicate_surface": surface,
        "object": {"text": obj, "id": None},
        "qualifiers": quals or {"scope": "", "population": "", "conditions": [],
                                "comparator": "", "time": "", "location": "",
                                "units": [], "other": []},
        "polarity": polarity,
        "modality": modality,
        "evidence": [{
            "anchor_id": cand["anchor_id"],
            "page": cand["page"],
            "quote": quote if quote is not None else cand["text"],
            "support": support,
            "covers": covers or ["subject", "predicate", "object"],
            "why_not_shorter": why,
            "fig_table_ref": None,
        }],
        "provenance": {"source_id": "SRC1", "material_sha256": sha,
                       "extraction": "agent_assertion_extraction"},
        "confidence": {"level": level, "basis": basis,
                       "reason": "" if level != "low" else "仅图表题注支持，需人工确认"},
        "status": "asserted",
        "conflict_group": None,
        "dup_of": None,
    }


def build_base_nanopubs(paper, cands):
    sha = str((paper.get("source") or {}).get("sha256"))
    meta = paper.get("meta") or {}
    c_out = find_cand(cands, "SparseFormer outperforms the dense baseline by 12.4%")
    c_inc = find_cand(cands, "Accuracy increased by 12.4% compared with")
    c_lat = find_cand(cands, "Latency decreased from 11.7 ms")
    c_use = find_cand(cands, "We use a transformer encoder")
    c_lim = find_cand(cands, "does not generalize to out-of-domain")
    c_may = find_cand(cands, "the method may fail")
    c_assoc = find_cand(cands, "is associated with document length")

    nps = [
        make_np("NP001", c_out, sha,
                assertion=("SparseFormer outperforms the dense baseline by 12.4% in accuracy "
                           "on the Synthetic Retrieval Benchmark."),
                claim_type="finding", pred="outperforms", surface="outperforms",
                subj="SparseFormer", obj="the dense baseline",
                quals={"scope": "on the Synthetic Retrieval Benchmark", "population": "",
                       "conditions": [], "comparator": "the dense baseline", "time": "",
                       "location": "", "units": ["%"], "other": []}),
        make_np("NP002", c_inc, sha,
                assertion=("Accuracy increased by 12.4% compared with the dense baseline."),
                claim_type="result", pred="increases", surface="increased by",
                subj="accuracy", obj="12.4%",
                quals={"scope": "", "population": "", "conditions": [],
                       "comparator": "the dense baseline", "time": "",
                       "location": "", "units": ["%"], "other": []}),
        make_np("NP003", c_lat, sha,
                assertion=("Latency decreased from 11.7 ms to 8.2 ms under the same batch size."),
                claim_type="result", pred="decreases", surface="decreased from",
                subj="latency", obj="11.7 ms to 8.2 ms",
                quals={"scope": "", "population": "",
                       "conditions": ["under the same batch size"], "comparator": "",
                       "time": "", "location": "", "units": ["ms"], "other": []}),
        make_np("NP004", c_use, sha,
                assertion=("We use a transformer encoder with block-sparse attention."),
                claim_type="method", pred="uses_method", surface="use",
                subj="we", obj="transformer encoder",
                level="medium"),
        make_np("NP005", c_lim, sha,
                assertion=("SparseFormer does not generalize to out-of-domain samples."),
                claim_type="limitation", pred="has_limitation",
                surface="does not generalize to", subj="SparseFormer",
                obj="out-of-domain samples", polarity="negate", level="medium"),
        make_np("NP006", c_may, sha,
                assertion=("The method may fail on out-of-domain data."),
                claim_type="limitation", pred="has_limitation", surface="may fail",
                subj="the method", obj="out-of-domain data", modality="hedged",
                level="medium"),
        make_np("NP007", c_assoc, sha,
                assertion=("Retrieval accuracy is associated with document length."),
                claim_type="finding", pred="associated_with", surface="associated with",
                subj="retrieval accuracy", obj="document length", level="medium"),
    ]
    return {
        "schema": N.SCHEMA_INPUT,
        "case_id": CASE_ID,
        "source": {
            "source_id": "SRC1",
            "title": meta.get("title"),
            "authors": meta.get("authors") or [],
            "year": meta.get("year"),
            "version": "v3" if meta.get("arxiv_version") else None,
            "version_type": "arxiv" if meta.get("arxiv_version") else None,
            "doi": meta.get("doi"),
            "arxiv": meta.get("arxiv"),
            "url": meta.get("url"),
            "venue": meta.get("venue"),
            "material_path": (paper.get("source") or {}).get("path"),
            "sha256": sha,
        },
        "coverage": {"scope": "full text except references",
                     "included_sections": [s["sid"] for s in paper.get("sections") or []],
                     "excluded_sections": ["references"],
                     "reason": "参考文献不承载本文断言"},
        "nanopublications": nps,
        "conflicts": [],
        "uncertainties": [],
        "status": "success",
        "status_reason": "",
    }


def check_failed(verdict, cid):
    for c in verdict.get("checks") or []:
        if c["id"] == cid:
            return (not c["ok"]), c
    return False, {}


def defect_work(base_dir, base_nps, paper_work, name, mutate):
    d = os.path.join(base_dir, "_defects", name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    for f in ("paper.json", "candidates.jsonl"):
        src = os.path.join(paper_work, f)
        if os.path.isfile(src):
            shutil.copyfile(src, os.path.join(d, f))
    nps = copy.deepcopy(base_nps)
    mutate(nps)
    N.dump_json(os.path.join(d, "nanopubs.json"), nps)
    return d


def main(argv=None):
    N.ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="nanopublication 工具链自测")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--keep", action="store_true", help="保留中间工作目录")
    args = ap.parse_args(argv)
    t0 = time.time()
    out = os.path.abspath(args.out)
    base = os.path.join(out, "_selftest")
    shutil.rmtree(base, ignore_errors=True)
    indir = os.path.join(base, "in")
    work = os.path.join(base, "work")
    outdir = os.path.join(base, "out")
    for d in (indir, work, outdir):
        os.makedirs(d, exist_ok=True)
    rec = Rec()

    write(os.path.join(indir, "paper.md"), SAMPLE_MD)
    N.dump_json(os.path.join(indir, "case.json"), CASE)
    case_path = os.path.join(indir, "case.json")

    # ---------------------------------------------------------------- pipeline
    rc_parse, _ = run_quiet(parse_paper.main,
                            ["--input", indir, "--out", work])
    paper = N.load_json(os.path.join(work, "paper.json")) or {}
    rc_cand, _ = run_quiet(make_candidates.main, ["--work", work])
    cands = N.load_jsonl(os.path.join(work, "candidates.jsonl"))
    base_nps = build_base_nanopubs(paper, cands)
    N.dump_json(os.path.join(work, "nanopubs.json"), base_nps)

    verdict, v_status = verify_nanopubs.run(work)
    exp = export_nanopubs.export(work, outdir, case_path, GEN_AT)
    rc_asm, asm_stdout = run_quiet(assemble_result.main,
                                  ["--work", work, "--out", outdir,
                                   "--case", case_path, "--generated-at", GEN_AT])
    result = N.load_json(os.path.join(outdir, "result.json")) or {}
    trig = open(os.path.join(outdir, "nanopublications.trig"), encoding="utf-8").read() \
        if os.path.isfile(os.path.join(outdir, "nanopublications.trig")) else ""

    # ------------------------------------------------------------- positive tests
    src = paper.get("source") or {}
    meta = paper.get("meta") or {}
    rec.expect("P01", "解析产物齐备且元数据来自原文", "positive",
               rc_parse == 0 and paper.get("status") == "ok"
               and all(k in paper for k in ("schema", "status", "source", "meta", "sections",
                                            "paragraphs", "figures", "tables", "equations",
                                            "references", "uncertainties", "next_actions"))
               and all(k in src for k in ("path", "sha256", "materials", "backend", "pages"))
               and meta.get("doi") == "10.1234/synthetic.2024.001"
               and meta.get("arxiv") == "2401.01234"
               and str(meta.get("arxiv_version")) == "3"
               and meta.get("url") == "https://example.org/synthetic-paper"
               and meta.get("copyright_year") == 2024
               and meta.get("year") == 2024,
               f"rc={rc_parse} title={meta.get('title')!r} doi={meta.get('doi')!r} "
               f"arxiv={meta.get('arxiv')!r} v={meta.get('arxiv_version')!r}")

    # 候选句不丢段落
    lost = []
    for p in paper.get("paragraphs") or []:
        seg = [c for c in cands if c["anchor_id"] == p["pid"]]
        seg.sort(key=lambda x: x["sentence_index"])
        if not seg:
            lost.append(p["pid"])
            continue
        joined = N.loose_key(" ".join(c["text"] for c in seg))
        if joined != N.loose_key(p["text"]):
            lost.append(p["pid"])
    rec.expect("P02", "候选句覆盖每个段落且不丢字", "positive",
               rc_cand == 0 and len(cands) >= 8 and not lost
               and all(format_ok(c["candidate_id"]) for c in cands)
               and all(c["page"] == (paper_para(paper, c["anchor_id"]) or {}).get("page")
                       for c in cands),
               f"rc={rc_cand} cands={len(cands)} lost={lost[:5]}")

    rec.expect("P03", "正向样例通过核验（不被自己的规则误杀）", "positive",
               v_status == "pass" and not verdict.get("blocking_failures")
               and not verdict.get("major_failures")
               and (verdict.get("overall") or {}).get("kind") == "mechanical_ratio"
               and 0.0 <= (verdict.get("overall") or {}).get("value", -1) <= 1.0
               and verdict.get("machine_decidable") and verdict.get("human_review"),
               f"status={v_status} blocking={verdict.get('blocking_failures')} "
               f"major={verdict.get('major_failures')}")

    trig_checks = (exp.get("trig") or {}).get("checks") or []
    trig_ids_ok = {c["id"] for c in trig_checks if c["ok"]}
    required = {f"T{i:02d}" for i in range(1, 11)}
    files_ok = all(os.path.isfile(os.path.join(outdir, f)) for f in
                   ("nanopublications.jsonl", "claims.csv", "evidence.csv",
                    "provenance.json", "nanopublications.trig", "report.md"))
    jl_rows = N.load_jsonl(os.path.join(outdir, "nanopublications.jsonl"))
    jl_ids = [r.get("id") for r in jl_rows]
    rec.expect("P04", "导出件齐备、JSONL 稳定、TriG 四图十条通过", "positive",
               exp.get("status") == "success" and files_ok
               and (exp.get("trig") or {}).get("ok") is True
               and required.issubset(trig_ids_ok)
               and len(jl_rows) == len(base_nps["nanopublications"])
               and jl_ids == sorted(jl_ids, key=lambda x: int(str(x)[2:]))
               and exp.get("claims") == len(base_nps["nanopublications"]),
               f"export={exp.get('status')} trig_ok={(exp.get('trig') or {}).get('ok')} "
               f"missing={sorted(required - trig_ids_ok)} rows={len(jl_rows)}")

    req_top = ["schema", "case_id", "task", "status", "status_reason", "nanopublications",
               "claims", "evidence_index", "sources", "source_metadata", "provenance",
               "verification", "uncertainties", "conflicts", "output_contract",
               "contract_mapping", "change_log", "next_actions", "handoff", "answer"]
    rec.expect("P05", "result.json 顶层契约字段齐备且状态为 success", "positive",
               rc_asm == 0 and result.get("schema") == N.SCHEMA_RESULT
               and result.get("case_id") == CASE_ID
               and result.get("status") == "success"
               and result.get("claims") == result.get("nanopublications")
               and all(k in result for k in req_top)
               and len(result.get("evidence_index") or []) == 7
               and (result.get("source_metadata") or {}).get("doi")
               == "10.1234/synthetic.2024.001"
               and result.get("handoff", {}).get("status") == "complete",
               f"rc={rc_asm} status={result.get('status')} "
               f"missing={[k for k in req_top if k not in result]}")

    cm = result.get("contract_mapping") or {}
    rec.expect("P06", "合同字段保留原名：已映射 + 未映射显式说明", "positive",
               result.get("title") == meta.get("title")
               and result.get("doi") == meta.get("doi")
               and (result.get("custom_mystery_field") or {}).get("_unmapped") is True
               and cm.get("custom_mystery_field", {}).get("satisfied") is False
               and cm.get("nanopublications", {}).get("satisfied") is True
               and cm.get("verification", {}).get("satisfied") is True,
               f"title={result.get('title')!r} unmapped="
               f"{(result.get('custom_mystery_field') or {}).get('_unmapped')}")

    # 稳定性：同输入同时间戳 → 字节一致
    out2 = os.path.join(base, "out2")
    export_nanopubs.export(work, out2, case_path, GEN_AT)
    same = []
    for f in ("nanopublications.jsonl", "claims.csv", "evidence.csv",
              "provenance.json", "nanopublications.trig", "report.md"):
        p1, p2 = os.path.join(outdir, f), os.path.join(out2, f)
        same.append(os.path.isfile(p1) and os.path.isfile(p2)
                    and open(p1, "rb").read() == open(p2, "rb").read())
    rec.expect("P07", "重复导出一致（稳定 id / 稳定排序）", "positive",
               all(same), f"files_identical={same}")

    # TriG literal 转义往返（引号/反斜杠/换行不得破坏语法）
    esc_work = os.path.join(base, "_esc_work")
    os.makedirs(esc_work, exist_ok=True)
    for f in ("paper.json", "candidates.jsonl"):
        shutil.copyfile(os.path.join(work, f), os.path.join(esc_work, f))
    esc = copy.deepcopy(base_nps)
    weird_label = 'A "quoted" \\ subject'
    weird_assert = 'He said "hi" \\ and\n\ttabbed — ok'
    esc["nanopublications"][3]["subject"]["text"] = weird_label
    esc["nanopublications"][3]["assertion"] = weird_assert
    N.dump_json(os.path.join(esc_work, "nanopubs.json"), esc)
    out_esc = os.path.join(base, "out_esc")
    export_nanopubs.export(esc_work, out_esc, case_path, GEN_AT)
    esc_trig = open(os.path.join(out_esc, "nanopublications.trig"), encoding="utf-8").read()
    esc_quads = N.parse_trig(esc_trig)
    literals = [q["o"][1] for q in esc_quads if q["o"][0] == "literal"]
    rec.expect("P08", "TriG literal 正确转义并可回读", "positive",
               weird_label in literals and weird_assert in literals
               and N.check_trig(esc_trig)["ok"],
               f"label_in={weird_label in literals} assert_in={weird_assert in literals}")

    # output_contract 是对象 schema 时也要保留原字段名
    case2 = {"case_id": CASE_ID, "task": "object-schema contract",
             "output_contract": {"fields": {
                 "nanopublications": {"type": "array"},
                 "verification": {"type": "object"},
                 "mystery_field": {"type": "string"}}}}
    case2_path = os.path.join(base, "case2.json")
    N.dump_json(case2_path, case2)
    out_case2 = os.path.join(base, "out_case2")
    rc_c2asm, _ = run_quiet(assemble_result.main,
                            ["--work", work, "--out", out_case2,
                             "--case", case2_path, "--generated-at", GEN_AT])
    res2 = N.load_json(os.path.join(out_case2, "result.json")) or {}
    cm2 = res2.get("contract_mapping") or {}
    rec.expect("P09", "对象 schema 合同：原字段名与 _unmapped 都保留", "positive",
               rc_c2asm in (0, 2) and isinstance(res2.get("nanopublications"), list)
               and isinstance(res2.get("verification"), dict)
               and (res2.get("mystery_field") or {}).get("_unmapped") is True
               and cm2.get("mystery_field", {}).get("satisfied") is False
               and cm2.get("nanopublications", {}).get("satisfied") is True,
               f"rc={rc_c2asm} keys={list(cm2)}")

    # fields 为 list[dict]：按 name/field/id 取名，不产生 dict 字符串键
    case3 = {"case_id": CASE_ID, "task": "list-of-dict contract",
             "output_contract": {"fields": [
                 {"name": "nanopublications", "type": "array"},
                 {"field": "evidence", "type": "array"},
                 {"id": "status", "type": "string"}]}}
    case3_path = os.path.join(base, "case3.json")
    N.dump_json(case3_path, case3)
    out_case3 = os.path.join(base, "out_case3")
    rc_c3, _ = run_quiet(assemble_result.main,
                         ["--work", work, "--out", out_case3,
                          "--case", case3_path, "--generated-at", GEN_AT])
    res3 = N.load_json(os.path.join(out_case3, "result.json")) or {}
    cm3 = res3.get("contract_mapping") or {}
    bad_keys3 = [k for k in res3
                 if (not isinstance(k, str)) or "{" in k or "'name'" in k
                 or "'type'" in k]
    rec.expect("P10", "list 元素为 dict 的合同：按 name/field/id 取名", "positive",
               rc_c3 in (0, 2) and isinstance(res3.get("nanopublications"), list)
               and isinstance(res3.get("evidence"), list)
               and res3.get("status") == "success"
               and all(cm3.get(k, {}).get("satisfied") is True
                       for k in ("nanopublications", "evidence", "status"))
               and not bad_keys3
               and not (res3.get("contract_invalid_fields") or []),
               f"rc={rc_c3} keys={list(cm3)} bad_keys={bad_keys3[:3]}")

    # 无有效名 / 重复名：显式记录，不造字段
    case4 = {"case_id": CASE_ID, "task": "invalid contract entries",
             "output_contract": {"fields": [
                 {"type": "array"}, "verification", {"name": "verification"}]}}
    case4_path = os.path.join(base, "case4.json")
    N.dump_json(case4_path, case4)
    out_case4 = os.path.join(base, "out_case4")
    rc_c4, _ = run_quiet(assemble_result.main,
                         ["--work", work, "--out", out_case4,
                          "--case", case4_path, "--generated-at", GEN_AT])
    res4 = N.load_json(os.path.join(out_case4, "result.json")) or {}
    cm4 = res4.get("contract_mapping") or {}
    inv4 = res4.get("contract_invalid_fields") or []
    bad_keys4 = [k for k in res4 if (not isinstance(k, str)) or "{" in k]
    rec.expect("P11", "无有效名/重复名：显式记录且不造字段", "positive",
               rc_c4 in (0, 2) and isinstance(res4.get("verification"), dict)
               and cm4.get("verification", {}).get("satisfied") is True
               and len(inv4) == 2
               and any("name/field/id/key/property" in str(x.get("why")) for x in inv4)
               and any("重复" in str(x.get("why")) for x in inv4)
               and cm4.get("_invalid_fields", {}).get("satisfied") is False
               and not bad_keys4,
               f"rc={rc_c4} invalid={inv4} bad_keys={bad_keys4[:3]}")

    # 无文字层的扫描件：paper.json 存在但解析失败 → 先报解析原因，不伪造断言
    no_text = os.path.join(base, "_defects", "no_text_layer")
    shutil.rmtree(no_text, ignore_errors=True)
    os.makedirs(no_text, exist_ok=True)
    paper_nt = copy.deepcopy(paper)
    paper_nt.update(status="failed",
                    status_reason="no_text_layer: no readable text",
                    paragraphs=[], sections=[])
    N.dump_json(os.path.join(no_text, "paper.json"), paper_nt)
    out_nt = os.path.join(base, "out_no_text_layer")
    rc_nt, _ = run_quiet(assemble_result.main,
                         ["--work", no_text, "--out", out_nt,
                          "--case", case_path, "--generated-at", GEN_AT])
    res_nt = N.load_json(os.path.join(out_nt, "result.json")) or {}
    reason_nt = str(res_nt.get("status_reason") or "")
    handoff_nt = res_nt.get("handoff") or {}
    rec.expect("P12", "扫描件无文字层：解析失败原因优先传播且不伪造断言", "positive",
               rc_nt == 2 and res_nt.get("status") == "failed"
               and "no_text_layer" in reason_nt
               and res_nt.get("nanopublications") == []
               and res_nt.get("claims") == []
               and res_nt.get("evidence_index") == []
               and handoff_nt.get("status") == "blocked"
               and "no_text_layer" in str((handoff_nt.get("takeover") or {}).get("reason")),
               f"rc={rc_nt} status={res_nt.get('status')} handoff={handoff_nt.get('status')} "
               f"reason={reason_nt!r}")

    # ---- 元数据 / 数字 / 版本 / 合同 / 提示语 的单元级与链路级回归 ------------
    def stage(name, nps_mut=None, paper_mut=None):
        """复制出独立工作区：paper.json 可改、candidates.jsonl 照抄、nanopubs.json 可改。"""
        d = os.path.join(base, "_defects", name)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(os.path.join(work, "candidates.jsonl"),
                        os.path.join(d, "candidates.jsonl"))
        p_obj = copy.deepcopy(paper)
        if paper_mut:
            paper_mut(p_obj)
        N.dump_json(os.path.join(d, "paper.json"), p_obj)
        n_obj = copy.deepcopy(base_nps)
        if nps_mut:
            nps_mut(n_obj)
        N.dump_json(os.path.join(d, "nanopubs.json"), n_obj)
        return d

    def vcheck(verdict, cid):
        return next((c for c in verdict.get("checks") or [] if c["id"] == cid), {})

    # A：overall 只平均 inputs 里列出的真实比率（V05 用解析成功率，不用 unresolved 计数比）
    ov = verdict.get("overall") or {}
    ov_inputs = ov.get("inputs") or {}
    want_keys = {"V05.resolution_rate", "V07.fidelity_rate", "V10.support_rate",
                 "V11.presence_rate", "V12.vocab_rate", "V20.compliance_rate"}
    v05m = vcheck(verdict, "V05").get("metric") or {}
    ov_mean = (round(sum(ov_inputs.values()) / len(ov_inputs), 4) if ov_inputs else None)
    rec.expect("P13", "overall 只平均 inputs 列出的比率（干净样例 = 1.0）", "positive",
               set(ov_inputs) == want_keys
               and "V05.unresolved" not in ov_inputs
               and ov_mean is not None and abs(ov.get("value", -1) - ov_mean) < 1e-9
               and ov.get("value") == 1.0
               and ov.get("kind") == "mechanical_ratio"
               and v05m.get("resolution_rate") == 1.0
               and v05m.get("unresolved") == 0,
               f"value={ov.get('value')} inputs={sorted(ov_inputs)} V05={v05m}")

    # B：共享量级/百分号（真实 ResNet 句：「15.3/19.6 billion FLOPs」）
    real_resnet = ("the 152-layer ResNet (11.3 billion FLOPs) still has lower complexity "
                   "than VGG-16/19 nets (15.3/19.6 billion FLOPs)")
    pv = {round(v, 9) for _t, v in N.numeric_tokens(real_resnet)}
    claim1 = {round(v, 9) for _t, v in N.numeric_tokens("VGG-16 的 15.3 billion FLOPs")}
    claim2 = {round(v, 9) for _t, v in N.numeric_tokens("VGG-19 的 19.6 billion FLOPs")}
    m_mil = {round(v, 9) for _t, v in N.numeric_tokens("0.5/0.7 million samples")}
    pct = {round(v, 9) for _t, v in N.numeric_tokens("5/7%")}
    frac = {round(v, 9) for _t, v in N.numeric_tokens("1/2 cup and 2024/01 report")}
    dates = {round(v, 9) for _t, v in N.numeric_tokens("2024-01-02")}
    rec.expect("P14", "数字：15.3/19.6 billion 共享量级、分数与日期不乱乘", "positive",
               15300000000.0 in pv and 19600000000.0 in pv
               and claim1 <= pv and claim2 <= pv
               and m_mil == {500000.0, 700000.0}
               and pct == {5.0, 7.0}
               and 1000000.0 not in frac and 500000.0 not in frac
               and frac == {1.0, 2.0, 2024.0}
               and dates == {2024.0, 1.0, 2.0},
               f"paper_vals={sorted(pv)} mil={sorted(m_mil)} pct={sorted(pct)} "
               f"frac={sorted(frac)} dates={sorted(dates)}")

    # E：V21 版本号按数字比（真实输入常见 'arXiv:1706.03762v7'）
    ver_rows = []
    ver_ok = True
    for label, ver in (("vN", "v7"), ("bare", "7"), ("arxiv-id", "arXiv:1706.03762v7")):
        d = stage(f"version_{label}",
                  nps_mut=lambda n, ver=ver: n["source"].update(
                      arxiv="1706.03762", version=ver, version_type="preprint"),
                  paper_mut=lambda p: p["meta"].update(
                      arxiv="1706.03762", arxiv_version="7"))
        v, st = verify_nanopubs.run(d)
        c = vcheck(v, "V21")
        ok = bool(c.get("ok")) and st != "fail"
        ver_ok = ver_ok and ok
        ver_rows.append(f"{label}={ver!r}:{c.get('ok')}")
    rec.expect("P15", "V21 版本号按数字比：v7 / 7 / arXiv:…v7 都等于原文 v7", "positive",
               ver_ok, "; ".join(ver_rows))

    # E 反例：版本号真的不一致仍要抓
    d_vbad = stage("version_mismatch",
                   nps_mut=lambda n: n["source"].update(
                       arxiv="1706.03762", version="v6", version_type="preprint"),
                   paper_mut=lambda p: p["meta"].update(
                       arxiv="1706.03762", arxiv_version="7"))
    v_vbad, st_vbad = verify_nanopubs.run(d_vbad)
    c_vbad = vcheck(v_vbad, "V21")
    rec.expect("D28", "版本号不一致（v6 vs 原文 v7）→ V21 抓到", "defect",
               bool(c_vbad.get("ok")) is False and st_vbad in ("fail", "partial")
               and "版本" in str(c_vbad.get("detail") or ""),
               f"status={st_vbad} detail={str(c_vbad.get('detail'))[:200]}")

    # E：fig_table_ref 缺键视同 null；why_not_shorter 可缺省（短引文）
    def strip_optional_keys(n):
        for np in n["nanopublications"]:
            for e in np["evidence"]:
                e.pop("fig_table_ref", None)
                e.pop("why_not_shorter", None)
    d_soft = stage("optional_evidence_keys", nps_mut=strip_optional_keys)
    v_soft, st_soft = verify_nanopubs.run(d_soft)
    rec.expect("P16", "证据可选键缺省：fig_table_ref/why_not_shorter 缺失不 blocking", "positive",
               bool(vcheck(v_soft, "V01").get("ok")) is True
               and bool(vcheck(v_soft, "V08").get("ok")) is True
               and st_soft == "pass",
               f"status={st_soft} V01={vcheck(v_soft, 'V01').get('ok')} "
               f"V08={vcheck(v_soft, 'V08').get('ok')}")

    # E 反例：多句引文缺 why_not_shorter 仍要抓（V08 major）
    two_sents = ("Accuracy increased by 12.4% compared with the dense baseline. "
                 "Latency decreased from 11.7 ms to 8.2 ms under the same batch size.")

    def long_quote_mut(n):
        e = n["nanopublications"][1]["evidence"][0]
        e["quote"] = two_sents
        e.pop("why_not_shorter", None)
    d_why = stage("missing_why_long_quote", nps_mut=long_quote_mut)
    v_why, _st_why = verify_nanopubs.run(d_why)
    c_why = vcheck(v_why, "V08")
    rec.expect("D29", "多句引文缺 why_not_shorter → V08 抓到（可选键不等于免检）", "defect",
               bool(c_why.get("ok")) is False
               and (c_why.get("metric") or {}).get("multi_sentence_without_reason", 0) >= 1,
               f"V08={c_why.get('ok')} metric={c_why.get('metric')}")

    # F：result 顶层 takeover = handoff.takeover；合同点名 takeover 时映射这个对象
    case5 = {"case_id": CASE_ID, "task": "takeover contract",
             "output_contract": {"fields": ["nanopublications", "handoff", "takeover"]}}
    case5_path = os.path.join(base, "case5.json")
    N.dump_json(case5_path, case5)
    out_case5 = os.path.join(base, "out_case5")
    rc_c5, _ = run_quiet(assemble_result.main,
                         ["--work", work, "--out", out_case5,
                          "--case", case5_path, "--generated-at", GEN_AT])
    res5 = N.load_json(os.path.join(out_case5, "result.json")) or {}
    cm5 = res5.get("contract_mapping") or {}
    rec.expect("P17", "result 顶层 takeover = handoff.takeover，合同按名映射", "positive",
               rc_c5 == 0 and isinstance(res5.get("takeover"), dict)
               and res5["takeover"] == (res5.get("handoff") or {}).get("takeover")
               and cm5.get("takeover", {}).get("satisfied") is True
               and cm5.get("handoff", {}).get("satisfied") is True,
               f"rc={rc_c5} keys={list(cm5)} takeover_keys="
               f"{sorted((res5.get('takeover') or {}))}")

    # G：完全不可读时不建议"按章节写笔记"
    acts_dead = parse_paper.build_next_actions(
        {"kernel_failed", "kernel_exception"}, ["intro", "method", "result", "conclusion"], False)
    acts_live = parse_paper.build_next_actions(
        {"kernel_failed"}, ["intro", "method", "result", "conclusion"], True)
    acts_enc = parse_paper.build_next_actions({"encrypted_pdf"}, [], False)
    rec.expect("P18", "完全不可读：给检查/换材料动作，不建议按章节写笔记", "positive",
               acts_dead and not any("写笔记" in a and "不要" not in a for a in acts_dead)
               and any("加密/损坏" in a or "文字版" in a for a in acts_dead)
               and any("按实际解析出的章节写笔记" in a for a in acts_live)
               and not any("按实际解析出的章节写笔记" in a for a in acts_dead)
               and any("加密" in a for a in acts_enc)
               and not any("写笔记" in a and "不要" not in a for a in acts_enc),
               f"dead={acts_dead} live={acts_live} enc={acts_enc}")

    # D：作者识别（一人一块 / 多人逗号块，带 *†、连字符、撇号、Unicode；机构/邮箱/长句排除）
    auth_blocks = [
        {"type": "title", "text": "Deep Learning for Synthetic Wafer Defects"},
        {"type": "body", "text": "Jiayi Zhang*, Yifan Hu†"},
        {"type": "body", "text": "Kai Chen"},
        {"type": "body", "text": "Jörg Müller"},
        {"type": "body", "text": "Anne-Marie O'Neill"},
        {"type": "body", "text": "Google Research"},
        {"type": "body", "text": "zhang@example.edu"},
        {"type": "body", "text": "Department of Computer Science, University of Somewhere"},
        {"type": "body", "text": "In this paper we propose a new encoder for wafer maps"},
        {"type": "heading", "text": "Abstract"},
        {"type": "body", "text": "Not An Author Inside Abstract Block"},
    ]
    got_auth = parse_paper.detect_authors(auth_blocks, auth_blocks[0])
    rec.expect("P19", "作者识别：逐人块/逗号块、*†/连字符/撇号/Unicode，排除机构与邮箱",
               "positive",
               got_auth == ["Jiayi Zhang", "Yifan Hu", "Kai Chen", "Jörg Müller",
                            "Anne-Marie O'Neill"]
               and parse_paper.looks_like_person_name("Google Research") is False
               and parse_paper.looks_like_person_name("zhang@example.edu") is False
               and parse_paper.detect_authors([{"type": "body", "text": "Kai Chen"}], None) == [],
               f"authors={got_auth}")

    # C：PDF 原始文本前两页作元数据检索域（旋转边栏丢失时的兜底）
    fulltext = ("431st International Conference on Synthetic Learning. "
                "arXiv:1706.03762v7  doi:10.1234/synthetic.2024.001 "
                "https://example.org/synthetic-paper")
    meta_hit = parse_paper.detect_meta([], [], [], "paper.pdf", pdf_meta={},
                                       pdf_fulltext=fulltext)
    pdf_path = os.path.join(base, "_meta", "head.pdf")
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    pdf_text = ""
    make_pdf = ""
    try:
        try:
            import pymupdf as _fitz
        except Exception:
            import fitz as _fitz
        _doc = _fitz.open()
        _pg = _doc.new_page()
        _pg.insert_text((72, 72), "arXiv:2401.01234v3 doi:10.1234/head.pdf.2024")
        _doc.save(pdf_path)
        _doc.close()
        pdf_text = parse_paper.pdf_head_text(pdf_path)
        make_pdf = "built"
    except Exception as exc:  # pymupdf 不可用：只核检索域逻辑
        make_pdf = f"skipped({exc!r})"[:80]
    rec.expect("P20", "PDF 原始文本兜底：arXiv/DOI/URL 来源标记为 pdf-fulltext-first-2-pages",
               "positive",
               meta_hit.get("arxiv") == "1706.03762"
               and str(meta_hit.get("arxiv_version")) == "7"
               and meta_hit.get("arxiv_source") == "pdf-fulltext-first-2-pages"
               and meta_hit.get("doi_source") == "pdf-fulltext-first-2-pages"
               and meta_hit.get("url") == "https://example.org/synthetic-paper"
               and meta_hit.get("url_source") == "pdf-fulltext-first-2-pages"
               and (make_pdf == "built" and "2401.01234" in pdf_text),
               f"meta_arxiv={meta_hit.get('arxiv')} v={meta_hit.get('arxiv_version')} "
               f"src={meta_hit.get('arxiv_source')} pdf={make_pdf} "
               f"pdf_text_hit={'2401.01234' in pdf_text}")

    # C：VENUE 只认明确写法，不把 "in this paper / in accuracy" 当 venue
    noisy_paras = [{"page": 1, "text": "In this paper we improve accuracy; our gain in accuracy "
                                      "is large and in this study we show it."}]
    meta_nov = parse_paper.detect_meta([], noisy_paras, [], "x.pdf")
    real_paras = [{"page": 1, "text": "Proceedings of the 31st Conference on Synthetic Learning, "
                                     "Long Beach, CA, USA."}]
    meta_ven = parse_paper.detect_meta([], real_paras, [], "x.pdf")
    rec.expect("P21", "venue：不把 in this paper/in accuracy 当会议名，明确 Proceedings 才认",
               "positive",
               meta_nov.get("venue") is None
               and bool(meta_ven.get("venue"))
               and "Proceedings of" in str(meta_ven.get("venue")),
               f"noise_venue={meta_nov.get('venue')!r} real_venue={meta_ven.get('venue')!r}")

    # D2：作者标记（U+2217 ∗ / † / ‡ / § / ¶ / 上标数字）不能挡住真名；机构/邮箱仍不认
    ok_marks = [
        "Noam Shazeer\u2217",            # U+2217 MATHEMATICAL ASTERISK（真实 Attention 作者块）
        "Ashish Vaswani\u2020",          # U+2020 DAGGER
        "Jakob Uszkoreit\u2021",         # U+2021 DOUBLE DAGGER
        "Niki Parmar\u00a7",             # §
        "Llion Jones\u00b6",             # ¶
        "Aidan N. Gomez\u2217\u2020",
        "Kai Chen\u00b9",                # 上标 1
        "Jiayi Zhang\u00b2",             # 上标 2
        "\u2217Ashish Vaswani",          # 标记在名前
        "Kai Chen 1",                    # 数字上标被抽取成普通数字
    ]
    bad_marks = [
        "Google Brain", "Google Research", "University of Toronto",
        "Department of Computer Science",
        "zhang@example.edu", "Illia Polosukhin illia@x.com",
        "\u2217", "\u2020\u2020", "A\u2217",
    ]
    accepted_bad = [t for t in bad_marks if parse_paper.looks_like_person_name(t)]
    grid_blocks = [
        {"type": "title", "text": "A Synthetic Paper About Marker Glyphs"},
        {"type": "body", "text": "Wei Zhang\u2217"},
        {"type": "body", "text": "Mei Lin\u2217"},
        {"type": "body", "text": "Google Brain"},
        {"type": "body", "text": "Google Research mei@example.com"},
        {"type": "body", "text": "mei@example.com"},
        {"type": "body", "text": "Hao Chen\u2217\u2020"},
        {"type": "body", "text": "Google Brain hao@example.com"},
        {"type": "heading", "text": "Abstract"},
        {"type": "body", "text": "Wrong Person Inside Abstract"},
    ]
    grid_auth = parse_paper.detect_authors(grid_blocks, grid_blocks[0])
    rec.expect("P22",
               "作者标记：U+2217 ∗/†/‡/§/¶/上标数字不挡真名；机构/邮箱仍不认",
               "positive",
               all(parse_paper.looks_like_person_name(t) for t in ok_marks)
               and not accepted_bad
               and parse_paper.strip_author_marks(
                   "Noam Shazeer\u2217\u2020") == "Noam Shazeer"
               and grid_auth == ["Wei Zhang", "Mei Lin", "Hao Chen"],
               f"accepted_bad={accepted_bad} grid={grid_auth}")

    # G2：paper 不可读 + 没有 nanopubs → 第一条动作必须是查材料（加密/损坏/文字层），
    # 不能建议"撰写 nanopubs"或"按章节记笔记"。
    dead_dir = os.path.join(base, "_defects", "unreadable_no_nps")
    shutil.rmtree(dead_dir, ignore_errors=True)
    os.makedirs(dead_dir, exist_ok=True)
    paper_dead = copy.deepcopy(paper)
    paper_dead.update(status="failed",
                      status_reason="encrypted_or_corrupted: cannot read text",
                      paragraphs=[], sections=[], next_actions=[])
    N.dump_json(os.path.join(dead_dir, "paper.json"), paper_dead)
    out_dead = os.path.join(base, "out_unreadable_no_nps")
    rc_dead, _ = run_quiet(assemble_result.main,
                           ["--work", dead_dir, "--out", out_dead,
                            "--case", case_path, "--generated-at", GEN_AT])
    res_dead = N.load_json(os.path.join(out_dead, "result.json")) or {}
    hand_dead = res_dead.get("handoff") or {}
    acts_dead2 = [str(a.get("action") or "") for a in (res_dead.get("next_actions") or [])]
    first_dead = acts_dead2[0] if acts_dead2 else ""
    hand_blob = json.dumps(hand_dead, ensure_ascii=False)
    rec.expect("P23",
               "材料不可读 + 无 nanopubs：第一条动作查加密/损坏/文字层，不给撰写建议",
               "positive",
               rc_dead == 2 and res_dead.get("status") == "failed"
               and "encrypted_or_corrupted" in str(res_dead.get("status_reason") or "")
               and bool(first_dead)
               and any(k in first_dead for k in ("PDF", "文字层", "加密", "损坏"))
               and not any("撰写 nanopubs" in a for a in acts_dead2)
               and not any("按章节写笔记" in a for a in acts_dead2)
               and "撰写 nanopubs" not in hand_blob
               and "按章节写笔记" not in hand_blob
               and hand_dead.get("next_suggestion") == first_dead
               and hand_dead.get("status") == "blocked",
               f"rc={rc_dead} first={first_dead!r} acts={acts_dead2} "
               f"reason={res_dead.get('status_reason')!r}")

    # ----------------------------------------------------------- defect tests
    def dtest(tid, name, cid, mutate, note=""):
        d = defect_work(base, base_nps, work, tid, mutate)
        v, st = verify_nanopubs.run(d)
        ok, chk = check_failed(v, cid)
        return rec.expect(tid, f"{name} → {cid} 抓到", "defect", ok,
                          (chk.get("detail") or note)[:400] + f" [verify_status={st}]")

    dtest("D01", "不存在锚点", "V05",
          lambda n: n["nanopublications"][0]["evidence"][0].update(anchor_id="p999"))
    dtest("D02", "页码错", "V06",
          lambda n: n["nanopublications"][0]["evidence"][0].update(page=7))
    dtest("D03", "quote 被改写", "V07",
          lambda n: n["nanopublications"][0]["evidence"][0].update(
              quote="SparseFormer beats the dense baseline in accuracy."))
    dtest("D04", "非连续拼接（跳过中间句）", "V07",
          lambda n: n["nanopublications"][1]["evidence"][0].update(
              quote="Accuracy increased by 12.4% compared with the dense baseline. "
                    "SparseFormer does not generalize to out-of-domain samples"))
    dtest("D05", "数字编造", "V10",
          lambda n: n["nanopublications"][1].update(
              assertion="Accuracy increased by 99.9% compared with the dense baseline."))
    dtest("D06", "subject 字面缺失", "V11",
          lambda n: n["nanopublications"][0]["subject"].update(text="XYZ model"))
    dtest("D07", "predicate 不在受控表", "V12",
          lambda n: n["nanopublications"][0].update(predicate="improves_thing"))
    dtest("D08", "并列多关系", "V13",
          lambda n: n["nanopublications"][0].update(
              assertion="SparseFormer outperforms the dense baseline and reduces latency."))
    dtest("D27", "并列多指标", "V13",
          lambda n: n["nanopublications"][3].update(
              assertion="The method reaches 94.2% accuracy and 0.71 macro-F1 on the test split."))
    dtest("D09", "否定丢失", "V14",
          lambda n: n["nanopublications"][4].update(polarity="affirm"))
    dtest("D10", "情态升级", "V15",
          lambda n: n["nanopublications"][5].update(modality="asserted"))
    dtest("D11", "条件丢失", "V16",
          lambda n: (n["nanopublications"][2].update(
              assertion="Latency decreased from 11.7 ms to 8.2 ms."),
              n["nanopublications"][2]["qualifiers"].update(conditions=[])))
    dtest("D12", "比较项丢失", "V17",
          lambda n: (n["nanopublications"][1].update(
              assertion="Accuracy increased by 12.4%."),
              n["nanopublications"][1]["qualifiers"].update(comparator="")))
    dtest("D13", "相关冒充因果", "V18",
          lambda n: n["nanopublications"][6].update(
              predicate="causes",
              assertion="Document length causes retrieval accuracy in the benchmark."))
    dtest("D14", "重复 id", "V04",
          lambda n: n["nanopublications"][1].update(id="NP001"))
    dtest("D15", "重复三元组未标 dup_of", "V19",
          lambda n: n["nanopublications"].append(
              dict(copy.deepcopy(n["nanopublications"][0]), id="NP009")))
    dtest("D16", "低置信无理由", "V20",
          lambda n: n["nanopublications"][0].update(
              confidence={"level": "low", "basis": "text_explicit", "reason": ""}))
    dtest("D17", "high 置信用图表题注依据", "V20",
          lambda n: n["nanopublications"][0].update(
              confidence={"level": "high", "basis": "figure_caption", "reason": ""}))
    dtest("D18", "DOI 非法", "V21",
          lambda n: n["source"].update(doi="not-a-doi"))
    dtest("D19", "arXiv 版本丢失", "V21",
          lambda n: n["source"].update(version=""))
    dtest("D20", "case_id 错", "V02",
          lambda n: n.update(case_id="WRONG-CASE"))
    dtest("D21", "success 但空断言", "V23",
          lambda n: n.update(nanopublications=[]))
    dtest("D22", "quote 过短", "V08",
          lambda n: n["nanopublications"][1]["evidence"][0].update(quote="12.4%"))
    # 方向反了：只应进 human_review，不阻塞
    d_dir = defect_work(base, base_nps, work, "D26_direction",
                        lambda n: (n["nanopublications"][0]["subject"].update(
                            text="the dense baseline"),
                            n["nanopublications"][0]["object"].update(
                                text="SparseFormer")))
    v_dir, st_dir = verify_nanopubs.run(d_dir)
    v12 = next((c for c in v_dir["checks"] if c["id"] == "V12"), {})
    hr = " ".join(h.get("item", "") for h in v_dir.get("human_review") or [])
    rec.expect("D26", "方向疑似反向 → 只进 human_review（不硬判）", "defect",
               st_dir != "fail" and v12.get("ok") is True
               and (v12.get("metric") or {}).get("direction_suspects") == 1
               and "方向" in hr,
               f"status={st_dir} v12_ok={v12.get('ok')} "
               f"metric={v12.get('metric')}")

    # --------------------------------------------------- honest failure + struct
    miss_np = os.path.join(base, "_defects", "missing_nanopubs")
    shutil.rmtree(miss_np, ignore_errors=True)
    os.makedirs(miss_np, exist_ok=True)
    for f in ("paper.json", "digest.md", "full.md", "anchors.csv",
              "candidates.jsonl", "candidates.md"):
        shutil.copyfile(os.path.join(work, f), os.path.join(miss_np, f))
    v_miss, st_miss = verify_nanopubs.run(miss_np)
    rec.expect("F01", "缺 nanopubs.json：核验失败并说明原因", "defect",
               st_miss == "fail" and check_failed(v_miss, "V01")[0],
               f"status={st_miss} detail={check_failed(v_miss, 'V01')[1].get('detail')}")

    out_fail = os.path.join(base, "out_fail_missing_np")
    rc_fail, _ = run_quiet(assemble_result.main,
                           ["--work", miss_np, "--out", out_fail,
                            "--case", case_path, "--generated-at", GEN_AT])
    res_fail = N.load_json(os.path.join(out_fail, "result.json")) or {}
    rec.expect("F02", "缺 nanopubs 时 assemble 诚实失败 + handoff blocked", "defect",
               rc_fail == 2 and res_fail.get("status") == "failed"
               and (res_fail.get("handoff") or {}).get("status") == "blocked"
               and os.path.isfile(os.path.join(out_fail, "paper.json"))
               and os.path.isfile(os.path.join(out_fail, "digest.md"))
               and os.path.isfile(os.path.join(out_fail, "full.md"))
               and os.path.isfile(os.path.join(out_fail, "artifacts_manifest.json")),
               f"rc={rc_fail} status={res_fail.get('status')} "
               f"handoff={(res_fail.get('handoff') or {}).get('status')}")

    # 有 nanopubs 但没有 verification.json → 不能算成功
    noverify = os.path.join(base, "_defects", "no_verification")
    os.makedirs(noverify, exist_ok=True)
    for f in ("paper.json", "candidates.jsonl"):
        shutil.copyfile(os.path.join(work, f), os.path.join(noverify, f))
    N.dump_json(os.path.join(noverify, "nanopubs.json"), base_nps)
    exp_nv = export_nanopubs.export(noverify, os.path.join(base, "out_noverify"),
                                    case_path, GEN_AT)
    out_nv = os.path.join(base, "out_noverify_assemble")
    rc_nv, _ = run_quiet(assemble_result.main,
                         ["--work", noverify, "--out", out_nv,
                          "--case", case_path, "--generated-at", GEN_AT])
    res_nv = N.load_json(os.path.join(out_nv, "result.json")) or {}
    rec.expect("F04", "缺 verification.json：导出仍可排错但不得 success", "defect",
               exp_nv.get("status") == "failed" and rc_nv == 2
               and res_nv.get("status") == "failed"
               and "verification" in str(res_nv.get("status_reason"))
               and os.path.getsize(os.path.join(out_nv, "nanopublications.jsonl")) > 0,
               f"export={exp_nv.get('status')} rc={rc_nv} "
               f"status={res_nv.get('status')} reason={res_nv.get('status_reason')}")

    empty_in = os.path.join(base, "empty_in")
    empty_work = os.path.join(base, "empty_work")
    os.makedirs(empty_in, exist_ok=True)
    os.makedirs(empty_work, exist_ok=True)
    rc_p2, _ = run_quiet(parse_paper.main, ["--input", empty_in, "--out", empty_work])
    rc_c2, _ = run_quiet(make_candidates.main, ["--work", empty_work])
    p2 = N.load_json(os.path.join(empty_work, "paper.json")) or {}
    rec.expect("F03", "无材料：parse / candidates 诚实失败（不编正文）", "defect",
               rc_p2 == 2 and p2.get("status") == "failed"
               and rc_c2 == 2 and os.path.getsize(os.path.join(empty_work,
                                                               "candidates.jsonl")) == 0,
               f"parse_rc={rc_p2} cand_rc={rc_c2} paper_status={p2.get('status')}")

    # TriG 结构核验必须能抓坏图（删掉 hasAssertion）
    bad_trig = "\n".join(line for line in trig.splitlines()
                         if "np:hasAssertion" not in line)
    bad_report = N.check_trig(bad_trig)
    t03 = next((c for c in bad_report["checks"] if c["id"] == "T03"), {})
    rec.expect("D23", "TriG 缺 hasAssertion → T03 抓到", "defect",
               bad_report.get("ok") is False and t03.get("ok") is False,
               f"ok={bad_report.get('ok')} T03={t03.get('ok')}")

    n1 = N.np_iri(CASE_ID, "NP001")
    dup_trig = trig.replace(
        f"  <{n1}> a np:Nanopublication ;",
        f"  <{n1}> a np:Nanopublication .\n  <{n1}> a np:Nanopublication ;")
    dup_report = N.check_trig(dup_trig)
    t02 = next((c for c in dup_report["checks"] if c["id"] == "T02"), {})
    rec.expect("D24", "TriG 重复 rdf:type → T02 抓到", "defect",
               dup_report.get("ok") is False and t02.get("ok") is False,
               f"ok={dup_report.get('ok')} T02={t02.get('ok')}")

    # JSONL 损坏 → V24
    d_jsonl = defect_work(base, base_nps, work, "bad_jsonl", lambda n: None)
    with open(os.path.join(d_jsonl, "nanopublications.jsonl"), "w",
              encoding="utf-8") as fh:
        fh.write('{"id": "NP001"}\n{not valid json\n')
    v_jsonl, _ = verify_nanopubs.run(d_jsonl)
    rec.expect("D25", "nanopublications.jsonl 损坏 → V24 抓到", "defect",
               check_failed(v_jsonl, "V24")[0],
               check_failed(v_jsonl, "V24")[1].get("detail"))

    # ---------------------------------------------------------------- summary
    total = len(rec.rows)
    passed = sum(1 for r in rec.rows if r["ok"])
    defects = sum(1 for r in rec.rows if r["kind"] == "defect")
    positives = sum(1 for r in rec.rows if r["kind"] == "positive")
    report = {
        "schema": "nanopublication/selftest/v1",
        "generated_at": N.now_iso(),
        "case_id": CASE_ID,
        "python": sys.version.split()[0],
        "script_dir": os.path.dirname(os.path.abspath(__file__)),
        "seconds": round(time.time() - t0, 2),
        "counts": {"total": total, "passed": passed, "failed": total - passed,
                   "defect_tests": defects, "positive_tests": positives},
        "pipeline": {"parse_rc": rc_parse, "candidates_rc": rc_cand,
                     "verify_status": v_status, "export_status": exp.get("status"),
                     "assemble_rc": rc_asm, "trig_ok": (exp.get("trig") or {}).get("ok")},
        "results": rec.rows,
        "notes": [
            "合成论文仅用于自测，不是正式案例结果。",
            "正向样例必须 pass；每个缺陷用例只断言目标检查项失败。",
            "confidence overall 是机械比率，不是真值概率。",
            "TriG 是本地草稿：未注册 identifier、未计算 trusty URI。",
        ],
    }
    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    N.dump_json(os.path.join(out, "selftest_report.json"), report)
    print(json.dumps({"status": "pass" if passed == total else "fail",
                      "total": total, "passed": passed, "failed": total - passed,
                      "defect_tests": defects,
                      "pipeline": report["pipeline"]}, ensure_ascii=False))
    for r in rec.rows:
        if not r["ok"]:
            sys.stderr.write(f"FAIL {r['id']} {r['name']}: {r['detail']}\n")
    return 0 if passed == total else 1


def format_ok(cid):
    return bool(cid) and len(str(cid)) == 8 and str(cid).startswith("CAND") \
        and str(cid)[4:].isdigit()


def paper_para(paper, pid):
    for p in paper.get("paragraphs") or []:
        if p["pid"] == pid:
            return p
    return None


if __name__ == "__main__":
    sys.exit(main())
