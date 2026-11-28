# QA — 核验口径：机器能判什么，人必须判什么

本文件是核验的**口径说明书**，不是营销材料。它回答三个问题：脚本到底查了什么（V01–V24、T01–T10）、
哪些结论只能由人来做、以及机器判定的已知误报与边界。

一句话立场：**机器只判"可机械判定"的部分；把需要判断的部分说成"已核验"，比不核验更糟。**

---

## 1. 两类结论（先分清，再谈通过）

| | 机器可判（脚本给结论） | 只能人工判断（脚本只给提示） |
|---|---|---|
| 证据位置 | 锚点是否存在、页码是否一致 | 这个锚点是否是"最该引"的位置 |
| 引文 | 是否单锚点内连续子串、长度、是否给了 `why_not_shorter` | 是否**最小充分**（删掉后半句还够不够） |
| 数值 | 断言里的数是否出现在证据/原文（含量级归一） | 数值口径是否被悄悄换过（如 per-wafer → total） |
| 关系 | predicate 是否在受控表、相关是否被写成因果 | 谓词选择在语义上是否正确 |
| 强度 | 否定词是否落在 polarity、情态是否被升级 | 中文译文/释义是否改变了强度 |
| 条件 | 条件词是否出现在 qualifiers | 条件是否**完整**（漏了硬件/种子这类隐性条件） |
| 冲突 | conflicts 与 status 是否一致 | 冲突该按什么学术优先级裁决 |
| 状态 | success 是否空断言、uncertain 是否有对应条目 | 覆盖范围选得对不对、值不值得再花预算补 |

`verification.json` 里 `machine_decidable[]` 与 `human_review[]` 两个键就是这张表的机器版；
`result.json` 不应把 `human_review` 里的项写成"已通过"。

---

## 2. 断言的 24 项机械核验（V01–V24）

运行：`python3 scripts/verify_nanopubs.py --work /app/work`（退出码 0=pass / 1=partial / 2=fail；
`--json` 只打摘要到 stdout）。机器件 `verification.json`，人读件 `verify_report.md`。

### blocking（不过就不能交付 success）

| 编号 | 查什么 | 常见触发 | 修法 |
|---|---|---|---|
| V01 | 输入可解析、顶层结构合法（`schema`/`case_id`/`source`/`coverage`/`nanopublications`/`conflicts`/`uncertainties`/`status`/`status_reason`）；`covers` 角色只记提示、未知角色不 block | JSON 语法错、顶层缺键 | `python3 -m json.tool` 定位；照 `resources/nanopubs_template.json` 补齐 |
| V02 | `case_id` 与 `case.json` 一致 | 自己编了 id、加了后缀 | 原样复制，不改大小写/空格 |
| V03 | 每条 `provenance.source_id` + `material_sha256` 与顶层 `source` 一致 | 手工填了别的 sha、复制粘贴旧 sha | 统一用顶层值；换版本必须换 sha |
| V04 | 断言 `id` 唯一且格式合法（`^NP\d{1,6}$`） | 重复 `NP001`、用随机串 | 重新编号 `NP001…`，保持可复现顺序 |
| V05 | 锚点真实存在（对 `anchors.csv` / `paper.json`） | `p999`、`fig1`、`p12-13` | 只用解析出来的锚点 id |
| V06 | `evidence.page` 落在锚点的 `page..page_end` 区间内（跨页段落写起始页或结束页都合法） | 按阅读器页序猜页码；把跨页段落误拆成两条 | 从 `anchors.csv` 取 `page` / `page_end` |
| V07 | quote 在**单锚点内连续命中**（禁止拼接、禁止跨段） | 改写、翻译、用 `...` 拼接、标点被换 | 回原文逐字复制一段连续文本 |
| V12 | `predicate` 在 18 个受控关系内、方向 subject→object | 用了 `improves`/`affects`，或反向用 `outperforms` | 换受控谓词或交换主客体 |
| V18 | 相关未被写成因果；但 `causes` + `polarity=negate` + 谓词表面本身带否定（如 "we do not claim … speeds up"）时，不要求引文出现因果词 | 原文 "correlated"，断言用 `causes`/`increases` | 改 `correlates_with`/`associated_with`；原文否认因果则单列 `causes`+`negate` |
| V19 | 精确重复三元组必须给 `dup_of` | 同一 SPO 出现两次 | 合并，或给 `dup_of` 指向保留者 |
| V23 | `status` 诚实：success 不得空断言、不得编造（证据缺失却写 asserted） | 只抽了 3 条却写 success；证据不足硬写 asserted | 降为 `partial`/`uncertain`，写 `status_reason` |
| V24 | 可稳定序列化、可解析（JSON / JSONL / CSV / TriG） | 输出含 NaN、非法控制字符、键序不稳定 | 用脚本导出（`export_*`/`assemble_result`），不手写产物 |

### major（应修；修不完 → `status="partial"`）

| 编号 | 查什么 | 修法 |
|---|---|---|
| V08 | quote 长度与 `why_not_shorter` 是否给出（>400 字符或跨多句时必须有理由；短单句可省略该键） | 补一句"再短会丢什么"；太短的 quote 补到覆盖要素 |
| V09 | 多条 evidence 是否独立（新增信息，不是同句切片） | 合并成一条，或换成真正补充条件的第二段 |
| V10 | 数字保真：断言里的数在证据/原文里可寻（量级归一） | 数字来自 quote，或删；不要用"约/大概"掩盖 |
| V11 | `subject`/`predicate_surface`/`object` 可在原文寻得：只对**纯英文**字面硬判；含中文字符（含「英文名+中文注解」）一律转人工 | 用原文写法；中文释义的主体名要能对应原文术语 |
| V13 | 单一关系、单一指标 | 拆分复合断言 |
| V14 | 否定未丢失 | 证据或断言含 `not`/`never`/`did not`/`未`/`无法` → `polarity="negate"`；主关系肯定而证据含否定时，改取不带否定的连续片段，或把否定单独成条 |
| V15 | 情态未升级 | `may`/`suggest` → `modality="hedged"` |
| V16 | 条件未丢失 | 条件进 `qualifiers.conditions`，别留在父句 |
| V17 | 比较项未丢失（只认「两个对象比较」：compared with/to、versus、relative to、比较级+than、against+数值；单独的 lower / more than three 不触发） | 比较类断言必须有 `qualifiers.comparator` |
| V20 | `confidence.basis` 合法（四值） | 只能是 `text_explicit`/`figure_caption`/`table_caption`/`cross_section_inference` |
| V21 | DOI/arXiv/版本字段（离线只查格式）；`source.version` 允许 `v7` / `7` / `arXiv:1706.03762v7`，与原文 `vN` **按数字比** | 补格式正确的值或写 `null` + uncertainty；版本号真的不一致会被判 major |
| V22 | `conflicts` 与断言 `status` 一致（`conflicts[].status` 取值 `unresolved`/`resolved`/`accepted`） | 要么两处都写，要么都不写 |

### 不在 V01–V24 里的可审计字段：`contract_invalid_fields`

`result.contract_invalid_fields[]` 由 `assemble_result.py` 产出，**不属于 V01–V24**（那 24 项只核验 `nanopubs.json`）。
它是组装级的可审计记录：

- `[]` = 正常；非空 = `output_contract.fields` 里某条取不到 `name`/`field`/`id`/`key`/`property`，或字段名重复。
- 每条记为 `{index, entry, why}`，处理方式是**跳过、不造字段**——不会把整段对象当成字段名。
- `artifacts_manifest.contract_invalid_fields` 是这些条目的**整数计数**，用于审计对账。
- 语义边界：它**不单独决定** `result.status`（status 仍由 `verification` 与 `export` 决定）；但
  `contract_mapping["_invalid_fields"].satisfied=false` 加上 manifest 计数，就是"合同未完全满足"的可查证据。

`verification.json.metrics` 给出可读比率（如锚点解析率、quote 命中率、数字保真率）；
`overall{value,kind:"mechanical_ratio"}` 只平均它自己 `inputs` 里列出的比率（`V05.resolution_rate`、
`V07.fidelity_rate`、`V10.support_rate`、`V11.presence_rate`、`V12.vocab_rate`、`V20.compliance_rate`），
`inputs` 与求和项完全一致；它是机械项汇总，**不是**语义正确率，不得当质量分引用。

---

## 3. TriG 四图结构核验（T01–T10）

由 `export_nanopubs.py` 执行，结果写在 `provenance.json.trig_wellformedness`（键名固定）。

| 编号 | 查什么 |
|---|---|
| T01 | 所有 triple 只出现在 head / assertion / provenance / publication-info 四图，无默认图、无未知图 |
| T02 | head 图恰有一条 `N rdf:type np:Nanopublication` |
| T03 | 恰有一条 `N np:hasAssertion A` |
| T04 | 恰有一条 `N np:hasProvenance P` |
| T05 | 恰有一条 `N np:hasPublicationInfo I` |
| T06 | `N`、`H`、`A`、`P`、`I` 五个 URI 互异 |
| T07 | 五个 URI 均为合法绝对 IRI |
| T08 | provenance 图至少有一处引用 assertion（`A`） |
| T09 | publication info 图至少有一处引用 nanopublication（`N`），**不是**引用 head |
| T10 | assertion / provenance / publication-info 三图非空、每条 triple 完整（无截断），且每个 pubinfo 图有一条主语为 `N` 的 `dct:creator` |

TriG 生成细节（只影响序列化，不改变契约与编号）：

- 每个 NP 的 subject / object 匿名节点标签是 `_:s_NPxxx` / `_:o_NPxxx`，**跨 NP 不共享 bnode**——这样两条断言指同一个实体会各自保留自己的 bnode，不会因为共享而把不同断言粘到一起。
- predicate 若不在受控表，导出仍要写出合法 TriG：用本地 vocab IRI `vocab#unregistered_<x>`，并把原字符串保留在 `vocab:predicateRaw`。**这不是洗白**：JSON 侧 V12 依旧 blocking，导出只保证"能解析"。

边界（照官方草案的定位，不夸大）：

- 这十条是**可机械核验的 well-formedness 子集**，不覆盖草案全部条款。
- 不要求"publication info 的所有主语都是 N"这类非形式判据；只要求 `dct:creator` 那条的主语是 `N`。
- TriG 是**推荐**序列化，不是 MUST；JSON 是主入口，TriG 结构失败不改变 JSON 的可解析性。
- 本地 URI 未注册、未签名、未计算 trusty URI；T01–T10 通过**不等于**"已是合规 nanopublication"。

---

## 4. 三个必须人工判断的核心项

### 4.1 证据是否最小充分

机器验的是"这段文字确实在原文里且连续"。机器验不了：

- 删掉后半句是否仍然够（可能后半句才是条件）；
- 是否引了"顺带提到"的句子而漏了真正给数的句子（同段落里两句都命中子串时无法区分）；
- 两条 evidence 放在一起是否真的构成了完整论证（可能缺一个中间推理）。

人工复核方法：**遮住断言，只看证据**，问"我能从这段证据重新写出这条断言吗？"——不能，就还不是最小充分。

### 4.2 断言与原文是否语义等价（跨语言时尤其要人工）

V11 只做字符串级可寻性（纯英文字面硬判，含中文字符一律转人工），它不知道 "may improve" 被译成"提升了"。
任务要求英文断言时，`assertion` 里的术语也仍可能与原文措辞不一致；任务要求中文时，释义风险更高。
人工要逐条对照三处：**强度（情态）**、**方向（否定/正负）**、**范围（总体还是子集）**。
这三处也是评分最容易拉开差距的地方。

### 4.3 因果机制是否成立

`causes` 是断言里最贵的谓词。机器只查"原文有没有写成因"，不查"这个因果主张在方法上是否成立"
（是否有干预、是否有混杂控制、是否只是时序先后）。机制判断必须人工，且判断结论写进
`confidence.reason` 或 `uncertainties`，不要伪装成机器结论。

---

## 5. 已知误报与"机器通过但不该通过"

| 现象 | 为什么会漏过 | 处置 |
|---|---|---|
| 断言明显过强，但证据里恰好有相关词 | V14/V15 只看否定/情态标记，不看论证结构 | 人工在 `uncertainties` 或 `confidence.reason` 里降级并说明 |
| 同一段被引用两次、改了个大小写 | V09 判独立性；但若 covers 写了不同要素可能漏 | 复核时检查两条 evidence 是否真的新增信息 |
| 数字对了但单位被换（per-wafer→total） | V10 做量级归一，单位语义不判 | 人工核 `qualifiers.units` |
| 只抽了容易的段落，覆盖范围窄 | V23 只查"success 不得空"，不查"覆盖是否够" | 用 `coverage.included_sections` 对照实际断言分布 |
| 冲突被"顺手"写成了一边 | V22 只查两处是否一致 | 人工判断材料优先级；`conflicts.status` 如实写 |
| TriG 结构通过但语义挂接错（如 provenance 引错 assertion） | T08 只查"至少引用 assertion" | 人工抽查 2–3 条跨图引用 |

**原则**：机器通过是必要条件，不是充分条件。交付时把"机器已核验"与"人工已确认"分开写
（`verification.json` 的两个键就是为此存在）。

---

## 6. 交付前 60 秒自查

```bash
python3 scripts/verify_nanopubs.py --work /app/work; echo "exit=$?"

python3 - <<'PY'
import json, collections
r = json.load(open('/app/output/result.json', encoding='utf-8'))
v = json.load(open('/app/output/verification.json', encoding='utf-8'))
nps = r.get('nanopublications', [])
print('case_id', r.get('case_id'), '| status', r.get('status'), '| verify', v.get('status'))
print('claims', len(nps), '| conflicts', len(r.get('conflicts', [])), '| uncertainties', len(r.get('uncertainties', [])))
print('by predicate', dict(collections.Counter(n['predicate'] for n in nps)))
print('by claim_type', dict(collections.Counter(n['claim_type'] for n in nps)))
print('by status', dict(collections.Counter(n['status'] for n in nps)))
print('no-evidence', [n['id'] for n in nps if not n.get('evidence')])
print('blocking', v.get('blocking_failures'), '| major', len(v.get('major_failures', [])))
print('human_review', len(v.get('human_review', [])))
PY
```

通过清单：

- [ ] `case_id` 与 `case.json` 完全一致
- [ ] `status` 与 `verification.json.status` 不矛盾（success 必须无 blocking）
- [ ] 每条断言至少一条 evidence，且 quote 是原文连续子串
- [ ] 比较类断言都有 `qualifiers.comparator`；条件性结论都有 `qualifiers.conditions`
- [ ] 否定与情态与原文一致（人工抽查全部 `negate`/`hedged` 条目）
- [ ] `conflicts` 与 `status="conflicted"` 成对出现
- [ ] `uncertainties` 覆盖：缺字段、材料问题、证据不足
- [ ] 合同字段在 `result.json` 里都有落点（否则 `contract_mapping.satisfied=false` + 原因）
- [ ] `human_review` 里的项没有被写成"已通过"

---

## 7. 复核者怎么用这套材料

1. 打开 `result.json` 看 `status` 与 `status_reason` —— 先确认交付方自己承认了什么。
2. 打开 `verify_report.md` —— 看 blocking/major 是否为空，`advice[]` 里有什么建议。
3. 随机抽 3–5 条断言，用 `evidence[].anchor_id` + `page` 回 `full.md`/原文核对（这是唯一能确证"对得上"的方式）。
4. 对 `negate`/`hedged`/`comparator`/`conditions` 四类字段做全量抽查——它们最容易被改。
5. 看 `conflicts[]` 与 `uncertainties[]` 是否诚实（空数组意味着"确实没有"，不是"懒得写"）。
