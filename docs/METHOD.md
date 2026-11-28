# METHOD — 方法说明与规范依据（1.0.0）

本文件解释三件事：为什么这样拆断言、证据为什么必须是最小连续原文、以及本项目的产物与社区
Nanopublication 规范的关系（哪些是规范概念，哪些是本项目的工程选择）。

> 规范依据以官方页面为准：<https://nanopub.net/guidelines/working_draft/>（工作草案）与
> <https://nanopub.net/docs/handbook/nanopublication/>（手册）。本文件只复述这两处能直接读到的概念，
> 不发明规范条款；具体条款措辞请回官方页面核对。

---

## 1. 为什么是"断言"而不是"摘要"

摘要的失败方式是可预测的：它把若干个可分别判真假的关系压进一句话，读者失去定位能力。
「A 在 B 上比 C 高 3 个点，说明 D 机制有效」这句话至少包含四个可独立检验的成分：数值、比较对象、
评测条件、机制主张。压在一起时，任何一处为假，整句都被判为假——这不是信息压缩，这是信息销毁。

断言化把这句话还原成：

1. `evaluated_on(A, B_test_split)` — 评测发生在哪个划分
2. `outperforms(A, C)` + `qualifiers.units="accuracy points"` + 数值 3 — 比较关系与差值
3. `supports(result, "D 机制有效")` — 论证关系
4. 若原文没做机制实验：第 3 条 `status="uncertain"`，机制进 `uncertainties`

这样下游可以只用第 1、2 条做数值聚合，把第 3 条留给需要机制论证的用途，并且知道第 3 条的证据强度
不如第 2 条。**粒度服务于用途**：只做数值抽取时不需要拆机制；做证据综合时必须拆。

---

## 2. 为什么证据必须是"最小连续原文"

三个可选方案，各有代价：

| 方案 | 代价 |
|---|---|
| 只给页码/章节 | 复核者要重新通读，成本高；页码随版本漂移 |
| 给释义（中文改写） | 无法判断是否被加强/削弱；否定与情态最容易在改写中丢失 |
| 给连续原文片段 | 可机械核验（子串判断），可人工回看；代价是必须逐字复制、必须选足够覆盖的片段 |

本项目选第三种，并加两条约束：

- **连续**：允许拼接就等于允许"作者说 A…（另一段）…因此 B"式的伪造因果。
- **最小充分**：片段要覆盖判断真假所需的最少要素（主体、关系、客体、数值、条件、比较对象）。
  太长会把无关内容塞进证据（复核者无法判断哪部分是依据），太短会丢条件。

"最小充分"无法完全机械化：脚本能查"是不是原文子串""长度是否够""有没有写 `why_not_shorter`"，
但查不出"删掉后半句是否仍然充分"。这是 `docs/QA.md` 里划给人工的判断项，必须如实标注，而不是假装机器已核验。

---

## 3. 为什么限定条件要"跟着每条断言走"

论文里的条件往往是**一次给出、多处生效**的：`coverage`、评测集、样本量、硬件、随机种子。
人写摘要时习惯把条件写在开头一句（"在 X 数据集上…"），后面所有结论共享。断言化之后，这种"父句携带条件"
的结构会立刻失效：每条断言都能被单独引用，被引用时父句不在了。

因此本项目要求：条件、样本范围、比较对象、时间、单位、其他限定**复制进每一条受影响断言的 `qualifiers`**。
代价是冗余（同一条件在多条断言里重复），收益是每条断言都能独立成立。这是有意的取舍：
**断言是给独立复用准备的，冗余是它的功能之一，不是缺陷。**

---

## 4. 与社区 Nanopublication 规范的关系

### 4.1 规范概念（官方草案与手册里的说法）

一条 nanopublication 在结构上由若干部分组成，常用的是四块：

| 组成 | 放什么 | 本项目的对应 |
|---|---|---|
| head | 这条 nanopublication 自身的标识与挂接 | `nanopublications.trig` 的 head 图（`<N>#Head`）、`result.nanopublications[].id` |
| assertion | 被主张的内容本身 | `assertion` + `subject/predicate/object/qualifiers/polarity/modality` |
| provenance | 这条主张从哪来（由什么材料、什么版本派生） | `provenance{source_id, material_sha256, extraction}` + 顶层 `source{}` |
| publication info | 谁在何时以何种方式发布/创建了这条 nanopublication | `provenance.json` 的本地发布信息块（含 `dct:creator` 指向执行抽取的 Agent） |

官方草案给出了一组可机械核验的 well-formedness 条件（四图挂接关系、URI 互异、图非空等）。
本项目把能机械核验的那部分实现为 `export_nanopubs.py` 的 T01–T10（见 `docs/QA.md`），
**但本地实现只覆盖其中十条**，不声称覆盖草案全部条款。

### 4.2 方向不能反：论文进 provenance，抽取者进 publication info

| 信息 | 去哪 | 理由 |
|---|---|---|
| 论文/DOI/arXiv/版本 | assertion 的派生来源（`prov:wasDerivedFrom`）、作者归属（`prov:wasAttributedTo`），落在 **provenance** | 它是"这条主张的依据"，不是"谁发布了这条 nanopublication" |
| 执行抽取的 Agent / 工具 / 时间 | **publication info** 的 `dct:creator` | 它描述的是这条 nanopublication 的产生过程 |

把"论文作者"写成 publication info 的 creator，或把"抽取 Agent"写成 provenance 的 wasAttributedTo，
都会让追溯方向反转：读者会以为论文是这条草稿的发布者。本项目在 schema 层就分开：
`source{}`（论文身份）与 `provenance{}`（派生关系）分开，`extraction` 固定为
`agent_assertion_extraction`，而 Agent 的发布者身份只出现在导出的发布信息块里。

### 4.3 TriG 是推荐序列化，不是硬性要求

官方草案接受多种序列化方式，TriG 是常用的一种，但**不是 MUST**。本项目因此：

- 以 `nanopubs.json`（工作文件）与 `result.json`（交付入口）为主；
- `nanopublications.trig` 作为**可选的**互操作导出，做四图结构自检（T01–T10）；
- 文档里不声称"必须 TriG"，也不声称导出的 TriG 是规范合规的完整实现。

### 4.4 粒度与 AIDA：社区方法，不是规范条款

AIDA（Atomic / Independent / Declarative / Absolute）是社区里讨论断言粒度的一种提法
（见 <https://arxiv.org/abs/1303.2446>），它对本项目有实际影响：

- **Atomic**：一条断言一个关系 → 本文第 1 节的拆解规则；
- **Independent**：脱离上下文仍可判真假 → 条件随每条走（第 3 节）；
- **Declarative**：陈述句、可判真假 → 禁止把"重要/有效/值得关注"写成断言；
- **Absolute**：主体用可识别指称，不用"该方法""本文"这类依赖上下文的指代 → `subject.text` 用实体的标准写法，
  `local:` id 保持全篇一致。

需要明确的是：**AIDA 是社区方法建议，不是规范 MUST**。本项目的 18 个受控 predicate 同样是工程选择
（为了可聚合、可机械检查相关/因果的边界），不是规范要求。规范不规定谓词表，也不规定粒度；
这两件事是本 Skill 的方法主张，可以被合理地质疑和替换。

### 4.5 本地产物是什么、不是什么

| 是 | 不是 |
|---|---|
| 按社区结构组织的**本地草稿**（JSON + 可选 TriG） | 已注册到任何 nanopublication 网络的条目 |
| 带 SHA-256 的、可复核来源的断言集 | 已签名、带 trusty URI 的不可篡改记录 |
| 可被下游程序解析的结构化数据 | 经同行评审或平台认证的知识 |

`local:` 前缀、锚点 id（`p001`）、`src:` 标识都是本地命名空间；文档与输出里不得把它们描述成已注册标识。
`provenance.json` 顶部有明确的 `registration: "local_draft"` / `trusty_uri: null` 字段来固定这一点。

---

## 5. 为什么是这 18 个 predicate

开放动词表会带来三个问题：同义写法无法聚合（improve / enhance / boost）、相关与因果无法机械区分、
方向无法校验。压到 18 个关系的代价是语义变粗，收益是：

1. **可机械判定**：`predicate` 在受控表内（V12），相关/因果的边界可以按 predicate 直接判（V18）。
2. **可聚合**：下游可以按 predicate 分组统计（多少条 causal、多少条 associative）。
3. **可教学**：写的人先被迫回答"这是哪一种关系"，而不是找一个听起来对的动词。

18 个关系分 8 族：attribution（`has_property`/`has_value`）、method（`uses_method`/`uses_material`/
`evaluated_on`）、comparative（`outperforms`/`underperforms`）、causal（`causes`/`increases`/`decreases`）、
associative（`associated_with`/`correlates_with`）、structural（`part_of`/`instance_of`）、
evaluative（`has_limitation`/`supports`/`contradicts`）、definitional（`defines`）。

词表是**版本化的**：改 `scripts/nanopub_lib.py` 的 `VOCAB` 与 `resources/predicate_vocabulary.json` 必须同时进行，
否则 V12 会把新谓词判为非法。这不是官僚约束，而是为了让"文档说的"和"机器查的"是同一件事。

---

## 6. 这套方法在哪失效

诚实的失效清单（详见 `docs/LIMITS.md`）：

1. **图表里的信息**：图注没写的趋势不构成直接证据；`support="indirect"` + 降级置信度是上限。
2. **机制主张**：原文没做机制实验时，`supports`/`causes` 只能是 `hedged` 或 `uncertain`；本项目不替代论证。
3. **跨语言**：中文释义与原文的语义等价只能人工确认。
4. **跨材料冲突**：两篇论文结论不一致时，本项目只记录冲突，不做元分析裁决。
5. **版本漂移**：没有 SHA 的历史引用无法验证；本项目要求记录 SHA，但无法追溯"当时读的是哪一版"。
6. **规范合规**：T01–T10 只覆盖十条可机械核验的 well-formedness，不等同于草案全量合规。

---

## 7. 与"章节对齐式摘要/笔记"的区别

同样是"读一篇论文"，三种产物的终点不同：

| | 章节摘要 | 结构化笔记 | 断言集（本项目） |
|---|---|---|---|
| 单位 | 段 | 章节 / 卡片字段 | 单条断言（SPO + 限定 + 证据） |
| 组织方式 | 跟行文顺序 | 跟论文章节结构 | 跟关系走（跨章节同关系可聚合） |
| 主要用途 | 快速了解 | 人读、组会、综述素材 | 机器消费、证据检索、跨论文比较 |
| 失败判据 | 是否读得懂 | 是否覆盖章节 | 断言是否独立可判真假、证据是否最小充分 |
| 冗余 | 追求少 | 中等 | 有意冗余（条件随每条复制） |

选哪种取决于下游：只给人快速读，摘要更省；要给人复核阅读，笔记够用；要给程序用、要跨论文比较或
要逐条核验证据，才需要断言集——代价是写起来更慢、体积更大。混用会两头不讨好：既没有得到摘要的可读性，
也没有得到断言的独立可判定性。
