# RUBRIC — 16 个计分点的证据映射（不预测分数）

本题分值维度为 **40 / 25 / 15 / 10 / 10**（实际效果 / 使用增益 / 创新 / 可靠 / 生态），另 **+5 GitHub**。
本表把维度拆成 **16 个可审计点**（实际效果 4、使用增益 3、创新 3、可靠 3、生态 3），逐点列：

1. **现有证据路径**（本包里真实存在、可回查的东西）；
2. **仍缺的证据**（目前拿不出来、因此**不能声称**的东西）。

口径与红线：

- **不预测任何分数**，也不把维度满分乘系数分配成「预计得分」；官方每条计分点的具体权重未公开。
- 表里的「计分点」是本包按公开维度自拟的**审计点名称**，不是官方评分表原文。
- **自测 56/56 是本地自测，不是平台分**；`overall=1.0` 是机械比率，不是断言真值概率。
- 证据路径 `work/v4_validate/` 为基线 122440 的实测产物（v5 未改 SKILL/scripts）；v5 重跑的自测/示例产物在 `work/v5_validate/`。
- 本包**没有 baseline A/B**，因此不能声称「使用增益」；下表只写机制存在，不写增益成立。

## 实际效果（40 分，4 点）

| # | 计分点 | 现有证据路径 | 仍缺的证据 |
|---|---|---|---|
| A1 | 断言粒度：一条断言一个可判真假的关系，条件/样本/比较对象跟着走 | `SKILL.md` §1；`scripts/verify_nanopubs.py` V13；`work/v4_validate/selftest/selftest_report.json` D08/D27；`work/v4_validate/examples/work/verification.json`（20 条） | 官方任务集上的人工粒度评审；目前只有合成 20 条 + 真实 6+6 条，样本小且无第二标注者 |
| A2 | 证据可回原文：锚点存在、页码一致、quote 是单锚点连续原文 | V05/V06/V07；`resources/anchor_spec.md`；selftest D01–D04；真实材料 verify 24/24（`work/v4_validate/real/attention/work/verification.json`） | 第三方抽检 quote「最小充分」；V09 多条 evidence 独立性**无缺陷注入**（见 `docs/VALIDATION_MATRIX.md`） |
| A3 | 保真：数字/否定/情态/条件/比较项不丢、不改写 | V10、V14–V17；selftest D05、D09–D12；`docs/QA.md` | 中文/跨语言语义等价的人工确认（机器只查否定词与情态标记）；真实材料只覆盖英文 |
| A4 | 失败诚实：不可读/缺料时 `failed`，0 断言，不编内容 | `work/v4_validate/real/scanned/out/result.json`、`.../locked/out/result.json`；selftest F01–F03、P12、P23；`SKILL.md` §8 | 真加密 PDF 样本未单独验收（`locked` 是内核异常）；OCR 成功路径未验证（本机无 OCR 后端） |

## 使用增益（25 分，3 点）

| # | 计分点 | 现有证据路径 | 仍缺的证据 |
|---|---|---|---|
| B1 | 安装即可用：CLI 包结构 + 30 秒上手 + 一条命令自测 | `README.md`「30 秒上手」；`SKILL.md` §0/§9；`scripts/selftest.py`（56/56，rc=0） | 在官方容器 `/skills/weekly-skill` 下的真实安装测试（本机用仓库相对路径）；平台 `/input` 布局实测 |
| B2 | 端到端产物完整：`result.json` + JSONL/CSV/TriG + 合同映射 | `work/v4_validate/examples/out/`（18 件、合同 10/10、TriG 通过）；`scripts/export_nanopubs.py`、`scripts/assemble_result.py` | 官方真实 `output_contract` 案例的字段映射（只有示例 case 与合成 schema 变体） |
| B3 | 省时降本机制：失败也落机器可读 result、按 blocking 优先修、digest 省 token、异常处置表 | `SKILL.md` §5、§8、§10；`scripts/parse_paper.py` 的 digest/full 分离 | **无 baseline A/B 的时间/请求数对照**；900 秒预算下的实测耗时未做；不能声称「比未用前更快」 |

## 创新（15 分，3 点）

| # | 计分点 | 现有证据路径 | 仍缺的证据 |
|---|---|---|---|
| C1 | 自研机械核验 V01–V24（21 项有缺陷注入，3 项覆盖空白） | `scripts/verify_nanopubs.py`；`docs/QA.md`；`work/v4_validate/selftest/selftest_report.json`（33 个注入） | 与现成校验工具/人工评审的对照；V03/V09/V22 无独立缺陷注入 |
| C2 | TriG 四图结构核验 T01–T10（head/assertion/provenance/pubinfo） | `work/v4_validate/examples/out/provenance.json`（20 np、690 quads）；`work/v4_validate/real/{attention,resnet}/out/provenance.json`（各 6 np、T01–T10 ok） | 与官方 nanopub 工具/注册库的互认；TriG 未注册、未签名、无 trusty URI |
| C3 | 证据方法论：最小充分 + 跨图表两条 evidence + 冲突分组 | `resources/anchor_spec.md`；`SKILL.md` §2；真实 attention 的 `conflicts`（cg1，41.8/41.0）在 `result.json` | 人工标注一致性研究（双人标注 + Kappa）；跨图表证据的实际案例数量少 |

## 可靠（10 分，3 点）

| # | 计分点 | 现有证据路径 | 仍缺的证据 |
|---|---|---|---|
| D1 | 确定性/幂等：同输入同时间戳产物逐字节一致 | `work/v4_validate/real/attention/out_run2/`、`.../resnet/out_run2/`；18/18 + 18/18 字节全同（`work/v4_validate/metrics_summary.json`） | 跨机器、跨 Python 版本复现（只本机 Python 3.11.9） |
| D2 | 合同与 schema 稳定：合同字段按原名保留、`result.json` 有 JSON Schema | `resources/result.schema.json`（draft 2020-12）；`work/v4_validate/examples/out/result.json` 合同 10/10；selftest P09–P11 | 官方评审过的 schema；schema 目前只约束顶层，未约束 `nanopublications[]` 内部结构 |
| D3 | 可复现验证：自测 + 真实材料均给出文件 SHA-256 与命令 | `docs/EVIDENCE.md` 卡片 1–6；`work/v4_validate/metrics_summary.json`；`tests/selftest_report.json` | 第三方独立复跑签字（等级 C 未达成） |

## 生态（10 分，3 点）

| # | 计分点 | 现有证据路径 | 仍缺的证据 |
|---|---|---|---|
| E1 | GitHub 发布与入口 URL | `GITHUB_URL.txt`（第 1 行仓库 URL，第 2 行 `SKILL.md`）；根 `README.md` 文件表 | **未验证**仓库可访问；且 v5 未重新推送——仓库当前快照（commit 673c622a）是 v4 内容，SKILL 与 v5 不同，因此不能声称「仓库 = v5」（需重新推送后核验） |
| E2 | 面向复核者的文档：证据卡/计分点/验证矩阵/失败矩阵 | `docs/EVIDENCE.md`、`docs/RUBRIC.md`、`docs/VALIDATION_MATRIX.md`、`docs/FAILURE_MATRIX.md`（本包新增） | 真实评审者使用反馈；文档与后续版本的同步机制 |
| E3 | 标准与互操作：社区 nanopub 四图、18 受控谓词、JSONL/CSV 可解析 | `resources/predicate_vocabulary.json`（18 个）；`resources/nanopubs_template.json`；`nanopublications.trig/.jsonl/.csv`；`docs/METHOD.md` | 官方 nanopub 注册/签名/trusty URI（明确不做）；与第三方工具的实际交换测试 |

## GitHub（+5，单列，不计入 16 点）

| # | 计分点 | 现有证据路径 | 仍缺的证据 |
|---|---|---|---|
| G | 仓库地址与 Skill 入口（`SKILL.md`） | `GITHUB_URL.txt`：第 1 行 `https://github.com/wrunze325-dot/bohrium-nanopublication-skill`，第 2 行 `SKILL.md` | 仓库是否已推送/公开可访问、内容是否与 v5 包一致（v5 未推送，仓库快照为 v4）——**本机未联网核实，不作声明** |

## 一句话总结

本包的强证据集中在**机制存在且本地可复跑**（A1–A4、B1–B2、C1–C2、D1–D3）；
弱证据集中在**外部有效性**（无 baseline A/B、无第三方复跑、无官方合同案例、GitHub 未验证）。
上表所有「仍缺」项在补上之前，本包**不声称**对应得分或增益。
