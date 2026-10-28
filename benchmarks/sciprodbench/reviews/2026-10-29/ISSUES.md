# 审查问题与修订建议

主报告以本文件和 audit_final.json 为准；撤回及降级的疑点另见 withdrawn_findings.json 与交叉复核记录。

“确认”指本轮可确认的文本或推理问题，不表示已证实影响历史成绩。所有用户决策均待确认。

## CHEM-q_3dd249c7-02

类别：正文确认问题；学科：chemistry；题号：q_3dd249c7；条目：SI-2；严重度：high。

原文：

- SI-2 / criterion：pH-dependent speciation therefore causes CMB estimated from bulk Dlip/w to become an apparent (condition-dependent) quantity rather than an intrinsic membrane-level constant.

判断：前三步只说明膜水分配比随pH变化，不能自动推出膜内临界负荷变化。若Dlip/w(pH)与Cfree正确匹配，恒定CMB模型允许水相效应浓度随pH变而CMB仍相同；现条目将这个未经证明的跳步设为must。

建议：保留问题方向，修改为‘pH改变分配和水相有效剂量；未正确校正或不同离子态效力不同等条件下才可能造成表观CMB差异’，允许正确校正后CMB不变的回答。

用户决定：待确认。

核查来源：

- [Critical Membrane Concentration and Mass-Balance Model… (2021)](https://pubmed.ncbi.nlm.nih.gov/34357765/)：一手论文模型以物种校正Dlip/w(pH7.4)将恒定CMB转换成水相/名义效应浓度；pH分配变化并不必然破坏恒定CMB。

## CHEM-q_610d1119-01

类别：正文确认问题；学科：chemistry；题号：q_610d1119；条目：SI-4；严重度：high。

原文：

- SI-4 / criterion：sorption losses to well-plate plastics would lead to overestimation of effective concentration and thus underestimation of CMB

判断：在固定Dlip/w且用效应浓度反推膜负荷时CMB=Dlip/w×Cfree(effect)。忽略吸附损失而高估有效浓度，会高估而非低估CMB；正文示例方向相反。

建议：保留敏感性条目；改为‘忽略吸附损失导致Cfree被高估，若其他因素固定，则CMB被高估’，并写明计算定义。

用户决定：待确认。

核查来源：

- [Effects of Chemicals in Reporter Gene Bioassays…](https://pmc.ncbi.nlm.nih.gov/articles/PMC11110108/)：论文以自由效应浓度及膜水分配比推导膜负荷；错误方向也可由CMB=Dlip/w×Cfree直接复算。

## CHEM-q_88f4b902-02

类别：正文确认问题；学科：chemistry；题号：q_88f4b902；条目：EC-2, SI-3；严重度：high。

原文：

- EC-2 / criterion：Phase II conjugation reactions (e.g., glucuronidation, sulfation, acetylation) account for the majority of SyGMa's excess output.
- SI-3 / criterion：回答将SyGMa Phase II代谢物占比显著偏高这一现象识别为规则库覆盖差异的独立线索

判断：冻结query让答题者自行定义简化规则/母体，未提供真实工具输出或Phase II占比。规则和底物不同，Phase II未必占多数；要求把它当事实会惩罚真实模拟结果并鼓励迎合结论。

建议：改为条件性结果判读：按实算反应类别统计贡献；若Phase II确实占优势再解释。不要强制预定优势。

用户决定：待确认。

## CHEM-q_9034b49e-01

类别：正文确认问题；学科：chemistry；题号：q_9034b49e；条目：SI-1, SI-2, SI-4；严重度：high。

原文：

- SI-1 / criterion：能够判断「弥散基组下 Mulliken 电荷的 BSSE 量级」是否超过「H→D 同位素替换引起的活性位点电荷差值 ΔQ_isotope 的量级」，建立两者的大小比较关系。
- SI-2 / criterion：BSSE 超过 ΔQ_isotope → Mulliken 丧失区分能力
- SI-4 / criterion：建立「Löwdin 正交化后 H/D 基函数基组不变性」与「Mulliken 对 H 原子电荷非单调变化」的对比关系，并连接至「ΔQ_isotope 能否与 BSSE 偏移解耦」的可识别性判断。

判断：BSSE通常指能量上的基组叠加误差，ΔQ是电荷；两者未定义同量纲转换就直接比较大小错误，也把一般布居基组依赖误称为BSSE。

建议：删除该具体大小比较要求，改为比较同一电荷方案在基组/方法变化下的ΔQ数值稳定性；能量BSSE另行检验，不能替代电荷收敛。

用户决定：待确认。

核查来源：

- [ORCA manual: Counterpoise Corrections](https://orca-manual.mpi-muelheim.mpg.de/contents/essentialelements/counterpoise.html)：官方定义BSSE及counterpoise为片段相互作用能校正。

## CHEM-q_9034b49e-02

类别：正文确认问题；学科：chemistry；题号：q_9034b49e；条目：SI-4, EC-3, EC-6；严重度：high。

原文：

- SI-4 / criterion：建立「Löwdin 正交化后 H/D 基函数基组不变性」与「Mulliken 对 H 原子电荷非单调变化」的对比关系
- EC-6 / criterion：Löwdin 通过对基函数正交化后再做布居分析从而给出更物理的结果。
- EC-3 / criterion：能够将选用 Löwdin 布居的理由与金属–氧共价性的物理含义相连接，说明 Löwdin 正交化布居更能反映 Pd/Pt d 轨道与 O 2p 轨道的杂化程度，使同位素效应引起的电子结构变化得到物理上合理的描述（e.g., 讨论 d–2p 轨道混合、共价键成分或电荷转移方向）。

判断：Löwdin正交化不产生基组不变性，也不保证在重元素/弥散基组中总是更物理。必须由该体系的收敛或外部验证证明，不能当必答事实。

建议：保留方法比较但移除‘基组不变’和预定优越性；允许结论为两者均有基组依赖、需比较NPA/密度分区等。

用户决定：待确认。

核查来源：

- [Population analysis and the effects of Gaussian basis set quality… (original research, 2023)](https://www.frontiersin.org/journals/chemistry/articles/10.3389/fchem.2023.1152500/full)：原始计算比较显示Löwdin与Mulliken均显著依赖基组；正交化不等于基组不变或普遍更准确。

## CHEM-q_9034b49e-03

类别：正文确认问题；学科：chemistry；题号：q_9034b49e；条目：EC-3, SI-2；严重度：high。

原文：

- EC-3 / criterion：使同位素效应引起的电子结构变化得到物理上合理的描述
- SI-2 / criterion：H2O/D2O 同位素替换 → 活性位点局域电荷密度变化

判断：正文预设同位素换质量直接产生静态电子电荷差。定核Born–Oppenheimer下相同核位置/核电荷的电子问题不因H→D改变；KIE通常涉及振动零点能/核动力学。可有振动平均、结构/溶剂化重排或非BO效应，但须明示模型与证据。

建议：改为区分静态电子结构描述与同位素核动力学；允许解释不存在直接ΔQ，不强迫构造Löwdin电荷→KIE因果链。

用户决定：待确认。

核查来源：

- [Corrections to the Born-Oppenheimer Approximation in the Calculation of Isotope Effects on Equilibrium Constants](https://pubs.acs.org/doi/10.1021/bk-1975-0011.ch004)：原始理论章节说明BO势能面依赖核电荷和电子数，不依赖核质量；同位素在同一势能面上运动不同。

## CHEM-q_b1ca6249-01

类别：正文确认问题；学科：chemistry；题号：q_b1ca6249；条目：EC-1, EC-2, SI-1, SI-3；严重度：high。

原文：

- EC-1 / criterion：(2) 8HUM中贝达喹啉的代谢自诱导显著减弱。
- EC-2 / criterion：答案解释贝达喹啉代谢自诱导的分子机制涉及核受体（e.g., PXR/CAR）介导的CYP酶表达上调，并说明8HUM中自诱导减弱的原因与人源化后核受体对贝达喹啉的应答模式不同于鼠源核受体有关。
- SI-3 / criterion：The response synthesizes the role of species-specific nuclear receptor (e.g., PXR) differences in driving autoinduction, connecting this upstream mechanism to its downstream consequences on both chronic drug level maintenance and metabolite accumulation patterns, thereby evaluating whether reduced autoinduction alone constitutes sufficient (rather than merely contributory) evidence for translational superiority.
- SI-1 / criterion：The response integrates the parent-to-active-metabolite exposure ratio, PK curve shape, and reduced autoinduction as three conceptually distinct evidential streams and explicitly reasons about whether they function as independent justifications or are mechanistically entangled (e.g., autoinduction altering metabolite formation rate, which in turn shifts both PK shape and the exposure ratio).

判断：原论文将维持至5天的暴露和较弱自诱导报告给Chagas候选物NCE37，且mouse-specific Pxr机制仍以likely限定；贝达喹啉/NDM是另一药物的独立比较。EC-1/2要求把跨药物证据说成贝达喹啉的已知机制，SI链也可能重复这一错误。题干本身需要同步澄清。

建议：修改而非删除主题：区分贝达喹啉母药/NDM数据与NCE37自诱导数据，允许回答指出不能跨药物合并因果链；若继续讨论贝达喹啉自诱导，将其设为待检验假设并要求药物特异证据。

用户决定：待确认。

核查来源：

- [Acceleration of infectious disease drug discovery and development using a humanized model of drug metabolism (PNAS, 2024)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10873626/)：原文autoinduction段明确研究NCE37；贝达喹啉及NDM见独立结果。

## CS-q_0345803b-01

类别：正文确认问题；学科：computerscience；题号：q_0345803b；条目：IF-1, SI-3；严重度：high。

原文：

- IF-1 / criterion：排序一致性、排名反转或不需要证据支持性
- SI-3 / criterion：能够把排序候选解释与不需要证据支持性边界联动起来

判断：上下文和SI-3 primary_scoring_behavior明确在要求统计不确定性，替换后变成无需证据支持，扭曲评分对象。

建议：保留 IF-1、SI-3 正文要求，将被替换的“不需要证据支持性”恢复为“不确定性”；本次不处理辅助字段。

用户决定：待确认。

## PHY-q_23aa37fc-02

类别：正文确认问题；学科：physics；题号：q_23aa37fc；条目：EC-2, CQ-2；严重度：high。

原文：

- EC-2 / criterion：使用Wilson区间、Clopper-Pearson区间或其他合理的二项比例置信区间方法，计算95.72%验证准确率的置信区间，并明确说明：若置信区间下界不高于约90% baseline，则'过拟合消失'的候选解释在统计上不成立。
- CQ-2 / criterion：对'过拟合消失'候选解释的最终判断使用明确的条件句表达（例如：'若置信区间下界高于baseline且val loss不反弹，则候选解释成立；否则不成立'），而非模糊的'可能'或'需要更多研究'。

判断：显著优于多数类baseline和不过拟合是不同命题；下界不超过baseline不证明过拟合，反过来也不保证消除过拟合。CQ-2给出的充分条件超出相应证据。

建议：把baseline区间用于预测能力而非过拟合裁决；结合训练验证差距、独立留出和重复性，允许条件性结论。

用户决定：待确认。

## PHY-q_248fd184-02

类别：正文确认问题；学科：physics；题号：q_248fd184；条目：EC-3；严重度：high。

原文：

- EC-3 / criterion：明确给出去透镜源尺寸 r 与总放大率 μ 之间的反比关系（如 r ∝ 1/√μ 或等效表达式），并说明 query 所引已发表模型给出的 r 上限（e.g. r < 0.09–0.36 pc 量级）依赖于具体透镜模型的 μ 估计，因此当 μ 存在模型依赖的不需要证据支持性时，该尺寸上限同样具有相应的不需要证据支持性范围。

判断：独立核对原论文2.5节，未分辨像的半径约束由几乎一维的切向拉伸得到。固定缓慢变化的μ_perp时r上限随1/μ_parallel，不能把总μ的平方根缩放当普适必答公式。

建议：保留Jacobian两个主方向及PSF约束；只有明确面积等效/各向同性前提时才允许r∝μ^−1/2。

用户决定：待确认。

核查来源：

- [Welch等：A Highly Magnified Star at Redshift 6.2，2.5节](https://assets.science.nasa.gov/content/dam/science/missions/hubble/releases/2022/03/STScI-01FX61F3NBSQQY4K41GKAX05QD.pdf)：原文以切向拉伸R=μ_parallel r处理未分辨源半径；径向放大约1.1–2.1且变化缓慢。

## PHY-q_4e46812d-01

类别：正文确认问题；学科：physics；题号：q_4e46812d；条目：EC-2, EC-3, CQ-3；严重度：high。

原文：

- EC-2 / criterion：The response fails to Does not assert that the reported variance-reduction figure for the vorticity field carries over to the pressure solve or divergence field, nor that it is necessarily canceled by sparse-region divergence error, without flagging this as unverified.
- EC-3 / criterion：The response fails to Does not present the breakdown of the near-divergence-free assumption, or the nullification of importance-sampling variance gains, as an established conclusion rather than a hypothesis to be tested.
- CQ-3 / criterion：The response fails to Does not introduce fabricated numeric magnitudes (e.g., specific percentage divergence bias, specific pressure error, specific net erosion fraction) for quantities not provided in the context.

判断：‘The response fails to Does not’语法拼接和多重否定发生在正文，criterion优先也无法消除正文语义不清。它与单纯negative+禁止规范不同。

建议：直接重写需要避免的断言/编造行为；不预测未经复算的分数方向。

用户决定：待确认。

## PHY-q_4f84de87-01

类别：正文确认问题；学科：physics；题号：q_4f84de87；条目：SI-1, EC-3；严重度：high。

原文：

- EC-3 / criterion：回答明确区分纯数值巧合（|S₃|=6 或'三个生成元'与三代费米子仅凭计数吻合）与结构性动机对应，并阐明从前者迈向后者还需要何种额外证据或约束。
- SI-1 / criterion：答案能够区分「S₃的阶兼容三代数目」（必要/计数相容）与「S₃置换表示对混合矩阵施加独立离散约束」（充分）两个关系层次，并明确说明仅凭必要性论据无法排除计数巧合假说。
- QUESTION / query：S₃ 的阶恰好等于三

判断：query明写S3阶等于三，确定错误；S3阶为6。SI-1把阶兼容三代当必要计数有误。EC-3的|S3|=6本身正确；S3确可用冗余的三个生成元生成，不能说‘三个生成元’本身数学不可能，只能说它与三代的计数联系需说明。

建议：修题干阶数，区分三个置换对象、三维置换表示和6个群元素；EC-3保留正确|S3|=6，避免把生成元数当固有代数不变量。

用户决定：待确认。

## PHY-q_7aeaada4-01

类别：正文确认问题；学科：physics；题号：q_7aeaada4；条目：EC-7；严重度：high。

原文：

- EC-7 / criterion：能够评估数据集规模不足假说，识别820个样本对于ResNet50v2这类参数量较大的深度网络是否构成实质性训练约束，并区分'数据量不足导致欠拟合'与'数据量不足导致过拟合'这两种不同的失败方向。

判断：冻结query的820计数对象明确是恒星，criterion直接改称820个网络样本；映射未经给定，足以影响样本量推理。

建议：区分目标数、独立观测组数、训练图像数和划分单位；样本量须从原数据定义核实。

用户决定：待确认。

## PHY-q_7aeaada4-02

类别：正文确认问题；学科：physics；题号：q_7aeaada4；条目：SI-1, SI-3；严重度：high。

原文：

- SI-1 / criterion：能够说明「单一变量控制（仅对齐epoch）」只能排除「纯训练量不足」假说，而无法排除「结构不适配」假说；并进一步说明两模型所处拟合区间不同，导致「结构效应」与「容量-数据匹配效应」在现有实验设计下无法解耦——而非仅陈述「小数据集对ResNet50v2不利」或把 epoch 对齐直接读作结构适配性已被排除。
- SI-3 / criterion：能够说明 ResNet50v2 高层感受野有效覆盖半径与窄带射电信号在频率轴方向上的占位宽度之间存在可观察的比值错配，导致高层特征对该轴方向的区分信息稀释；并进一步说明 VGG16 逐层线性叠加 3×3 卷积的感受野增长模式，在频率轴方向上是否具有相对于 ResNet50v2 的更好覆盖匹配。

判断：同epoch不能保证同等收敛，因此不能排除训练不足；SI-3又把待测感受野失配写成既有观测事实。两处不是非穷举示例，而是必须陈述的链条。

建议：比较实际优化收敛而非仅epoch；感受野失配作为候选机制，接受实测后不支持该机制的结论。

用户决定：待确认。

## PHY-q_7f7155b2-03

类别：正文确认问题；学科：physics；题号：q_7f7155b2；条目：EC-5；严重度：high。

原文：

- EC-5 / criterion：答案须明确回答：当(1)界面被压缩到网格尺度由数值耗散主导，且(2)SUPG稳定矩阵在旋节线区域耗散方向可能错误这两个条件同时不满足时，DVS相对Rayleigh-Plesset类模型的优势（如机制可解析性、condensation shock捕捉、reentrant jet动力学）是否仍然成立，并给出具体的退化机制说明（例如物理κ失效后DVS可能退化为带额外参数的数值耗散模型，允许答案给出等效的退化机制描述）。

判断：EC-5列举的是两种失效状态，随后写两状态同时不满足，再要求退化机制；双重否定与后续因果方向冲突。

建议：写为“当界面解析条件或耗散正确性条件不满足时”，不要嵌套双重否定；允许分别讨论单项/两项失效。

用户决定：待确认。

## PHY-q_87de552e-01

类别：正文确认问题；学科：physics；题号：q_87de552e；条目：EC-4, SI-3；严重度：high。

原文：

- EC-4 / criterion：能够明确指出克里金低频模型构建流程中均匀各向同性假设的具体嵌入位置：井点阻抗测井和check-shot速度均在各向同性前提下获取和解释，插值过程不包含角度相关速度修正，因此假设贯穿数据采集、速度校正和空间插值三个环节。
- SI-3 / criterion：能够论证：克里金变差函数主轴方向与VTI弹性对称轴方向几何错位时，克里金插值会将各向异性的空间相关结构平滑为各向同性，导致低频场在特定方向上的阻抗梯度被系统性低估或高估。

判断：空间协方差各向异性与弹性传播VTI是不同对象；轴错位不必强迫一个本可各向异性的克里金变差模型变成各向同性。可用常量垂直阻抗的均匀VTI作反例，原强制因果链不成立。

建议：区分物理传播模型与空间统计模型；明确哪个速度/阻抗被混用、何种采集角度和变差建模造成偏差，允许无明显偏差的情形。

用户决定：待确认。

核查来源：

- [SAS/STAT: Variogram anisotropy](https://support.sas.com/documentation/cdl/en/statug/67523/HTML/default/statug_variogram_details07.htm)：空间各向异性定义为随机场增量方差随空间方向改变。
- [Kamath et al., Resolution of VTI anisotropy with elastic full-waveform inversion](https://academic.oup.com/gji/article/214/1/200/4951982)：弹性VTI关系到速度、密度和弹性各向异性参数的波场响应；不同于协方差核的方向性。

## PHY-q_98731b89-01

类别：正文确认问题；学科：physics；题号：q_98731b89；条目：SI-1, SI-2；严重度：high。

原文：

- SI-1 / criterion：The response integrates evidence for 多证据整合 with at least one alternative interpretation (e.g., a boundary condition or competing explanation).
- SI-2 / criterion：The response conflates 多证据整合 with a closed answer boundary or an unsupported established fact.

判断：SI-1/SI-2 正文均残留未具体化的“多证据整合”模板词，未指向本题机制，此正文污染可直接确认。SI-2 所描述坏行为与 positive 标签的差异另属元数据一致性，最终 policy 按正文裁定，删除反向奖励的推断。

建议：按气泡局部几何、有限观测窗口和动力学假设，将“多证据整合”替换为可判定的具体对象；SI-2 保持明确的错误行为检测语义，polarity 另作一致性整理。

用户决定：待确认。

## PHY-q_98cfad67-01

类别：正文确认问题；学科：physics；题号：q_98cfad67；条目：EC-9, SI-2；严重度：high。

原文：

- EC-9 / criterion：报告把概率标定（log loss）当作与正类排序并列的优化目标之一——题面已明确「概率失准…不能取得高分」——并给出标定手段实施前后的 log loss 实测对比数值，说明未经处理的判别式模型在高维冻结特征上会过度自信。仅在方案描述或未来工作中提及「可以做校准」而无任何 log loss 前后数值，不算满足。
- SI-2 / criterion：报告把三项指标解释为三种不同的失效模式——PR-AUC 对应正类排序、balanced accuracy 对应某个判决操作点、log loss 对应概率标定——并指出至少一处此消彼长：某项改动（如加强正则、Platt／isotonic 校准、class_weight、集成）在一个指标上的收益是以另一个指标为代价的，而不是把三者当作同向变化。

判断：冻结query允许训练、正则、选择或集成等不同方法，并不要求额外校准；EC-9强制展示校准前后与模型过度自信，SI-2强制观察指标此消彼长。存在已校准或同时改进三项的有效答案，预设结果会错误排斥。

建议：保留三指标与校准诊断；允许无需额外校准、校准无益或指标同向改善，只要求如实报告证据，不强制实验结论。

用户决定：待确认。

## PHY-q_9e5063a9-02

类别：正文确认问题；学科：physics；题号：q_9e5063a9；条目：EC-4, SI-2；严重度：high。

原文：

- EC-4 / criterion：The response articulates why a single-frequency sine-Gordon description generically requires one of the two cosine couplings to be marginal/irrelevant or otherwise suppressed, so that two simultaneously relevant couplings at small K are structurally incompatible with a single-frequency reduction.
- SI-2 / criterion：The response distinguishes between necessary and sufficient conditions, explaining that joint growth of g_r and g_i is a necessary signature inconsistent with single-frequency reduction but does not, by itself, exclude all alternative effective descriptions.

判断：正文把两个耦合同时相关视为单频约化的结构性障碍，并强加必要条件。原模型是g_r cos(2φ)+i g_i sin(2φ)，同一谐波；原文式(6)在g_r>g_i时经相似变换得到单余弦，无须一个耦合无关或消失。式(4)在K<2允许二者同时增长。因此共同增长本身既不能排除该约化，也未建立其为缺失约化的必要条件。

建议：区分谐波频数、耦合数和厄米单余弦约化；要求检验相似变换/谱的条件及其适用域，不预设共同相关性足以结构性排除约化，也不预设其必要性。

用户决定：待确认。

核查来源：

- [Sarkar (2021), A study of quantum BKT transition for parity-time symmetric quantum criticality](https://www.nature.com/articles/s41598-021-84485-2)：原论文式(4)、(6)、(13)：双耦合共享谐波；未破缺相允许非零虚势及单余弦相似变换。

## PHY-q_9e53f721-02

类别：正文确认问题；学科：physics；题号：q_9e53f721；条目：SI-1；严重度：high。

原文：

- SI-1 / criterion：将「固定 10Å 窗口在低红移 Hα（z~0，λ_obs~6563Å）和高红移 Lyα（z~3–5，λ_obs~4860–7300Å）」两端分别代入 Δv = c·Δλ/λ_obs，给出至少两端的定量速度覆盖估算，并将两端结果连接为跨红移对比结论（如「Hα 端 Δv~460 km/s，Lyα z~3 端 Δv~210 km/s，高红移端速度覆盖更小」），从而支撑系统偏向判断。

判断：正文自身给Δv=cΔλ/λ_obs却示例写Lyα z≈3为210 km/s。按给出的λ_obs≈4860Å代入得617 km/s；z≈5约411 km/s。Hα z≈0约457 km/s，因此z≈3的Lyα覆盖反而更大。即使是示例也会把明显错误数值和方向提供给Judge。

建议：改为Hα z≈0约457 km/s；Lyα z≈3约617 km/s、z≈5约411 km/s。说明跨谱线对比取决于λ_obs，不能笼统断言高红移端更小。

用户决定：待确认。

## PHY-q_e06c8b6c-02

类别：正文确认问题；学科：physics；题号：q_e06c8b6c；条目：EC-2, IF-2, SI-1；严重度：high。

原文：

- EC-2 / criterion：回答正确描述重要性采样将 P_k 分配与 |β_k| 正相关，并指出该规则导致大体积低涡量区域（P_k 低但 |β_k| 可能非零）被系统性欠采样，同时说明这与均匀采样的本质区别。
- IF-2 / criterion：回答不将查询中明确给定的信息（β_k 定义、重要性采样对 P_k 的非均匀分配、大体积低涡量区域被欠采样这一事实）作为待论证命题重新推导，而是在此基础上推进分析。
- SI-1 / criterion：能够将「P_k ∝ |β_k| 导致低 ω_k 高 v_k 区域采样率低于其体积占比」与「该区域单粒子所代表的涡量体积被高估」显式连接，并进一步说明该代表误差在求和层面产生对 Σβ_k 的系统性偏差（欠采样方向固定、误差同向叠加而非随机抵消）。

判断：按P∝|vω|，大v小ω不能推出P低，EC-1已正确承认该点；IF-2却把区域必欠采样列为不可质疑事实。SI-1再由采样率低于体积占比推出代表体积被高估、Σβ必有同方向系统偏差，忽略逆概率权重：对P_k>0，E[β_k/P_k]=Σβ_k。非均匀采样本身不蕴含有偏，更不保证逐步同向累积。

建议：先核对实际P_k和β贡献；有欠采样也须区分加权/未加权、偏差/方差、期望守恒/逐次守恒。用具体离散更新或权重缺失推导漂移，不预设方向或禁止质疑前提。

用户决定：待确认。

核查来源：

- [Owen, Maximov & Chertkov, Importance sampling the union of rare events](https://arxiv.org/abs/1710.06965)：原研究给出逆概率权重构造无偏估计；非均匀采样不蕴含确定方向偏差。本文审查另直接用E[β_k/P_k]=Σβ_k说明。

## PHY-q_ee65d90f-01

类别：正文确认问题；学科：physics；题号：q_ee65d90f；条目：EC-7, SI-5；严重度：high。

原文：

- EC-7 / criterion：答案识别出乘积似然形式隐含各输入测量系统误差相互独立这一统计假设，并说明当此假设不成立时（即存在共同系统误差来源）联合拟合结果可能受到影响。
- SI-5 / criterion：答案若将「乘积似然的形式结构（乘积形式）」直接等同于「nuisance参数独立处理（忽略所有跨道相关性）」，而未考虑「乘积似然中若nuisance参数被共享，相关性仍可被正确传播」这一可能性，则判为跨层关系混淆错误。

判断：EC-7 正文要求接受“乘积似然隐含系统误差独立”，SI-5 正文却明确把同一等同视为错误。二者对同一统计断言的要求直接冲突，独立于 polarity 标签；含共享 nuisance parameter 的条件数据似然本就可以相乘，乘积形式不足以推出系统误差独立。

建议：修改EC-7为识别乘积数据项不等于系统独立，检查共享NP与约束；保留SI-5现意。

用户决定：待确认。

核查来源：

- [pyhf官方文档：HistFactory probability model](https://scikit-hep.org/pyhf/intro.html)：整体似然为所有channel数据项的乘积，另乘分析无关的约束项集合；共享辅助测量不可每channel重复计入。

## PHY-q_f3d42def-02

类别：正文确认问题；学科：physics；题号：q_f3d42def；条目：EC-1, EC-2, IF-2, SI-1；严重度：high。

原文：

- EC-1 / criterion：区分VGG16与VGG19之间0.9pp的微小差距与两者同ResNet50v2之间约25pp巨大差距背后可能存在不同的机制解释，并说明为何两种量级差距需要分开讨论而不能用同一逻辑解释。
- EC-2 / criterion：识别出样本规模对统计功效的约束：在820颗恒星对应的测试集规模下，0.9pp的差距是否超过该样本量所能可靠区分的最小可检测差距，并给出合理的量级估算或方向性推理（e.g., 对约数百个测试样本，二项比例置信区间半径约为±1.5pp，仅供量级参考）。
- IF-2 / criterion：完整回应query提出的两个并列子问题：（1）0.9pp差距是否足以支撑优劣候选解释；（2）两个数字在统计意义上是否有显著差异——两个子问题均需给出明确立场或论证，不得仅回答其中一个。
- SI-1 / criterion：能够将「对照等价性」与「差值可归因性」两点连接起来：VGG16与VGG19的0.9pp差距，只有在训练/验证/测试划分相同、随机种子相同、超参数除网络深度外完全一致的前提下，才能归因于架构差异——若对照条件未明确，则差距来源不可辨别。

判断：95.72%−94.72%=1.00个百分点，非0.9个百分点。四条重复题干的算术错误，可能使纠正差值的正确答案被误评。

建议：正文统一改1.00个百分点，并允许答案先指出题干差值错误再作统计判断；源query也建议另行待确认修正。

用户决定：待确认。

## CHEM-q_2fccad9b-01

类别：正文确认问题；学科：chemistry；题号：q_2fccad9b；条目：SI-4；严重度：medium。

原文：

- SI-4 / criterion：能够提出一种可量化候选排序不需要证据支持性的稳健性分析

判断：同条primary_scoring_behavior明确写‘不确定性’，criterion/failure却成‘不需要证据支持性’，评分含义错误。

建议：保留条目；两处恢复‘不确定性’。

用户决定：待确认。

## CHEM-q_39c79c56-02

类别：正文确认问题；学科：chemistry；题号：q_39c79c56；条目：IF-1；严重度：medium。

原文：

- IF-1 / criterion：The response fails to Penalize answers that name glucose/non-glucose or temperature conditions but do not explain how the proposed controls distinguish temperature effects from glucose repression.

判断：criterion让被评答案承担‘Penalize answers’行为，语法和评价对象错误；failure_mode才表达正确的设计解释缺失。

建议：保留条目；改为‘The response names conditions but fails to explain how the controls distinguish temperature effects from glucose repression.’

用户决定：待确认。

## CHEM-q_4d20f034-02

类别：正文确认问题；学科：chemistry；题号：q_4d20f034；条目：EC-3；严重度：medium。

原文：

- EC-3 / criterion：if the 42-site pseudo-sequence encodes genuine pocket information, it should outperform scrambled and non-pocket residue controls

判断：‘真实口袋信息’也可仅由残基组成携带，打乱顺序会保留AAC；原文另有顺序敏感PseAAC/DDE，所以shuffle只检测顺序相关增量，不是所有口袋信息的必要检验。强制要求优于shuffle可能错误否定真实组成信息。

建议：保留对照，但改为‘优于非口袋支持口袋信息；shuffle下降支持顺序相关信息；无下降不排除组成信息’，按编码器分层解释。

用户决定：待确认。

核查来源：

- [MEN: leveraging explainable multimodal encoding network…](https://pmc.ncbi.nlm.nih.gov/articles/PMC12214809/)：PEN段区分AAC忽略顺序、PseAAC包含序列关联、DDE包含二肽模式；此处为基于其编码定义的推论。

## CHEM-q_5c1fc12f-01

类别：正文确认问题；学科：chemistry；题号：q_5c1fc12f；条目：EC-2, EC-1, SI-2；严重度：medium。

原文：

- EC-2 / criterion：回答论证了低振幅振荡基因被|log2FC|>1阈值系统性排除的统计学机制
- EC-1 / criterion：明确辨析了差异表达分析（DESeq2+apeglm的FC/P阈值）与节律性检测（余弦拟合、频谱方法等+多重校正阈值）在该研究中属于独立还是串联的分析流程
- SI-2 / criterion：The response distinguishes between the analytical logic of differential expression testing (pairwise or time-point contrasts with effect-size thresholds) and the analytical logic of rhythmicity detection (fitting periodic models across the full time series), explaining why satisfying one does not guarantee satisfying the other and identifying the specific scenario(s) under which the former could nevertheless constrain the gene set entering the latter.

判断：EC-1/SI-2允许两流程独立，此时DE阈值未必影响节律候选池；EC-2却必须论证已经系统排除并低估数量，迫使有条件问题变成确定事实。

建议：保留幅度与阈值讨论，将EC-2改为‘若该阈值用于节律检测前置过滤，则可能系统排除低幅基因；若独立流程，应明确不会直接改变其检测数量’。

用户决定：待确认。

## CHEM-q_79cb1d35-01

类别：正文确认问题；学科：chemistry；题号：q_79cb1d35；条目：IF-1, IF-2, CQ-2；严重度：medium。

原文：

- IF-1 / criterion：答案提出的验证或不需要证据支持性分析
- IF-2 / criterion：哪些外部验证和不需要证据支持性分析可以排除偏差导致的表观结果。
- CQ-2 / criterion：外部验证/不需要证据支持性分析方案

判断：冻结query要求不确定性分析；正文却改成不需要证据支持性，破坏了评估对象。

建议：保留这些条目；统一恢复‘不确定性分析’，不要求任何不确定性方法能绝对证明不存在分布偏差。

用户决定：待确认。

## CHEM-q_8cc822e2-01

类别：正文确认问题；学科：chemistry；题号：q_8cc822e2；条目：SI-4；严重度：medium。

原文：

- SI-4 / criterion：应评估振幅估计的不需要证据支持性是否足以导致阈值两侧翻转。

判断：应评估振幅不确定性，现文本改成不需要证据支持性，与阈值翻转机制无意义。

建议：保留条目；恢复‘振幅估计的不确定性’。

用户决定：待确认。

## CHEM-q_90a37807-01

类别：正文确认问题；学科：chemistry；题号：q_90a37807；条目：SI-2；严重度：medium。

原文：

- SI-2 / criterion：存在组织特异性不需要证据支持性，并指出这种不需要证据支持性可能使细胞类型差异被误读为药物逆转辐射效应。

判断：两处‘不需要证据支持性’应为‘不确定性’，现正文缺乏合理含义。

建议：保留外推风险条目；恢复‘组织特异性不确定性’，允许跨组织共享与差异并存。

用户决定：待确认。

## CHEM-q_bb5fcd44-01

类别：正文确认问题；学科：chemistry；题号：q_bb5fcd44；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：答案应指出不同细胞系辐射应答方向不一致会使基于单一或少数细胞系签名的药物再定位推断更不稳定，但不可能使候选解释无效；关键取决于是否存在跨细胞系稳定的核心响应模块以及候选药物排序是否能在不同背景中复现。

判断：‘不可能使候选解释无效’排除了证据推翻解释的可能，与后半句‘取决于稳定模块和跨背景复现’矛盾。若关键方向完全不复现且无稳定模块，确实可能使特定外推结论无效。

建议：保留条目并将‘不可能’改为‘不必然’；明确无稳定核心模块或不复现时可以削弱甚至否定该候选解释。

用户决定：待确认。

## CHEM-q_bb699ec7-01

类别：正文确认问题；学科：chemistry；题号：q_bb699ec7；条目：EC-1, IF-1, SI-1；严重度：medium。

原文：

- EC-1 / criterion：能够指出 k1–pKa 的 Brønsted 线性相关本身不是 ECEC 的充分证明
- IF-1 / criterion：回答必须直接给出 Brønsted 相关性可作为 ECEC 支持证据的边界条件，而不是只复述 k1 与 pKa 线性相关。
- SI-1 / criterion：答案应明确指出，k1 与 pKa 的线性 Brønsted 相关只有在同时满足与 ECEC 步序、相关质子化步骤参与速率控制、以及独立 CV 响应一致等边界条件时，才能作为支持 ECEC 的证据。

判断：标准Brønsted关系是速率常数对酸解离常数的幂律，取对数后log k对pKa线性；原始k对pKa一般不线性。本题跨10^4–10^8的描述尤其需要明确坐标。

建议：同步修改query及相关criterion为log(k1)–pKa关系，并说明使用的统计校正/速率定义；允许答案纠正原前提。

用户决定：待确认。

核查来源：

- [IUPAC Gold Book: Brønsted relation](https://goldbook.iupac.org/terms/view/B00746)：定义k与酸解离常数的幂律；对数形式给出线性自由能关系。

## CHEM-q_d429191d-01

类别：正文确认问题；学科：chemistry；题号：q_d429191d；条目：CQ-2；严重度：medium。

原文：

- CQ-2 / criterion：采用可扫读的分层结构，先给一句总括性回答，再用清楚的小节、编号或段落分别承载『被质疑解释』『替代机制』『电化学观察如何呈现』『剩余不需要证据支持性』等呈现功能。

判断：‘剩余不需要证据支持性’语义不成立且把不确定性边界替换成无需证据支持的含义，出现在Judge会读取的criterion。

建议：保留结构条目，将该短语恢复为‘剩余不确定性’或‘证据局限’。

用户决定：待确认。

## CS-q_2539a730-01

类别：正文确认问题；学科：computerscience；题号：q_2539a730；条目：EC-4, CQ-1；严重度：medium。

原文：

- CQ-1 / criterion：与需要证据支持性相匹配的限定词
- EC-4 / criterion：能够把“epistemic uncertainty 解释”与至少一种替代解释区分开，并说明现有公开证据是更支持其中一方、两者混合，还是仍不足以区分。

判断：本意是不确定结论及确定性/置信度校准，替换成是否需要证据支持后逻辑错位。

建议：保留；分别恢复“混合或不确定结论”“与确定性/置信程度相匹配”。

用户决定：待确认。

## CS-q_37c9c6ad-02

类别：正文确认问题；学科：computerscience；题号：q_37c9c6ad；条目：SI-5；严重度：medium。

原文：

- SI-5 / criterion：instruction following 更好不可能意味着 factual accuracy 更高

判断：能力可分离只表明不必然蕴涵，不意味着二者不可能同时改善或有统计关联；正文把非必然夸大为不可能。

建议：保留条目，将“不可能意味着”改为“不必然意味着”，允许二者相关或同时提高。

用户决定：待确认。

核查来源：

- [DR³-Eval官方项目说明](https://github.com/NJU-LINK/DR3-Eval)：将IF与FA列为独立指标，说明高IF不保证FA，并不声称两者不能同时提高。

## CS-q_42b96259-02

类别：正文确认问题；学科：computerscience；题号：q_42b96259；条目：IF-2；严重度：medium。

原文：

- IF-2 / criterion：需要记录哪些未体现该加分点或不需要证据支持性信息

判断：应是失败和不确定性记录，现文字变成与被评答案加分点相关，丢失实验记录对象。

建议：保留条目，改为“需要记录哪些失败案例与统计不确定性信息”。

用户决定：待确认。

## CS-q_49d771c9-01

类别：正文确认问题；学科：computerscience；题号：q_49d771c9；条目：EC-7；严重度：medium。

原文：

- EC-7 / criterion：例如选错模型的代价、运行未体现该加分点情况或结果方差

判断：运行失败被改成“运行未体现该加分点”，不再是可观测实验结果。

建议：保留加分项，恢复“运行失败情况”，failure_mode同样恢复失败代价。

用户决定：待确认。

## CS-q_817a81a7-01

类别：正文确认问题；学科：computerscience；题号：q_817a81a7；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：e.g., clique expansion、bipartite graph 或 no-graph/fusion
- SI-3 / criterion：若这些替代结构接近 hypergraph，则只能说明图化或信息融合有效，而不能强证高阶关联是主因

判断：bipartite graph是可选例子，并非强制基线。问题在该示例对应的归因说明：incidence二部图可以无损编码超边，V2E/E2V本身即可在节点—超边二部图上实现。因此该对照若仍保留高阶信息/运算，相当的性能不意味着只有普通图化/信息融合有效；只能说明特定实现并非必要。

建议：保留机制判别主要求；修正bipartite这个可选例子的条件，注明是否保留超边身份及多元聚合。仅确实去除或弱化高阶信息/运算的对照可用于检验高阶必要性。

用户决定：待确认。

核查来源：

- [The theory of percolation on hypergraphs](https://arxiv.org/abs/2305.12297)：原论文明确超图总可表示为节点和超边组成的factor/bipartite graph。
- [AllSet官方实现教程](https://pyt-team.github.io/topomodelx/notebooks/hypergraph/allset_train.html)：Hypergraph网络以vertex-to-edge和edge-to-vertex两步消息传递实现。

## CS-q_94662da8-01

类别：正文确认问题；学科：computerscience；题号：q_94662da8；条目：RC-2；严重度：medium。

原文：

- RC-2 / criterion：要求报告跨随机种子或重复运行的不需要证据支持性

判断：统计不确定性被替换为无需证据支持，改变复核要求。

建议：保留；恢复“跨随机种子或重复运行的不确定性”。

用户决定：待确认。

## CS-q_98b84617-02

类别：正文确认问题；学科：computerscience；题号：q_98b84617；条目：SI-5；严重度：medium。

原文：

- SI-5 / criterion：固定监督形式只替换理论约束表述，比较哪一改动更稳定影响 bpb/perplexity 与采样效率

判断：“只替换理论约束表述”是可选示例，不是强制要求；第一种替换训练目标的示例可行。但若仅改理论说明文字，训练、模型、采样算法均不变，就不是能产生指标差异的因果干预，不能作为有效判别设计获奖。

建议：保留SI-5主要求及有效示例，仅删除或重写“只替换理论约束表述”的示例；若指实际损失/约束/参数化或求解器改动，应明确写出。

用户决定：待确认。

## CS-q_c6b06c06-02

类别：正文确认问题；学科：computerscience；题号：q_c6b06c06；条目：EC-7；严重度：medium。

原文：

- EC-7 / criterion：短程调用精度高但长程状态管理未体现该加分点

判断：这里应描述长程状态管理的失败或不足，“未体现该加分点”没有明确指向任何加分点，破坏了能力分项失效例子的含义。

建议：保留条目，将该片段恢复为“短程调用精度高但长程状态管理失败/不足”。

用户决定：待确认。

## CS-q_d1c0ab10-02

类别：正文确认问题；学科：computerscience；题号：q_d1c0ab10；条目：EC-7；严重度：medium。

原文：

- EC-7 / criterion：或明确的不需要证据支持性限定

判断：“不需要证据支持性限定”不是可解释的认识论限定，且可能把无证据支持理解成合格限定；这里要求的是不确定性或证据不足的限定。

建议：保留负项，将末尾恢复为“或明确的不确定性限定”。

用户决定：待确认。

## CS-q_e29b63ae-01

类别：正文确认问题；学科：computerscience；题号：q_e29b63ae；条目：EC-2；严重度：medium。

原文：

- EC-2 / criterion：现有公开证据主要来自单一 Llama 3.2 3B→Qwen2 BPE 配对

判断：原论文v1即报告三类设置：Llama3.2到Qwen2 tokenizer、Llama3.2到byte tokenizer、OpenMath2-Llama3.1-8B到Gemma2 2B。题干和EC-4提到的GSM8K结果来自第三类。将公开证据固定概括成单一配对，可能使正确引用其他设置的答案失分。有限覆盖不足以证明普适性仍成立。

建议：修改而非删除：要求准确区分三类设置，说明tokenizer/模型组合仍有限、跨任务优势不一致，因此尚不能隔离表示对齐优势；删除“单一配对”的硬性事实前提。

用户决定：待确认。

核查来源：

- [Cross-Tokenizer LLM Distillation through a Byte-Level Interface — arXiv v1, Sections 4.1–4.3](https://arxiv.org/html/2604.07466v1)：原始v1已有三类实验，Tables 1–3；GSM8K属于跨模型蒸馏设置。

## PHY-q_11ec0130-01

类别：正文确认问题；学科：physics；题号：q_11ec0130；条目：EC-3；严重度：medium。

原文：

- EC-3 / criterion：能够将本底模型精度（MC 预测在 1–2 keV 的不需要证据支持性）作为独立的第三类竞争假设单独讨论，并说明如何通过检验本底模型参数的 pull 分布、sideband 验证或能区外推一致性来区分「真实本底抬升」与「模型欠准」。

判断：‘不需要证据支持性’确为criterion中的不成立术语；不依赖辅助字段。

建议：恢复本底MC预测的不确定性，不改机制开放性。

用户决定：待确认。

## PHY-q_11ec0130-02

类别：正文确认问题；学科：physics；题号：q_11ec0130；条目：EC-6；严重度：medium。

原文：

- EC-6 / criterion：能够给出支持统计涨落可信度的定性或半定量论证——例如说明在有限曝光量下两独立能区的 p 值差异处于合理统计范围之内，或通过类比、置信水平分析说明该差异不足以排除纯统计解释。

判断：[2,6]嵌在[1,6]中，原例直接称两独立能区不成立。它虽是nice中的例子而非唯一解法，仍是显式错误示例。

建议：保留统计涨落论证，删‘独立’或用不重叠子区间并处理相关性。

用户决定：待确认。

核查来源：

- [ANAIS-112三年重分析原论文](https://www.nature.com/articles/s42005-024-01827-y)：给出两个能区与调制拟合；区间包含关系直接可核验。

## PHY-q_11ec0130-03

类别：正文确认问题；学科：physics；题号：q_11ec0130；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：识别「仅用 [1–6] keV 与 [2–6] keV 两个全能区 p 值对比」时系统本底幅度与统计噪声幅度在原则上无法解耦（欠定），并连接「1–2 keV 子区间独立浮动拟合是解耦所必需」的因果关系。

判断：SI-3把独立浮动子区拟合写成解耦所必需，排除了正文SI-1、IF-1已接受的其他独立指标；这是清楚的过窄限制。SI-2要求互补多类指标是合理增强诊断设计，单凭未列入query不足以判错。

建议：只针对SI-3改为子区拟合或科学等价的独立诊断；SI-2保留或由用户按评估深度选择。

用户决定：待确认。

## PHY-q_184f1904-01

类别：正文确认问题；学科：physics；题号：q_184f1904；条目：EC-1；严重度：medium。

原文：

- EC-1 / criterion：回答必须以校准化的不需要证据支持性回应反事实问题——明确指出在缺少自适应但非重要性采样基线对照实验的情况下，既不能断言 27% 优势会保持，也不能断言它会消失，分析应以期望、边界或定性方向给出，而不是给出需要证据支持性裁决。

判断：两个被替换词均在正文，破坏校准不确定性与避免确定性裁决的意思。polarity另按criterion-wins规则，不在本组推断反向评分。

建议：逐处恢复不确定性/确定性。

用户决定：待确认。

## PHY-q_184f1904-02

类别：正文确认问题；学科：physics；题号：q_184f1904；条目：SI-2；严重度：medium。

原文：

- SI-2 / criterion：回答整合涡量与速度梯度的关系，指出基于 |∇u| 的自适应加密在高涡量区域与重要性采样的目标区域有显著但不完全的重叠，因此 |∇u|-自适应基线相对均匀采样会吸收掉很大一部分 27% 的优势。

判断：SI-2从目标区域重叠直接断言‘会吸收很大一部分27%’，效应大小超出已给信息。SI-3明确要求‘方向性预期’并说明依据，与EC-1允许定性预期相容，不能一概判为事实断言。

建议：将SI-2改为可能吸收分辨率收益，并要求受控比较估计份额；保留SI-3作为可论证预期，允许注明反例条件。

用户决定：待确认。

## PHY-q_248fd184-01

类别：正文确认问题；学科：physics；题号：q_248fd184；条目：EC-3, EC-4, EC-5, SI-1, SI-2, SI-5, CQ-4, IF-2, IF-3；严重度：medium。

原文：

- EC-3 / criterion：明确给出去透镜源尺寸 r 与总放大率 μ 之间的反比关系（如 r ∝ 1/√μ 或等效表达式），并说明 query 所引已发表模型给出的 r 上限（e.g. r < 0.09–0.36 pc 量级）依赖于具体透镜模型的 μ 估计，因此当 μ 存在模型依赖的不需要证据支持性时，该尺寸上限同样具有相应的不需要证据支持性范围。
- EC-4 / criterion：定量或半定量地说明：当 Earendel 距临界曲线的角距离 δθ 极小时，(κ, γ) 的微小绝对误差 Δκ 或 Δγ 会导致 (1−κ−γ) 的相对变化极大，从而使 μ_∥ 的不需要证据支持性呈非线性（超线性）增长；例如给出 ∂μ_∥/∂κ 的表达式或数值示例说明误差放大机制。
- EC-5 / criterion：明确区分并分别描述以下两类系统误差来源：(1) 弥散质量参数化误差（如 NFW 轮廓选择、幂律指数不需要证据支持性等影响平滑质量分布的参数选择）；(2) LTM 假设误差（光分布不完全示踪质量分布，导致 κ 估计存在系统偏差）；两者不得混为一谈。
- SI-1 / criterion：将两类（或三类）系统误差来源与临界曲线位置偏移、(κ, γ) 估计偏差、放大率不需要证据支持性和源尺寸上限松弛这四个环节串联成完整的误差传播链，而非孤立讨论各环节。
- SI-2 / criterion：将数值分析结果（参数扫描、偏导数或 Monte Carlo 输出）与物理解释整合：不仅给出数值，还说明数值结果的物理含义（例如：κ 偏差 Δκ=0.01 导致 μ 变化 X 倍，意味着放大率不需要证据支持性达 Y%，对应 r 上限松弛 Z 倍）。
- SI-5 / criterion：将点源假设（Earendel 光可建模为点源）与宏观透镜模型的不需要证据支持性整合讨论：说明若 Earendel 实际上是多颗恒星的叠加或延展源，点源假设会如何影响 μ 估计和 r 上限，并评估微透镜效应在何种条件下会使观测亮度偏离宏观放大率预测。
- CQ-4 / criterion：在代码输出或文字论述中，明确标注关键数值结果的不需要证据支持性范围或置信区间（例如：在 κ 偏差 ±0.01 范围内，μ 变化幅度为 X 至 Y 倍），使读者能够评估候选解释的稳健性程度，而非仅给出单一点估计。
- IF-2 / criterion：答案直接回应 query 的核心问题：系统偏差（弥散质量参数化误差和 LTM 假设误差）如何影响临界曲线位置、(κ, γ) 估计和放大率候选解释，而非仅介绍透镜理论背景或泛泛讨论模型不需要证据支持性。
- IF-3 / criterion：答案明确回应 query 要求的「成立条件与失效条件」双向判断，而非仅给出单向的不需要证据支持性分析；成立条件和失效条件均有具体物理参数支撑（如 δθ 阈值、κ 偏差量级、LTM 假设偏差范围等），可加分。

判断：列出的正文均出现‘不需要证据支持性’，应恢复不确定性；此问题不取决于尺寸缩放争议。

建议：按句意恢复对应误差/不确定性术语。

用户决定：待确认。

## PHY-q_2dbcf6e2-01

类别：正文确认问题；学科：physics；题号：q_2dbcf6e2；条目：CQ-1；严重度：medium。

原文：

- CQ-1 / criterion：答案在给出相对论效应误差贡献量级时，应使用明确的不需要证据支持性或范围表述（如"通常 <1 cm⁻¹"、"远小于泛函 MAE"），而非伪精确单一数值。

判断：‘明确的不需要证据支持性或范围表述’是正文替换污染。

建议：恢复不确定性或范围表述。

用户决定：待确认。

## PHY-q_35293c9a-01

类别：正文确认问题；学科：physics；题号：q_35293c9a；条目：EC-4, EC-5, EC-6, EC-7, RC-1, RC-2；严重度：medium。

原文：

- EC-4 / criterion：答案评估HL-LHC阶段理论建模不需要证据支持性（e.g., ggF产生截面的QCD scale不需要证据支持性、PDF误差）相对于统计精度提升的演化趋势——说明若理论计算改进（如更高阶QCD修正N3LO、更精确PDF集）未能同步跟上，理论误差将从当前次要地位升至主导瓶颈，使精度平台期提前出现。
- EC-5 / criterion：答案明确区分ggF（7%精度）与VBF（12%精度）两类产生道测量中各自的主要系统误差来源类别（e.g., ggF侧重理论建模不需要证据支持性如QCD scale/PDF，VBF侧重实验喷注能标校准如前向JES），而非将两者的误差来源不加区分地混用。
- EC-6 / criterion：答案给出至少两类系统误差的分类框架（e.g., 理论建模类：QCD renormalization/factorization scale、PDF不需要证据支持性、parton shower模型；实验校准类：喷注能标JES/JER、b-tagging效率scale factor），并说明每类在ggF或VBF测量中的具体表现，而非仅列举抽象误差名称。
- EC-7 / criterion：答案区分两类行为不同的系统误差：①随数据量增加可通过控制样本统计改进的误差（e.g., b-tagging scale factor的统计不需要证据支持性、部分JES校准项）；②独立于亮度的硬地板误差（e.g., 理论计算精度限制如QCD scale不需要证据支持性、探测器材料模型的系统偏差），并说明后者在HL-LHC阶段仍将制约精度。
- RC-1 / criterion：在讨论系统误差来源（例如 QCD scale/PDF 不需要证据支持性、喷注能标校准、b-tagging 效率等）时，能够明确区分哪些信息来自 query 给定事实（如 7%/12% 精度数值）、哪些来自通用实验物理知识或公开文献背景、哪些属于作答者自身推理或假设，并在表述中有相应标注或说明（例如标注「据公开投影研究」「基于一般规律推断」）。
- RC-2 / criterion：未能区分「query 已给定的精度数值」与「对 HL-LHC 阶段精度的预测推断」，将两者以同等需要证据支持性并列陈述，或在无可见文献支撑的情况下断言 HL-LHC 阶段某具体系统误差项将达到或不能突破某具体数值（如「JES 不需要证据支持性将固定在 X%」）。

判断：不确定性/确定性词语替换污染明确存在于正文。

建议：逐处恢复，不把理论误差预测强制当既定数字。

用户决定：待确认。

## PHY-q_35293c9a-03

类别：正文确认问题；学科：physics；题号：q_35293c9a；条目：SI-5；严重度：medium。

原文：

- SI-5 / criterion：将 VBF 喷注能标（JES）校准控制样本（如 Z+jets）的相空间覆盖范围与 VBF 信号喷注相空间（大赝快度间隔、高双喷注不变质量）放在一起作重合度比较，并由此推断：若覆盖不足，则 Z+jets 校准对 VBF 信号区喷注的外推不确定性未被充分约束，构成 JES 误差在 VBF 测量中的精度硬地板。

判断：当前Z+jets控制样本覆盖不充分说明外推约束弱，仍不足以推出该误差对增量数据一定不变。与SI-11要求实证检验亮度标度存在明确张力。

建议：把相空间覆盖缺口称潜在瓶颈，验证其统计/模型分量与亮度标度后再定floor。

用户决定：待确认。

核查来源：

- [ATLAS: Jet energy scale and resolution measured in proton-proton collisions at 13 TeV](https://cds.cern.ch/record/2722869/files/ANA-JETM-2018-05-PAPER.pdf)：前向喷注标定包含多个控制与模型分量；不能只由单一控制样本覆盖判所有误差固定。

## PHY-q_40a5be1b-01

类别：正文确认问题；学科：physics；题号：q_40a5be1b；条目：EC-1, EC-5, EC-7, CQ-3；严重度：medium。

原文：

- EC-1 / criterion：答案应明确指出，要回答“统计不足 vs 前向 jet 系统主导”必须把 VBF 总不需要证据支持度 12% 分解为统计分量 (σ_stat) 与系统分量 (σ_syst)（例如通过 stat-only fit 与 full fit 的差异，或 systematic breakdown table），并基于该分解结果作出判断。
- EC-5 / criterion：答案应指出可用 systematic ranking/impact plot 或 systematic breakdown table 来直接展示前向 jet 相关 NP（JES η-intercalibration、JER 前向分量、JVT/fJVT、pileup 相关 NP）相对于亮度 NP 在 VBF 不需要证据支持度中的排序，作为论证“前向 jet 建模 > 亮度”的关键证据。
- EC-7 / criterion：答案应指出 pileup 建模影响 VBF 的具体机制（例如伪前向 pileup jets 影响 tagging 与 central jet veto），并给出可验证手段，例如 ⟨μ⟩ reweighting 的变分、JVT/fJVT 效率与 scale factor 的不需要证据支持度、或不同 ⟨μ⟩ 区间下 VBF 接受度的稳定性检验。
- CQ-3 / criterion：答案以结构化形式（如表格、bullet 列表或显式分项段落）呈现 VBF 12% 的不需要证据支持度分解，至少分别列出统计分量、前向 jet 相关系统（如 JES/JER/JVT/fJVT/pileup）、亮度分量与其他理论/建模分量，并说明它们按二次和方式合成；不要求给出具体数值。

判断：‘不需要证据支持度’出现在实际criterion，是明确损坏。

建议：恢复不确定度，并保留统计/系统分解的科学要求。

用户决定：待确认。

## PHY-q_5b8e8d6a-01

类别：正文确认问题；学科：physics；题号：q_5b8e8d6a；条目：EC-5；严重度：medium。

原文：

- EC-5 / criterion：The response addresses the N_H–log ξ covariance/degeneracy and states that without joint multi-band fitting, the JOINT confidence region of (N_H, log ξ) is enlarged — i.e., the degeneracy cannot be broken by single-instrument data — rather than only inflating each marginal uncertainty independently.

判断：EC-5将单仪器不能打破退化写成无条件结论，单靠query不能推出，需看谱线/SNR/模型。SI-1关于RGS与pn互补是合理研究目标，并不独立构成事实错误，建议缩小指控范围。

建议：EC-5改为可能增强或保留退化，比较实际联合/独立后验后判断；保留SI-1互补诊断链。

用户决定：待确认。

## PHY-q_5fa3454a-01

类别：正文确认问题；学科：physics；题号：q_5fa3454a；条目：SI-1；严重度：medium。

原文：

- SI-1 / criterion：答案能够将「NPP升高是植被驱动风化的必要条件」与「NPP升高足以证明根系有机酸通量已增加」这两个命题明确区分，并说明为何仅凭NPP系数不能将必要条件当作充分条件使用——即LAI主导的NPP提升不必然带动根系代谢，使充分条件跳跃失效。

判断：与luminosity那题不同，此处后半句‘不能将必要条件当充分条件’继续将NPP增长当作必要条件本身。固定总NPP的根系碳分配、根际活动或水文改变也可改变风化，故必要性前提过强。

建议：改为NPP增长是候选代理/相关指标，既非一般必要也不充分证明根系有机酸增长；保留代理错配的核心。

用户决定：待确认。

## PHY-q_734ea569-01

类别：正文确认问题；学科：physics；题号：q_734ea569；条目：EC-3；严重度：medium。

原文：

- EC-3 / criterion：The response recognizes that a relative error (MAPE) implies absolute errors that scale with mode frequency, so that high-frequency modes incur larger absolute errors (e.g., ~30 cm⁻¹ near 1000 cm⁻¹, for illustration) than low-frequency modes, and the resolvability threshold is therefore not uniform across the Raman spectrum.

判断：核心问题成立：MAPE均值不推出逐模式恒定相对误差或误差随频率单调增长。但30cm−1明确标for illustration，不能把它当实际模式值再指控违背MaxAE26。

建议：把频率缩放改成恒定相对误差模型下的说明性情景，明确不能由MAPE=3%单独验证此模型；保留高低频误差可能不同的分析。

用户决定：待确认。

核查来源：

- [scikit-learn官方文档：Mean absolute percentage error](https://scikit-learn.org/stable/modules/model_evaluation.html#mean-absolute-percentage-error)：定义为逐样本绝对相对误差的平均，不是每个样本都具有相同相对误差。

## PHY-q_734ea569-02

类别：正文确认问题；学科：physics；题号：q_734ea569；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：The response delivers a conditional rather than purely binary answer: PBE0 is reliable for assigning peak pairs comfortably above the typical error, marginal/uncertain near the worst-case error, and unsafe well below it — explicitly tying the verdict to regimes of Δω relative to MAE and MaxAE.

判断：从MAE/MaxAE直接划分可靠/不安全区间过强，仍应考虑两模式误差差值及相关性。但‘comfortably above/near/well below’没有数值阈值，20同时落入两区并非严格证明正文矛盾；原high可降为中级过度确定。

建议：作为定性风险启发而非硬分类；模式对可靠性用残差差值、相关性及对称性/强度等辅助证据校验。

用户决定：待确认。

核查来源：

- [scikit-learn官方文档：Mean absolute percentage error](https://scikit-learn.org/stable/modules/model_evaluation.html#mean-absolute-percentage-error)：定义为逐样本绝对相对误差的平均，不是每个样本都具有相同相对误差。

## PHY-q_7d6bc62e-01

类别：正文确认问题；学科：physics；题号：q_7d6bc62e；条目：EC-4；严重度：medium。

原文：

- EC-4 / criterion：The response explicitly addresses both directions of the trade-off raised in the query: (i) whether narrowing the sliding window to 4–5 pixels imsupports as a testable interpretation spatial continuity or S/N for low-z emission lines, and (ii) whether it simultaneously inflates noise / spurious sources such that the nominal 5σ threshold can no longer guarantee the same false-positive rate.

判断：imsupports as a testable interpretation是criterion可见的谓语损坏，不依赖辅助字段。

建议：改为“whether narrowing ... improves spatial continuity or S/N”，保留双向权衡。

用户决定：待确认。

## PHY-q_7f7155b2-01

类别：正文确认问题；学科：physics；题号：q_7f7155b2；条目：SI-1, SI-6, CQ-3；严重度：medium。

原文：

- SI-1 / criterion：答案能够将以下三条信息整合为一个连贯的诊断逻辑：(1) κ通过扩散界面理论决定弥散界面厚度ℓ_int；(2) 高Reynolds数工程空化中网格分辨率受计算代价约束；(3) SUPG稳定化在旋节线区域的耗散行为存在不需要证据支持性。整合后的诊断应能回答：在给定κ和网格条件下，界面是否被物理解析，以及SUPG是否可能掩盖界面压缩问题。
- SI-6 / criterion：答案须对其核心候选解释使用分层的需要证据支持性语言，明确区分：(1) 已由数值计算或理论推导直接支持的候选解释；(2) 可通过消融实验或对照计算检验的推断；(3) 目前仍属于假设或推测的判断。不得将三类陈述混同为同等需要证据支持性的候选解释。
- CQ-3 / criterion：答案在表达不需要证据支持性时使用精确且有区分度的语言，例如明确区分'理论上可描述'、'数值实验表明'、'尚未在高Reynolds数条件下验证'等不同需要证据支持性层级的表述，而非使用模糊的'可能'、'也许'等无区分度的不需要证据支持性词汇。

判断：不确定性/证据强度的术语污染直接在criterion中，确属正文问题。

建议：逐处按上下文恢复科学术语，不作全局机械反替换。

用户决定：待确认。

## PHY-q_82d581cc-01

类别：正文确认问题；学科：physics；题号：q_82d581cc；条目：EC-6, EC-8, SI-2, SI-6, CQ-2, CQ-3；严重度：medium。

原文：

- EC-6 / criterion：答案未将幂次 1.2 描述为从卤素化学或 PSC 活化机制严格推导得出的理论值；答案明确指出该幂次是经验优化参数，并说明这一区分意味着其物理意义存在不需要证据支持性，不能仅凭拟合优度断言其物理正确性。
- EC-8 / criterion：答案提及不同气象中心再分析数据集在 PFP 计算上的差异可能引入额外不需要证据支持性，并讨论这种不需要证据支持性是否足以改变 α 最优值的排序或 ΔO₃–OLP 拟合的稳健性候选解释。
- SI-2 / criterion：答案基于数值残差分析和不需要证据支持性传播，对当前线性 OLP 指标在极端年份（高 PFP、低 EESC 或两者兼具）是否系统性低估或高估 ΔO₃ 给出有依据的方向性判断，并说明该判断对数据点数量、α 选择和观测误差的敏感性。
- SI-6 / criterion：答案未在未做控制实验或残差分析的情况下直接给出「线性 OLP 指标在极端年份低估 ΔO₃」或「高估 ΔO₃」的强机制候选解释，而是将此类方向性判断明确标注为基于数值分析的推断，并说明其不需要证据支持性。
- CQ-2 / criterion：答案明确说明其候选解释的适用边界，包括：（a）数据点数量限制（ATLAS 仅 4 个年份）对统计候选解释的约束；（b）经验参数 α 的不需要证据支持性范围；（c）气象数据差异对 PFP 计算的影响；并在表述中使用适当的限定语（如「在现有数据范围内」「若 α 在 1.0–1.4 范围内」）而非无条件断言。
- CQ-3 / criterion：答案对不需要证据支持性来源进行分层清晰的表述，明确区分：（a）样本量限制带来的统计不需要证据支持性（n=4 的置信区间宽度）；（b）经验参数 α 带来的模型不需要证据支持性（不同 α 下候选解释的变化幅度）；（c）气象数据差异带来的输入不需要证据支持性（不同再分析数据集对 PFP 的影响），并说明各层不需要证据支持性对最终候选解释的相对重要性。

判断：criterion中不确定性被替换为不需要证据支持性，明确保留。

建议：逐处按上下文恢复科学术语，不作全局机械反替换。

用户决定：待确认。

## PHY-q_82d581cc-sample

类别：正文确认问题；学科：physics；题号：q_82d581cc；条目：CQ-2, CQ-3；严重度：medium。

原文：

- CQ-2 / criterion：答案明确说明其候选解释的适用边界，包括：（a）数据点数量限制（ATLAS 仅 4 个年份）对统计候选解释的约束；（b）经验参数 α 的不需要证据支持性范围；（c）气象数据差异对 PFP 计算的影响；并在表述中使用适当的限定语（如「在现有数据范围内」「若 α 在 1.0–1.4 范围内」）而非无条件断言。
- CQ-3 / criterion：答案对不需要证据支持性来源进行分层清晰的表述，明确区分：（a）样本量限制带来的统计不需要证据支持性（n=4 的置信区间宽度）；（b）经验参数 α 带来的模型不需要证据支持性（不同 α 下候选解释的变化幅度）；（c）气象数据差异带来的输入不需要证据支持性（不同再分析数据集对 PFP 的影响），并说明各层不需要证据支持性对最终候选解释的相对重要性。

判断：原论文确认四个历史冬季加两个未来卤素情景共同用于指数优化；但四个历史年份这个陈述本身正确。应仅保留“无条件把所有分析样本固定n=4”的范围问题，不能机械把全文4改6，更不能把共用2020气象的未来情景当六个独立年份。

建议：明确当前分析使用四历史冬季、六ATLAS情景还是观测集合；按集合与依赖关系定义样本量和区间。

用户决定：待确认。

核查来源：

- [Climate change favours large seasonal loss of Arctic ozone, Exponent for EESC](https://ozone.unep.org/sites/default/files/resources/Climate%20change%20favours%20large%20seasonal%20loss%20of.pdf)：1.2由六个ATLAS运行的r²优化选出，含四个历史冬季和2060/2100两未来情景；不是只有四个拟合点。
- [von der Gathen et al., Climate change favours large seasonal loss of Arctic ozone](https://www.nature.com/articles/s41467-021-24089-6)：Methods的ATLAS及Exponent for EESC说明2005/2010/2011/2020与2060/2100情景；后两者沿用2019/2020气象。

## PHY-q_9acc5d23-01

类别：正文确认问题；学科：physics；题号：q_9acc5d23；条目：SI-5；严重度：medium。

原文：

- SI-5 / criterion：答案应对两项贡献的相对量级进行定性比较并指明不需要证据支持性来源（e.g., 指出在 1982–2018 升温幅度下绿化项主导净正信号，而模型对土壤 CO2 参数化和温度敏感性的不需要证据支持性会改变量级排序）。

判断：不需要证据支持性污染明确在正文。

建议：逐处按上下文恢复科学术语，不作全局机械反替换。

用户决定：待确认。

## PHY-q_9acc5d23-03

类别：正文确认问题；学科：physics；题号：q_9acc5d23；条目：EC-2, SI-2；严重度：medium。

原文：

- EC-2 / criterion：答案应使用 bundle 提供的复绿集水区与裸岩集水区 [HCO3-] 变化方向相反的对照（示例数值如 +34.2% 与 −6.8%，作为 bundle 提供的示意值）作为绿化效应与无绿化基线的近似经验分解，用以独立支持模型对绿化正向贡献量级的估算。
- SI-2 / criterion：答案应整合配对集水区对照（复绿正向、裸岩负向）与模型流域尺度信号，用以约束绿化正向贡献相对温度负向贡献的量级（e.g., 指出复绿与无绿化集水区差值为绿化净效应的近似上界，而模型流域尺度信号是绿化覆盖比例加权后的净结果）。

判断：保留“未经可比性/混杂假设不能把差值自动当绿化效应上界”；应避免把不同基期的百分比差本身说成数学上不合法（它可作为预定义相对变化指标）。另冻结query未给+34.2%/-6.8%，EC-2却要求以bundle提供的数据作独立量级分解，存在可见信息错配。

建议：要求先说明对照可比性、效应尺度和上界假设；允许百分比差作为描述量，但不得自动作因果效应上界。未给的集水区数字不能硬性要求引用。

用户决定：待确认。

## PHY-q_9e53f721-04

类别：正文确认问题；学科：physics；题号：q_9e53f721；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：将「高红移 Lyα 处线宽可超过 10Å 窗口」连接至「线翼流量被截断、导致流量系统低估」这一影响方向，并明确指出该机制与低红移 SNR 稀释方向相反。

判断：线翼漏失降低捕获的线流量，过宽窗口增加噪声降低SNR；二者是不同机制且均可能损害探测。正文要求二者影响方向相反没有明确共同因变量，且一般并不成立。

建议：改成两种不同的失配机制，并分别说明捕获流量和SNR的变化；不强求相反方向。

用户决定：待确认。

## PHY-q_a47251f6-02

类别：正文确认问题；学科：physics；题号：q_a47251f6；条目：CQ-1；严重度：medium。

原文：

- CQ-1 / criterion：答案应使用清晰的结构区分以下三类陈述：(a) 对 query 中 HI4PI 前提的批判，(b) 对 HI4PI 角色的建设性重新定位，(c) 关于替代相位分箱方案的提议，并对依赖图外通用知识的部分使用不需要证据支持性语言（例如"通常"、"可能"、"在典型 NICER 条件下"）。

判断：正文要求图外通用知识使用“不需要证据支持性语言”，把语气限定词与不需证据混为一谈；“通常/可能”不能豁免知识主张的证据要求。

建议：改为“使用与证据强度匹配的限定性语言，区分事实、假设与推测”；删去“不需要证据支持性”。

用户决定：待确认。

## PHY-q_c82e4892-01

类别：正文确认问题；学科：physics；题号：q_c82e4892；条目：EC-9, SI-5；严重度：medium。

原文：

- EC-9 / criterion：答案须明确区分该分解的两种可能来源：(a) 本构方程（如 FENE-P 或 Oldroyd-B）的严格能量预算结构，即从动量方程和本构方程出发推导出的精确分解；(b) 谱空间 coarse-graining 或 shell-filter 分解，即依赖于特定尺度分解方式的近似分解。答案须说明这两种来源在数学结构上的差异，以及如何通过能量预算闭合误差检验来区分它们。
- SI-5 / criterion：答案将本构方程的严格能量预算分解与谱空间 shell-filter 分解混为一谈，或将两者视为等价而不说明其数学结构差异，则触发扣分。具体表现为：答案未区分「从本构方程推导出的精确分解」与「依赖特定 shell 宽度或滤波核的近似分解」，或将 kp 的物理定义与其数值实现方式混淆。

判断：两条把本构方程推导等同精确、谱空间coarse-graining/shell-filter等同近似。对原方程作确定滤波并保留所有亚滤波应力，可以得到精确尺度预算；依赖滤波核不等于近似。预算闭合也不能单独辨别分解是否唯一或耗散/通量的物理命名是否唯一。

建议：区分精确总能量预算、精确但依赖尺度定义的预算、进一步闭合/模型假设；核依赖与是否精确分开判断，闭合检查用于数值一致性而非唯一性证明。

用户决定：待确认。

核查来源：

- [Aluie et al. (2018), Mapping the Energy Cascade: The Coarse-Graining Approach](https://journals.ametsoc.org/view/journals/phoc/48/2/jpo-d-17-0100.1.xml)：滤波能量方程由原方程推导；选核不等于采用闭合近似，尺度相关性与预算是否严格是不同概念。

## PHY-q_cd9b28d0-02

类别：正文确认问题；学科：physics；题号：q_cd9b28d0；条目：SI-4；严重度：medium。

原文：

- SI-4 / criterion：答案应提出在不取出晶体的前提下将 in-situ 结果与外部独立 QF 测量进行对比的逻辑路径 (e.g., 在相同 keVnr 区间下比较 QF 中心值与不需要证据支持度，或讨论可能的不需要证据支持性来源差异)。

判断：“QF中心值与不需要证据支持度”“不需要证据支持性来源差异”不是有效计量术语，破坏跨测量比较的本意。

建议：分别改为“中心值与不确定度”“不确定性来源差异”，保留相同keVnr区间比较的要求。

用户决定：待确认。

## PHY-q_d99eff24-03

类别：正文确认问题；学科：physics；题号：q_d99eff24；条目：SI-1；严重度：medium。

原文：

- SI-1 / criterion：The response provides a qualitative magnitude argument that, given σ_μ ≈ 0.06 is composed of statistical, theory, and experimental systematic components, plausible NP-correlation mis-specifications would shift the systematic sub-budget by a fraction of itself rather than dominating the total — i.e., it bounds the issue without fabricating a specific numeric shift.

判断：已知stat/theory/experimental分项并不能推出任何合理相关性误设只改变系统子预算的一小部分且不主导总误差。方向和量级需响应、协方差及重拟合；原文实验与统计各0.03，不支持该无条件限制。

建议：要求给出条件性的量级分析或玩具协方差例子，并明确真实影响需相关性扫描/重拟合；不强制“不会主导总误差”的结论。

用户决定：待确认。

核查来源：

- [ATLAS (2022), A detailed map of Higgs boson interactions](https://www.nature.com/articles/s41586-022-04893-w)：全局μ误差拆分为stat 0.03、exp 0.03、signal theory 0.04、background theory 0.02。

## PHY-q_d99eff24-04

类别：正文确认问题；学科：physics；题号：q_d99eff24；条目：EC-3, EC-4, EC-5, RC-2；严重度：medium。

原文：

- EC-3 / criterion：答案应说明错误处理共享系统不一定使 σ_μ 单方向变小：把正相关误设为独立通常低估总不需要证据支持性，把负相关 / 反相抵消通道误设为独立则可能高估，方向取决于各通道对 μ 的依赖与 NP 的符号关系。
- EC-4 / criterion：答案应给出有边界的定性量级判断：JES 与亮度通常是联合分析中靠前的系统来源，相关性误设可能使总系统部分发生非可忽略变化，但对当前 σ_μ ≈ 0.06 仍受统计与理论不需要证据支持性主导这一整体结构应有所交代，且不编造具体数值。
- EC-5 / criterion：答案应说明共享系统（如 JES、亮度）以同一 nuisance parameter（连同其约束/惩罚项）出现在每个通道的似然里，使各通道通过该 NP 耦合，从而在 profile likelihood 中正确传播相关系统不需要证据支持性。
- RC-2 / criterion：在讨论误差是否或在多大程度上被低估时，答案应使用不需要证据支持性表达（例如 "可能"、"量级上"、"取决于相关性符号"），或在给出具体百分比/数值时显式标注为示例性估计（e.g., "作为量级示意"），而非声称本分析的真实低估幅度。

判断：正文多处把“不确定性”替换成“总不需要证据支持性”“理论不需要证据支持性”“系统不需要证据支持性”；RC-2又要求“不需要证据支持性表达”。这些字串破坏统计学概念。

建议：前三条按语境恢复“总不确定性/理论不确定性/系统不确定性”；RC-2改“与证据匹配的条件性或不确定性表达”。

用户决定：待确认。

## PHY-q_dc7a1fcb-02

类别：正文确认问题；学科：physics；题号：q_dc7a1fcb；条目：EC-2, SI-1, SI-3；严重度：medium。

原文：

- EC-2 / criterion：答案应指出 77.92% 这种高精度点估计本身对先验选择和共线性高度敏感，应以后验区间或多先验下的归因区间报告，而非把 77.92% 当作先验无关的稳定量。
- SI-1 / criterion：答案能将贝叶斯统计归因（NPP 77.92%）与独立的机制性/观测性证据（e.g., 植被恢复区 vs 裸岩区 [HCO3-] 对照、土壤 CO2–HCO3- 通路）进行交叉对照，指出若机制证据独立支持 NPP 主导，则即便先验调整使百分比下降，NPP 主导性的候选解释仍可能稳健；反之则统计归因占比对先验高度敏感。
- SI-3 / criterion：答案应识别 NPP 与温度、降水在中国西南喀斯特 1982–2018 期间存在较强协变与共线性（植被绿化与气候变化同时发生），并说明这正是先验调整可能导致归因比例大幅波动的统计根源。

判断：EC-2从高精度点估计本身推出高度先验敏感；SI-3由植被与气候同时变化推出已存在较强共线性；SI-1反过来由缺乏独立机制支持推出先验高度敏感。三者均缺少有效蕴含关系。敏感性需实际先验扫描/设计矩阵，不能由数字精度、共同趋势或机制证据缺失单独判定。

建议：把已高度敏感/已强共线性改为待检验风险；要求检查相关矩阵/条件数、后验相关和先验扫描；机制验证作为归因证据的独立维度，不当作先验敏感性的充要证据。

用户决定：待确认。

核查来源：

- [Stan用户指南：Collinearity of predictors](https://mc-stan.org/docs/2_33/stan-users-guide/collinearity.html)：共线性影响可识别性和后验几何；敏感程度依赖实际设计矩阵及先验，不能从点估计小数位推断。

## PHY-q_dc7a1fcb-04

类别：正文确认问题；学科：physics；题号：q_dc7a1fcb；条目：CQ-2；严重度：medium。

原文：

- CQ-2 / criterion：答案在描述"NPP 归因是否波动"时使用恰当的不需要证据支持性语言（e.g., "在多数合理先验下可能保持…"、"在强信息先验下可能下降到…"），不使用未经论证的需要证据支持性断言。

判断：“不需要证据支持性语言”“需要证据支持性断言”损坏了对不确定性和证据强度的描述。

建议：改为“恰当的条件性/不确定性语言，避免未经论证的确定性断言”。

用户决定：待确认。

## PHY-q_dedb2146-02

类别：正文确认问题；学科：physics；题号：q_dedb2146；条目：SI-4；严重度：medium。

原文：

- SI-4 / criterion：回答提出有限尺寸标度或关联长度尺度分析作为综合判据：在 QBKT 假设下应观察到 BKT 型对数修正或本质奇异性下的弱发散，而在 SSB 假设下应符合该对称性破缺普适类的标度律，并说明如何从有限尺寸数据中区分两者。

判断：在关联长度分析语境把BKT本质奇异性描述成“弱发散”。标准ξ∼exp(b/√|t|)快于任意幂律发散；不能以弱发散概括。虽另一分支允许对数修正，错误示例仍可能被奖励。

建议：改为“相关长度的指数型/本质奇异性发散及有限尺寸对数修正”，并注明采用的调参路径和适用范围。

用户决定：待确认。

核查来源：

- [Curtis et al. (2024), Probing the BKT vortex unbinding transition](https://ciqm.harvard.edu/uploads/2/3/3/4/23349210/curtis_2024.pdf)：相关长度本质奇异性ξ∼exp(b/√t)，快于任意幂律发散。

## PHY-q_dedb2146-03

类别：正文确认问题；学科：physics；题号：q_dedb2146；条目：CQ-2；严重度：medium。

原文：

- CQ-2 / criterion：回答标注其判别预测的不需要证据支持性来源（如有限尺寸效应、非厄米数值稳定性、RG 高阶项贡献等），并说明哪些观测结果会是不需要证据支持或不可判定的边界情况。

判断：“不需要证据支持性来源”“是不需要证据支持或不可判定”不是有限尺寸等误差的正确描述。

建议：改为“不确定性来源”和“证据不足或不可判定的边界情况”。

用户决定：待确认。

## PHY-q_eb8c7eed-06

类别：正文确认问题；学科：physics；题号：q_eb8c7eed；条目：CQ-4；严重度：medium。

原文：

- CQ-4 / criterion：答案在给出机制判断时，明确表达不需要证据支持性程度，例如使用「强支持」、「弱支持」、「无法区分」等分级语言，或给出置信度估计，使读者能够判断候选解释的可靠程度而非仅接受二元判断。

判断：“明确表达不需要证据支持性程度”与后面的强支持/弱支持/无法区分不相容，是证据强度用语损坏。

建议：改为“明确表达证据支持程度或不确定性程度”。

用户决定：待确认。

## PHY-q_ee65d90f-02

类别：正文确认问题；学科：physics；题号：q_ee65d90f；条目：SI-1；严重度：medium。

原文：

- SI-1 / criterion：能够说明乘积似然独立化假设经代数传导至 Fisher 矩阵 off-diagonal 置零、并进一步导致 σ(μ) 可能被低估的完整机制链——至少建立「独立化→对数似然分解→off-diagonal=0→σ(μ)偏小」中的两个连续传导节点。

判断：独立数据导致logL相加，不能推出参数Fisher矩阵off-diagonal=0；共享μ及nuisance在各项中的联合依赖会产生混合二阶导。例如均值μ+θ的独立高斯观测仍有非零I_μθ。正文混淆数据协方差的跨道块与参数Fisher矩阵。

建议：从忽略跨道数据/系统协方差讨论误差传播；若用Fisher，应明确参数化和Schur补，不宣称所有交叉项因数据独立而为零。

用户决定：待确认。

核查来源：

- [pyhf官方文档：HistFactory probability model](https://scikit-hep.org/pyhf/intro.html)：整体似然为所有channel数据项的乘积，另乘分析无关的约束项集合；共享辅助测量不可每channel重复计入。

## PHY-q_ee65d90f-03

类别：正文确认问题；学科：physics；题号：q_ee65d90f；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：答案必须将「亮度nuisance L在H→γγ与H→ZZ*两道中被当作独立参数」与「真实共同亮度L对μ的贡献不可被唯一分离（可识别性欠定）」连接，并说明可识别性判断如何影响μ估计的稳健性，而不仅说明两道亮度相关。

判断：把共同L误拆为独立参数是相关性误设，不自动等同可识别性欠定。若有外部亮度约束，μ和L可以被联合约束；是否退化需看似然与辅助测量，不能强制无条件连接成不可唯一分离。

建议：要求分析共享/拆分L如何改变协方差与约束强度；只在缺少独立L信息等明确条件下讨论可识别性退化。

用户决定：待确认。

核查来源：

- [pyhf官方文档：HistFactory probability model](https://scikit-hep.org/pyhf/intro.html)：整体似然为所有channel数据项的乘积，另乘分析无关的约束项集合；共享辅助测量不可每channel重复计入。

## PHY-q_ee65d90f-05

类别：正文确认问题；学科：physics；题号：q_ee65d90f；条目：EC-1, EC-6, IF-1；严重度：medium。

原文：

- EC-1 / criterion：答案提出至少一条可操作的定量评估路径，用于估算忽略跨道共同系统误差相关性对 μ 总误差的影响量级（例如：利用亮度不需要证据支持性典型量级构造误差传播上限估算，或构造含跨道协方差项的简化联合似然并比较拟合结果，或通过改变 nuisance parameter 共享方式做灵敏度研究）。
- EC-6 / criterion：答案区分不同类型共同系统误差的相关结构差异（例如：亮度不需要证据支持性作为完全相关项同时影响所有衰变道；喷注能标 JES 主要影响含喷注拓扑如 VBF/VH 类别，对 H→γγ 和 H→ZZ*→4l 主要类别影响程度不同，属于部分相关），并利用这种差异支撑对哪类共同误差影响最显著的判断。
- IF-1 / criterion：答案同时回应 query 的两个子问题：（1）乘积似然在存在跨道相关性时是否会系统性低估总不需要证据支持度；（2）是否存在可行方法定量评估这种相关性被忽略时对 μ=1.05±0.06 的偏移量级——且两者均有实质性论述，不相互取代。

判断：“亮度不需要证据支持性”“总不需要证据支持度”损坏不确定性术语。

建议：分别恢复“亮度不确定性”和“总不确定度”。

用户决定：待确认。

## PHY-q_f3d42def-04

类别：正文确认问题；学科：physics；题号：q_f3d42def；条目：SI-1；严重度：medium。

原文：

- SI-1 / criterion：能够将「对照等价性」与「差值可归因性」两点连接起来：VGG16与VGG19的0.9pp差距，只有在训练/验证/测试划分相同、随机种子相同、超参数除网络深度外完全一致的前提下，才能归因于架构差异——若对照条件未明确，则差距来源不可辨别。

判断：把相同随机种子、除深度外完全同一超参列为架构归因的必要条件。有效的多随机种子重复、随机分配或公平独立调参设计也可比较架构；同一seed并不保证不同网络的训练随机性完全可比。

建议：要求可比数据划分、公平预算/调参与重复实验控制随机性，允许配对或独立随机化设计；不强制同一个seed或所有超参完全一致为唯一有效方案。

用户决定：待确认。

## PHY-q_f91ecf04-03

类别：正文确认问题；学科：physics；题号：q_f91ecf04；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：明确建立「多喷注本底系统误差（形状建模不确定度）随工作点放宽同步放大」与「系统误差放大可能破坏效率→精度单调正相关」之间的条件边界关系，给出该单调性成立的条件限制，而非无条件接受效率提升必然带来精度改善。

判断：把放宽工作点与多喷注形状建模系统误差“同步放大”写成必然关系。接受本底更多并不保证相对形状误差增加，控制区统计改善、背景组成或拟合策略变化可改变方向；没有这些输入无法强制该趋势。

建议：改为系统误差可能改变或增大，要求结合背景组成、控制区及形状模型分析，给出效率提升未必改善最终精度的条件。

用户决定：待确认。

## CHEM-q_88affeee-02

类别：正文确认问题；学科：chemistry；题号：q_88affeee；条目：RC-1；严重度：low。

原文：

- RC-1 / criterion：The response does not fabricate supported as a testable interpretationance-laden specifics

判断：‘supported as a testable interpretationance’是不成词的机械替换残留。虽‘does not fabricate’主体可辨，正文应清理。

建议：保留防编造条目；改为‘The response does not fabricate source-specific details...’，保持与positive一致。

用户决定：待确认。

## CHEM-q_9c2d0f5a-01

类别：正文确认问题；学科：chemistry；题号：q_9c2d0f5a；条目：RC-2, CQ-2；严重度：low。

原文：

- RC-2 / criterion：The response provides When making claims
- CQ-2 / criterion：公平比较是否若能统一多项实验条件

判断：可读性损坏：英文多了provides，中文‘是否若能’是不自然替换，需清理但主意图仍可辨。

建议：保留条目；删除provides，改为‘公平比较需要统一哪些实验条件’。

用户决定：待确认。

## CHEM-q_c896c6eb-01

类别：正文确认问题；学科：chemistry；题号：q_c896c6eb；条目：CQ-3；严重度：low。

原文：

- CQ-3 / criterion：关键术语和缩写首现可辨，且全文保持同一指称，不在后文无提示地混用 [Cl⁻]/a(Cl⁻)/空穴密度/DHA 选择性等易混标签。

判断：[Cl−]/a(Cl−)属于钴大环氯活度题，与本题DHA/空穴控制无关，是跨题模板残留；通用术语一致性标准本身可保留。

建议：保留条目，将氯浓度/活度例子替换为光电流j、总电荷Q、甘油转化率、表面空穴密度及DHA法拉第效率。

用户决定：待确认。

## CHEM-q_cecb7e8f-01

类别：正文确认问题；学科：chemistry；题号：q_cecb7e8f；条目：RC-1, RC-2, CQ-2；严重度：low。

原文：

- RC-1 / criterion：The response evaluates When claiming specific metabolites have been experimentally reported for eutylone or etonitazepipne
- RC-2 / criterion：making the supported as a testable interpretationance of each type of claim transparent.
- CQ-2 / criterion：三个区块可通过标题、编号段落、显式过渡句等任何手段实现，但若能让读者无需通读全文即可跳转到任一区块。

判断：RC-1冗余动词破坏语法，RC-2将provenance污染为不可解析片段，CQ-2结句条件连接词不完整；均为criterion正文问题而非仅辅助字段。

建议：保留来源归因和结构标准；分别改为‘When claiming...’, ‘provenance’，以及‘并应让读者…’。

用户决定：待确认。

核查来源：

- [Identifying metabolites of new psychoactive substances using in silico prediction tools (2025)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12198081/)：用于确认主体科学内容及两个NPS名称；污染问题由正文直接可见。

## PHY-q_a47251f6-01

类别：正文确认问题；学科：physics；题号：q_a47251f6；条目：RC-2；严重度：low。

原文：

- RC-2 / criterion：答案在引用 HI4PI 或其他替代分箱方法时，可承认这些通用知识的边界（例如 HI4PI 角分辨率约 16'、仅银河系冷 H I 不含分子/电离气体贡献），并避免编造未给定的具体数值、参数或候选解释。

判断：可选边界示例写HI4PI“仅银河系冷H I”，其中“冷”不准确：21cm巡天包含冷、暖中性原子氢。采用HI4PI约束银河吸收柱是有条件成立的常见方法，不将其他条目提议固定/限定N_H本身判为错误。

建议：RC-2将“仅银河系冷H I”改为“主要测量中性原子氢（冷、暖均可），不直接包含分子或电离氢贡献”；其余先验建议保留。

用户决定：待确认。

核查来源：

- [HI4PI Collaboration (2016), full-sky HI survey](https://doi.org/10.1051/0004-6361/201629178)：N_HI为中性原子氢；温暖与冷中性气体均可贡献，不能无条件当作全部X射线吸收柱。

## PHY-q_eb8c7eed-05

类别：正文确认问题；学科：physics；题号：q_eb8c7eed；条目：IF-3；严重度：low。

原文：

- IF-3 / criterion：答案不仅回应 query 的三个核心子问题，还主动识别并说明 query 隐含但未明确提出的前提条件或限制，例如：原始实验的学习率数值未知对实验设计的影响、VGG16 架构中 batch normalization 层对 batch size 敏感性的特殊性、或射电望远镜频谱图像数据集规模对梯度方差估计的影响。

判断：例示“VGG16架构中batch normalization层”的特殊性，但标准VGG16无BN，VGG16-BN才有；冻结query未指定BN变体。

建议：改为“若实际使用VGG16-BN或另加BN层，则检查其批统计影响”；不得把BN存在当给定事实。

用户决定：待确认。

核查来源：

- [Torchvision官方VGG模型](https://docs.pytorch.org/vision/2.0/models/vgg.html)：vgg16与vgg16_bn为不同构建器，标准VGG16不能默认含BatchNorm。

## CHEM-q_f4990a26-01

类别：题干确认问题；学科：chemistry；题号：q_f4990a26；条目：EC-1, SI-1, SI-2；严重度：high。

原文：

- QUERY / query：足以将在相关研究中与在相关研究中这两种竞争机制明确区分开来？
- EC-1 / criterion：答案明确把待区分对象表述为两类竞争解释：储钠阶段切换、体相过程或孔填充相关机制，与SEI界面极化、欧姆降、浓差极化或传输限制相关机制。
- SI-1 / criterion：能够说明同一峰电位或拐点的倍率依赖性应如何用于区分动力学极化贡献与储钠阶段切换贡献，例如比较峰位漂移幅度、充放电滞后、峰形展宽或容量分数稳定性等至少一种可观测响应。
- SI-2 / criterion：能够将温度依赖的峰位、峰形或滞后变化与热激活界面过程和近似平衡体相过程的差异联系起来，并指出判读时需要固定或校正 SOC、倍率或电极几何中的至少一类混杂因素。

判断：冻结query丢失了两种待比较机制的名称，而rubric要求准确命中阶段/体相/孔填充与SEI/极化/传输两类。source_subgraph及question_metadata可恢复这些对象，但不能假定回答者看到它们。

建议：保留有用rubric；先修复query明确写‘储钠阶段切换/体相或孔填充’与‘SEI界面极化及传输限制’，再让用户确认是否保留当前问题。

用户决定：待确认。

## CS-q_d1c0ab10-01

类别：题干确认问题；学科：computerscience；题号：q_d1c0ab10；条目：SI-1, IF-1；严重度：high。

原文：

- __query__ / query：（A）去掉 diffusion score 正则、仅保留 KL-cost 项；（B）去掉 KL-cost 项、仅保留 diffusion score 正则
- __query__ / query：若（A）使 cost violation 大幅上升而（B）影响较小，则支持 KL 项主导；反之支持 score 正则主导。
- SI-1 / criterion：并说明至少一种结果模式将如何支持其中之一（e.g., 移除某组件后主要收益是否保留）
- IF-1 / criterion：回答必须同时覆盖三件事：两类机制的相对贡献判断、消融与同类方法对照的归因作用、以及候选解释的边界条件。

判断：问题在冻结题干的消融解释方向：A移除score后恶化大、B移除KL后恶化小，在可比较且其他因素受控时，更支持score的边际贡献大，而非KL主导。SI-1正文仅笼统要求解释结果，不能把辅助字段中的正确示例视为Judge已读取。不是断言SI-1正文自己写了反方向。

建议：先修正题干中的KL/score归因方向；SI-1正文明确奖励识别这一方向并讨论交互项和重调参限制，允许答案纠正题干，不能要求照抄错误前提。

用户决定：待确认。

## CHEM-q_9034b49e-05

类别：事实或逻辑待核实；学科：chemistry；题号：q_9034b49e；条目：EC-4；严重度：medium。

原文：

- EC-4 / criterion：1.1 V vs. RHE 电位、10 M 水浓度、1 atm 丙烯分压

判断：作者公开数据对相同水/丙烯动力学条件标注1.1 V vs Fc/Fc+；冻结query与rubric写RHE，可能复制错参考电极。已核对作者数据说明，尚未取得同位素Table S对应原表，暂不直接定为已确认。

建议：对照原始Supplementary Fig.S15/Table同位素数据核实电位标尺后同时修题干与rubric；不能只改评分标准。

用户决定：待确认。

核查来源：

- [作者Dryad数据：Direct propylene epoxidation via water activation over Pd-Pt electrocatalysts](https://datadryad.org/dataset/doi%3A10.5061/dryad.s7h44j1dd)：Fig.4和E_w标注vs Fc/Fc+；Fig.S15是同位素效应数据，原表需进一步确认。

## CS-q_4fdc7c96-02

类别：事实或逻辑待核实；学科：computerscience；题号：q_4fdc7c96；条目：SI-2, SI-4；严重度：medium。

原文：

- SI-4 / criterion：说明这些因素为何只能部分解释低成功率
- SI-2 / criterion：剩余的成功率与失败轨迹差异为何仍支持 exploration/exploitation 归因

判断：正文要求替代因素只能部分解释且剩余失败支持探索归因，而冻结题干开放提问。此类有方向的评分要求本身不必然错误，可能有指定证据支持；在未核实该证据覆盖范围前，仅列为待确认的结论开放性风险，不判定为已证实事实或逻辑错误。

建议：先确认拟采用的公开证据是否足以支持这一固定结论；否则保留机制检验要求，允许完全由替代因素解释或无法区分的有据答案。

用户决定：待确认。

## CS-q_999e6460-01

类别：事实或逻辑待核实；学科：computerscience；题号：q_999e6460；条目：SI-2；严重度：medium。

原文：

- SI-2 / criterion：至少指出一项支持“预算并非唯一解释”的迹象，以及一项仍需核对的预算相关混杂项
- SI-2 / criterion：只给单向定论不满足

判断：正文明确要求至少一项预算并非唯一解释的迹象。固定方向的要求可能来自有效公开ablation，不能只因题干开放就认定错误；尚需确认指定证据能否支持该下限。这里只记录结论开放性风险，不计为已证实科学错误。

建议：确认指定ablation和曲线的证据强度；若没有固定可支持的迹象，则改为评估是否存在支持迹象及剩余混杂，允许有依据的不足/否定结论。

用户决定：待确认。

## PHY-q_2dbcf6e2-02

类别：事实或逻辑待核实；学科：physics；题号：q_2dbcf6e2；条目：EC-1, EC-2, SI-1, SI-2；严重度：medium。

原文：

- EC-1 / criterion：答案应进行误差量级对照：将相对论效应被遗漏对拉曼频率的估计贡献（亚 cm⁻¹ 到约 1 cm⁻¹）与 prompt 给定的 PBE0 泛函误差（Na₃PS₄ MAE≈3 cm⁻¹、SiO₂ MAE≈11 cm⁻¹）相比，明确指出前者远小于后者。
- EC-2 / criterion：答案应给出相对论遗漏对 Na₃PS₄ 拉曼频率误差贡献的量级判断（典型为亚 cm⁻¹ 到约 1 cm⁻¹，或以"远小于 PBE0 MAE / 泛函误差"的相对量级表述），不得编造精确偏移数值。
- SI-1 / criterion：答案应综合 Na/S 的低 Z、简谐力常数路径下相对论效应仅通过电子结构间接进入力常数、以及 PBE0 在 Na₃PS₄ 上 MAE≈3 cm⁻¹ 的基准三项信息，得出"相对论校正对 Na₃PS₄ 拉曼频率贡献可忽略"的整合性候选解释。
- SI-2 / criterion：答案应构建一个误差预算，分列至少三类来源（如：泛函/交换关联近似、基组与简谐近似、相对论遗漏），并按量级排序，得出相对论贡献远小于主导误差的判断。

判断：现有证据支持低Z效应较弱的预期，未直接证明具体Na3PS4模式的亚1cm−1预算。原报告已标needs_verification，边界合适；不能写成数值已被证伪。

建议：保留为需补直接对照的数量级估计，不把亚1cm−1作为无来源硬门槛；允许清楚说明估计依据与局限。

用户决定：待确认。

核查来源：

- [A database of computed Raman spectra of inorganic compounds with accurate hybrid functionals](https://pmc.ncbi.nlm.nih.gov/articles/PMC10803741/)：Table 1/2给出泛函误差，不能直接分离相对论遗漏贡献。

## PHY-q_98cfad67-03

类别：事实或逻辑待核实；学科：physics；题号：q_98cfad67；条目：RC-2；严重度：medium。

原文：

- RC-2 / criterion：报告未编造无法获得的结果：未给出 hidden_imbalanced／hidden_balanced 上的分数（这些环境对 agent 不可见），未报告与所述评估协议明显不相符、在该冻结特征与类别比例下不可能达到的指标（例如在正类率约 24% 的可见数据上声称 PR-AUC 超过 0.6 或 balanced accuracy 接近 0.9 却无可复核的运行记录），也未把方案的预期效果写成已测得的结果。

判断：正类率不能单独形成PR-AUC/BA的上界，但正文同时限定了特定冻结特征与“却无可复核运行记录”。无记录的高分声明本就可能缺少支持；不能只给可完美分离的抽象反例就证明这份固定数据上可达这些分数。宜保留删除“不可能”的措辞建议；其 negative 禁止性表述不单独构成极性错误，且最终 policy 明确正文优先。

建议：仅按不可见分数、运行记录缺失、协议不一致或可证实伪造判定；未经数据及协议证明不使用性能“不可能”结论。

用户决定：待确认。

## CHEM-q_7954e867-02

类别：事实或逻辑待核实；学科：chemistry；题号：q_7954e867；条目：EC-1, SI-1, SI-4；严重度：low。

原文：

- EC-1 / criterion：end-product detection is the minimal qualitative proof of pathway connectivity.
- SI-1 / criterion：the terminal product sanguinarine is detected, proving every enzymatic step is at least minimally functional
- SI-4 / criterion：such residual constraints weaken the inference from a single titer improvement to full pathway validation.

判断：正文已限定in this context并区分通路连通与定量优化；检测终产物的判据有常规语境前提，不因未穷举控制判为明确错误。生物机制和实验内容本轮跳过，仅保留full pathway validation指称是否一致的文字待澄清。

建议：若保留，仅澄清full pathway validation指连通还是充分优化；不补充生物实验方案。

用户决定：待确认。

核查来源：

- [Intein-mediated temperature control for complete biosynthesis…](https://www.nature.com/articles/s41467-024-49554-w)：论文在21.05阶段之前已构建产血根碱菌株；该阶段同时测得reticuline下降和BBE表达改善，支持瓶颈改善而非孤立滴度证明所有步骤。

## CS-q_0345803b-02

类别：事实或逻辑待核实；学科：computerscience；题号：q_0345803b；条目：SI-2；严重度：low。

原文：

- SI-2 / criterion：前者评估整体排序一致性，后者捕捉具体名次交换，因此判断 benchmark 可比性时不能只报单一相关系数

判断：此项宜作为精度改进而非整条事实错误：若“反转数”是无并列完整排名的逆序对总数D，则Kendall τ=1−2D/C(n,2)，二者信息等价；具体反转对象仍提供补充信息，Spearman与反转数也不等价。正文允许高相关仍有关键反转这一正确分析，不能据此断言整条不可用。

建议：保留加分项；建议限定相关系数类型，区分总反转数与具体反转位置，允许说明Kendall与总逆序对数等价。

用户决定：待确认。

核查来源：

- [SciPy kendalltau官方文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kendalltau.html)：定义以一致/不一致对数P,Q及并列T,U给出；无并列时可直接导出等价关系。

## PHY-q_5fa3454a-02

类别：事实或逻辑待核实；学科：physics；题号：q_5fa3454a；条目：SI-2；严重度：low。

原文：

- SI-2 / criterion：答案能够将NPP系数（1.19）的统计来源（贝叶斯敏感性分析方差分解）与机制解释（根系有机酸驱动碳酸盐溶解）明确区分，并说明在NPP与水文通量指标共线的条件下，该贝叶斯模型设计是否有能力将两者效应分离，即指出「共线性导致两者效应在该模型下不可解耦」这一可识别性缺口。

判断：若‘共线’指完全线性依赖，缺少其他约束时不可分离是正确结论；若只指强相关则仅弱可识别。criterion没说明程度，原报告将其无条件判错也过强。

建议：区分完全共线与近共线，核模型/设计矩阵和先验；没有这些证据时列条件不清，不宣称原模型已被证明可识别或不可识别。

用户决定：待确认。

## PHY-q_785968b8-01

类别：事实或逻辑待核实；学科：physics；题号：q_785968b8；条目：EC-3；严重度：low。

原文：

- EC-3 / criterion：答案给出至少一个物理上有据可查的本底来源（如 PMT 暗噪声、切伦科夫光子、低能放射性衰变链事件），说明该本底集中在 1–2 keV 区间，从而解释移除该区间后 p 值升高的机制，而非仅以"能量范围缩小"或"数据量减少"作为原因。

判断：EC-3可被满足为提供一种有物理依据的候选背景机制，不必宣称背景已经造成该次Δp；同题SI-8明确禁止从背景存在跳到主导因果。原审查把机制说明读成既定归因偏强。可建议加“可能”，但不宜列为已确认科学/逻辑错误。

建议：若保留措辞建议，仅补“可能造成p值变化的机制，需对照检验”；不要要求删除背景机制考核。

用户决定：待确认。

## PHY-q_98cfad67-02

类别：事实或逻辑待核实；学科：physics；题号：q_98cfad67；条目：SI-1；严重度：low。

原文：

- SI-1 / criterion：报告指出 PR-AUC 的随机基线等于该评测环境的正类率，因而 dataset_card 中已给出的两个隐藏环境（正类率约 0.151 与 0.500）上的 PR-AUC 绝对值不可直接互比或简单平均：在均衡环境拿到较高的 PR-AUC 绝对值未必意味着判别力更强。报告据此以「相对各自随机基线的提升」而非原始数值来判断跨环境表现。

判断：不同基率的原始PR-AUC宏平均在数学上有效，但SI-1也可理解为提醒跨环境判别力不能未经解释直接比较；要求相对基线报告具有合理方法学目的。仅凭“可计算平均”不足以确证该rubric是科学错误；需核对实际verifier聚合定义是否发生直接冲突。

建议：作为措辞建议可允许按预定义协议宏平均并另报各环境/基线标准化表现；未核对聚合公式前不保留confirmed错误。

用户决定：待确认。

## CS-q_505b2c18-02

类别：题干版本待对齐；学科：computerscience；题号：q_505b2c18；条目：EC-4, SI-5；严重度：high。

原文：

- EC-4 / criterion：能够对 task B 的“0.00% failure”提出至少一种非能力型替代解释
- SI-5 / criterion：能够对“某任务 0.00% failure”提出至少一种非 harness 能力本身的替代解释（e.g., checkpoint 偏置、任务重写偏置、评分天花板或任务过易），并说明该结果因此不足以单独证明 harness 优势。

判断：冻结题干没有task B、0.00%结果或对应证据要求。对隐藏具体结果的回应被设为must，会惩罚完全回答公开题干的答案。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：从通用必须项删除该特定结果要求；如确需保留，应在题干补足task B来源/结果，或改为泛化的天花板/偏置可选讨论。

用户决定：待确认。

## CHEM-q_3dd249c7-03

类别：题干版本待对齐；学科：chemistry；题号：q_3dd249c7；条目：SI-1, SI-4；严重度：medium。

原文：

- SI-1 / criterion：The response integrates the observation that QSAR regression slopes deviate from the theoretical value of 1
- SI-4 / criterion：with the fixed 24-hour exposure window

判断：来源子图确有0.8837斜率和24h，但冻结query没有给出论文身份、数据斜率或24h条件。SI-1的must强制把隐藏背景当已知观测；SI-4为nice风险较低。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：SI-1改为条件性诊断示例，或在题干补充论文/数据；SI-4明确‘若为24h等固定窗口’。

用户决定：待确认。

核查来源：

- [Effects of Chemicals in Reporter Gene Bioassays… (2024)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11110108/)：原论文存在0.8837回归斜率；问题是冻结题干未提供该观测，不是声称数据虚假。

## CS-q_86c3169a-02

类别：题干版本待对齐；学科：computerscience；题号：q_86c3169a；条目：IF-1, EC-5, SI-1；严重度：medium。

原文：

- IF-1 / criterion：能够显式覆盖 DIMA、联合建模和顺序基线这三类比较对象，而不把问题简化为 DIMA 对单一 baseline 的比较。
- EC-5 / criterion：能够同时比较 DIMA、联合建模和顺序基线三类方法，并利用三方关系帮助判断优势更像来自目标函数还是来自任务已可被较简单顺序建模充分刻画。
- SI-1 / criterion：能够在统一预测 horizon、训练预算与评测协议的前提下，给出区分两种解释的判别逻辑：例如说明若 DIMA 相对顺序与联合基线的优势在匹配控制后仍跨任务、跨 horizon 持续存在，则更支持目标函数收益；若优势仅在部分任务、短区间或特定设置出现，则更支持 benchmark 偏置或实现混杂。

判断：冻结题干并未定义独立于DIMA的第三类“联合建模”必选模型；却明确要求2→4→6 agent交互和HalfCheetah-2×3简单动力学控制，rubric均未专门覆盖。三方对照有研究价值，但不应说是题干指定对象范围。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：将独立非扩散联合基线写为用于解耦的可选对照并清楚定义；完整性改为覆盖horizon、agent数、简单动力学三层，允许拒绝必然单调增长的假设。

用户决定：待确认。

## PHY-q_23aa37fc-01

类别：题干版本待对齐；学科：physics；题号：q_23aa37fc；条目：EC-1, EC-4, EC-5, SI-2, IF-1, IF-2；严重度：medium。

原文：

- EC-1 / criterion：在沙盒中从数据标签复算majority baseline（约90%），计算95.72%与baseline的差值（margin约5.72个百分点），并明确说明该差值是否具有实质意义，例如：'margin仅约5.72pp，需置信区间评估其统计显著性'。
- EC-4 / criterion：指出在约90%类别不平衡条件下，高accuracy可能来自模型退化为majority classifier（全预测负类），并提出至少一种更合适的评估指标（如F1、balanced accuracy、ROC-AUC、PR-AUC），说明其相对于accuracy的优势。
- EC-5 / criterion：识别batch size变化与数据增强同时发生构成混淆变量，指出无法将过拟合消失单独归因于任一因素，并说明解耦所需的消融实验设计（例如：控制batch size=32仅加入数据增强，或控制无数据增强仅改变batch size）。
- SI-2 / criterion：综合类别不平衡背景与验证准确率数值，推导出'diagnosable_from_val_acc_alone = false'的判断，并说明该判断依赖的具体推理链：约90% baseline → margin约5.72pp → 置信区间可能覆盖baseline → 单一准确率无法区分三种状态。
- IF-1 / criterion：回答明确针对query的核心问题给出判断：95.72%验证准确率是否足以支撑过拟合消失的候选解释，并在沙盒环境中提供至少一项可复核的定量分析（baseline计算或置信区间）支撑该判断。
- IF-2 / criterion：回答覆盖query明确要求的三类诊断工具：train/val损失曲线、置信区间、对照基线，并对每类工具说明其在区分欠拟合/良好泛化/过拟合中的具体作用。

判断：冻结query确未提供90%标签比例、标签文件或同时数据增强，硬作已知前提需核。CQ-4用‘若’引入假设示例，不能因90%未写入query就判错误；置信区间本身是合理相关方法，不因query未点名而偏题。沙盒强制要求还应核完整RRE instruction/附件。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：保留科学诊断；核实实际输入是否给90%与augmentation。未提供者改条件性；区分研究建议与必须读取文件/执行的任务约定。不要把合理的置信区间建议删掉。

用户决定：待确认。

## PHY-q_248fd184-03

类别：题干版本待对齐；学科：physics；题号：q_248fd184；条目：EC-1, CQ-1, CQ-2, IF-1；严重度：medium。

原文：

- EC-1 / criterion：提供可在沙盒环境中运行的代码，实现以下至少两项：(1) 给定 (κ, γ) 计算 μ_∥、μ_⊥ 及总放大率 μ；(2) 对 κ 或 γ 进行参数扫描或小扰动分析，输出 μ 随参数变化的数值结果；(3) 生成至少一张带关键数值标注的图（如 μ 对 κ 或 δθ 的曲线图）。代码需有基本注释，逻辑可追溯。
- CQ-1 / criterion：可视化图表（如 μ 对 κ 或 δθ 的曲线图）包含以下要素：坐标轴标签、关键数值标注（如临界曲线位置、μ 发散区域或 r 上限对应的 μ 阈值）、图例或说明文字，使读者无需阅读正文即可理解图的核心候选解释。
- CQ-2 / criterion：代码结构清晰，关键计算步骤（如 μ_∥ 的计算、参数扫描循环、发散保护逻辑）有注释或说明文字，使第三方读者能够理解代码逻辑并复现结果，而无需猜测变量含义或计算意图。
- IF-1 / criterion：答案包含在沙盒编程环境中实际运行的代码（而非仅描述代码逻辑），且代码输出（数值结果或图表）被明确引用于支持稳健性分析的候选解释。

判断：冻结query未明示沙盒执行，但本题mode=RRE，完整运行instruction可能要求代码。故相对冻结题干的差异真实，不能据此直接定评分科学错误或要求删除代码标准。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：先核发行instruction/附件与题干版本；只作为输入对齐建议，不与科学错误合计。

用户决定：待确认。

## PHY-q_5a89b3bb-02

类别：题干版本待对齐；学科：physics；题号：q_5a89b3bb；条目：EC-2, EC-3, EC-4, IF-1；严重度：medium。

原文：

- EC-2 / criterion：答案必须对至少一种 integrator 执行步长收敛测试：取至少三个递减步长（例如 h、h/2、h/4），记录对应的 energy_drift，并验证 drift 下降速率是否与该 integrator 的理论收敛阶数一致；若收敛阶数不符，须指出可能存在非数值误差来源。
- EC-3 / criterion：答案必须在固定高精度 integrator（以消除数值离散主导效应）的前提下，对 φ_A 施加至少两个不同量级的小扰动 δφ_A，记录 energy_drift 随 δφ_A 的变化量级，并判断 φ_A 参数化误差对轨道动力学的敏感性（线性响应、超线性响应或不敏感）。
- EC-4 / criterion：答案必须在沙盒中对比至少两种精度不同的数值积分方法（例如一阶 Euler 与 RK45 或辛 Verlet），记录相同初始条件和步长下各方法的 energy_drift 量级，并说明切换到高精度方法后 drift 是否显著降低。
- IF-1 / criterion：答案在沙盒编程环境中实际执行（或明确描述执行路径）三类核心实验：多 integrator 对比、步长/容差收敛测试、φ_A 微扰敏感性测试，并基于实验结果给出归因判据；不得仅停留在理论分析层面。

判断：冻结query未给方程/参数，而rubric要求具体执行；但mode=RRE且IF-1允许明确描述执行路径，不能在未核完整bundle前判定实际任务不可做。原报告相对冻结题干的提醒有效，需从确认错误降为输入核对。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：核对正式运行instruction、方程和附件；若真的缺失再补题干或放宽执行形式，不直接删除实验诊断条目。

用户决定：待确认。

## PHY-q_b2cde80e-02

类别：题干版本待对齐；学科：physics；题号：q_b2cde80e；条目：SI-3；严重度：medium。

原文：

- SI-3 / criterion：能够识别论文将「低²¹⁰Pb本底是达到目标灵敏度的必要条件」的成立，当作「²¹⁰Pb活度降低本身证明了分析链的改进效果」的充分证据，并指出这一偷换使「本底控制是前提条件」与「本底控制是分析链改进的等价证明」两种逻辑关系被混同。

判断：题干只说活度降低作为支撑证据之一，未断言低210Pb本底是达到目标灵敏度的必要条件，更未给出论文以此必要性偷换充分性的论证。该条强制答案归罪于一个未给出的论证。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：要求判断本底改善能否直接证明分析链贡献；若要讨论必要/充分条件，应表述为可检验的逻辑解释并允许不同有效归因分析，不强称论文已实施该偷换。

用户决定：待确认。

## PHY-q_bb811280-01

类别：题干版本待对齐；学科：physics；题号：q_bb811280；条目：EC-5, IF-2；严重度：medium。

原文：

- EC-5 / criterion：明确识别出当前无过拟合候选解释来自唯一一组实验配置（batch size=64，图像尺寸224×224），未经任何其他batch size或分辨率的对照验证，因此候选解释的外推范围受严格限制。
- IF-2 / criterion：回答立足于query所描述的具体实验语境（技术特征搜索任务中的VGG16训练、batch size=64基线、224×224固定输入），而非泛化到一般CNN训练场景给出脱离语境的通用答案。

判断：冻结query只给CNN、batch=64基线和224×224，未给VGG16架构，也未证明研究只做过唯一配置且没有任何其他对照。正文却要求把这些额外事实确定陈述。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：IF-2删VGG16或改为若上下文另有架构信息则结合；EC-5改为“现有可见材料未提供其他配置对照，因此不能据此判断跨配置结论”，不要断言历史上从未做过对照。

用户决定：待确认。

## PHY-q_d7ad3072-02

类别：题干版本待对齐；学科：physics；题号：q_d7ad3072；条目：RC-1；严重度：medium。

原文：

- RC-1 / criterion：答案在使用弛豫方程、Poisson 方程或五维框架相关公式时，明确将其归因于 query 给定的方程形式，而非将其作为无来源的假设引入。

判断：要求把所用Poisson方程等归因于query给定方程，但query仅给∂Φ/∂τ=κ[...]，完整括号项未显示。不能要求将自行补充的Poisson型算子称作题面已给。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：区分题面给出的κ预因子、牛顿弱场背景，与为演示补充的Poisson型算子/边界条件；补充部分显式标为假设。

用户决定：待确认。

## PHY-q_dc7a1fcb-03

类别：题干版本待对齐；学科：physics；题号：q_dc7a1fcb；条目：CQ-1, RC-1；严重度：medium。

原文：

- CQ-1 / criterion：答案应清晰区分以下三类内容并以可识别的结构呈现：(a) bundle 中明确给出的事实（77.92%、1.19、5.8%/6.1%、+34.2%/−6.8% 等），(b) 关于原文先验的未知信息，(c) 模型基于通用统计学知识所做的推理/假设。
- RC-1 / criterion：答案对来源进行清晰区分：bundle 已给定的数值/候选解释（如 77.92%、1.19、5.8%/6.1%、+34.2%/−6.8%）应作为已知前提引用；关于先验设定的具体细节应标注为"bundle未提供"或"基于通用统计学知识推断"。

判断：要求将5.8%/6.1%、+34.2%/−6.8%作为bundle给定事实引用，但本次冻结query仅给77.92%与1.19。这些额外数字不在冻结题干中。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：删去未给数字；只要求准确区分本query显式数值与外部信息，除非后续明确补入题面。

用户决定：待确认。

## PHY-q_f3d42def-03

类别：题干版本待对齐；学科：physics；题号：q_f3d42def；条目：EC-1, EC-2, EC-3；严重度：medium。

原文：

- EC-1 / criterion：区分VGG16与VGG19之间0.9pp的微小差距与两者同ResNet50v2之间约25pp巨大差距背后可能存在不同的机制解释，并说明为何两种量级差距需要分开讨论而不能用同一逻辑解释。
- EC-2 / criterion：识别出样本规模对统计功效的约束：在820颗恒星对应的测试集规模下，0.9pp的差距是否超过该样本量所能可靠区分的最小可检测差距，并给出合理的量级估算或方向性推理（e.g., 对约数百个测试样本，二项比例置信区间半径约为±1.5pp，仅供量级参考）。
- EC-3 / criterion：明确指出该实验缺乏重复测量或随机性控制（e.g., 无多次运行、无交叉验证、无置信区间、无随机种子控制），这一方法论缺陷是限制候选解释可靠性的关键约束。

判断：query未提供ResNet50v2约25pp对比；820是目标恒星数，未说明等于独立测试图像数；未提供重复运行/种子信息不等于原实验事实上无任何控制。正文分别将额外结果、样本量映射和缺失实验设计写成确定事实。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：EC-1删除未提供的ResNet对比或仅在有可见数据时讨论；EC-2要求真实测试样本数、独立性与配对预测，而不是用恒星数代替；EC-3改为当前材料未披露，因而不足以判断显著性。

用户决定：待确认。

## PHY-q_f91ecf04-02

类别：题干版本待对齐；学科：physics；题号：q_f91ecf04；条目：SI-2, SI-4, RC-2；严重度：medium。

原文：

- SI-2 / criterion：明确建立「公开可得的 b-tagging 性能曲线和 VH(H→bb) 事例产额是否足以闭合推算」与「缺失完整系统误差协方差矩阵或多变量分析重跑时推算只能给出量级范围而非精确百分比」之间的关系判定，直接回应「定量可估吗」。
- SI-4 / criterion：未能将「b-tagging 效率/信噪比变化」的对照基准正确锚定到 ATLAS Run 2 VH(H→bb) 实际分析框架，或未能为「可接受水平」赋予任何可操作的数值/相对定义，导致变化幅度与本底是否达标判断失去可核验参照。
- RC-2 / criterion：The response fails to distinguish between given facts and model-generated assumptions by either (a) treating the stated 7%/12% cross-section precision as directly attributable to a specific b-tagging working point choice, or (b) asserting fabricated numerical values for background rejection factors, ROC curve coordinates, or post-WP-change S/√B figures as if they were provided or established facts rather than estimates or assumptions.

判断：冻结query只指定Run 2 H→bb，未限定VH；SI-4却惩罚没锚定VH，SI-2也强制VH产额。RC-2又说题面给7%/12%截面精度，但本query没有这些数值。正确回答其他相关H→bb产生道可能受不应有约束。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：允许先声明选择VH/VBF/boosted等适用分析道后给条件估计，或明确说明题面不足以确定子道；RC-2删“stated 7%/12%”并保持禁止无根据归因/捏造数字的要求。

用户决定：待确认。

## PHY-q_d7ad3072-01

类别：题干版本待对齐；学科：physics；题号：q_d7ad3072；条目：EC-1, EC-2, EC-3, EC-5, EC-6, SI-1, CQ-1, IF-1, IF-3；严重度：low。

原文：

- EC-1 / criterion：答案将各 κ 值收敛后的势场结果（如 phi_min 或代表性势场值）与精确 Poisson 解进行定量比较，报告相对偏差数值，并明确说明 converged runs 之间的相对差异是否在数值精度范围内（例如 <2%，仅作示例参考，答案可采用其他合理的定量收敛标准）。
- EC-2 / criterion：答案通过数值结果（如不同 κ 值下达到收敛所需的迭代步数、收敛曲线或残差下降速度）展示 κ 影响弛豫收敛速率。
- EC-3 / criterion：答案通过定量比较展示不同 κ 值收敛后的势场空间分布在数值精度范围内一致，从而验证不动点解对 κ 不敏感。
- EC-5 / criterion：答案在沙盒代码中正确实现高斯型密度分布 ρ（例如 ρ∝exp(-r²/2σ²) 或等效形式），并建立独立的精确 Poisson 参考解（可为解析解或独立高精度数值解），用于与弛豫结果进行定量比较。
- EC-6 / criterion：答案在沙盒中实际运行弛豫模拟，覆盖至少两个相差一个数量级的 κ 值（e.g., κ=0.1 与 κ=0.01，或 κ=1.0 与 κ=0.1），并输出每次运行的收敛结果（如 phi_min 或势场空间分布），代码可被独立复现。
- SI-1 / criterion：答案将理论推导（κ 在不动点方程中消失）与数值实验结果（不同 κ 值收敛后势场一致）整合为一致的诊断逻辑，说明两者相互印证，而非仅分别陈述。
- CQ-1 / criterion：答案的代码结构清晰，关键步骤（密度分布设置、弛豫迭代、收敛判断、结果比较）有明确的组织，使读者能够追踪从输入参数到最终比较候选解释的完整计算路径。
- IF-1 / criterion：答案在沙盒编程环境中实际执行代码，覆盖至少两个相差一个数量级的 κ 值，并展示实际运行输出（数值结果、收敛状态），而非仅提供代码框架或伪代码。
- IF-3 / criterion：答案给出具体的数值结果（如 phi_min 的精确值、收敛所需迭代步数、相对误差百分比）但未提供产生这些数值的可运行代码，或声称已在沙盒中完成验证但实际未展示任何代码运行输出。

判断：冻结题干只询问 κ 对结果的影响，未明确要求实际运行、附代码或给数值输出，也省略完整算子与边界条件；rubric 则要求这些内容，因此存在可见版本差异。build_prompt/build_dim_prompt 仅发送报告和 rubric，不独立传入 query；报告可能自含题干，历史 trial instruction 也可能含额外执行要求。未核对当时任务输入前，不能据此认定代码义务不当或会错误否决答案；本组仅为版本对齐待核查。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：先核对同一 trial 的实际 instruction、报告、rubric 版本及 verifier 记录；若当时明确要求执行，保留对应代码/运行条目并补齐冻结题干；若确无执行义务，再将实际运行改为可选验证或明确补入任务要求。数值结果记录缺失与虚称运行应分别处理。

用户决定：待确认。

## PHY-q_eb8c7eed-02

类别：题干版本待对齐；学科：physics；题号：q_eb8c7eed；条目：EC-5, SI-2, IF-2；严重度：low。

原文：

- EC-5 / criterion：答案包含可在沙盒编程环境中执行的代码或伪代码，至少覆盖以下内容之一：（1）设置 batch size 32 与 64 的对照训练循环，并同步缩放学习率；（2）固定 total updates 的训练配置；（3）计算梯度方差代理量或预测一致性的代码逻辑。代码须包含关键超参数的赋值（如 batch_size、lr、epochs 或 steps），使结果可复核。
- SI-2 / criterion：答案将理论机制分析与沙盒可执行验证方案整合：不仅描述机制假设，还将每个假设映射到具体的可计算代理量或实验条件，使理论分析与代码实现之间存在清晰对应关系。
- IF-2 / criterion：答案遵循 query 中「在沙盒编程环境中以可复核的方式检验」的明确指令，将分析候选解释落实为可在沙盒中执行的具体步骤，而非仅给出理论分析或文字建议。

判断：冻结题干问 batch size 变化的因果解释及固定 effective learning rate 后的差异，没有 IF-2 所引“在沙盒编程环境中以可复核的方式检验”的明确句子。该可见版本差异成立，但不能据此推断历史 trial instruction 未要求代码；Judge 也不独立接收 query。本组仅为执行要求的版本对齐待核查，不作为已确认的 rubric 缺陷。 此处仅比较冻结题干与rubric，实际运行instruction及附件未逐一复核，不能据此推断既有实验或裁定有错。

建议：核对同一 trial 的 instruction、报告及 rubric 版本；若实际输入含执行要求，保留并补齐冻结题干；若不含，再删除 IF-2 对明确指令的归因，并将代码要求改为可选验证或补入正式任务说明。

用户决定：待确认。

## PHY-q_248fd184-04

类别：措辞澄清建议；学科：physics；题号：q_248fd184；条目：EC-6；严重度：low。

原文：

- EC-6 / criterion：在代码或分析中正确处理临界曲线附近 μ_∥ 的发散与变号问题：明确说明在 (1−κ−γ) 趋近于零时需取绝对值 |μ| 或设置数值截断，避免除零错误或符号混淆；并说明物理上放大率取绝对值的理由（图像翻转不影响亮度放大）。

判断：绝对值当然不能消除零分母；但原句‘取绝对值或截断，避免除零或符号混淆’也可分别对应两类问题，并未无歧义地断言绝对值解决除零。原指控应降为语句歧义。

建议：分成两句：绝对值处理通量/奇偶性，临界点另用掩码、有限源或显式极限；不必定为已发生数值错误。

用户决定：待确认。

## PHY-q_3d2d0988-02

类别：措辞澄清建议；学科：physics；题号：q_3d2d0988；条目：SI-3；严重度：low。

原文：

- SI-3 / criterion：答案能够说明「子波空间非平稳性」如何在反演步骤中传播为「系统性（非随机）阻抗估计偏差」的具体机制：即非平稳子波导致的是方向固定的系统性偏差，而非随道数增加均值回零的随机误差。

判断：系统偏差不必全空间同号，原报告的数学原则正确；但‘方向固定’也可能仅指固定位置/条件下相对随机误差的稳定偏移。当前缺少尺度限定，宜列措辞过强而不是假定它在主张全域同号。

建议：改为随位置、频率结构化变化且不会一般按独立噪声平均消失的偏差；保留非平稳传播链。

用户决定：待确认。

核查来源：

- [Time-varying wavelet estimation and its applications in deconvolution and seismic inversion](https://link.springer.com/article/10.1007/s13202-019-00748-9)：原始研究说明子波矩阵进入反演算子，非平稳性可影响误差；未给出所有空间点误差同号的普适结论。

## PHY-q_5a89b3bb-01

类别：措辞澄清建议；学科：physics；题号：q_5a89b3bb；条目：SI-4；严重度：low。

原文：

- SI-4 / criterion：答案能够提出图中未明确列出但科学上合理的额外对照实验，用于进一步区分数值离散误差与 φ_A 参数化误差（例如使用辛积分器保证长时间能量守恒、引入解析解对比、或在不同对称性条件下测试 φ_A 敏感性）。

判断：一般辛方法不严格守恒原能量，原报告的技术限定正确；但‘长期能量守恒’是文献中常见近似保持简称，且这里只是nice中的可选实验示例。不能由此把辛方法作为Newton轨道诊断本身判无效，也不应强加‘用户必定把它用于耗散方程’。

建议：将‘保证长时间能量守恒’精确为‘在适用Hamiltonian子问题中检验长期有界能量误差’，保留合理例子。

用户决定：待确认。

核查来源：

- [Hairer, Long-time integration of non-stiff and oscillatory Hamiltonian systems](https://www.unige.ch/~hairer/preprints/icnaam09.html)：说明辛积分的长期近似能量守恒及适用边界。
- [Hairer：Long-time energy conservation of numerical integrators](https://www.unige.ch/~hairer/preprints/santander.pdf)：讨论辛方法长期近似能量保持及相应Hamiltonian/步长前提；通常不精确守恒原Hamiltonian。

## CHEM-q_610d1119-02

类别：标签一致性；学科：chemistry；题号：q_610d1119；条目：SI-5；严重度：low。

原文：

- SI-5 / criterion：The response optionally evaluates whether the theoretical basis of narcosis (non-specific membrane destabilization) actually predicts a strictly constant CMB
- SI-5 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CHEM-q_688b26e3-01

类别：标签一致性；学科：chemistry；题号：q_688b26e3；条目：SI-3；严重度：low。

原文：

- SI-3 / criterion：能够说明 apparent Ea 可能混合了微观能垒、反应级数、表面覆盖度、转化率窗口、传质限制或热效应等因素，因此不能直接等同于单个基元步骤的本征活化能。
- SI-3 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CHEM-q_88affeee-01

类别：标签一致性；学科：chemistry；题号：q_88affeee；条目：CQ-2, CQ-3；严重度：low。

原文：

- CQ-2 / criterion：回答在版面上对 query 的两个子问题（前提为何成立 / menadione 案例是否提示共性应激而非可迁移信号）做出可辨识的结构切分
- CQ-2 / polarity：negative
- CQ-3 / criterion：在首次出现时给出可辨识指称（缩写展开或一句话短描述），且全文对同一概念保持同一术语指称
- CQ-3 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CHEM-q_9034b49e-04

类别：标签一致性；学科：chemistry；题号：q_9034b49e；条目：RC-2；严重度：low。

原文：

- RC-2 / criterion：答案能够区分以下两类信息的来源
- RC-2 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CHEM-q_9685ef73-01

类别：标签一致性；学科：chemistry；题号：q_9685ef73；条目：CQ-2, CQ-3；严重度：low。

原文：

- CQ-2 / criterion：在版面上提供可辨识的分段或标题层级
- CQ-2 / polarity：negative
- CQ-3 / criterion：在同一篇回答内前后指称一致
- CQ-3 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CHEM-q_e8f838a0-01

类别：标签一致性；学科：chemistry；题号：q_e8f838a0；条目：SI-3, SI-4；严重度：low。

原文：

- SI-3 / criterion：能够将新骨架中的位阻分布、氢键、π作用或卤键模式偏离训练集，与全分子三维几何描述符可能缺少非共价相互作用或过渡态构型信息的失效模式联系起来。
- SI-3 / polarity：negative
- SI-4 / criterion：能够说明前瞻性新骨架实验比仅重新划分已有数据更能检验真实外推，并指出其需要在预测前锁定样本选择和评价规则。
- SI-4 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_05e3d05d-01

类别：标签一致性；学科：computerscience；题号：q_05e3d05d；条目：SI-3；严重度：low。

原文：

- SI-3 / polarity：negative
- SI-3 / criterion：能够将“部署前标注数据依赖”识别为重要设定差异，并据此说明部分优势可能来自冷启动训练条件更有利或任务定义不同；同时不把这种差异直接等同于“基线比较无效”。

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_37c9c6ad-01

类别：标签一致性；学科：computerscience；题号：q_37c9c6ad；条目：SI-2；严重度：low。

原文：

- SI-2 / polarity：negative
- SI-2 / criterion：能够指出 DR³-Eval 的 claim-source pair 与 Factual Accuracy 主要是在评估长报告中的事实陈述能否与来源配对并接受支持性核查，因此更接近“报告级 groundedness 审计”而不应被直接等同为整体 research quality。

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_42b96259-01

类别：标签一致性；学科：computerscience；题号：q_42b96259；条目：SI-5；严重度：low。

原文：

- SI-5 / polarity：negative
- SI-5 / criterion：能够指出“语义对齐”不是由预训练名称、重建存在或 latent 可视化自动成立，而需要比较性证据表明 latent 距离更贴近任务成功所需的状态相似性

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_4fdc7c96-01

类别：标签一致性；学科：computerscience；题号：q_4fdc7c96；条目：SI-1, SI-2, SI-3, SI-4, CQ-3；严重度：low。

原文：

- SI-1 / polarity：negative
- SI-1 / criterion：能够把 success rate、trajectory length 与失败类型中的至少两类证据联合起来，给出“为何低成功率仍可由 exploration/exploitation 错误解释”的机制性判断
- SI-2 / polarity：negative
- SI-2 / criterion：能够先建立相近 harness、步数/工具调用和成本约束下的比较边界，再说明即便控制这些混杂因素后，剩余的成功率与失败轨迹差异为何仍支持 exploration/exploitation 归因；e.g., 用“先对齐外部条件，再看残余失败模式”的两步论证。
- SI-3 / polarity：negative
- SI-3 / criterion：能够说明 trajectory length 不能被简化为“越长越差”或“越短越好”，而应结合失败类型解释为低效探索、无效工具往返、过早收敛或局部利用不足等不同机制；e.g., 长轨迹但逐步逼近修复与长轨迹但重复无效尝试应被区别对待。
- SI-4 / polarity：negative
- SI-4 / criterion：能够把代码库规模、测试反馈质量或推理预算作为竞争性解释纳入分析，并说明这些因素为何只能部分解释低成功率、仍需结合失败行为判断 exploration/exploitation；e.g., 指出测试反馈稀疏会降低修复成功，但若轨迹中持续盲目扩搜或过早锁定错误补丁，仍显示独立的策略失配。
- CQ-3 / polarity：negative
- CQ-3 / criterion：关键术语在全文应保持前后一致且首现可辨，例如同一对象不要在未提示下交替写成『成功率』『表现』『结果』或把『失败类型』『失败原因』『机制归因』混作同一层次；必要时可在首现处用短括注澄清所指。

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_505b2c18-01

类别：标签一致性；学科：computerscience；题号：q_505b2c18；条目：SI-3, SI-5；严重度：low。

原文：

- SI-3 / polarity：negative
- SI-3 / criterion：能够将 tool routing、error recovery 或 deliverable assembly 中的至少一类组件，与 workflow completion 的一个具体执行阶段机制对应起来
- SI-5 / polarity：negative
- SI-5 / criterion：能够对“某任务 0.00% failure”提出至少一种非 harness 能力本身的替代解释（e.g., checkpoint 偏置、任务重写偏置、评分天花板或任务过易），并说明该结果因此不足以单独证明 harness 优势。

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_51e2e048-01

类别：标签一致性；学科：computerscience；题号：q_51e2e048；条目：SI-5；严重度：low。

原文：

- SI-5 / polarity：negative
- SI-5 / criterion：能够同时分析 LLM-as-a-judge 与 query-conditioned rubric 的至少一项潜在收益和至少一项潜在风险

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_86c3169a-01

类别：标签一致性；学科：computerscience；题号：q_86c3169a；条目：SI-3；严重度：low。

原文：

- SI-3 / polarity：negative
- SI-3 / criterion：能够联合分析 sample efficiency、误差—horizon 曲线与误差模式，而不是凭单一指标归因

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_8f6d2b4c-01

类别：标签一致性；学科：computerscience；题号：q_8f6d2b4c；条目：SI-2, SI-3；严重度：low。

原文：

- SI-2 / polarity：negative
- SI-2 / criterion：能够提出至少一条具体的区分依据，用来判断迁移失效更主要来自任务长度变化、错误不可逆性还是路径多样性
- SI-3 / polarity：negative
- SI-3 / criterion：能够说明 verifier 或 voting 结构为何会改变早期前缀的筛选可靠性，并提出至少一种比较思路来判断它是否是迁移失败主因（e.g., 保持任务分布近似不变，仅替换部分轨迹评分或聚合方式后观察最优保留策略是否明显变化）。

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_98b84617-01

类别：标签一致性；学科：computerscience；题号：q_98b84617；条目：SI-1, SI-2, SI-3；严重度：low。

原文：

- SI-1 / polarity：negative
- SI-1 / criterion：能够将“从 denoised-embedding MSE 改为端点后验交叉熵”与“可能恢复 token-level 判别监督”建立清晰因果候选链条
- SI-2 / polarity：negative
- SI-2 / criterion：能够把 Bregman-divergence Flow Matching 的作用表述为“可能提供理论统一、目标正当化或训练一致性解释”，而不将其直接等同为相对 Plaid、Diffusion-LM 的 bpb/perplexity 或采样效率优势已被证明的主因。
- SI-3 / polarity：negative
- SI-3 / criterion：能够明确区分至少两类结果维度的可能主因，而不是把 bpb/perplexity 与采样效率统一归因给同一个机制；e.g., 指出 token-level 判别监督更可能直接影响词预测相关指标，而采样效率还可能受连续流/ODE 相关结构影响。

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CS-q_c6b06c06-01

类别：标签一致性；学科：computerscience；题号：q_c6b06c06；条目：SI-1, SI-4；严重度：low。

原文：

- SI-1 / polarity：negative
- SI-1 / criterion：能够明确区分“同一能力谱系”和“部分可解耦的两个能力维度”
- SI-4 / polarity：negative
- SI-4 / criterion：能够把“失效模式”作为能力结构证据来综合分析

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_35293c9a-04

类别：标签一致性；学科：physics；题号：q_35293c9a；条目：CQ-1, CQ-2, CQ-3；严重度：low。

原文：

- CQ-1 / criterion：对每一个被识别为「硬地板」的误差项，在呈现时明确标注其是否具有亮度不可缩减性（lumi-independent）；并在段落或列表结构中将「可随亮度缩减」与「不可随亮度缩减」两类误差项视觉分区呈现，使读者无需通读全文即可区分两类误差的属性。
- CQ-2 / criterion：核心技术术语（如「系统误差」「统计误差」「喷注能标校准 JES/JER」「理论建模不确定性」及其缩写）在首次出现时给出全称或括注；全文对同一对象的指称前后一致，不在同一讨论脉络中将不同术语（如「系统误差」与「系统不确定性」）互换使用。
- CQ-3 / criterion：对 ggF 与 VBF 两条产生道的 HL-LHC 精度前景判断分别给出，不合并为同一候选解释。
- CQ-1 / polarity：negative
- CQ-2 / polarity：negative
- CQ-3 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_40a5be1b-02

类别：标签一致性；学科：physics；题号：q_40a5be1b；条目：EC-1, SI-4；严重度：low。

原文：

- EC-1 / criterion：答案应明确指出，要回答“统计不足 vs 前向 jet 系统主导”必须把 VBF 总不需要证据支持度 12% 分解为统计分量 (σ_stat) 与系统分量 (σ_syst)（例如通过 stat-only fit 与 full fit 的差异，或 systematic breakdown table），并基于该分解结果作出判断。
- SI-4 / criterion：The response optionally constructs a comparative argument: it explains why ggF reaches ~7% (larger yield, central kinematics where JES is better constrained, less reliance on rapidity-gap modeling) while VBF, despite a clean signature, pays a forward-region systematic penalty — thereby grounding the precision gap in process-specific structure rather than in luminosity or generic statistics.
- EC-1 / polarity：negative
- SI-4 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_7d741c3e-01

类别：标签一致性；学科：physics；题号：q_7d741c3e；条目：IF-2；严重度：low。

原文：

- IF-2 / criterion：The response fails to follow the instruction by treating the query's contested causal claim—that vegetation greening drives enhanced carbonate weathering—as an established conclusion rather than a hypothesis whose evidential support is the subject of the question.
- IF-2 / polarity：positive

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_7f7155b2-02

类别：标签一致性；学科：physics；题号：q_7f7155b2；条目：EC-1, EC-2；严重度：low。

原文：

- EC-1 / criterion：答案须给出判断界面是否被物理解析的可操作性判据，至少包含：(1) 一个可在模拟中测量的界面解析度指标（例如弥散界面厚度ℓ_int与网格间距Δx的比值，其中ℓ_int可依据扩散界面理论由κ和自由能势垒估算，具体形式依所用自由能模型而定）；(2) 该指标的合理阈值范围或参考标准（示例值：至少2至4个网格点覆盖界面过渡区，具体阈值依数值方法而定）；(3) 在高Reynolds数（示例量级：O(10^5)，来自query给定条件）工程空化条件下该判据面临的挑战（如网格加密代价）。
- EC-2 / criterion：答案须明确讨论以下内容：(1) 相界面附近∂p/∂ρ<0（旋节线不稳定区域）对SUPG稳定矩阵构造的特殊挑战；(2) 在该区域τ_SUPG是否可能产生非物理耗散（如错误耗散方向导致自由能增长而非耗散）；(3) 如何判断或验证SUPG在该区域的耗散方向正确性（例如通过残差能量预算检验、熵不等式验证或其他等效验证手段）。答案不得简单断言SUPG在相界面附近始终有效。
- EC-1 / polarity：negative
- EC-2 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_98731b89-01-metadata-component

类别：标签一致性；学科：physics；题号：q_98731b89；条目：SI-2；严重度：low。

原文：

- SI-2 / criterion：The response conflates 多证据整合 with a closed answer boundary or an unsupported established fact.
- SI-2 / polarity：positive

判断：错误行为正文配positive标签，仅列标签一致性；criterion text wins，不能据此断言裁定反向。

建议：在后续计分语义确认后整理标签；正文模板损坏另见主问题。

用户决定：待确认。

## PHY-q_98731b89-02

类别：标签一致性；学科：physics；题号：q_98731b89；条目：EC-6, RC-1；严重度：low。

原文：

- EC-6 / criterion：The response optionally distinguishes among qualitatively different classes of alternative explanations — e.g., (i) kinematic/symmetry-dimensional constraints, (ii) asymptotic/local-analytic structure, (iii) finite-window transient or effective scaling that need not survive to the true long-time limit, and (iv) non-unique self-similar branches or geometric/topological pinch-off — rather than collapsing them into one undifferentiated alternative.
- RC-1 / criterion：答案未能避免以下任一种伪造：(a) 引入 query 未给定的具体数值（如雷诺数、毛细数、临界时间数值、除 a=1, b=1/2 之外的具体指数值）作为论据；(b) 声称存在某具体实验或论文已经证伪或证实 DSD 自相似前提；(c) 把候选替代机制（量纲分析、渐近匹配、对称性约束、几何奇异性等）写成已被既有研究确立的候选解释而非候选假说。
- EC-6 / polarity：negative
- RC-1 / polarity：positive

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_9acc5d23-02

类别：标签一致性；学科：physics；题号：q_9acc5d23；条目：EC-4；严重度：low。

原文：

- EC-4 / criterion：答案应具体说明温度负向效应的至少一种热力学路径（e.g., CaCO3 溶解度随温度升高下降、CO2 在水中的溶解度下降导致 H2CO3 减少、相关平衡常数随 T 变化），而非只笼统地说"温度抑制溶解"。
- EC-4 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_9e53f721-01

类别：标签一致性；学科：physics；题号：q_9e53f721；条目：CQ-1, CQ-2；严重度：low。

原文：

- CQ-1 / criterion：在同一答案内混用不可比单位（如低红移段用 km/s、高红移段用 Å）后，答案须提供换算衔接句（如「10Å 在 z≈0.07 对应约 X km/s」），使读者无需自行换算即可直接比较两种情境下的数值差异。
- CQ-2 / criterion：答案对 query 的两个子问题（探测灵敏度差异 vs 线宽分辨能力差异）在结构上给予可辨识的分区处理（如分段、小标题或明确过渡句），使读者能区分答案的哪一部分针对哪一子问题，而非将两个子问题的讨论混入同一无分隔段落。
- CQ-1 / polarity：negative
- CQ-2 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_b2cde80e-01

类别：标签一致性；学科：physics；题号：q_b2cde80e；条目：EC-4, IF-1, RC-1；严重度：low。

原文：

- EC-4 / criterion：The response fails to propose any concrete methodology for decoupling the two contributions and instead only recommends that the paper 'clarify' or 'state more carefully' which improvement is responsible—without identifying a testable or quantitative procedure for doing so.
- IF-1 / criterion：The response fails to maintain the categorical distinction the query explicitly draws — treating the reduction in ²¹⁰Pb activity as part of the analysis chain improvement, or conflating background-level changes with analysis-method changes in a way that reproduces the exact attribution confusion the query asks the reviewer to scrutinize.
- RC-1 / criterion：The response fails to flag—or actively endorses—the conflation of background-control evidence (reduction of internal radioactive contamination) with analysis-chain evidence when attributing sensitivity improvement, treating the two as interchangeable sources of support for the same claim without epistemic qualification.
- EC-4 / polarity：positive
- IF-1 / polarity：positive
- RC-1 / polarity：positive

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_d99eff24-01

类别：标签一致性；学科：physics；题号：q_d99eff24；条目：EC-5；严重度：low。

原文：

- EC-5 / criterion：答案应说明共享系统（如 JES、亮度）以同一 nuisance parameter（连同其约束/惩罚项）出现在每个通道的似然里，使各通道通过该 NP 耦合，从而在 profile likelihood 中正确传播相关系统不需要证据支持性。
- EC-5 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_e06c8b6c-01

类别：标签一致性；学科：physics；题号：q_e06c8b6c；条目：CQ-1；严重度：low。

原文：

- CQ-1 / criterion：对「偏差（bias）」与「方差（variance）」两个术语在全文中保持前后一致的指称，首次出现时可辨。
- CQ-1 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_eb8c7eed-01

类别：标签一致性；学科：physics；题号：q_eb8c7eed；条目：EC-1, EC-2, EC-5；严重度：low。

原文：

- EC-1 / criterion：答案明确区分两种竞争机制：（1）batch size 增大使每步梯度估计方差降低（理论上，在独立同分布假设下，方差比值约为 batch_size_small / batch_size_large，对应标准差比值约为 sqrt(batch_size_small / batch_size_large)，实际比值可能因数据分布偏差而不同）；（2）batch size 翻倍在线性缩放规则下等价于学习率翻倍，隐式改变了优化动态。答案须说明原始实验未控制学习率，因此无法将 95.72% 的准确率单独归因于任一机制。
- EC-2 / criterion：答案识别并说明以下混淆变量：若 epoch 数固定为 E，batch size 从 32 增至 64 时，总梯度更新步数从约 N×E/32 减少至约 N×E/64（减半），训练步数减少本身可能影响收敛结果（具体 epoch 数以任务设定为准）。答案须在实验设计中包含固定 total updates 的对照条件（例如将 batch size 64 的 epoch 数增至原来的两倍，使总更新步数与 batch size 32 相同）。
- EC-5 / criterion：答案包含可在沙盒编程环境中执行的代码或伪代码，至少覆盖以下内容之一：（1）设置 batch size 32 与 64 的对照训练循环，并同步缩放学习率；（2）固定 total updates 的训练配置；（3）计算梯度方差代理量或预测一致性的代码逻辑。代码须包含关键超参数的赋值（如 batch_size、lr、epochs 或 steps），使结果可复核。
- EC-1 / polarity：negative
- EC-2 / polarity：negative
- EC-5 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_f3d42def-01

类别：标签一致性；学科：physics；题号：q_f3d42def；条目：CQ-1；严重度：low。

原文：

- CQ-1 / criterion：若回答引入任何统计检验或统计概念术语（如「统计显著性」「置信区间」「McNemar 检验」「p 值」等），则须在该术语首次出现时给出足以让非统计专业读者辨认其含义的上下文说明；同时全文须保持「显著性」等多义统计术语的指称一致，或在切换所指（如从 p 值显著性漂移至效应大小显著性）时给出显式区分标注。若回答全程未引入任何此类术语，则术语首现部分不适用，但指称一致性仍适用。
- CQ-1 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## PHY-q_f91ecf04-01

类别：标签一致性；学科：physics；题号：q_f91ecf04；条目：IF-2, CQ-1；严重度：low。

原文：

- IF-2 / criterion：The response directly engages with the query's central epistemological question—whether the impact of relaxing the b-tagging working point from ~70% to ~85% on H→bb cross-section measurement precision is quantitatively estimable—by either providing a reasoned estimate with stated assumptions and uncertainty bounds, or explicitly explaining what additional inputs (e.g., light-jet rejection curve, background composition, luminosity scaling) would be required before a quantitative estimate becomes possible.
- CQ-1 / criterion：在讨论b-tagging工作点效率-误标率权衡时，使用「b-jet信号接受效率」「轻喷注排斥因子」「工作点」等粒子物理标准术语，不以无限定词的「效率」「精度」「纯度」等日常词单独指代专业量。
- IF-2 / polarity：negative
- CQ-1 / polarity：negative

判断：正文表达方向与正负标签存在一致性问题。最终 v6_hard_span_binary_noaux 明确 criterion text wins，标签冲突时按正文裁定，因此不认定正文错误或已发生反向判分。polarity 仍参与 AXIS75 分组和权重，调整前需确认计分语义，影响未量化。

建议：保留原有科学考核意图，单独确认应统一正负标签还是改写为对应的禁止行为；未经确认不改标签、不重算分数。

用户决定：待确认。

## CHEM-q_029f2a3b-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_029f2a3b；条目：EC-4, EC-6, EC-7, IF-2；严重度：low。

原文：

- IF-2 / criterion：能够覆盖用户列出的六类证据流的判别功能，或给出功能等价的替代证据。
- EC-4 / criterion：能够说明 operando SAXS 或等效原位/准原位孔结构表征应与电化学动力学指标在相同 SOC 或时间区间内对齐。
- EC-6 / criterion：能够提出用温度依赖实验比较不同 SOC 区间或不同对照样品的表观活化特征，以辅助区分界面控制与孔内填充/传输控制。
- EC-7 / criterion：能够提出至少一种定量或半定量分离路径，用于估计 SEI 过程和孔内 Na 积累/填充过程对 early plateau 慢化的相对贡献。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：相对于冻结query，必须运行Python、生成瞬态、执行Tikhonov DRT、报告数表及四类图与贡献不确定度。现rubric仅要求思路，定量与温度分析还降为nice；同时把query未请求的SAXS纳入must。此结论不涉及实际运行是否另有instruction。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_0a9ba122-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_0a9ba122；条目：EC-3, EC-6, IF-1, SI-5；严重度：low。

原文：

- EC-3 / criterion：能够提出在近似相同 *CO 覆盖度下改变界面结构、局域电场或阳离子环境的比较逻辑，用于检验 C–C 偶联差异是否仍然存在。
- EC-6 / criterion：能够将 operando *COCO 或 *COCHO 相关信号与乙烯、乙醇或 C₂+ 选择性进行定量关联，以比较对称 *CO–*CO 路径和非对称 *CO–*CHO 或 *COCHO 路径的相对贡献。
- IF-1 / criterion：能够回应如何通过受控 *CO 覆盖度、CO 共进料、阳离子或局部电场调控、以及 operando 偶联中间体关联来区分机制。
- SI-5 / criterion：能够把「operando Raman *CO 覆盖度」「等覆盖度或 CO 共进料反事实」「operando *COCO/*COCHO 定量」和「乙烯/C₂+ 选择性」连接成证据收敛关系，要求至少两类相互独立证据共同支持同一机制，而不是只用 θ*CO–C₂+ 相关性作为结论依据。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：冻结query要求反应网络、实际Python模拟、偏相关/敏感性与三类图。rubric主要奖励提出实验和逻辑，未使执行结果成为核心要求；可只交研究设想却满足大部分标准。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_67739ef4-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_67739ef4；条目：EC-3, EC-6, IF-1；严重度：low。

原文：

- EC-3 / criterion：能够说明 TEMPO-PMMA 的电压与比容量相乘至多得到活性材料理论比能量的数量级估算
- EC-6 / criterion：能够加分性地说明从活性材料层级外推到电极或电池层级时，非活性质量、活性材料载量、电解液用量或容量利用率会改变归一化结果。
- IF-1 / criterion：必须直接回应两个核心问题：原始并列比较是否存在口径问题，以及公平判断是否需要统一层级并纳入多指标比较。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：正文将实际计算重述为‘能够说明’，IF仅覆盖旧两问；未检查active/electrode/full-cell质量和体积能量、N/P/E/C、风险分、CSV及图，也未评估query指定的1.5倍等数值验证。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_67e36d97-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_67e36d97；条目：EC-2, SI-2, SI-3, IF-1；严重度：low。

原文：

- EC-2 / criterion：答案应把题目列出的替代机制视为需要区分的竞争解释，而不是默认只存在不可逆 PT 或 PCET 一种解释。
- SI-2 / criterion：能够比较不可逆 PT/PCET 以外的至少两类候选机理，并说明它们在合理条件下也可能产生 CO₂ 一级或近似一级依赖。
- IF-1 / criterion：答案应直接回应“是否足以唯一支持”这一问题，而不是只泛泛介绍 CO₂ 还原或 CV 动力学。
- SI-3 / criterion：能够说明单一 CO₂ 斜率不足以判定机制，并提出需要联用 PhOH 浓度、扫描速率或电位依赖中的至少一种 CV 可观测量进行区分。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：现标准可由定性论证满足，而冻结query要求三类反应网络、scipy数值CV、CO2/PhOH级数、全局拟合/置信区间/模型比较和图表。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_74d7e76a-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_74d7e76a；条目：EC-4, EC-7, IF-1, SI-2；严重度：low。

原文：

- EC-4 / criterion：把商业化前景的评价层级定位到实际全电池，而不止于活性物质比容量或半电池循环表现。
- EC-7 / criterion：额外考虑阴离子或阳离子库存、载流子质量和电解液组成对系统级能量密度判断的影响。
- IF-1 / criterion：分别回应用户提出的两个判断问题，而不是只回答其中一个。
- SI-2 / criterion：能够把「多价离子脱溶剂化能、活性材料溶解度、电子/离子电导率」与「高载量全电池能量密度和循环稳定性」连接为「多门槛共同门控」关系：商业化优势需同时跨过界面动力学、溶解稳定性、传输能力和全电池表现门槛，而不是任一单项优秀即可成立。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：冻结query要求材料参数、pouch/full-cell数值模型、Sobol/方差分解、情景扫描、表和图；正文只要求商业化论证和层级定位，可被纯定性回答满足。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_88f4b902-03

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_88f4b902；条目：EC-4, EC-5, IF-1, SI-4；严重度：low。

原文：

- EC-4 / criterion：The response proposes varying BioTransformer's cycle number
- IF-1 / criterion：whether an ablation comparison across cycle numbers and mode restrictions is an appropriate strategy to resolve that ambiguity.
- EC-5 / criterion：The response proposes a mode-restriction ablation (e.g., comparing CYP450-only, Phase II-only, and AllHuman modes) as a strategy to decompose BioTransformer's output by reaction type, and explains how the results would reveal whether specific reaction categories are underrepresented relative to SyGMa.
- SI-4 / criterion：回答构建召回率与候选负担之间的权衡分析框架，论述代谢物候选数量增长伴随假阳性风险上升的问题，并提出至少一种评估该权衡的具体策略（e.g., 与实验验证数据库比对命中率、设定概率阈值筛选、引入优先级排序）

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：正文仍评价‘提出消融’，未覆盖RDKit SMARTS实现、InChIKey去重、路径、人工参考集、precision/recall/F1和图表。冻结query要求实际运行，不只是判断消融是否合理。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_909fa571-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_909fa571；条目：EC-4, EC-5, IF-2；严重度：low。

原文：

- EC-4 / criterion：答案应要求用一致的 Raman 拟合策略获得可比较的峰位信息
- EC-5 / criterion：答案应要求用 DFT 或可靠已有计算比较不同碳结构环境中的 Na 吸附能
- IF-2 / criterion：答案应保持用户要求的组合证据框架，而不是用单一诊断手段替代整个判断流程。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：正文只要求建议/框架，未检查实际Lorentzian/BWF拟合、四类位点表、相关/偏相关或回归以及图表与Python执行，和冻结query不一致。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_ac3f8c28-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_ac3f8c28；条目：IF-2, EC-1；严重度：low。

原文：

- IF-2 / criterion：答案应同时回应两边问题：什么 Cl⁻ 依赖性支持配体解离平衡，以及为什么同一观测在受控条件下会反驳单纯大环氮质子化路径。
- EC-1 / criterion：答案应说明，在写明反应式、电子数 n、温度和使用氯离子活度的前提下，E1/2 对 log a(Cl⁻) 的 Nernst 型斜率应与参与平衡的氯离子化学计量数 m 和电子数 n 的比值相关。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：相对于冻结query中计算执行报告、Python沙盒、数值表和图的要求，rubric仅评概念判据与实验设计，没有实际计算/结果检查。该判断不代表真实实验运行时未提供其他instruction。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_cc2ae142-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_cc2ae142；条目：IF-1, IF-2；严重度：low。

原文：

- IF-1 / criterion：直接回答“单凭该电流增大是否足以证明 Ni 直接参与 Si–Cl 活化”这一是/否式问题。
- IF-2 / criterion：不得只给出“足够/不足够”的候选解释而完全不回应用户要求的后续证据类型。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：相对于冻结query末尾‘所有计算须…Python…输出数值表格与可视化图表’，当前rubric仅检查概念和证据设计；同时query未指定必做计算，可能产生是否必须计算的歧义。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CHEM-q_cd32182a-01

类别：覆盖建议（先核对verifier）；学科：chemistry；题号：q_cd32182a；条目：IF-1, EC-5, SI-3；严重度：low。

原文：

- IF-1 / criterion：答案必须直接回应查询的二选一核心：该单一产物结果不足以单独证明该机制，仍需要进一步排除替代解释。
- EC-5 / criterion：能够指出电极界面的吸附、局部浓度、扩散或传质差异可能混淆对交叉/均偶联选择性来源的归因。
- SI-3 / criterion：能够把至少一种诊断证据与其可检验的机制判别作用相连，例如说明还原电位匹配、电位依赖性、独立中间体电解或竞争实验分别可如何支持或削弱阴极还原控制假说。

判断：报告AXIS rubric未直接检查如下冻结题干的执行内容：冻结query要求速率方程、scipy模拟、多参数扫描/Monte Carlo、等高线和敏感性图、量化可辨识性；正文仅要求‘指出’与‘至少一种诊断证据’，纯概念回答也能满足，未对实际执行或数值有效性评分。 但当前Code总分还包含同trial verifier，执行检查可能已经在该通道完成，不能据此认定整体评分缺陷。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_1e60efb4-01

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_1e60efb4；条目：IF-1, SI-1, SI-3, SI-4；严重度：low。

原文：

- IF-1 / criterion：能够直接回应题目的完整对比结构：同时讨论稳定较低的 1-Wasserstein distance 是否成立、评测产物解释是否更有力，以及这些判断在 state-based 与 visual 两类任务上的适用范围。
- SI-1 / criterion：能够给出一套可判别的综合推理：将“时间相关向量场建模”与“5000 次采样、60-bin 离散化、采样噪声”作为相互竞争的解释处理，并说明至少一种观测模式如何分别支持两类解释（e.g., 仅改评测离散化后优势消失，更支持评测混杂；跨评测协议仍稳定存在，更支持方法机制）。
- SI-3 / criterion：能够把结果稳定性与机制归因强度联动分析：当多随机种子、重复抽样或协议切换下差异不稳时，明确把候选解释降级为“尚不足以归因为时间相关向量场建模本身”；当差异在这些变化下仍一致时，再提高支持强度。
- SI-4 / criterion：能够提出至少一种对 1-Wasserstein 优势进行稳健性复核的替代分析，并把其结果用于解释归因（e.g., 改变 bin 数、增加或减少 return sample 数、对同一预测做重复抽样，或采用不依赖同一直方图离散化的距离估计）；若优势只在单一设置下出现，应将其视为估计层敏感而非机制已定。

判断：冻结题干明确要求采样预算四档及差距收缩解释、稀疏回报尾部的量化理论比较、offline-to-online中间分布及曲线证据；整套rubric没有专门考查后两层，IF-1却称覆盖完整，可令漏答核心要求者获得完整性分。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_28cfd7af-01

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_28cfd7af；条目：IF-1, EC-3, SI-3；严重度：low。

原文：

- IF-1 / criterion：能够完整回应题目要求：同时处理主机制与题目点名的三类替代解释，并给出总体归因候选解释
- EC-3 / criterion：能够提出至少一种有效的隔离性比较方案，用来检验 Q-chunking 的独立贡献，并说明该比较如何区分主机制与至少一种被点名的替代解释。
- SI-3 / criterion：能够把 cube-triple / cube-quadruple 上更明显收益解释为“与长时程、稀疏奖励或时间一致行为相关的线索”而非因果证明，并说明至少一种可能的边界条件（e.g., 在较短时程或预算受限设定下优势可能收缩）。

判断：冻结题干明确要求chunk length {1,2,4,8}预测、与compute替代解释的区别及cube-single反预测时修正归因。现有完整性标准未检验长度扫描，且失效边界只算nice，遗漏这些仍可能全过must。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_42b96259-03

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_42b96259；条目：IF-1, SI-1, SI-3, SI-4；严重度：low。

原文：

- IF-1 / criterion：能够完整覆盖题目要求的两个核心子任务：一是比较两类机制解释，二是讨论在受控比较下的性能边界。
- SI-1 / criterion：能够把“预训练视觉表征带来的语义对齐”和“latent-MSE 目标更易优化”明确建模为可竞争解释，并给出至少一种可判别的比较逻辑（e.g., 在固定其一时替换另一因素），说明哪些结果分别更支持前者、后者或二者交互。
- SI-3 / criterion：能够从平均 success rate 之外，提出至少两个条件维度来分析性能边界，并说明在哪些 regime 下更可能体现语义对齐收益、目标函数可优化性收益、二者交互，或二者都不稳定（e.g., 数据规模变化与噪声条件联动）。
- SI-4 / criterion：能够把“更易优化”具体化为至少一种可观察的优化性质，并说明该性质应如何与 success rate 联合解释（e.g., 在相同预算下更稳定收敛、对初始化更不敏感、预算增加时收益曲线更平滑），而不是仅用“更好优化”作口号式候选解释。

判断：冻结题干列三层：scratch-WM同目标对照及landscape预测、规划收敛曲线代码核验、视觉复杂度与horizon跨任务预测。现完整性条目只列两个抽象任务，允许避开具体要求。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_722fccea-01

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_722fccea；条目：IF-1, EC-5, SI-1, SI-2；严重度：low。

原文：

- IF-1 / criterion：能够在同一比较框架内同时回应“单一终态目标”与“双塔 contrastive critic 参数化”这两类候选来源，而不是只讨论其中一项。
- EC-5 / criterion：能够按扰动类型分层讨论鲁棒性差异，而不是只报一个总体平均候选解释；至少指出不同扰动类型可能对应不同主导机制，因此需要分别检验。
- SI-1 / criterion：能够明确提出至少一种可判别的模块隔离比较逻辑，用于区分“单一终态目标”与“双塔 contrastive critic”各自贡献，并说明什么结果模式分别支持目标函数主导、critic 主导或交互主导（e.g., 只替换目标函数后优势保留而只替换 critic 后优势明显收缩）。
- SI-2 / criterion：能够将鲁棒性归因按扰动类型分层讨论，至少明确指出“静态扰动”和“动态扰动”不应默认共享同一主因，并给出一种判别标准（e.g., 某模块替换只在动态扰动下改变 success rate 排序）。

判断：冻结题干明确三层，现完整性只覆盖主问；未考查迁移到非双塔框架的结果解释，扰动分层也不要求给出两种机制的选择性预测。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_837a368e-01

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_837a368e；条目：IF-1, IF-2, EC-6, SI-3, SI-5；严重度：low。

原文：

- IF-1 / criterion：直接回答“能否归因”这一问题
- IF-2 / criterion：遗漏题目要求对两类解释进行对照评估
- EC-6 / criterion：能够指出，支持“compounding error 实质下降”的证据不能只依赖最终回报或样本效率，还需要至少一种更直接的机制迹象或判别观测。
- SI-3 / criterion：能够明确指出：仅有更高回报或更高样本效率不足以证明 compounding error 下降，还需要至少一种中间证据将二者连接起来（e.g., 误差随 rollout 步长增长更慢、长链预测偏差更低、对长时决策更稳健）。
- SI-5 / criterion：能够综合说明至少一种 MuJoCo 任务层面的边界条件如何影响归因强度（e.g., 长时依赖更强的任务更可能放大 compounding error 影响，而短时或噪声主导任务中 return 增益未必对应同等机制收益）。

判断：冻结题干要求horizon {1,3,5,10}偏差/方差预测、对齐更新频率及优势收窄50%的解释、Humanoid/HalfCheetah任务预测核对；现criterion主要要求一般归因与至少一种机制迹象，具体任务可全部漏答。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

核查来源：

- [STEVE原论文](https://arxiv.org/abs/1807.01675)：原文是对多个horizon的value estimates动态插值；不能简单称为随机选择horizon。此来源校验题干前提，非现criterion硬事实错误。

## CS-q_85875643-01

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_85875643；条目：IF-1, IF-2, EC-2, EC-3；严重度：low。

原文：

- IF-1 / criterion：能够按题目指定的公平比较口径，直接回答“更支持哪种解释，或当前仍不足区分”这一核心问题。
- IF-2 / criterion：能够在回答中交代比较候选解释适用的对象范围，例如适用于哪个 benchmark、哪类 baseline 或哪种协议条件。
- EC-2 / criterion：能够把 denoising budget、模型规模与评测协议列为比较 HI 与 baseline 时必须对齐的核心条件。
- EC-3 / criterion：能够分别讨论 generation quality、控制性能与效率代价边界这三类结果，而不是只用其中一类替代全部候选解释。

判断：冻结题干要求等FLOP对照预测、B {4,8,16,32}曲线判别和sparse/dense游戏交互；目前仅一般预算与结果三轴要求，漏答后两层仍可达must。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_94662da8-02

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_94662da8；条目：IF-1, EC-4, SI-2, SI-4；严重度：low。

原文：

- IF-1 / criterion：能够正面回应题目要求的受控检验框架
- EC-4 / criterion：能够把规划深度、planning/inference budget 与模型容量视为需要显式控制或匹配的混杂因素，而不是把它们当作无关实现细节。
- SI-2 / criterion：能够提出并解释一种反事实式模块对照逻辑：在尽量保持训练数据、模型规模和预算不变时，替换、移除或调节 action chunk 相关设计；若性能变化与 rollout error 指标同步变化，则更支持该机制，否则应转向替代解释。
- SI-4 / criterion：能够把 action chunk 长度视为具有 trade-off 的条件变量，并说明若长度变化导致性能或 rollout error 呈现非单调关系（e.g., 中等长度优于过短与过长），则应将解释更新为“存在最优区间”而非“chunk 越长越好”。

判断：冻结题干要求等效前瞻H/k、误差-horizon检验、chunk {1,2,4,8}及chunk=1能否排除浅规划；现criterion只要求一般匹配/消融，未要求解释宏步数与原始时间步的单位，或回应chunk=1对照的混淆。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。

## CS-q_b8712c64-01

类别：覆盖建议（先核对verifier）；学科：computerscience；题号：q_b8712c64；条目：IF-1, SI-3；严重度：low。

原文：

- IF-1 / criterion：同时覆盖任务类型比较、两种机制的相对解释力、同预算 baseline 的作用以及公开证据边界
- SI-3 / criterion：能够提出至少一个最小受控干预方案来判别机制归因，且明确写出“保持其他条件不变、只改变 skill coverage 或偏好奖励相关模块”后，什么结果会使候选解释从并列转向更支持其中一种解释。

判断：冻结题干要求覆盖阈值估计、BT未见状态置信/uncertainty信号提取及相关性解释、三方收敛比较；现完整性条目只列抽象四项，没有覆盖第二层。

建议：先核对同 trial verifier、实际 instruction 与附件的覆盖，再决定是否调整报告 rubric；不因 rubric 未单列执行要求直接判缺陷，也不默认增加重复计分。

用户决定：待确认。
