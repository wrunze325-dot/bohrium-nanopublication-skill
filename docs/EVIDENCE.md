# EVIDENCE — v5 证据卡（基线 122440 的实测证据；本机验证，不是平台分数）

本文件把基线 122440（`work/full_release`，32 文件）与 v5 包（37 文件 = 32 + 5 个证据文件，SKILL/scripts 与基线逐字节相同）**已经实际跑出来的证据**逐项钉到「产物路径 + 命令」上，供复核者/审计者回查。
口径先写清楚：

- 以下全部是**本机本地验证**：没有提交任何平台、没有调用评测接口、没有跑分与排名。
- `mechanical_ratio` 是 Skill 自带核验的机械比率（锚点解析/引文保真/数字出处/字面出现/受控谓词/置信度合规），
  **不是断言为真的概率，也不是平台分数**。
- 示例论文（`examples/sample_source.md`）是**合成**的；真实材料是两篇公开 arXiv 论文。
- 本次 v5 重跑的自测/示例产物在 `work/v5_validate/` 下；真实材料/幂等卡片沿用基线 122440 的 `work/v4_validate/` 产物（v5 的 SKILL 与 scripts 逐字节相同，未重跑）；包内另带 `tests/selftest_report.json` 快照。

## 证据等级

| 等级 | 含义 | 本包是否具备 |
|---|---|---|
| A 本地命令可复跑 | 给出命令与产物路径，任何人可重跑 | 是（下列卡片均给出） |
| B 真实材料 | 用公开论文原文（附 SHA-256）跑通 | 是（Attention / ResNet） |
| C 第三方独立复跑 | 第二台机器/第二人复跑并签字 | **否**（未做，不能声称） |
| D 平台评分 | 平台正式评测分数 | **否**（未提交，禁止当作分数） |

---

## 卡片 1：自测 56/56（23 正向 + 33 缺陷注入）

- 命令：`python work/v5_release/scripts/selftest.py --out work/v5_validate/selftest --keep`
- 结果：`rc=0`；`total=56 passed=56 failed=0 defect_tests=33 positive_tests=23`；
  pipeline `parse_rc=0 / candidates_rc=0 / verify_status=pass / export_status=success / assemble_rc=0 / trig_ok=true`；
  本机墙钟 3.76 s。
- 产物：`work/v5_validate/selftest/selftest_report.json`
  （sha256 `b27bbdc6c78579fba848846f4d6beb4b7d0b1bed24a700bb2e6b5d1f799b8e0b`）。
- 包内快照：`tests/selftest_report.json`（同一套 56 项，快照计数同样 56/56）。
- 读法：33 个缺陷注入分别只断言**目标检查项**变红（D01→V05、D02→V06…，完整映射见
  `docs/VALIDATION_MATRIX.md`），不是 33 个独立评测分数。

## 卡片 2：examples 全链路 20 条断言、success、合同 10/10、TriG 通过

- 命令（在仓库根目录执行；`SKILL` 指 `work/v5_release`）：

```bash
python $SKILL/scripts/parse_paper.py --input $SKILL/examples --out work/v5_validate/examples/work \
       --text $SKILL/examples/sample_source.md
python $SKILL/scripts/make_candidates.py --work work/v5_validate/examples/work
cp $SKILL/examples/nanopubs.example.json work/v5_validate/examples/work/nanopubs.json
python $SKILL/scripts/verify_nanopubs.py --work work/v5_validate/examples/work
python $SKILL/scripts/export_nanopubs.py --work work/v5_validate/examples/work \
       --out work/v5_validate/examples/out --case $SKILL/examples/case.example.json
python $SKILL/scripts/assemble_result.py --work work/v5_validate/examples/work \
       --out work/v5_validate/examples/out --case $SKILL/examples/case.example.json
```

- 结果：parse 8 节/10 段/sha256 与 `case.example.json` 一致；候选 42 条；verify `pass`、**24/24 检查通过**、
  `overall=1.0 mechanical_ratio`；导出 `status=success`、`nanopublications=20`；assemble
  `status=success`、**合同 10/10 satisfied**、`trig_ok=true`、artifacts 18。
- 产物：`work/v5_validate/examples/work/verification.json`
  （sha256 `ac3d173837b5457632915a511f079b2c19094d573f8bd4614a3f0abbe162d491`）、
  `work/v5_validate/examples/out/result.json`、
  `work/v5_validate/examples/out/nanopublications.trig`
  （sha256 `ed9d21a2337a34a6bab53a381dd73b4aad27a727d59a78e4a9da49d8605a0437`）。
- 边界：示例是合成论文，**20 条不是平台要求的条数，也不是平台分数**。

## 卡片 3：真实材料 Attention / ResNet——verify 24/24、overall=1.0

- 材料：`attention.pdf`（arXiv:1706.03762v7，sha256 `bdfaa68d…8182df697`，15 页单栏，316 段）；
  `resnet.pdf`（arXiv:1512.03385v1，sha256 `1e0651b6…64e5a93a`，12 页双栏，763 段）。
  输入为 `work/v4_validate/real/<case>/input/`（`case.json` + PDF）。
- 命令（每篇各跑一遍；`--generated-at` 固定到 `2026-11-27T00:00:00+08:00` 以便幂等）：

```bash
python $SKILL/scripts/parse_paper.py --input work/v4_validate/real/$CASE/input --out work/v4_validate/real/$CASE/work
python $SKILL/scripts/make_candidates.py --work work/v4_validate/real/$CASE/work
# 人工提取的 6 条断言：work/v4_validate/real/$CASE/work/nanopubs.json
python $SKILL/scripts/verify_nanopubs.py --work work/v4_validate/real/$CASE/work
python $SKILL/scripts/export_nanopubs.py --work work/v4_validate/real/$CASE/work \
       --out work/v4_validate/real/$CASE/out --case work/v4_validate/real/$CASE/input/case.json \
       --generated-at 2026-11-27T00:00:00+08:00
python $SKILL/scripts/assemble_result.py --work work/v4_validate/real/$CASE/work \
       --out work/v4_validate/real/$CASE/out --case work/v4_validate/real/$CASE/input/case.json \
       --generated-at 2026-11-27T00:00:00+08:00
```

- 结果（两篇一致）：verify `pass`、**24/24**、`overall=1.0`（V05/V07/V10/V11/V12/V20 六项 inputs 均 1.0）、
  blocking 0 / major 0；每篇 6 条断言、8 条 evidence；assemble `status=partial`（原因见 `status_reason`：
  表 2 单元格冲突未裁决 / 双栏与 CIFAR 表未对齐）、**合同 10/10**、artifacts 18、TriG 通过。
- 产物：`work/v4_validate/real/attention/{work/verification.json,out/result.json}`
  与 `work/v4_validate/real/resnet/{work/verification.json,out/result.json}`。
- 读法：`overall=1.0` 是**机械比率**，只说明引文/数字/字面/谓词/置信度这些机器可判项都过了；
  **不说明这 6+6 条断言为真，也不是平台分数**。两篇 `status=partial` 是诚实降级，不是失败。

## 卡片 4：TriG 四图核验 T01–T10

- 入口：每份 `out/provenance.json` 的 `trig_wellformedness`（`ok` + `checks[].id`）。
- 结果：`examples` 20 个 nanopublication、690 quads / 80 graphs，T01–T10 全 ok；
  `attention` 6 个、216 quads，T01–T10 全 ok；`resnet` 6 个、219 quads，T01–T10 全 ok。
- 产物：`work/v5_validate/examples/out/provenance.json`、
  `work/v4_validate/real/attention/out/provenance.json`、`work/v4_validate/real/resnet/out/provenance.json`。
- 边界：TriG 是**本地草稿**，未注册 identifier、未签名、未计算 trusty URI（包内 TriG 头部同样声明），
  T01–T10 只核四图结构，不等于社区注册成功。

## 卡片 5：同时间戳幂等 18/18

- 做法：同一 `--generated-at 2026-11-27T00:00:00+08:00`，对 attention / resnet 各再跑一次
  export+assemble 到 `out_run2`，逐文件 SHA-256 对比 `out`。
- 结果：attention **18/18 文件字节全同**，resnet **18/18 文件字节全同**（合计 36/36，无 diff）；
  覆盖 `result.json`、`nanopublications.jsonl/.trig`、`claims.csv`、`evidence.csv`、`artifacts_manifest.json` 等。
- 产物：`work/v4_validate/real/attention/out_run2/`、`work/v4_validate/real/resnet/out_run2/`；
  汇总 `work/v4_validate/metrics_summary.json`（`idempotent_18_18.same=18,total=18,diff=[]`）。
- 边界：只证明**同输入同时间戳**确定性；异时间戳会改变 `generated_at` 及其哈希传递（未在基线 122440/v5 重做，不作声明）。

## 卡片 6：扫描件 / 加密件——诚实 failed，不编造断言

- 输入：`work/v4_validate/real/scanned/input/scanned.pdf`（扫描件，无文字层）、
  `work/v4_validate/real/locked/input/locked.pdf`（内核报错，如加密/损坏）。
- 命令：`parse_paper.py --input … --out …`，然后 `assemble_result.py`（不写 nanopubs）。
- 结果：parse `rc=2`、`status=failed`、`paragraphs=0`；assemble `rc=2`、`result.status=failed`、
  `handoff.status=blocked`、`nanopublications=0`；`status_reason` 带实际解析原因，`next_actions` 指向
  「确认加密/损坏/文字层，或安装 OCR 后 `--ocr on` 重跑」，**没有出现「按章节写笔记/撰写 nanopubs」这类要求**。
- 产物：`work/v4_validate/real/scanned/out/result.json`、`work/v4_validate/real/locked/out/result.json`
  （各保留 12 件已解析产物：paper.json/digest.md/full.md/anchors.csv 等）。
- 边界：本机**无可用 OCR 后端**，所以只验证了「OCR 不可用时诚实失败」这条路径；OCR 成功路径未验证。

---

## 汇总：本包能证明什么 / 不能证明什么

**能证明（本地、可复跑）**：脚本链路自洽（56/56）、示例端到端 20 条 success、真实论文 6+6 条通过 24/24
机械核验、TriG T01–T10、同时间戳 18/18、不可读材料诚实失败、合同 10/10。

**不能证明**：任何平台分数/排名；断言为真的概率；跨机器复现；OCR 成功路径；官方合同案例；
与现成工具或 baseline 的增益对比（本包**没有做 baseline A/B，不能声称使用增益**）。
