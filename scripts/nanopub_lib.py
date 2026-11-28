#!/usr/bin/env python3
"""nanopub_lib.py — nanopublication 工具链共用的确定性工具与 schema 常量。

只做文本规范化、数字归一、锚点/引文匹配、句切分、TriG 生成与结构核验。
不含业务判断，也不调用模型或网络；verify_nanopubs.py / export_nanopubs.py /
assemble_result.py / make_candidates.py / selftest.py 都从这里取同一套口径，
保证「核验口径」与「导出/组装口径」一致。

设计边界（诚实优先）：
  * 数字归一复用旧 notelib 的 million / 万 / 亿 / 科学计数规则；编号型 token
    （NP001 / CAND0001 / p001 / S1）不会因为形似数字而被当作科学数值。
  * quote 只在「指定的单个锚点」内找工作，跨锚点拼出来的字符串一律判失败。
  * 中文 paraphrase 不硬判字面缺失（转 human_review）；英文做 exact/loose/词干前缀匹配。
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata


def ensure_utf8_stdio():
    """Windows GBK 控制台不要因为中文/© 之类字符炸掉 stdout/stderr。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

# --------------------------------------------------------------------- schemas
SCHEMA_INPUT = "nanopublication/input/v1"
SCHEMA_VERIFY = "nanopublication/verification/v1"
SCHEMA_RESULT = "nanopublication/result/v1"
SCHEMA_EXPORT = "nanopublication/export/v1"
SCHEMA_PAPER = "nanopublication/paper/v1"
SCHEMA_CANDIDATES = "nanopublication/candidates/v1"
SCHEMA_TRIG = "nanopublication/trig/v1"

CLAIM_TYPES = {"finding", "method", "result", "definition", "background",
               "limitation", "assumption"}
POLARITIES = {"affirm", "negate", "unknown"}
MODALITIES = {"asserted", "hedged", "hypothesis"}
SUPPORTS = {"direct", "indirect", "contradicts"}
CONF_LEVELS = {"high", "medium", "low"}
CONF_BASIS = {"text_explicit", "figure_caption", "table_caption",
              "cross_section_inference"}
NP_STATUS = {"asserted", "uncertain", "conflicted"}
RUN_STATUS = {"success", "partial", "failed"}
COVER_ROLES = {"subject", "predicate", "object", "qualifier", "scope", "population",
               "condition", "conditions", "comparator", "time", "location", "unit",
               "units", "number", "metric", "evidence"}
CONFLICT_STATUS = {"unresolved", "resolved", "accepted"}

# 受控 predicate 表：id → {family, direction, surface, definition}
# family 决定「关系类型是否被原文支持」：causal 只能被因果措辞支撑；
# associative 只能被相关/关联措辞支撑；comparative 需要比较措辞。
VOCAB = {
    "has_property":      ("descriptive", "subject→object", ["has property", "exhibits", "shows"],
                          "subject 具有 object 所述属性"),
    "has_value":         ("descriptive", "subject→object", ["has value", "is", "equals", "was", "were"],
                          "subject 的取值是 object"),
    "uses_method":       ("method",      "subject→object", ["uses method", "uses", "employ", "apply", "adopt"],
                          "subject 使用 object 方法"),
    "uses_material":     ("method",      "subject→object", ["uses material", "uses", "composed of", "made of"],
                          "subject 使用 object 材料"),
    "evaluated_on":      ("method",      "subject→object", ["evaluated on", "tested on", "benchmarked on", "measured on"],
                          "subject 在 object 上评估"),
    "outperforms":       ("comparative", "subject→object", ["outperforms", "outperform", "surpasses", "better than", "exceeds"],
                          "subject 优于 object"),
    "underperforms":     ("comparative", "subject→object", ["underperforms", "worse than", "inferior to"],
                          "subject 劣于 object"),
    "causes":            ("causal",      "subject→object", ["causes", "cause", "leads to", "lead to", "results in",
                                                           "result in", "induces", "drives", "导致", "引起", "造成"],
                          "subject 导致 object（因果，不是相关）"),
    "increases":         ("directional", "subject→object", ["increases", "increase", "raises", "raised", "提升", "增加"],
                          "subject 使 object 上升 / object 上升"),
    "decreases":         ("directional", "subject→object", ["decreases", "decrease", "reduces", "reduced", "降低", "减少"],
                          "subject 使 object 下降 / object 下降"),
    "associated_with":   ("associative", "subject→object", ["associated with", "association with", "related to",
                                                           "linked to", "与", "相关"],
                          "subject 与 object 相关（不蕴含因果）"),
    "correlates_with":   ("associative", "subject→object", ["correlates with", "correlated with", "correlation with"],
                          "subject 与 object 相关（不蕴含因果）"),
    "part_of":           ("structural",  "subject→object", ["part of", "component of", "belongs to"],
                          "subject 是 object 的组成部分"),
    "instance_of":       ("structural",  "subject→object", ["instance of", "is a", "is an", "type of"],
                          "subject 是 object 的实例/子类"),
    "has_limitation":    ("evaluative",  "subject→object", ["has limitation", "limited to", "fails to", "does not generalize",
                                                           "局限", "不能"],
                          "subject 的局限是 object"),
    "defines":           ("definitional", "subject→object", ["defines", "is defined as", "refers to", "定义为"],
                          "subject 定义 object"),
    "supports":          ("evidential",  "subject→object", ["supports", "supported by", "supports the"],
                          "subject 支持 object"),
    "contradicts":       ("evidential",  "subject→object", ["contradicts", "conflicts with", "inconsistent with"],
                          "subject 与 object 矛盾"),
}
PREDICATES = set(VOCAB)
PREDICATE_IDS = list(VOCAB)

# 语义启发式词表（只用于「原文措辞是否支持该关系/极性/情态」的机械提示）
CAUSAL_CUES_EN = ["cause", "causes", "caused", "causing", "lead to", "leads to", "led to",
                  "result in", "results in", "resulted in", "induce", "induces", "induced",
                  "drive", "drives", "driven", "give rise to", "due to", "because of",
                  "attributable to", "mechanism"]
CAUSAL_CUES_ZH = ["导致", "引起", "造成", "致使", "由于", "因为", "驱动", "机制"]
ASSOC_CUES_EN = ["associated with", "association", "correlated", "correlation", "related to",
                 "relationship", "linked to", "co-occur", "coincide"]
ASSOC_CUES_ZH = ["相关", "关联", "伴随", "同时出现"]
NEG_CUES_EN = ["not ", "n't", "no ", "never", "without", "fail to", "fails to",
               "failed to", "lack", "lacks", "lack of", "cannot", "can not",
               "does not", "do not", "did not", "is not", "are not", "was not",
               "were not", "no significant", "not significant", "unable to",
               "neither", "nor "]
NEG_CUES_ZH = ["不显著", "无显著", "并未", "没有", "无法", "不能", "不会", "不再",
               "不存在", "未发现", "未观察到", "不支持", "并非", "未见", "无证据", "未"]
HEDGE_CUES_EN = ["may ", "might ", "could ", "suggest", "suggests", "suggested",
                 "appears", "appear to", "likely", "possibly", "potential", "potentially",
                 "seems", "seem to", "indicate", "indicates", "is consistent with",
                 "we hypothesize", "hypothesize", "presumably", "arguably"]
HEDGE_CUES_ZH = ["可能", "或许", "也许", "提示", "倾向于", "似乎", "推测", "疑似", "有待", "初步"]
CONDITION_CUES_EN = ["under ", "when ", "if ", "in the presence", "in the absence",
                     "at ph", "at a temperature", "within ", "only if", "provided that",
                     "for patients", "for samples", "in vitro", "in vivo", "on average",
                     "conditional", "assuming", "given that"]
CONDITION_CUES_ZH = ["在...条件下", "条件下", "当时", "如果", "仅当", "只有在", "对于", "在体外", "在体内", "假设"]
COMPARE_CUES_EN = ["than ", "compared with", "compared to", "versus", " vs ", "relative to",
                   "higher", "lower", "more ", "less ", "greater", "fewer"]
COMPARE_CUES_ZH = ["相比", "相比之", "优于", "劣于", "高于", "低于", "多于", "少于", "较"]
# 只认「两个对象之间的比较」；单独的 higher/lower/more than three（数值上界）不算比较
COMPARE_PATTERNS = [
    r"\bcompared\s+(?:with|to)\b",
    r"\bversus\b",
    r"\bvs\.?\b",
    r"\brelative\s+to\b",
    r"\b(?:higher|lower|greater|fewer|better|worse|faster|slower|larger|smaller)\s+than\b",
    r"\bthan\s+(?:the|a|an|that|those|its|our|their|previous|baseline|control)\b",
    r"\bagainst\s+(?:the\s+)?[-+]?\d",
]


def compare_cue(text):
    """返回命中的比较措辞；没有就 None（只做「是否在比较两个对象」的启发式）。"""
    t = norm_text(text)
    for pat in COMPARE_PATTERNS:
        m = re.search(pat, t)
        if m:
            return m.group(0)
    return has_any_cue(t, COMPARE_CUES_ZH)
METRIC_NOUNS = ["accuracy", "precision", "recall", "f1", "auc", "auroc", "error", "loss",
                "latency", "throughput", "memory", "speed", "performance", "bleu", "rouge",
                "perplexity", "accuracy", "准确率", "精度", "召回率", "误差", "延迟", "吞吐", "内存", "性能"]
CONJUNCTIONS = [" and ", "、", " 以及 ", " plus ", " as well as ", " both ", ", and "]

# ------------------------------------------------------------------ text utils
CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"
QUOTES = {"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
          "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"',
          "\u00ab": '"', "\u00bb": '"', "\u2039": "'", "\u203a": "'"}
LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi",
             "\ufb04": "ffl", "\ufb05": "ft", "\ufb06": "st"}
SOFT_HYPHEN = "\u00ad\u200b\u200c\u200d\ufeff"
NUM_RE = re.compile(r"(?<![\w.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
                    r"(?:[eE][-+]?\d+)?%?(?![\w])")
# 「15.3/19.6 billion」「0.5/0.7 million」「5/7%」：共享量级/百分号的并列数值。
# 只有尾巴明确带量级词或 % 时才展开；普通分数（1/2）、日期（2024/01）不走这条。
NUM_TEXT = r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
SLASH_SCALED_RE = re.compile(
    r"(?<![\w.])(" + NUM_TEXT + r")\s*/\s*(" + NUM_TEXT + r")\s*"
    r"(%|million|billion|thousand|bn|mn|[KMB](?![A-Za-z])|万|亿|千|百)")
SCALED_RE = re.compile(
    r"(?<![\w.])([-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*"
    r"(million|billion|thousand|bn|mn|[KMB](?![A-Za-z])|万|亿|千|百)")
EXP_RE = re.compile(r"(?<![\w.])10\s*\^\s*\{?\s*[-−–]?\s*(\d{1,3})\s*\}?")
SCI_RE = re.compile(r"(?<![\w.])([-+]?\d+(?:\.\d+)?)[eE]([-+]?\d{1,3})(?![\w])")
UNIT_SCALE = {"million": 1e6, "billion": 1e9, "thousand": 1e3, "bn": 1e9, "mn": 1e6,
              "K": 1e3, "M": 1e6, "B": 1e9, "万": 1e4, "亿": 1e8, "千": 1e3, "百": 1e2}
ID_TOKEN_RE = re.compile(r"\b(?:NP|CAND|CANDIDATE|p|P|S|f|t|e)\d{1,6}\b")


def norm_ws(s):
    """只折叠空白，不做大小写/符号归一（用于展示与摘录）。"""
    return re.sub(r"\s+", " ", (s or "")).strip()


def norm_text(s, keep_case=False):
    """规范化：NFKC → 去软连字符 → 统一破折号/引号/连字 → 折叠空白。"""
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", str(s))
    for k, v in LIGATURES.items():
        s = s.replace(k, v)
    for ch in DASHES:
        s = s.replace(ch, "-")
    for k, v in QUOTES.items():
        s = s.replace(k, v)
    for ch in SOFT_HYPHEN:
        s = s.replace(ch, "")
    s = re.sub(r"\s+", " ", s).strip()
    return s if keep_case else s.lower()


def loose_key(s):
    """只保留字母数字：容忍 PDF 丢空格/丢连字符/标点差异。"""
    s = norm_text(s, keep_case=True)
    return re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]", "", s).lower()


def cjk_ratio(s):
    if not s:
        return 0.0
    cjk = len(CJK_RE.findall(s))
    alnum = len(re.findall(r"[A-Za-z0-9]", s))
    total = cjk + alnum
    return (cjk / total) if total else 0.0


def is_mostly_chinese(s, threshold=0.35):
    return cjk_ratio(s) >= threshold


# --------------------------------------------------------------- number tokens
def numeric_tokens(s):
    """返回 [(display_token, value_float)]。

    覆盖 4.5 million / 36M / 450万 / 3.5亿 / 1e-9 / 10^{-9} / 94.1%，
    以及共享量级写法 15.3/19.6 billion FLOPs → 15.3e9 与 19.6e9、
    0.5/0.7 million、5/7%（并列百分数各自成一个数值，不乘量级）。
    普通分数（1/2）与日期（2024/01）不按共享量级展开。
    编号型 token（NP001、CAND0001、p001、S1）不会命中：NUM_RE 用
    (?<![\\w.]) / (?![\\w]) 把「字母+数字」整体排除。
    """
    s = unicodedata.normalize("NFKC", s or "")
    out, spans = [], []

    def free(a, b):
        return all(b <= x or a >= y for x, y in spans)

    # 共享量级/百分号：先占 span，避免后面把其中一半当成裸数字
    for m in SLASH_SCALED_RE.finditer(s):
        if not free(m.start(), m.end()):
            continue
        unit = m.group(3)
        scale = 1.0 if unit == "%" else UNIT_SCALE.get(unit, 1.0)
        vals = []
        for g in (m.group(1), m.group(2)):
            try:
                vals.append(float(g.replace(",", "")))
            except ValueError:
                vals = []
                break
        if not vals:
            continue
        for g, v in zip((m.group(1), m.group(2)), vals):
            out.append((f"{g}%" if unit == "%" else f"{g} {unit}", v * scale))
        spans.append((m.start(), m.end()))
    for m in SCALED_RE.finditer(s):
        if not free(m.start(), m.end()):
            continue
        try:
            base = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        out.append((m.group(0).strip(), base * UNIT_SCALE.get(m.group(2), 1.0)))
        spans.append((m.start(), m.end()))
    for m in SCI_RE.finditer(s):
        if not free(m.start(), m.end()):
            continue
        try:
            out.append((m.group(0), float(m.group(1)) * (10 ** int(m.group(2)))))
            spans.append((m.start(), m.end()))
        except (ValueError, OverflowError):
            continue
    for m in EXP_RE.finditer(s):
        if not free(m.start(), m.end()):
            continue
        try:
            out.append((m.group(0), 10.0 ** (-int(m.group(1)))))
            spans.append((m.start(), m.end()))
        except (ValueError, OverflowError):
            pass
    for m in NUM_RE.finditer(s):
        if not free(m.start(), m.end()):
            continue
        tok = m.group(0)
        core = tok.replace(",", "").replace("%", "")
        try:
            out.append((tok, float(core)))
        except ValueError:
            continue
        spans.append((m.start(), m.end()))
    return out


def numeric_values(s):
    return {round(v, 9) for _, v in numeric_tokens(s)}


def fmt_num(f, raw=None):
    if raw and ("e" in raw.lower()):
        return raw.lower()
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    return f"{f:.9f}".rstrip("0").rstrip(".")


def numbers_in(s):
    return [fmt_num(v, raw=tok) for tok, v in numeric_tokens(s)]


ARXIV_VERSION_TAIL_RE = re.compile(r"[vV]\s*(\d{1,3})\s*$")


def arxiv_version_number(value):
    """从 '7' / 'v7' / 'arXiv:1706.03762v7' / '1706.03762v7' 解析版本号（int）。

    取不到（空、'arXiv:1706.03762'、'final'）返回 None——不猜版本。
    """
    s = str(value or "").strip()
    if not s:
        return None
    m = ARXIV_VERSION_TAIL_RE.search(s)
    if m:
        return int(m.group(1))
    if re.fullmatch(r"\d{1,3}", s):
        return int(s)
    return None


# ------------------------------------------------------------------ sentence
ABBREV = {"e.g.", "i.e.", "et al.", "fig.", "figs.", "eq.", "eqs.", "vs.", "dr.",
          "prof.", "approx.", "cf.", "ref.", "refs.", "sec.", "no.", "al.", "etc.",
          "mr.", "ms.", "st.", "inc.", "ltd.", "u.s.", "u.k."}
CLOSERS = "\"')]}\u201d\u2019\u300b\u300f\u300d\u3011"
OPENER_NEXT = "\"'([{\u201c\u2018\u300a\u300c\u300e\u3010"


def split_sentences(text):
    """句切分：返回 [{'text','start','end'}]，span 连续覆盖原文（不丢段落）。

    规则保守：句末标点 + 后续为大写/数字/中文/引号/文本结束才切；
    缩写、小数点、单字母首字母缩写不切；分号不切。
    """
    text = text or ""
    spans = []
    start = 0
    i = 0
    n = len(text)

    def last_word(seg):
        seg = seg.rstrip()
        m = re.search(r"([A-Za-z][A-Za-z. ]{0,12})$", seg)
        if not m:
            return ""
        w = m.group(1).lower().strip()
        if w.endswith("."):
            return w
        return w.split()[-1] if w.split() else ""

    while i < n:
        ch = text[i]
        if ch not in ".!?\u3002\uff01\uff1f":
            i += 1
            continue
        j = i + 1
        while j < n and text[j] in ".!?\u3002\uff01\uff1f":
            j += 1
        k = j
        while k < n and text[k] in CLOSERS:
            k += 1
        seg = text[start:k]
        if ch == ".":
            lw = last_word(seg)
            if lw in ABBREV or re.fullmatch(r"(?:[a-z]\.){1,3}", lw or ""):
                i = j
                continue
            if j < n and text[j].isdigit():      # 4.5 / 0.71
                i = j
                continue
        m = k
        while m < n and text[m].isspace():
            m += 1
        if m < n:
            nxt = text[m]
            if nxt.islower() and not CJK_RE.match(nxt):
                i = j
                continue
            if nxt not in OPENER_NEXT and not (nxt.isupper() or nxt.isdigit()
                                              or CJK_RE.match(nxt)):
                i = j
                continue
        piece = text[start:k]
        if piece.strip():
            spans.append({"text": piece.strip(), "start": start, "end": k})
        start = k
        i = k
    tail = text[start:]
    if tail.strip():
        spans.append({"text": tail.strip(), "start": start, "end": n})
    if not spans and text.strip():
        spans.append({"text": text.strip(), "start": 0, "end": n})
    return spans


def join_spans(text, spans):
    return "".join(text[s["start"]:s["end"]] for s in spans)


# --------------------------------------------------------------- anchor / quote
def anchor_index(paper):
    """pid/aid → {anchor, kind, page, page_end, sid, text}。只认解析器真实产出的锚点。"""
    idx = {}
    for p in (paper or {}).get("paragraphs") or []:
        idx[p["pid"]] = {"anchor": p["pid"], "kind": p.get("kind"),
                         "page": p.get("page"), "page_end": p.get("page_end"),
                         "sid": p.get("sid"), "text": p.get("text") or "",
                         "bbox": p.get("bbox")}
    for key, kind in (("figures", "figure"), ("tables", "table"),
                      ("equations", "equation")):
        for it in (paper or {}).get(key) or []:
            idx[it["aid"]] = {"anchor": it["aid"], "kind": kind,
                              "page": it.get("page"), "page_end": it.get("page"),
                              "sid": it.get("sid"),
                              "text": it.get("caption") or it.get("text") or "",
                              "bbox": it.get("bbox")}
    refs = (paper or {}).get("references") or {}
    if refs.get("sid"):
        idx[refs["sid"]] = {"anchor": refs["sid"], "kind": "references",
                            "page": None, "page_end": None, "sid": refs.get("sid"),
                            "text": " ".join(it.get("text", "")
                                             for it in refs.get("items") or []),
                            "bbox": None}
    return idx


def anchor_text(idx, aid):
    return (idx.get(aid) or {}).get("text") or ""


def quote_match(quote, text):
    """返回 exact / loose / fail。只针对单个锚点文本，不做多锚点拼接。"""
    q = norm_text(quote)
    if not q or len(q.strip()) < 1:
        return "fail"
    hay = norm_text(text)
    if not hay:
        return "fail"
    if q in hay:
        return "exact"
    qk, hk = loose_key(quote), loose_key(text)
    if qk and qk in hk:
        return "loose"
    return "fail"


def surface_match(surface, text):
    """表面形式匹配：exact / loose / prefix（英文词干近似）/ fail。

    prefix 用于 outperform / outperformed / outperforms 这类词形变化：
    逐词比较，surface 中长度≥4 的词只要在文本里有同前缀（前 4-6 字符）就算命中。
    """
    if not surface or not text:
        return "fail"
    if norm_text(surface) and norm_text(surface) in norm_text(text):
        return "exact"
    sk, tk = loose_key(surface), loose_key(text)
    if sk and sk in tk:
        return "loose"
    if is_mostly_chinese(surface):
        return "fail"
    words = [w for w in re.findall(r"[A-Za-z]{4,}", surface)]
    if not words:
        return "fail"
    toks = [w.lower() for w in re.findall(r"[A-Za-z]+", text)]
    hit = 0
    for w in words:
        n = 5 if len(w) >= 6 else 4
        pre = w.lower()[:n]
        if any(t.startswith(pre) for t in toks):
            hit += 1
    if hit == len(words):
        return "prefix"
    if hit and len(words) >= 2 and hit / len(words) >= 0.5:
        return "prefix"
    return "fail"


def sentence_count(s):
    return len([x for x in split_sentences(s) if x["text"].strip()])


def has_any_cue(text, cues, lower=True):
    t = norm_text(text) if lower else (text or "")
    for c in cues:
        if "..." in c:
            # 允许 "在...条件下" 这类占位写法：拆成首尾片段
            a, b = c.split("...", 1)
            if re.search(re.escape(a) + r".{0,40}" + re.escape(b), t):
                return c
            continue
        if c in t:
            return c
    return None


def strip_id_tokens(s):
    """把 NP001 / CAND0001 / p001 等编号抹掉，避免被当作科学数字或字面证据。"""
    return ID_TOKEN_RE.sub(" ", s or "")


# ------------------------------------------------------------------ predicates
def predicate_surfaces(pred):
    v = VOCAB.get(pred)
    return v[2] if v else []


def predicate_family(pred):
    v = VOCAB.get(pred)
    return v[0] if v else None


def triggered_predicates(text):
    """文本里命中了哪些受控 predicate（用于「并列多关系」机械检测）。"""
    t = norm_text(text)
    hits = []
    for pid, (_fam, _dir, surfaces, _defn) in VOCAB.items():
        for s in surfaces:
            if s in t:
                hits.append(pid)
                break
    return hits


# ------------------------------------------------------------------- json i/o
def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def load_jsonl(path):
    out = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    out.append({"_parse_error": line[:200]})
    except Exception:
        return []
    return out


def dump_json(path, obj):
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")


def dump_jsonl(path, rows):
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True,
                                separators=(",", ":")) + "\n")


def natural_id_key(item):
    m = re.match(r"^([A-Za-z]+)(\d+)$", str(item.get("id") or item.get("nanopub_id") or ""))
    if m:
        return (m.group(1), int(m.group(2)))
    return (str(item.get("id") or ""), 0)


# ------------------------------------------------------------------- TriG core
NP_NS = "http://www.nanopub.org/nschema#"
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS_NS = "http://www.w3.org/2000/01/rdf-schema#"
DCT_NS = "http://purl.org/dc/terms/"
PROV_NS = "http://www.w3.org/ns/prov#"
XSD_NS = "http://www.w3.org/2001/XMLSchema#"
LOCAL_NS = "https://w3id.org/np/local/"
VOCAB_NS = "https://w3id.org/np/local/vocab#"
IRI_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://[^\s<>\"{}|\\^`]+$")
DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
ARXIV_RE = re.compile(r"^\d{4}\.\d{4,5}$")
LITERAL_ESCAPES = {'\\': '\\\\', '"': '\\"', '\n': '\\n', '\r': '\\r', '\t': '\\t',
                   '\b': '\\b', '\f': '\\f'}


def slug(s, fallback="case"):
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(s or "")).strip("-.")
    return s or fallback


def np_iri(case_id, np_id):
    return f"{LOCAL_NS}{slug(case_id)}/{slug(np_id, 'NP')}"


def np_iris(case_id, np_id):
    n = np_iri(case_id, np_id)
    return {"np": n, "head": n + "#Head", "assertion": n + "#assertion",
            "provenance": n + "#provenance", "pubinfo": n + "#pubinfo"}


def escape_literal(s):
    out = []
    for ch in str(s if s is not None else ""):
        if ch in LITERAL_ESCAPES:
            out.append(LITERAL_ESCAPES[ch])
        elif ord(ch) < 0x20 or ord(ch) == 0x7f:
            out.append("\\u%04X" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def lit(s, dtype=None, lang=None):
    body = '"' + escape_literal(s) + '"'
    if lang:
        return body + "@" + lang
    if dtype:
        return body + "^^" + dtype
    return body


def valid_iri(s):
    return bool(s) and bool(IRI_RE.match(s)) and " " not in s


def _q(name):
    return "<" + name + ">"


def build_trig(nanopubs, source, case_id, generated_at, verification_status="unknown",
               local_note=True):
    """生成四图 TriG 文本（本地草稿）。返回 (text, structure_report, iri_map)。

    不计算 trusty URI、不注册 identifier；DOI/URL 已知时用真实 IRI，未知时只用 literal。
    """
    src = source or {}
    doi = clean_doi(src.get("doi") or "")
    url = (src.get("url") or "").strip()
    derived = None
    derived_kind = None
    if doi and DOI_RE.match(doi):
        derived = "https://doi.org/" + doi
        derived_kind = "doi"
    elif url and valid_iri(url):
        derived = url
        derived_kind = "url"
    prefixes = [
        ("np", NP_NS), ("rdf", RDF_NS), ("rdfs", RDFS_NS), ("dct", DCT_NS),
        ("prov", PROV_NS), ("xsd", XSD_NS), ("vocab", VOCAB_NS),
    ]
    L = ["# Local draft nanopublications — NOT registered, NO trusty URI computed.",
         "# Graph layout per https://nanopub.net/guidelines/working_draft/ (head/assertion/",
         "# provenance/pubinfo). Identifiers below are local and resolve to nothing.",
         "# Generated by export_nanopubs.py; verification_status=%s" % verification_status,
         ""]
    for p, ns in prefixes:
        L.append(f"@prefix {p}: <{ns}> .")
    L.append("")
    iri_map = []
    for np in nanopubs:
        np_id = str(np.get("id") or "NP")
        g = np_iris(case_id, np_id)
        N, H, A, P, I = g["np"], g["head"], g["assertion"], g["provenance"], g["pubinfo"]
        stmt = N + "#statement1"
        bn = re.sub(r"[^A-Za-z0-9]", "_", np_id) or "NP"
        s_bn, o_bn = "_:s_" + bn, "_:o_" + bn
        L.append("# " + "-" * 70)
        L.append(f"# {np_id}  claim_type={np.get('claim_type')}  "
                 f"polarity={np.get('polarity')}  modality={np.get('modality')}")
        L.append("")
        L.append(f"{_q(H)} {{")
        L.append(f"  {_q(N)} a np:Nanopublication ;")
        L.append(f"      np:hasAssertion {_q(A)} ;")
        L.append(f"      np:hasProvenance {_q(P)} ;")
        L.append(f"      np:hasPublicationInfo {_q(I)} .")
        L.append("}")
        L.append("")
        # assertion graph: rdf:Statement reification; unknown entities are labelled bnodes
        L.append(f"{_q(A)} {{")
        subj = np.get("subject") or {}
        obj = np.get("object") or {}
        s_lit = (subj.get("text") or "").strip()
        o_lit = (obj.get("text") or "").strip()
        pred = str(np.get("predicate") or "").strip()
        if pred in VOCAB:
            pred_tok = _q(VOCAB_NS + pred)
        else:
            # RDF 谓词必须是 IRI；未受控谓词也要保持图语法合法，同时在 literal 保留原字符串。
            pred_tok = _q(VOCAB_NS + "unregistered_" + slug(pred, "predicate"))
        stmt_lines = [
            f"  {_q(stmt)} a rdf:Statement",
            f"      rdf:subject {s_bn}",
            f"      rdf:predicate {pred_tok}",
            f"      rdf:object {o_bn}",
            f"      vocab:polarity {lit(np.get('polarity') or '')}",
            f"      vocab:modality {lit(np.get('modality') or '')}",
            f"      vocab:claimType {lit(np.get('claim_type') or '')}",
        ]
        if pred not in VOCAB and pred:
            stmt_lines.append(f"      vocab:predicateRaw {lit(pred)}")
        if np.get("assertion"):
            stmt_lines.append(f"      rdfs:label {lit(np.get('assertion'))}")
        quals = np.get("qualifiers") or {}
        for k in ("scope", "population", "comparator", "time", "location"):
            v = quals.get(k)
            if isinstance(v, str) and v.strip():
                stmt_lines.append(f"      vocab:{k} {lit(v.strip())}")
        for k in ("conditions", "units", "other"):
            vals = quals.get(k) or []
            if isinstance(vals, str):
                vals = [vals]
            for v in vals:
                if isinstance(v, (str, int, float)) and str(v).strip():
                    key = {"conditions": "condition", "units": "unit",
                           "other": "other"}[k]
                    stmt_lines.append(f"      vocab:{key} {lit(v)}")
        if np.get("predicate_surface"):
            stmt_lines.append(f"      vocab:predicateSurface {lit(np.get('predicate_surface'))}")
        for ev in np.get("evidence") or []:
            stmt_lines.append(f"      vocab:evidenceAnchor {lit(str(ev.get('anchor_id') or ''))}")
        L.append(" ;\n".join(stmt_lines) + " .")
        L.append(f"  {s_bn} a vocab:UnknownEntity ; rdfs:label {lit(s_lit)} .")
        L.append(f"  {o_bn} a vocab:UnknownEntity ; rdfs:label {lit(o_lit)} .")
        L.append("}")
        L.append("")
        # provenance graph: MUST reference assertion A
        L.append(f"{_q(P)} {{")
        plines = []
        if derived:
            plines.append(f"  {_q(A)} prov:wasDerivedFrom {_q(derived)} .")
        else:
            plines.append(f"  {_q(A)} prov:wasDerivedFrom "
                          f"{lit('sha256:' + str(src.get('sha256') or '') + ' ' + str(src.get('title') or ''))} .")
        plines.append(f"  {_q(A)} prov:generatedAtTime {lit(generated_at, 'xsd:dateTime')} .")
        plines.append(f"  {_q(A)} prov:wasAttributedTo {_q(N + '#source')} .")
        plines.append(f"  {_q(N + '#source')} rdfs:label {lit(src.get('title') or '')} ;")
        plines.append(f"      prov:value {lit('sha256:' + str(src.get('sha256') or ''))} .")
        plines.append(f"  {_q(N + '#source')} vocab:caseId {lit(str(case_id or ''))} .")
        if src.get("arxiv"):
            plines.append(f"  {_q(N + '#source')} vocab:arxiv {lit(str(src.get('arxiv')))} .")
        if src.get("version"):
            plines.append(f"  {_q(N + '#source')} vocab:version {lit(str(src.get('version')))} .")
        L.extend(plines)
        L.append("}")
        L.append("")
        # pubinfo graph: MUST reference N; creator (not in provenance) per spec
        L.append(f"{_q(I)} {{")
        L.append(f"  {_q(N)} dct:creator {_q(N + '#extractor')} ;")
        L.append(f"      dct:created {lit(generated_at, 'xsd:dateTime')} ;")
        L.append(f"      dct:source {lit(str(src.get('source_id') or 'SRC1'))} .")
        L.append(f"  {_q(N + '#extractor')} a prov:SoftwareAgent ;")
        L.append(f"      rdfs:label {lit('agent_assertion_extraction (deterministic exporter)')} .")
        if np.get("derived_from"):
            L.append(f"  {_q(N + '#extractor')} vocab:derivedFrom "
                     f"{lit(', '.join(str(x) for x in np.get('derived_from') or []))} .")
        L.append("}")
        L.append("")
        iri_map.append({"id": np_id, "N": N, "H": H, "A": A, "P": P, "I": I,
                        "derived_from_iri": derived, "derived_kind": derived_kind})
    text = "\n".join(L).rstrip() + "\n"
    report = check_trig(text)
    return text, report, iri_map


def clean_doi(raw):
    s = (raw or "").strip()
    s = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", s, flags=re.I)
    return s.rstrip(".,;:\uff0c\u3002\uff1b\uff1a)\\]}>'\"\u201d\u2019")


# --------------------------------------------------- minimal deterministic TriG
class TrigParseError(Exception):
    pass


_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>\#[^\n]*)
  | (?P<iri><[^<>"{}|^`\\]*>)
  | (?P<bnode>_:[A-Za-z][A-Za-z0-9_]*)
  | (?P<literal>"(?:[^"\\]|\\.)*"(?:@[A-Za-z-]+|\^\^<[^>]*>|\^\^[A-Za-z][\w-]*:[^\s;,.)}]*)?)
  | (?P<prefix>@prefix\s+[A-Za-z][\w-]*:\s*<[^>]*>\s*\.)
  | (?P<base>@base\s+<[^>]*>\s*\.)
  | (?P<pname>[A-Za-z][\w-]*:[A-Za-z0-9_.%\-]*)
  | (?P<a>a(?=[\s;,.)}]))
  | (?P<punct>[{};,.\[\]()])
""", re.X)


def _unescape_literal(raw):
    body = raw[1:raw.rfind('"')]
    out = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            mp = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f",
                  '"': '"', "\\": "\\", "/": "/"}
            if nxt in mp:
                out.append(mp[nxt])
                i += 2
            elif nxt == "u" and i + 5 < len(body):
                try:
                    out.append(chr(int(body[i + 2:i + 6], 16)))
                    i += 6
                except ValueError:
                    out.append("\\u")
                    i += 2
            else:
                out.append(nxt)
                i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _tokenize_trig(text):
    toks = []
    pos = 0
    n = len(text)
    prefixes = {}
    while pos < n:
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise TrigParseError("无法识别的字符 @%d: %r" % (pos, text[pos:pos + 30]))
        pos = m.end()
        kind = m.lastgroup
        val = m.group(0)
        if kind in ("ws", "comment"):
            continue
        if kind == "prefix":
            pm = re.match(r"@prefix\s+([A-Za-z][\w-]*):\s*<([^>]*)>", val)
            prefixes[pm.group(1)] = pm.group(2)
            continue
        if kind == "base":
            continue
        if kind == "pname":
            pre, local = val.split(":", 1)
            if pre not in prefixes:
                raise TrigParseError("未声明的前缀 %r" % pre)
            toks.append(("iri", prefixes[pre] + local))
            continue
        if kind == "iri":
            toks.append(("iri", val[1:-1]))
            continue
        if kind == "literal":
            dtype = None
            lang = None
            tail = val[val.rfind('"') + 1:]
            if tail.startswith("@"):
                lang = tail[1:]
            elif tail.startswith("^^"):
                t = tail[2:]
                if t.startswith("<"):
                    dtype = t[1:-1]
                else:
                    pre, local = t.split(":", 1)
                    if pre not in prefixes:
                        raise TrigParseError("literal 类型前缀未声明 %r" % pre)
                    dtype = prefixes[pre] + local
            toks.append(("literal", (_unescape_literal(val), dtype, lang)))
            continue
        if kind == "bnode":
            toks.append(("bnode", val))
            continue
        if kind == "a":
            toks.append(("iri", RDF_NS + "type"))
            continue
        if kind == "punct":
            toks.append(("punct", val))
            continue
        raise TrigParseError("未知 token %r" % val)
    return toks


def parse_trig(text):
    """极简 TriG 解析：只支持本工具生成/核验所需的子集。

    返回 quads: [{'g','s','p','o'}]，term 为 ('iri'|'bnode'|'literal', value, extra)
    或 graph 名。默认图用 'DEFAULT'。
    """
    toks = _tokenize_trig(text)
    quads = []
    i = 0
    n = len(toks)

    def term(tok):
        k, v = tok
        if k == "literal":
            return ("literal", v[0], {"dtype": v[1], "lang": v[2]})
        return (k, v, {})

    def peek():
        return toks[i] if i < n else None

    while i < n:
        k, v = toks[i]
        if k in ("iri", "bnode") and i + 1 < n and toks[i + 1] == ("punct", "{"):
            g = v
            i += 2
        else:
            g = "DEFAULT"
        # graph body: repeated subject + predicate/object lists, separated by .
        while i < n:
            if toks[i] == ("punct", "}"):
                i += 1
                break
            if toks[i][0] not in ("iri", "bnode"):
                raise TrigParseError("期望主语 IRI/bnode @token %d: %r" % (i, toks[i]))
            s = term(toks[i])
            i += 1
            while True:
                if i >= n or toks[i][0] != "iri":
                    raise TrigParseError("期望谓词 @token %d" % i)
                p = term(toks[i])
                i += 1
                while True:
                    if i >= n:
                        raise TrigParseError("对象缺失")
                    o = term(toks[i])
                    i += 1
                    quads.append({"g": g, "s": s, "p": p, "o": o})
                    if i < n and toks[i] == ("punct", ","):
                        i += 1
                        continue
                    break
                if i < n and toks[i] == ("punct", ";"):
                    i += 1
                    if i < n and toks[i] in (("punct", "."), ("punct", "}")):
                        break
                    continue
                break
            if i < n and toks[i] == ("punct", "."):
                i += 1
                continue
            if i < n and toks[i] == ("punct", "}"):
                continue
            raise TrigParseError("triple 未以 . 结束 @token %d" % i)
        if g == "DEFAULT":
            continue
    return quads


def check_trig(text, expect_local_base=True):
    """官方 working draft 的四图十条 well-formedness（本地确定性核验，支持多 NP）。

    返回 {ok, checks:[{id,name,ok,detail}], counts, iris, all_iris}
    """
    checks = []

    def add(cid, name, ok, detail=""):
        checks.append({"id": cid, "name": name, "ok": bool(ok), "detail": detail})

    try:
        quads = parse_trig(text)
    except TrigParseError as exc:
        add("T00", "TriG 可解析", False, str(exc))
        return {"ok": False, "checks": checks, "quads": 0,
                "error": "trig_parse_failed"}
    NP_TYPE = (RDF_NS + "type", NP_NS + "Nanopublication")
    heads = {}
    for q in quads:
        if q["p"][1] == NP_TYPE[0] and q["o"][1] == NP_TYPE[1] \
                and q["p"][0] == "iri" and q["o"][0] == "iri":
            heads.setdefault(q["g"], []).append(q["s"][1])
    infos = []
    for H, subs in heads.items():
        N = subs[0]
        info = {"H": H, "N": N, "type_count": len(subs),
                "N_distinct": len(set(subs))}
        for pred, key in (("hasAssertion", "A"), ("hasProvenance", "P"),
                          ("hasPublicationInfo", "I")):
            hits = [q for q in quads if q["g"] == H and q["s"][1] == N
                    and q["p"][1] == NP_NS + pred]
            info[key] = hits[0]["o"][1] if (len(hits) == 1 and hits[0]["o"][0] == "iri") else None
            info[key + "_hits"] = hits
        infos.append(info)
    first = infos[0] if infos else {"N": None, "H": None, "A": None, "P": None, "I": None}
    gset = {q["g"] for q in quads}
    declared = set()
    for info in infos:
        declared.update(x for x in (info["H"], info["A"], info["P"], info["I"]) if x)
    unknown = sorted(gset - declared)
    add("T01", "所有 triple 只在 H/A/P/I 四图内（无默认图/未知图）",
        bool(quads) and "DEFAULT" not in gset and not unknown and bool(infos),
        "nanopubs=%d unknown=%s" % (len(infos), unknown[:3]))
    add("T02", "每个 head 图恰有一条 [N] rdf:type np:Nanopublication",
        bool(infos) and all(i["type_count"] == 1 and i["N_distinct"] == 1 for i in infos),
        "nps=%d bad=%s" % (len(infos), [i["N"] for i in infos
                                        if i["type_count"] != 1 or i["N_distinct"] != 1][:3]))
    for cid, key, pred in (("T03", "A", "hasAssertion"),
                           ("T04", "P", "hasProvenance"),
                           ("T05", "I", "hasPublicationInfo")):
        bad = [i["N"] for i in infos if i[key] is None]
        add(cid, "每个 head 图恰有一条 [N] np:%s [%s]" % (pred, key), bool(infos) and not bad,
            "bad=%s" % bad[:3])
    five_ok, five_detail = bool(infos), []
    for i in infos:
        five = [i["N"], i["H"], i["A"], i["P"], i["I"]]
        if len(set(x for x in five if x)) != 5:
            five_detail.append("%s:%s" % (i["N"], [x for x in five if not x]))
    add("T06", "N/H/A/P/I 五个 URI 互不相同", five_ok and not five_detail,
        "bad=%s" % five_detail[:3])
    add("T07", "N/H/A/P/I 都是合法绝对 IRI",
        bool(infos) and all(all(x and valid_iri(x) for x in (i["N"], i["H"], i["A"], i["P"], i["I"]))
                            for i in infos))
    ref_a = bool(infos) and all(
        any(q["g"] == i["P"] and (q["s"][1] == i["A"] or
                                  (q["o"][0] in ("iri", "bnode") and q["o"][1] == i["A"]))
            for q in quads) for i in infos)
    add("T08", "provenance 图至少有一处引用 assertion [A]", ref_a)
    ref_n = bool(infos) and all(
        any(q["g"] == i["I"] and (q["s"][1] == i["N"] or
                                  (q["o"][0] in ("iri", "bnode") and q["o"][1] == i["N"]))
            for q in quads) for i in infos)
    add("T09", "pubinfo 图至少有一处引用 nanopublication [N]", ref_n)
    complete = all(q["s"][0] in ("iri", "bnode") and q["p"][0] == "iri"
                   and q["o"][0] in ("iri", "bnode", "literal") for q in quads)
    t10_bad = []
    for i in infos:
        has = lambda g: bool(g) and any(q["g"] == g for q in quads)
        creator = any(q["g"] == i["I"] and q["s"][1] == i["N"]
                      and q["p"][1] == DCT_NS + "creator" for q in quads)
        if not (has(i["A"]) and has(i["P"]) and has(i["I"]) and creator):
            t10_bad.append(i["N"])
    add("T10", "A/P/I 非空、triple 完整，且每个 pubinfo 有 N dct:creator",
        bool(infos) and complete and not t10_bad, "bad=%s" % t10_bad[:3])
    iris = {k: first.get(k) for k in ("N", "H", "A", "P", "I")}
    return {"ok": all(c["ok"] for c in checks), "checks": checks,
            "counts": {"quads": len(quads), "graphs": len(gset),
                       "nanopublications": len(infos)},
            "iris": iris,
            "all_iris": [{k: i.get(k) for k in ("N", "H", "A", "P", "I")} for i in infos]}


def triangulate_ok(report):
    return bool(report and report.get("ok"))


# ---------------------------------------------------------------- misc helpers
def load_work(work):
    return {
        "paper": load_json(os.path.join(work, "paper.json")),
        "nanopubs": load_json(os.path.join(work, "nanopubs.json")),
        "verification": load_json(os.path.join(work, "verification.json")),
        "anchors_csv": os.path.join(work, "anchors.csv"),
    }


def candidate_anchor_map(candidates):
    """candidate_id → anchor_id（用于 source_candidate_id/derived_from 落地检查）。"""
    return {c.get("candidate_id"): c for c in candidates or []
            if isinstance(c, dict) and c.get("candidate_id")}


def section_lookup(paper):
    return {s["sid"]: s for s in (paper or {}).get("sections") or []}


def effective_role(paper, sid):
    """子章节 role=other 时继承父章节 role（3.2.1 属于 method）。"""
    by = section_lookup(paper)
    seen = set()
    cur = by.get(sid)
    while cur and cur["sid"] not in seen:
        seen.add(cur["sid"])
        if cur.get("role") and cur["role"] != "other":
            return cur["role"]
        cur = by.get(cur.get("parent")) if cur.get("parent") else None
    return "other"


def paper_norm_join(paper):
    return " ".join(norm_ws(p.get("text")) for p in (paper or {}).get("paragraphs") or [])


def now_iso():
    import datetime as dt
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
