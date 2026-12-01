---
name: nanopublication-claims
description: "把一篇真实科研论文拆成可核验的科研断言（nanopublication 风格草稿）：一句一个 subject-predicate-object、条件/样本/比较对象/否定/情态跟着每条走，每条断言从 parse_paper 的真实锚点复制最小连续原文作为证据，predicate 只用 18 个受控关系，来源按 title/authors/year/version/DOI/arXiv/SHA-256 追回，最后按 case.json 的 output_contract 组装 result.json 与 TriG/JSONL/CSV。脚本机械核验锚点、页码、quote 连续性、数字保真、否定/情态/条件/比较项是否丢失、相关是否被写成因果。Trigger on: Nanopublication, nanopub, 科研断言, 断言拆解, 断言抽取, 证据绑定, 来源追溯, 三元组, 知识结构化, 知识图谱抽取, 把论文拆成断言, 论文可核验化, claim decomposition, claim extraction, evidence binding, provenance tracking, structured claims, RDF TriG, nanopublication draft, paper to knowledge graph."
---

# nanopublication-claims — 把论文拆成"可判真假、可回原文、可追溯"的断言

三个失败模式决定了这个 Skill 的形状：

1. **拆不细**：把「A 方法在 B 数据集上比 C 高 3 个点，说明 D 机制有效」写成一条"结论"——
   这一条里有 3 个可以各自判真假的关系，读者无法判断是数据、是方法、还是机制出了问题。
2. **对不上**：断言写得漂亮，但引文是改写、页码是猜的、数字是换算过的；复核者回去找不到那句话。
3. **追不回**：只写了"该论文"，没写版本、DOI/arXiv、材料文件与 SHA；换一版 PDF，断言和证据就不再对应。

本 Skill 的产出不是摘要，是**断言表 + 证据表 + 来源表**：每条断言都能独立判真假，每条都有最小充分的
连续原文，整批能追回具体版本的论文。它不负责把论文讲得漂亮，也不替作者判断结论对不对。

> 与社区 Nanopublication 的关系：社区规范里一条 nanopublication 由 assertion / provenance / publication info
> 等部分组成（官方入口 <https://nanopub.net/guidelines/working_draft/> 与
> <https://nanopub.net/docs/handbook/nanopublication/>）。本 Skill 的 `nanopubs.json` / `nanopublications.trig`
> 是**按该结构组织的本地草稿**：未注册、未签名、未计算 trusty URI。详见 `docs/METHOD.md`。

---

## Workflow

1. **解析**：`python3 scripts/parse_paper.py --input /input --out "$WORK"`；先读 `digest.md` 与 `candidates.md`，不从标题、领域或文件名猜论文内容。
2. **候选**：`make_candidates.py` 产出带锚点与数字的 `CAND0001…`；断言只从候选句与原文锚点来。
3. **拆解**：一条断言一个关系；条件、样本、比较对象、否定、情态分别跟着各自的断言走（§1）。
4. **证据**：从锚点复制最小连续原文，不改写、不拼接；跨图表拆成两条 evidence 并降低 support。
5. **落盘**：先写能确定的 5–8 条 partial 到 `nanopubs.json` 并立刻落盘，再迭代；不攒到最后（§5）。
6. **核验**：每补一批就跑 `verify_nanopubs.py`（0=pass / 1=partial / 2=fail），按 blocking → major 修（§7）。
7. **导出**：`export_nanopubs.py` + `assemble_result.py --case /input/case.json`，`result.json` 保留 `case_id` 与 `output_contract` 全部字段（§5）。

## Validation

1. `verify_nanopubs.py` 的 V01–V24 全跑：blocking 必须清零，否则不得交付 `success`（§7）。
2. 锚点真实存在、页码落在锚点区间、quote 在单锚点内连续命中（V05–V07）；数字保真（V10）。
3. 否定、情态、条件、比较项不得在拆解中丢失（V14–V17）。
4. `predicate` 只用 18 个受控关系且方向为 subject→object（V12）；相关不得写成因果（V18）。
5. 精确重复三元组须给 `dup_of`（V19）；`status` 必须诚实，`success` 时断言非空（V23）。
6. `export_nanopubs.py` 做 TriG 四图 T01–T10 结构核验；JSON 仍是主入口。
7. 交付前 60 秒自查：`case_id`、`status`、blocking 数、`contract_mapping` 是否一致（§10）。
8. 本地回归：`python3 scripts/selftest.py`（`tests/selftest_report.json` 56/56）。

## Failure modes

1. 扫描件无文字层 / 加密或损坏 PDF：`status="failed"` 并写原因，不写断言（§8）。
2. 找不到覆盖全部要素的连续原文：`status="uncertain"` + `uncertainties` 写明缺什么，不用常识补。
3. 材料内部数字或结论冲突：`conflicts[]` + 涉事断言 `status="conflicted"`，不擅自选边。
4. DOI / 年份 / 作者等字段缺失：写 `null` + `uncertainties.kind="missing_field"`，不猜不补。
5. 超长论文或预算不足：交付诚实的 `status="partial"` + `status_reason`，已抽部分照常落盘。
6. 失败也要留产物：`assemble_result.py` 在 `nanopubs.json` 缺失/损坏时输出 `status="failed"` 的 `result.json`。
7. 语义正确性（quote 是否最小充分、中文断言是否等价、拆解粒度）机器不判，交付前必须人工确认（§11）。

## 0. 先读边界，再跑脚本（不要先写断言）

输入在 `/input`：`case.json`（含 `case_id`、`source`、`coverage`、可能的 `output_contract`）、`task.md`、真实材料
（PDF / `.docx` / 文本；`case.json` 显式声明的材料优先）。工作区 `/app/work`，结果写 `/app/output`。

```bash
SKILL_DIR=/skills/weekly-skill
WORK=/app/work; OUT=/app/output
mkdir -p "$WORK" "$OUT"

python3 "$SKILL_DIR/scripts/parse_paper.py" --input /input --out "$WORK"   # ① 解析
python3 "$SKILL_DIR/scripts/make_candidates.py" --work "$WORK"              # ② 候选句
```

先读再写，顺序是：

| 顺序 | 读什么 | 得到什么 |
|---|---|---|
| 1 | `/input/case.json` | `case_id`（原样进结果）、`source` 元数据、`coverage.scope`、`output_contract` 要哪些字段 |
| 2 | `/input/task.md` | 本题到底要抽什么（不是"通读全文"而是具体任务） |
| 3 | `$WORK/digest.md` | 结构地图 + 摘要 + 图表清单 + 各节首末段（省 token，先读这个） |
| 4 | `$WORK/candidates.md` | 候选句清单（`CAND0001…`）：已经带锚点与数字，是拆断言的原料 |
| 5 | `$WORK/full.md`（按行区间） | 候选句上下文不足时补读；每段前有 `<!-- p045 p.3 body -->` |

**不许做的事**：不从领域标签、文件名、`case.json` 的 `title` 猜论文内容；不凭记忆补论文里没有的结论；
解析失败时也要落盘一份说明失败原因的结果，而不是继续写断言。

**任务决定范围**：`coverage.scope` 说 `sections:3-5` 就只抽这三节；说 `full_text` 也不等于"每句都抽"——
按候选句里承载关系、数值、条件、限制的句子抽，参考文献与致谢不进断言。

---

## 1. 拆解：一条断言 = 一个关系

### 1.1 单一关系

一条断言 = 一个 `subject` + 一个 `predicate` + 一个 `object`。判断标准：**把这条断言单独交给一个只看这句话的人，
他能说出"真/假/无法判断"，不需要再读论文**。

拆开这些：

| 复合句形态 | 处理 |
|---|---|
| 并列方法：「用 A 和 B 训练」 | 拆成 `uses_method`(A) 与 `uses_method`(B) 两条，或一条把 A+B 当复合方法名并写明两者都参与 |
| 多指标：「准确率 94.1%、F1 0.932、时延 6.4 ms」 | 一条断言一个指标（V13 查单一指标） |
| 因果+结果：「因为块更小，所以时延下降」 | 机制主张与数值结果分开；原文没说清机制时只保留结果，机制进 `uncertainties` |
| 比较+结论：「比基线高 1.3 点，说明更小 stem 足够」 | 比较（`outperforms`）与论证（`supports`）是两条 |
| 背景+发现：「已有工作用十类以内，本文用六类」 | 拆 `background` 与 `method`/`finding` 两条 |
| 定义+结论 | `defines` 单独成条，别把定义混进 finding |

### 1.2 条件必须跟着走，不能留在父句

「在留出测试集上，A 比 B 高 1.3 个点，但在缺陷簇多于 3 个时增益降到 0.2」——
这是两条断言，**每条各自带**自己的 `qualifiers`：

- NP001：`outperforms`，`qualifiers.scope="留出测试集"`，差值 1.3，`comparator="ResNet-18"`
- NP002：`decreases`，`qualifiers.conditions="缺陷簇多于 3 个"`，增益 0.2

把条件写在 NP001 就结束、让 NP002 光着身子，是最常见的失分点（V16/V17 会抓）。同理：样本量、类别范围、
时间窗、单位、评测集、硬件、随机种子、训练预算——只要原文给了且影响判断，就进 `qualifiers`。

### 1.3 不要拆成无意义的名词

拆解的下限是"能判真假"。下面这些不是断言：

- 「SteelMesh-Net」（纯名词，没有关系）
- 「轻量化很重要」（价值判断，不是论文主张）
- 「与 ResNet-18 相关」（关系残缺：什么指标上、什么方向）

上限也要守：不要为了凑条数把一句话切成"主语一条、宾语一条"。一条断言至少要有**一个可判真假的完整关系**，
证据 quote 里能同时看到主体与客体（或它们的原文写法）。

---

## 2. 证据：最小充分的连续原文

### 2.1 从锚点复制，不从记忆写

`evidence[].anchor_id` 只能取 `anchors.csv` 里的真实锚点（段落 `p001…`、图 `f1…`、表 `t1…`、公式 `e1…`），
`page` 必须与 `anchors.csv` 一致。`quote` 是从该锚点原文**逐字复制的连续片段**：不改标点、不翻译、不拼两段。

规则细节见 `resources/anchor_spec.md`（含什么不能当锚点、跨页跨栏怎么办、图表证据怎么给）。

### 2.2 最小充分 = 删掉任一要素就无法判真假

一条断言通常需要覆盖 4~6 个要素：主体、关系词、客体、数值、条件、比较对象。按这个顺序检查 quote：

1. 一段连续原文覆盖全部要素 → 一条 evidence，`why_not_shorter` 写清"再短会丢哪个限定"。
2. 覆盖不全 → **加第二条独立 evidence**，`covers` 写它补了哪个要素（核心四角色 `subject`/`predicate`/`object`/`qualifier`；需要更细时可写 `number`/`condition`/`comparator`/`scope` 等，未知角色只记提示、不算失败），
   `why_not_shorter` 写它为什么不能合并进第一条。两条 evidence 必须是新增信息，不能是同一句的切片。
3. 加了两条还是不够 → `status="uncertain"`，在 `uncertainties[]` 写清缺什么（`kind` + `detail`），
   **不要用领域常识补**（V23 会把"编造"当失败）。
4. 材料的说法本身相互矛盾 → 进 `conflicts[]` 并给涉事断言 `status="conflicted"` + 共用 `conflict_group`。

### 2.3 语言

`quote` 永远保留原文语言，不改写、不翻译。`assertion` 的语言**优先按任务/用户指定**：`task.md` 或用户
要英文就写英文，要中文就写中文；未指定时可用中文释义（术语可保留原文）。无论写哪种语言，都必须
**语义等价**：不能把 "may improve" 写成"提升了"，不能把 "did not lose accuracy" 写成"准确率下降"。
这一步机器只能查否定词与情态标记；跨语言是否等价最终仍需人工确认（见 `docs/QA.md`）。

---

## 3. predicate：18 个受控关系，方向固定

只能取 `resources/predicate_vocabulary.json` 的 18 个 id（与 `scripts/nanopub_lib.py` 的 `VOCAB` 一致）：

`has_property` `has_value` `uses_method` `uses_material` `evaluated_on` `outperforms` `underperforms`
`causes` `increases` `decreases` `associated_with` `correlates_with` `part_of` `instance_of`
`has_limitation` `defines` `supports` `contradicts`

三条硬约束：

1. **方向恒为 subject → object**。「基线不如本方法」要写 `underperforms`（基线为 subject），或交换主客体后用
   `outperforms`；不许用同一个 predicate 反向叙述。
2. **相关不许写成因果**。原文说 "correlated / associated"，就只能是 `correlates_with` / `associated_with`；
   要写 `causes` / `increases` / `decreases`，必须原文明确给出因果主张。原文若同时否认因果
   （"...does not establish that X causes Y"），把否认也做成一条 `causes` + `polarity="negate"`（V18）。
3. **否定与情态不进 predicate**，进 `polarity`（`affirm`/`negate`/`unknown`）与
   `modality`（`asserted`/`hedged`/`hypothesis`）。`may`/`suggest` → `hedged`，不许升级成 `asserted`（V15）；
   `not`/`never`/`did not` → `negate`，"原文没提"是 `unknown` 而不是 `negate`（V14）。
   **证据句含否定时口径更硬**：`polarity=negate` 要求证据或断言里有否定线索，`polarity=affirm` 则要求两边都没有。
   所以主关系肯定、只是附带一句否定（如 "never on the validation split"）时，quote 只取肯定半句、
   把否定写进 `qualifiers.other`；若否定本身就是断言的内容（如 "did not lose accuracy"），
   就 `polarity=negate` 并在断言正文里写清被否定的是什么。

`predicate_surface` 记录原文措辞（`replaces` / `falls` / `降低`），方便人工回查为什么这样归类。

---

## 4. 来源：追得回具体版本

`source` 与每条断言的 `provenance` 必须能回答：这是哪篇、谁写的、哪年、哪个版本、哪个 DOI/arXiv、
读的哪个文件、文件 SHA-256 是多少。

| 字段 | 要求 |
|---|---|
| `source_id` | 本地稳定标识（`src:...`），顶层与每条 `provenance.source_id` 一致（V03） |
| `title` / `authors` / `year` / `venue` | 照材料首页与元数据抄；**查不到写 `null`**，不凭记忆补 |
| `version` / `version_type` | 版本串 + 类型（preprint / published / accepted_manuscript / dataset_release / unknown） |
| `doi` / `arxiv` / `url` | 原样记录；离线环境只做**格式核验**，不做在线存在性核验（V21） |
| `material_path` / `sha256` | 实际读取的文件与它的 SHA-256；换版本必须换 sha |
| `provenance.extraction` | 固定字面量 `agent_assertion_extraction` |

**不要越界声明**：`local:` 前缀的实体 id、锚点 id、导出的 TriG 都是本地草稿，不是注册的 nanopublication，
也不是 trusty URI。社区规范里论文/DOI 属于 assertion 的派生来源（`prov_wasDerivedFrom` / `wasAttributedTo`），
而执行抽取的 Agent 属于发布信息层（publication info 的创建者）——两者不要互相冒充，细节见 `docs/METHOD.md`。

---

## 5. 落盘顺序：先骨架，再改进（900 秒的关键）

```bash
# ③ 写 $WORK/nanopubs.json（照 resources/nanopubs_template.json；先写能确定的 5~8 条，立刻落盘）
# ④ 机械核验
python3 "$SKILL_DIR/scripts/verify_nanopubs.py" --work "$WORK"     # 退出码 0=pass / 1=partial / 2=fail
# ⑤ 读 $WORK/verify_report.md，按 blocking → major 顺序修，改完重跑 ④
# ⑥ 导出工件 + 组装 result.json
python3 "$SKILL_DIR/scripts/export_nanopubs.py"  --work "$WORK" --out "$OUT" --case /input/case.json
python3 "$SKILL_DIR/scripts/assemble_result.py"  --work "$WORK" --out "$OUT" --case /input/case.json
```

顺序纪律：

- **先落盘一版 partial**（哪怕只有摘要/方法/结果里的 5 条），再迭代。落盘的 partial 比没落盘的完整更有用。
- 每补完一批断言就重跑 ④；不要攒到最后一次核验。
- 时间不够时优先修 **blocking**（V01–V07、V12、V18、V19、V23、V24），major（V08–V11、V13–V17、V20–V22）留
  `status="partial"` + `status_reason` 说明未修项，**不要把没修的写成 success**。
- `result.json` 必须保留 `output_contract` 要求的全部字段与 `case_id`；合同字段缺失时写进
  `contract_mapping` 说明原因，不静默留空。

产物：

| 位置 | 文件 | 用途 |
|---|---|---|
| `/app/work` | `paper.json` `digest.md` `full.md` `anchors.csv` `parse_summary.json` | 解析结果（锚点唯一来源） |
| `/app/work` | `candidates.jsonl` `candidates.md` | 候选句（`CAND0001…`，带锚点与数字） |
| `/app/work` | `nanopubs.json` | **你写的主文件** |
| `/app/work` | `verification.json` `verify_report.md` | 机器可读 / 人读的核验报告 |
| `/app/output` | `result.json` | 唯一机器入口（含 `case_id` 与合同字段） |
| `/app/output` | `nanopublications.jsonl` `claims.csv` `evidence.csv` `provenance.json` | 可解析的断言表/证据表/来源表 |
| `/app/output` | `nanopublications.trig` | TriG 草稿（head / assertion / provenance / publication info 四图；未注册未签名） |
| `/app/output` | `report.md` `result.md` `verification.json` `verify_report.md` `artifacts_manifest.json` | 人读报告、核验件、产物清单（含 sha256） |

---

## 6. 断言字段速查（一名一义，写全）

| 字段 | 一句话规则 | 常见错 |
|---|---|---|
| `id` | 形如 `NP001`、本次运行内唯一（V04 正则 `^NP\d{1,6}$`） | 重跑 id 漂移 |
| `assertion` | 一句话、一个关系、可独立判真假（语言随任务；未指定时中文） | "效果更好"式空话 |
| `claim_type` | `finding/method/result/definition/background/limitation/assumption` 选一 | 背景与发现混写 |
| `source_candidate_id` | 来自 `candidates.md` 的 `CAND0001…` | 编造候选 id |
| `derived_from` | 上游候选 id 数组（如 `["CAND0028"]`）；章节归属靠锚点定位 | 空数组占位 |
| `subject.text` / `subject.id` | 原文名称 / `local:...` 本地 id | 同一实体两个 id |
| `predicate` | 18 个之一，方向 subject→object | 相关写成因果 |
| `predicate_surface` | 原文的关系措辞 | 留空 |
| `object.text` / `object.id` | 带单位的人读值 / 本地 id | 单位丢失 |
| `qualifiers` | `scope/population/conditions/comparator/time/location/units/other` | 条件留在父句 |
| `polarity` | `affirm|negate|unknown` | 把"没提"写成 negate |
| `modality` | `asserted|hedged|hypothesis` | hedged 升级成 asserted |
| `evidence[]` | `anchor_id/page/quote/support/covers`（必填）+ `why_not_shorter/fig_table_ref`（可选：长引文/跨多句必须给理由；`fig_table_ref` 缺省视同 `null`） | quote 改写/拼接 |
| `provenance` | `source_id/material_sha256/extraction` | sha 与顶层不一致 |
| `confidence` | `level` + `basis`（四值）+ `reason` | 只给数字不给依据 |
| `status` | `asserted|uncertain|conflicted` | uncertain 无对应 uncertainty |
| `conflict_group` / `dup_of` | 冲突组 / 精确重复指向 | 重复三元组不写 dup_of |

顶层：`schema`（输入 `nanopublication/input/v1`，输出 `nanopublication/result/v1`）、`case_id`、
`source{}`、`coverage{scope,included_sections,excluded_sections,reason}`、`nanopublications[]`、
`conflicts[]`、`uncertainties[]`、`status`、`status_reason`。逐字段填写规则与 machine/human 分工见
`resources/field_dictionary.json`。

---

## 7. 核验：机器先挑错

`verify_nanopubs.py` 给出 V01–V24（blocking / major / minor）。**blocking 必须修，否则不要交付 success**：

| 编号 | 查什么 | 级别 |
|---|---|---|
| V01 | 输入可解析、顶层结构合法 | blocking |
| V02 | `case_id` 与 case.json 一致 | blocking |
| V03 | `provenance.source_id` + `material_sha256` 与顶层一致 | blocking |
| V04 | 断言 `id` 唯一且格式合法 | blocking |
| V05 | 锚点真实存在（`anchors.csv`） | blocking |
| V06 | `evidence.page` 落在锚点 `page..page_end` 区间内（跨页段落两端都合法） | blocking |
| V07 | quote 单锚点内连续命中（不许拼接） | blocking |
| V08 | quote 长度与 `why_not_shorter` 是否给出 | major |
| V09 | 多条 evidence 是否互相独立（新增信息） | major |
| V10 | 数字保真（断言里的数在证据/原文里） | major |
| V11 | `subject`/`predicate_surface`/`object` 可在原文寻得（英文硬判、中文转人工） | major |
| V12 | `predicate` 在受控表、方向正确 | blocking |
| V13 | 单一关系、单一指标 | major |
| V14 | 否定未丢失 | major |
| V15 | 情态未升级 | major |
| V16 | 条件未丢失 | major |
| V17 | 比较项未丢失 | major |
| V18 | 相关不冒充因果 | blocking |
| V19 | 精确重复三元组须给 `dup_of` | blocking |
| V20 | `confidence.basis` 合法 | major |
| V21 | DOI/arXiv/版本字段（离线只查格式） | major |
| V22 | `conflicts` 与断言 `status` 一致 | major |
| V23 | `status` 诚实（success 不得空断言、不得编造） | blocking |
| V24 | 可稳定序列化、可解析（JSON/JSONL/CSV/TriG） | blocking |

`export_nanopubs.py` 另做 TriG 四图结构核验 T01–T10（`provenance.json.trig_wellformedness`）：
triple 只在 head/assertion/provenance/pubinfo 四图、四图各一条挂接、五个 URI 互异且为绝对 IRI；
head 图里 `N` 声明 `np:Nanopublication` 并挂 `hasAssertion`/`hasProvenance`/`hasPublicationInfo`；
provenance 图至少引用 assertion（`A`）；pubinfo 图至少引用 nanopublication（`N`），且 `dct:creator` 的主语
是 `N`（**不是** head）。TriG 是**推荐**序列化，不是规范 MUST；本 Skill 仍以 JSON 为主入口。

人读件是 `verify_report.md`，机器件是 `verification.json`；脚本只产出这一份机器报告，不要再另找第二个 json 报告。

---

## 8. 异常：如实报告，不猜内容

| 情况 | 脚本给出 | 你该做什么 |
|---|---|---|
| 扫描件 / 无文字层 | `parse_summary` 的 `no_text_layer`、段落数为 0 | `--ocr on` 重试（有后端时）；仍无文字层 → `status="failed"`，写原因、可人工接管位置与建议（OCR/人工录入），**不写断言** |
| PDF 加密 / 损坏 | `encrypted_pdf` / 解析异常、backend 降级 | 请求无密码版本；`status="failed"`，说明哪个后端失败 |
| 双栏 / 跨栏 / 跨页 | 段落已按阅读顺序合并；`uncertainties` 标注 | 正常继续；在 `uncertainties` 留一条多栏说明 |
| 证据跨图表 | 图注/表题给条件而正文给方向 | 两条独立 evidence + `fig_table_ref`；`support="indirect"`，置信度降级 |
| 证据不足 | 找不到覆盖全部要素的连续原文 | `status="uncertain"` + `uncertainties` 写缺什么；**不用常识补** |
| 材料内部冲突 | 两处数字/结论不一致 | `conflicts[]` + 涉事断言 `status="conflicted"` + 共用 `conflict_group`，不擅自选一边 |
| 字段缺失（DOI/年份/作者） | null + uncertainty | 写 `null` 并在 `uncertainties.kind="missing_field"` 说明；不猜、不补 |
| 超长论文 / 预算不足 | 解析成功但覆盖不全 | `status="partial"`，`status_reason` 写清未覆盖章节，落盘已抽部分 |
| 非中英文材料 | 解析照常 | `assertion` 用任务/用户指定的语言；未指定时用中文释义，`quote` 保留原文语言，术语给原文+译名 |

失败也要留产物：`assemble_result.py` 在 `nanopubs.json` 缺失/损坏时输出 `status="failed"` 的 `result.json`
（写原因、不编内容），并把已解析的 `paper.json`/`digest.md`/`anchors.csv` 保留在输出目录。

---

## 9. 最小调用示例（合成示例，不是任何正式案例结果）

`examples/case.example.json` 指向一篇**合成论文** `examples/sample_source.md`（虚构作者、虚构数值、单页）。
20 条示例断言见 `examples/nanopubs.example.json` 与 `examples/20_claims.md`。

```bash
python3 /skills/weekly-skill/scripts/parse_paper.py --input examples --out /tmp/work \
        --text examples/sample_source.md   # 只解析合成论文；不加 --text 会把 examples/*.md 当材料
python3 /skills/weekly-skill/scripts/make_candidates.py --work /tmp/work
# 照 resources/nanopubs_template.json 写 /tmp/work/nanopubs.json（示例见 examples/nanopubs.example.json）
python3 /skills/weekly-skill/scripts/verify_nanopubs.py --work /tmp/work
python3 /skills/weekly-skill/scripts/export_nanopubs.py --work /tmp/work --out /tmp/out --case examples/case.example.json
python3 /skills/weekly-skill/scripts/assemble_result.py --work /tmp/work --out /tmp/out --case examples/case.example.json
```

示意片段（**example**，完整见 `examples/result.example.json`）：

```json
{"id": "NP008", "assertion": "在 900 张图的留出测试集上，SteelMesh-Net 的 top-1 准确率比 ResNet-18 高 1.3 个百分点",
 "claim_type": "result", "predicate": "outperforms",
 "qualifiers": {"scope": "held-out test split of 900 maps", "comparator": "ResNet-18", "units": "accuracy points"},
 "polarity": "affirm", "modality": "asserted",
 "evidence": [{"anchor_id": "p0xx", "page": 1,
               "quote": "On the held-out test split of 900 maps, SteelMesh-Net outperforms ResNet-18 by 1.3 accuracy points.",
               "support": "direct", "covers": ["subject","predicate","object","qualifier"],
               "why_not_shorter": "再短会丢掉 900 张图的评测集限定", "fig_table_ref": null}]}
```

---

## 10. 交付前自查（60 秒）

```bash
python3 - <<'PY'
import json
r = json.load(open('/app/output/result.json', encoding='utf-8'))
v = json.load(open('/app/output/verification.json', encoding='utf-8'))
print('case_id', r.get('case_id'), '| status', r.get('status'), '| verify', v.get('status'))
print('claims', len(r.get('nanopublications', [])), '| conflicts', len(r.get('conflicts', [])),
      '| uncertainties', len(r.get('uncertainties', [])))
print('blocking', len(v.get('blocking_failures', [])), '| major', len(v.get('major_failures', [])))
print('contract', {k: x.get('satisfied') for k, x in (r.get('contract_mapping') or {}).items()})
print('triG', (json.load(open('/app/output/provenance.json', encoding='utf-8')).get('trig_wellformedness') or {}).get('status'))
PY
```

通过标准：`case_id` 与输入一致；`status` 与 `verification.json` 的 `status` 不自相矛盾；blocking 为空；
每条断言都有 evidence；`status="success"` 时断言非空且合同字段齐全；不确定项与冲突都写进了
`uncertainties`/`conflicts`。

---

## 11. 限制（不含糊）

1. **语义正确性不是机器判定的**。脚本只判锚点、页码、quote 连续性、数字、否定/情态/条件标记、predicate 合法性。
   "这条 quote 是否最小充分""中文断言是否与英文原文等价""拆得够不够细"必须人工确认。
2. **拆解是判断，不是规则**。同一段话可以合法地拆成 3 条或 6 条；粒度取决于任务与下游用途。
3. **不做 OCR 之外的图像理解**。图里画出来但图注没写的趋势，不构成直接证据。
4. **不做在线核验**。DOI/arXiv 只查格式；不联网确认论文存在、不被撤稿、不是预印本更新版。
5. **TriG 是草稿**。未注册、未签名、未计算 trusty URI；不能当"已发布 nanopublication"引用。
6. **不评价论文对错**。断言记录作者报告了什么；不重算实验、不判断结论是否为真。
7. **预算约束**：评测环境 64 次模型请求 / 900 秒 / 单次 16384 tokens。时间不够时交付诚实的 partial，
   优先保证 blocking 项与覆盖范围的说明。

---

## 12. 版本与维护

- 版本：`1.0.0`
- 依赖：Python ≥3.9；PDF 后端按优先级 `pymupdf` → `pdfplumber` → `pypdf`；OCR 可选（tesseract 或 pymupdf-ocr）；
  无网络依赖、无模型 API 调用（模型由调用它的 Agent 提供）。
- 目录：`scripts/`（5 个入口 + 版面内核 + `nanopub_lib.py`）、`resources/`（受控词表、字段字典、模板、锚点规范）、
  `examples/`（**合成**示例，不是平台案例）、`docs/`（USAGE / METHOD / QA / LIMITS / SELFTEST）、`tests/`。
- 回归：`python3 scripts/selftest.py --out /tmp/selftest`（内置合成论文，不读 `examples/`）。
- 词表变更需同时改 `scripts/nanopub_lib.py` 的 `VOCAB` 与 `resources/predicate_vocabulary.json`，
  否则 V12 会判失败。
