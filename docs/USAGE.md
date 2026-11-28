# USAGE — 操作手册（nanopublication-claims 1.0.0）

面向"第一次拿这个 Skill 跑一篇论文"的人（或 Agent）。按顺序照做即可产出
`/app/output/result.json` + 断言/证据/来源三类可解析工件。

---

## 1. 环境与输入

| 项 | 要求 |
|---|---|
| 运行目录 | Skill 在 `/skills/weekly-skill`；输入 `/input`；工作区 `/app/work`；输出 `/app/output` |
| Python | ≥3.9（只用标准库 + 可选 PDF 库；`.docx` 走 `zipfile`，无需额外依赖） |
| PDF 后端 | `pymupdf`（首选）/ `pdfplumber` / `pypdf`，装一个即可；都没有时 PDF 会如实失败 |
| OCR（可选） | `tesseract` 或 `pymupdf` 自带 OCR；扫描件才需要 |
| 网络 | 不需要。DOI/arXiv 只做格式核验 |
| 模型 | 本 Skill 不调用模型 API；由调用它的 Agent 提供读写能力 |

输入文件（只读，不要修改）：

```
/input/case.json     # case_id、source{}、coverage{}、可能含 output_contract.fields
/input/task.md       # 本题要抽什么
/input/<材料>        # 实际 PDF / .docx / md / txt / html / tex
```

- 材料定位顺序：**`case.json` 显式声明的材料优先**（给了 `source.material_path` 或材料清单就按它解析），
  没有声明时才扫描目录里的可解析文件；两者都拿不到时按异常处理（见第 8 节），不靠文件名猜论文。
- `.docx` 用标准库 `zipfile` 离线抽正文（不联网、不调 Office）；复杂排版、文本框、公式图会丢，需在
  `uncertainties` 说明。

`case.json` 的关键字段（与输出契约同名同义）：

```json
{"schema": "nanopublication/input/v1", "case_id": "case-xxx",
 "source": {"source_id": "...", "title": "...", "authors": ["..."], "year": 2024,
            "version": "v1", "version_type": "preprint", "doi": null, "arxiv": "2401.01234",
            "url": "...", "venue": "arXiv", "material_path": "/input/paper.pdf", "sha256": "..."},
 "coverage": {"scope": "full_text", "included_sections": ["..."], "excluded_sections": ["References"], "reason": "..."},
 "nanopublications": [], "conflicts": [], "uncertainties": [],
 "status": "success", "status_reason": ""}
```

- `nanopublications` 在输入侧通常为空数组（表示待生成）；若给了条目，只当范围提示，**不得直接抄成结果**。
- `source.sha256` 若已给，就以它为准；若没给，用自己的 `sha256` 计算并在 `uncertainties` 里说明来源。

---

## 2. 命令表

所有命令都可以加 `--help` 看完整参数。

| 步骤 | 命令 | 产出 | 耗时（20 页内） |
|---|---|---|---|
| ① 解析 | `python3 scripts/parse_paper.py --input /input --out /app/work` | `paper.json` `digest.md` `full.md` `anchors.csv` `parse_summary.json` | 1–3 s |
| ② 候选 | `python3 scripts/make_candidates.py --work /app/work` | `candidates.jsonl` `candidates.md` | <1 s |
| ③ 写断言 | （Agent 写）`/app/work/nanopubs.json` | `nanopubs.json` | 主要 token 花在这里 |
| ④ 核验 | `python3 scripts/verify_nanopubs.py --work /app/work` | `verification.json` `verify_report.md` | <1 s |
| ⑤ 导出 | `python3 scripts/export_nanopubs.py --work /app/work --out /app/output --case /input/case.json` | `nanopublications.jsonl` `claims.csv` `evidence.csv` `provenance.json` `nanopublications.trig` `report.md` | <1 s |
| ⑥ 组装 | `python3 scripts/assemble_result.py --work /app/work --out /app/output --case /input/case.json` | `result.json` `result.md` `artifacts_manifest.json` | <1 s |

常用可选参数：

```bash
# 只抽前 8 页（长文/预算紧张）
python3 scripts/parse_paper.py --input /input --out /app/work --max-pages 8
# 强制开 OCR（扫描件，后端已装）
python3 scripts/parse_paper.py --input /input --out /app/work --ocr on
# 直接指定文本材料（避免多文件目录被误选）
python3 scripts/parse_paper.py --input /input --out /app/work --text /input/paper.md
# 只让核验器打 JSON 摘要到 stdout（脚本化判断）
python3 scripts/verify_nanopubs.py --work /app/work --json
```

退出码：`verify_nanopubs.py` → `0`=pass、`1`=partial（有 major 失败）、`2`=fail（有 blocking 失败或输入不可解析）。
`export_nanopubs.py` 在 TriG 结构核验不过时退出码非 0，但 JSON/JSONL 仍会写出。

---

## 3. 一次完整运行（含决策点）

### 步骤 0：读边界

```bash
python3 - <<'PY'
import json
c = json.load(open('/input/case.json', encoding='utf-8'))
print('case_id:', c.get('case_id'))
print('source:', {k: c.get('source', {}).get(k) for k in ('title','year','version','doi','arxiv','material_path','sha256')})
print('coverage:', c.get('coverage'))
print('contract:', (c.get('output_contract') or {}).get('fields'))
PY
```

决策点：`coverage.scope` 是 `sections:a-b` 就只抽这几节；是 `full_text` 也按"承载关系/数值/条件"的句子抽，
不逐句翻译。`output_contract.fields` 决定 `result.json` 里必须出现哪些块——记下来，最后逐项核对。

### 步骤 1：解析并判断解析质量

看 `parse_summary.json`：

```json
{"status":"ok","pages":15,"backend":"pymupdf","sections":24,"paragraphs":316,
 "figures":3,"tables":2,"equations":11,"uncertainties":2,"seconds":1.3}
```

| 现象 | 判断 | 动作 |
|---|---|---|
| `paragraphs` = 0 | 无文字层 / 扫描件 | `--ocr on` 重试；仍为 0 → `failed` + 原因，不写断言 |
| `backend` = `none` | PDF 不可解析（加密/损坏） | `failed`；请无密码版本 |
| `sections` 只有 1–2 而原文有十余节 | 标题样式异常 | 以 `full.md` 的实际结构为准，在 `uncertainties` 记一条 |
| `uncertainties` 有 `columns` / `ocr` 等 | 版面或 OCR 质量受限 | 保留在最终 `uncertainties` 里，别删 |

### 步骤 2：先读 digest，再读候选

`digest.md` 是地图（章节 + 摘要 + 图表清单 + 各节首末段），`candidates.md` 是原料（每行一个候选句：
`CAND0031 [p007 p.1] 原句…`）。**不要先通读 full.md**——预算不够；只在候选句上下文不足时按行区间补读
`full.md`（每段前有 `<!-- p045 p.3 body -->`）。

### 步骤 3：写 `nanopubs.json`（骨架先落盘）

照 `resources/nanopubs_template.json` 的字段写；字段含义见 `resources/field_dictionary.json`；
锚点与 quote 规则见 `resources/anchor_spec.md`。

推荐的落盘节奏（900 秒预算下的关键）：

1. 先写 5–8 条最确定的（摘要的方法/数据/主结果），**立刻存盘**，跑一次 ④。
2. 再按 `coverage` 补方法与结果细节（每条带条件与比较项）。
3. 再补定义、背景、限制、假设（这几类最容易被忽略，也最能拉开差距）。
4. 最后处理冲突与不确定项（`conflicts[]`、`uncertainties[]`），并回填 `status`。

一条断言的最小完整形态：

```json
{"id": "NP008",
 "assertion": "在 900 张图的留出测试集上，SteelMesh-Net 的 top-1 准确率比 ResNet-18 高 1.3 个百分点",
 "claim_type": "result", "source_candidate_id": "CAND0028", "derived_from": ["CAND0028"],
 "subject": {"text": "SteelMesh-Net", "id": "local:steelmesh_net"},
 "predicate": "outperforms", "predicate_surface": "outperforms ... by 1.3 accuracy points",
 "object": {"text": "ResNet-18", "id": "local:resnet18"},
 "qualifiers": {"scope": "held-out test split of 900 maps", "population": null,
                "conditions": null, "comparator": "ResNet-18", "time": null,
                "location": null, "units": "accuracy points", "other": null},
 "polarity": "affirm", "modality": "asserted",
 "evidence": [{"anchor_id": "p007", "page": 1,
               "quote": "On the held-out test split of 900 maps, SteelMesh-Net outperforms ResNet-18 by 1.3 accuracy points.",
               "support": "direct",
               "covers": ["subject", "predicate", "object", "qualifier"],
               "why_not_shorter": "再短会丢掉 900 张图的评测集限定",
               "fig_table_ref": null}],
 "provenance": {"source_id": "src:wafer-steelmesh-2025", "material_sha256": "<sha256>",
                "extraction": "agent_assertion_extraction"},
 "confidence": {"level": "high", "basis": "text_explicit",
                "reason": "正文直接给出 1.3 个百分点且同句给出对比模型"},
 "status": "asserted", "conflict_group": null, "dup_of": null}
```

### 步骤 4：核验与修复循环

```bash
python3 scripts/verify_nanopubs.py --work /app/work    # 看退出码
```

读 `verify_report.md`（人读）或 `verification.json`（机器）。修复优先级：

| 级别 | 检查项 | 处理 |
|---|---|---|
| blocking | V01–V07、V12、V18、V19、V23、V24 | 必须修完才谈 success |
| major | V08–V11、V13–V17、V20–V22 | 尽量修；修不完 → `status="partial"` + `status_reason` |
| minor | 提示项 | 记进 `uncertainties` 或忽略 |

常见循环（每轮 1 次核验 + 改 3–8 条）：

1. V05/V06 锚点/页码错 → 打开 `anchors.csv` 找正确锚点，重抄 quote。
2. V07 quote 不是子串 → 多半是改了标点/大小写/把 `×` 写成 `x`；回原文逐字复制。
3. V10 数字对不上 → 数字要么来自 quote，要么删；不要写"约""大概"来掩盖。
4. V12 predicate 不在表内 → 换 18 个之一；「影响/促进」这类词先落到 `associated_with` 或 `status="uncertain"`。
5. V18 相关被写成因果 → 改 `correlates_with`/`associated_with`，或补一条 `causes`+`negate` 表示原文否认因果。
6. V23 success 但空断言 → 改 `partial`，或补齐断言。

### 步骤 5：导出与组装

```bash
python3 scripts/export_nanopubs.py --work /app/work --out /app/output --case /input/case.json
python3 scripts/assemble_result.py --work /app/work --out /app/output --case /input/case.json
```

`export_nanopubs.py` 另做 TriG 四图核验（T01–T10，结果落在 `provenance.json.trig_wellformedness`）：
四图 = head / assertion / provenance / publication info；五个 URI 互异；provenance 引用 assertion；
publication info 引用 head。TriG 是推荐序列化，不是 MUST；JSON 仍是主入口。

`assemble_result.py` 会：合并 `case.json` 的 `case_id`、`source`、`coverage`；把断言数组与冲突/不确定项写进
`result.json`；生成 `contract_mapping`（合同字段 → 实际填了什么、是否满足）；写 `artifacts_manifest.json`
（每个产物的 sha256 + 计数）。`--case` 为空时从 `paper.json.case` 兜底。

---

## 4. 输出怎么读

| 文件 | 读者 | 内容 |
|---|---|---|
| `result.json` | 机器/评审 | 契约字段：`schema` `case_id` `source{}` `coverage{}` `nanopublications[]` `conflicts[]` `uncertainties[]` `status` `status_reason`；另有 `output_contract`（回显）、`contract_mapping`（逐字段落点）、`contract_invalid_fields[]`（合同字段名无效/重名时才非空）、`verification` / `verification_summary`、`claims` / `evidence_index` / `counts`、`provenance`、`answer` / `report`、`next_actions` / `handoff` / `takeover`（= `handoff.takeover` 的顶层镜像）、`change_log` |
| `nanopublications.jsonl` | 下游流水线 | 一行一条断言（完整字段，UTF-8，`ensure_ascii=False`，按 id 稳定排序） |
| `claims.csv` | 表格工具 | `id,assertion,claim_type,predicate,polarity,modality,confidence,status` |
| `evidence.csv` | 复核 | `id,anchor_id,page,support,covers,quote`（一条证据一行） |
| `provenance.json` | 追溯 | 来源聚合 + TriG 结构核验结果 + 未注册声明 |
| `nanopublications.trig` | RDF 工具 | 四图草稿（本地标识，未签名） |
| `report.md` / `result.md` | 人 | 概览、统计、不确定项、逐条断言 + 证据 |
| `verification.json` / `verify_report.md` | 复核 | V01–V24 逐项结果、metrics、机器可判/需人工 |
| `artifacts_manifest.json` | 审计 | 产物清单 + sha256 |

`result.json` 里三个来源块别混：

| 键 | 是什么 | 谁读 |
|---|---|---|
| `source{}` | **契约书目对象**（12 字段：source_id/title/authors/year/version/version_type/doi/arxiv/url/venue/material_path/sha256） | 评审按合同取；与 `case.json` 的形状一致 |
| `source_metadata{}` | 解析 + Agent 合并后的**元数据全集**（多出 `doi_source` / `year_source` / `arxiv_version` / `copyright_year` 等溯源字段，`coverage` 也嵌在这里） | 需要查「这个年份是从哪来的」时用 |
| `sources{}` | **输入文件与解析后端**（`input_files`、`sha256`、`pages`、`backend`、`layout`、`task_source`） | 复核「解析读的是哪个文件、用哪个后端、几栏」时用 |

`verification.json` 顶层键：`schema, generated_at, case_id, status, blocking_failures[], major_failures[],
minor_failures[], checks[], metrics{}, overall{}, machine_decidable[], human_review[], advice[], counts{}`。

---

## 5. 预算与批处理

- 评测预算 64 次模型请求 / 900 秒 / 单次 16384 tokens。正常单篇可在 6–12 次请求内完成一版
  （1 次读 digest + 1 次读候选 + 3–8 次写/修 + 2 次核验）。
- 批处理（多个 case 顺序跑）：每个 case 用独立 `--out` 子目录，**不要共用一个 `/app/work`**，
  否则 `paper.json`/`nanopubs.json` 会互相覆盖。
- 长论文：`--max-pages` 截取 + `coverage.reason` 说明截断；不要静默只抽前半篇。

```bash
for d in /input/case*; do
  W=/app/work/$(basename "$d"); O=/app/output/$(basename "$d")
  python3 scripts/parse_paper.py --input "$d" --out "$W"
  python3 scripts/make_candidates.py --work "$W"
  # ...写 $W/nanopubs.json...
  python3 scripts/verify_nanopubs.py --work "$W"
  python3 scripts/export_nanopubs.py --work "$W" --out "$O" --case "$d/case.json"
  python3 scripts/assemble_result.py --work "$W" --out "$O" --case "$d/case.json"
done
```

---

## 6. 合同字段怎么落地

`result.json` 必须保留 `case_id` 与 `output_contract` 要求的全部字段。`output_contract.fields` 常见取值与
本 Skill 的落点：

| 合同字段 | 落点 |
|---|---|
| `nanopublications` / `claims` | `result.nanopublications[]`（完整字段） |
| `evidence` | 每条断言的 `evidence[]`，另导出 `evidence.csv` |
| `provenance` / `sources` | `result.source` + 每条 `provenance`，另导出 `provenance.json` |
| `coverage` | `result.coverage`（含 `included/excluded_sections`） |
| `conflicts` | `result.conflicts[]` |
| `uncertainties` | `result.uncertainties[]` |
| `status` / `status_reason` | 同名顶层字段 |

`output_contract.fields` 允许两种形态：`["nanopublications", ...]`（字符串列表）或
`[{"name": "nanopublications", "required": true}, ...]`（对象列表，按 `name`/`field`/`id`/`key`/`property` 取名）。
对象形态里取不到有效名、或与别的字段重名时，该条写进 `result.contract_invalid_fields[]`（正常为空数组），
**不会**把整段对象当成字段名、也不会静默留空或伪造字段：非法条目逐条记进 `contract_invalid_fields[]`
（`{index, entry, why}`），`artifacts_manifest.contract_invalid_fields` 给出计数；成功与否仍由核验与导出决定，
但 `contract_mapping["_invalid_fields"].satisfied=false` 就是"合同未完全满足"的可查证据。

合同里有本 Skill 不产出的字段时：在 `contract_mapping` 写 `satisfied:false` + 原因 + 替代落点，
**不静默留空**，并把 `status` 降为 `partial`。

---

## 7. 故障排查

| 症状 | 原因 | 处置 |
|---|---|---|
| `parse_paper.py` 报找不到材料 | `--input` 指向的目录没有可解析文件 | 用 `--text` 指定具体文件；确认扩展名 |
| 段落数远小于预期 | 纯图片 PDF / 版面异常 | 看 `parse_summary.backend`；`--ocr on`；仍失败按第 8 节异常处理 |
| `verify_nanopubs.py` 退出码 2 且 V01 失败 | `nanopubs.json` 不是合法 JSON / 顶层缺键 | 用 `python3 -m json.tool` 定位；照模板补齐顶层键 |
| V07 反复失败 | quote 含换行/特殊字符 | 用一段不带换行的原文；必要时缩短到单句 |
| `export` 报 TriG 核验失败 | 四图 URI 冲突或空图 | 看 `provenance.json.trig_wellformedness.checks` 的 Txx |
| `result.json` 缺合同字段 | 合同字段名与产出块不对应 | 在 `contract_mapping` 说明，并检查 `assemble_result.py` 的映射日志 |

---

## 8. 异常输入的处理口径（与本 Skill 的诚实要求一致）

| 输入异常 | 输出口径 |
|---|---|
| 扫描件/无文字层、OCR 也不可用 | `status="failed"`，`status_reason` 写"无文字层，OCR 后端不可用"；`nanopublications: []`；保留 `paper.json`、`digest.md` 供人工接管 |
| 材料缺页/残缺 | `status="partial"`；`coverage.excluded_sections` 或 `uncertainties` 说明缺哪部分 |
| 多个材料文件 | 只对主材料抽断言；其余写进 `uncertainties.kind="ambiguous_scope"` |
| 材料内部数字/结论冲突 | `conflicts[]` + 涉事断言 `status="conflicted"`；不擅自选边 |
| 字段缺失（DOI/年份/作者） | 写 `null` + `uncertainties.kind="missing_field"` |
| 论文语言非中英 | `assertion` 用任务/用户指定的语言；未指定时用中文释义，quote 保留原文语言，术语给原文+译名 |

详见 `docs/QA.md`（核验口径）与 `docs/LIMITS.md`（能力边界）。
