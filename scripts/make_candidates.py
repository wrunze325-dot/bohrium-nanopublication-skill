#!/usr/bin/env python3
"""make_candidates.py — 把 paper.json 的段落切成「可按锚点回链」的候选句。

产出（都在 --work，默认 /app/work）：
  candidates.jsonl  一行一条候选句，字段固定，便于 Agent 逐条挑选
  candidates.md     人读候选表；优先排列 abstract / result / conclusion / method / caption

边界（重要）：
  * 这里只做机械切分与排序，**不做断言拆解**。candidate 是「可引用的原文句」，
    不是模型已经判定过的主谓宾；是否成为 nanopublication 由 Agent 决定。
  * 句子用连续 span 切分，拼起来等于原段落（不丢字、不重排）；跨页段落保留
    page 与 page_end，句级页码继承段落页码并在 md 中显式说明。
  * 没有正文时不编造：写空 candidates.jsonl + 写明原因的 candidates.md，退出码 2。

用法：
  python3 make_candidates.py --work /app/work [--paper PATH] [--max-per-para N]
"""
from __future__ import annotations

import argparse
import os
import sys

import nanopub_lib as N

CAND_SCHEMA = N.SCHEMA_CANDIDATES
PRIORITY_ROLES = ["abstract", "result", "conclusion", "method", "caption"]
ROLE_LABEL = {
    "abstract": "摘要", "result": "结果", "conclusion": "结论", "method": "方法",
    "intro": "引言", "discussion": "讨论", "limitation": "局限", "related": "相关工作",
    "references": "参考文献", "acknowledge": "致谢", "appendix": "附录", "other": "其他",
}


def log(msg):
    sys.stderr.write(f"[candidates] {msg}\n")


def build(paper, max_per_para=0):
    """返回 (candidates, stats)。不丢段落：每段至少覆盖其全部 span。"""
    idx = N.anchor_index(paper)
    cands = []
    stats = {"paragraphs": 0, "paragraphs_without_sentence": 0,
             "sentences": 0, "chars_in": 0, "chars_out": 0,
             "cross_page_paragraphs": 0, "by_kind": {}, "by_role": {}}
    sha = str((paper.get("source") or {}).get("sha256") or "")
    n = 0
    for p in paper.get("paragraphs") or []:
        kind = p.get("kind") or "body"
        text = p.get("text") or ""
        if not text.strip():
            continue
        stats["paragraphs"] += 1
        stats["chars_in"] += len(text)
        stats["by_kind"][kind] = stats["by_kind"].get(kind, 0) + 1
        role = N.effective_role(paper, p.get("sid")) if p.get("sid") else "other"
        stats["by_role"][role] = stats["by_role"].get(role, 0) + 1
        if p.get("page") != p.get("page_end"):
            stats["cross_page_paragraphs"] += 1
        spans = N.split_sentences(text)
        if not spans:
            stats["paragraphs_without_sentence"] += 1
            continue
        if max_per_para and len(spans) > max_per_para:
            spans = spans[:max_per_para]
        stats["chars_out"] += (spans[-1]["end"] - spans[0]["start"]) if spans else 0
        for si, sp in enumerate(spans):
            n += 1
            cid = f"CAND{n:04d}"
            cands.append({
                "schema": "nanopublication/candidate/v1",
                "candidate_id": cid,
                "anchor_id": p.get("pid"),
                "sentence_index": si,
                "sentence_count": len(spans),
                "text": sp["text"],
                "char_len": len(sp["text"]),
                "page": p.get("page") or 1,
                "page_end": p.get("page_end") or p.get("page") or 1,
                "sid": p.get("sid"),
                "role": role,
                "kind": kind,
                "char_start": sp["start"],
                "char_end": sp["end"],
                "source_sha256": sha,
                "numeric_tokens_mechanical": N.numbers_in(sp["text"]),
            })
            stats["chars_out"] += len(sp["text"])
    stats["sentences"] = len(cands)
    return cands, stats


def render_md(cands, stats, paper, failed_reason=""):
    meta = (paper or {}).get("meta") or {}
    src = (paper or {}).get("source") or {}
    L = ["# 候选句表（机械切分，非模型拆解）", ""]
    L.append(f"- 论文：**{meta.get('title') or '?'}**")
    L.append(f"- 来源：{os.path.basename(src.get('path') or '?')} · "
             f"{src.get('pages')} 页 · backend `{src.get('backend')}`")
    L.append(f"- sha256：`{src.get('sha256')}`")
    L.append(f"- DOI：`{meta.get('doi')}` · arXiv：`{meta.get('arxiv')}`"
             f"{(' v' + str(meta.get('arxiv_version'))) if meta.get('arxiv_version') else ''} · "
             f"URL：`{meta.get('url')}` · 年份：{meta.get('year')}"
             f"{(' (版权年)' if meta.get('year_source') == 'copyright' else '')}")
    L.append("")
    if failed_reason:
        L += ["> **候选生成失败**：" + failed_reason, "", "未生成任何候选；不要据此编造断言。", ""]
        return "\n".join(L)
    L.append(f"- 段落 {stats['paragraphs']} · 候选句 {stats['sentences']} · "
             f"跨页段落 {stats['cross_page_paragraphs']} · "
             f"原文字符 {stats['chars_in']} → 候选字符 {stats['chars_out']}")
    L.append("")
    L.append("**这张表只帮你定位原文句子，不代表断言结构已经拆好。** "
             "`candidate_id` 与 `anchor_id` 是引用凭据；subject / predicate / object / "
             "qualifiers 必须由 Agent 依据引文自己判断，并在 `nanopubs.json` 里逐项写清。")
    L.append("")
    L.append("句级页码继承段落页码（PDF 版面内核按段落给 page/page_end）；"
             "跨页段落的候选同时带 `page_end`，引用时以 evidence.page 为准。")
    L.append("")

    order = {r: i for i, r in enumerate(PRIORITY_ROLES)}
    groups = {}
    for c in cands:
        if c.get("kind") == "caption":
            key = "caption"
        elif c["role"] in order:
            key = c["role"]
        else:
            key = "other:" + (c.get("sid") or "unsectioned")
        groups.setdefault(key, []).append(c)
    ordered_keys = sorted(
        groups.keys(),
        key=lambda k: (order.get(k, len(PRIORITY_ROLES) + 1), k))
    L.append("## 优先阅读顺序")
    L.append("")
    L.append(" / ".join(f"{ROLE_LABEL.get(k, k)}（{len(groups[k])}）"
                        for k in ordered_keys if k in order) or "（无优先角色）")
    L.append("")
    for key in ordered_keys:
        items = groups[key]
        if key == "caption":
            title = "图表题注 · caption"
        elif key in order:
            title = f"{ROLE_LABEL.get(key, key)} · {key}"
        else:
            title = f"其他章节 · {key.split(':', 1)[-1] or 'unknown'}"
        L.append(f"### {title}（{len(items)} 句）")
        L.append("")
        L.append("| candidate | anchor | page | kind | chars | 原文（可引用） |")
        L.append("|-|-|-|-|-|-|")
        for c in items:
            pg = str(c["page"]) if c["page"] == c["page_end"] else f"{c['page']}-{c['page_end']}"
            text = c["text"].replace("|", "\\|").replace("\n", " ")
            if len(text) > 600:
                text = text[:600] + "…（完整句见 candidates.jsonl）"
            L.append(f"| `{c['candidate_id']}` | `{c['anchor_id']}` | {pg} | {c['kind']} | "
                     f"{c['char_len']} | {text} |")
        L.append("")
    L.append("## 怎么用")
    L.append("")
    L.append("1. 先读 abstract / result / conclusion，再按方法、图表题注补齐；每条断言至少 1 个 evidence。")
    L.append("2. `anchor_id` 必须是本表出现过的 `pNNN`（或 paper.json 的 f/t/e 锚点），"
             "`evidence.page` 必须与括号内页码一致。")
    L.append("3. `quote` 必须是**该锚点内连续原文**，≥12 字符，不改写、不跨锚点拼接。")
    L.append("4. 写完后运行 `verify_nanopubs.py --work <work>`；blocking 未过不要当成成功。")
    return "\n".join(L)


def main(argv=None):
    N.ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="按段落生成可引用的候选句（不拆解断言）")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--paper", default="")
    ap.add_argument("--max-per-para", type=int, default=0,
                    help="每段最多取前 N 句（0=全部；截断会写入 summary）")
    args = ap.parse_args(argv)

    os.makedirs(args.work, exist_ok=True)
    paper_path = args.paper or os.path.join(args.work, "paper.json")
    paper = N.load_json(paper_path)
    jl = os.path.join(args.work, "candidates.jsonl")
    md = os.path.join(args.work, "candidates.md")

    reason = ""
    if not isinstance(paper, dict):
        reason = f"没有可读的 paper.json（{paper_path}）。先运行 parse_paper.py。"
    elif (paper.get("status") or "") != "ok":
        reason = ("paper.json 的 status 不是 ok："
                  + str(paper.get("status_reason") or "解析未产出可用正文"))
    elif not paper.get("paragraphs"):
        reason = "paper.json 里没有任何段落单元（可能是扫描件无文字层/加密/损坏）。"

    if reason:
        N.dump_jsonl(jl, [])
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(render_md([], {}, paper if isinstance(paper, dict) else {}, reason))
        log("failed: " + reason)
        print(f'{{"status": "failed", "reason": {reason!r}, "candidates": 0}}')
        return 2

    cands, stats = build(paper, args.max_per_para)
    if not cands:
        reason = "段落存在但没有切出任何句子（文本可能只有空白/符号）。"
        N.dump_jsonl(jl, [])
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(render_md([], stats, paper, reason))
        log("failed: " + reason)
        print(f'{{"status": "failed", "reason": {reason!r}, "candidates": 0}}')
        return 2
    N.dump_jsonl(jl, cands)
    with open(md, "w", encoding="utf-8") as fh:
        fh.write(render_md(cands, stats, paper))
    summary = {"status": "ok", "candidates": len(cands),
               "paragraphs": stats["paragraphs"],
               "cross_page_paragraphs": stats["cross_page_paragraphs"],
               "truncated_per_para": bool(args.max_per_para),
               "jsonl": os.path.abspath(jl), "md": os.path.abspath(md)}
    log(f"wrote {len(cands)} candidates from {stats['paragraphs']} paragraphs")
    print(__import__("json").dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
