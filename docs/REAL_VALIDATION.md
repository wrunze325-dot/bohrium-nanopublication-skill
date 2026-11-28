# 本地真实材料验证（REAL_VALIDATION）

本页只记录**本机用公开论文 PDF 跑完整流水线**的结果：验证 Skill 自己的行为，**不是平台成绩**，未提交平台、未调用评测接口。

## 1. 材料与方法

| case | 材料 | 类型 | 解析页数 / 栏 | 段落 | 候选句 |
|---|---|---|---|---|---|
| attention | arXiv:1706.03762v7《Attention Is All You Need》 | 文本 PDF，单栏 | 15 / 15 页均 1 栏 | 316 | 549 |
| resnet | arXiv:1512.03385v1《Deep Residual Learning…》 | 文本 PDF，双栏 | 12 / 8 页双栏（gutter 300.1–308.9） | 763 | 1305 |
| scanned | 扫描件（无文字层） | 图片 PDF | 1 / — | 0 | 0（拒绝生成） |
| locked | 加密 PDF（需密码） | 加密 | 0 可读 | 0 | 0（拒绝生成） |

流程：`parse_paper → make_candidates →（人工阅读解析产物写 nanopubs.json）→ verify_nanopubs → export_nanopubs → assemble_result`。
断言沿用**已人工审阅的旧版 nanopubs.json，一条未改**；输入为旧 `work/real/{case}/input` 的字节复制（sha256 一致）。产物在 `work/release_real/<case>/{input,work,out}`。

## 2. 结果（本次 release 复跑）

两篇文本材料各 **6 条断言（共 6+6）**，每条断言 1–2 条证据（共 8 条 evidence）：

| case | verify | 断言 / evidence | export | assemble（合同） | TriG | 元数据 |
|---|---|---|---|---|---|---|
| attention | **pass 24/24**，blocking 0 / major 0 | 6 / 8 | partial（rc1） | **10/10 字段**，artifacts 18 | T01–T10 ok | authors 8 人、arXiv 1706.03762 v7、venue NIPS 2017 ✅ |
| resnet | **pass 24/24**，blocking 0 / major 0 | 6 / 8 | partial（rc1） | **10/10 字段**，artifacts 18 | T01–T10 ok | authors 4 人、arXiv 1512.03385 v1、venue null（原文无清晰 venue 行） |
| scanned | 未跑（无可核验对象） | 0 | failed | failed，0 断言 | 无 | — |
| locked | 未跑 | 0 | failed | failed，0 断言 | 无 | — |

- attention / resnet 的 `overall = 1.0` 是 **mechanical_ratio**：V05 锚点解析率、V07 引文保真、V10 数字出处、V11 字面出现、V12 受控谓词、V20 置信度六项输入全为 1.0 的均值；**不是断言为真的概率，也不是平台分数**。
- V07 引文保真 8/8 exact；V10 数字 missing 0（attention 26 个数字、resnet 60 个，均可在引文或原文找到）；V21 版本/DOI 一致性 issues 0。
- TriG 采用四条命名图（Head/Assertion/Provenance/PubInfo）+ T01–T10 十条件自检，全过；**未注册、未签名、不是 trusty URI**。
- 失败材料如实 `failed`、0 断言、`handoff=blocked`；`status_reason` 写明未能从材料提取任何文字（即无可读文字），第一条 `next_action` 是查材料（加密/无文字层/损坏后重跑），**不是"撰写 nanopubs"**。

### 幂等

旧 `work/real_recheck` 在同一 `generated_at=2026-11-27T00:00:00+08:00`（同 T）下两次运行：`out` 与 `out_run2` 在 attention/resnet **18/18 文件字节一致**。本次 release 复跑与旧运行比：attention 12/18、resnet 13/18 字节一致，差异只有输入路径前缀、运行时间戳，以及本次修复后 attention 作者已解析（uncertainties 25→24）；文本内核、断言、claims/evidence/JSONL/TriG 等核心文件字节一致。

## 3. 已知限制（本次实测暴露）

- **ResNet 双栏串行**：部分段落左右栏文字逐字交错（如 `p574`），CIFAR-10（Table 6）与 1202 层结果无法给出可核验 quote，故不抽、不猜。
- **复杂表格单元格**：表单元格文本并入正文、行列对齐丢失，Table 2 无法用来裁决 attention 摘要 41.8 / 正文 41.0 的内部冲突，整体只能 `partial`。
- **DOI 未联网**：只做格式检查，两篇 DOI 均解析为 null。
- **语义等价 / 最小充分**：机器只能查锚点、连续性、数字与字面出现，断言是否语义等价、quote 是否最小充分仍需人工。
- **OCR 成功路径未测**：只验证了"无 OCR 后端时如实失败"，装 OCR 后的成功链路未覆盖。

以上均为本机单次运行的事实记录，不构成质量或成绩结论。
