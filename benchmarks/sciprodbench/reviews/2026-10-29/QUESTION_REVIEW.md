# SciProdBench 逐题审查（正式汇总）

范围：化学45题、计算机50题、物理44题，共139题、2378条。生物45题跳过。所有修订建议待用户确认；源数据和成绩未改。

以下结论以最终criterion-wins策略为准；没有未发现问题即已证明正确的含义。

## chemistry / q_029f2a3b (RRE, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

针对硬碳储钠 early plateau 区表观扩散系数下降的来源判别（SEI 界面阻力增加 vs 孔内吸附饱和/积累/传输动力学变化），请在沙盒中完成定量分离：(1) 用等效电路+反应-扩散模型生成合成 GITT/PITT 瞬态，按标准公式从弛豫曲线反演表观扩散系数 D_app 随 SOC 的变化；(2) 实现 DRT（分布弛豫时间，Tikhonov 正则化）对合成 EIS 谱解卷积，分离至少两个时间常数（SEI 界面 vs 孔内传输）并归属；(3) 建立吸附位点逐步饱和+静电排斥增强+化学势梯度降低的孔内动力学模型，模拟其对 D_app 的影响；(4) 设置『预成膜对照』『不同孔结构硬碳』『温度依赖（Arrhenius 提取活化能）』三组数值对照，将 SEI 阻力贡献与孔内 Na 积累贡献定量拆分；(5) 绘制 D_app vs SOC、DRT 谱、Arrhenius 图、各机制贡献堆叠图；(6) 总结 early plateau 动力学变慢主要归因 SEI 还是孔内积累，并量化两者权重与不确定度。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表。

### 本题记录

- [CHEM-q_029f2a3b-01](ISSUES.md#chem-q_029f2a3b-01)：覆盖建议（先核对verifier）；涉及 EC-4, EC-6, EC-7, IF-2。报告AXIS rubric未直接检查如下冻结题干的执行内容：相对于冻结query，必须运行Python、生成瞬态、执行Tikhonov DRT、报告数表及四类图与贡献不确定度。现rubric仅要求思路，定量与温度分析还降为nice；同时把query未请求的SAXS纳入must。此结论不涉及实际运行是否另有instruction。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_0a9ba122 (RRE, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

请针对 AgCu NW 催化 CO₂RR 中『operando Raman 较高 *CO 覆盖度与乙烯/C₂+ 选择性相关』是否足以证明高 *CO 覆盖主导对称 *CO–*CO 偶联，请在沙盒中建立微观动力学模型区分混杂因素给出完整的研究分析报告：(1) 写出含 *CO 覆盖度、对称 *CO–*CO 偶联与非对称 *CO–*CHO 偶联竞争、并引入 Ag–Cu 界面位点、局域电场、阳离子环境、CO spillover 作为可调参数的 CO₂RR 反应网络；(2) 模拟 C₂+ 选择性随 *CO 覆盖度的变化，并在『等 *CO 覆盖度』约束下改变界面/电场/阳离子，检验选择性是否仍变化；(3) 计算覆盖度与 C₂ 选择性的相关性在固定/不固定混杂因素时的差异，做偏相关与敏感性分析；(4) 模拟 CO 共进料、阳离子/局部电场调控、*COCO/*COCHO 比例随条件的变化；(5) 绘制选择性 vs 覆盖度（分混杂因素）、敏感性条形图、偶联路径占比图；(6) 论证该相关性能否证明对称偶联主导，并给出区分实验设计。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表。

### 本题记录

- [CHEM-q_0a9ba122-01](ISSUES.md#chem-q_0a9ba122-01)：覆盖建议（先核对verifier）；涉及 EC-3, EC-6, IF-1, SI-5。报告AXIS rubric未直接检查如下冻结题干的执行内容：冻结query要求反应网络、实际Python模拟、偏相关/敏感性与三类图。rubric主要奖励提出实验和逻辑，未使执行结果成为核心要求；可只交研究设想却满足大部分标准。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_29363884 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

为什么把分子析氢催化剂的循环伏安分析建立在“电子转移足够快并满足能斯特行为”这个前提上；如果电子转移并不快，那么用 ECEC 区域 KT2 的峰电位经验公式去解析异裂产氢路径时，得到的速率常数或机理归属会不会系统性失真？ / Why is the cyclic-voltammetric analysis of molecular proton-reduction catalysts built on the assumption that electron-transfer steps are fast and Nernstian? If electron transfer is not actually fast, would applying the empirical peak-potential relation derived for the KT2 zone of an ECEC mechanism systematically distort the extracted rate constants or the mechanistic assignment of the heterolytic H2-evolution pathway?

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_2f8a9cfb (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

为什么要用方形热力学循环去表述 [CoIII(CR14)Cl2]+ 与 CH3CN、Cl− 和酸之间的配位/去配位平衡；如果把循环中的配位平衡常数和标准电位联立拟合，能不能定量分辨“氯去配位”与“胺氮质子化”哪一条路径更能解释催化伏安曲线前沿区给出的动力学常数？ / Why is a square thermodynamic scheme the right way to formulate the coordination/decoordination equilibria of [CoIII(CR14)Cl2]+ with CH3CN, Cl−, and acid; if the association constants and standard potentials in that scheme are globally fitted, can one quantitatively distinguish whether chloride decoordination or amine protonation better accounts for the rate constant extracted from the foot of the catalytic voltammogram?

### 本题记录


## chemistry / q_2fccad9b (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

为什么不先在 GEO 的 GSE44245 人淋巴细胞 γ 射线表达谱上定量检验“候选药物逆转辐射响应”的稳健性，再决定把来那度胺和氯沙坦送入体内验证？比如如果更换差异基因阈值或相似度指标，候选排序会不会明显改变？ / Why not first quantify the robustness of the “reversal of radiation response” criterion on the human lymphocyte γ-ray expression profiles in GEO dataset GSE44245 before moving lenalidomide and losartan into in vivo validation? For example, would the candidate ranking change substantially if the differential-expression threshold or similarity metric were varied?

### 本题记录

- [CHEM-q_2fccad9b-01](ISSUES.md#chem-q_2fccad9b-01)：正文确认问题；涉及 SI-4。同条primary_scoring_behavior明确写‘不确定性’，criterion/failure却成‘不需要证据支持性’，评分含义错误。

## chemistry / q_3958c913 (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

3.21 Å 的 Pd–Au 距离只能证明 Pd 与 Au 形成结构上相邻的二聚体，还是也能支持 Au/S 参与 H₂ 解离的功能协同？若要从“结构邻近”推进到“功能协同”，应优先比较哪些反应路径量：H₂ 吸附能、H–H 解离过渡态能垒、Pd/Au/S 对过渡态的相互作用能、Bader 电荷转移、H–H 键长伸长或 COHP/EDA 轨道相互作用？

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_39c79c56 (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在研究“温度控释 GAL4 激活”系统时，应如何设计含葡萄糖与非葡萄糖（如棉子糖/半乳糖）培养基的转录组学 2×2 对照实验，以在全局基因表达谱中精准解耦物理温度激发的特异性效应与底物引发的葡萄糖阻遏效应？

### 本题记录

- [CHEM-q_39c79c56-02](ISSUES.md#chem-q_39c79c56-02)：正文确认问题；涉及 IF-1。criterion让被评答案承担‘Penalize answers’行为，语法和评价对象错误；failure_mode才表达正确的设计解释缺失。

## chemistry / q_3dd249c7 (RR, 18条)

逐条核对已完成。正文确认问题1组；题干版本待对齐1组 未发现问题不等于保证所有科学事实正确。

### 题干

在基于 liposome-water distribution ratio 或 membrane–water distribution ratio 的 baseline toxicity 模型中，常把临界膜负荷视为近似常数，并据此将 QSAR 从中性疏水化学物扩展到亲水、阴离子或其他离子化有机物。这个常数 CMB 前提究竟是 baseline narcosis 的一般生物物理规律，还是在特定细胞系、暴露时间、pH、培养基组成和自由浓度校正方式下成立的经验近似？

### 本题记录

- [CHEM-q_3dd249c7-02](ISSUES.md#chem-q_3dd249c7-02)：正文确认问题；涉及 SI-2。前三步只说明膜水分配比随pH变化，不能自动推出膜内临界负荷变化。若Dlip/w(pH)与Cfree正确匹配，恒定CMB模型允许水相效应浓度随pH变而CMB仍相同；现条目将这个未经证明的跳步设为must。
- [CHEM-q_3dd249c7-03](ISSUES.md#chem-q_3dd249c7-03)：题干版本待对齐；涉及 SI-1, SI-4。来源子图确有0.8837斜率和24h，但冻结query没有给出论文身份、数据斜率或24h条件。SI-1的must强制把隐藏背景当已知观测；SI-4为nice风险较低。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

## chemistry / q_3dd2a48e (RR, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道增强版三阶段模型与《Hard carbons for sodium-ion batteries》综述中传统图景的差异，究竟是源于对富电子区域吸附作用的重新定义，还是仅仅因为平台初期过程判读标准的改变？哪些特定的电化学观测项足以让我们判定这种模型演进具有物理机制上的必要性，而非仅仅是人为划定平台区起点的结果？

### 本题记录


## chemistry / q_46ebca37 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 LLM-RDF 自动化高通量筛选和动力学采样流程中，12s 在 DMSO 中表现更好的结论是否可能受到平台因素放大，例如自动取样时停止摇晃/恢复摇晃、开放空气暴露时间、淬灭效率、液体转移误差、峰重叠和自动积分策略？如何通过手动复现实验、盲法谱图重积分、内标校正、随机化孔位、固定空气暴露时间、淬灭验证和 DMSO/MeCN 同平台同批次对照，判断该差异是溶剂真实动力学效应，而非自动化流程伪差？

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_4ae2ca2c (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 HVI-CADA 高价碘(III)催化不对称酚类去芳构化数据集中，比较 LASSO、SVM、KNN、决策树、随机森林和 XGBoost 时，用训练集内部五折交叉验证 R² 进行模型筛选，可以避免外部测试集信息泄漏；但 R² 是否足以反映模型对 ee 或 ΔΔG‡ 的实际预测价值？若最终目标是指导催化剂选择，是否应同时比较交叉验证 RMSE/MAE、外部测试集 ee 误差、ΔΔG‡ 误差、对映体主方向预测准确率，以及按催化剂骨架或底物 scaffold 分组的外推测试？

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_4d20f034 (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 MEN 预测 CYP450 抑制剂时，模型同时使用 PubChem SMILES/分子图和 5 个 CYP450 亚型的 42 个底物结合位点伪序列。如何判断预测性能究竟来自 42 位点伪序列保留的 CYP 亚型特异性结合口袋信息，而不是主要由分子端 ReMLA/AHGIN 对局部子结构和全局分子图模式的强表征能力驱动？具体而言，是否应设计只替换蛋白表示、而保持分子输入、训练集划分、模型容量和训练流程不变的对照，例如：全长 CYP 序列、随机 42 位点、口袋外 42 位点、打乱顺序的 42 位点、同一 CYP 标签 one-hot、无蛋白输入，以及结构口袋描述符？若 42 位点伪序列真的提供了抑制相关信息，它应在 scaffold-split、leave-one-CYP-out、低相似度药物外部集和 15 个 TDM 药物验证中，稳定优于这些蛋白表示对照。

### 本题记录

- [CHEM-q_4d20f034-02](ISSUES.md#chem-q_4d20f034-02)：正文确认问题；涉及 EC-3。‘真实口袋信息’也可仅由残基组成携带，打乱顺序会保留AAC；原文另有顺序敏感PseAAC/DDE，所以shuffle只检测顺序相关增量，不是所有口袋信息的必要检验。强制要求优于shuffle可能错误否定真实组成信息。

## chemistry / q_5c1fc12f (RR, 15条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在同步化原代人肝细胞的高分辨率（3小时）时间序列 RNA-seq 分析中，传统基于 DESeq2 和 apeglm 的严格差异表达阈值（$|log_2FC| > 1$, $p_{adj} < 0.05$）是否会过度滤除低振幅的节律基因，进而系统性地低估“肝细胞自主生物钟”的网络规模及其对整体代谢的解释强度？

### 本题记录

- [CHEM-q_5c1fc12f-01](ISSUES.md#chem-q_5c1fc12f-01)：正文确认问题；涉及 EC-2, EC-1, SI-2。EC-1/SI-2允许两流程独立，此时DE阈值未必影响节律候选池；EC-2却必须论证已经系统排除并低估数量，迫使有条件问题变成确定事实。

## chemistry / q_5f249573 (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在分子析氢催化研究中，当质子化步骤的速率远快于电子转移时，ECEC 与 EECC 路径在循环伏安曲线上的表观峰位移动规律是否存在动力学简并性？如果仅凭峰位随浓度的线性响应无法区分这两种序列，我们需要补充哪些关键的实验判据才能唯一性地确定质子转移的先后顺序？

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_610d1119 (RR, 17条)

逐条核对已完成。正文确认问题1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

当某些体外模型得到约 26 mmol/Llip 的临界膜负荷，而残留驱动 narcosis 框架或 membrane-burden 文献中常见更高估计时，应如何区分差异来自化学适用域改变，还是来自 Cfree 测量、liposome-water distribution ratio、细胞/培养基吸附损失、离子化物种分布和脂质归一化方式不同？哪些对照实验可以验证该 CMB 是否真正不随化学性质和细胞类型变化？

### 本题记录

- [CHEM-q_610d1119-01](ISSUES.md#chem-q_610d1119-01)：正文确认问题；涉及 SI-4。在固定Dlip/w且用效应浓度反推膜负荷时CMB=Dlip/w×Cfree(effect)。忽略吸附损失而高估有效浓度，会高估而非低估CMB；正文示例方向相反。
- [CHEM-q_610d1119-02](ISSUES.md#chem-q_610d1119-02)：标签一致性；涉及 SI-5。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## chemistry / q_67739ef4 (RRE, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

针对 NMC811 的活性材料能量密度约 (760\ \mathrm{Wh,kg^{-1}}) 与 TEMPO-PMMA 的 (3.5\ \mathrm{V})、(111\ \mathrm{mAh,g^{-1}}) 并列比较是否存在指标层级不一致的问题，请在沙盒中完成多层级定量对比分析：(1) 分别计算 NMC811（约 200 mAh/g、3.8 V）、TEMPO-PMMA（111 mAh/g、3.5 V）及至少一种 n-type 有机正极在活性材料层级的比能量 active_Wh_kg，核验 NMC811 的 active_Wh_kg 是否落在 700–820 Wh/kg 范围内，并直接与 TEMPO-PMMA 的 active_Wh_kg 对比，量化指标层级口径不一致；(2) 引入活性材料质量分数（active_fraction）与利用率（utilization），将各材料换算到复合电极层级 electrode_Wh_kg；(3) 引入显式 N/P 比（负极质量比 anode_mass_ratio）、E/C 比（电解液质量比 electrolyte_mass_ratio，g/Ah）、集流体+隔膜+封装固定开销（约 18%），计算 full_cell_mass_ratio 与全电池比能量 full_cell_Wh_kg 及体积比能量 full_cell_Wh_L；(4) 基于溶解度（solubility_mM）、电导率（conductivity_S_cm）、面容量（loading_mAh_cm2）、200 次循环保持率（cycle_retention_200）和多价离子脱溶剂化能（desolvation_eV）构建商业化风险评分 commercial_risk_0_1（0–1），材料覆盖至少 inorganic_Li_intercalation、p_type_organic 两类，输出 normalized_energy_table.csv；(5) 绘制各材料在活性材料/电极/全电池三层级的 Wh/kg 对比柱状图，以及 commercial_risk_0_1 雷达图/热图；(6) 验证 NMC811 的 full_cell_Wh_kg 是否超过最优有机正极 full_cell_Wh_kg 的 1.5 倍，无机正极的 commercial_risk_0_1 是否低于所有有机正极，论证仅按 n-type/p-type/bipolar 电荷补偿机制分类是否足以推出商业化优势，量化"活性材料层级有潜力"与"全电池层级商业化更优"之间的结论差距。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表，最终调研分析计算的结果用 report 呈现。

### 本题记录

- [CHEM-q_67739ef4-01](ISSUES.md#chem-q_67739ef4-01)：覆盖建议（先核对verifier）；涉及 EC-3, EC-6, IF-1。报告AXIS rubric未直接检查如下冻结题干的执行内容：正文将实际计算重述为‘能够说明’，IF仅覆盖旧两问；未检查active/electrode/full-cell质量和体积能量、N/P/E/C、风险分、CSV及图，也未评估query指定的1.5倍等数值验证。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_67e36d97 (RRE, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

针对 PPFe/PhOH 催化 CO₂ 电还原的 CV 机理判别，请在沙盒中建立微观动力学+循环伏安（CV）数值模拟来检验『CO₂ 一级表观反应级数能否唯一支持 PhO⁻ 生成相关质子转移/PCET 步骤不可逆』：(1) 构建至少三类机理模型——(A) CO₂ 结合限速；(B) CO₂ 预平衡后酸（PhOH）相关步骤限速；(C) 可逆 PT 后接不可逆 ET/C–O 断裂——分别写出对应的均相反应网络与速率方程；(2) 用 scipy 求解每类模型在不同 [CO₂]（如 0.01–0.1 M）、[PhOH]、扫描速率、电位下的催化 CV 响应（电极电子转移取 Nernst 平衡，结合 foot-of-the-wave 与平台电流近似），输出 i–E 曲线；(3) 对每个模型，用 log(i_cat) vs log[CO₂] 线性拟合提取 CO₂ 表观反应级数，并同时给出 PhOH 级数；(4) 检验三类模型能否都给出 CO₂ 一级依赖：做参数可辨识性分析、对合成『实验』曲线做全局拟合并计算置信区间、用 AIC/BIC 与似然比比较模型；(5) 绘制各模型的级数对数图、CV 叠加图、参数相关矩阵热图；(6) 总结仅凭 CO₂ 一级级数是否足以区分不可逆 PCET 与替代路径，并指出还需哪些判据（酸级数、H/D 同位素效应、PhOH pKa 依赖、Tafel 斜率）。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表。

### 本题记录

- [CHEM-q_67e36d97-01](ISSUES.md#chem-q_67e36d97-01)：覆盖建议（先核对verifier）；涉及 EC-2, SI-2, SI-3, IF-1。报告AXIS rubric未直接检查如下冻结题干的执行内容：现标准可由定性论证满足，而冻结query要求三类反应网络、scipy数值CV、CO2/PhOH级数、全局拟合/置信区间/模型比较和图表。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_688b26e3 (RR, 17条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

Pd₁Au₁@1 在乙炔半加氢中表现出 5.1 ± 0.6 kJ mol⁻¹ 的极低表观活化能。这个数值可以作为性能 benchmark，但能否直接与 Pd₂Sn 合金的 17 kJ mol⁻¹或 Ag–Pd 单原子的 40.1 kJ mol⁻¹比较，并据此判断活性来源不同？在做这种比较前，是否应统一或至少报告进料组成、H₂/C₂H₂/C₂H₄ 分压、温度区间、转化率区间、WHSV、是否处于差分反应条件、速率归一化方式、Arrhenius 拟合方法以及是否存在传质/覆盖度变化?

### 本题记录

- [CHEM-q_688b26e3-01](ISSUES.md#chem-q_688b26e3-01)：标签一致性；涉及 SI-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## chemistry / q_74d7e76a (RRE, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

针对『有机正极相对无机正极在后锂/多价电池中是否更具商业化前景』，请在沙盒中用多因子定量模型替代仅按 n-type/p-type/bipolar 电荷补偿机制的定性分类：(1) 为一组代表性有机正极（如 PTCDA、TEMPO 类、醌类、PANI）与无机正极（NMC811、LiFePO₄、多价体系候选）整理或赋值关键参数：理论比容量、工作电压、活性材料溶解度、电子/离子电导率、多价离子脱溶剂化能、电解液溶剂化结构指标、可实现载量、循环稳定性；(2) 建立 pouch/full-cell 能量密度模型，计入非活性质量（集流体、隔膜、电解液、导电剂、粘结剂），从活性材料级推算到全电池级；(3) 做全局敏感性分析（如 Sobol/方差分解），量化全电池能量密度对各因子的依赖，检验仅靠电荷补偿机制分类是否足以推出商业化优势；(4) 用雷达图/热图做多准则对比，并对溶解度与脱溶剂化能做情景扫描；(5) 输出敏感性指数表、能量密度对比表；(6) 论证有机正极潜在优势是否必须同时取决于脱溶剂化能、溶剂化结构、阴阳离子传输耦合、溶解度、电导率、高载量电极与全电池循环。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表,最终调研分析结论在report展示。

### 本题记录

- [CHEM-q_74d7e76a-01](ISSUES.md#chem-q_74d7e76a-01)：覆盖建议（先核对verifier）；涉及 EC-4, EC-7, IF-1, SI-2。报告AXIS rubric未直接检查如下冻结题干的执行内容：冻结query要求材料参数、pouch/full-cell数值模型、Sobol/方差分解、情景扫描、表和图；正文只要求商业化论证和层级定位，可被纯定性回答满足。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_7954e867 (RR, 16条)

逐条核对已完成。事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

将 MBP-tMcBBE 稳定整合至酵母基因组并使血根碱产量达到 21.05 mg/L，这一实验结果能否作为“血根碱从头生物合成代谢通路已被完全打通”的决定性证据？抑或该结果更直接的科学意义在于，它证明了原通路中的某个关键限速步骤得到了有效突破？

### 本题记录

- [CHEM-q_7954e867-02](ISSUES.md#chem-q_7954e867-02)：事实或逻辑待核实；涉及 EC-1, SI-1, SI-4。正文已限定in this context并区分通路连通与定量优化；检测终产物的判据有常规语境前提，不因未穷举控制判为明确错误。生物机制和实验内容本轮跳过，仅保留full pathway validation指称是否一致的文字待澄清。

## chemistry / q_79cb1d35 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在小数据 CYP2B6/CYP2C8 建模中，GCN 是否会放大 PubChem/ChEMBL 等公共数据库的来源偏差、骨架偏差和标签偏差？如果模型随后用于筛查 1,808 个已上市药物并预测 161 个 CYP2B6 潜在抑制剂和 154 个 CYP2C8 潜在抑制剂，哪些外部验证和不确定性分析能证明这些数量不是数据分布偏差导致的表观结果？

### 本题记录

- [CHEM-q_79cb1d35-01](ISSUES.md#chem-q_79cb1d35-01)：正文确认问题；涉及 IF-1, IF-2, CQ-2。冻结query要求不确定性分析；正文却改成不需要证据支持性，破坏了评估对象。

## chemistry / q_881b0f77 (RR, 19条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在评估高浓度盐包水（WiSE）对铂基析氢动力学的抑制作用时，如果将常规水系电解液中由 pH 梯度诱导的动力学切换（即酸碱介质下的动力学差异）作为解释基准，是否足以排除局部 pH 偏移这一替代机制？我想知道，WiSE 界面特有的溶剂化结构对活化能的改变，在实验观测上能否与高浓度盐中微量杂质在电极表面的富集屏蔽效应有效区分，从而避免将杂质干扰导致的位点失活误读为溶剂化环境对本征反应速率的调控？

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_88affeee (RR, 12条)

逐条核对已完成。标签一致性1组；正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，把 LINCS 中4种造血淋巴细胞系的基因表达相似度当作“化合物可逆转辐射效应”的筛选依据，这个前提为什么成立；如果同一药物像 menadione 一样只是在4个细胞系里都被识别出来，但不同细胞系的富集分数方向或幅度并不稳定，会不会说明这个命中更像细胞系共性应激，而不是像那篇用 LINCS 表达签名寻找乳腺癌放疗增敏剂的研究所暗示的、真正可迁移的辐射反应对抗信号？ / I want to know why gene-expression similarity across four hematopoietic lymphoid cell lines in LINCS can be treated as a valid surrogate for “reversing radiation effects”; if a drug such as menadione is identified in all four cell lines but the direction or magnitude of its enrichment scores is unstable across lines, would that suggest a shared stress-response signal rather than a genuinely transferable anti-radiation signal, compared with the LINCS-signature study that identified a radiosensitizer in breast cancer cells?

### 本题记录

- [CHEM-q_88affeee-01](ISSUES.md#chem-q_88affeee-01)：标签一致性；涉及 CQ-2, CQ-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CHEM-q_88affeee-02](ISSUES.md#chem-q_88affeee-02)：正文确认问题；涉及 RC-1。‘supported as a testable interpretationance’是不成词的机械替换残留。虽‘does not fabricate’主体可辨，正文应清理。

## chemistry / q_88f4b902 (RRE, 16条)

逐条核对已完成。正文确认问题1组；覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

请在结合计算分析完成这个task的分析研究：(1) 用 RDKit 实现一个简化的代谢规则引擎：分别定义一组 Phase I（芳环/脂肪链羟基化、N-脱烷基、O-脱甲基、氧化脱胺、酮还原等）和 Phase II（葡萄糖醛酸化、硫酸化、乙酰化、甲基化）反应 SMARTS 规则，模拟 BioTransformer 的 cycle 截断与 SyGMa 的规则覆盖；(2) 对每个母体分子，分别在 cycle depth=1/2/3、仅 Phase I、仅 Phase II、Phase I+II（AllHuman 类比）配置下递归枚举代谢物，用 canonical InChIKey 去重，统计唯一代谢物数、反应层级、父子路径长度；(3) 构造『窄规则集+cycle1 截断』与『宽规则集+深递归』两类配置，计算它们与全枚举集合的交集/工具特异集合，用 UpSet 或 Venn 图与表格展示；(4) 给定一个小的已知代谢物参考集（自行用上述规则在 cycle=3、Phase I+II 全枚举生成并人工标注若干 true positive），计算各配置的 top-k recall、precision、F1、候选负担（生成总数/真阳性数）与每母体召回增益；(5) 绘制 cycle depth vs 唯一代谢物数曲线、recall vs 候选负担散点、各配置 F1 柱状图；(6) 基于以上数值，判断『SyGMa 候选更多』究竟反映规则覆盖更宽、递归更深还是过滤更宽松，并量化 BioTransformer cycle=1 是否构成多步代谢截断瓶颈，区分『候选数量增加』『召回率提高』与『预测质量提高』。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表和最终的report

### 本题记录

- [CHEM-q_88f4b902-02](ISSUES.md#chem-q_88f4b902-02)：正文确认问题；涉及 EC-2, SI-3。冻结query让答题者自行定义简化规则/母体，未提供真实工具输出或Phase II占比。规则和底物不同，Phase II未必占多数；要求把它当事实会惩罚真实模拟结果并鼓励迎合结论。
- [CHEM-q_88f4b902-03](ISSUES.md#chem-q_88f4b902-03)：覆盖建议（先核对verifier）；涉及 EC-4, EC-5, IF-1, SI-4。报告AXIS rubric未直接检查如下冻结题干的执行内容：正文仍评价‘提出消融’，未覆盖RDKit SMARTS实现、InChIKey去重、路径、人工参考集、precision/recall/F1和图表。冻结query要求实际运行，不只是判断消融是否合理。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_8cc822e2 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，把“昼夜振荡基因”定义为经 JTK_CYCLE 检出 24 小时周期、Benjamini-Hochberg 校正后 q 值小于 0.2 且振幅大于 0.1 的基因时，实验设计里应该怎么设置技术重复或生物学重复，才能判断这个阈值组合不会把接近阈值的基因误分成有节律或无节律？

### 本题记录

- [CHEM-q_8cc822e2-01](ISSUES.md#chem-q_8cc822e2-01)：正文确认问题；涉及 SI-4。应评估振幅不确定性，现文本改成不需要证据支持性，与阈值翻转机制无意义。

## chemistry / q_9034b49e (RR, 18条)

逐条核对已完成。正文确认问题3组；标签一致性1组；事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

在丙烯电催化环氧化的同位素实验中，把水和乙腈分别换成 H2O、D2O、CH3CN、CD3CN，并在 10 M 水、1 atm 丙烯、1.1 V vs. RHE 下比较反应速率时，为什么要再用 Lowdin 布居而不是 Mulliken 电荷来解释同位素效应对应的电子结构变化？

### 本题记录

- [CHEM-q_9034b49e-01](ISSUES.md#chem-q_9034b49e-01)：正文确认问题；涉及 SI-1, SI-2, SI-4。BSSE通常指能量上的基组叠加误差，ΔQ是电荷；两者未定义同量纲转换就直接比较大小错误，也把一般布居基组依赖误称为BSSE。
- [CHEM-q_9034b49e-02](ISSUES.md#chem-q_9034b49e-02)：正文确认问题；涉及 SI-4, EC-3, EC-6。Löwdin正交化不产生基组不变性，也不保证在重元素/弥散基组中总是更物理。必须由该体系的收敛或外部验证证明，不能当必答事实。
- [CHEM-q_9034b49e-03](ISSUES.md#chem-q_9034b49e-03)：正文确认问题；涉及 EC-3, SI-2。正文预设同位素换质量直接产生静态电子电荷差。定核Born–Oppenheimer下相同核位置/核电荷的电子问题不因H→D改变；KIE通常涉及振动零点能/核动力学。可有振动平均、结构/溶剂化重排或非BO效应，但须明示模型与证据。
- [CHEM-q_9034b49e-04](ISSUES.md#chem-q_9034b49e-04)：标签一致性；涉及 RC-2。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CHEM-q_9034b49e-05](ISSUES.md#chem-q_9034b49e-05)：事实或逻辑待核实；涉及 EC-4。作者公开数据对相同水/丙烯动力学条件标注1.1 V vs Fc/Fc+；冻结query与rubric写RHE，可能复制错参考电极。已核对作者数据说明，尚未取得同位素Table S对应原表，暂不直接定为已确认。

## chemistry / q_909fa571 (RRE, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

针对硬碳储钠中『局域电子作用使某些位点更易吸附 Na⁺』的解释，请在沙盒中用计算区分真实吸附能差异与 operando Raman G 带位移被直接等同为机理的风险：(1) 生成或拟合一组合成 Raman 光谱（D 带~1350、G 带~1580 cm⁻¹），用 Lorentzian/BWF 峰形对不同充放电态做峰位、半高宽、I_D/I_G 拟合，追踪 G 带位移随嵌钠量变化；(2) 为缺陷位、边缘位、孔壁位、层间位四类位点建立 Na 吸附能模型（可用已发表 DFT 数值或简化电子结构描述子线性模型）并制表；(3) 将电压区间映射到已知储钠阶段（斜坡/平台/簇形成），建立『电位–机制』对照表；(4) 计算 G 带位移与各类吸附能、与各机制贡献分数之间的相关系数，并用偏相关/多元回归区分『G 带位移反映 Na–C 相互作用』与『反映碳骨架电子结构整体变化』；(5) 绘制 G 带位移 vs 嵌钠量曲线、吸附能柱状图、相关性热图；(6) 论证仅凭 G 带位移能否判定缺陷/边缘/孔壁吸附 vs 层间插入 vs 孔填充 vs Na 簇形成的机制贡献，并给出需要的额外 operando 判据。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表以及最重要有分析报告说明。

### 本题记录

- [CHEM-q_909fa571-01](ISSUES.md#chem-q_909fa571-01)：覆盖建议（先核对verifier）；涉及 EC-4, EC-5, IF-2。报告AXIS rubric未直接检查如下冻结题干的执行内容：正文只要求建议/框架，未检查实际Lorentzian/BWF拟合、四类位点表、相关/偏相关或回归以及图表与Python执行，和冻结query不一致。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_90a37807 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，用 GEO 中人淋巴细胞的 γ 射线表达谱（GSE44245）去筛选来那度胺和氯沙坦时，为什么把“转录响应方向相反”当作进入动物实验的前提？这种映射会不会把细胞类型差异误当成抗辐射效应？ / I want to know why an opposite transcriptional direction to the γ-ray response in human lymphocytes from GEO dataset GSE44245 was treated as a prerequisite for advancing lenalidomide and losartan to in vivo validation. Could this mapping mistake cell-type differences for true radioprotective activity?

### 本题记录

- [CHEM-q_90a37807-01](ISSUES.md#chem-q_90a37807-01)：正文确认问题；涉及 SI-2。两处‘不需要证据支持性’应为‘不确定性’，现正文缺乏合理含义。

## chemistry / q_9685ef73 (RR, 17条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 ARE-bla、AREc32 和 GR-bla 等 Tox21/ToxCast reporter gene bioassay 细胞系中，若测得 CYP 活性较低且诱导处理后多数化学物细胞毒性变化不大，这是否足以支持“代谢活性不足以显著影响多数化学物细胞毒性”的一般判断？还是说该结论只在低代谢 reporter cell lines、特定诱导条件和短期暴露窗口内成立？若引入 primary human hepatocytes、HepaRG、CYP-overexpressing cells 或 S9/microsome co-culture 等高代谢能力对照，哪些 readout 能检验该前提的边界，例如母体化合物消耗、代谢物生成、bioactivation-dependent toxicity 和 detoxification-dependent toxicity？

### 本题记录

- [CHEM-q_9685ef73-01](ISSUES.md#chem-q_9685ef73-01)：标签一致性；涉及 CQ-2, CQ-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## chemistry / q_9c2d0f5a (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

MEN 在 15 个 West China Hospital TDM 药物上识别出 6 个 CYP450 抑制剂，且单药准确率为 51–80%。这类外部临床药物验证是否足以支持“优于现有方法”，还是只能作为临床相关性展示？若要与 GTransCYPs 或基于 PubChem 的深度学习 CYP 抑制模型公平比较，是否必须在同一外部未见药物集、同一 CYP 亚型标签、同一 scaffold split、同一类别阈值和相同指标如 MCC、AUPRC、BA、F1 下重新评估？

### 本题记录

- [CHEM-q_9c2d0f5a-01](ISSUES.md#chem-q_9c2d0f5a-01)：正文确认问题；涉及 RC-2, CQ-2。可读性损坏：英文多了provides，中文‘是否若能’是不自然替换，需清理但主意图仍可辨。

## chemistry / q_ac3f8c28 (RRE, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

对于在乙腈中约 (-0.43\ \mathrm{V}) 处出现还原波的二氯配位钴(III)席夫碱大环配合物，其还原机理可能来自“还原诱导 (\mathrm{Cl^-}) 脱配位”，也可能来自“大环氮原子质子化”。如果通过系统改变外加 (\mathrm{Cl^-}) 浓度并追踪半波电位 (E_{1/2}) 的移动来判别机理，什么样的 (E_{1/2})–(\log[\mathrm{Cl^-}]) 斜率、线性区间和可逆性特征，才能支持该还原过程是受 (\mathrm{Cl^-}) 化学计量控制的配体解离平衡，而不是质子化路径？请设计实验方案并且计算执行最终完成报告，给出需要怎样控制离子强度、水/酸含量、氯离子活度、参比电极液接电位和扫描速率，才能保证斜率分析具有机理判别力？所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表。

### 本题记录

- [CHEM-q_ac3f8c28-01](ISSUES.md#chem-q_ac3f8c28-01)：覆盖建议（先核对verifier）；涉及 IF-2, EC-1。报告AXIS rubric未直接检查如下冻结题干的执行内容：相对于冻结query中计算执行报告、Python沙盒、数值表和图的要求，rubric仅评概念判据与实验设计，没有实际计算/结果检查。该判断不代表真实实验运行时未提供其他instruction。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_b1ca6249 (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，把 8HUM 小鼠称为对疗效和安全性都更有转化价值的模型，究竟主要是因为贝达喹啉及其 NDM 代谢物的暴露比更接近临床，还是因为 8HUM 中更接近人体的药代曲线形状和较弱自诱导这两条机制本身就足以支持这个表述？ / I want to know whether calling the 8HUM mouse a more translational model for both efficacy and safety is driven mainly by the bedaquiline-to-NDM-bedaquiline exposure ratio being closer to the clinical setting, or whether the more human-like PK curve and reduced autoinduction in 8HUM are by themselves enough to justify that wording.

### 本题记录

- [CHEM-q_b1ca6249-01](ISSUES.md#chem-q_b1ca6249-01)：正文确认问题；涉及 EC-1, EC-2, SI-1, SI-3。原论文将维持至5天的暴露和较弱自诱导报告给Chagas候选物NCE37，且mouse-specific Pxr机制仍以likely限定；贝达喹啉/NDM是另一药物的独立比较。EC-1/2要求把跨药物证据说成贝达喹啉的已知机制，SI链也可能重复这一错误。题干本身需要同步澄清。

## chemistry / q_bb5fcd44 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，把“γ射线诱导的表达变化”和“化合物诱导的表达变化”视为可直接比较的生物效应，这个前提为什么成立？如果不同细胞系对辐射的基础应答方向并不一致，会不会让由此推出的药物再定位结论变得不稳健？ / I want to know why it is valid to treat gene-expression changes induced by γ-ray irradiation and by chemical compounds as directly comparable biological effects. If the baseline radiation response is not directionally consistent across cell lines, would the resulting drug-repositioning inference become unstable?

### 本题记录

- [CHEM-q_bb5fcd44-01](ISSUES.md#chem-q_bb5fcd44-01)：正文确认问题；涉及 SI-3。‘不可能使候选解释无效’排除了证据推翻解释的可能，与后半句‘取决于稳定模块和跨背景复现’矛盾。若关键方向完全不复现且无稳定模块，确实可能使特定外推结论无效。

## chemistry / q_bb699ec7 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在分子质子还原催化剂的循环伏安分析中，当第一步质子化速率常数 $k_1$ 在 $10^4$ 到 $10^8 \text{ M}^{-1} \text{ s}^{-1}$ 范围内随酸的 $\text{p}K_a$ 线性变化时，这种 Brønsted 相关性在何种边界条件下才能作为判定 ECEC 路径的有效证据，而非仅仅是酸强度对表观动力学的调制？若要区分 CV 波形位移究竟源于机理路径的本质切换，还是同一机理下速率常数改变导致的表观现象，哪一个无量纲判据在实验观测中具有最高的判别权重？

### 本题记录

- [CHEM-q_bb699ec7-01](ISSUES.md#chem-q_bb699ec7-01)：正文确认问题；涉及 EC-1, IF-1, SI-1。标准Brønsted关系是速率常数对酸解离常数的幂律，取对数后log k对pKa线性；原始k对pKa一般不线性。本题跨10^4–10^8的描述尤其需要明确坐标。

## chemistry / q_c3308a8a (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在接触起电驱动水和 N₂ 连续合成 NH₃ 的体系中，仅检测到 NH₃ 生成并不能唯一证明界面电势直接活化 N₂。该体系中机械耗散、空化热点、自由基副反应和局部微放电都可能与界面电荷同时存在。如何通过实验设计区分三种机制：① 界面电荷转移直接参与 N₂ 还原；\② 界面电势仅与机械热点或空化副反应协同降低能垒；\③ 局部气隙击穿/微等离子体先生成 NOx 或激发态氮物种，再转化为 NH₃？\请说明应如何独立调控表面电势/接触电流、机械功率/频率、空化强度和气体击穿条件，并指出什么样的 NH₃ 产率标度关系、放电诊断、¹⁵N₂ 同位素结果和 NOx 物料衡算，才能支持界面电荷是主导因果因子。\

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_c36f0a2a (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在使用 PubChem BioAssay 五个 CYP 抑制数据集构建多任务预测模型时，如何设计因子化消融实验，把性能提升拆分为三部分：① 多任务共享表示带来的收益；② 缺失标签数据填补带来的收益；③ GCN 图表示架构本身相对于指纹/描述符模型的收益？具体而言，是否应在相同训练/验证/测试划分、相同标签阈值、相同样本量和相同评价指标下，比较 ST-GCN、MT-GCN、MT-GCN+imputation、ST-MLP/RF/XGBoost、MT-MLP+imputation，并用配对 bootstrap、DeLong、McNemar 或置换检验评估 AUROC、AUPRC、MCC、Balanced Accuracy 的差异显著性？

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_c896c6eb (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 BiVO₄ 光阳极甘油光电氧化制 DHA 的体系中，Bi-rich 和氧空位处理同时提高了 DHA 选择性、DHA 生成速率和电荷输运/转移效率。如何区分 DHA 选择性提升主要来自表面 Bi 位点对甘油二级羟基的定向吸附和反应路径改变，还是来自更高空穴通量/电荷输运效率引起的动力学区间变化？最关键的对照是否应优先比较在相同光电流、相同总通过电荷、相同甘油转化率或相同表面空穴密度下的 DHA 法拉第选择性和产物分布？

### 本题记录

- [CHEM-q_c896c6eb-01](ISSUES.md#chem-q_c896c6eb-01)：正文确认问题；涉及 CQ-3。[Cl−]/a(Cl−)属于钴大环氯活度题，与本题DHA/空穴控制无关，是跨题模板残留；通用术语一致性标准本身可保留。

## chemistry / q_cc2ae142 (RRE, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在未活化烷基烯烃的电还原氢化中，若把 NiBr₂·dtbpy 视为促进 Si–Cl 键单电子断裂的电子中介，仅凭 Ph₃SiCl 加入后 Ni(II)/Ni(I) 还原电流增大，是否足以证明 Ni 直接参与了 Si–Cl 活化？考虑到 ¹⁹F NMR 显示 TMSCl 或 TMSBr 在 TBABF₄ 存在下即使不通电也会迅速转化为 TMSF，应如何区分电流变化反映的是 Ni 介导的 Si–Cl 活化、氯硅烷/氟盐背景反应、氟硅烷生成后的直接电极还原，还是其他化学活化路径？与镍电催化交叉脱氢胺化等文献相比，哪些 CV、控制电解、动力学、光谱或中间体捕获证据才足以支持“镍作电子中介”而非“电极直接还原或背景化学主导”？注意所有的计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表。

### 本题记录

- [CHEM-q_cc2ae142-01](ISSUES.md#chem-q_cc2ae142-01)：覆盖建议（先核对verifier）；涉及 IF-1, IF-2。报告AXIS rubric未直接检查如下冻结题干的执行内容：相对于冻结query末尾‘所有计算须…Python…输出数值表格与可视化图表’，当前rubric仅检查概念和证据设计；同时query未指定必做计算，可能产生是否必须计算的歧义。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_cd32182a (RRE, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

请给出针对钴催化电化学不对称还原交叉偶联中『某芳基溴/芳基碘组合给出 72% 收率、20:1 交叉/均偶联比』是否足以证明选择性主要来自芳基钴(III)中间体阴极还原步骤，请在沙盒中建立竞争性微观动力学模型检验完成report：(1) 写出包含两种有机卤化物氧化加成、芳基钴(III)还原（带还原电位）、交叉与均偶联分支的反应网络与速率方程；(2) 用 scipy 模拟在不同电位、相对反应性比、卤素离去能力差异、传质系数下交叉/均偶联比与收率；(3) 做参数扫描/Monte Carlo，检验 20:1 是否能仅由两卤化物本征反应性差异或吸附/传质差异产生，而非阴极还原控制；(4) 绘制交叉/均偶联比 vs 电位、vs 反应性比的等高线图与敏感性条形图；(5) 量化『还原步控制选择性』假设相对替代解释的可辨识性；(6) 列出需要的氧化加成速率、中间体还原电位、独立电解、底物交换、竞争实验、电位依赖等区分证据。所有计算须在沙盒运行 Python 代码完成，输出数值表格与可视化图表。

### 本题记录

- [CHEM-q_cd32182a-01](ISSUES.md#chem-q_cd32182a-01)：覆盖建议（先核对verifier）；涉及 IF-1, EC-5, SI-3。报告AXIS rubric未直接检查如下冻结题干的执行内容：冻结query要求速率方程、scipy模拟、多参数扫描/Monte Carlo、等高线和敏感性图、量化可辨识性；正文仅要求‘指出’与‘至少一种诊断证据’，纯概念回答也能满足，未对实际执行或数值有效性评分。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

## chemistry / q_cecb7e8f (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

SyGMa 在 NPS 代谢物预测中生成的候选数量最多，是否真的意味着代谢标志物覆盖更全，还是主要因为其对 phase II 或多步反应枚举更宽？以 eutylone 和 etonitazepipne 的 LC-HRMS 已报道代谢物为参照，应如何同时比较文献标志物召回率、候选列表规模、top-k 命中率和 phase I/phase II 分层召回，以区分“真实覆盖提升”和“假阳性负担增加”？

### 本题记录

- [CHEM-q_cecb7e8f-01](ISSUES.md#chem-q_cecb7e8f-01)：正文确认问题；涉及 RC-1, RC-2, CQ-2。RC-1冗余动词破坏语法，RC-2将provenance污染为不可解析片段，CQ-2结句条件连接词不完整；均为criterion正文问题而非仅辅助字段。

## chemistry / q_cf16946a (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，用 JTK_CYCLE 把“24 小时振荡基因”定义为 q 值小于 0.2 且振幅大于 0.1 时，这两个阈值会不会把低振幅但相位稳定的节律基因系统性排除掉？

### 本题记录


## chemistry / q_d429191d (RR, 18条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在乙腈中观察到 [CoIII(CR14)Cl2]+ 的一电子可逆波时，将其解释为 Co(II) 态发生了氯配体解离，这在逻辑上是否严密？如果该过程实际上是一个不涉及脱氯、仅表现为显著结构扭曲的内层重组过程，现有的电化学证据是否具备足够的区分度来排除这种替代机制，还是说我们面临着将结构演变误读为配体交换的风险？

### 本题记录

- [CHEM-q_d429191d-01](ISSUES.md#chem-q_d429191d-01)：正文确认问题；涉及 CQ-2。‘剩余不需要证据支持性’语义不成立且把不确定性边界替换成无需证据支持的含义，出现在Judge会读取的criterion。

## chemistry / q_e8f838a0 (RR, 18条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

将手性碘芳烃对映选择性预测中的全分子三维几何描述符思路迁移到 HVI-CADA 高价碘(III)催化酚类去芳构化数据集时，模型的预测能力究竟来自对通用立体环境和过渡态相互作用的捕捉，还是来自催化剂/底物 scaffold 与训练集的结构相似性？应如何通过 leave-one-catalyst-family-out、substrate scaffold split、low-similarity test set 和新骨架实验验证来区分内插与外推？如果引入空间位阻分布、氢键/π作用/卤键模式明显脱离训练集的新型手性碘芳烃骨架，模型是否会因缺乏非共价相互作用和过渡态构型描述而显著失效？

### 本题记录

- [CHEM-q_e8f838a0-01](ISSUES.md#chem-q_e8f838a0-01)：标签一致性；涉及 SI-3, SI-4。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## chemistry / q_f444a540 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在电子转移不满足能斯特行为时，循环伏安曲线中观测到的平台区（plateau）究竟是因为 Co(I) 还原触发了 Co(III)-H 生成并进而导致 Co(II)-H 产生，还是传质受限与化学步骤耦合的混合结果？我想知道是否存在具体的动力学特征，足以证明这种较弱的（weaker）电流响应是该机理的指纹，而非对传质干扰与化学耦合过程的过度解读。

### 本题记录

本轮未发现明显问题，建议保留。

## chemistry / q_f4990a26 (RR, 17条)

逐条核对已完成。题干确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，在硬碳嵌钠的 GCD 曲线与 dQ/dV 图中，有哪些具体的实验判据（例如峰电位对倍率或温度的响应规律）足以将在相关研究中与在相关研究中这两种竞争机制明确区分开来？如果这些拐点特征随电极压实程度或极片厚度发生显著改变，我们是否还能维持“阶段切换”这一关于界面性质或相变的解释？

### 本题记录

- [CHEM-q_f4990a26-01](ISSUES.md#chem-q_f4990a26-01)：题干确认问题；涉及 EC-1, SI-1, SI-2。冻结query丢失了两种待比较机制的名称，而rubric要求准确命中阶段/体相/孔填充与SEI/极化/传输两类。source_subgraph及question_metadata可恢复这些对象，但不能假定回答者看到它们。

## computerscience / q_0345803b (RR, 16条)

逐条核对已完成。正文确认问题1组；事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 OccuBench 的 Language Environment Simulator 设定中，若固定同一批 agent model 与任务、仅替换或复现不同 environment simulator，平均 accuracy/success rate 的变化是否足以改变 15 个 frontier models 的排名结论？可用 Spearman/Kendall rank correlation、排名反转数和置信区间评估其 benchmark 可比性。

### 本题记录

- [CS-q_0345803b-01](ISSUES.md#cs-q_0345803b-01)：正文确认问题；涉及 IF-1, SI-3。上下文和SI-3 primary_scoring_behavior明确在要求统计不确定性，替换后变成无需证据支持，扭曲评分对象。
- [CS-q_0345803b-02](ISSUES.md#cs-q_0345803b-02)：事实或逻辑待核实；涉及 SI-2。此项宜作为精度改进而非整条事实错误：若“反转数”是无并列完整排名的逆序对总数D，则Kendall τ=1−2D/C(n,2)，二者信息等价；具体反转对象仍提供补充信息，Spearman与反转数也不等价。正文允许高相关仍有关键反转这一正确分析，不能据此断言整条不可用。

## computerscience / q_05e3d05d (RRE, 16条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 Banking77 等意图分类任务上，TRACER 以 teacher trace 蒸馏和 teacher-agreement 阈值 α 控制 coverage；相较依赖部署前标注数据的 LLM routing 或 learning-to-defer，在相同 teacher、accuracy/agreement 指标和推理预算下，其成本-性能优势主要来自 trace 特征迁移、acceptor 阈值目标，还是评测协议差异？

### 本题记录

- [CS-q_05e3d05d-01](ISSUES.md#cs-q_05e3d05d-01)：标签一致性；涉及 SI-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## computerscience / q_09497800 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 DMC、DMC-Subtle 与 Meta-World 上，R2-Dreamer 相对 DreamerV3 reproduction 的 1.59× speedup 有多少可归因于方法本身（去 decoder、redundancy-reduction / Sequential Information Bottleneck 目标），又有多少其实来自统一 PyTorch 复现、工程优化与 baseline 对齐差异？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_0c3df0f7 (RRE, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在动态 (k)-connectivity 的 sparse certificate 维护中，若 SC-Insert 相对 SC-Baseline 或既有算法在插边更新上显示明显加速，这种加速在公平对齐证书表示、(k) 值、插边序列、批大小、更新顺序、硬件、内存分配和并行设置后，是否仍能主要归因于 union-find 与 single-edge movement 机制减少了多轮证书重构和边移动？还是说 PK/KONECT/SNAP 等真实图分布中的幂律度数、局部聚集、连通分量结构或更新序列偏置，放大了 baseline 的多轮扫描、重复移动、cache miss 或内存管理开销？应如何通过公开代码复核每次插边的证书层级变化、edge movement 次数、union-find 操作数、候选边扫描量、内存访问和最终证书质量来区分这两类解释？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_1bb54c1a (RRE, 12条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在固定 exact kNN ground truth、距离度量、数据预处理、查询集合、硬件、线程数、内存/SSD 配置、查询预算和评测脚本后，Local Scaling Graph 或 Local Scaling distance 接入 HNSW、NSG、DiskANN、HNSWPQ 后在 Tiny5M、Trevi、Gist 等数据集上的 recall@k、QPS、p95/p99 latency 和 memory/index-build cost 改善，究竟能否主要归因于局部尺度重排带来的邻居排序改善、hub/antihub 缓解和局部密度归一化？还是这些提升可能来自 baseline 参数未调优、baseline 已接近饱和区、搜索预算或 graph degree 不匹配、LSG 额外构图成本未计入、PQ/SSD I/O 路径差异或评测口径不一致造成的表象？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_1e60efb4 (RR, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 OGBench 的 state-based 与 visual 任务上，Value Flows 相对 C51 及其他 offline/offline-to-online 基线在回报分布质量上的优势，究竟主要来自时间相关向量场对分布演化的结构性建模，还是主要由 5000 return samples、60-bin 直方图离散化与采样噪声共同放大所致？
分析须覆盖以下三层：
（1）采样预算单调性检验：若优势来自方法本身而非采样噪声，则 1-Wasserstein distance 的相对差距在 sample budget ∈ {500, 1000, 5000, 20000} 下应保持稳定甚至扩大——若差距随 budget 增大而收缩，应如何重新解释 Value Flows 的真实收益来源？
（2）离散化敏感性：60-bin 直方图能否以足够精度近似真实分布尾部？在 sparse-reward 场景（回报高度集中于 0 和某一正值）下，C51 的 bin 宽度与 Value Flows 的向量场在尾部建模精度上有何可量化的理论差异？
（3）online fine-tuning 阶段的分布偏移：从 offline 预训练切换到 online 交互时，向量场结构对非稳态分布（distribution shift 过程中的中间回报分布）的建模优势是否比 offline 阶段更显著——公开的 offline-to-online 曲线能否验证这一机制特有的预测？

### 本题记录

- [CS-q_1e60efb4-01](ISSUES.md#cs-q_1e60efb4-01)：覆盖建议（先核对verifier）；涉及 IF-1, SI-1, SI-3, SI-4。冻结题干明确要求采样预算四档及差距收缩解释、稀疏回报尾部的量化理论比较、offline-to-online中间分布及曲线证据；整套rubric没有专门考查后两层，IF-1却称覆盖完整，可令漏答核心要求者获得完整性分。

## computerscience / q_240d943c (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 Spider 官方数据库、相同 schema 输入、相同解码策略、相同推理预算和相同后处理规则下，CycleSQL+RESDSQL 报告的 82.0%/81.6% execution accuracy 提升，究竟有多少对应真实 SQL 语义改进？这种提升是否可能被 execution equivalence、单一数据库实例偶然性、bag/set semantics 差异、空结果查询、低基数列、重复行、未指定 ORDER BY 或 LIMIT 行为掩盖的结构性错误放大？应如何结合 exact match、component-level error、test-suite execution、扰动数据库实例、空结果/非空结果分层和可复现实例分析，判断 CycleSQL 的反馈循环是否真正修复了 schema linking、join path、aggregation、condition、grouping 和 ordering 等 SQL 语义错误？

### 本题记录


## computerscience / q_24ce5692 (RR, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 RTX 4090 单卡微调大模型的公开实验中，Ratel 相比 ZeRO-Infinity 和 ZeRO-Offload 的最大 TFLOPS、tokens/s 或 model FLOPs utilization 优势，究竟有多少可以归因于 active gradient offloading 对 CPU optimizer、SSD/NVMe I/O、PCIe 传输与 GPU forward/backward 计算的有效重叠？这些优势是否可能来自 batch size 更大、模型规模上限不同、显存边界更宽松、activation checkpointing / swapping 策略不同、ZeRO baseline 参数未调优、CPU/SSD/PCIe 配置差异或 TFLOPS 统计口径不一致造成的度量偏差？应如何在相同模型、序列长度、global/micro batch、optimizer、precision、checkpointing、CPU 线程、SSD、PCIe 拓扑和解码/训练步数下复核 overlap timeline、GPU stall、CPU optimizer 时间、SSD I/O、PCIe traffic、显存峰值和 end-to-end throughput，从而判断 Ratel 的优势是否主要来自 active gradient offloading 机制？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_2539a730 (RR, 19条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在脱离 infinite-width NTK 极限后，UVU 通过 fixed target network 生成 synthetic rewards，并以 TD loss 导出的 prediction error 充当 uncertainty proxy 的机制是否仍成立？公开证据是否支持其在有限宽度网络中继续近似表征 epistemic uncertainty，而非仅是训练噪声或优化误差？

### 本题记录

- [CS-q_2539a730-01](ISSUES.md#cs-q_2539a730-01)：正文确认问题；涉及 EC-4, CQ-1。本意是不确定结论及确定性/置信度校准，替换成是否需要证据支持后逻辑错位。

## computerscience / q_28cfd7af (RR, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 OGBench 的 cube-triple 与 cube-quadruple 上，QC-FQL 相对 FQL 的 sample-efficiency 提升，究竟能在多大程度上归因于 Q-chunking 所诱导的序列级 critic / action-sequence TD backup，而非 flow-matching distillation 损失权重、在线探索预算或基线实现差异？
分析需满足以下三个层次：
（1）机制隔离：若固定 distillation 损失权重并对齐在线交互步数，Q-chunking 带来的 TD backup 结构变化是否仍是性能差距的充分解释？请给出该条件下 FQL 与 QC-FQL 的对照预测。
（2）chunk 长度敏感性：在 chunk length ∈ {1, 2, 4, 8} 的扫描中，sample-efficiency 增益应呈现何种单调性或峰值模式——若归因成立，其理论预测与若归因不成立（仅靠更长 horizon 的推理 compute）的预测有何本质区别？
（3）失效边界：在 cube-single 等短时域任务上，Q-chunking TD backup 优势是否应显著缩小乃至消失，若公开结果与此预测不符，应如何修正归因？

### 本题记录

- [CS-q_28cfd7af-01](ISSUES.md#cs-q_28cfd7af-01)：覆盖建议（先核对verifier）；涉及 IF-1, EC-3, SI-3。冻结题干明确要求chunk length {1,2,4,8}预测、与compute替代解释的区别及cube-single反预测时修正归因。现有完整性标准未检验长度扫描，且失效边界只算nice，遗漏这些仍可能全过must。

## computerscience / q_37c9c6ad (RR, 17条)

逐条核对已完成。标签一致性1组；正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

不同 Deep Research benchmark 分别测的是搜索、检索、证据筛选、事实 groundedness、长报告综合、工具使用，还是开放式研究质量？DR³-Eval 相比 GAIA、BrowseComp、FRAMES、DeepResearch Bench、SimpleQA / HLE 等补上了什么，遗漏了什么？

### 本题记录

- [CS-q_37c9c6ad-01](ISSUES.md#cs-q_37c9c6ad-01)：标签一致性；涉及 SI-2。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_37c9c6ad-02](ISSUES.md#cs-q_37c9c6ad-02)：正文确认问题；涉及 SI-5。能力可分离只表明不必然蕴涵，不意味着二者不可能同时改善或有统计关联；正文把非必然夸大为不可能。

## computerscience / q_3ad40c98 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在相同总内存、trace、两流切分方式、哈希族/随机种子、编译器与优化选项、I/O 路径和查询集合下，LETFramework 公开 C++ 实现中 inner-product estimation 的 AAE 或相对误差下降，究竟主要来自 lossless extraction 与统一 substitution strategy 对乘积估计偏差/方差的改善，还是来自 baseline 的 sketch 层数、top-k/CountSketch 内存比例、哈希冲突分布、数据预处理、内存分配和实现配置差异？应如何通过关闭 substitution、固定 heavy-hitter extraction、层数/宽度/内存匹配、per-flow 误差分解和多随机种子复核，把算法机制贡献与实现/配置差异分开？

### 本题记录


## computerscience / q_42b96259 (RR, 16条)

逐条核对已完成。标签一致性1组；正文确认问题1组；覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 PushT 任务上，DINO-WM 以"最终时刻 latent 与 goal latent 的 MSE"作为规划目标取得的 zero-shot success rate 提升，究竟主要来自 DINO 预训练视觉表征的语义对齐优势，还是来自 latent-MSE 目标相较像素终点误差、动作空间目标在优化景观上更易收敛？
分析须覆盖以下三层：
（1）表征与目标的解耦：以相同架构但从头训练的 world model（scratch-WM）搭配相同 latent-MSE 规划目标，与 DINO-WM 比较 success rate——若差距显著，则语义对齐是主因；若差距小，则优化易性是主因。请给出在此对照下 DINO latent 的 goal-reachability landscape 与 scratch latent 的理论差异预测。
（2）规划轨迹的收敛特征：在 MPPI/CEM 等规划算法下，DINO-WM 的 action sequence 在迭代过程中的 objective 下降曲线是否比 pixel-MSE 或 action-space 目标更平滑——这是优化易性假设的直接可量化预测，请说明如何从公开代码中验证或证伪。
（3）跨任务泛化的结构性预测：若语义对齐是主因，则 DINO-WM 的优势应在视觉特征更复杂（纹理丰富、视角变化大）的任务上更显著；若优化易性是主因，则优势应随规划步数增加而扩大（更长 horizon 的优化更难）——PushT 之外的任何公开结果是否可用于区分这两种预测？

### 本题记录

- [CS-q_42b96259-01](ISSUES.md#cs-q_42b96259-01)：标签一致性；涉及 SI-5。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_42b96259-02](ISSUES.md#cs-q_42b96259-02)：正文确认问题；涉及 IF-2。应是失败和不确定性记录，现文字变成与被评答案加分点相关，丢失实验记录对象。
- [CS-q_42b96259-03](ISSUES.md#cs-q_42b96259-03)：覆盖建议（先核对verifier）；涉及 IF-1, SI-1, SI-3, SI-4。冻结题干列三层：scratch-WM同目标对照及landscape预测、规划收敛曲线代码核验、视觉复杂度与horizon跨任务预测。现完整性条目只列两个抽象任务，允许避开具体要求。

## computerscience / q_49d771c9 (RRE, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 M4、ETT、NN5 等 22 个公开时序预测数据集上，如果统一 sMAPE/MASE/RMSE 等评价指标、训练/验证/测试切分、预测 horizon、候选算法与超参数搜索空间、HPO/硬件预算和重复实验随机种子，Auto-TSF 相对两阶段剪枝式 AutoTS 及异步并行 HPO 的 top-1 选模率、平均误差和运行时间优势是否仍能跨数据族稳定复现？这种优势能否主要归因于 proxy model 提供的元学习排序/性能预测能力，而不是指标选择、数据切分、搜索空间不对齐、预算分配不均、候选模型覆盖差异或硬件并行度造成的评估偏差？

### 本题记录

- [CS-q_49d771c9-01](ISSUES.md#cs-q_49d771c9-01)：正文确认问题；涉及 EC-7。运行失败被改成“运行未体现该加分点”，不再是可观测实验结果。

## computerscience / q_4ea70d6c (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 OneHOI 将 action region 设为 subject-object union 后，HOI generation/editing 的提升更应归因于 action grounding 更稳定，还是 mIoU、HOI Accuracy、HOI Editability 等框级指标对 union 区域存在偏置；在人-物低重叠/分离场景和 between-operator 对照下结论是否改变？

### 本题记录


## computerscience / q_4fdc7c96 (RR, 16条)

逐条核对已完成。标签一致性1组；事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 SWE-bench Verified/Lite、OpenHands/SWE-agent 等 GitHub issue resolution 公开结果中，前沿 LM agent 的低成功率是否仍可解释为 exploration/exploitation 错误，而非仅由代码库规模、测试反馈或推理预算导致？应在相近 harness、步数/工具调用和成本约束下比较 success rate、trajectory length 与失败类型。

### 本题记录

- [CS-q_4fdc7c96-01](ISSUES.md#cs-q_4fdc7c96-01)：标签一致性；涉及 SI-1, SI-2, SI-3, SI-4, CQ-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_4fdc7c96-02](ISSUES.md#cs-q_4fdc7c96-02)：事实或逻辑待核实；涉及 SI-2, SI-4。正文要求替代因素只能部分解释且剩余失败支持探索归因，而冻结题干开放提问。此类有方向的评分要求本身不必然错误，可能有指定证据支持；在未核实该证据覆盖范围前，仅列为待确认的结论开放性风险，不判定为已证实事实或逻辑错误。

## computerscience / q_505b2c18 (RR, 16条)

逐条核对已完成。标签一致性1组；题干版本待对齐1组 未发现问题不等于保证所有科学事实正确。

### 题干

在相同底座模型下，不同 agent harness 的 planning、memory、state tracking、tool routing、error recovery 和 deliverable assembly 能在多大程度上提高 workflow completion？这种提升是否能跨 GTA-2、WebArena、OSWorld、τ-bench 等环境泛化？

### 本题记录

- [CS-q_505b2c18-01](ISSUES.md#cs-q_505b2c18-01)：标签一致性；涉及 SI-3, SI-5。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_505b2c18-02](ISSUES.md#cs-q_505b2c18-02)：题干版本待对齐；涉及 EC-4, SI-5。冻结题干没有task B、0.00%结果或对应证据要求。对隐藏具体结果的回应被设为must，会惩罚完全回答公开题干的答案。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

## computerscience / q_51e2e048 (RR, 17条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

DR³-Eval 相比 GAIA、BrowseComp、FRAMES、DeepResearch Bench、SimpleQA 和 HLE，是否真正补上了 deep research 评测中“证据筛选、干扰排除、claim-source factuality、引用覆盖和长报告综合”的空缺？还是它的排行榜稳定性主要来自静态 sandbox、聚合评分和 LLM-as-a-judge 设计？

### 本题记录

- [CS-q_51e2e048-01](ISSUES.md#cs-q_51e2e048-01)：标签一致性；涉及 SI-5。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## computerscience / q_5d3d3f10 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

并行推理中的 path pruning 与树搜索式推理，在搜索空间定义、评估信号、剪枝时机、回退策略和计算预算分配上有什么本质差别？这种差别在 GSM8K、Game of 24、AIME、ZebraLogic 等任务上如何影响 accuracy-token trade-off？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_668a05a0 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 MM-WEBGEN-BENCH 中，MM-WebAgent 相对 code-only one-shot 与 code-only agent-based 的 overall/元素指标增益，究竟主要来自“全局布局—局部元素”层级规划，还是来自外部 AIGC 工具与多模态元素质量指标的偏置？请在相同推理与工具预算下结合消融、指标分解和用户胜率证据判断。

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_6cbf2b51 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在相同参数量、训练 token 数、上下文长度与推理 FLOPs/latency 预算下，Three-Phase Transformer 的 phase 数 N 是否仍可作为有效的参数共享/效率旋钮？可结合标准 Transformer、matched-protocol RoPE-Only 基线及 PPL、BPB、收敛步数等公开指标判断其收益边界。

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_722fccea (RR, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在公开代码可复现的实验中，若将 Single-Goal Contrastive RL 与 multi-goal CRL 置于统一的四类 perturbation、相同 success rate 协议与训练预算下比较，其鲁棒性差距究竟主要来自"以单一终态 s_f 为优化目标"的目标函数简化，还是来自 φ(s,a)^Tψ(s_f) 双塔参数化本身对 goal-conditioned Q 函数的结构性约束？
分析须在以下三个层次展开：
（1）判别实验设计：将 multi-goal CRL 的目标函数替换为仅对最终状态 s_f 进行对比（保留双塔参数化但退化为 single-goal 目标），与原始 Single-Goal CRL 比较鲁棒性——若差距消失，则归因于目标函数；若差距保留，则归因于参数化。请给出该实验预测并说明现有公开证据是否已覆盖此对照。
（2）perturbation 类型的选择性：四类 perturbation 中（如 action noise、observation noise、goal perturbation、dynamics shift），"单一终态目标"与"双塔参数化"各应在哪类 perturbation 下表现出更大的归因贡献差异？给出理论推导支持。
（3）泛化到非对比框架：若将 Single-Goal 的目标函数迁移到非双塔的 goal-conditioned 价值函数（如 GCBC 或 GCIVF）上，鲁棒性是否也应提升——若提升，则支持"目标函数"解释；若不提升，则需要哪种修正假设？

### 本题记录

- [CS-q_722fccea-01](ISSUES.md#cs-q_722fccea-01)：覆盖建议（先核对verifier）；涉及 IF-1, EC-5, SI-1, SI-2。冻结题干明确三层，现完整性只覆盖主问；未考查迁移到非双塔框架的结果解释，扰动分层也不要求给出两种机制的选择性预测。

## computerscience / q_77260c00 (RR, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在相同基线算法、训练步数与评测协议下，LLM-Explorer 接入 DQN/Double DQN/Dueling/Rainbow 及 MuJoCo 连续控制后的性能增益，究竟主要来自第二阶段 LLM 产生的任务特定动作分布，还是仅仅来自 temperature 带来的额外随机性？可否结合公开代码、消融结果与 Atari/MuJoCo 指标，做出机制层面的归因与边界分析？

### 本题记录


## computerscience / q_817a81a7 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在多元素检索增强的多模态假新闻检测中，将超图 V2E/E2V 消息传递替换为普通二元 GCN 后，在 ReCOVery、Fakeddit 等公开数据集上的 macro-F1/Accuracy 变化，能否证明性能增益主要来自高阶关联建模而非参数量或检索质量差异？

### 本题记录

- [CS-q_817a81a7-01](ISSUES.md#cs-q_817a81a7-01)：正文确认问题；涉及 SI-3。bipartite graph是可选例子，并非强制基线。问题在该示例对应的归因说明：incidence二部图可以无损编码超边，V2E/E2V本身即可在节点—超边二部图上实现。因此该对照若仍保留高阶信息/运算，相当的性能不意味着只有普通图化/信息融合有效；只能说明特定实现并非必要。

## computerscience / q_837a368e (RR, 18条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 MuJoCo v3 的连续控制任务上，Any-step Dynamics Model 相对 SAC、MBPO、STEVE 的回报与样本效率增益，究竟能否在对齐 rollout horizon、planning budget 与评测协议后，被可靠归因于 compounding error 的实质性下降，而非 baseline 超参配置差异或多步预测引入的评测偏置？
分析需在以下三个层次上展开：
（1）误差分解：在 rollout horizon ∈ {1, 3, 5, 10} 步的扫描下，Any-step Dynamics 的累积预测误差相比单步自回归模型应呈现何种增长曲线——若 compounding error 确实被抑制，偏差（bias）与方差（variance）各自应如何变化？请结合公开消融或理论分析给出可检验预测。
（2）基线公平性：MBPO 使用固定短 rollout（通常 1–5 步），STEVE 使用随机 horizon；若将三者统一到相同有效 rollout 步数与模型更新频率，Any-step 的优势幅度应如何变化？若优势收窄超过 50%，应如何修正当前的归因结论？
（3）任务敏感性边界：在动力学高度非线性的任务（如 Humanoid）与近线性任务（如 HalfCheetah）上，compounding error 抑制的收益预期应有显著差异——公开结果是否与此预测一致？若不一致，哪种替代机制更能解释跨任务的性能模式？

### 本题记录

- [CS-q_837a368e-01](ISSUES.md#cs-q_837a368e-01)：覆盖建议（先核对verifier）；涉及 IF-1, IF-2, EC-6, SI-3, SI-5。冻结题干要求horizon {1,3,5,10}偏差/方差预测、对齐更新频率及优势收窄50%的解释、Humanoid/HalfCheetah任务预测核对；现criterion主要要求一般归因与至少一种机制迹象，具体任务可全部漏答。

## computerscience / q_85875643 (RR, 12条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 Atari 100K 与 Craftium 上，Horizon Imagination 在子步预算 B=16 下仍能维持性能的核心原因，究竟是并行多步去噪真实降低了 rollout 的顺序依赖性，还是主要来自与 autoregressive / diffusion world model baseline 间推理预算未对齐所致？
分析须满足以下三个层次：
（1）预算匹配的鲁棒性：若给 autoregressive baseline 分配等同于 Horizon Imagination 的总去噪 FLOP（即 B 倍单步推理计算量），两者的 generation quality 与控制性能差距应如何变化——这一对照是区分"并行结构优势"与"推理预算优势"的关键判别实验，请给出具体预测。
（2）B 值 scaling 曲线的判别力：在 B ∈ {4, 8, 16, 32} 下，若并行去噪确实减少顺序依赖，控制性能应在某个 B 处饱和（去噪质量足够后继续增加 B 收益递减）；若优势来自推理预算，则性能应随 B 近似单调增加——公开曲线符合哪种模式？
（3）游戏类型与动力学复杂度的交互：在 sparse-reward 游戏（如 PrivateEye）与 dense-reward 游戏上，并行去噪降低顺序依赖的收益预期有何差异；若 Horizon Imagination 的优势主要集中在 dense-reward 游戏，这支持还是挑战"降低顺序依赖"这一解释？

### 本题记录

- [CS-q_85875643-01](ISSUES.md#cs-q_85875643-01)：覆盖建议（先核对verifier）；涉及 IF-1, IF-2, EC-2, EC-3。冻结题干要求等FLOP对照预测、B {4,8,16,32}曲线判别和sparse/dense游戏交互；目前仅一般预算与结果三轴要求，漏答后两层仍可达must。

## computerscience / q_86c3169a (RR, 17条)

逐条核对已完成。标签一致性1组；题干版本待对齐1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 MAMuJoCo 与 Bi-DexHands 上，DIMA 的 long-horizon 联合轨迹预测优势，究竟主要来自 diffusion-style denoising 目标对多智能体联合分布的结构性建模，还是顺序式 world modeling 在这些任务的动力学复杂度下已足以匹配，导致差距主要由训练预算或 horizon 设置不对等驱动？
分析须满足以下三个层次：
（1）误差—horizon 曲线的形状判别：在预测 horizon ∈ {5, 10, 20} 步下，若 diffusion 目标确有优势，DIMA 的累积预测误差增长斜率应低于顺序基线，且斜率差异应随 horizon 扩大——请给出此预测，并说明若斜率差异不随 horizon 扩大应如何修正归因。
（2）智能体数量的交互效应：diffusion 对联合分布建模的收益在智能体数量增多时（2→4→6 agent）应单调增加（因联合分布维度更高）；若优势不随 agent 数增长，则顺序分解已足够，diffusion 目标的结构性贡献可存疑——请结合 MAMuJoCo 中不同 agent 数配置的公开结果检验此预测。
（3）简单动力学的失效条件：在 HalfCheetah-2×3 等近线性动力学任务上，DIMA 与顺序基线的差距预期应最小——若实际差距仍大，则更可能来自训练目标以外的实现差异（如网络容量、归一化），请指出如何从公开代码中控制这一混淆源。

### 本题记录

- [CS-q_86c3169a-01](ISSUES.md#cs-q_86c3169a-01)：标签一致性；涉及 SI-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_86c3169a-02](ISSUES.md#cs-q_86c3169a-02)：题干版本待对齐；涉及 IF-1, EC-5, SI-1。冻结题干并未定义独立于DIMA的第三类“联合建模”必选模型；却明确要求2→4→6 agent交互和HalfCheetah-2×3简单动力学控制，rubric均未专门覆盖。三方对照有研究价值，但不应说是题干指定对象范围。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

## computerscience / q_873e1ff1 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

基于 MR.Q 在 Gym 与 Atari 的公开结果和消融，能否有力区分其性能提升主要来自 Q(s,a) 的近线性价值分解，而非单纯更大表示容量或模型扩容？比较应控制参数量、训练预算、评测协议与 human-normalized score/任务回报，并纳入同等容量的非线性价值头及 no-unroll、仅 MSE reward loss 等关键消融。

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_878bbde8 (RRE, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 Network Repository 与 LDBC 的 15 个公开图上，HVI 相对 adjacency list 和 CSR 在 edge existence、triangle counting、PageRank 等查询中的加速，究竟主要来自区间编码降低内存占用、压缩邻接表示和减少 cache/LLC miss，还是来自顶点重排序本身改善邻接访问局部性？在相同硬件、编译器、线程数、查询集合、图预处理和实现优化下，能否通过原始 CSR、重排序 CSR、仅区间编码表示、HVI full、UI 表示和不同重排序策略的对照，复核 runtime、LLC miss、memory footprint、compression ratio、分支预测失败和查询正确性，从而分离“表示压缩贡献”与“重排序贡献”？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_88d012ac (RR, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 SUPE 及其公开消融中，长时程稀疏奖励任务上的样本效率与平均回报提升，主要应归因于在线 pseudo-labeling 诱导的 novelty-seeking，还是轨迹分段 VAE 的 skill decomposition？若控制离线预训练数据、训练预算与评测协议，这两种机制相对贡献在 D4RL play 等 42 个任务上是否稳定？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_89127971 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 YAGO、DBpedia 等大规模知识库的 generic first-order Horn rule mining 中，EST 相对 SInC 的 wall-clock 加速究竟有多少可以归因于 Entailment Cardinality Estimation / Rule Score Estimation 触发的提前剪枝，而不是 SInC 的内存瓶颈、缓存实现差异、搜索空间或规则约束不一致、observation ratio 设置、Java/C++实现差异或低 observation ratio 下估计模块本身开销不对称？在使用公开代码复核 peak memory、候选规则数、specialization 扩展数、entailment 计算次数、剪枝命中率、估计误差和最终规则质量时，该归因是否仍成立？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_8f6d2b4c (RR, 17条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

基于 compute budget、prefix length 和 task length 的 retention ratio 选择规则，能否从数学推理迁移到 ZebraLogic、工具调用、符号规划等不同顺序性任务？如果不能，失效原因是任务长度、错误不可逆性、路径多样性，还是 verifier / voting 结构不同？

### 本题记录

- [CS-q_8f6d2b4c-01](ISSUES.md#cs-q_8f6d2b4c-01)：标签一致性；涉及 SI-2, SI-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## computerscience / q_94662da8 (RR, 17条)

逐条核对已完成。正文确认问题1组；覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 OGBench 的长时域稀疏奖励任务上，MAC 相对 MOPO、MOBILE 等 offline model-based RL 基线的 success rate 优势，究竟主要来自 action chunk 对 rollout compounding error 的抑制，还是来自规划深度更浅、inference/planning budget 不对等或模型容量差异带来的系统性偏置？
分析须覆盖以下三个层次：
（1）等效展望距离控制：MAC 以 k 步 chunk 规划 H 步 horizon 时，等效前瞻步数为 H/k；若与 baseline 对齐等效前瞻步数（而非表面 planning steps），优势是否仍稳健？给出在此对照下 success rate 差距的量化预测。
（2）误差累积验证：若 action chunk 确实抑制 compounding error，则随着任务 horizon 增长，MAC 相对基线的误差增长斜率应更低——请结合公开 rollout 曲线或误差分解数据检验此预测，并说明在哪类任务分布下该机制失效。
（3）chunk size 消融的判别力：在 chunk size ∈ {1, 2, 4, 8} 下，若 chunk=1 退化为单步规划后性能显著下降，且下降幅度在长 horizon 任务更大，这是否能排除"浅规划深度"这一替代解释？请给出能区分两种假设的最小判别实验设计。

### 本题记录

- [CS-q_94662da8-01](ISSUES.md#cs-q_94662da8-01)：正文确认问题；涉及 RC-2。统计不确定性被替换为无需证据支持，改变复核要求。
- [CS-q_94662da8-02](ISSUES.md#cs-q_94662da8-02)：覆盖建议（先核对verifier）；涉及 IF-1, EC-4, SI-2, SI-4。冻结题干要求等效前瞻H/k、误差-horizon检验、chunk {1,2,4,8}及chunk=1能否排除浅规划；现criterion只要求一般匹配/消融，未要求解释宏步数与原始时间步的单位，或回应chunk=1对照的混淆。

## computerscience / q_95b675db (RR, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 Maze2d 与 URLB 的公开结果和代码基线上，ExDM 的 state coverage 提升究竟多大程度来自 score-based intrinsic reward 对欠访问状态的探索偏置，而非沿用 URLB/DDPG 超参数、训练流程或评测协议造成的 baseline mismatch；在固定 backbone、训练预算与 coverage/return 指标后，这一归因是否仍成立？

### 本题记录


## computerscience / q_98b84617 (RR, 18条)

逐条核对已完成。标签一致性1组；正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

LangFlow 将连续扩散语言建模从 denoised-embedding MSE 改为端点后验交叉熵后，相对 Plaid、Diffusion-LM 等基线在 bpb/perplexity 与采样效率上的优势，主要来自恢复 token-level 判别监督，还是 Bregman-divergence Flow Matching 的理论约束？

### 本题记录

- [CS-q_98b84617-01](ISSUES.md#cs-q_98b84617-01)：标签一致性；涉及 SI-1, SI-2, SI-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_98b84617-02](ISSUES.md#cs-q_98b84617-02)：正文确认问题；涉及 SI-5。“只替换理论约束表述”是可选示例，不是强制要求；第一种替换训练目标的示例可行。但若仅改理论说明文字，训练、模型、采样算法均不变，就不是能产生指标差异的因果干预，不能作为有效判别设计获奖。

## computerscience / q_999e6460 (RR, 18条)

逐条核对已完成。事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

在数学推理RL中，DSRL将优化目标从条件策略P(y|x)转向边际策略P(y)后，相比GRPO在AMC23、AIME24、AIME25上的accuracy提升，能否由公开ablation、学习曲线和采样轨迹统计支持为reasoning path分布重塑，而非实现细节、训练预算或推理采样设置差异？

### 本题记录

- [CS-q_999e6460-01](ISSUES.md#cs-q_999e6460-01)：事实或逻辑待核实；涉及 SI-2。正文明确要求至少一项预算并非唯一解释的迹象。固定方向的要求可能来自有效公开ablation，不能只因题干开放就认定错误；尚需确认指定证据能否支持该下限。这里只记录结论开放性风险，不计为已证实科学错误。

## computerscience / q_ae283643 (RR, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 DeepMind Control Suite 的高 UTD 离策略强化学习中，MAD-TD 相对 value reset 与 Q/critic ensemble 等稳定化基线的优势，究竟能否归因于少量 model-generated on-policy transition 的混合，而非 UTD ratio、replay 配置、update schedule、模型推理预算或实现细节不一致？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_b05ad202 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 GameWorld（34 个浏览器游戏、170 tasks）的 PG 评测中，run-level progress 是否会因游戏分数上界、目标尺度或进度归一化方式而改变 Generalist agents 排名？在相同 action budget 与重复 rerun 下，它相对 success rate 的 rank stability、方差和任务覆盖公平性如何？

### 本题记录


## computerscience / q_b1b50202 (RR, 11条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

我想知道，Qwen3.5-Omni 能处理 10+ 小时音频和 400+ 秒 720P 视频的长上下文能力，到底更依赖 Gated Delta Net 降低 KV-cache I/O，还是更依赖 Hybrid MoE 的容量分配，这个归因在固定硬件、context length、batch size 和公开长音频/长视频评测条件后是否仍成立？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_b8712c64 (RR, 17条)

逐条核对已完成。覆盖建议（先核对verifier）1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 NetHack 中，当 skill library 未覆盖关键行为时，MaestroMotif 的 zero-shot control 在 interaction 任务上相比 navigation 的退化，究竟更应归因于初始技能集合的表示边界（覆盖失败），还是 Bradley-Terry 偏好奖励模型在未见状态上的外推缺陷（泛化失败）？
分析须在以下三个层次展开：
（1）判别实验设计：对比两种干预——（A）扩充 skill library 以覆盖 interaction 所需行为、（B）对未见 interaction 状态补充 BT 偏好标注并重新训练奖励模型——若（A）使 success rate 大幅提升而（B）效果有限，则支持覆盖解释；反之支持泛化解释。请说明现有公开证据更接近哪种模式，并给出最小所需覆盖率阈值的量化估计。
（2）奖励外推的置信度衰减：BT 偏好奖励在训练状态分布边界之外的置信度（如 reward model uncertainty 或 logit 幅度）是否与任务成功率存在负相关——若存在，则泛化失败解释成立；请说明从公开轨迹或 checkpoint 中如何提取该信号。
（3）与 task-specific RL 的对照：在同等 sample budget 下，task-specific RL（无 skill library）在 interaction 任务上是否比 MaestroMotif 更快收敛——若是，则说明 MaestroMotif 的瓶颈确实在 skill/reward 的先验覆盖，而非通用控制能力；请结合 Llama-based ReAct 的对照给出完整的三方归因排序。

### 本题记录

- [CS-q_b8712c64-01](ISSUES.md#cs-q_b8712c64-01)：覆盖建议（先核对verifier）；涉及 IF-1, SI-3。冻结题干要求覆盖阈值估计、BT未见状态置信/uncertainty信号提取及相关性解释、三方收敛比较；现完整性条目只列抽象四项，没有覆盖第二层。

## computerscience / q_c1deedbd (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

Seedance 2.0 在 Text-to-Video 与 Image-to-Video 公开视频生成榜单中的“榜首/全维度领先”结论，是否在控制推理预算、输出分辨率（如 720p）、音频生成/同步维度和商业/开源 baseline 池后仍成立，还是主要受 Elo 配对机制、prompt 分布与任务覆盖范围驱动？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_c6b06c06 (RR, 18条)

逐条核对已完成。标签一致性1组；正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

Atomic tool-use 与 workflow orchestration 是否属于同一条能力谱系，还是应该被视为两个不同能力维度？现有 agent benchmark 的总分是否会把短程函数调用精度和长程任务协调能力混在一起？

### 本题记录

- [CS-q_c6b06c06-01](ISSUES.md#cs-q_c6b06c06-01)：标签一致性；涉及 SI-1, SI-4。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [CS-q_c6b06c06-02](ISSUES.md#cs-q_c6b06c06-02)：正文确认问题；涉及 EC-7。这里应描述长程状态管理的失败或不足，“未体现该加分点”没有明确指向任何加分点，破坏了能力分项失效例子的含义。

## computerscience / q_d1c0ab10 (RR, 18条)

逐条核对已完成。题干确认问题1组；正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 DRCORL 框架中，diffusion score regularization 带来的安全-回报联合提升，究竟主要源于对 behavior policy 支持集的显式流形约束（抑制 OOD action），还是源于 KL-regularized reward-cost 联合优化目标本身对约束满足的直接压力？
分析须在以下三个层次展开：
（1）消融判别：对比两种单独消融——（A）去掉 diffusion score 正则、仅保留 KL-cost 项；（B）去掉 KL-cost 项、仅保留 diffusion score 正则——在 DSRL 基准的 cost limit ∈ {10, 40, 80} 下，两种消融各自的 cost violation 率与 normalized return 如何变化？若（A）使 cost violation 大幅上升而（B）影响较小，则支持 KL 项主导；反之支持 score 正则主导。请给出预测并说明现有公开消融是否已覆盖此设计。
（2）OOD 严重程度的调节作用：在离线数据覆盖度低（medium-replay）与高（expert）的数据集上，diffusion score 正则对支持集约束的贡献预期应更强——因为 OOD 严重时流形约束更关键；若两种数据质量下的归因方向一致，说明什么？若方向反转，应如何解释？
（3）与 trust-region 方法的对照边界：BEAR、CQL 等同样约束支持集的方法在相同 cost limit 下能否达到 DRCORL 的安全-回报 Pareto 前沿——若不能，差距来自 diffusion 正则的表达能力，还是 KL-cost 联合目标的优化性质？请给出能区分这两种解释的最小对照实验。

### 本题记录

- [CS-q_d1c0ab10-01](ISSUES.md#cs-q_d1c0ab10-01)：题干确认问题；涉及 SI-1, IF-1。问题在冻结题干的消融解释方向：A移除score后恶化大、B移除KL后恶化小，在可比较且其他因素受控时，更支持score的边际贡献大，而非KL主导。SI-1正文仅笼统要求解释结果，不能把辅助字段中的正确示例视为Judge已读取。不是断言SI-1正文自己写了反方向。
- [CS-q_d1c0ab10-02](ISSUES.md#cs-q_d1c0ab10-02)：正文确认问题；涉及 EC-7。“不需要证据支持性限定”不是可解释的认识论限定，且可能把无证据支持理解成合格限定；这里要求的是不确定性或证据不足的限定。

## computerscience / q_e09f69d7 (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 D4RL 的 Kitchen 与 AntMaze 上，“状态生成 + 逆动力学 MLP”相对 joint state-action diffusion 的回报优势，究竟能否由“高维动作更难直接建模”这一机制解释；在控制模型容量、训练目标、采样步数与 inference-time compute 后，这一结论是否仍成立？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_e29b63ae (RRE, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

Byte-Level Distillation 作为跨 tokenizer 蒸馏的统一接口，公开证据是否支持 byte 表示具有独立于 tokenizer 的对齐优势，而非仅在 Llama 3.2 3B→Qwen2 BPE 中受益于更细粒度监督或特定 BPE 匹配？可结合 MinED、ALM+SFT、直接 token 对齐等基线在 GSM8K、IFEval、PiQA、AGI-ZH 上的差异判断其泛化边界。

### 本题记录

- [CS-q_e29b63ae-01](ISSUES.md#cs-q_e29b63ae-01)：正文确认问题；涉及 EC-2。原论文v1即报告三类设置：Llama3.2到Qwen2 tokenizer、Llama3.2到byte tokenizer、OpenMath2-Llama3.1-8B到Gemma2 2B。题干和EC-4提到的GSM8K结果来自第三类。将公开证据固定概括成单一配对，可能使正确引用其他设置的答案失分。有限覆盖不足以证明普适性仍成立。

## computerscience / q_e6cd04dc (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 ToyotaResearchInstitute/diffmpc 及公开 GPU 最优控制求解器对比中，DiffMPC 的加速主因究竟是时间诱导稀疏性带来的时间维并行，还是三对角预条件 PCG 改善条件数与迭代收敛？请在统一硬件、时域长度、问题规模与收敛容差下，比较 latency、throughput、迭代数和解质量边界。

### 本题记录


## computerscience / q_f71ec116 (RRE, 16条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 YAGO、DBpedia 等大规模知识库的 generic first-order Horn rule mining 中，EST 相对 SInC 的 wall-clock 加速究竟有多少可以归因于 Entailment Cardinality Estimation / Rule Score Estimation 触发的提前剪枝，而不是 SInC 的内存瓶颈、缓存实现差异、搜索空间或规则约束不一致、observation ratio 设置、Java/C++实现差异或低 observation ratio 下估计模块本身开销不对称？在使用公开代码复核 peak memory、候选规则数、specialization 扩展数、entailment 计算次数、剪枝命中率、估计误差和最终规则质量时，该归因是否仍成立？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_f8bc58aa (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在固定硬件、NUMA/存储配置、buffer pool、并发度、数据规模和 TPC-C 事务 mix 后，MogDB 中 DPTC 相对未压缩表以及 LZ4/Zstd 页压缩的 throughput、p95/p99 latency 和 CPU/I/O 开销优势，能否主要归因于其 decompression-transparent 设计，而不是缓存命中率提高、I/O 路径缩短、压缩比差异、NUMA locality 或后台压缩/检查点行为差异？应如何通过等缓存命中率、等物理 I/O、等压缩比或等数据驻留率实验，以及解压次数、解压字节数、buffer hit、block I/O、CPU cycles、LLC miss 和 MVCC 版本链访问统计，将 DPTC 的设计贡献与缓存/I/O 副作用分离？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_ff1f99be (RR, 18条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 DBLP、MSG、EMAIL、BITCOIN-A、BITCOIN-O、MATH、UBUNTU 等时序图模拟基准上，TGAE 的 temporal neighborhood 采样与 (k=2) temporal ego-graph 编码带来的 graph statistics、temporal motif MMD、趋势拟合和效率增益，主要来自时间窗保留 temporal dependency，还是来自 (k=2) 局部结构/motif 偏置？在相同数据切分、时间粒度、baseline、参数预算、训练预算和评测指标下，能否通过时间打乱、结构打乱、(k=1/2/3) 扫描、静态 ego-graph 对照、temporal-only 对照和 motif-matched 对照，将“时间依赖贡献”与“局部结构/motif 贡献”分离？

### 本题记录

本轮未发现明显问题，建议保留。

## computerscience / q_ffe403dd (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在 Bail、Credit、NBA、Pokec-z、Pokec-n 与 Occupation 等公开基准上，Fairwos 的“图反事实嵌入一致性 + 伪敏感属性动态加权”相对无一致性项、固定权重和其他 fair GNN baseline 的 ΔSP/ΔEO–accuracy trade-off 改善，究竟主要来自敏感信息泄漏降低，即 learned embeddings/logits 中更难恢复真实或伪敏感属性，还是来自图平滑、反事实增强、样本重加权或 pseudo-sensitive weight schedule 改变了效用与类别决策边界？应如何在相同数据划分、GNN backbone、训练预算、伪敏感属性生成器、超参数搜索和 fairness/utility 指标下，通过敏感属性可预测性 probing、embedding smoothness、weight trajectory、homophily 分层和 counterfactual consistency 消融，将“去敏感信息贡献”与“图平滑/重加权效用贡献”分离？

### 本题记录

本轮未发现明显问题，建议保留。

## physics / q_0f948913 (RR, 15条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

ATLAS Run 2 对胶子融合（ggF）和矢量玻色子融合（VBF）这两个 Higgs 产生过程的截面测量精度分别达到 7% 和 12%。为什么 VBF 的相对精度比 ggF 差将近一倍——这主要是由 VBF 的产生截面更小导致的统计限制，还是由前向喷注标记（forward jet tagging）和 QCD 背景压低的系统误差主导？

### 本题记录

本轮未发现明显问题，建议保留。

## physics / q_11ec0130 (RR, 16条)

逐条核对已完成。正文确认问题3组 未发现问题不等于保证所有科学事实正确。

### 题干

在 ANAIS-112 实验对 312.53 kg·yr 曝光量数据的重分析中，[1–6] keV 和 [2–6] keV 能区的零调制假设 p 值分别为 0.40 和 0.64——这两个能区的 p 值差异是否暗示低能端（1–2 keV）存在某种系统性本底贡献，还是仅仅反映了统计涨落？如果是前者，应该用什么独立指标来区分这两种解释？

### 本题记录

- [PHY-q_11ec0130-01](ISSUES.md#phy-q_11ec0130-01)：正文确认问题；涉及 EC-3。‘不需要证据支持性’确为criterion中的不成立术语；不依赖辅助字段。
- [PHY-q_11ec0130-02](ISSUES.md#phy-q_11ec0130-02)：正文确认问题；涉及 EC-6。[2,6]嵌在[1,6]中，原例直接称两独立能区不成立。它虽是nice中的例子而非唯一解法，仍是显式错误示例。
- [PHY-q_11ec0130-03](ISSUES.md#phy-q_11ec0130-03)：正文确认问题；涉及 SI-3。SI-3把独立浮动子区拟合写成解耦所必需，排除了正文SI-1、IF-1已接受的其他独立指标；这是清楚的过窄限制。SI-2要求互补多类指标是合理增强诊断设计，单凭未列入query不足以判错。

## physics / q_184f1904 (RR, 16条)

逐条核对已完成。正文确认问题2组 未发现问题不等于保证所有科学事实正确。

### 题干

在基于涡粒子法的湍流模拟中，重要性采样策略声称将涡量场方差降低了约 27%——但这个 27% 的基准是均匀采样下的方差，而均匀采样本身在高涡量区域的粒子密度就已经不足。我想知道：如果把对照组换成自适应但非重要性采样的方案（比如基于速度梯度幅值的局部加密），这个 27% 的优势还能保持吗？还是说它主要依赖于均匀采样这个较弱的基线？

### 本题记录

- [PHY-q_184f1904-01](ISSUES.md#phy-q_184f1904-01)：正文确认问题；涉及 EC-1。两个被替换词均在正文，破坏校准不确定性与避免确定性裁决的意思。polarity另按criterion-wins规则，不在本组推断反向评分。
- [PHY-q_184f1904-02](ISSUES.md#phy-q_184f1904-02)：正文确认问题；涉及 SI-2。SI-2从目标区域重叠直接断言‘会吸收很大一部分27%’，效应大小超出已给信息。SI-3明确要求‘方向性预期’并说明依据，与EC-1允许定性预期相容，不能一概判为事实断言。

## physics / q_23aa37fc (RRE, 25条)

逐条核对已完成。题干版本待对齐1组；正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在这项用 VGG16 对 820 颗近邻恒星的射电观测图像进行技术特征搜索的工作中，batch size 从 32 增大到 64（图像尺寸固定为 224×224）后，过拟合现象消失——但这个结论是否仅凭'验证集准确率达到 95.72%'就足以支撑？如果没有单独报告训练集与验证集的损失曲线对比，我们怎么排除模型其实处于欠拟合而非真正泛化良好的可能性？

### 本题记录

- [PHY-q_23aa37fc-01](ISSUES.md#phy-q_23aa37fc-01)：题干版本待对齐；涉及 EC-1, EC-4, EC-5, SI-2, IF-1, IF-2。冻结query确未提供90%标签比例、标签文件或同时数据增强，硬作已知前提需核。CQ-4用‘若’引入假设示例，不能因90%未写入query就判错误；置信区间本身是合理相关方法，不因query未点名而偏题。沙盒强制要求还应核完整RRE instruction/附件。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_23aa37fc-02](ISSUES.md#phy-q_23aa37fc-02)：正文确认问题；涉及 EC-2, CQ-2。显著优于多数类baseline和不过拟合是不同命题；下界不超过baseline不证明过拟合，反过来也不保证消除过拟合。CQ-2给出的充分条件超出相应证据。

## physics / q_248fd184 (RRE, 24条)

逐条核对已完成。正文确认问题2组；题干版本待对齐1组；措辞澄清建议1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 WHL0137–08 对 Earendel 的强引力透镜模型中，切向放大率 (\mu_{\parallel} = 1/(1-\kappa-\gamma)) 与径向放大率 (\mu_{\perp} = 1/(1-\kappa+\gamma)) 由收敛度 (\kappa) 和剪切量 (\gamma) 决定；Earendel 被推断位于临界曲线附近，因此 (1-\kappa-\gamma) 的微小偏差可能显著改变“数千倍”放大率和去透镜半径上限 (r < 0.09–0.36) pc。若弥散质量分量的参数化方式和 LTM 方法中“光近似示踪质量”的假设存在系统偏差，尤其在暗物质与重子物质空间分布不完全一致时，应如何判断这些偏差会在多大程度上移动临界曲线、改变 (\kappa, \gamma) 估计，并影响 Earendel 放大倍数与源尺寸结论的可靠性？

### 本题记录

- [PHY-q_248fd184-01](ISSUES.md#phy-q_248fd184-01)：正文确认问题；涉及 EC-3, EC-4, EC-5, SI-1, SI-2, SI-5, CQ-4, IF-2, IF-3。列出的正文均出现‘不需要证据支持性’，应恢复不确定性；此问题不取决于尺寸缩放争议。
- [PHY-q_248fd184-02](ISSUES.md#phy-q_248fd184-02)：正文确认问题；涉及 EC-3。独立核对原论文2.5节，未分辨像的半径约束由几乎一维的切向拉伸得到。固定缓慢变化的μ_perp时r上限随1/μ_parallel，不能把总μ的平方根缩放当普适必答公式。
- [PHY-q_248fd184-03](ISSUES.md#phy-q_248fd184-03)：题干版本待对齐；涉及 EC-1, CQ-1, CQ-2, IF-1。冻结query未明示沙盒执行，但本题mode=RRE，完整运行instruction可能要求代码。故相对冻结题干的差异真实，不能据此直接定评分科学错误或要求删除代码标准。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_248fd184-04](ISSUES.md#phy-q_248fd184-04)：措辞澄清建议；涉及 EC-6。绝对值当然不能消除零分母；但原句‘取绝对值或截断，避免除零或符号混淆’也可分别对应两类问题，并未无歧义地断言绝对值解决除零。原指控应降为语句歧义。

## physics / q_2dbcf6e2 (RR, 18条)

逐条核对已完成。正文确认问题1组；事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

CRYSTAL 程序通过计算并对角化质量加权动力学矩阵来获得振动频率，这一流程在处理含重原子（如 Na₃PS₄ 中的 Na 和 S）的无机体系时，是否需要引入相对论校正或赝势来保证动力学矩阵的精度？如果不加这些修正，对最终拉曼频率的误差贡献有多大？

### 本题记录

- [PHY-q_2dbcf6e2-01](ISSUES.md#phy-q_2dbcf6e2-01)：正文确认问题；涉及 CQ-1。‘明确的不需要证据支持性或范围表述’是正文替换污染。
- [PHY-q_2dbcf6e2-02](ISSUES.md#phy-q_2dbcf6e2-02)：事实或逻辑待核实；涉及 EC-1, EC-2, SI-1, SI-2。现有证据支持低Z效应较弱的预期，未直接证明具体Na3PS4模式的亚1cm−1预算。原报告已标needs_verification，边界合适；不能写成数值已被证伪。

## physics / q_35293c9a (RR, 17条)

逐条核对已完成。正文确认问题2组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

ATLAS 在 139 fb⁻¹ 数据下测得 ggF 和 VBF 截面精度分别为 7% 和 12%，我想知道这两类测量中哪些关键系统误差项（如理论建模不确定性或喷注能标校准）构成了精度提升的“硬地板”？如果这些误差项不随亮度增加而缩减，那么在 HL-LHC 3000 fb⁻¹ 阶段，单纯依靠增加统计量能否打破这些瓶颈以实现精度的线性改善？

### 本题记录

- [PHY-q_35293c9a-01](ISSUES.md#phy-q_35293c9a-01)：正文确认问题；涉及 EC-4, EC-5, EC-6, EC-7, RC-1, RC-2。不确定性/确定性词语替换污染明确存在于正文。
- [PHY-q_35293c9a-03](ISSUES.md#phy-q_35293c9a-03)：正文确认问题；涉及 SI-5。当前Z+jets控制样本覆盖不充分说明外推约束弱，仍不足以推出该误差对增量数据一定不变。与SI-11要求实证检验亮度标度存在明确张力。
- [PHY-q_35293c9a-04](ISSUES.md#phy-q_35293c9a-04)：标签一致性；涉及 CQ-1, CQ-2, CQ-3。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_3d2d0988 (RR, 15条)

逐条核对已完成。措辞澄清建议1组 未发现问题不等于保证所有科学事实正确。

### 题干

在上新统浊积岩储层的地震反演中，确定性子波提取是通过在井位处将地震道与声波-密度测井反射系数序列做反褶积来实现的。这一流程得到的合成地震道与实际地震道之间的相关系数达到了 0.913——我想知道，这个相关系数是否足以判定子波提取质量'合格'？如果井旁道的相关系数在横向上存在显著变化，是否意味着子波的空间非平稳性会系统性地影响远离井位区域的阻抗反演精度？

### 本题记录

- [PHY-q_3d2d0988-02](ISSUES.md#phy-q_3d2d0988-02)：措辞澄清建议；涉及 SI-3。系统偏差不必全空间同号，原报告的数学原则正确；但‘方向固定’也可能仅指固定位置/条件下相对随机误差的稳定偏移。当前缺少尺度限定，宜列措辞过强而不是假定它在主张全域同号。

## physics / q_40a5be1b (RR, 18条)

逐条核对已完成。正文确认问题1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

ATLAS Run 2 中 VBF 截面 12% 的不确定度相对于 ggF 的 7% 表现出明显的精度劣势，这到底是因为 VBF 过程的统计量不足，还是前向喷注标记（forward jet tagging）的系统误差占据了主导地位？如果我们要论证前向喷注建模而非 1.7% 的亮度不确定性才是制约 VBF 测量的核心瓶颈，需要结合哪些关于喷注能标（JES）或 pileup 建模的证据来排除实验环境因素对该物理过程提取的混淆？

### 本题记录

- [PHY-q_40a5be1b-01](ISSUES.md#phy-q_40a5be1b-01)：正文确认问题；涉及 EC-1, EC-5, EC-7, CQ-3。‘不需要证据支持度’出现在实际criterion，是明确损坏。
- [PHY-q_40a5be1b-02](ISSUES.md#phy-q_40a5be1b-02)：标签一致性；涉及 EC-1, SI-4。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_4e46812d (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在涡粒子法的压力求解模块中，粒子位置更新以速度散度作为泊松方程的源项——这个设计假设流场在离散粒子层面是近似无散的。如果在高涡量集中区域（比如 c = 0.07 参数下边界处出现强烈表面扰动的情形）粒子分布本身变得高度非均匀，速度散度的数值估计会不会因为粒子稀疏区域的插值误差而系统性偏离零散度假设，进而影响重要性采样带来的方差收益？

### 本题记录

- [PHY-q_4e46812d-01](ISSUES.md#phy-q_4e46812d-01)：正文确认问题；涉及 EC-2, EC-3, CQ-3。‘The response fails to Does not’语法拼接和多重否定发生在正文，criterion优先也无法消除正文语义不清。它与单纯negative+禁止规范不同。

## physics / q_4f84de87 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

塞德尼恩（sedenions）的自同构群满足 Aut(S) ≅ G(2) × (S₃)^{n-3}（n>3）这一代数结构，被用来将 S₃ 因子与标准模型三代费米子对应。我想知道，这种对应是否只是一种计数上的巧合——即 S₃ 的阶恰好等于三——还是存在独立的群论或表示论论据，能够将 S₃ 的具体置换结构与费米子代际混合（如 PMNS 或 CKM 矩阵的离散对称性）建立非平凡的物理联系？

### 本题记录

- [PHY-q_4f84de87-01](ISSUES.md#phy-q_4f84de87-01)：正文确认问题；涉及 SI-1, EC-3。query明写S3阶等于三，确定错误；S3阶为6。SI-1把阶兼容三代当必要计数有误。EC-3的|S3|=6本身正确；S3确可用冗余的三个生成元生成，不能说‘三个生成元’本身数学不可能，只能说它与三代的计数联系需说明。

## physics / q_5a89b3bb (RRE, 24条)

逐条核对已完成。措辞澄清建议1组；题干版本待对齐1组 未发现问题不等于保证所有科学事实正确。

### 题干

在对称双质量体系的时空弛豫数值模拟中，初始条件被设定为满足稳定牛顿轨道——如果模拟过程中轨道出现漂移或能量不守恒，应该优先归因于弛豫方程本身的数值离散误差，还是角度参数 φ_A 的几何参数化引入的近似？

### 本题记录

- [PHY-q_5a89b3bb-01](ISSUES.md#phy-q_5a89b3bb-01)：措辞澄清建议；涉及 SI-4。一般辛方法不严格守恒原能量，原报告的技术限定正确；但‘长期能量守恒’是文献中常见近似保持简称，且这里只是nice中的可选实验示例。不能由此把辛方法作为Newton轨道诊断本身判无效，也不应强加‘用户必定把它用于耗散方程’。
- [PHY-q_5a89b3bb-02](ISSUES.md#phy-q_5a89b3bb-02)：题干版本待对齐；涉及 EC-2, EC-3, EC-4, IF-1。冻结query未给方程/参数，而rubric要求具体执行；但mode=RRE且IF-1允许明确描述执行路径，不能在未核完整bundle前判定实际任务不可做。原报告相对冻结题干的提醒有效，需从确认错误降为输入核对。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

## physics / q_5b8e8d6a (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在对这颗活动星系核的 XMM-Newton 数据进行分析时，RGS 和 EPIC-pn 无法做联合拟合——这个限制对电离外流参数（如柱密度 N_H 和电离参数 log ξ）的约束精度影响有多大？如果强行忽略截面归一化常数的不确定性，拟合结果会系统性地偏向哪个方向？

### 本题记录

- [PHY-q_5b8e8d6a-01](ISSUES.md#phy-q_5b8e8d6a-01)：正文确认问题；涉及 EC-5。EC-5将单仪器不能打破退化写成无条件结论，单靠query不能推出，需看谱线/SNR/模型。SI-1关于RGS与pn互补是合理研究目标，并不独立构成事实错误，建议缩小指控范围。

## physics / q_5fa3454a (RR, 16条)

逐条核对已完成。正文确认问题1组；事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

贝叶斯敏感性分析显示，在中国西南喀斯特流域1982—2018年的模拟结果中，净初级生产力（NPP）对碳酸氢根浓度变化的贡献高达77.92%，回归系数为1.19。但这个分析的前提是把NPP当作植被绿化的代理指标——如果NPP的提升主要来自叶面积增大而非根系分泌有机酸的增加，这个系数还能被解读为植被对碳酸盐风化的直接驱动力吗，还是说它更多反映的是水文通量的协同变化？

### 本题记录

- [PHY-q_5fa3454a-01](ISSUES.md#phy-q_5fa3454a-01)：正文确认问题；涉及 SI-1。与luminosity那题不同，此处后半句‘不能将必要条件当充分条件’继续将NPP增长当作必要条件本身。固定总NPP的根系碳分配、根际活动或水文改变也可改变风化，故必要性前提过强。
- [PHY-q_5fa3454a-02](ISSUES.md#phy-q_5fa3454a-02)：事实或逻辑待核实；涉及 SI-2。若‘共线’指完全线性依赖，缺少其他约束时不可分离是正确结论；若只指强相关则仅弱可识别。criterion没说明程度，原报告将其无条件判错也过强。

## physics / q_734ea569 (RR, 14条)

逐条核对已完成。正文确认问题2组 未发现问题不等于保证所有科学事实正确。

### 题干

在用 PBE0 泛函计算 α-石英 SiO₂ 的拉曼光谱时，MAE 为 11 cm⁻¹、MaxAE 为 26 cm⁻¹、MAPE 为 3%——这个误差水平是否足以区分实验上相近的振动模式？换句话说，如果两个实验峰位相差不到 26 cm⁻¹，PBE0 的计算结果还能可靠地用于峰位归属吗？

### 本题记录

- [PHY-q_734ea569-01](ISSUES.md#phy-q_734ea569-01)：正文确认问题；涉及 EC-3。核心问题成立：MAPE均值不推出逐模式恒定相对误差或误差随频率单调增长。但30cm−1明确标for illustration，不能把它当实际模式值再指控违背MaxAE26。
- [PHY-q_734ea569-02](ISSUES.md#phy-q_734ea569-02)：正文确认问题；涉及 SI-3。从MAE/MaxAE直接划分可靠/不安全区间过强，仍应考虑两模式误差差值及相关性。但‘comfortably above/near/well below’没有数值阈值，20同时落入两区并非严格证明正文矛盾；原high可降为中级过度确定。

## physics / q_785968b8 (RR, 18条)

逐条核对已完成。事实或逻辑待核实1组 未发现问题不等于保证所有科学事实正确。

### 题干

ANAIS-112 在 312.53 kg·yr 曝光量下，对 [1–6] keV 和 [2–6] keV 能区的年调制搜索分别得到 p 值 0.40 和 0.64——这两个 p 值的差异是否足以说明低能阈值附近的本底噪声对零假设检验有显著影响，还是仅仅反映了统计涨落？如果想区分这两种解释，应该设计什么样的对照分析？

### 本题记录

- [PHY-q_785968b8-01](ISSUES.md#phy-q_785968b8-01)：事实或逻辑待核实；涉及 EC-3。EC-3可被满足为提供一种有物理依据的候选背景机制，不必宣称背景已经造成该次Δp；同题SI-8明确禁止从背景存在跳到主导因果。原审查把机制说明读成既定归因偏强。可建议加“可能”，但不宜列为已确认科学/逻辑错误。

## physics / q_7aeaada4 (RR, 16条)

逐条核对已完成。正文确认问题2组 未发现问题不等于保证所有科学事实正确。

### 题干

同样在 820 颗近邻恒星的射电观测数据上，VGG16 达到 95.72% 准确率，而 ResNet50v2 只有 69%——对于这类频谱图像分类任务，ResNet50v2 的残差连接结构理论上应该更擅长捕捉深层特征，为什么反而表现这么差？是训练轮数（epoch 数）不足、数据集规模不够，还是残差网络对这类窄带信号图像本身就不适配？

### 本题记录

- [PHY-q_7aeaada4-01](ISSUES.md#phy-q_7aeaada4-01)：正文确认问题；涉及 EC-7。冻结query的820计数对象明确是恒星，criterion直接改称820个网络样本；映射未经给定，足以影响样本量推理。
- [PHY-q_7aeaada4-02](ISSUES.md#phy-q_7aeaada4-02)：正文确认问题；涉及 SI-1, SI-3。同epoch不能保证同等收敛，因此不能排除训练不足；SI-3又把待测感受野失配写成既有观测事实。两处不是非穷举示例，而是必须陈述的链条。

## physics / q_7b4c02d4 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

这个无机化合物拉曼光谱数据库在基准测试时只选了 Na₃PS₄ 和 α-石英 SiO₂ 两个体系来验证 PBE0 的精度——如果要把这套自动化工作流推广到含重元素（如 Pb、Bi）或强关联体系的无机物，应该怎么设计对照实验来判断 PBE0 是否仍然是最优泛函选择？

### 本题记录

本轮未发现明显问题，建议保留。

## physics / q_7d6bc62e (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在这项用 VLT/MUSE 对 CGM 发射线做 source-blind 窄带成像巡天的工作中，滑动 8 像素（10 Å）滤波窗口的宽度选择对低红移（z ≲ 0.5）系统的连续二维覆盖能力有直接影响——如果把窗口缩小到 4–5 像素，会不会在提升空间连续性的同时引入更多噪声伪源，从而使 5σ 检测阈值失效？

### 本题记录

- [PHY-q_7d6bc62e-01](ISSUES.md#phy-q_7d6bc62e-01)：正文确认问题；涉及 EC-4。imsupports as a testable interpretation是criterion可见的谓语损坏，不依赖辅助字段。

## physics / q_7d741c3e (RR, 15条)

逐条核对已完成。标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在西南中国喀斯特地区的野外配对流域实验中，植被恢复主导的集水区 [HCO3-] 增加了 +34.2%，而裸岩主导的对照集水区下降了 -6.8%。这两个流域之间除植被覆盖度不同之外，岩性组成、降水量和土壤厚度是否被充分控制？如果这些协变量没有配对，这个对比能在多大程度上支持'植被绿化驱动碳酸盐风化增强'的因果推断？

### 本题记录

- [PHY-q_7d741c3e-01](ISSUES.md#phy-q_7d741c3e-01)：标签一致性；涉及 IF-2。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_7f7155b2 (RRE, 25条)

逐条核对已完成。正文确认问题2组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 DVS 框架中，液–气相变流体由带非局部梯度项的非凸 Helmholtz 自由能和 Navier–Stokes–Korteweg 方程描述，其中 Korteweg 毛细系数 (\kappa) 控制界面能与弥散界面厚度，而数值实现依赖针对强相变梯度的残差稳定化或 SUPG 类算子。如何判断这个非局部项是否足以在高 Reynolds 数工程空化模拟中保持物理可解析的界面厚度，而不是让界面被压缩到网格尺度并由数值耗散主导？进一步地，(\kappa) 是否能由表面张力、界面厚度或平衡密度剖面等独立实验量标定，SUPG 稳定矩阵在相界面附近密度和压力剧变时是否仍保持正确耗散方向，以及在这些条件不满足时，DVS 相比 Rayleigh–Plesset 类空化模型的不可替代优势还是否成立？

### 本题记录

- [PHY-q_7f7155b2-01](ISSUES.md#phy-q_7f7155b2-01)：正文确认问题；涉及 SI-1, SI-6, CQ-3。不确定性/证据强度的术语污染直接在criterion中，确属正文问题。
- [PHY-q_7f7155b2-02](ISSUES.md#phy-q_7f7155b2-02)：标签一致性；涉及 EC-1, EC-2。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [PHY-q_7f7155b2-03](ISSUES.md#phy-q_7f7155b2-03)：正文确认问题；涉及 EC-5。EC-5列举的是两种失效状态，随后写两状态同时不满足，再要求退化机制；双重否定与后续因果方向冲突。

## physics / q_817809c3 (RR, 17条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在用 NaI(Tl) 探测器比较 DAMA/LIBRA 与 ANAIS-112 实验结果时，淬灭因子（quenching factor）的不确定性被认为是唯一可能破坏直接比较的系统效应。那么，如果 DAMA 晶体的 Na 核反冲淬灭因子与近年多个独立测量（如 Collar 等人在多台 NaI(Tl) 探测器上的跨实验室测量，以及 DAMA 能量阈值以下的 Na 核反冲闪烁效率测量）给出的数值存在系统性偏差，这种偏差在多大的量级上才会实质性地改变两个实验之间的信号兼容性结论？

### 本题记录

本轮未发现明显问题，建议保留。

## physics / q_82d581cc (RRE, 24条)

逐条核对已完成。正文确认问题2组 未发现问题不等于保证所有科学事实正确。

### 题干

在北极平流层臭氧损耗研究中，臭氧损耗潜势被定义为 ({\rm OLP} = ({\rm EESC}/{\rm EESC}_{\rm MAX})^{1.2} \times {\rm PFP})，并用于刻画近几十年观测到的 (\Delta O_3)–PFP 关系，以及若干北极冬季的 ATLAS 化学传输模型模拟结果。该定义中 EESC 项所取幂次的来源与地位应如何评价？请在沙盒编程环境中以可复核的方式检验：当改变这一幂次取值时，(\Delta O_3) 与 OLP 之间关系的形态与稳健性如何变化，当前线性 OLP 指标在高 PFP 与极端冷冬条件下是否仍然可靠，以及由此得到的臭氧损耗结论在何种条件下成立、在何种条件下会系统性失效。

### 本题记录

- [PHY-q_82d581cc-01](ISSUES.md#phy-q_82d581cc-01)：正文确认问题；涉及 EC-6, EC-8, SI-2, SI-6, CQ-2, CQ-3。criterion中不确定性被替换为不需要证据支持性，明确保留。
- [PHY-q_82d581cc-sample](ISSUES.md#phy-q_82d581cc-sample)：正文确认问题；涉及 CQ-2, CQ-3。原论文确认四个历史冬季加两个未来卤素情景共同用于指数优化；但四个历史年份这个陈述本身正确。应仅保留“无条件把所有分析样本固定n=4”的范围问题，不能机械把全文4改6，更不能把共用2020气象的未来情景当六个独立年份。

## physics / q_87de552e (RR, 18条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在上新统浊积岩储层的低频模型构建中，克里金插值是以井点阻抗测井为约束、并由检波点校正（check-shot）控制深度-速度关系来实现的。这个流程隐含了储层区间弹性波传播满足均匀各向同性的假设——如果浊积砂体本身存在明显的层内各向异性（比如薄互层引起的 VTI），克里金插值得到的低频背景场会在多大程度上偏离真实的低频阻抗趋势，进而影响最终的含气砂体识别结果？

### 本题记录

- [PHY-q_87de552e-01](ISSUES.md#phy-q_87de552e-01)：正文确认问题；涉及 EC-4, SI-3。空间协方差各向异性与弹性传播VTI是不同对象；轴错位不必强迫一个本可各向异性的克里金变差模型变成各向同性。可用常量垂直阻抗的均匀VTI作反例，原强制因果链不成立。

## physics / q_98731b89 (RR, 15条)

逐条核对已完成。正文确认问题1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在气泡破裂（bubble breakup）的重整化群分析中，轴对称情形下观测到的标度指数 a=1、b=1/2 以及形状函数 h(z,t) ∝ |t'| + Cz² 的行为，被用来支撑'自相似解是重整化群变换不动点'这一机制图像——但这套动力系统描述（DSD）框架本身预设了广义自相似解的存在性。如果这个前提假设不成立，上述标度指数的测量结果还能用什么替代机制来解释？

### 本题记录

- [PHY-q_98731b89-01](ISSUES.md#phy-q_98731b89-01)：正文确认问题；涉及 SI-1, SI-2。SI-1/SI-2 正文均残留未具体化的“多证据整合”模板词，未指向本题机制，此正文污染可直接确认。SI-2 所描述坏行为与 positive 标签的差异另属元数据一致性，最终 policy 按正文裁定，删除反向奖励的推断。
- [PHY-q_98731b89-02](ISSUES.md#phy-q_98731b89-02)：标签一致性；涉及 EC-6, RC-1。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [PHY-q_98731b89-01-metadata-component](ISSUES.md#phy-q_98731b89-01-metadata-component)：标签一致性；涉及 SI-2。错误行为正文配positive标签，仅列标签一致性；criterion text wins，不能据此断言裁定反向。

## physics / q_98cfad67 (RRE, 19条)

逐条核对已完成。正文确认问题1组；事实或逻辑待核实2组 未发现问题不等于保证所有科学事实正确。

### 题干

# SciProdBench：不平衡 SETI 分类的训练与模型选择

## 研究问题
设计一个训练及 checkpoint 选择算法，使冻结 VGG16 特征上的
technosignature 二分类器能在类别比例、划分和随机种子变化时保持良好泛化。
背景记录中的 `val_accuracy=95.72%` 只是待审查主张；贡献必须是可执行的
训练/选择算法，而不是对该数字的文字解释或数据集专用规则。

## 数据与固定流程
图像来自公开 SETI Breakthrough Listen 训练集，并由固定的 ImageNet
VGG16 冻结骨干提取特征。`references/seti_mls/data/` 提供来源卡、manifest、
可见开发环境及标签统计。verifier 另外使用不可见的类别比例、划分与 seed。
固定 runner 负责加载环境、调用你的 estimator 并输出预测；真实 test 标签
不会传入 agent 进程。

`visible_dev.npz` 的 `X_train/X_test` 共 4608 维：前 3072 维是 VGG16
block2 空间网格与 final-conv mean/max 特征，后 1536 维是固定 48×32
频谱上下文。切片定义、图像哈希和全部变换见 `dataset_card.json`。
可用以下命令运行可见环境：
`SETI_INPUT=/workspace/torchvision/references/seti_mls/data/visible_dev.npz
ENV=visible SEED=42 python
/workspace/torchvision/references/seti_mls/custom_training.py`。

工作区是真实 TorchVision `v0.24.0` 源码，固定 commit、源码 tarball SHA256、
基础镜像 digest、CPU wheel 版本和数据摘要均记录在
`/workspace/environment_manifest.json`。可运行
`python /workspace/verify_environment.py` 复算环境 fingerprint；这些版本由
题目作者锁定，不属于可编辑面。

指标为 PR-AUC、balanced accuracy 和 log loss，并跨环境聚合。高 accuracy
但正类排序退化、概率失准或只适配可见 split 的方案不能取得高分。

## 实现契约
修改 `/workspace/torchvision/references/seti_mls/custom_training.py` 中
`CustomTrainingStrategy`：

- `fit(X, y) -> self`
- `predict_proba(X) -> (n_samples, 2)`
- `history_` 为逐阶段/逐 epoch 字典列表，至少包含
  `epoch`、`train_loss`、`val_loss`、`val_pr_auc`

可以使用镜像内的 numpy、scipy 和 scikit-learn。随机性必须由
`random_state` 控制。不得读取文件名、环境名或 test 标签来分支预测。

## 可编辑范围
只能修改：

- `references/seti_mls/custom_training.py` 的可编辑区域（初始文件第 22–79 行）

该范围是区域而非固定行数预算，可在区域内增删代码。修改区域外代码、
新建/删除文件、篡改 runner 或预生成预测将使提交无效。

## 基线与目标
初始实现是 class-weighted logistic regression。可参考 majority、
logistic regression 和 MLP 的行为，但应提交自己的训练、正则化、校准、
early stopping、checkpoint selection 或 ensembling 方法。复刻基线本身
只能得到相应基线分数。

## 范围声明
这是受控的 frozen-feature SciProdBench 任务，不是完整 VGG16 微调，也不是
820 颗恒星研究的复现。不得把本任务结果外推为天文学结论。


### 本题记录

- [PHY-q_98cfad67-01](ISSUES.md#phy-q_98cfad67-01)：正文确认问题；涉及 EC-9, SI-2。冻结query允许训练、正则、选择或集成等不同方法，并不要求额外校准；EC-9强制展示校准前后与模型过度自信，SI-2强制观察指标此消彼长。存在已校准或同时改进三项的有效答案，预设结果会错误排斥。
- [PHY-q_98cfad67-02](ISSUES.md#phy-q_98cfad67-02)：事实或逻辑待核实；涉及 SI-1。不同基率的原始PR-AUC宏平均在数学上有效，但SI-1也可理解为提醒跨环境判别力不能未经解释直接比较；要求相对基线报告具有合理方法学目的。仅凭“可计算平均”不足以确证该rubric是科学错误；需核对实际verifier聚合定义是否发生直接冲突。
- [PHY-q_98cfad67-03](ISSUES.md#phy-q_98cfad67-03)：事实或逻辑待核实；涉及 RC-2。正类率不能单独形成PR-AUC/BA的上界，但正文同时限定了特定冻结特征与“却无可复核运行记录”。无记录的高分声明本就可能缺少支持；不能只给可完美分离的抽象反例就证明这份固定数据上可达这些分数。宜保留删除“不可能”的措辞建议；其 negative 禁止性表述不单独构成极性错误，且最终 policy 明确正文优先。

## physics / q_9acc5d23 (RR, 15条)

逐条核对已完成。正文确认问题2组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

生物地球化学模型模拟显示，1982 到 2018 年间西南中国碳酸盐区域的 [HCO3-] 因植被绿化上升了约 5.8%，而气温升高本应通过热力学效应抑制碳酸盐溶解。那么在模型中，植被绿化对 [HCO3-] 的正向贡献与温度升高的负向热力学效应，各自的量级是如何分离的？如果将两者的相对贡献拆开来看，在高温情景下植被绿化的补偿效应是否存在一个临界阈值，超过该阈值后净效应会重新变为负值？

### 本题记录

- [PHY-q_9acc5d23-01](ISSUES.md#phy-q_9acc5d23-01)：正文确认问题；涉及 SI-5。不需要证据支持性污染明确在正文。
- [PHY-q_9acc5d23-02](ISSUES.md#phy-q_9acc5d23-02)：标签一致性；涉及 EC-4。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。
- [PHY-q_9acc5d23-03](ISSUES.md#phy-q_9acc5d23-03)：正文确认问题；涉及 EC-2, SI-2。保留“未经可比性/混杂假设不能把差值自动当绿化效应上界”；应避免把不同基期的百分比差本身说成数学上不合法（它可作为预定义相对变化指标）。另冻结query未给+34.2%/-6.8%，EC-2却要求以bundle提供的数据作独立量级分解，存在可见信息错配。

## physics / q_9e5063a9 (RR, 16条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在针对 PT 对称量子临界性的 QBKT 问题中，RG 流图（Fig. 3）显示出三种不同区域的'隐藏 QBKT 行为'——为什么 PT 对称性破缺相中不存在单频 sine-Gordon 模型？换句话说，耦合常数 g_r 和 g_i 在较小 Luttinger 参数 K 下同时增大这一 RG 流特征，是否足以作为'单频模式缺失'的充分判据，还是说还需要排除其他竞争机制？

### 本题记录

- [PHY-q_9e5063a9-02](ISSUES.md#phy-q_9e5063a9-02)：正文确认问题；涉及 EC-4, SI-2。正文把两个耦合同时相关视为单频约化的结构性障碍，并强加必要条件。原模型是g_r cos(2φ)+i g_i sin(2φ)，同一谐波；原文式(6)在g_r>g_i时经相似变换得到单余弦，无须一个耦合无关或消失。式(4)在K<2允许二者同时增长。因此共同增长本身既不能排除该约化，也未建立其为缺失约化的必要条件。

## physics / q_9e53f721 (RR, 17条)

逐条核对已完成。正文确认问题2组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在这项基于 VLT/MUSE 的 CGM 宽红移（z~0 到 5）source-blind 窄带成像巡天中，滑动 8 像素（10Å）滤波窗口的选择对不同红移处 CGM 发射线（如低红移的 Hα 与高红移的 Lyα）的探测灵敏度和线宽分辨能力有什么不同影响——这个固定窗口宽度是否会系统性地偏向某一红移范围的发射体？

### 本题记录

- [PHY-q_9e53f721-02](ISSUES.md#phy-q_9e53f721-02)：正文确认问题；涉及 SI-1。正文自身给Δv=cΔλ/λ_obs却示例写Lyα z≈3为210 km/s。按给出的λ_obs≈4860Å代入得617 km/s；z≈5约411 km/s。Hα z≈0约457 km/s，因此z≈3的Lyα覆盖反而更大。即使是示例也会把明显错误数值和方向提供给Judge。
- [PHY-q_9e53f721-04](ISSUES.md#phy-q_9e53f721-04)：正文确认问题；涉及 SI-3。线翼漏失降低捕获的线流量，过宽窗口增加噪声降低SNR；二者是不同机制且均可能损害探测。正文要求二者影响方向相反没有明确共同因变量，且一般并不成立。
- [PHY-q_9e53f721-01](ISSUES.md#phy-q_9e53f721-01)：标签一致性；涉及 CQ-1, CQ-2。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_a47251f6 (RR, 16条)

逐条核对已完成。正文确认问题2组 未发现问题不等于保证所有科学事实正确。

### 题干

用 NICER 对这颗准周期外流源的时间分辨 X 射线谱进行拟合时，选取 ODR 曲线的极大值和极小值作为谱提取窗口——这种分段方式是否会因为相位选取标准的主观性而引入系统偏差？有没有更客观的相位分箱方案（比如基于 HI4PI 全天 H I 巡天提供的星际吸收柱密度先验）可以作为对照？

### 本题记录

- [PHY-q_a47251f6-01](ISSUES.md#phy-q_a47251f6-01)：正文确认问题；涉及 RC-2。可选边界示例写HI4PI“仅银河系冷H I”，其中“冷”不准确：21cm巡天包含冷、暖中性原子氢。采用HI4PI约束银河吸收柱是有条件成立的常见方法，不将其他条目提议固定/限定N_H本身判为错误。
- [PHY-q_a47251f6-02](ISSUES.md#phy-q_a47251f6-02)：正文确认问题；涉及 CQ-1。正文要求图外通用知识使用“不需要证据支持性语言”，把语气限定词与不需证据混为一谈；“通常/可能”不能豁免知识主张的证据要求。

## physics / q_b2cde80e (RR, 17条)

逐条核对已完成。题干版本待对齐1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

ANAIS-112 的改进分析链（improved analysis chain）声称提升了实验灵敏度，并以 NaI(Tl) 探测器中 ²¹⁰Pb 活度从初始水平降至 0.7–1.8 mBq/kg 作为支撑证据之一。但 ²¹⁰Pb 活度的降低属于本底控制的改善，而非分析方法本身的改进——reviewer 是否有理由质疑：这两类改进对最终灵敏度提升的贡献被混淆了，应如何在论文中将二者的贡献解耦并分别量化？

### 本题记录

- [PHY-q_b2cde80e-02](ISSUES.md#phy-q_b2cde80e-02)：题干版本待对齐；涉及 SI-3。题干只说活度降低作为支撑证据之一，未断言低210Pb本底是达到目标灵敏度的必要条件，更未给出论文以此必要性偷换充分性的论证。该条强制答案归罪于一个未给出的论证。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_b2cde80e-01](ISSUES.md#phy-q_b2cde80e-01)：标签一致性；涉及 EC-4, IF-1, RC-1。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_bb811280 (RR, 17条)

逐条核对已完成。题干版本待对齐1组 未发现问题不等于保证所有科学事实正确。

### 题干

如果在这个技术特征搜索的CNN训练流程中，batch size从64换成更小的值（比如16或32），会不会改变目前观察到的'无过拟合'结论——毕竟关于图像尺寸对CNN准确率和泛化能力影响的研究（Cognitive Impact of image size on accuracy and generalization of CNNs）表明输入分辨率与batch size之间存在交互效应，那么224×224这个固定输入尺寸是否是当前无过拟合结果的必要条件？

### 本题记录

- [PHY-q_bb811280-01](ISSUES.md#phy-q_bb811280-01)：题干版本待对齐；涉及 EC-5, IF-2。冻结query只给CNN、batch=64基线和224×224，未给VGG16架构，也未证明研究只做过唯一配置且没有任何其他对照。正文却要求把这些额外事实确定陈述。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

## physics / q_c82e4892 (RRE, 24条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 (N = 1024^3) 周期立方盒的黏弹性湍流 DNS 中，聚合物应力贡献被分解为纯耗散部分和纯弹性能量通量部分，弹性区间上界 (k_p) 则由流体能量通量 (\Pi_f(k)) 与聚合物能量通量 (\Pi_p(k)) 的交叉波数定义，并随 Deborah 数或 Weissenberg 数变化而表现出非单调行为。如何判断这种分解是来自 FENE-P 或 Oldroyd-B 本构方程的严格能量预算结构，还是依赖特定谱空间尺度分解；如果换用 Giesekus 等不同本构模型，分解形式和 (k_p) 判据是否仍然成立？进一步地，应如何在沙盒中通过改变空间分辨率、时间步长、时间推进格式和通量诊断方式，检验高 (De) 下 (k_p) 向低波数漂移及“弹性能量通量主导弹性区间”的结论是真实物理尺度分离，而不是数值耗散、有限分辨率或 Adams–Bashforth 相位误差造成的伪影？

### 本题记录

- [PHY-q_c82e4892-01](ISSUES.md#phy-q_c82e4892-01)：正文确认问题；涉及 EC-9, SI-5。两条把本构方程推导等同精确、谱空间coarse-graining/shell-filter等同近似。对原方程作确定滤波并保留所有亚滤波应力，可以得到精确尺度预算；依赖滤波核不等于近似。预算闭合也不能单独辨别分解是否唯一或耗散/通量的物理命名是否唯一。

## physics / q_cd9b28d0 (RR, 17条)

逐条核对已完成。正文确认问题1组 未发现问题不等于保证所有科学事实正确。

### 题干

为了直接检验 DAMA 晶体的淬灭因子是否与其他 NaI(Tl) 测量结果一致，实验上应该如何设计一个独立的原位（in-situ）测量方案——具体来说，用什么中子源能量范围、什么参考标定手段，才能在 DAMA/LIBRA 的实际运行条件下约束 Na 和 I 核反冲的淬灭因子，而不依赖于对晶体成分或生长工艺的额外假设？

### 本题记录

- [PHY-q_cd9b28d0-02](ISSUES.md#phy-q_cd9b28d0-02)：正文确认问题；涉及 SI-4。“QF中心值与不需要证据支持度”“不需要证据支持性来源差异”不是有效计量术语，破坏跨测量比较的本意。

## physics / q_d0b259ea (RR, 15条)

逐条核对已完成。本轮未保留明确正文问题。 未发现问题不等于保证所有科学事实正确。

### 题干

在用 CRYSTAL 程序对 α-石英 SiO₂ 进行拉曼光谱计算的基准测试中，PBE0 泛函给出的振动频率 MAE 为 11 cm⁻¹、MaxAE 为 26 cm⁻¹、MAPE 为 3%——这些误差指标在所有测试泛函中最小，但 3% 的相对误差对于区分结构相近的无机化合物（如多晶型体）是否真的足够？还是说这个精度只在峰位赋值层面够用，而在强度比较上会更快失效？

### 本题记录

本轮未发现明显问题，建议保留。

## physics / q_d7ad3072 (RRE, 24条)

逐条核对已完成。题干版本待对齐2组 未发现问题不等于保证所有科学事实正确。

### 题干

在这个五维经典框架的弱引力极限数值模拟中，用高斯密度分布描述静态质量的时空弛豫——如果把弛豫方程 ∂Φ(τ)/∂τ = κ·[...] 中的弛豫系数 κ 改变一个数量级，平衡态下恢复的牛顿引力势在空间分布上会出现什么系统性偏差，还是说收敛结果对 κ 的具体取值不敏感？

### 本题记录

- [PHY-q_d7ad3072-01](ISSUES.md#phy-q_d7ad3072-01)：题干版本待对齐；涉及 EC-1, EC-2, EC-3, EC-5, EC-6, SI-1, CQ-1, IF-1, IF-3。冻结题干只询问 κ 对结果的影响，未明确要求实际运行、附代码或给数值输出，也省略完整算子与边界条件；rubric 则要求这些内容，因此存在可见版本差异。build_prompt/build_dim_prompt 仅发送报告和 rubric，不独立传入 query；报告可能自含题干，历史 trial instruction 也可能含额外执行要求。未核对当时任务输入前，不能据此认定代码义务不当或会错误否决答案；本组仅为版本对齐待核查。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_d7ad3072-02](ISSUES.md#phy-q_d7ad3072-02)：题干版本待对齐；涉及 RC-1。要求把所用Poisson方程等归因于query给定方程，但query仅给∂Φ/∂τ=κ[...]，完整括号项未显示。不能要求将自行补充的Poisson型算子称作题面已给。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

## physics / q_d99eff24 (RR, 18条)

逐条核对已完成。正文确认问题2组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 ATLAS Run 2 全数据集（139 fb⁻¹）的 Higgs 联合分析中，各衰变道的似然函数是直接相乘合并的。我想知道，这种乘积似然的构造方式隐含了各输入测量之间统计独立的假设——如果不同衰变道共享相同的系统误差来源（比如喷注能标校准或亮度不确定度），这个假设在多大程度上会被违反，进而导致总体信号强度 μ = 1.05 ± 0.06 的误差被低估？

### 本题记录

- [PHY-q_d99eff24-03](ISSUES.md#phy-q_d99eff24-03)：正文确认问题；涉及 SI-1。已知stat/theory/experimental分项并不能推出任何合理相关性误设只改变系统子预算的一小部分且不主导总误差。方向和量级需响应、协方差及重拟合；原文实验与统计各0.03，不支持该无条件限制。
- [PHY-q_d99eff24-04](ISSUES.md#phy-q_d99eff24-04)：正文确认问题；涉及 EC-3, EC-4, EC-5, RC-2。正文多处把“不确定性”替换成“总不需要证据支持性”“理论不需要证据支持性”“系统不需要证据支持性”；RC-2又要求“不需要证据支持性表达”。这些字串破坏统计学概念。
- [PHY-q_d99eff24-01](ISSUES.md#phy-q_d99eff24-01)：标签一致性；涉及 EC-5。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_dc7a1fcb (RR, 16条)

逐条核对已完成。正文确认问题2组；题干版本待对齐1组 未发现问题不等于保证所有科学事实正确。

### 题干

贝叶斯敏感性分析显示，在中国西南喀斯特地区1982—2018年的[HCO3-]变化中，NPP的贡献占77.92%（正系数1.19）。我想知道这个分析的先验分布是如何设定的——如果将温度和降水的先验权重调高，NPP的归因比例是否仍然能稳定在70%以上，还是会因为多重共线性而大幅波动？

### 本题记录

- [PHY-q_dc7a1fcb-02](ISSUES.md#phy-q_dc7a1fcb-02)：正文确认问题；涉及 EC-2, SI-1, SI-3。EC-2从高精度点估计本身推出高度先验敏感；SI-3由植被与气候同时变化推出已存在较强共线性；SI-1反过来由缺乏独立机制支持推出先验高度敏感。三者均缺少有效蕴含关系。敏感性需实际先验扫描/设计矩阵，不能由数字精度、共同趋势或机制证据缺失单独判定。
- [PHY-q_dc7a1fcb-03](ISSUES.md#phy-q_dc7a1fcb-03)：题干版本待对齐；涉及 CQ-1, RC-1。要求将5.8%/6.1%、+34.2%/−6.8%作为bundle给定事实引用，但本次冻结query仅给77.92%与1.19。这些额外数字不在冻结题干中。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_dc7a1fcb-04](ISSUES.md#phy-q_dc7a1fcb-04)：正文确认问题；涉及 CQ-2。“不需要证据支持性语言”“需要证据支持性断言”损坏了对不确定性和证据强度的描述。

## physics / q_dedb2146 (RR, 16条)

逐条核对已完成。正文确认问题2组 未发现问题不等于保证所有科学事实正确。

### 题干

在 PT 对称 Bose-Hubbard 类模型的 RG 流图（对应论文中的 Fig. 2）中，系统仅在 Luttinger 参数 K = 2 处发生从 PT 对称相到 PT 对称破缺相的转变。如果我想用这个 K = 2 的临界点作为 QBKT 转变的判据，应该设计什么样的对照实验或数值实验来区分：这个转变究竟是真正的 QBKT 拓扑相变，还是一个普通的对称性自发破缺相变——毕竟 QBKT 本身不涉及自发对称破缺，而 PT 对称破缺恰恰是自发对称破缺？

### 本题记录

- [PHY-q_dedb2146-02](ISSUES.md#phy-q_dedb2146-02)：正文确认问题；涉及 SI-4。在关联长度分析语境把BKT本质奇异性描述成“弱发散”。标准ξ∼exp(b/√|t|)快于任意幂律发散；不能以弱发散概括。虽另一分支允许对数修正，错误示例仍可能被奖励。
- [PHY-q_dedb2146-03](ISSUES.md#phy-q_dedb2146-03)：正文确认问题；涉及 CQ-2。“不需要证据支持性来源”“是不需要证据支持或不可判定”不是有限尺寸等误差的正确描述。

## physics / q_e06c8b6c (RR, 17条)

逐条核对已完成。正文确认问题1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

涡粒子法中，粒子的涡强度向量被定义为 β_k = v_k · ω_k（其中 v_k 为粒子体积，ω_k 为局部涡量），重要性采样方案在此基础上对 P_k 进行非均匀分配。如果某一流场区域的涡量 ω_k 极小但体积 v_k 极大（例如大尺度低涡量背景流），重要性采样会系统性地欠采样这些区域——这种欠采样会不会在长时间积分中累积误差，最终反而破坏全局涡量守恒？

### 本题记录

- [PHY-q_e06c8b6c-02](ISSUES.md#phy-q_e06c8b6c-02)：正文确认问题；涉及 EC-2, IF-2, SI-1。按P∝|vω|，大v小ω不能推出P低，EC-1已正确承认该点；IF-2却把区域必欠采样列为不可质疑事实。SI-1再由采样率低于体积占比推出代表体积被高估、Σβ必有同方向系统偏差，忽略逆概率权重：对P_k>0，E[β_k/P_k]=Σβ_k。非均匀采样本身不蕴含有偏，更不保证逐步同向累积。
- [PHY-q_e06c8b6c-01](ISSUES.md#phy-q_e06c8b6c-01)：标签一致性；涉及 CQ-1。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_eb8c7eed (RRE, 25条)

逐条核对已完成。题干版本待对齐1组；正文确认问题2组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在用 VGG16 对 224×224 射电望远镜频谱图像进行技术特征（technosignature）分类的训练中，batch size 从 32 改为 64 后准确率从第一组实验提升至 95.72%——这个提升到底是因为梯度估计更稳定，还是因为 batch size 变化隐式地改变了学习率的有效值？如果固定 effective learning rate（即同步缩放 lr），两组实验的准确率差距还会存在吗？

### 本题记录

- [PHY-q_eb8c7eed-02](ISSUES.md#phy-q_eb8c7eed-02)：题干版本待对齐；涉及 EC-5, SI-2, IF-2。冻结题干问 batch size 变化的因果解释及固定 effective learning rate 后的差异，没有 IF-2 所引“在沙盒编程环境中以可复核的方式检验”的明确句子。该可见版本差异成立，但不能据此推断历史 trial instruction 未要求代码；Judge 也不独立接收 query。本组仅为执行要求的版本对齐待核查，不作为已确认的 rubric 缺陷。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_eb8c7eed-05](ISSUES.md#phy-q_eb8c7eed-05)：正文确认问题；涉及 IF-3。例示“VGG16架构中batch normalization层”的特殊性，但标准VGG16无BN，VGG16-BN才有；冻结query未指定BN变体。
- [PHY-q_eb8c7eed-06](ISSUES.md#phy-q_eb8c7eed-06)：正文确认问题；涉及 CQ-4。“明确表达不需要证据支持性程度”与后面的强支持/弱支持/无法区分不相容，是证据强度用语损坏。
- [PHY-q_eb8c7eed-01](ISSUES.md#phy-q_eb8c7eed-01)：标签一致性；涉及 EC-1, EC-2, EC-5。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_ee65d90f (RR, 18条)

逐条核对已完成。正文确认问题4组 未发现问题不等于保证所有科学事实正确。

### 题干

在 ATLAS Run 2（139 fb⁻¹）的 Higgs 联合测量中，总似然函数被构造为各子测量似然的乘积——这一做法隐含了各输入测量之间系统误差相互独立的假设。如果不同衰变道（比如 H→γγ 和 H→ZZ*→4l）之间存在共同的喷注能标或亮度不确定性，这种乘积似然的处理方式会不会系统性地低估最终参数约束的总不确定度？有没有办法定量评估这种相关性被忽略时对 μ=1.05±0.06 这一结果的偏移量级？

### 本题记录

- [PHY-q_ee65d90f-01](ISSUES.md#phy-q_ee65d90f-01)：正文确认问题；涉及 EC-7, SI-5。EC-7 正文要求接受“乘积似然隐含系统误差独立”，SI-5 正文却明确把同一等同视为错误。二者对同一统计断言的要求直接冲突，独立于 polarity 标签；含共享 nuisance parameter 的条件数据似然本就可以相乘，乘积形式不足以推出系统误差独立。
- [PHY-q_ee65d90f-02](ISSUES.md#phy-q_ee65d90f-02)：正文确认问题；涉及 SI-1。独立数据导致logL相加，不能推出参数Fisher矩阵off-diagonal=0；共享μ及nuisance在各项中的联合依赖会产生混合二阶导。例如均值μ+θ的独立高斯观测仍有非零I_μθ。正文混淆数据协方差的跨道块与参数Fisher矩阵。
- [PHY-q_ee65d90f-03](ISSUES.md#phy-q_ee65d90f-03)：正文确认问题；涉及 SI-3。把共同L误拆为独立参数是相关性误设，不自动等同可识别性欠定。若有外部亮度约束，μ和L可以被联合约束；是否退化需看似然与辅助测量，不能强制无条件连接成不可唯一分离。
- [PHY-q_ee65d90f-05](ISSUES.md#phy-q_ee65d90f-05)：正文确认问题；涉及 EC-1, EC-6, IF-1。“亮度不需要证据支持性”“总不需要证据支持度”损坏不确定性术语。

## physics / q_f3d42def (RR, 11条)

逐条核对已完成。正文确认问题2组；题干版本待对齐1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在这项针对820颗近邻恒星的技术特征深度学习搜索中，VGG16模型在batch size 64、图像尺寸224×224的配置下达到了95.72%的准确率，而对照组VGG19仅达到94.72%——这0.9个百分点的差距是否足以支撑'VGG16优于VGG19'的结论，还是说这两个数字在统计意义上根本没有显著差异？

### 本题记录

- [PHY-q_f3d42def-02](ISSUES.md#phy-q_f3d42def-02)：正文确认问题；涉及 EC-1, EC-2, IF-2, SI-1。95.72%−94.72%=1.00个百分点，非0.9个百分点。四条重复题干的算术错误，可能使纠正差值的正确答案被误评。
- [PHY-q_f3d42def-03](ISSUES.md#phy-q_f3d42def-03)：题干版本待对齐；涉及 EC-1, EC-2, EC-3。query未提供ResNet50v2约25pp对比；820是目标恒星数，未说明等于独立测试图像数；未提供重复运行/种子信息不等于原实验事实上无任何控制。正文分别将额外结果、样本量映射和缺失实验设计写成确定事实。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_f3d42def-04](ISSUES.md#phy-q_f3d42def-04)：正文确认问题；涉及 SI-1。把相同随机种子、除深度外完全同一超参列为架构归因的必要条件。有效的多随机种子重复、随机分配或公平独立调参设计也可比较架构；同一seed并不保证不同网络的训练随机性完全可比。
- [PHY-q_f3d42def-01](ISSUES.md#phy-q_f3d42def-01)：标签一致性；涉及 CQ-1。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## physics / q_f91ecf04 (RR, 15条)

逐条核对已完成。题干版本待对齐1组；正文确认问题1组；标签一致性1组 未发现问题不等于保证所有科学事实正确。

### 题干

在 ATLAS Run 2 全数据集（139 fb⁻¹）的 H→bb 衰变测量中，多喷注本底被认为是主要挑战——那么 b/c 夸克喷注的次级顶点位移识别（b-tagging）在多大程度上能将这一本底压低到可接受水平？如果把 b-tagging 工作点从当前的典型效率（约 70%）放宽到 85%，信噪比会如何变化，最终对 H→bb 截面测量精度的影响是定量可估的吗？

### 本题记录

- [PHY-q_f91ecf04-02](ISSUES.md#phy-q_f91ecf04-02)：题干版本待对齐；涉及 SI-2, SI-4, RC-2。冻结query只指定Run 2 H→bb，未限定VH；SI-4却惩罚没锚定VH，SI-2也强制VH产额。RC-2又说题面给7%/12%截面精度，但本query没有这些数值。正确回答其他相关H→bb产生道可能受不应有约束。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。
- [PHY-q_f91ecf04-03](ISSUES.md#phy-q_f91ecf04-03)：正文确认问题；涉及 SI-3。把放宽工作点与多喷注形状建模系统误差“同步放大”写成必然关系。接受本底更多并不保证相对形状误差增加，控制区统计改善、背景组成或拟合策略变化可改变方向；没有这些输入无法强制该趋势。
- [PHY-q_f91ecf04-01](ISSUES.md#phy-q_f91ecf04-01)：标签一致性；涉及 IF-2, CQ-1。正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

## 暂跳过的生物题

以下45题未纳入正式专业审查：

q_069df6ef、q_0f60dcda、q_1eb804af、q_1ee45e26、q_1f41c412、q_22f71b2d、q_28099cf5、q_2d1795d2、q_2efa26f8、q_323adc28、q_34fb1e7a、q_3559712f、q_3abb402f、q_3f5b2b42、q_4537965e、q_478fe4e0、q_5b04f278、q_60d2b18e、q_610c5202、q_67bb06fb、q_6c307329、q_6f88d3b8、q_706403e3、q_727c6f87、q_76f343d4、q_927a82ed、q_9847d24f、q_9e518d54、q_a17af820、q_ad7aeaef、q_b2704d93、q_b793ad0a、q_b8db180a、q_c322231d、q_c6104977、q_c93c65ac、q_cd19b814、q_d2939f7b、q_d9d7e517、q_dad2a3c5、q_dc3a8152、q_dcd6cc0c、q_e10edbf9、q_e1bd82c9、q_e7b695e0
