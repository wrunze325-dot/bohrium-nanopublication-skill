# VALIDATION_MATRIX — V01–V24 × 33 个缺陷注入的覆盖表

数据来源（不编造）：`scripts/selftest.py` 的 `dtest(...)`/`rec.expect(...)` 注册，以及本次实跑报告
`work/v5_validate/selftest/selftest_report.json`（56/56）。缺陷注入的判定标准是
「只注入一个缺陷，断言**目标检查项**变红」，其余检查项可能同时变红，不计入覆盖。

## 1. V01–V24 检查项与缺陷覆盖

| 检查项 | 查什么 | 级别 | 缺陷注入用例 | 本次实测 |
|---|---|---|---|---|
| V01 | 输入可解析、顶层结构合法 | blocking | F01（缺 nanopubs.json）；P16（可选键缺省仍过） | D01–D29 全部经 V01 前置；F01 抓到 |
| V02 | `case_id` 与 case.json 一致 | blocking | D20 | 抓到（fail） |
| V03 | `provenance.source_id` + `material_sha256` 与顶层一致 | blocking | **无独立注入** | 覆盖空白 |
| V04 | 断言 `id` 唯一且格式合法 | blocking | D14 | 抓到（fail） |
| V05 | 锚点真实存在（anchors.csv） | blocking | D01 | 抓到（fail） |
| V06 | `evidence.page` 落在锚点 page..page_end | blocking | D02 | 抓到（fail） |
| V07 | quote 单锚点内连续命中（不许拼接） | blocking | D03（改写）、D04（跳句拼接） | 两条都抓到 |
| V08 | quote 长度 / `why_not_shorter` | major | D22（过短）、D29（多句缺理由）；P16（缺键默认 null） | 抓到，且可选键缺省不误杀 |
| V09 | 多条 evidence 互相独立（新增信息） | major | **无独立注入** | 覆盖空白 |
| V10 | 数字保真（断言数字有出处） | major | D05（编造 99.9） | 抓到（partial） |
| V11 | subject/predicate_surface/object 可在原文寻得 | major | D06（subject 缺失） | 抓到（partial） |
| V12 | predicate 在受控表、方向正确 | blocking | D07（表外谓词）；D26（方向反了→只进 human_review，不硬判） | 都抓到/按设计降级 |
| V13 | 单一关系、单一指标 | major | D08（并列多关系）、D27（并列多指标） | 两条都抓到（partial） |
| V14 | 否定未丢失 | major | D09 | 抓到（partial） |
| V15 | 情态未升级 | major | D10 | 抓到（partial） |
| V16 | 条件未丢失 | major | D11 | 抓到（partial） |
| V17 | 比较项未丢失 | major | D12 | 抓到（partial） |
| V18 | 相关不冒充因果 | blocking | D13 | 抓到（fail） |
| V19 | 精确重复三元组须给 `dup_of` | blocking | D15 | 抓到（fail） |
| V20 | `confidence.basis` 合法 | major | D16（低置信无理由）、D17（high 用图表题注） | 两条都抓到（partial） |
| V21 | DOI/arXiv/版本字段（离线只查格式） | major | D18（非法 DOI）、D19（丢版本）、D28（v6 vs 原文 v7） | 三条都抓到（partial） |
| V22 | `conflicts` 与断言 `status` 一致 | major | **无独立注入** | 覆盖空白 |
| V23 | `status` 诚实（success 不得空断言/编造） | blocking | D21（success 但 0 断言）；F02/F04 失败降级 | 抓到（fail） |
| V24 | 可稳定序列化、可解析（JSON/JSONL/CSV/TriG） | blocking | D25（JSONL 损坏/不一致） | 抓到 |

覆盖结论：**24 项中 21 项有至少一个独立缺陷注入，V03 / V09 / V22 三项为覆盖空白**（实现里有这三项检查，
但自测没有专门的注入用例证明它们会抓错；这是已知缺口，不是「已验证」）。

## 2. 33 个缺陷注入清单（29 个 D + 4 个 F）

| 编号 | 注入 | 目标 | 实测结果（报告 detail 摘要） |
|---|---|---|---|
| D01 | 不存在锚点 p999 | V05 | 1 个锚点不存在；verify fail |
| D02 | evidence.page=7（错页） | V06 | 1 处页码不一致；fail |
| D03 | quote 改写 | V07 | 指定锚点内找不到；fail |
| D04 | 非连续拼接（跳过中间句） | V07 | 同上；fail |
| D05 | 断言数字编造 99.9% | V10 | 1 个数字找不到出处；partial |
| D06 | subject 改 XYZ model | V11 | 英文字面找不到；partial |
| D07 | predicate=improves_thing | V12 | 不在受控词表；fail |
| D08 | 断言并列多关系 | V13 | 并列多种关系；partial |
| D09 | 否定断言改 affirm | V14 | 极性与原文不符；partial |
| D10 | hedged 改 asserted | V15 | 情态被升级；partial |
| D11 | 删 conditions | V16 | 条件限定丢失；partial |
| D12 | 清空 comparator | V17 | 比较项丢失；partial |
| D13 | associated → causes | V18 | 把相关写成因果；fail |
| D14 | 两条断言同 id NP001 | V04 | 重复 id；fail |
| D15 | 复制断言不标 dup_of | V19 | 精确重复未标；fail |
| D16 | low 置信 reason 空 | V20 | 置信度依据不合法；partial |
| D17 | high 置信 basis=figure_caption | V20 | 2 处依据不合法；partial |
| D18 | DOI=not-a-doi | V21 | DOI/版本问题；partial |
| D19 | 清空 version | V21 | 版本缺失；partial |
| D20 | case_id=WRONG-CASE | V02 | 与 paper 不一致；fail |
| D21 | success 但 nanopublications=[] | V23 | 空断言；fail |
| D22 | quote 缩到 "12.4%" | V08 | quote 过短；partial |
| D23 | TriG 删 `np:hasAssertion` | T03 | 坏图被抓；ok=False |
| D24 | TriG 重复 `rdf:type` | T02 | 坏图被抓；ok=False |
| D25 | JSONL 写坏行 + id 不一致 | V24 | JSONL 不可解析/与 nanopubs 不一致；抓到 |
| D26 | 交换 subject/object（方向反） | V12（human_review） | 不硬判，进人工复核；direction_suspects=1 |
| D27 | 断言并列多指标 | V13 | 并列多个指标；partial |
| D28 | version=v6（原文 v7） | V21 | 版本不一致；partial |
| D29 | 多句 quote 缺 why_not_shorter | V08 | 多句无理由；抓到 |
| F01 | 缺 nanopubs.json | V01 | 核验失败并说明原因 |
| F02 | 缺 nanopubs 时 assemble | assemble/handoff | rc=2、result failed、handoff blocked，保留 paper/digest/full/manifest |
| F03 | 空输入目录 | parse/candidates | 两脚本均诚实失败，0 候选 |
| F04 | 有 nanopubs 无 verification.json | export/assemble | 导出 failed、assemble failed，不得 success |

另：正向用例 P01–P23 用来证明规则**不误杀**合规输入（如 P16 可选键缺省、P13 overall 只平均声明的 inputs、
P17 takeover=handoff.takeover、P19/P22 作者/标记识别、P21 venue 噪声识别、P12/P18/P23 不可读材料的动作措辞）。

## 3. 这张表不是什么（红线）

- **这是缺陷覆盖矩阵，不是模型消融**：它只证明「对应的检查在注入坏数据时会变红」，
  **不证明**去掉某项检查后效果会掉多少（没有跑「关掉检查」的对照）。
- **没有 baseline A/B，不能声称增益**：本包没有和「不用本 Skill」「用通用模型直接抽」做对照，
  也没有预注册指标/双盲评审，因此任何「提升 X%」「更快」都属于**未验证声明**。
- 缺陷注入全部跑在**合成论文**上（`SELFTEST-001`），不是官方案例，也不是平台分数。

## 4. 后续可做的合法消融（均未做，列出来避免被误读为已做）

1. **核验器消融**：对同一批注入分别关闭 V05/V07/V10/V21，重跑并统计漏抓率；当前只有「开着能抓」。
2. **流程 A/B**：同一材料同一预算，比较「本 Skill 全链路」与「裸模型直接抽断言」的
   可核验率、回原文命中率、耗时；需预注册指标与双盲评审。
3. **中断产物消融**：比较「解析后先跑 assemble 落 failed result」与「最后一次性 assemble」的
   中断可用率与失败可解释性（v5 的 SKILL 未把提前 assemble 写入执行路径，也没跑对照）。
4. **谓词消融**：18 受控谓词 vs 自由谓词，统计 V12 违规率与人工可用性。
5. **材料难度分层**：单栏/双栏/扫描/加密/多材料分层统计成功率（当前只有 2 篇可读 + 2 篇不可读）。
6. **跨机器复现**：第二台机器/第二 Python 版本复跑 56 项自测与 18/18 幂等。
