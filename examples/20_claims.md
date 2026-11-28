# 20 条合成断言样例（20_claims.md）

> **合成示例。** 材料是 `examples/sample_source.md`：虚构作者（A. Example / B. Sample）、虚构数值、单页单栏，文中已声明 *This document is synthetic.*。**不是平台正式案例，也不是任何正式案例的结果。**

- 素材 SHA-256：`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147`
- 锚点：`p003`–`p009`（全部在第 1 页）；候选句：`CAND0001`–`CAND0042`（`make_candidates.py` 句级切分）
- 断言数：**20**（各不相同，无同义改写充数）
- 机器可读版本：`examples/nanopubs.example.json`（字段与 `resources/nanopubs_template.json` 一致）


## 一览表

| # | id | claim_type | predicate | polarity | modality | anchor | 一句话断言 |
|---|---|---|---|---|---|---|---|
| 1 | NP001 | definition | `defines` | affirm | asserted | `p004` p.1 | 缺陷簇（defect cluster）指经制造方分箱后仍保持连通的失效 die 区域 |
| 2 | NP002 | background | `correlates_with` | affirm | asserted | `p004` p.1 | 缺陷密度与良率损失在多条产线之间呈强相关；原文同句声明该相关只属统计关联 |
| 3 | NP003 | method | `uses_material` | affirm | asserted | `p005` p.1 | 该研究使用 WaferMap-6k：6,000 张 wafer map，采自两条产线（2021–2023），每张图带六类缺陷标注之一 |
| 4 | NP004 | method | `has_value` | affirm | asserted | `p005` p.1 | 训练/验证/测试划分规模为 4,200 / 900 / 900 张，采用分层抽样，随机种子固定为 13 |
| 5 | NP005 | assumption | `has_property` | negate | hypothesis | `p005` p.1 | 作者以「两条产线共享同一缺陷语义」作为合并前提，且对该前提未做检验 |
| 6 | NP006 | method | `uses_method` | affirm | asserted | `p006` p.1 | SteelMesh-Net 用 3×3 stem 加深度可分离块替换 ResNet-18 的 7×7 stem |
| 7 | NP007 | method | `uses_method` | affirm | asserted | `p006` p.1 | 训练采用交叉熵损失、AdamW 优化器（学习率 3e-4）、40 个 epoch、批大小 64 |
| 8 | NP008 | definition | `instance_of` | affirm | asserted | `p006` p.1 | SteelMesh-Net 属于深度可分离卷积网络这一类别 |
| 9 | NP009 | result | `has_property` | affirm | asserted | `p003` p.1 | SteelMesh-Net 是参数量 120 万的轻量卷积网络 |
| 10 | NP010 | method | `evaluated_on` | affirm | asserted | `p007` p.1 | 本文全部指标只在留出测试集上报告 |
| 11 | NP011 | result | `outperforms` | affirm | asserted | `p007` p.1 | 在 900 张图的留出测试集上，SteelMesh-Net 的 top-1 准确率比 ResNet-18 高 1.3 个百分点 |
| 12 | NP012 | result | `decreases` | affirm | asserted | `p007` p.1 | 当图中缺陷簇多于 3 个时，上述准确率优势下降到 0.2 个百分点 |
| 13 | NP013 | result | `increases` | affirm | asserted | `p007` p.1 | 留出测试集上的 macro-F1 从 0.914 提高到 0.932 |
| 14 | NP014 | result | `decreases` | affirm | asserted | `p007` p.1 | 单片推理时延从 11.7 ms 降到 6.4 ms（同一片 T4 GPU） |
| 15 | NP015 | finding | `underperforms` | affirm | asserted | `p007` p.1 | 在最稀有缺陷类上，SteelMesh-Net 的 recall 低于基线（0.71 对 0.78） |
| 16 | NP016 | limitation | `causes` | negate | asserted | `p007` p.1 | 作者把时延下降归因于更小的 stem，并明确否定该块本身带来推理加速 |
| 17 | NP017 | finding | `contradicts` | negate | asserted | `p008` p.1 | 更轻的模型在验证集上未出现准确率下降，该结果与作者预期相反 |
| 18 | NP018 | finding | `associated_with` | affirm | hedged | `p008` p.1 | 参数量与推理时延同部署成本相关，但该测量只来自单一 GPU 型号 |
| 19 | NP019 | finding | `supports` | affirm | hedged | `p008` p.1 | 本文准确率结果支持「更小的 stem 对 64×64 输入已经足够」这一主张 |
| 20 | NP020 | limitation | `has_limitation` | negate | asserted | `p009` p.1 | 该评测只覆盖单一数据集与单一 GPU，时延数字无法外推到其它硬件 |


## 逐条明细

### 1. NP001 — 缺陷簇（defect cluster）指经制造方分箱后仍保持连通的失效 die 区域

| 字段 | 值 |
|---|---|
| claim_type | `definition` |
| source_candidate_id / derived_from | `CAND0015` / `[CAND0015]` |
| subject | A defect cluster — `local:defect_cluster` |
| predicate | `defines` |
| predicate_surface | A defect cluster is a connected region of failing dies that survives the manufacturer's binning step |
| object | a connected region of failing dies that survives the manufacturer's binning step — `local:def_connected_failing_dies` |
| qualifiers | scope=定义性陈述，全篇适用; other=术语定义，不是实验结果 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p004` p.1, support=`direct`, covers=`subject, predicate, object`, fig_table_ref=null |
| quote | A defect cluster is a connected region of failing dies that survives the manufacturer's binning step. |
| why_not_shorter | 该句是完整定义；再短会丢掉“经分箱仍连通”这一区分条件 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 原文以 is a … that survives 直接给出定义，无弱化词 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 2. NP002 — 缺陷密度与良率损失在多条产线之间呈强相关；原文同句声明该相关只属统计关联

| 字段 | 值 |
|---|---|
| claim_type | `background` |
| source_candidate_id / derived_from | `CAND0016` / `[CAND0016]` |
| subject | Defect density — `local:defect_density` |
| predicate | `correlates_with` |
| predicate_surface | are strongly correlated across production lines |
| object | yield loss — `local:yield_loss` |
| qualifiers | scope=跨产线的观测相关; location=多条产线; other=原文同句：this correlation does not establish that density causes yield loss；本断言据此停在 correlates_with，不升级为 causes（V18） |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p004` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Defect density and yield loss are strongly correlated across production lines |
| why_not_shorter | 再短会丢掉 across production lines 这一范围限定；同句的因果否认写在 qualifiers.other |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `medium` / `text_explicit` — 原文只给 strongly correlated 的定性说法，未给相关系数与样本量 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 3. NP003 — 该研究使用 WaferMap-6k：6,000 张 wafer map，采自两条产线（2021–2023），每张图带六类缺陷标注之一

| 字段 | 值 |
|---|---|
| claim_type | `method` |
| source_candidate_id / derived_from | `CAND0018` / `[CAND0018]` |
| subject | WaferMap-6k — `local:dataset_wafermap6k` |
| predicate | `uses_material` |
| predicate_surface | contains 6,000 wafer maps collected from two fabrication lines |
| object | 6,000 wafer maps — `local:value_6000_maps` |
| qualifiers | scope=本文全部实验; population=六类缺陷标注; time=2021–2023; location=两条产线; units=wafer maps; other=标注由工艺工程师分配 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p005` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | WaferMap-6k contains 6,000 wafer maps collected from two fabrication lines between 2021 and 2023, and every map carries one of six defect categories assigned by process engineers. |
| why_not_shorter | 该句同时给出规模、产线、时间窗与类别数；再短会丢掉其中任一限定 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 数据集名称、规模、产线与类别数在同一句明确写出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 4. NP004 — 训练/验证/测试划分规模为 4,200 / 900 / 900 张，采用分层抽样，随机种子固定为 13

| 字段 | 值 |
|---|---|
| claim_type | `method` |
| source_candidate_id / derived_from | `CAND0019` / `[CAND0019]` |
| subject | a stratified split — `local:split_config` |
| predicate | `has_value` |
| predicate_surface | a stratified split of 4,200 training, 900 validation and 900 test maps |
| object | 4,200 training, 900 validation and 900 test maps — `local:value_split_4200_900_900` |
| qualifiers | scope=WaferMap-6k 的划分; conditions=分层抽样 (stratified); units=wafer maps per split; other=随机种子 13 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p005` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | We use a stratified split of 4,200 training, 900 validation and 900 test maps, and we fix the random seed at 13. |
| why_not_shorter | 种子 13 与 stratified 都在同一句里；再短会丢掉可复现性信息 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 三档规模与种子值在同句逐一给出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 5. NP005 — 作者以「两条产线共享同一缺陷语义」作为合并前提，且对该前提未做检验

| 字段 | 值 |
|---|---|
| claim_type | `assumption` |
| source_candidate_id / derived_from | `CAND0021` / `[CAND0021]` |
| subject | both fabrication lines — `local:two_lines` |
| predicate | `has_property` |
| predicate_surface | We assume that both fabrication lines share the same defect semantics, and we did not test this assumption |
| object | the same defect semantics — `local:assumption_shared_semantics` |
| qualifiers | scope=跨产线合并与全部结论; conditions=该前提成立时，跨产线合并与后续结论才成立; location=两条产线; other=polarity=negate 指的是“未检验”这一否定，不是否定该前提本身；断言前半段与 quote 的 We assume 对应 |
| polarity / modality | `negate` / `hypothesis` |
| evidence | `p005` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | We assume that both fabrication lines share the same defect semantics, and we did not test this assumption. |
| why_not_shorter | 后半句（未验证）是这条前提的诚实边界，删掉会把假设说成已确立事实 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 原文用 assume 明示，并在同句声明 did not test |
| status / conflict_group / dup_of | `asserted` / null / null |

### 6. NP006 — SteelMesh-Net 用 3×3 stem 加深度可分离块替换 ResNet-18 的 7×7 stem

| 字段 | 值 |
|---|---|
| claim_type | `method` |
| source_candidate_id / derived_from | `CAND0022` / `[CAND0022]` |
| subject | SteelMesh-Net — `local:steelmesh_net` |
| predicate | `uses_method` |
| predicate_surface | replaces the 7×7 stem of ResNet-18 with a 3×3 stem followed by a depthwise separable block |
| object | a 3×3 stem followed by a depthwise separable block — `local:method_3x3_stem_dwsep` |
| qualifiers | conditions=stem 之后沿用 ResNet-18 结构; comparator=ResNet-18 的 7×7 stem; other=六层卷积网络 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p006` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | replaces the 7×7 stem of ResNet-18 with a 3×3 stem followed by a depthwise separable block |
| why_not_shorter | 再短会丢掉被替换对象（ResNet-18 的 7×7 stem），而这正是该方法与基线的定义性差别 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 方法段以 replaces A with B 明确给出替换关系 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 7. NP007 — 训练采用交叉熵损失、AdamW 优化器（学习率 3e-4）、40 个 epoch、批大小 64

| 字段 | 值 |
|---|---|
| claim_type | `method` |
| source_candidate_id / derived_from | `CAND0023` / `[CAND0023]` |
| subject | Training — `local:training_recipe` |
| predicate | `uses_method` |
| predicate_surface | Training uses cross-entropy loss, the AdamW optimizer with a learning rate of 3e-4, and 40 epochs at a batch size of 64 |
| object | cross-entropy loss, the AdamW optimizer with a learning rate of 3e-4, and 40 epochs at a batch size of 64 — `local:method_training_recipe` |
| qualifiers | scope=两个模型共用; conditions=两个模型共享同一训练配方与输入分辨率; units=learning rate / epochs / batch size |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p006` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Training uses cross-entropy loss, the AdamW optimizer with a learning rate of 3e-4, and 40 epochs at a batch size of 64. |
| why_not_shorter | 四个训练超参在同一句里；删任一项都无法复现该配方 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 配方逐项列出，无弱化词 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 8. NP008 — SteelMesh-Net 属于深度可分离卷积网络这一类别

| 字段 | 值 |
|---|---|
| claim_type | `definition` |
| source_candidate_id / derived_from | `CAND0025` / `[CAND0025]` |
| subject | SteelMesh-Net — `local:steelmesh_net` |
| predicate | `instance_of` |
| predicate_surface | is an instance of a depthwise separable convolutional network |
| object | a depthwise separable convolutional network — `local:class_dwsep_cnn` |
| qualifiers | other=依据是 stem 之后每个卷积都被分解为 depthwise 与 pointwise 两步 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p006` p.1, support=`direct`, covers=`subject, predicate, object`, fig_table_ref=null |
| quote | SteelMesh-Net is an instance of a depthwise separable convolutional network |
| why_not_shorter | 再短只剩 SteelMesh-Net，丢掉类属关系；后置 because 从句为该归类提供依据，故写在 qualifiers.other |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 原文用 is an instance of 直接归类 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 9. NP009 — SteelMesh-Net 是参数量 120 万的轻量卷积网络

| 字段 | 值 |
|---|---|
| claim_type | `result` |
| source_candidate_id / derived_from | `CAND0011` / `[CAND0011]` |
| subject | SteelMesh-Net — `local:steelmesh_net` |
| predicate | `has_property` |
| predicate_surface | a lightweight convolutional network with 1.2 million parameters |
| object | 1.2 million parameters — `local:value_params_1_2m` |
| qualifiers | comparator=与 ResNet-18 对比（原文未给其参数量）; units=million parameters |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p003` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | a lightweight convolutional network with 1.2 million parameters |
| why_not_shorter | 再短只剩 lightweight，会丢掉 1.2M 这个可核验的量 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 摘要在同一短语里给出定性说法与参数量 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 10. NP010 — 本文全部指标只在留出测试集上报告

| 字段 | 值 |
|---|---|
| claim_type | `method` |
| source_candidate_id / derived_from | `CAND0027` / `[CAND0027]` |
| subject | every number — `local:reported_numbers` |
| predicate | `evaluated_on` |
| predicate_surface | report every number on the held-out test split |
| object | the held-out test split — `local:test_split` |
| qualifiers | scope=留出测试集; population=900 张测试图; other=原文同句的 never on the validation split 表明验证集不用于报告；为让 polarity 与证据一致，quote 只取肯定半句，否定半句记在这里 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | We report every number on the held-out test split |
| why_not_shorter | 取到测试集为止即可确定评测口径；再往后包含 never 从句，会让 polarity 与主关系不一致 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 评测口径由一句明确声明固定 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 11. NP011 — 在 900 张图的留出测试集上，SteelMesh-Net 的 top-1 准确率比 ResNet-18 高 1.3 个百分点

| 字段 | 值 |
|---|---|
| claim_type | `result` |
| source_candidate_id / derived_from | `CAND0028` / `[CAND0028]` |
| subject | SteelMesh-Net — `local:steelmesh_net` |
| predicate | `outperforms` |
| predicate_surface | outperforms ResNet-18 by 1.3 accuracy points |
| object | ResNet-18 — `local:resnet18` |
| qualifiers | scope=留出测试集（held-out test split of 900 maps）; conditions=同一训练配方与输入分辨率; comparator=ResNet-18; units=accuracy points (top-1) |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | On the held-out test split of 900 maps, SteelMesh-Net outperforms ResNet-18 by 1.3 accuracy points. |
| why_not_shorter | 再短会丢掉 900 张图的评测集限定或 1.3 的差值，两者都是判断该断言真假所必需 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 正文同句给出评测集、对比模型与差值 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 12. NP012 — 当图中缺陷簇多于 3 个时，上述准确率优势下降到 0.2 个百分点

| 字段 | 值 |
|---|---|
| claim_type | `result` |
| source_candidate_id / derived_from | `CAND0029` / `[CAND0029]` |
| subject | The improvement — `local:accuracy_gain` |
| predicate | `decreases` |
| predicate_surface | falls to 0.2 accuracy points on maps that contain more than three defect clusters |
| object | 0.2 accuracy points — `local:value_0_2_points` |
| qualifiers | scope=留出测试集; population=缺陷簇多于 3 个的 wafer map; conditions=图中缺陷簇多于 3 个; comparator=ResNet-18; units=accuracy points; other=该下降相对 NP011 的 1.3 个百分点而言 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | The improvement falls to 0.2 accuracy points on maps that contain more than three defect clusters. |
| why_not_shorter | 条件（多于 3 个缺陷簇）与数值在同句；删掉条件就变成无条件下降，语义完全不同 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 条件与数值同句给出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 13. NP013 — 留出测试集上的 macro-F1 从 0.914 提高到 0.932

| 字段 | 值 |
|---|---|
| claim_type | `result` |
| source_candidate_id / derived_from | `CAND0030` / `[CAND0030]` |
| subject | Macro-F1 — `local:metric_macro_f1` |
| predicate | `increases` |
| predicate_surface | increases from 0.914 to 0.932 |
| object | 0.932 — `local:value_macro_f1_0_932` |
| qualifiers | scope=留出测试集; comparator=ResNet-18（0.914）; units=macro-F1; other=起点值 0.914 属于基线，写在 comparator 里 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Macro-F1 increases from 0.914 to 0.932. |
| why_not_shorter | 起止值都在句内；只留 0.932 就看不出变化方向与幅度 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 起止值同句给出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 14. NP014 — 单片推理时延从 11.7 ms 降到 6.4 ms（同一片 T4 GPU）

| 字段 | 值 |
|---|---|
| claim_type | `result` |
| source_candidate_id / derived_from | `CAND0031` / `[CAND0031]` |
| subject | Inference latency — `local:latency_per_wafer` |
| predicate | `decreases` |
| predicate_surface | decreases from 11.7 ms to 6.4 ms per wafer |
| object | 6.4 ms per wafer — `local:value_latency_6_4ms` |
| qualifiers | scope=同一 T4 GPU 上的测量; comparator=ResNet-18（11.7 ms/wafer）; location=同一 T4 GPU; units=ms per wafer |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Inference latency decreases from 11.7 ms to 6.4 ms per wafer on the same T4 GPU. |
| why_not_shorter | same T4 GPU 是硬件限定；删掉会让时延看起来可跨硬件比较 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 硬件、单位与起止值同句给出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 15. NP015 — 在最稀有缺陷类上，SteelMesh-Net 的 recall 低于基线（0.71 对 0.78）

| 字段 | 值 |
|---|---|
| claim_type | `finding` |
| source_candidate_id / derived_from | `CAND0032` / `[CAND0032]` |
| subject | SteelMesh-Net — `local:steelmesh_net` |
| predicate | `underperforms` |
| predicate_surface | underperforms the baseline on the rarest defect class, with recall of 0.71 against 0.78 |
| object | the baseline — `local:resnet18` |
| qualifiers | scope=留出测试集; population=最稀有缺陷类; comparator=ResNet-18（the baseline）; units=recall; other=保留原文自陈的劣势，不做选择性摘录 |
| polarity / modality | `affirm` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | SteelMesh-Net underperforms the baseline on the rarest defect class, with recall of 0.71 against 0.78. |
| why_not_shorter | 类别限定与两个 recall 值同在一句；删任一项都无法判断劣势落在哪一类 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 劣势与两个数值同句给出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 16. NP016 — 作者把时延下降归因于更小的 stem，并明确否定该块本身带来推理加速

| 字段 | 值 |
|---|---|
| claim_type | `limitation` |
| source_candidate_id / derived_from | `CAND0034` / `[CAND0034]` |
| subject | the depthwise separable block — `local:dwsep_block` |
| predicate | `causes` |
| predicate_surface | we do not claim that the block itself speeds up inference |
| object | inference — `local:inference_speedup` |
| qualifiers | scope=本文实验; comparator=更小的 stem（原文给出的替代归因）; other=块只贡献参数减少；polarity=negate 表示否定“块本身导致加速”这条因果 |
| polarity / modality | `negate` / `asserted` |
| evidence | `p007` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Because the depthwise separable block lowers the parameter count, the latency reduction follows from the smaller stem, and we do not claim that the block itself speeds up inference. |
| why_not_shorter | 否定依赖前半句给出的替代归因（latency reduction follows from the smaller stem）；只引后半句看不出在否什么 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 原文以 we do not claim 明确否定该机制 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 17. NP017 — 更轻的模型在验证集上未出现准确率下降，该结果与作者预期相反

| 字段 | 值 |
|---|---|
| claim_type | `finding` |
| source_candidate_id / derived_from | `CAND0035` / `[CAND0035]` |
| subject | the lighter model — `local:model_lighter` |
| predicate | `contradicts` |
| predicate_surface | did not lose accuracy |
| object | accuracy — `local:metric_accuracy` |
| qualifiers | scope=验证集（validation split）; other=polarity=negate 对应 did not lose；被否定的是“掉准确率”这一预期内的关系 |
| polarity / modality | `negate` / `asserted` |
| evidence | `p008` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Contrary to our expectation, the lighter model did not lose accuracy on the validation split. |
| why_not_shorter | on the validation split 是评测集限定，且 did not lose 的否定结构必须整句保留 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 反预期结果与评测集同句给出 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 18. NP018 — 参数量与推理时延同部署成本相关，但该测量只来自单一 GPU 型号

| 字段 | 值 |
|---|---|
| claim_type | `finding` |
| source_candidate_id / derived_from | `CAND0036` / `[CAND0036]` |
| subject | Parameter count and inference latency — `local:params_latency` |
| predicate | `associated_with` |
| predicate_surface | are associated with deployment cost |
| object | deployment cost — `local:deployment_cost` |
| qualifiers | scope=单一 GPU 型号上的测量; conditions=测量限于单一 GPU 型号; location=单一 GPU; other=原文用 although 给外部效度限定；未建立因果，故不用 causes |
| polarity / modality | `affirm` / `hedged` |
| evidence | `p008` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Parameter count and inference latency are associated with deployment cost, although our measurements come from a single GPU model. |
| why_not_shorter | although 从句是该关联的外部效度限定；删掉会把单卡测量说成通用结论 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `medium` / `text_explicit` — 关联为定性陈述，原文自带单卡限定，故不给 high |
| status / conflict_group / dup_of | `asserted` / null / null |

### 19. NP019 — 本文准确率结果支持「更小的 stem 对 64×64 输入已经足够」这一主张

| 字段 | 值 |
|---|---|
| claim_type | `finding` |
| source_candidate_id / derived_from | `CAND0037` / `[CAND0037]` |
| subject | Our accuracy figures — `local:accuracy_figures` |
| predicate | `supports` |
| predicate_surface | support the claim that a smaller stem is sufficient |
| object | a smaller stem is sufficient for 64×64 wafer maps — `local:claim_smaller_stem_sufficient` |
| qualifiers | scope=64×64 输入分辨率; population=六类缺陷的 wafer map; other=支持关系仅来自同一数据集，跨数据集检验属人工判断 |
| polarity / modality | `affirm` / `hedged` |
| evidence | `p008` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Our accuracy figures support the claim that a smaller stem is sufficient for 64×64 wafer maps. |
| why_not_shorter | for 64×64 wafer maps 是该主张的分辨率限定，删掉会变成普适主张 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `medium` / `text_explicit` — support 是论证关系而非数值比较，且未跨数据集检验 |
| status / conflict_group / dup_of | `asserted` / null / null |

### 20. NP020 — 该评测只覆盖单一数据集与单一 GPU，时延数字无法外推到其它硬件

| 字段 | 值 |
|---|---|
| claim_type | `limitation` |
| source_candidate_id / derived_from | `CAND0039` / `[CAND0039]` |
| subject | Our evaluation — `local:evaluation` |
| predicate | `has_limitation` |
| predicate_surface | do not transfer to other hardware |
| object | the latency numbers — `local:latency_numbers` |
| qualifiers | scope=本研究的评测范围; conditions=时延结论的外推受硬件限制; location=单一 GPU; other=作者自陈局限；polarity=negate 对应 do not transfer |
| polarity / modality | `negate` / `asserted` |
| evidence | `p009` p.1, support=`direct`, covers=`subject, predicate, object, qualifier`, fig_table_ref=null |
| quote | Our evaluation covers a single dataset and one GPU model, so the latency numbers do not transfer to other hardware. |
| why_not_shorter | so the latency numbers do not transfer 是该局限的后果；删掉只剩描述，看不出结论边界 |
| provenance | `src:wafer-steelmesh-2025` / sha256=`8b2fe66e7a6b79d912599d44eb5b793a8ecfbe9af5aac1c3a8b9c80c3ad95147` / `agent_assertion_extraction` |
| confidence | `high` / `text_explicit` — 局限与后果在同一句由 so 连接 |
| status / conflict_group / dup_of | `asserted` / null / null |


## 覆盖情况（自检）

- predicate 覆盖 17/18：`associated_with`、`causes`、`contradicts`、`correlates_with`、`decreases`×2、`defines`、`evaluated_on`、`has_limitation`、`has_property`×2、`has_value`、`increases`、`instance_of`、`outperforms`、`supports`、`underperforms`、`uses_material`、`uses_method`×2
  （未出现：`part_of`，词条见 `resources/predicate_vocabulary.json`）
- claim_type 覆盖 7/7：`assumption`×1、`background`×1、`definition`×2、`finding`×4、`limitation`×2、`method`×5、`result`×5
- 刻意覆盖的难点：两方法对比（NP011 优势 / NP015 劣势）、条件限定（NP012「缺陷簇多于 3 个时优势降到 0.2」）、否定（NP016 否定块导致加速 / NP017 未掉准确率 / NP020 无法外推）、情态 hedge（NP018 / NP019）、相关非因果（NP002）、未验证假设（NP005）、作者自陈局限（NP020）
- `covers` 只使用核验器允许的四个角色：`subject` / `predicate` / `object` / `qualifier`；数字、条件、比较对象都归入 `qualifier`


### 关于 polarity 的两处判断

- **NP005**：quote 同时含 `We assume` 与 `did not test`，断言前半为肯定、后半为否定；`polarity=negate` 标注的是「未检验」这一否定，不是否定该前提本身。
- **NP016 / NP017 / NP020**：证据句本身含否定（`do not claim` / `did not lose` / `do not transfer`），核验口径要求 `polarity=negate` 与证据一致；断言正文也把否定写出来，避免把否定读成肯定。
- **NP002**：原文同句既给相关又否认因果，本 Skill 用 `correlates_with` + `qualifiers.other` 记录否认，不另写 `causes`，也不把相关说成因果。

