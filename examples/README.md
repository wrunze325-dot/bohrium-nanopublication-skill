# examples — 示例材料（**合成**，不是平台正式案例）

## 先说清楚这是什么

- `sample_source.md` 是**为一篇虚构论文**写的单页文档：作者是 A. Example / B. Sample（虚构），
  数值全部编造，文件开头有 *This document is synthetic.* 的声明块。
- 本目录所有产物都是**示例**：用来说明字段怎么填、结构长什么样。
  **不是平台固定案例，也不是任何正式案例的结果**；不要引用其中的数字当作科研事实。
- 平台正式案例由组织方提供（`/input/case.json` + `task.md` + 真实材料），与本目录无关。

## 文件

| 文件 | 是什么 | 怎么用 |
|---|---|---|
| `case.example.json` | 输入契约示例：`schema` / `case_id` / `source{}` / `coverage{}` / `nanopublications[]`（空）/ `conflicts[]` / `uncertainties[]` / `status` / `status_reason` | 对照真实 `case.json` 看每个字段填在哪 |
| `sample_source.md` | 合成论文（8 节、单页、单栏，含两个方法、指标、限制、相关非因果、否定、hedge、假设） | 20 条断言的唯一 quote 来源；也是最小可跑材料 |
| `nanopubs.example.json` | **20 条完整字段的合成断言**（主文件，id `NP001`–`NP020`） | 照它的字段写自己的 `nanopubs.json` |
| `20_claims.md` | 同 20 条断言的人读版（一览表 + 逐条明细 + 覆盖自检 + polarity 口径说明） | 评审/复核时逐条对照原文 |
| `result.example.json` | 结果结构示例：合同字段 + 状态 + 核验说明（截取 6 条） | 看 `result.json` 应该长什么样 |

## 20 条断言的分布（自检信息）

- 断言数：**20**（每条各不相同，不是同义改写）；id `NP001`–`NP020`
- 锚点：`p003`–`p009`，**全部在第 1 页**（合成材料单页）
- 候选：`make_candidates.py` 在该材料上切出 42 条句级候选（`CAND0001`–`CAND0042`）
- `quote`：全部是 `sample_source.md` 中锚点段落的**连续子串**（生成时逐条脚本断言，见下）
- predicate 覆盖 **17/18**：`defines` `correlates_with` `uses_material` `has_value` `has_property`
  `uses_method`×2 `instance_of` `evaluated_on` `outperforms` `decreases`×2 `increases` `underperforms`
  `causes`(negate) `contradicts` `associated_with` `supports` `has_limitation`
  ——未出现 `part_of`（词表里有，见 `resources/predicate_vocabulary.json`）
- claim_type 覆盖 **7/7**：`definition` `background` `method` `result` `finding` `limitation` `assumption`
- polarity：16 条 `affirm`、4 条 `negate`（`NP005` 未检验、`NP016` 否定机制、`NP017` 未掉准确率、`NP020` 无法外推）
- 刻意覆盖的难点：两个方法对比（NP011 优势 / NP015 劣势）、条件限定（NP012「缺陷簇多于 3 个时优势降到 0.2」）、
  否定（NP016 / NP017 / NP020）、情态 hedge（NP018 / NP019）、相关非因果（NP002，原文同句否认因果）、
  未验证假设（NP005）、作者自陈局限（NP020）

## 怎么跑

```bash
SKILL_DIR=/skills/weekly-skill
WORK=/tmp/np-example; OUT=/tmp/np-example-out; mkdir -p "$WORK" "$OUT"

python3 "$SKILL_DIR/scripts/parse_paper.py"     --input examples --out "$WORK" \
        --text examples/sample_source.md          # 只解析合成论文，避免吃本目录的 json
python3 "$SKILL_DIR/scripts/make_candidates.py" --work "$WORK"

cp examples/nanopubs.example.json "$WORK/nanopubs.json"   # 直接把 20 条样例当输入
python3 "$SKILL_DIR/scripts/verify_nanopubs.py" --work "$WORK"; echo "exit=$?"
python3 "$SKILL_DIR/scripts/export_nanopubs.py" --work "$WORK" --out "$OUT" --case examples/case.example.json
python3 "$SKILL_DIR/scripts/assemble_result.py" --work "$WORK" --out "$OUT" --case examples/case.example.json
```

注意：

- `nanopubs.example.json` 的顶层 `schema` 是 `nanopublication/input/v1`（与 `case.example.json` 同构）。
  它描述的是一份**输入形状**的文档；真实运行时你自己写的工作文件 `nanopubs.json` 用同一个骨架
  （见 `resources/nanopubs_template.json`）。
- `source_candidate_id` 取自 `make_candidates.py` 的句级候选（`CAND0001`…，段内句序）。
  重新解析后候选编号可能随解析版本变化，示例中的 id 只示意"断言 ← 候选 ← 锚点"的对应关系。
- `result.example.json` **不是**脚本产物：它由文档作者手工从 20 条里截取 6 条写成，用于展示结果结构。
  真实运行时请以 `assemble_result.py` 生成的 `/app/output/result.json` 为准。

## 生成与校验方式（可复现）

本目录的 `nanopubs.example.json` / `20_claims.md` / `result.example.json` 由**一个生成脚本**从同一份
20 条数据写出，并在写盘前做五段断言：

1. 锚点 id 必须存在于 `parse_paper.py` 对 `sample_source.md` 的解析结果；
2. 每条 `quote` 必须是该锚点段落的**连续子串**（逐字）；
3. `subject.text` / `object.text` / `predicate_surface` 必须能在该锚点原文中检索到（对应 V11 的英文硬判）；
4. `covers` 只使用 `subject`/`predicate`/`object`/`qualifier` 四个核心角色（核验器允许更细的角色，示例刻意只用核心四个）；
5. 20 条断言互不相同、id 唯一，数量恰好 20。

任何一条不通过就中止写盘——所以本目录的 quote 与锚点是自洽的，但**只保证"在原文里"**，
不保证"最小充分"或"语义等价"（那是人工判断，见 `docs/QA.md`）。

### 写这套示例时实际跑过的三步（不是 `selftest.py` 的自测结论）

本目录的示例在仓库内当前实现上按上面的命令跑通过一次，结果是可复现的（跑法同上）：

| 步骤 | 结果 |
|---|---|
| `verify_nanopubs.py --work <WORK>` | `status=pass`：V01–V24 共 24 项全过，blocking / major 均为空，`overall=1.0`（mechanical_ratio：`V05.resolution_rate` + 五项比率全 1.0，`inputs` 与求和项一致，不是质量分） |
| `export_nanopubs.py` | `status=success`：20 条断言 / 20 条证据，TriG 四图核验 `ok=true`（T01–T10） |
| `assemble_result.py` | `status=success`：`contract 10/10`，产物 18 个，`result.json` 顶层含 `source{}` 与 `coverage{}` |

这**只说明示例本身符合当前核验器的机械契约**，不代表任何正式案例的表现，也不是 `tests/selftest_report.json`
里的自测结论（那份报告由 `scripts/selftest.py` 生成；仓库里保存的是最近一次运行的快照，见 `docs/SELFTEST.md`）。

### 两条容易踩的口径

- **否定**：证据句里出现 `not`/`never`/`did not`/`未`/`无法` 时，`polarity` 必须与之一致。
  主关系肯定、只是附带一句否定时（如 "never on the validation split"），quote 只取肯定半句、把否定写进
  `qualifiers.other`；否定本身就是断言内容时（如 "did not lose accuracy"），用 `polarity=negate`。
- **比较项**：只要断言在比较两个对象（`compared with/to`、`versus`、`relative to`、比较级 + `than`、`against` + 数值），`qualifiers.comparator` 就必须非空，哪怕谓词不是 `outperforms`/`underperforms`。
  示例里 NP012 的 `more than three defect clusters` 只是条件、不是两个对象比较，但仍补了 `comparator`，  因为这条断言确实在跟基线比。

`sample_source.md` 的 SHA-256（也是 `source.sha256` / `provenance.material_sha256` 的值）：

```
8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147
```

改了 `sample_source.md` 就必须重算该值并重新生成三个示例文件，否则 `provenance` 与材料对不上。

## 想换成自己的材料

1. 把论文放进一个空目录（或直接用 `/input`）。
2. 跑 `parse_paper.py` + `make_candidates.py`。
3. 读 `digest.md` / `candidates.md`，照 `resources/nanopubs_template.json` 写 `nanopubs.json`。
4. 跑核验、导出、组装（命令同上，把 `--case` 换成真实 `case.json`）。
