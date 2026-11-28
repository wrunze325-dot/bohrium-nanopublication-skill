# nanopublication-claims — 把论文拆成可核验的科研断言

把一篇真实科研论文拆成**一条条可以单独判真假、能回原文、能追到具体版本**的断言，而不是一段摘要。

三个失败模式是本作品的起点：

| 失败模式 | 具体表现 | 本 Skill 的机制 |
|---|---|---|
| 拆不细 | 一句话里塞了方法、数值、机制三个可分别判真假的关系 | 一条断言一个 subject-predicate-object，条件/样本/比较对象/否定/情态随每条走 |
| 对不上 | 引文是改写、页码是猜的、数字被换算过 | 证据必须是从解析出的真实锚点复制的**连续原文**，页码与 `anchors.csv` 一致 |
| 追不回 | 只写"该论文"，没有版本、DOI/arXiv、文件与 SHA | `source` + 每条 `provenance` 记录 title/authors/year/version/DOI/arXiv/path/SHA-256 |

## 30 秒上手

```bash
SKILL_DIR=/skills/weekly-skill; WORK=/app/work; OUT=/app/output
python3 "$SKILL_DIR/scripts/parse_paper.py"     --input /input --out "$WORK"   # 解析：章节/段落/图表/锚点
python3 "$SKILL_DIR/scripts/make_candidates.py" --work "$WORK"                 # 候选断言句（CAND0001…）
# 读 $WORK/digest.md + candidates.md，照 resources/nanopubs_template.json 写 $WORK/nanopubs.json
python3 "$SKILL_DIR/scripts/verify_nanopubs.py" --work "$WORK"                 # 24 项机械核验
python3 "$SKILL_DIR/scripts/export_nanopubs.py" --work "$WORK" --out "$OUT" --case /input/case.json
python3 "$SKILL_DIR/scripts/assemble_result.py" --work "$WORK" --out "$OUT" --case /input/case.json
```

评测环境：Skill 装在 `/skills/weekly-skill`，输入 `/input`（`case.json` + `task.md` + 材料），
工作区 `/app/work`，结果写 `/app/output/result.json`。预算 64 次模型请求 / 900 秒 / 单次 16384 tokens
——**先把 partial 落盘，再迭代**，不要等全写完。

## 它保证什么 / 不保证什么

| 机器可判（脚本会查） | 只能人工判断 |
|---|---|
| 锚点存在、页码一致（V05/V06） | 断言是否真的"独立可判真假" |
| quote 是单锚点内连续子串（V07） | quote 是否"最小充分" |
| 数字出现在证据或原文（V10） | 断言与原文是否语义等价（跨语言/中文释义尤甚） |
| predicate 在 18 个受控关系内、方向正确（V12） | 因果机制是否成立 |
| 否定未丢、情态未升级、条件未丢、比较项未丢（V14–V17） | 跨材料的冲突该如何裁决 |
| 相关未被写成因果（V18） | 置信等级是否合理 |
| 重复三元组有 `dup_of`、status 诚实（V19/V23） | 覆盖范围是否选得对 |

**不保证**：不保证论文结论正确（只记录作者报告了什么）；不做图像理解（图注没写的趋势不算直接证据）；
不联网核验 DOI（只查格式）；导出的 TriG 未注册、未签名、不是 trusty URI。

## 文件

| 路径 | 作用 |
|---|---|
| `SKILL.md` | 本体：拆解规则、证据规则、谓词约束、落盘顺序、核验项、异常、限制 |
| `scripts/parse_paper.py` | `/input` → 章节树 + 段落锚点 + 图表公式 + digest/full/anchors.csv |
| `scripts/make_candidates.py` | 候选断言句：带锚点、数字、关系的句子清单 |
| `scripts/verify_nanopubs.py` | V01–V24 机械核验（退出码 0=pass / 1=partial / 2=fail） |
| `scripts/export_nanopubs.py` | 导出 JSONL/CSV/TriG/provider 文件 + TriG 四图核验 T01–T10 |
| `scripts/assemble_result.py` | 按 `output_contract` 组装 `result.json` + 人读报告 + 产物清单 |
| `scripts/selftest.py` | 内置合成论文的全链路自测（不依赖 `examples/`） |
| `resources/predicate_vocabulary.json` | 18 个受控关系（`scripts/nanopub_lib.py::VOCAB` 的文档镜像） |
| `resources/field_dictionary.json` | 逐字段填写规则 + machine/human 分工 |
| `resources/nanopubs_template.json` | `nanopubs.json` 骨架（字段与冻结契约逐字一致） |
| `resources/anchor_spec.md` | 锚点规范：类型、quote 规则、最小充分、跨图表 |
| `examples/` | **合成**示例：`case.example.json`、`sample_source.md`、`nanopubs.example.json`、`20_claims.md`、`result.example.json` |
| `tests/selftest_report.json` | 最近一次本机自测快照（56/56，23 正向 + 33 缺陷注入）；口径见 `docs/SELFTEST.md` |
| `docs/` | `USAGE.md` 操作手册 · `METHOD.md` 方法说明 · `QA.md` 核验口径 · `LIMITS.md` 限制 · `SELFTEST.md` 自测设计 · `REAL_VALIDATION.md` 本地真实材料验证 |

## 示例的诚实声明

`examples/` 里的论文是**合成的**（`examples/sample_source.md`：虚构作者、虚构数值、单页、所有 20 条断言都在
同一页），用于演示"20 条断言长什么样、字段怎么填"，**不是平台正式案例，也不是任何正式案例的结果**。
平台案例由组织方提供，与本仓库示例无关。

## 本地验证（不是平台成绩）

- `scripts/selftest.py`（内置合成论文，不读 `examples/`）：**56/56 通过**（23 正向 + 33 缺陷注入），`rc=0`；
  报告内部 `seconds=1.58`，本机墙钟 1.716 s。以 `tests/selftest_report.json` 为准，口径见 `docs/SELFTEST.md`。
- 真实材料（`docs/REAL_VALIDATION.md`）：Attention arXiv:1706.03762v7（15 页单栏 / 316 段）与
  ResNet arXiv:1512.03385v1（12 页双栏 / 763 段）各 **6 条断言**，`verify` **24/24 pass**、`overall=1.0`
  （机械比率，不是断言真值概率）、合同 **10/10**、TriG T01–T10 全过；扫描件/加密件如实 `failed`、0 断言。

以上均为**本机本地真实材料验证，不是平台成绩**，未提交平台、未调用评测接口。

## 边界与依赖

- Python ≥3.9；PDF 后端按优先级 `pymupdf` → `pdfplumber` → `pypdf`（装一个即可）；OCR 可选（tesseract / pymupdf-ocr）。
- 无网络依赖、无外部服务、无模型 API 调用（模型由调用本 Skill 的 Agent 提供）。
- 扫描件且无 OCR 后端时**如实失败**，不编造断言。
- 社区 Nanopublication 的概念（assertion / provenance / publication info）与本项目 JSON 草稿的关系见
  `docs/METHOD.md`；本地导出不是已注册的 nanopublication。

## 版本

`1.0.0`。维护方式、词表变更流程与已知限制见 `docs/LIMITS.md`。
