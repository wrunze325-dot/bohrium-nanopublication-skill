# SELFTEST — 自测设计与运行方式（1.0.0）

本文件写**测试怎么设计、怎么跑、怎么看结果**。它不预写未发生的结论：下面的实跑数字来自实现者在
最终代码上的一次运行，**判据仍以那次运行的 `selftest_report.json` 与评测端交付回执为准**——
若两者与本文描述不一致，以真实运行文件为准，并应更新本文。

---

## 1. 自测要回答什么问题

自测不测"Skill 好不好用"，只测**机械契约有没有被实现**：

| 要回答的问题 | 对应测试 |
|---|---|
| 一条干净的合成论文能否走完 解析 → 候选 → 断言 → 核验 → 导出 → 组装 | 正向链路（23 项） |
| 常见的错误，核验器是否真的报出来（而不是静默通过） | 缺陷注入（33 项） |
| `result.json` 是否保留了 `case_id` 与合同字段 | 组装契约断言 |
| 失败路径是否也落盘（不是崩掉、不是静默成功） | 异常注入 |
| 重复运行是否得到相同 id 与相同输出（可复现） | 稳定性检查 |

**不测**：语义是否准确、断言是否拆得漂亮、模型侧抽取质量——这些没有机械真值，见 `docs/QA.md`。

---

## 2. 运行

```bash
# 完整自测（内置合成论文，不读 examples/、不联网、不调模型）
python3 scripts/selftest.py --out /tmp/selftest
echo "rc=$?"
```

产物（`--out` 下）：

| 文件 | 内容 |
|---|---|
| `selftest_report.json` | 机器可读结果，`schema: nanopublication/selftest/v1`：`pipeline` 各阶段状态 + `counts`（`total/passed/failed/defect_tests/positive_tests`）+ 逐项 `results[]`（`id/name/kind/ok/detail`）。脚本不产出 `.md` 报告 |
| 子目录 | 每类用例的工作区与输出（保留时便于逐条查） |

命令不变、文件名不变：**核验项仍是 V01–V24，TriG 仍是 T01–T10**，CLI 参数与输出文件名在 1.0.0 内稳定。
本次运行的报告已原样存入 `tests/selftest_report.json`（与 `--out` 下那份同一内容，未改数字）；评测端每次运行都会重新生成，以那一次为准。

---

## 3. 用例构成（56 项 = 23 正向 + 33 缺陷注入）

### 3.1 正向链路（23 项）

用内置合成论文（虚构作者、虚构数值、单页）跑完整链路，逐阶段断言：

1. `parse_paper.py`：段落数 > 0、`anchors.csv` 非空、`paper.json` 可解析、`parse_summary` 无致命标记。
2. `make_candidates.py`：候选条数 > 0，每条候选带合法 `anchor_id` 与 `page`。
3. 写入内置"标准断言集"（不调用模型）：字段齐全、id 合法（`NP001`…）。
4. `verify_nanopubs.py`：无 blocking 失败。
5. `export_nanopubs.py`：JSONL 行数 == 断言数，CSV 表头完整。
6. TriG 四图：T01–T10 全过（head/assertion/provenance/publication-info 四图挂接、URI 互异、图非空）。
7. `assemble_result.py`：`result.json` 含 `case_id`、`source{}`、`coverage{}`、`nanopublications[]`、
   `conflicts[]`、`uncertainties[]`、`status`、`status_reason`。
8. 合同映射：`contract_mapping` 每项 `satisfied:true`（或如实标注原因）。
9. 产物清单：`artifacts_manifest.json` 覆盖全部输出文件且带 sha256。
10. `output_contract.fields` 为 **dict 形态**（按 `name`/`field`/`id`/`key`/`property` 取名）时，
    合同字段仍按名映射、`contract_mapping` 正常给出 satisfied。
11. dict 形态里**无有效名或重名**时，显式记录：写入 `result.contract_invalid_fields[]`（每条
    `{index, entry, why}`，`why` 说明"没有可识别的字段名"或"字段名重复"），并在 `contract_mapping`
    里留 `_invalid_fields` 标记；不把整段 dict 当成字段名，也不静默通过。
12. **扫描件无文字层（鲁棒性 / 失败原因传播）**：构造 `paper.json` 存在但 `status=failed`、
    `status_reason` 含 `no_text_layer`、`paragraphs=[]`，且没有 `nanopubs.json` 的输入，
    `assemble_result.py` 必须仍报 `failed`：`result.status_reason` **优先写清解析层原因**
    （含 `no_text_layer`，不被降级成"nanopubs 缺失"），`nanopublications` / `claims` /
    `evidence_index` 全空（不伪造断言），`handoff.status=blocked` 且 `handoff.takeover.reason`
    与 `status_reason` 一致。
13. **机械比率汇总自洽**：`overall.value` 只平均 `inputs` 列出的比率
    （`V05.resolution_rate` + `V07.fidelity_rate` / `V10.support_rate` / `V11.presence_rate` /
    `V12.vocab_rate` / `V20.compliance_rate`），`inputs` 与实际求和项完全一致、不含
    `V05.unresolved` 计数比；干净样例 `overall=1.0`（不是 0.8333）。
14. **数字共享量级（真实回归）**：用真实 ResNet 句 `…(15.3/19.6 billion FLOPs)` 断言
    `15.3e9` 与 `19.6e9` 都取到；`0.5/0.7 million` → 5e5 / 7e5；`5/7%` → 5 / 7；
    普通分数（`1/2`）与日期（`2024/01`、`2024-01-02`）**不被乘量级**。
15. **版本号按数字比**：`source.version` 为 `v7` / `7` / `arXiv:1706.03762v7` 时都与原文
    `arxiv_version=7` 一致（V21 不误报）；三种写法各跑一遍核验。
16. **证据可选键缺省**：缺 `fig_table_ref` 视同 `null`、缺 `why_not_shorter` 视同空串；
    短单句证据不因缺键被 V01/V08 判失败（长引文/多句缺 `why_not_shorter` 仍由 V08 抓，见 §3.2）。
17. **`takeover` 顶层镜像**：`result.takeover` 与 `handoff.takeover` 同一对象；
    `output_contract.fields` 点名 `takeover` 时按名映射并 `satisfied:true`。
18. **完全不可读时的建议语**：`paper.paragraphs=[]` 时 `next_actions` 不得出现"按章节写笔记"，
    改给"确认加密/损坏、提供带文字层的 PDF/文字版"；有正文时仍保留"按实际章节写笔记"。
19. **作者识别（逐人块）**：标题后至 Abstract 前的短块按人名切分——逐人一块或逗号分隔的多人块，
    允许 `*†` 标记、连字符、撇号、Unicode 字母；机构/公司/邮箱/长句一律排除。
20. **PDF 原始文本兜底（旋转边栏）**：pymupdf 可用时读前两页原始文本作**元数据检索域**，
    arXiv/DOI/URL 命中时 `meta.arxiv_source` / `doi_source` / `url_source`
    为 `pdf-fulltext-first-2-pages`；同一函数用临时生成的 PDF 验证能读回文字。
21. **venue 收紧**：`in this paper` / `in accuracy` 这类普通介词短语不得被当成会议名；
    只有 `Proceedings of …` / `Journal of …` 等明确写法才写入 `meta.venue`，否则保持 `null`。
22. **作者标记（U+2217 ∗ / † / ‡ / § / ¶ / 上标数字）**：真实 PDF 的作者块会把
    `∗`（U+2217 MATHEMATICAL ASTERISK，不是 ASCII `*`）、`†`、`‡`、`§`、`¶`、`#` 与上标数字
    粘在名字后面（如 `Noam Shazeer∗`、`Aidan N. Gomez∗†`、`Kai Chen¹`）；这些标记必须先剥掉
    再判人名，否则整段作者识别会得到 `authors=[]`。同时覆盖：机构名（`Google Brain` /
    `University of Toronto`）、邮箱（`zhang@example.edu`）、"名字+邮箱"混排块仍不算人名；
    多块作者网格中"名字 / 机构 / 邮箱"交错时只收真名，且标题与 Abstract 之间之外的块不读。
23. **paper 不可读 + 缺 nanopubs 的建议语**：构造 `paper.status=failed`、`paragraphs=[]`、无
    `nanopubs.json` 的输入，`assemble_result.py` 的 `next_actions[0]` 必须是"先确认 PDF 是否
    加密/损坏或无文字层，提供带文字层 PDF 或文本版"这类动作；`next_actions` 与 `handoff`
    都不得出现"撰写 nanopubs"或"按章节写笔记"，`handoff.next_suggestion` 必须等于第一条动作，
    `handoff.status=blocked`，且 `status_reason` 优先保留 `paper.status_reason`。

### 3.2 缺陷注入（33 项）

每次只注入一类错误，**期望对应的检查项失败**；若注入后仍然 pass，说明该检查项没真正实现（比报错更严重）。
注入覆盖以下族（同一族可能有多条用例，例如锚点错位、页码错、quote 拼接属于三个独立注入）：

| 注入族 | 期望被抓（编号级别） |
|---|---|
| 锚点不存在 / 锚点与候选不对应 | V05 blocking |
| 页码与锚点不符（含跨页段落取错页） | V06 blocking |
| quote 改写、拼接、跨锚点 | V07 blocking |
| quote 过短 / 多句未写 `why_not_shorter` | V08 major |
| `source_id` / `sha256` 与顶层不一致 | V03 blocking |
| `case_id` 与 case.json 不一致 | V02 blocking |
| id 重复或格式非法 | V04 blocking |
| predicate 不在受控表 / 方向反了 | V12 blocking |
| 相关被写成因果 | V18 blocking |
| 精确重复三元组未给 `dup_of` | V19 blocking |
| 数字与原文不符 | V10 major |
| 否定被写成肯定 / 肯定被写成否定 | V14 major |
| hedge 被升级为 asserted | V15 major |
| 条件丢失（when/under/if 类线索） | V16 major |
| 比较项丢失（两对象比较但无 comparator） | V17 major |
| 单条断言塞两个关系 / 两个指标 | V13 major |
| `confidence.basis` 非法、high 与证据强度不匹配 | V20 major |
| `conflicts` 与 `status` 不一致 | V22 major |
| `status=success` 但断言为空 / 缺 `status_reason` | V23 blocking |
| 输出含 NaN / 无法解析 / 行序抖动 | V24 blocking |
| `source.version` 与原文 `arxiv_version` 不一致（v6 vs v7） | V21 major |
| 多句引文缺 `why_not_shorter`（可选键不等于免检） | V08 major |
| 缺 `nanopubs.json`、JSON 损坏 | V01 blocking + 诚实失败落盘 |

### 3.3 异常与失败路径

| 输入 | 期望行为 |
|---|---|
| 空目录 / 无可解析文件 | 非 0 退出码 + 明确原因，不产出假断言 |
| 损坏的 `nanopubs.json` | 核验 blocking；组装输出 `status="failed"` 并写明原因，保留已解析文件 |
| 无文字层文本 | `parse_summary` 标记不可读；链路输出 `failed`，`result.status_reason` 写清解析层原因（不是只报"nanopubs 缺失"），不编造内容 |
| 旋转边栏 / 版面丢字 | pymupdf 可用时用**前两页 PDF 原始文本**补元数据检索域，命中即标 `pdf-fulltext-first-2-pages`；该文本不参与正文解析 |
| 作者块不可识别 | `meta.authors=[]` + `uncertainty`（文案只说"本次解析未取到（可能在图片/旋转文本）"，不谎称原文未出现） |
| `case.json` 缺 `case_id` | `result.case_id` 为 `null` + uncertainty；V02 给提示而不是崩溃 |

### 3.4 稳定性

- 同一输入连续两次 → `nanopublications.jsonl` 的 id 序列与行序一致；`artifacts_manifest.json` 除时间戳外一致。
- 断言顺序打乱后导出 → 输出按 id 稳定排序（不随输入顺序抖动）。

---

## 4. 最近一次实跑（实现者在最终代码上运行；非本文档预写）

| 项 | 结果 |
|---|---|
| 命令 | `python3 scripts/selftest.py --out <OUT>`（`--keep` 可保留中间产物；在 `submission/` 下可直接写 `--out tests`，脚本只落 `selftest_report.json`，临时子目录自动清理） |
| 退出码 | `rc=0`（`selftest.py` 只在全部通过时返回 0，否则返回 1） |
| 用例 | **56 项全部通过**：`counts` = `total=56, passed=56, failed=0, defect_tests=33, positive_tests=23` |
| 用时 / 环境 | 以仓库快照 `tests/selftest_report.json` 为准：`seconds=1.58`、`python=3.11.9`、`generated_at=2026-11-28T09:21:50+08:00`（本机单次运行，墙钟 1.716 s，非平台成绩） |
| pipeline | `parse_rc=0, candidates_rc=0, verify_status=pass, export_status=success, assemble_rc=0, trig_ok=true` |
| 报告 | `selftest_report.json`（`schema: nanopublication/selftest/v1`，字段布局见 §5）；提交包内的快照位置是 `tests/selftest_report.json` |
| 运行元数据 | 更早的快照（54 项 / 43 项 / 42 项 / 40 项）**都是历史记录，不是当前状态**；可核对的只有 `tests/selftest_report.json`（56 项、`seconds=1.58`）。均为本机单次运行，非平台成绩 |

两条口径，避免误读：

- **用例数随代码演进**：早期快照 40 项（`positive_tests=9`）→ 42 项（11 正向）→ 43 项（12 正向，
  加"扫描件无文字层"）→ 54 项（21 正向）→ **当前 56 项（`positive_tests=23`、`defect_tests=33`）**：
  在 54 项基础上新增"作者标记 U+2217 `∗`/`†`/`‡`/`§`/`¶`/上标数字"与"paper 不可读 + 缺 nanopubs
  时的建议语"2 条正向；上一轮已含 overall 自洽 / 数字共享量级 / 版本数字比 / 证据可选键 /
  `takeover` 顶层 / 不可读建议语 / 作者识别 / PDF 原始文本兜底 / venue 收紧共 9 条正向，
  外加版本不一致与多句缺 `why_not_shorter` 两条反例注入。40 / 42 / 43 / 54 都是历史快照的数字，
  不是当前状态。
- **快照刷新方式**：若 `tests/selftest_report.json` 的 `counts.total` 与本文不一致（例如仍是 43 或更早），
  用最终代码重跑 `python3 scripts/selftest.py --out tests` 覆盖它再交付。当前仓库快照已是 **56 项版本**；
  无论快照是哪一版，**评测端那次运行的报告与交付回执是最终判据**。
- **用时与环境**（`seconds` / `python` / `generated_at`）只是某一次本机运行的记录，不是平台成绩；
  不同机器差异很大，引用时须注明来源运行。

同一轮实现还核过三件事（与 `examples/` 的 20 条样例一起跑）：

| 步骤 | 结果 |
|---|---|
| `verify_nanopubs.py` | pass：V01–V24 共 24 项全过，blocking/major 为空，`overall=1.0`（mechanical_ratio，6 项比率全 1.0，`inputs` 与求和项一致） |
| `export_nanopubs.py` | success：20 条断言 / 20 条证据，TriG 四图 `ok=true`（T01–T10） |
| `assemble_result.py` | success：`contract 10/10`，18 个产物，`result.json` 顶层含 `source{}` / `coverage{}` / `takeover{}` |

**这些数字不构成质量评分**：自测通过只说明机械契约成立；断言是否拆得够细、证据是否最小充分、
译文/释义是否语义等价、因果机制是否成立，都不在自测覆盖范围内（见 `docs/QA.md`）。
评测端会用自己的 case 重跑，届时以那一次的 `selftest_report.json` 与交付回执为准。

---

## 5. 怎么读报告

```bash
python3 - <<'PY'
import json
r = json.load(open('/tmp/selftest/selftest_report.json', encoding='utf-8'))
c = r['counts']                      # total / passed / failed / defect_tests / positive_tests
print('schema', r.get('schema'), '| passed', c['passed'], '/', c['total'],
      '| defect', c['defect_tests'], '| positive', c['positive_tests'],
      '| seconds', r.get('seconds'), '| generated_at', r.get('generated_at'))
print('pipeline:', r.get('pipeline'))   # parse_rc / candidates_rc / verify_status / export_status / assemble_rc / trig_ok
bad = [x for x in r['results'] if not x.get('ok')]
print('failed:', [(x.get('id'), x.get('detail', '')[:80]) for x in bad])
PY
```

报告没有顶层 `status`、`passed`、`total`，也没有 `checks[]`——汇总在 `counts{}`，逐项在 `results[]`
（字段 `id / name / kind / ok / detail`，`kind` 为 `positive` 或 `defect`）。脚本**不生成**
`selftest_report.md`，人读摘要只在 stdout 与应用日志里。

关注三件事，而不是一个总分：

1. **有没有"该失败却没失败"**（注入未被抓）——最严重，说明检查项没落地。
2. **失败集中在哪一层**（解析 / 候选 / 核验 / 导出 / 组装）——决定改哪段代码。
3. **失败是否稳定复现**——不稳定的失败通常来自排序、时间戳或跨页段落页码。

---

## 6. 真实论文冒烟（可选，不是自测的一部分）

自测不依赖真实论文；要在真实材料上验证健壮性时单独跑：

```bash
python3 scripts/parse_paper.py     --input <材料目录> --out /tmp/smoke
python3 scripts/make_candidates.py --work /tmp/smoke
python3 scripts/verify_nanopubs.py --work /tmp/smoke --json   # 此时还没有 nanopubs.json，期望 fail
```

这类冒烟只能说明"解析没崩、候选抽得出来"，**不能**说明断言质量。若在文档里引用冒烟数据（页数、段落数、耗时），
必须来自当次真实运行并注明材料与日期；**未运行的数字不写**。

已知真实材料的边界（实跑过，作为能力说明而非质量证据）：

- Word `.docx`：`zipfile` 离线抽正文可用；复杂排版/文本框/公式图会丢，需记 `uncertainties`。
- PDF 跨页段落：合并为一个 `pid` 并保留 `page_end`；`evidence.page` 落在 `page..page_end` 内即可通过 V06。
- `case.json` 显式声明的材料优先于目录扫描。

---

## 7. 自测覆盖不到的东西

- 断言是否"拆得够细"、证据是否"最小充分"、中文释义是否语义等价、因果机制是否成立——无机械真值。
- 真实 PDF 的版面多样性（自测用的是干净合成论文 + 若干真实材料冒烟）。
- 模型侧行为（本 Skill 不调模型；Agent 写的断言质量不在自测范围内）。
- TriG 语义挂接是否指向了正确的 assertion（T08 只查"至少引用"）。

因此：自测通过 = **机械契约成立**，不等于"在正式案例上表现好"。平台对照结果由组织方生成。

---

## 8. 版本与变更

| 版本 | 变更 |
|---|---|
| 1.0.0 | 当前 56 项（23 正向 + 33 注入）：在 54 项基础上新增"作者标记 U+2217 `∗`/`†`/`‡`/`§`/`¶`/上标数字不挡真名"与"paper 不可读 + 缺 nanopubs 时第一条动作查材料"2 条正向。既有部分：全链路/合同双形态/扫描件原因传播、overall 与 `inputs` 自洽（V05 用 `resolution_rate`，干净样例 1.0）、数字共享量级（`15.3/19.6 billion`）、版本号数字比（`v7`/`7`/`arXiv:…v7`）、证据可选键（`fig_table_ref`/`why_not_shorter`）、`result.takeover` 顶层镜像、不可读时的建议语、作者逐人块识别、PDF 原始文本前两页兜底、venue 收紧；反例含"版本不一致""多句缺 `why_not_shorter`"。核验项 V01–V24、TriG T01–T10 纳入契约；`selftest_report.json` 用 `nanopublication/selftest/v1`。历史快照：54 项（21 正向）、43 项（12 正向）、42 项（11 正向）、40 项（9 正向），均已被 `tests/selftest_report.json` 取代 |

维护约定：新增核验项必须同时加一条注入用例，否则新检查等于没测；新增输入格式必须加一条正向用例。
