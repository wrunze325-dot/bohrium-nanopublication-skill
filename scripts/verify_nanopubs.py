#!/usr/bin/env python3
"""verify_nanopubs.py — 对 Agent 写的 nanopubs.json 做机械核验。

只判定「机器可判定」的东西：锚点/页码是否真实、quote 是否是单锚点内的连续原文、
数字是否有出处、受控 predicate 是否合法、否定/情态/条件/比较/因果是否被原文支持、
重复与置信度是否自洽、DOI/arXiv/版本是否与解析结果一致、status 是否诚实。
需要人判断的（方向是否真的 subject→object、中文改写是否等价、断言是否真的单一事实）
写进 human_review，不冒充机器结论。

产出（写到 --work）：
  verification.json  机器用：checks / metrics / blocking_failures / human_review ...
  verify_report.md   人读版（逐项 + 失败明细 + 修改建议 + 人工确认清单）

退出码：0=pass（无 blocking/major）  1=partial（仅有 major）  2=fail（有 blocking）

用法：
  python3 verify_nanopubs.py --work /app/work
  python3 verify_nanopubs.py --work /app/work --json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys

import nanopub_lib as N

SEVERITY = {
    "V01": "blocking", "V02": "blocking", "V03": "blocking", "V04": "blocking",
    "V05": "blocking", "V06": "blocking", "V07": "blocking", "V08": "major",
    "V09": "major", "V10": "major", "V11": "major", "V12": "blocking",
    "V13": "major", "V14": "major", "V15": "major", "V16": "major",
    "V17": "major", "V18": "blocking", "V19": "blocking", "V20": "major",
    "V21": "major", "V22": "major", "V23": "blocking", "V24": "blocking",
}
NAMES = {
    "V01": "nanopubs.json 可解析且字段齐备",
    "V02": "case_id 与输入一致",
    "V03": "来源指纹（source_id / sha256）一致",
    "V04": "id 唯一且格式合法",
    "V05": "锚点真实存在（含 candidate 落地）",
    "V06": "页码与锚点一致",
    "V07": "quote 是单锚点内连续原文（禁止拼接）",
    "V08": "quote 长度与 why_not_shorter",
    "V09": "多 evidence 是独立片段",
    "V10": "数字可在原文找到（不编造）",
    "V11": "subject / predicate_surface / object 可在引文或锚点中找到",
    "V12": "predicate 在受控词表内",
    "V13": "单条只表达一个关系、一个指标",
    "V14": "否定未被丢失",
    "V15": "情态未被升级",
    "V16": "条件限定未被丢失",
    "V17": "比较项未被丢失",
    "V18": "相关不冒充因果",
    "V19": "精确重复三元组须 dup_of",
    "V20": "置信度依据合法",
    "V21": "DOI / arXiv / 版本与解析结果一致",
    "V22": "conflicts 声明自洽",
    "V23": "status 诚实（success 不得空断言）",
    "V24": "可稳定序列化、可解析",
}
DESC = {
    "V01": "必要字段/类型；claim_type/polarity/modality/status 取值合法",
    "V02": "nanopubs.case_id == paper.case.case_id（或 paper.case_id）",
    "V03": "每条 provenance.source_id/sha256 == source；source.sha256 与 paper 一致",
    "V04": "id 形如 NP001 且全局唯一",
    "V05": "evidence.anchor_id 必须在 paper.json 中；candidate/anchor 对应关系正确",
    "V06": "evidence.page 落在锚点 page..page_end 内",
    "V07": "quote 只在指定单个锚点内命中；匹配到别的锚点/多锚点拼接都算失败",
    "V08": "≥12 字符；>400 字符或跨多句需写 why_not_shorter",
    "V09": "同一 NP 的多条 evidence 不得互相包含/高度重叠",
    "V10": "断言里的数值必须出现在引文中（或至少全文）；编号 NP001 不算数字",
    "V11": "英文硬判（exact/loose/词干前缀）；中文改写转 human_review",
    "V12": "predicate ∈ 18 个受控关系；方向 subject→object 由人复核",
    "V13": "断言里命中 ≥2 种关系或 ≥2 个指标+连词即视为并列",
    "V14": "原文/断言有否定线索时 polarity 必须相应；affirm 不得吃掉 not/不显著",
    "V15": "原文用 may/might/suggest/可能 时不得写成 asserted",
    "V16": "原文有 under/when/if/条件 时断言或 qualifiers 必须保留",
    "V17": "原文有 than/compared with 时断言或 qualifiers.comparator 必须保留",
    "V18": "causes 必须有因果措辞；只有 associated/correlated 时不得写 causes",
    "V19": "(subject,predicate,object,polarity,modality,qualifiers) 精确重复必须 dup_of",
    "V20": "high 只允许 text_explicit + direct；图表/跨段最多 medium；low 必填 reason",
    "V21": "DOI 语法 + 可在原文/metadata 找到；arXiv vN 不得丢；不联网声称已解析",
    "V22": "conflict_group/claim_ids 必须存在；conflicted 状态要与 conflicts 对应",
    "V23": "success 必须至少有 1 条非空断言；partial/failed 必须写 status_reason",
    "V24": "无 NaN/Infinity、无非字符串键；若已有 nanopublications.jsonl 须可逐行解析",
}

# 只用于「并列多关系」的强触发词（避免 is/uses 这类泛词误报）
REL_TRIGGERS = {
    "outperforms": [r"\boutperform(?:s|ed|ing)?\b", r"\bsurpass(?:es|ed)\b", r"\bbetter than\b"],
    "underperforms": [r"\bunderperform(?:s|ed)?\b", r"\bworse than\b", r"\binferior to\b"],
    "causes": [r"\bcaus(?:e|es|ed|ing)\b", r"\blead(?:s|ing)? to\b", r"\bled to\b",
               r"\bresult(?:s|ed|ing)? in\b", r"\binduc(?:e|es|ed)\b", r"\bdriv(?:e|es|en)\b"],
    "increases": [r"\bincreas(?:e|es|ed|ing)\b", r"\brais(?:e|es|ed)\b", r"\bimprov(?:e|es|ed)\b"],
    "decreases": [r"\bdecreas(?:e|es|ed|ing)\b", r"\breduc(?:e|es|ed)\b", r"\blower(?:s|ed)?\b"],
    "associated_with": [r"\bassociated with\b", r"\bassociation with\b", r"\brelated to\b",
                        r"\blinked to\b"],
    "correlates_with": [r"\bcorrelat(?:e|es|ed|ion) with\b"],
    "uses_method": [r"\buse[sd]? (?:a |an |the )?(?:method|approach|model|encoder|algorithm|framework)\b",
                    r"\bemploy(?:s|ed|ing)?\b", r"\badopt(?:s|ed)?\b"],
    "uses_material": [r"\buse[sd]? (?:a |an |the )?material\b", r"\bmade of\b"],
    "evaluated_on": [r"\bevaluated on\b", r"\btested on\b", r"\bbenchmarked on\b"],
    "has_limitation": [r"\bdoes not generaliz(?:e|es|ed)\b", r"\bfails? to\b",
                       r"\blimited to\b", r"\blimitation\b"],
    "defines": [r"\bdefined as\b", r"\brefers to\b"],
    "supports": [r"\bsupport(?:s|ed)?\b"],
    "contradicts": [r"\bcontradict(?:s|ed)?\b", r"\bconflicts with\b"],
}


def log(msg):
    sys.stderr.write(f"[verify] {msg}\n")


class Check:
    def __init__(self, cid):
        self.cid = cid
        self.name = NAMES.get(cid, cid)
        self.severity = SEVERITY.get(cid, "major")
        self.desc = DESC.get(cid, "")
        self.ok = True
        self.detail = ""
        self.failed = []
        self.metric = None
        self.skipped = False

    def fail(self, msg, items=None):
        self.ok = False
        if items:
            self.failed.extend(str(x) for x in items[:25])
        self.detail = (self.detail + "; " if self.detail else "") + msg

    def note(self, msg):
        self.detail = (self.detail + "; " if self.detail else "") + msg

    def skip(self, why):
        self.skipped = True
        self.detail = why

    def as_dict(self):
        return {"id": self.cid, "name": self.name, "severity": self.severity,
                "ok": self.ok, "skipped": self.skipped, "detail": self.detail,
                "failed": self.failed, "metric": self.metric, "desc": self.desc}


# ------------------------------------------------------------------ helpers
def qual_values(q):
    out = []
    if not isinstance(q, dict):
        return out
    for _k, v in q.items():
        if isinstance(v, str):
            if v.strip():
                out.append(v)
        elif isinstance(v, list):
            out.extend(str(x) for x in v if str(x).strip())
        elif isinstance(v, (int, float)):
            out.append(str(v))
    return out


def canonical_qualifiers(q):
    if not isinstance(q, dict):
        return "{}"
    clean = {}
    for k, v in q.items():
        if isinstance(v, list):
            clean[k] = [str(x) for x in v if str(x).strip()]
        elif isinstance(v, str):
            clean[k] = N.norm_ws(v)
        elif v is not None:
            clean[k] = v
    return json.dumps(clean, ensure_ascii=False, sort_keys=True)


def np_quotes(np):
    return [str(e.get("quote") or "") for e in np.get("evidence") or []
            if isinstance(e, dict)]


def np_quote_text(np):
    return " ".join(q for q in np_quotes(np) if q)


def np_surfaces(np):
    """(label, value) 三元组：subject / predicate_surface / object。"""
    out = []
    subj = np.get("subject") or {}
    obj = np.get("object") or {}
    if isinstance(subj, dict) and (subj.get("text") or "").strip():
        out.append(("subject", subj["text"]))
    if (np.get("predicate_surface") or "").strip():
        out.append(("predicate_surface", np["predicate_surface"]))
    if isinstance(obj, dict) and (obj.get("text") or "").strip():
        out.append(("object", obj["text"]))
    return out


def np_claim_text(np):
    parts = [str(np.get("assertion") or "")]
    for _label, v in np_surfaces(np):
        parts.append(v)
    parts.extend(qual_values(np.get("qualifiers")))
    return " ".join(parts)


def numbers_for_check(text):
    return N.numeric_tokens(N.strip_id_tokens(text or ""))


def is_english(s):
    return bool(s) and not N.is_mostly_chinese(s)


def find_quote_owner(quote, idx, declared):
    """quote 在哪些锚点里命中（用于识别「锚点错」与「拼接」）。"""
    owners = []
    for aid, rec in idx.items():
        if N.quote_match(quote, rec.get("text") or "") in ("exact", "loose"):
            owners.append(aid)
    return [a for a in owners if a != declared]


def concatenated(quotes, joiner=" "):
    return joiner.join(q for q in quotes if q)


# --------------------------------------------------------------------- checks
def run(work, nanopubs_path=None, paper_path=None):
    work = os.path.abspath(work)
    nanopubs_path = nanopubs_path or os.path.join(work, "nanopubs.json")
    paper_path = paper_path or os.path.join(work, "paper.json")
    paper = N.load_json(paper_path)
    nps = N.load_json(nanopubs_path)
    cands = N.load_jsonl(os.path.join(work, "candidates.jsonl"))
    cand_by_id = N.candidate_anchor_map(cands)
    generated = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    checks = []
    dyn_human = []

    # V01 --------------------------------------------------------------- structure
    v01 = Check("V01")
    required_top = ["schema", "case_id", "source", "coverage", "nanopublications",
                    "conflicts", "uncertainties", "status", "status_reason"]
    if not isinstance(nps, dict):
        v01.fail(f"nanopubs.json 缺失或不是 JSON 对象: {nanopubs_path}")
        checks.append(v01)
        return finish(paper, nps, checks, generated, work, nanopubs_path, dyn_human, cands)
    if nps.get("schema") != N.SCHEMA_INPUT:
        v01.fail(f"schema 必须是 {N.SCHEMA_INPUT!r}，实际={nps.get('schema')!r}（major）")
    for k in required_top:
        if k not in nps:
            v01.fail(f"缺少顶层字段 {k}")
    if not isinstance(nps.get("source"), dict):
        v01.fail("source 必须是对象")
    for k in ("source_id", "sha256"):
        if not str((nps.get("source") or {}).get(k) or "").strip():
            v01.fail(f"source.{k} 为空")
    if not isinstance(nps.get("coverage"), dict):
        v01.fail("coverage 必须是对象")
    if not isinstance(nps.get("conflicts"), list):
        v01.fail("conflicts 必须是数组")
    if not isinstance(nps.get("uncertainties"), list):
        v01.fail("uncertainties 必须是数组")
    if nps.get("status") not in N.RUN_STATUS:
        v01.fail(f"status 必须是 {sorted(N.RUN_STATUS)}，实际={nps.get('status')!r}")
    nplist = nps.get("nanopublications")
    if not isinstance(nplist, list):
        v01.fail("nanopublications 必须是数组")
        nplist = []
    if not nplist and nps.get("status") != "failed":
        v01.fail("nanopublications 为空（状态不是 failed 时必须至少 1 条）")
    np_required = ["id", "assertion", "claim_type", "source_candidate_id", "derived_from",
                   "subject", "predicate", "predicate_surface", "object", "qualifiers",
                   "polarity", "modality", "evidence", "provenance", "confidence",
                   "status", "conflict_group", "dup_of"]
    for np in nplist:
        if not isinstance(np, dict):
            v01.fail("nanopublications 元素必须是对象")
            continue
        npid = np.get("id") or "?"
        for k in np_required:
            if k not in np:
                v01.fail(f"{npid}: 缺少字段 {k}")
        if np.get("claim_type") not in N.CLAIM_TYPES:
            v01.fail(f"{npid}: claim_type 非法 {np.get('claim_type')!r}")
        if np.get("polarity") not in N.POLARITIES:
            v01.fail(f"{npid}: polarity 非法 {np.get('polarity')!r}")
        if np.get("modality") not in N.MODALITIES:
            v01.fail(f"{npid}: modality 非法 {np.get('modality')!r}")
        if np.get("status") not in N.NP_STATUS:
            v01.fail(f"{npid}: status 非法 {np.get('status')!r}")
        for k in ("subject", "object"):
            if not isinstance(np.get(k), dict):
                v01.fail(f"{npid}: {k} 必须是 {{text,id}} 对象")
        if not isinstance(np.get("qualifiers"), dict):
            v01.fail(f"{npid}: qualifiers 必须是对象")
        ev = np.get("evidence")
        if not isinstance(ev, list) or not ev:
            v01.fail(f"{npid}: evidence 必须是非空数组")
        else:
            for i, e in enumerate(ev):
                if not isinstance(e, dict):
                    v01.fail(f"{npid}: evidence[{i}] 必须是对象")
                    continue
                # fig_table_ref / why_not_shorter 可缺省：缺 fig_table_ref 视同 null，
                # 缺 why_not_shorter 视同空串（长引文/跨句仍由 V08 抓）
                for k in ("anchor_id", "page", "quote", "support", "covers"):
                    if k not in e:
                        v01.fail(f"{npid}: evidence[{i}] 缺少 {k}")
                if e.get("support") not in N.SUPPORTS:
                    v01.fail(f"{npid}: evidence[{i}].support 非法 {e.get('support')!r}")
                covers = e.get("covers")
                if not isinstance(covers, list) or not covers:
                    v01.fail(f"{npid}: evidence[{i}].covers 必须是非空数组")
                elif any(c not in N.COVER_ROLES for c in covers):
                    v01.note(f"{npid}: evidence[{i}].covers 含未登记角色 "
                             f"{[c for c in covers if c not in N.COVER_ROLES]}（不判失败）")
        if not isinstance(np.get("confidence"), dict):
            v01.fail(f"{npid}: confidence 必须是对象")
        else:
            if np["confidence"].get("level") not in N.CONF_LEVELS:
                v01.fail(f"{npid}: confidence.level 非法")
            if np["confidence"].get("basis") not in N.CONF_BASIS:
                v01.fail(f"{npid}: confidence.basis 非法")
    checks.append(v01)
    # 后续检查只处理对象型元素；非对象已在 V01 里报错
    nplist = [x for x in nplist if isinstance(x, dict)]

    idx = N.anchor_index(paper) if isinstance(paper, dict) else {}
    src = (nps.get("source") or {}) if isinstance(nps, dict) else {}

    # V02 --------------------------------------------------------------- case_id
    v02 = Check("V02")
    paper_case = {}
    if isinstance(paper, dict):
        paper_case = paper.get("case") or {}
    want = str(paper_case.get("case_id") or (paper or {}).get("case_id") or "").strip() \
        if isinstance(paper, dict) else ""
    got = str(nps.get("case_id") or "").strip()
    v02.metric = {"expected": want or None, "got": got or None}
    if not got:
        v02.fail("case_id 为空")
    elif want and got != want:
        v02.fail(f"case_id 不一致：nanopubs={got!r} paper={want!r}")
    elif not want and isinstance(paper, dict):
        v02.note("paper.json 没有 case_id（输入可能没有 case.json）；已按空值核对，需人确认")
    checks.append(v02)

    # V03 ----------------------------------------------------------- source hash
    v03 = Check("V03")
    paper_sha = str(((paper or {}).get("source") or {}).get("sha256") or "") \
        if isinstance(paper, dict) else ""
    bad = []
    if paper_sha and src.get("sha256") and src["sha256"] != paper_sha:
        bad.append(f"source.sha256={str(src.get('sha256'))[:12]}… != paper={paper_sha[:12]}…")
    for np in nplist:
        prov = np.get("provenance") or {}
        npid = np.get("id")
        if prov.get("source_id") != src.get("source_id"):
            bad.append(f"{npid}: provenance.source_id={prov.get('source_id')!r} != "
                       f"source.source_id={src.get('source_id')!r}")
        msha = str(prov.get("material_sha256") or "")
        if not msha:
            bad.append(f"{npid}: provenance.material_sha256 为空")
        elif paper_sha and msha != paper_sha:
            bad.append(f"{npid}: material_sha256={msha[:12]}… != paper={paper_sha[:12]}…")
        if not prov.get("extraction"):
            bad.append(f"{npid}: provenance.extraction 为空")
    v03.metric = {"source_sha_match": bool(paper_sha and src.get("sha256") == paper_sha)}
    if bad:
        v03.fail(f"{len(bad)} 处来源指纹不一致", bad)
    checks.append(v03)

    # V04 ---------------------------------------------------------------- ids
    v04 = Check("V04")
    ids = [np.get("id") for np in nplist]
    dups = sorted({str(x) for x in ids if ids.count(x) > 1})
    malformed = [str(x) for x in ids if not re.match(r"^NP\d{1,6}$", str(x or ""))]
    v04.metric = {"ids": len(ids), "unique": len(set(ids)), "malformed": len(malformed)}
    if dups:
        v04.fail(f"重复 id: {dups}")
    if malformed:
        v04.fail(f"id 格式应为 NP001: {malformed[:10]}")
    checks.append(v04)

    # V05 ------------------------------------------------------------- anchors
    v05 = Check("V05")
    anchor_bad, cand_bad = [], []
    total_refs = 0
    for np in nplist:
        npid = np.get("id")
        ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
        for i, e in enumerate(ev):
            total_refs += 1
            aid = str(e.get("anchor_id") or "")
            if aid not in idx:
                anchor_bad.append(f"{npid}: evidence[{i}].anchor_id={aid!r} 不存在")
        derived = [str(x) for x in (np.get("derived_from") or [])]
        scid = str(np.get("source_candidate_id") or "")
        if cands:
            if scid and scid not in cand_by_id:
                cand_bad.append(f"{npid}: source_candidate_id={scid!r} 不在 candidates.jsonl")
            for d in derived:
                if d in cand_by_id:
                    continue
                if d in {s.get("sid") for s in (paper or {}).get("sections") or []}:
                    # 允许附带章节 id 作为元数据引用（不改判）
                    continue
                cand_bad.append(f"{npid}: derived_from={d!r} 既不在 candidates.jsonl "
                                f"也不是本文章节 id")
            if scid in cand_by_id:
                cand_anchor = cand_by_id[scid].get("anchor_id")
                ev_anchors = {str(e.get("anchor_id")) for e in ev}
                if cand_anchor not in ev_anchors:
                    cand_bad.append(f"{npid}: 候选 {scid} 的锚点 {cand_anchor} 未出现在 evidence")
        elif not derived and not scid:
            cand_bad.append(f"{npid}: 既无 derived_from 也无 source_candidate_id")
    v05.metric = {"anchor_refs": total_refs,
                  "anchors_total": len(idx),
                  "unresolved": len(anchor_bad),
                  # 解析成功的引用占比（1.0 = 全部锚点都在原文里）；不是概率
                  "resolution_rate": round((total_refs - len(anchor_bad))
                                           / max(1, total_refs), 4),
                  "candidate_issues": len(cand_bad)}
    if anchor_bad:
        v05.fail(f"{len(anchor_bad)} 个锚点不存在", anchor_bad)
    if cand_bad:
        v05.fail(f"{len(cand_bad)} 处 candidate 引用不成立", cand_bad)
    checks.append(v05)

    # V06 ---------------------------------------------------------------- pages
    v06 = Check("V06")
    page_bad = []
    for np in nplist:
        npid = np.get("id")
        for i, e in enumerate([e for e in (np.get("evidence") or []) if isinstance(e, dict)]):
            aid = str(e.get("anchor_id") or "")
            rec = idx.get(aid)
            if not rec:
                continue
            try:
                page = int(e.get("page"))
            except (TypeError, ValueError):
                page_bad.append(f"{npid}: evidence[{i}].page 不是整数 {e.get('page')!r}")
                continue
            lo = rec.get("page")
            hi = rec.get("page_end") or lo
            if isinstance(lo, int) and isinstance(hi, int):
                if not (lo <= page <= hi):
                    page_bad.append(f"{npid}: evidence[{i}] page={page} 但锚点 {aid} 在 "
                                    f"{lo}" + (f"-{hi}" if hi != lo else ""))
    v06.metric = {"page_checks": total_refs, "mismatch": len(page_bad)}
    if page_bad:
        v06.fail(f"{len(page_bad)} 处页码与锚点不一致", page_bad)
    checks.append(v06)

    # V07 ---------------------------------------------------------------- quote
    v07 = Check("V07")
    q_bad, q_other, q_concat = [], [], []
    quote_total = 0
    exact = loose = 0
    for np in nplist:
        npid = np.get("id")
        ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
        for i, e in enumerate(ev):
            quote = str(e.get("quote") or "")
            aid = str(e.get("anchor_id") or "")
            if not quote.strip():
                q_bad.append(f"{npid}: evidence[{i}] quote 为空")
                continue
            quote_total += 1
            if aid not in idx:
                q_bad.append(f"{npid}: evidence[{i}] quote 无有效锚点（{aid!r}）")
                continue
            m = N.quote_match(quote, idx[aid].get("text") or "")
            if m == "exact":
                exact += 1
            elif m == "loose":
                loose += 1
            else:
                owners = find_quote_owner(quote, idx, aid)
                if owners:
                    q_other.append(f"{npid}: quote 实际属于锚点 {owners[:3]}，不是 {aid}")
                else:
                    q_bad.append(f"{npid}: evidence[{i}] quote 不是 {aid} 内连续原文："
                                 f"{quote[:70]!r}")
        # 拼接检测：单条都不命中、拼起来才命中 → 典型跨锚点拼接
        if len(ev) >= 2:
            all_fail = all(N.quote_match(str(e.get("quote") or ""),
                                         idx.get(str(e.get("anchor_id")), {}).get("text") or "")
                           not in ("exact", "loose") for e in ev
                           if str(e.get("quote") or "").strip())
            if all_fail:
                joined = concatenated([str(e.get("quote") or "") for e in ev])
                hits = [a for a, r in idx.items()
                        if N.quote_match(joined, r.get("text") or "") in ("exact", "loose")]
                if hits:
                    q_concat.append(f"{npid}: 单条 quote 都不命中，拼起来命中 {hits[:2]}（禁止拼接）")
    v07.metric = {"quotes": quote_total, "exact": exact, "loose": loose,
                  "fidelity_rate": round((exact + loose) / max(1, quote_total), 4),
                  "wrong_anchor": len(q_other), "not_found": len(q_bad),
                  "concatenation": len(q_concat)}
    if q_bad:
        v07.fail(f"{len(q_bad)} 条 quote 在指定锚点内找不到（疑似改写/编造）", q_bad)
    if q_other:
        v07.fail(f"{len(q_other)} 条 quote 属于别的锚点（anchor_id 写错）", q_other)
    if q_concat:
        v07.fail(f"{len(q_concat)} 处跨锚点拼接", q_concat)
    checks.append(v07)

    # V08 -------------------------------------------------------- quote length
    v08 = Check("V08")
    short, long_no_why, multi_no_why = [], [], []
    for np in nplist:
        npid = np.get("id")
        for i, e in enumerate([e for e in (np.get("evidence") or []) if isinstance(e, dict)]):
            q = str(e.get("quote") or "")
            qn = N.norm_ws(q)
            if not qn:
                continue
            why = str(e.get("why_not_shorter") or "").strip()
            if len(qn) < 12:
                short.append(f"{npid}: evidence[{i}] 仅 {len(qn)} 字符：{qn!r}")
            if len(qn) > 400 and not why:
                long_no_why.append(f"{npid}: evidence[{i}] {len(qn)} 字符但未写 why_not_shorter")
            if N.sentence_count(qn) > 1 and not why:
                multi_no_why.append(f"{npid}: evidence[{i}] 含 {N.sentence_count(qn)} 句但未写 why_not_shorter")
    v08.metric = {"too_short": len(short), "long_without_reason": len(long_no_why),
                  "multi_sentence_without_reason": len(multi_no_why)}
    if short:
        v08.fail(f"{len(short)} 条 quote <12 字符（核验强度不足）", short)
    if long_no_why:
        v08.fail(f"{len(long_no_why)} 条 quote >400 字符未说明为何不能更短", long_no_why)
    if multi_no_why:
        v08.fail(f"{len(multi_no_why)} 条 quote 跨多句未说明为何不能更短", multi_no_why)
    checks.append(v08)

    # V09 ------------------------------------------------- evidence independence
    v09 = Check("V09")
    import difflib
    overlap = []
    for np in nplist:
        npid = np.get("id")
        ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
        qs = [(str(e.get("quote") or ""), str(e.get("anchor_id") or "")) for e in ev]
        for i in range(len(qs)):
            for j in range(i + 1, len(qs)):
                a, b = N.loose_key(qs[i][0]), N.loose_key(qs[j][0])
                if not a or not b:
                    continue
                if a in b or b in a:
                    overlap.append(f"{npid}: evidence[{i}] 与 evidence[{j}] 互相包含（同一片段）")
                    continue
                r = difflib.SequenceMatcher(None, a, b).ratio()
                if r >= 0.9 and qs[i][1] == qs[j][1]:
                    overlap.append(f"{npid}: evidence[{i}/{j}] 相似度 {r:.2f}，同一锚点内重复")
    v09.metric = {"overlap_pairs": len(overlap)}
    if overlap:
        v09.fail(f"{len(overlap)} 对 evidence 不是独立片段", overlap)
    checks.append(v09)

    # V10 -------------------------------------------------------------- numbers
    v10 = Check("V10")
    paper_vals = set()
    if isinstance(paper, dict):
        paper_vals = N.numeric_values(" ".join(
            [str(p.get("text") or "") for p in paper.get("paragraphs") or []]
            + [str(x.get("caption") or x.get("text") or "")
               for x in (paper.get("figures") or []) + (paper.get("tables") or [])
               + (paper.get("equations") or [])]))
    num_total = in_quote = in_paper_only = 0
    num_bad, num_wide = [], []
    for np in nplist:
        npid = np.get("id")
        qvals = N.numeric_values(N.strip_id_tokens(np_quote_text(np)))
        toks = numbers_for_check(np_claim_text(np))
        # 声明在 assertion 之外的编号（NP001）已被 strip_id_tokens 移除
        for disp, val in toks:
            v = round(val, 9)
            num_total += 1
            if v in qvals:
                in_quote += 1
            elif v in paper_vals:
                in_paper_only += 1
                num_wide.append(f"{npid}: {disp} 只在全文出现、不在引文内")
            else:
                num_bad.append(f"{npid}: {disp} 在引文与全文都找不到（疑似编造）")
    v10.metric = {"numbers": num_total, "in_quote": in_quote,
                  "in_paper_only": in_paper_only, "missing": len(num_bad),
                  "support_rate": round((in_quote + in_paper_only) / max(1, num_total), 4)}
    if num_bad:
        v10.fail(f"{len(num_bad)} 个数字找不到出处（疑似编造/换算错误）", num_bad)
    if num_wide:
        v10.note(f"{len(num_wide)} 个数字只在全文出现、不在引文内（建议扩 quote）")
        dyn_human.extend(num_wide[:10])
    checks.append(v10)

    # V11 ------------------------------------------------------- surface in text
    v11 = Check("V11")
    miss_en, miss_zh = [], []
    surf_total = surf_ok = 0
    for np in nplist:
        npid = np.get("id")
        ev_text = np_quote_text(np)
        anchor_texts = " ".join(
            (idx.get(str(e.get("anchor_id"))) or {}).get("text") or ""
            for e in np.get("evidence") or [])
        hay = ev_text + " " + anchor_texts
        for label, val in np_surfaces(np):
            surf_total += 1
            m = N.surface_match(val, hay)
            if m in ("exact", "loose", "prefix"):
                surf_ok += 1
            elif N.CJK_RE.search(val):
                # 含中文（纯中文或「英文名 + 中文注解」）一律不硬判，转人工
                miss_zh.append(f"{npid}: {label}={val!r} 含中文改写/注解，需人工确认是否等价")
            else:
                miss_en.append(f"{npid}: {label}={val!r} 在引文/锚点中找不到")
    v11.metric = {"surfaces": surf_total, "found": surf_ok,
                  "presence_rate": round(surf_ok / max(1, surf_total), 4),
                  "english_missing": len(miss_en), "chinese_review": len(miss_zh)}
    if miss_en:
        v11.fail(f"{len(miss_en)} 个英文字面在引文/锚点中找不到", miss_en)
    if miss_zh:
        v11.note(f"{len(miss_zh)} 个中文改写转人工确认")
        dyn_human.extend(miss_zh[:10])
    checks.append(v11)

    # V12 ----------------------------------------------------------- predicate
    v12 = Check("V12")
    bad_pred = [f"{np.get('id')}: {np.get('predicate')!r}"
                for np in nplist if np.get("predicate") not in N.PREDICATES]
    # 方向启发式：只提示，不判失败（被动语态/比较方向最终由人判）
    direction_suspect = []
    for np in nplist:
        npid = np.get("id")
        fam = N.predicate_family(np.get("predicate"))
        if fam not in ("causal", "comparative", "directional", "method"):
            continue
        q = N.norm_text(np_quote_text(np))
        subj = N.norm_text((np.get("subject") or {}).get("text") or "")
        surf = N.norm_text(np.get("predicate_surface") or "")
        obj = N.norm_text((np.get("object") or {}).get("text") or "")
        if not (subj and surf and obj):
            continue
        ps, pf, po = q.find(subj), q.find(surf), q.find(obj)
        if min(ps, pf, po) >= 0 and po < pf < ps:
            direction_suspect.append(
                f"{npid}: 引文里 object 在 predicate 前、subject 在后，"
                f"subject→object 方向可能反了（需人工确认）")
    v12.metric = {"predicates": len(nplist), "bad": len(bad_pred),
                  "direction_suspects": len(direction_suspect),
                  "vocab_rate": round((len(nplist) - len(bad_pred)) / max(1, len(nplist)), 4)}
    if bad_pred:
        v12.fail(f"{len(bad_pred)} 条 predicate 不在受控词表", bad_pred)
    if direction_suspect:
        v12.note(f"{len(direction_suspect)} 条方向需人工确认")
        dyn_human.extend(direction_suspect[:10])
    checks.append(v12)

    # V13 --------------------------------------------------- single relation
    v13 = Check("V13")
    multi_rel, multi_metric = [], []
    for np in nplist:
        npid = np.get("id")
        text = N.norm_text(np.get("assertion") or "")
        hits = []
        for pid, pats in REL_TRIGGERS.items():
            if any(re.search(p, text) for p in pats):
                hits.append(pid)
        if len(hits) >= 2:
            multi_rel.append(f"{npid}: 断言里出现多种关系 {hits}")
        metric_hits = {m for m in N.METRIC_NOUNS if m in text}
        nums = [t for t, _v in numbers_for_check(np.get("assertion") or "")]
        conj = any(c in text for c in N.CONJUNCTIONS)
        if len(metric_hits) >= 2 and len(nums) >= 2 and conj:
            multi_metric.append(f"{npid}: 多个指标 {sorted(metric_hits)} + 多个数值，需拆条")
    v13.metric = {"multi_relation": len(multi_rel), "multi_metric": len(multi_metric)}
    if multi_rel:
        v13.fail(f"{len(multi_rel)} 条断言并列多种关系", multi_rel)
    if multi_metric:
        v13.fail(f"{len(multi_metric)} 条断言并列多个指标", multi_metric)
    checks.append(v13)

    # V14 ------------------------------------------------------------- polarity
    v14 = Check("V14")
    pol_bad = []
    for np in nplist:
        npid = np.get("id")
        assert_txt = np.get("assertion") or ""
        quote_txt = np_quote_text(np)
        surface_txt = np.get("predicate_surface") or ""
        q_neg = N.has_any_cue(quote_txt, N.NEG_CUES_EN + N.NEG_CUES_ZH)
        a_neg = N.has_any_cue(assert_txt, N.NEG_CUES_EN + N.NEG_CUES_ZH)
        s_neg = N.has_any_cue(surface_txt, N.NEG_CUES_EN + N.NEG_CUES_ZH)
        assert_zh = bool(N.CJK_RE.search(assert_txt))
        pol = np.get("polarity")
        if pol == "affirm":
            if s_neg:
                # 谓词表面形式自己带否定（does not generalize to）却写成 affirm：确定性矛盾
                pol_bad.append(f"{npid}: predicate_surface 含否定 {s_neg!r}，"
                               f"polarity 不可能是 affirm")
            elif q_neg and not a_neg:
                if assert_zh:
                    dyn_human.append(f"{npid}: 引文含否定 {q_neg!r}，但断言行是中文；"
                                     f"否定是否被保留需人工确认")
                else:
                    pol_bad.append(f"{npid}: 原文含否定线索 {q_neg!r}，断言写成 affirm")
            elif a_neg and not assert_zh:
                pol_bad.append(f"{npid}: 断言含否定线索 {a_neg!r} 但 polarity=affirm")
        elif pol == "negate":
            if not q_neg and not a_neg:
                pol_bad.append(f"{npid}: polarity=negate 但原文与断言都没有否定线索")
        elif pol == "unknown":
            dyn_human.append(f"{npid}: polarity=unknown，请人工确认否定性")
    v14.metric = {"claims": len(nplist), "polarity_issues": len(pol_bad)}
    if pol_bad:
        v14.fail(f"{len(pol_bad)} 条极性判断与原文不符（否定丢失/误加）", pol_bad)
    checks.append(v14)

    # V15 ------------------------------------------------------------- modality
    v15 = Check("V15")
    mod_bad = []
    for np in nplist:
        npid = np.get("id")
        quote_txt = np_quote_text(np)
        assert_txt = np.get("assertion") or ""
        hq = N.has_any_cue(quote_txt, N.HEDGE_CUES_EN + N.HEDGE_CUES_ZH)
        ha = N.has_any_cue(assert_txt, N.HEDGE_CUES_EN + N.HEDGE_CUES_ZH)
        if np.get("modality") == "asserted" and hq:
            mod_bad.append(f"{npid}: 原文用 {hq!r} 但写成 asserted（情态升级）")
        if np.get("modality") == "hedged" and not hq and not ha:
            dyn_human.append(f"{npid}: modality=hedged 但原文/断言都没有情态线索，请人工确认")
    v15.metric = {"claims": len(nplist), "modality_escalation": len(mod_bad)}
    if mod_bad:
        v15.fail(f"{len(mod_bad)} 条情态被升级", mod_bad)
    checks.append(v15)

    # V16 ------------------------------------------------------------ conditions
    v16 = Check("V16")
    cond_bad = []
    for np in nplist:
        npid = np.get("id")
        quote_txt = np_quote_text(np)
        assert_txt = np.get("assertion") or ""
        cue = N.has_any_cue(quote_txt, N.CONDITION_CUES_EN + N.CONDITION_CUES_ZH)
        if not cue:
            continue
        has_in_assert = N.has_any_cue(assert_txt, N.CONDITION_CUES_EN + N.CONDITION_CUES_ZH)
        quals = np.get("qualifiers") or {}
        kept = bool((quals.get("conditions") or []) if isinstance(quals.get("conditions"), list)
                    else quals.get("conditions"))
        kept = kept or bool(str(quals.get("scope") or "").strip())
        if not has_in_assert and not kept:
            cond_bad.append(f"{npid}: 原文条件 {cue!r} 在断言/qualifiers 中丢失")
    v16.metric = {"claims": len(nplist), "condition_loss": len(cond_bad)}
    if cond_bad:
        v16.fail(f"{len(cond_bad)} 条条件限定丢失", cond_bad)
    checks.append(v16)

    # V17 ------------------------------------------------------------ comparator
    v17 = Check("V17")
    cmp_bad = []
    for np in nplist:
        npid = np.get("id")
        quote_txt = np_quote_text(np)
        assert_txt = np.get("assertion") or ""
        cue = N.compare_cue(quote_txt)
        if not cue:
            continue
        quals = np.get("qualifiers") or {}
        has_comp = bool(str(quals.get("comparator") or "").strip())
        has_in_assert = bool(N.compare_cue(assert_txt))
        if np.get("predicate") in ("outperforms", "underperforms"):
            has_in_assert = True
        if not has_comp and not has_in_assert:
            cmp_bad.append(f"{npid}: 原文比较 {cue!r} 但断言/qualifiers.comparator 缺失")
    v17.metric = {"claims": len(nplist), "comparator_loss": len(cmp_bad)}
    if cmp_bad:
        v17.fail(f"{len(cmp_bad)} 条比较项丢失", cmp_bad)
    checks.append(v17)

    # V18 --------------------------------------------------------------- causal
    v18 = Check("V18")
    cause_bad, reverse_bad = [], []
    for np in nplist:
        npid = np.get("id")
        pred = np.get("predicate")
        quote_txt = np_quote_text(np)
        assert_txt = np.get("assertion") or ""
        cq = N.has_any_cue(quote_txt, N.CAUSAL_CUES_EN + N.CAUSAL_CUES_ZH)
        ca = N.has_any_cue(assert_txt, N.CAUSAL_CUES_EN + N.CAUSAL_CUES_ZH)
        assoc = N.has_any_cue(quote_txt, N.ASSOC_CUES_EN + N.ASSOC_CUES_ZH)
        surface_neg = N.has_any_cue(np.get("predicate_surface") or "",
                                    N.NEG_CUES_EN + N.NEG_CUES_ZH)
        if pred == "causes":
            # 因果必须由「引文里的因果措辞」支撑；断言自己写 cause 不算证据。
            # 例外：polarity=negate 且谓词表面已明确否定（"we do not claim ... speeds up"），
            # 这类断言本身否定因果，不要求引文出现因果词。
            if not cq and not (np.get("polarity") == "negate" and surface_neg):
                cause_bad.append(f"{npid}: predicate=causes，但引文没有因果措辞"
                                 f"（只有 {('相关措辞 ' + repr(assoc)) if assoc else '非因果措辞'}；"
                                 f"相关 ≠ 因果）")
        elif pred in ("associated_with", "correlates_with"):
            if ca and not cq:
                reverse_bad.append(f"{npid}: predicate={pred} 但断言用了因果措辞 {ca!r}")
    v18.metric = {"causal_overclaim": len(cause_bad), "reverse_overclaim": len(reverse_bad)}
    if cause_bad:
        v18.fail(f"{len(cause_bad)} 条把相关写成因果", cause_bad)
    if reverse_bad:
        v18.fail(f"{len(reverse_bad)} 条断言措辞比 predicate 更强", reverse_bad)
    checks.append(v18)

    # V19 ----------------------------------------------------------- duplicates
    v19 = Check("V19")
    exact_bad, near, dup_ok = [], [], 0
    groups = {}
    for np in nplist:
        key = (N.loose_key((np.get("subject") or {}).get("text")),
               str(np.get("predicate") or "").lower(),
               N.loose_key((np.get("object") or {}).get("text")),
               np.get("polarity"), np.get("modality"),
               canonical_qualifiers(np.get("qualifiers")))
        groups.setdefault(key, []).append(np)
    for key, arr in groups.items():
        if len(arr) < 2:
            continue
        first = arr[0].get("id")
        arr_ids = {x.get("id") for x in arr}
        for np in arr[1:]:
            dup_of = np.get("dup_of")
            if dup_of in arr_ids and dup_of != np.get("id"):
                dup_ok += 1
            else:
                exact_bad.append(f"{np.get('id')}: 与 {first} 精确重复但 dup_of 未指回"
                                 f"（subject/predicate/object/polarity/modality/qualifiers 全同）")
    for i in range(len(nplist)):
        for j in range(i + 1, len(nplist)):
            a, b = nplist[i], nplist[j]
            if a.get("predicate") != b.get("predicate"):
                continue
            sa = N.loose_key((a.get("subject") or {}).get("text"))
            sb = N.loose_key((b.get("subject") or {}).get("text"))
            oa = N.loose_key((a.get("object") or {}).get("text"))
            ob = N.loose_key((b.get("object") or {}).get("text"))
            if sa and sa == sb and oa and ob and oa != ob and (oa in ob or ob in oa):
                near.append(f"{a.get('id')} 与 {b.get('id')} object 近似重复，需人工判断是否合并")
    v19.metric = {"exact_duplicate_unmarked": len(exact_bad),
                  "marked_dup_of": dup_ok, "near_duplicate_review": len(near)}
    if exact_bad:
        v19.fail(f"{len(exact_bad)} 处精确重复未标 dup_of", exact_bad)
    if near:
        v19.note(f"{len(near)} 处疑似近重（不自动合并，转人工）")
        dyn_human.extend(near[:10])
    checks.append(v19)

    # V20 ----------------------------------------------------------- confidence
    v20 = Check("V20")
    conf_bad = []
    for np in nplist:
        npid = np.get("id")
        c = np.get("confidence") or {}
        lvl, basis, reason = c.get("level"), c.get("basis"), str(c.get("reason") or "").strip()
        ev = [e for e in (np.get("evidence") or []) if isinstance(e, dict)]
        supports = [e.get("support") for e in ev]
        if lvl == "high":
            if basis != "text_explicit":
                conf_bad.append(f"{npid}: high 但 basis={basis!r}（只允许 text_explicit）")
            if any(s != "direct" for s in supports):
                conf_bad.append(f"{npid}: high 但 evidence.support={supports}（必须是 direct）")
        if basis in ("figure_caption", "table_caption", "cross_section_inference") and lvl == "high":
            conf_bad.append(f"{npid}: 图表/跨段证据最多 medium，不能 high")
        if lvl == "low" and not reason:
            conf_bad.append(f"{npid}: low 置信必须写 reason")
        if "contradicts" in supports and lvl == "high":
            conf_bad.append(f"{npid}: 有 contradicts 证据时不能 high")
    bad_claim_ids = {x.split(":", 1)[0] for x in conf_bad}
    v20.metric = {"claims": len(nplist), "confidence_issues": len(conf_bad),
                  "compliance_rate": round((len(nplist) - len(bad_claim_ids))
                                           / max(1, len(nplist)), 4)}
    if conf_bad:
        v20.fail(f"{len(conf_bad)} 处置信度依据不合法", conf_bad)
    checks.append(v20)

    # V21 ------------------------------------------------------- doi/arxiv/ver
    v21 = Check("V21")
    doi_bad = []
    meta = (paper or {}).get("meta") or {} if isinstance(paper, dict) else {}
    full_text = N.paper_norm_join(paper) if isinstance(paper, dict) else ""
    doi = str(src.get("doi") or "").strip()
    if doi:
        if not re.match(r"^10\.\d{4,9}/\S+$", doi):
            doi_bad.append(f"source.doi={doi!r} 语法不合法")
        else:
            hay = N.norm_text(full_text + " " + json.dumps(meta, ensure_ascii=False))
            if N.loose_key(doi) not in N.loose_key(hay):
                doi_bad.append(f"source.doi={doi!r} 在原文与元数据中都找不到"
                               f"（只做本地核对，未联网解析）")
    elif meta.get("doi"):
        doi_bad.append(f"原文有 DOI {meta.get('doi')!r} 但 source.doi 为空")
    arx = str(src.get("arxiv") or "").strip()
    if arx:
        if not re.match(r"^\d{4}\.\d{4,5}$", arx):
            doi_bad.append(f"source.arxiv={arx!r} 语法不合法")
        if meta.get("arxiv") and arx != str(meta["arxiv"]):
            doi_bad.append(f"source.arxiv={arx!r} != 原文 {meta['arxiv']!r}")
    ver = str(src.get("version") or "").strip()
    paper_ver = str(meta.get("arxiv_version") or "").strip()
    # 版本号按数字比：'v7' / '7' / 'arXiv:1706.03762v7' / '1706.03762v7' 都等于 7
    ver_num = N.arxiv_version_number(ver) if ver else None
    paper_num = N.arxiv_version_number(paper_ver) if paper_ver else None
    if paper_ver and not ver:
        doi_bad.append(f"原文 arXiv 标了 v{paper_ver}，但 source.version 丢失")
    elif paper_ver and ver:
        if ver_num is None:
            doi_bad.append(f"source.version={ver!r} 里没有可解析的版本号（应含 vN 或 N）")
        elif paper_num is not None and ver_num != paper_num:
            doi_bad.append(f"source.version={ver!r}（=v{ver_num}）与原文 v{paper_num} 不一致")
    if ver and not str(src.get("version_type") or "").strip():
        doi_bad.append("有 source.version 但 version_type 为空")
    v21.metric = {"doi_present": bool(doi), "arxiv_present": bool(arx),
                  "paper_version": paper_ver or None, "issues": len(doi_bad)}
    if doi_bad:
        v21.fail(f"{len(doi_bad)} 处 DOI/arXiv/版本问题", doi_bad)
    checks.append(v21)

    # V22 ------------------------------------------------------------ conflicts
    v22 = Check("V22")
    id_set = {np.get("id") for np in nplist}
    conf_bad = []
    conf_groups = {}
    for i, c in enumerate(nps.get("conflicts") or []):
        if not isinstance(c, dict):
            conf_bad.append(f"conflicts[{i}] 必须是对象")
            continue
        gid = str(c.get("conflict_group") or "").strip()
        ids = c.get("claim_ids") or []
        if not gid:
            conf_bad.append(f"conflicts[{i}] 缺 conflict_group")
        if not isinstance(ids, list) or not ids:
            conf_bad.append(f"conflicts[{i}] claim_ids 必须是非空数组")
            ids = []
        for cid in ids:
            if cid not in id_set:
                conf_bad.append(f"conflicts[{i}] 引用不存在的 claim {cid!r}")
        if len(ids) < 2:
            conf_bad.append(f"conflicts[{i}] 至少需要 2 条 claim 才能构成冲突")
        if c.get("status") not in N.CONFLICT_STATUS:
            conf_bad.append(f"conflicts[{i}] status 非法 {c.get('status')!r}")
        if not str(c.get("reason") or "").strip():
            conf_bad.append(f"conflicts[{i}] 缺 reason")
        if gid:
            conf_groups[gid] = set(ids)
    for np in nplist:
        npid = np.get("id")
        gid = np.get("conflict_group")
        if np.get("status") == "conflicted":
            if not gid:
                conf_bad.append(f"{npid}: status=conflicted 但 conflict_group 为空")
            elif gid not in conf_groups:
                conf_bad.append(f"{npid}: conflict_group={gid!r} 未在 conflicts 中声明")
            elif npid not in conf_groups[gid]:
                conf_bad.append(f"{npid}: 未列在 conflicts[{gid}] 的 claim_ids 中")
        elif gid:
            if gid not in conf_groups:
                conf_bad.append(f"{npid}: conflict_group={gid!r} 未在 conflicts 中声明")
    v22.metric = {"conflict_groups": len(conf_groups), "issues": len(conf_bad)}
    if conf_bad:
        v22.fail(f"{len(conf_bad)} 处冲突声明不自洽", conf_bad)
    checks.append(v22)

    # V23 --------------------------------------------------------------- status
    v23 = Check("V23")
    st = nps.get("status")
    st_bad = []
    if st not in N.RUN_STATUS:
        st_bad.append(f"status 非法 {st!r}")
    if st == "success":
        if not nplist:
            st_bad.append("status=success 但 nanopublications 为空")
        empty = [np.get("id") for np in nplist
                 if not str(np.get("assertion") or "").strip()]
        if empty:
            st_bad.append(f"status=success 但断言为空: {empty}")
        if any(not (np.get("evidence") or []) for np in nplist):
            st_bad.append("status=success 但存在无 evidence 的断言")
    if st == "failed":
        st_bad.append("nanopubs.status=failed：" +
                      (str(nps.get("status_reason") or "未写原因")))
    if st in ("partial", "failed") and not str(nps.get("status_reason") or "").strip():
        st_bad.append(f"status={st} 但 status_reason 为空")
    v23.metric = {"status": st, "claims": len(nplist)}
    if st_bad:
        v23.fail("; ".join(st_bad))
    checks.append(v23)

    # V24 ------------------------------------------------------- serialization
    v24 = Check("V24")
    ser_bad = []
    try:
        json.dumps(nps, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        ser_bad.append(f"nanopubs.json 含不可稳定序列化内容: {exc}")

    def check_keys(o, path="root"):
        if isinstance(o, dict):
            for k, v in o.items():
                if not isinstance(k, str):
                    ser_bad.append(f"{path}: 非字符串键 {k!r}")
                check_keys(v, f"{path}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                check_keys(v, f"{path}[{i}]")

    check_keys(nps)
    jl_path = os.path.join(work, "nanopublications.jsonl")
    if os.path.isfile(jl_path):
        rows = N.load_jsonl(jl_path)
        bad_lines = [r for r in rows if "_parse_error" in r]
        if bad_lines:
            ser_bad.append(f"nanopublications.jsonl 有 {len(bad_lines)} 行无法解析")
        jl_ids = sorted(str(r.get("id")) for r in rows if isinstance(r, dict) and r.get("id"))
        np_ids = sorted(str(x) for x in ids)
        if jl_ids and jl_ids != np_ids:
            ser_bad.append(f"nanopublications.jsonl 的 id 与 nanopubs.json 不一致: "
                           f"{jl_ids[:5]} vs {np_ids[:5]}")
    v24.metric = {"jsonl_checked": os.path.isfile(jl_path)}
    if ser_bad:
        v24.fail("; ".join(ser_bad))
    checks.append(v24)

    return finish(paper, nps, checks, generated, work, nanopubs_path, dyn_human, cands)


# --------------------------------------------------------------------- finish
def advice_for(c):
    return {
        "V01": "按冻结契约补齐字段；claim_type/polarity/modality/status 用允许值。",
        "V02": "把 case_id 改成 case.json 的值。",
        "V03": "provenance.source_id 与 material_sha256 必须来自 paper.json.source。",
        "V04": "id 用 NP001 递增且不重复。",
        "V05": "anchor_id 只能取 paper.json/anchors.csv 里真实存在的锚点。",
        "V06": "evidence.page 改成锚点真实页码（跨页段落在 page..page_end 内）。",
        "V07": "quote 必须是该锚点内连续原文，≥12 字符；不同锚点的句子不要拼在一起。",
        "V08": "缩短/切分 quote；确实需要长引文就写 why_not_shorter。",
        "V09": "同一 NP 的多条 evidence 要给不同片段，不要互相包含。",
        "V10": "删掉原文没有的数字，或把数字所在片段放进 quote。",
        "V11": "subject/object/predicate_surface 用原文措辞；英文必须能在引文里找到。",
        "V12": "predicate 换成受控 18 个之一（见 nanopub_lib.VOCAB）。",
        "V13": "一句只表达一个关系/一个指标；拆成多条 nanopublication。",
        "V14": "原文有 not/不显著 就改 polarity=negate 或把否定写进断言。",
        "V15": "原文 may/might/可能 时把 modality 改成 hedged。",
        "V16": "把 under/when/if 条件写进断言或 qualifiers.conditions/scope。",
        "V17": "把 compared with/than 的比较对象写进 qualifiers.comparator。",
        "V18": "只有 associated/correlated 时不要写 causes；改 predicate 或补因果证据。",
        "V19": "精确重复只保留一条，其余标 dup_of；近重需人工判断。",
        "V20": "high 只给 text_explicit+direct；图表/跨段最多 medium；low 写 reason。",
        "V21": "DOI/arXiv/version 照抄原文；找不到就留空并在 uncertainties 说明。",
        "V22": "conflicts 的 claim_ids 必须存在且 ≥2 条；conflicted 状态要对应。",
        "V23": "无断言就不要写 success；partial/failed 必须写 status_reason。",
        "V24": "去掉 NaN/Infinity 与非字符串键；导出后 JSONL 必须逐行可解析。",
    }.get(c["id"], "按检查项修复。")


def finish(paper, nps, checks, generated, work, nanopubs_path, dyn_human, cands):
    cdicts = [c.as_dict() if isinstance(c, Check) else c for c in checks]
    blocking = [c for c in cdicts if c["severity"] == "blocking" and not c["ok"]]
    major = [c for c in cdicts if c["severity"] == "major" and not c["ok"]]
    minor = [c for c in cdicts if c["severity"] == "minor" and not c["ok"]]
    status = "fail" if blocking else ("partial" if major else "pass")
    metrics = {}
    for c in cdicts:
        if isinstance(c.get("metric"), dict):
            for k, v in c["metric"].items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    metrics[f"{c['id']}.{k}"] = v
    # 机械比率均值：不是真值概率，也不是模型自评。
    # inputs 与求和项必须完全一致（V05 取解析成功率，不取 unresolved 计数比）。
    RATIO_KEYS = ("V05.resolution_rate", "V07.fidelity_rate", "V10.support_rate",
                  "V11.presence_rate", "V12.vocab_rate", "V20.compliance_rate")
    inputs = {k: metrics[k] for k in RATIO_KEYS if k in metrics}
    rates = list(inputs.values())
    mechanical = round(sum(rates) / len(rates), 4) if rates else 0.0
    overall = {
        "value": mechanical,
        "kind": "mechanical_ratio",
        "note": "锚点解析率/引文保真/数字出处/字面出现/受控谓词/置信度合规的机械比率均值"
                "（inputs 与求和项完全一致）；不是断言为真的概率，也不是平台分数。",
        "inputs": inputs,
    }
    human_review = [
        {"id": "H1", "item": "断言方向是否真是 subject→object（被动语态、比较方向机器只提示不判定）"},
        {"id": "H2", "item": "中文改写与原文是否语义等价（V11 只把中文差异列入本清单）"},
        {"id": "H3", "item": "单条断言是否真的只含一个可判真假的事实（V13 是启发式）"},
        {"id": "H4", "item": "conflict 的严重性与最终取舍（工具只检查声明自洽）"},
        {"id": "H5", "item": "predicate 语义是否准确（工具只核对是否在受控表内）"},
    ]
    for i, item in enumerate(dyn_human[:30], 1):
        human_review.append({"id": f"D{i}", "item": item})
    machine_decidable = [{"id": c["id"], "name": c["name"], "desc": c["desc"]}
                         for c in cdicts if not c.get("skipped")]
    verdict = {
        "schema": N.SCHEMA_VERIFY,
        "generated_at": generated,
        "case_id": (paper or {}).get("case", {}).get("case_id")
        if isinstance(paper, dict) else None,
        "paper_path": os.path.abspath(os.path.join(work, "paper.json")),
        "nanopubs_path": os.path.abspath(nanopubs_path),
        "status": status,
        "blocking_failures": [f"{c['id']} {c['name']}" for c in blocking],
        "major_failures": [f"{c['id']} {c['name']}" for c in major],
        "minor_failures": [f"{c['id']} {c['name']}" for c in minor],
        "checks": cdicts,
        "metrics": metrics,
        "overall": overall,
        "machine_decidable": machine_decidable,
        "human_review": human_review,
        "advice": [{"check": c["id"], "fix": advice_for(c)} for c in cdicts if not c["ok"]],
        "counts": {
            "checks": len(cdicts),
            "passed": sum(1 for c in cdicts if c["ok"]),
            "failed_blocking": len(blocking),
            "failed_major": len(major),
            "nanopublications": len((nps or {}).get("nanopublications") or [])
            if isinstance(nps, dict) else 0,
            "candidates": len(cands or []),
        },
    }
    N.dump_json(os.path.join(work, "verification.json"), verdict)
    with open(os.path.join(work, "verify_report.md"), "w", encoding="utf-8") as fh:
        fh.write(render_md(verdict))
    return verdict, status


def render_md(v):
    L = [f"# nanopublication 核验报告 — {v.get('case_id')}", ""]
    L.append(f"- 结论：**{v['status']}**（0=pass / 1=partial / 2=fail）")
    L.append(f"- 时间：{v['generated_at']}")
    L.append(f"- 机械一致性 overall：**{v['overall']['value']}** "
             f"（{v['overall']['kind']}，不是真值概率）")
    c = v["counts"]
    L.append(f"- 检查 {c['checks']} 项：通过 {c['passed']}，blocking 失败 {c['failed_blocking']}，"
             f"major 失败 {c['failed_major']}；nanopublication {c['nanopublications']} 条，"
             f"候选 {c['candidates']} 句")
    L.append("")
    L.append("## 检查项")
    L.append("")
    L.append("| 检查 | 级别 | 结果 | 指标 | 说明 |")
    L.append("|-|-|-|-|-|")
    for ch in v["checks"]:
        mark = "SKIP" if ch.get("skipped") else ("PASS" if ch["ok"] else "**FAIL**")
        metric = ""
        if isinstance(ch.get("metric"), dict):
            parts = [f"{k}={ch['metric'][k]}" for k in list(ch["metric"])[:3]
                     if isinstance(ch["metric"][k], (int, float, bool))]
            metric = ", ".join(parts)
        L.append(f"| {ch['id']} {ch['name']} | {ch['severity']} | {mark} | {metric} | "
                 f"{(ch.get('detail') or '').replace('|', '/')[:220]} |")
    L.append("")
    fails = [(ch, ch["failed"]) for ch in v["checks"] if ch["failed"]]
    if fails:
        L.append("## 未通过明细（每项最多 25 条）")
        L.append("")
        for ch, items in fails:
            L.append(f"### {ch['id']} {ch['name']}")
            for it in items[:25]:
                L.append(f"- {it}")
            L.append("")
    if v.get("advice"):
        L.append("## 修改建议")
        L.append("")
        for a in v["advice"]:
            L.append(f"- {a['check']}: {a['fix']}")
        L.append("")
    L.append("## 机器可判定（本报告直接下结论）")
    L.append("")
    for m in v["machine_decidable"]:
        L.append(f"- {m['id']} {m['name']}：{m['desc']}")
    L.append("")
    L.append("## 必须人工确认（本工具不下结论）")
    L.append("")
    for m in v["human_review"]:
        L.append(f"- {m['item']}")
    return "\n".join(L)


def main(argv=None):
    N.ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="机械核验 nanopubs.json")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--nanopubs", default="")
    ap.add_argument("--paper", default="")
    ap.add_argument("--json", action="store_true", help="stdout 只输出 JSON 摘要")
    args = ap.parse_args(argv)
    verdict, status = run(args.work, args.nanopubs or None, args.paper or None)
    summary = {"status": status, "case_id": verdict.get("case_id"),
               "blocking": verdict.get("blocking_failures"),
               "major": verdict.get("major_failures"),
               "overall": (verdict.get("overall") or {}).get("value"),
               "counts": verdict.get("counts")}
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(render_md(verdict))
    log(f"verification {status}")
    return {"pass": 0, "partial": 1, "fail": 2}[status]


if __name__ == "__main__":
    sys.exit(main())
