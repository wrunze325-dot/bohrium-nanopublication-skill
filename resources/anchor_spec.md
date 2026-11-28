# 锚点规范（anchor_spec）

锚点是本 Skill 唯一的"回原文"机制。一个 `anchor_id` 指向解析结果里一个**具体、可枚举、可在机器里查到的位置**，
不是一个笼统的"见原文"或"Figure 2 附近"。核验器只认 `parse_paper.py` 产出的锚点；手写锚点即使"很像"也会被判失败。

> 本文件是规范，不是解析器文档。解析器行为以 `scripts/parse_paper.py` 为准；两者冲突时以脚本为准。

## 1. 锚点类型与 id 形态

| 类型 | id 形态 | 例子 | 指向 |
|---|---|---|---|
| 段落锚 | `p` + 三位序号 | `p001`、`p045` | 一个段落单元（已合并跨页/跨栏断段） |
| 图锚 | `f` + 序号 | `f1`、`f2` | 一个图块（含题注与 `para_id` 回指正文） |
| 表锚 | `t` + 序号 | `t1` | 一个表块（含题注、可能的单元格文本） |
| 公式锚 | `e` + 序号 | `e1` | 一个带编号的公式块 |

- 锚点全集写在 `anchors.csv`（列：`anchor,type,sid,page,chars,head`），也在 `paper.json` 的
  `paragraphs[]/figures[]/tables[]/equations[]` 里。
- 段落锚是主力：一句正文通常落在某个 `pXXX` 里。图表锚只在"正文没给数字、图注/表题给了"时使用。
- **页码以 `anchors.csv` 的 `page` 为准**，不要按 PDF 阅读器显示的页序猜（封面、参考文献的编号差异都算）。

## 2. 什么不能当锚点

| 写法 | 为什么不行 |
|---|---|
| `p999`、`f9`（不存在） | 查不到 → V05 失败 |
| `p12-13`、`p012,p013` | 一个证据只能一个锚点，跨段要拆成多条 evidence |
| `Abstract`、`Section 3`、`第 3 页第 2 段` | 不是可枚举 id，机器无法验证 |
| `doi:10.xxxx`、URL | 那是 provenance 的事，不是证据位置 |
| 自己编的 `fig1`、`tab_A` | 命名空间不匹配，一律判不存在 |
| 解析失败时凭记忆写的位置 | 材料没解析出来就不能有锚点；应输出 failed/partial + 原因 |

## 3. quote 的四条硬规则

1. **连续**：`quote` 必须是该锚点原文里**连续的一段字符**。中间省略必须用两条 evidence，不许用 `...` 拼。
2. **逐字**：不改标点、不改大小写、不把 `×` 写成 `x`、不把 `3e-4` 写成 `3×10⁻⁴`、不把 `0.71` 写成 `71%`。
   中文标点、连字符（`-` vs `–`）、上下标都可能破坏匹配。
3. **不翻译**：`quote` 永远是原文语言，一个字都不改。`assertion` 的语言随任务（任务指定英文就写英文，未指定时可用中文释义）；两者语言可以不同，但引用部分不许被"顺带译一下"。
4. **单锚点**：一段 quote 只能来自一个 `anchor_id`。跨段的句子（如正文 + 图注）必须拆成两条 evidence，
   并各自说明覆盖了什么。

## 4. 最小充分（minimal sufficiency）

"最小充分"不是"越短越好"，而是：**删掉任何一个要素就无法判断这条断言的真假**。

判断顺序（写 evidence 时照着走）：

1. 这条断言要判真假，最少需要看到哪些要素？通常 4~6 个：主体、关系词、客体、数值、条件、比较对象。
2. 找一段覆盖这些要素的连续原文。覆盖了 → 一段就够。
3. 覆盖不全 → 别硬凑一句长 quote 掩盖；用第二段独立 evidence，在 `covers` 里写清它补了哪个要素。核心四角色是 `subject`/`predicate`/`object`/`qualifier`（数字、条件、比较对象默认归 `qualifier`）；要写得更细可以用 `number`/`condition`/`comparator` 等，角色表外的自造词只记提示。
4. 两段还不够 → 说明证据本身不足：`status=uncertain`，把缺什么写进 `uncertainties`，不要用常识补。
5. `why_not_shorter` 必须回答"再短会丢什么"。写不出理由，通常说明 quote 里塞了无关内容（那就该缩短）。

示例（同一断言，两种写法）：

```json
"quote": "SteelMesh-Net outperforms ResNet-18 by 1.3 accuracy points"
```
覆盖 subject / predicate / comparator / number，但**丢了评测集限定**。若断言写了"在留出测试集上"，
就需要更长的连续片段（把 "On the held-out test split of 900 maps," 包含进来），或第二条 evidence 指向
"We report every number on the held-out test split" 那句。这就是"条件必须跟着断言走"的落地方式。

## 5. 多证据的独立性（V09）

第二条 evidence 不是"再引用一次同一句"，必须是**新增信息**：

| 合法 | 不合法 |
|---|---|
| 正文给结论 + 表题给具体数值 | 两段都来自同一句的不同切片 |
| 方法段给配方 + 结果段给指标 | 把一段长 quote 拆成前后两半充数 |
| 图注给条件 + 正文给方向 | 同一段重复两次，改一下大小写 |

`covers` 里如果不出现新要素（比如两条都只写 `object`），V09 会判独立性不足；只把数字换个说法不算新要素——数字本来就在 `qualifier` 里。

## 6. 图表证据怎么处理

- 表：优先引用**表题/表注所在的段落锚**（解析器把表题当 caption 段），`fig_table_ref` 写 `Table 2`。
  单元格文本若解析到正文段里也可以引用，但要在 `support` 用 `indirect`（读者需要自己对齐行列）。
- 图：图注段落锚 + `fig_table_ref: "Figure 3"`。图里画出来的趋势若没有在图注写出，属于 `indirect`，
  且 `confidence.level` 不应给 high。
- 公式：用公式锚 `e1` 或紧邻的正文段。不要逐符号重建公式。
- 跨图表（例如"图 2 与表 3 不一致"）：不要一条 evidence 覆盖两边。要么两条 evidence，要么进 `conflicts`
  并给 `conflict_group`。

## 7. 页码一致（V06）

`evidence[].page` 必须等于该锚点在 `anchors.csv` 里的 `page`。常见错误：

- 把"论文第 3 页"当成锚点页码，但 `p012` 实际在第 4 页（PDF 含封面/版权页）。
- 从摘要页复制了 quote，却把 page 写成正文页。
- 跨页段落：解析器把跨页段落合并为一个 `pid`，并保留 `page` 与 `page_end`。`evidence.page` 允许落在
  `page..page_end` 区间内（实测跨第 1–2 页的段落，`evidence.page=2` 也通过 V06）；引用它的 quote 若跨页，
  仍算同一锚点，不要为此拆成两条 evidence。

## 8. 与本地标识的关系（别把它说成 URI）

锚点 id 是**本地解析产物**，不是 IRIs，也不是注册的 nanopublication 标识，更不是 trusty URI。
写进 TriG/JSON 时它们只是本地的定位标签：

- 不要在文档或输出里声称"该锚点已在 nanopub 网络注册"。
- 不要伪造 `https://w3id.org/np/...` 这类 URI 去"看起来像"已发布 nanopublication。
- 本项目导出的 TriG（`nanopublications.trig`）用本地标识 + `local:` 前缀，明确标注未注册、未签名、未计算 trusty URI。

## 9. 自查（写完后 10 秒）

```bash
# 1) 锚点是否都存在、页码是否一致
python3 - <<'PY'
import json, csv
np = json.load(open('/app/work/nanopubs.json', encoding='utf-8'))
rows = {r['anchor']: r for r in csv.DictReader(open('/app/work/anchors.csv', encoding='utf-8'))}
for n in np.get('nanopublications', []):
    for ev in n.get('evidence', []):
        a = ev.get('anchor_id'); r = rows.get(a)
        print(n['id'], a, 'MISSING' if r is None else ('page-ok' if int(r['page']) == int(ev.get('page', 0)) else 'PAGE-BAD'))
PY

# 2) quote 是否是原文子串（逐字）
python3 - <<'PY'
import json
p = json.load(open('/app/work/paper.json', encoding='utf-8'))
txt = {x['pid']: x['text'] for x in p['paragraphs']}
np = json.load(open('/app/work/nanopubs.json', encoding='utf-8'))
for n in np.get('nanopublications', []):
    for ev in n.get('evidence', []):
        q = ev.get('quote', '')
        ok = q in txt.get(ev.get('anchor_id'), '')
        print(n['id'], ev.get('anchor_id'), 'ok' if ok else 'NOT-A-SUBSTRING')
PY
```

两条都通过，才谈"证据对得上"。机器通过**不等于**语义正确——最小充分与语义等价仍需人看（见 `docs/QA.md`）。
