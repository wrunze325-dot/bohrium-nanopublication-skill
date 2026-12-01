# FAILURE_MATRIX — 12 类失败场景的信号 / 期望状态 / 交接与落盘

只写**已实现的行为**（脚本里真有对应代码/本轮实测过）或明确标注**需人工**的项；不把「设计意图」写成「已验证」。
状态口径：`result.status ∈ {success, partial, failed}`；`handoff.status ∈ {ready, partial, blocked}`。
证据路径均相对仓库根目录，实测产物在 `work/v4_validate/`（基线 122440 产物；v5 未改脚本，未重跑）。

| # | 场景 | 信号（脚本输出） | 期望 `result.status` | `handoff` | 落盘文件 | 实现/验证状态 |
|---|---|---|---|---|---|---|
| 1 | 无文字层（扫描件） | `parse` 的 `uncertainties` 含 `kernel:no_text_layer` / `ocr_unavailable`；`paragraphs=0`；`parse rc=2`、`paper.status=failed` | `failed`（0 断言） | `blocked` | `paper.json` `digest.md` `full.md` `anchors.csv` `artifacts_manifest.json`；不生成 nanopubs | **已实现 + 已实测**（`work/v4_validate/real/scanned/out/result.json`） |
| 2 | 加密 PDF | `uncertainties` 含 `encrypted_pdf`（内核报错含 encrypt/password），`action` 指向「提供无密码版本」；`paragraphs=0` | `failed` | `blocked` | 同 #1 | **已实现**（`parse_paper.py` 捕获内核异常并分类）；**本轮未用真加密样本单独验收 → 需人工补验** |
| 3 | 坏 PDF（损坏/非 PDF） | `uncertainties` 含 `kernel_exception`（「版面内核异常」）；`backend=none`；`paragraphs=0` | `failed` | `blocked` | 同 #1 | **已实现 + 已实测**（`work/v4_validate/real/locked/out/result.json`） |
| 4 | 缺 `nanopubs.json` | `verify_nanopubs` 报 V01「nanopubs.json 缺失或不是 JSON 对象」；`assemble rc=2` | `failed`，`status_reason` 写明「没有 Agent 抽取结果，未编造断言」 | `blocked` | 保留 `paper.json` `digest.md` `full.md` `anchors.csv` `artifacts_manifest.json`；不写空断言 | **已实现 + 已实测**（selftest F01/F02） |
| 5 | 缺 `result` 前置件（缺 `verification.json`；`result.json` 本身缺失=未跑 assemble） | 导出 `status=failed`；`assemble rc=2`，`status_reason` 含「verification.json 缺失：未核验的结果不能算成功」；`result.json` 不存在时只能重跑 assemble | `failed` | `blocked` | 仍写出 `nanopublications.jsonl` 等排错件（`export_nanopubs.py` 明确「可排错但不得 success」） | **已实现 + 已实测**（selftest F04）；`result.json` 缺失属未执行，**需重跑命令** |
| 6 | 合同未知（`output_contract` 非标准/非法条目） | `contract_invalid_fields` 非空；`contract_mapping` 里逐项写 `why`（如「条目没有可识别字段名」「字段名重复」） | `success` 或 `partial` 由抽取与核验决定；非法条目**只记录、不阻塞、不静默丢** | 随状态 | `result.json`（`output_contract`/`contract_mapping`/`contract_invalid_fields`）、`report.md` | **已实现 + 已实测**（selftest P09–P11）；真实官方合同案例**未验证** |
| 7 | 未知字段（合同/结果出现没见过的字段名） | 原字段名保留；无法映射的进 `_unmapped` 并在 `contract_mapping` 说明；不静默改名/丢字段 | `success`（不影响结构与核验时） | 随状态 | `result.json`（`contract_mapping` + `_unmapped`） | **已实现 + 已实测**（selftest P09：`mystery_field` 保留） |
| 8 | 多材料 | `uncertainties` 含 `multiple_materials`（`count` + 后续文件名）；只解析主文档，其余**不静默合并** | 取决于主文档抽取与核验；通常 `success`/`partial` | 随状态（通常 `partial`） | `paper.json` 的 `uncertainties`、`result.json` 的 `sources.materials`/`uncertainties` | **已实现**（`parse_paper.py`）；本包 **未做多材料专项验收 → 是否补抽其余材料需人工决定** |
| 9 | 超长论文 / 预算不足 | 解析可成功但覆盖不全；`--max-pages` 截断或 `digest` 预算限制；Agent 在 `status_reason` 写清未覆盖章节 | `partial`（不写成 `success`） | `partial` | `result.json` 的 `coverage`/`status_reason`；已抽部分全部落盘 | **已实现（规范要求）+ 真实材料 partial 佐证**（attention/resnet 的 `status=partial`）；**未做超长论文专项压测 → 需人工** |
| 10 | 大表 / 合并单元格 | 表格单元格并入正文或对不齐 → 相关数字无法绑定锚点，进入 `uncertainties`/`conflicts`（不硬抽） | `partial`（冲突未裁决时不冒充 success） | `partial` | `paper.json` 的 `tables`/`uncertainties`；`result.json` 的 `conflicts`/`status_reason` | **已观察**（attention 表 2 冲突 cg1、resnet Table 6 未对齐）；**无专门测试 → 需人工/后续表格解析** |
| 11 | 双栏 / 跨栏 / 跨页 | `uncertainties` 含 `multi_column`（栏数与说明）；多栏段落按阅读顺序合并；可能伴随 `kernel:garbled_text` | 正常继续；覆盖不全时 `partial` | 随状态 | `paper.json` 的 `layout`/`uncertainties`；`result.json` 的 `uncertainties` | **已实现 + 真实双栏佐证**（resnet 12 页双栏、763 段、partial） |
| 12 | OCR 不可用 | `parse --ocr on` 仍 `rc=2`；`uncertainties` 含 `kernel:ocr_unavailable`；`next_actions` 第一条是「安装 OCR 后重跑 / 提供带文字层 PDF」 | `failed` | `blocked` | 同 #1 | **已实现 + 已实测**（scanned；本机确实无 OCR 后端）；**OCR 成功路径未验证**（无后端可测） |

## 两条通用规则（脚本已实现）

1. **原文原因优先**：`paper.json` 解析失败时，`result.status_reason` 先写解析层原因，再补「未生成断言」，
   不被「nanopubs 缺失」覆盖（见 `assemble_result.py` 的 `paper_unusable` 分支；selftest F02/P12 覆盖）。
2. **失败也留产物**：即使 `failed`，仍写 `paper.json`/`digest.md`/`full.md`/`anchors.csv`/`artifacts_manifest.json`，
   `handoff` 给出接管位置与下一步，不产空断言、不伪造正文（见 #4/#12 实测）。

## 明确需要人工的场景（本包不自动裁决）

- 真加密 PDF 的密码获取与另存（#2）；
- 多材料是否要补抽其余文件（#8）；
- 超长论文的覆盖取舍与预算分配（#9）；
- 大表/合并单元格的数值人工核对（#10）；
- OCR 后端安装与 OCR 结果的人工校验（#12）；
- 冲突（`conflicts`）的最终裁决（脚本只记录冲突组，不选边）。
