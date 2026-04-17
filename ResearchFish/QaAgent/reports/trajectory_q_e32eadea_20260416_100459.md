# Trajectory Report — fb6550a7

> **Generated**: 2026-04-16 02:10 UTC  
> **Paper**: 10.1101_2024.05.12.593797  
> **Question ID**: q_e32eadea

---

## 1. Question

**Original (from e2e data)**:
> How does the rapid clearance of the type strain ATCC13950 from mouse lungs within four weeks constrain the design of the intratracheal Tn mutant library infection experiment using M. intracellulare 198 or 27, and what kinds of in vivo fitness genes might therefore remain untestable in this system?

---

## 2. Quality Summary

| 维度 | 值 |
|------|-----|
| Quality Tier | **SILVER** |
| Final Score | **0.7333** |
| Iterations | 3 |
| Status | completed |
| Score History | 0.715 → 0.733 → 0.733 |

### Dimension Scores

| Dimension | Score | Weight |
|-----------|-------|--------|
| explicit | 🟢 1.000 | 20% |
| implicit | 🟡 0.667 | 20% |
| synthesis | 🔴 0.000 | 20% |
| citations | 🟢 1.000 | 15% |
| communication | 🟢 1.000 | 10% |
| instruction_following | 🟢 1.000 | 15% |

### Failure Flags

- `I4_no_alternatives`
- `S1_no_synthesis`

---

## 3. Decision Log

| Iter | Action | Rule | Triggered By |
|------|--------|------|--------------|
| 0 | `RUN` | Rule 1 | — |
| 1 | `REVISE_A` | Rule 7 | I4_no_alternatives, S1_no_synthesis |
| 2 | `REVISE_A` | Rule 7 | I4_no_alternatives, S1_no_synthesis |
| 3 | `EMIT` | Rule 5 | I4_no_alternatives, S1_no_synthesis |

---

## 4. EU-DAG Summary

| 指标 | 值 |
|------|-----|
| Total Nodes | 17 |
| Total Edges | 21 |
| Has Verdict | ✅ |
| Has PremiseCheck | ✅ |
| Citation Coverage | 187.5% |
| Synthesis Edges | 0 |

**Node Type Distribution**:

- `Assumption`: 1
- `Boundary`: 3
- `Claim`: 5
- `Evidence`: 2
- `Mechanism`: 1
- `PremiseCheck`: 2
- `SubQuestion`: 2
- `Verdict`: 1

---

## 5. Training Tuples (CW-GRPO)

共生成 **0** 个训练三元组 (Q, A_bad, A_good, critique).

---

## 6. Best Answer (iter 3)

## Verdict

The rapid clearance of **M. intracellulare ATCC13950** from mouse lungs by about four weeks means it is a poor backbone for an intratracheal pooled mutant fitness experiment, because the strain-level population disappears on roughly the same timescale over which mutant depletion would need to be measured [1]. That constraint pushes the experiment toward the more persistent clinical strains **198** or **27**, but it also narrows the biological space the screen can interrogate: it will mainly capture genes needed for **initial lung establishment and early-to-intermediate persistence**, while genes whose phenotypes emerge only during **very late chronic infection, post-clearance survival, dissemination, or ATCC13950-specific biology** are likely to remain untestable or only weakly testable in this system [1][2].

## Premise Audit

The question’s framing is mostly sound, but it carries two assumptions that need qualification.

First, it implicitly treats the problem as if there were already a fully established **intratracheal Tn mutant library platform** in strains **198** or **27**. The provided sources do **not** show that. Source 1 supports the key biological point that clinical strains differ from the type strain in mouse virulence/persistence, including data on **M.i.198** and comparison with the type strain [1]. But source 2 documents a **targeted knockout method in ATCC13950**, not a transposon library system in 198 or 27 [2]. So the evidence clearly supports the **design constraint**, but not a completed 198/27 Tn-seq pipeline [1][2].

Second, the phrase “untestable genes” could be misunderstood. The sources do **not** show that such genes are biologically irrelevant; rather, the limitation is experimental. In this answer, “untestable” means **not resolvable in this particular mouse intratracheal pooled-infection framework over the usable infection window**—an inference from the infection kinetics and model setup in the provided work [1][2].

## Evidence Body 1: Comparative mouse infection data define the usable in vivo selection window

The central constraint comes from the mouse infection evidence. Source 1 shows that **M. intracellulare strains differ in virulence in mice**, and specifically discusses pulmonary infection by clinical strains including **M.i.198**, with strain-dependent differences in bacterial burden and pathology over time [1]. The question’s key premise—that **ATCC13950 is rapidly cleared from mouse lungs within four weeks**—is consistent with the comparative pattern described in that study, where the type strain is less persistent than the more virulent clinical isolates [1].

That difference matters directly for pooled in vivo fitness screening. A mutant library screen requires recovery of a sufficiently large and diverse output population so that underrepresented mutants can be distinguished from the input pool. Source 1 does **not** itself perform a pooled mutant screen, so this is an analytical inference from the reported clearance/persistence behavior [1]. If the entire strain is being cleared quickly, then the experiment loses the very substrate needed for quantitative mutant representation analysis [1].

This creates three immediate design constraints.

**1. ATCC13950 is unsuitable as the main in vivo library background.**  
If the parental strain is largely eliminated by around four weeks, then many mutants will disappear for reasons unrelated to their individual gene disruptions; the dominant phenotype becomes **host clearance of the strain itself** rather than differential mutant fitness [1]. That makes ATCC13950 a weak choice for a negative-selection screen in mouse lungs [1].

**2. The experiment must shift to more persistent backgrounds such as 198 or 27.**  
Because source 1 identifies clinical strains with stronger pulmonary persistence/virulence than the type strain, those strains become the more appropriate backbones for any intratracheal in vivo fitness assay that depends on retaining recoverable organisms over time [1]. This is the direct way that rapid ATCC13950 clearance constrains the experiment: it is not merely a nuisance variable, but a reason to abandon that strain as the screening chassis [1].

**3. The assay window is forced toward early and intermediate infection rather than full chronicity.**  
Even if 198 or 27 persist better than ATCC13950, the motivating comparison tells us that the system is fundamentally structured around what can be observed before substantial host-mediated contraction occurs [1]. Thus, the screen is best interpreted as probing genes required for **establishment in the lung**, **survival during early host pressure**, and **maintenance over the experimentally accessible period**, rather than every determinant relevant to the complete natural history of infection [1]. This is an inference from source 1 rather than a statement made verbatim in that paper [1].

The route of infection also matters. Because the experiment is **intratracheal**, the assay is specifically about bacterial fitness **after direct deposition into the lower respiratory tract** [1]. Any determinants that would matter for alternative entry routes are bypassed by design [1].

## Evidence Body 2: The provided genetic tractability evidence is strongest for ATCC13950, not for the persistent strains

Source 2 shows that **ATCC13950 can be genetically manipulated** using a thermosensitive plasmid with negative selection to construct knockout mutants [2]. That is important because it establishes that the type strain is experimentally tractable for reverse genetics [2].

But when source 2 is read together with source 1, a deeper design problem becomes visible: the strain with demonstrated genetics in the provided sources is **not** the strain with the most suitable infection behavior in mice [1][2].

- Source 1 supports the idea that **198** and **27** are more useful for sustained pulmonary infection than **ATCC13950** [1].
- Source 2 provides direct genetic-method evidence for **ATCC13950**, not for **198** or **27** [2].

This creates a two-sided constraint on the Tn library experiment.

On one side, **biological suitability** argues against ATCC13950 because of rapid clearance [1]. On the other side, **genetic convenience** favors ATCC13950 because the provided sources explicitly document knockout construction in that strain [2]. The design consequence is that the screen must likely be done in **198 or 27** if the goal is to measure in vivo lung fitness, but doing so may detach the screen from the strain background with the best-documented genetic toolkit in the provided evidence [1][2].

This matters not only for building the library but also for validating hits. If a candidate fitness gene is discovered in 198 or 27, the provided sources do not show whether equivalent tools are already established in those strains for systematic reconstruction and confirmation. That absence is **not found in provided sources** [2]. Thus, rapid clearance of ATCC13950 constrains the experiment in a stronger way than simply “choose another strain”: it forces a tradeoff between **infection persistence** and **explicitly documented genetic infrastructure** [1][2].

## Evidence Body 3: The screenable fitness space is narrowed by both clearance kinetics and intratracheal delivery

The main question is not only which strain to use, but what classes of genes the resulting experiment can and cannot detect. The combined evidence from sources 1 and 2 allows a constrained answer.

### What the system is best positioned to test

Using a more persistent strain such as 198 or 27 in an intratracheal mouse model would most directly test genes involved in:

- **initial adaptation to the lung after direct airway delivery** [1]
- **survival under early pulmonary host pressures** [1]
- **maintenance of bacterial burden across the accessible in vivo period before major population collapse** [1]

These categories are analytical inferences from the infection model and persistence differences in source 1, not explicit gene lists reported by the papers [1].

### What likely remains untestable or weakly testable

**1. Very late chronic-persistence genes.**  
If a gene’s phenotype emerges only after prolonged residence well beyond the practical observation window implied by the ATCC13950 clearance problem, that phenotype will be hard to detect in this system [1]. Even with 198 or 27, the rationale for choosing them is to regain a usable screening interval, not necessarily to model indefinitely chronic infection [1].

**2. Genes required for survival after apparent host control or for recrudescence.**  
A screen built around early-to-intermediate lung persistence after intratracheal infection does not directly assay the biology of organisms that survive below detection or re-emerge after host control. Neither source directly studies relapse or recrudescence, so this remains an inferential limitation grounded in the infection design rather than a directly demonstrated negative result [1][2].

**3. Dissemination and extrapulmonary fitness genes.**  
Because the experiment is centered on **mouse lungs after intratracheal inoculation**, it primarily measures pulmonary fitness. Genes needed for movement to other organs, survival in blood, or persistence in extrapulmonary niches are not directly tested by this setup [1].

**4. Genes acting before pulmonary deposition.**  
Intratracheal delivery bypasses earlier steps that might matter in other routes of infection. Therefore, determinants of host entry or transit before arrival in the lower airway are outside the scope of this assay [1].

**5. ATCC13950-specific in vivo fitness genes.**  
Once rapid clearance disqualifies ATCC13950 as the preferred screen background, any genes whose contribution depends on that particular genetic background will no longer be assessed in their native context [1][2]. This is especially important because source 2’s documented genetic system is in ATCC13950 [2], while source 1’s more persistent infection phenotypes are associated with clinical strains [1].

**6. Small-effect fitness genes under strong in vivo contraction.**  
When host pressure sharply reduces the bacterial population, modest mutant defects can become difficult to distinguish from stochastic loss. The provided sources do not quantify bottleneck severity in a pooled screen, so this is an inference rather than a direct observation [1]. Still, it follows logically from using an in vivo model whose defining problem is rapid strain-level clearance [1].

## Cross-Cutting Synthesis

The key synthesis is that **rapid ATCC13950 clearance does more than eliminate one candidate strain; it reshapes the meaning, scope, and interpretability of the entire in vivo fitness experiment** [1][2].

### Convergent findings across independent evidence lines

The two sources converge on a practical conclusion despite addressing different issues. Source 1 establishes that **strain choice matters biologically**, because clinical isolates such as **198** and **27** are more suitable than **ATCC13950** for sustained mouse lung infection [1]. Source 2 establishes that **strain choice matters technically**, because the clearest genetic manipulation method in the provided sources is for **ATCC13950** [2]. Together, they imply that a usable intratracheal mutant screen requires two properties at once—**in vivo persistence** and **genetic tractability**—but the provided evidence assigns those properties to different backgrounds [1][2].

### The main tension the experiment must solve

This is the core answer to the research question.

If the screen stays in **ATCC13950**, rapid pulmonary clearance means the experiment will be dominated by whole-strain failure, making mutant-specific fitness calls difficult or uninterpretable [1]. If the screen moves to **198** or **27**, the in vivo selection window becomes more viable, but the experiment may lose the benefit of the only explicitly documented knockout framework in the provided sources [2]. Thus, the clearance phenotype constrains both the **biological design** and the **validation strategy** of the screen [1][2].

### What this means for detectable gene classes

Because the experiment must move into more persistent strains and read out within the surviving lung population, the hits it yields will likely be biased toward genes for **early establishment and active persistence in the lung** [1]. Genes that require **long-duration infection**, **post-clearance survival**, **dissemination**, or **type-strain-specific interactions** will systematically fall outside the assay’s strongest detection zone [1][2].

### What no single evidence body resolves

Several crucial points remain unanswered by the provided sources:

- whether a **high-density transposon library** has been built in **198** or **27** — **not found in provided sources**
- how much **library complexity survives intratracheal inoculation** — **not found in provided sources**
- what **optimal sampling timepoints** separate establishment defects from persistence defects in 198 or 27 — **not found in provided sources**
- whether hits found in 198 or 27 can be reconstructed and validated with tools comparable to those shown for ATCC13950 — **not found in provided sources**

These gaps do not undermine the central conclusion. They define its boundary: the evidence is strong on **constraint and scope**, but incomplete on **full end-to-end implementation details** [1][2].

## Alternative Explanations

One competing explanation for mutant dropout in this kind of experiment is **stochastic bottlenecking** rather than true gene-specific fitness loss. If intratracheal infection and host immunity sharply reduce the bacterial population, some mutants may vanish by chance. Source 1 supports concern about strong in vivo strain-dependent clearance, but it does not directly measure bottlenecks in pooled mutant libraries, so the available evidence does not fully distinguish stochastic from deterministic dropout [1].

A second alternative is that a gene identified as affecting “persistence” may actually affect **initial establishment immediately after intratracheal delivery**. In other words, the mutant may never properly seed the lung rather than failing later during chronic residence. Source 1’s infection model is consistent with that possibility, but it does not phase-resolve establishment versus later persistence in a pooled library context [1].

A third alternative is **strain-background dependence**. A gene may be important in ATCC13950 but dispensable in 198 or 27, or vice versa, because the strains differ in virulence and in their interaction with the mouse host [1]. Source 2 underscores that ATCC13950 is a distinct experimental background with demonstrated manipulability [2]. The provided evidence therefore does not justify assuming that a hit list from 198 or 27 would generalize cleanly to ATCC13950 [1][2].

## Limitations & Boundaries

**Taxonomic boundary.**  
These conclusions apply to the **M. intracellulare** strains discussed in the provided sources, especially **ATCC13950**, **198**, and **27** [1][2]. They should not be generalized to all nontuberculous mycobacteria or all members of the **M. avium complex** without additional evidence — **not found in provided sources**.

**Model boundary.**  
The reasoning is limited to the **mouse pulmonary infection model** and specifically to the **intratracheal** framework referenced in the question and supported by source 1’s lung infection context [1]. It does not directly establish what would happen in aerosol, intravenous, dissemination, or human infection settings [1].

**Methodological boundary.**  
Source 1 is a comparative virulence/persistence study, not a Tn-seq experiment [1]. Source 2 demonstrates targeted knockout construction in **ATCC13950**, not a pooled transposon library in **198** or **27** [2]. Therefore, the design implications here are partly **analytical inferences drawn by combining the sources**, not direct reports of a completed library screen [1][2].

**Inferential boundary.**  
The evidence strongly supports the conclusion that rapid ATCC13950 clearance **forces use of more persistent strains and limits detectable fitness phenotypes to those visible within the available lung infection window** [1][2]. It does **not** allow precise specification of inoculum complexity thresholds, bottleneck sizes, exact sampling times, or the eventual empirical hit spectrum in a 198/27 screen — **not found in provided sources**.

## References

[1] *Virulence of Mycobacterium intracellulare clinical strains in a mouse ...* https://pmc.ncbi.nlm.nih.gov/articles/PMC10069106/  
[2] *Construction of knockout mutants in Mycobacterium intracellulare ATCC13950 strain using a thermosensitive plasmid containing negative selection ...* https://pubmed.ncbi.nlm.nih.gov/39041356/
