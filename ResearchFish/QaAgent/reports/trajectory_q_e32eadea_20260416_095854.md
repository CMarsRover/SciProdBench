# Trajectory Report — 22c40b4e

> **Generated**: 2026-04-16 02:02 UTC  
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
| Final Score | **0.8333** |
| Iterations | 2 |
| Status | completed |
| Score History | 0.733 → 0.833 |

### Dimension Scores

| Dimension | Score | Weight |
|-----------|-------|--------|
| explicit | 🟢 1.000 | 20% |
| implicit | 🟡 0.667 | 20% |
| synthesis | 🟡 0.500 | 20% |
| citations | 🟢 1.000 | 15% |
| communication | 🟢 1.000 | 10% |
| instruction_following | 🟢 1.000 | 15% |

### Failure Flags

- `I4_no_alternatives`

---

## 3. Decision Log

| Iter | Action | Rule | Triggered By |
|------|--------|------|--------------|
| 0 | `RUN` | Rule 1 | — |
| 1 | `REVISE_A` | Rule 7 | I4_no_alternatives, S1_no_synthesis |
| 2 | `EMIT` | Rule 4 | I4_no_alternatives |

---

## 4. EU-DAG Summary

| 指标 | 值 |
|------|-----|
| Total Nodes | 16 |
| Total Edges | 24 |
| Has Verdict | ✅ |
| Has PremiseCheck | ✅ |
| Citation Coverage | 155.6% |
| Synthesis Edges | 1 |

**Node Type Distribution**:

- `Boundary`: 2
- `Claim`: 4
- `Evidence`: 3
- `Mechanism`: 2
- `PremiseCheck`: 2
- `SubQuestion`: 2
- `Verdict`: 1

---

## 5. Training Tuples (CW-GRPO)

共生成 **1** 个训练三元组 (Q, A_bad, A_good, critique).

### Tuple 1  (score_delta = 0.100)

**Iter pair**: 0 → 1

**A_bad** (score 较低, 15078 chars):

```
## Verdict

The rapid clearance of the type strain **ATCC13950** from mouse lungs within about four weeks strongly constrains any **intratracheal Tn mutant library** experiment by making ATCC13950 a poor background for recovery-based in vivo fitness screening; a library built in that strain would likely collapse before stable, discriminating selection could occur in the lung [1][2]. Consequently, the experiment must use a strain such as **M. intracellulare 198 or 27**, which are reported to persist and/or grow better in mice, but even then the system will preferentially detect genes needed for...
```

**A_good** (score 较高, 17327 chars):

```
## Verdict

The rapid clearance of **M. intracellulare** type strain **ATCC13950** from mouse lungs by about four weeks means it is a poor background for a pooled **intratracheal transposon (Tn) mutant library** infection experiment: the host clears the entire strain too quickly for a robust, recoverable in vivo selection to develop [1]. That constraint pushes the experiment toward the more persistent clinical strains **M.i.198** or **M.i.27**, but it also narrows what the screen can reveal: it will mainly identify genes needed for **early-to-intermediate lung survival/persistence in that spec...
```

**Critique failed dims**: implicit, synthesis

---

## 6. Best Answer (iter 2)

## Verdict

The rapid clearance of **M. intracellulare** type strain **ATCC13950** from mouse lungs by about four weeks means it is a poor background for a pooled **intratracheal transposon (Tn) mutant library** infection experiment: the host clears the entire strain too quickly for a robust, recoverable in vivo selection to develop [1]. That constraint pushes the experiment toward the more persistent clinical strains **M.i.198** or **M.i.27**, but it also narrows what the screen can reveal: it will mainly identify genes needed for **early-to-intermediate lung survival/persistence in that specific mouse setting**, while genes whose roles emerge only in **longer-term chronic infection, other host environments, other anatomical sites, or a less virulent strain background** may remain effectively untestable in this system [1][2].

## Premise Audit

The question contains two embedded assumptions that need tightening.

First, it implicitly treats the clearance of **ATCC13950** as a constraint on an experiment conducted in **198 or 27**. That is only partly true. The most direct consequence of the clearance result is that **ATCC13950 itself is not a suitable library background** for an in vivo lung fitness screen requiring bacterial recovery after several weeks [1]. The reason to move to **198 or 27** is precisely that these strains are reported to be more virulent/persistent in mice than ATCC13950 [1].

Second, the question assumes that once 198 or 27 are used, the system broadly tests “in vivo fitness genes.” The sources support a narrower framing. What becomes testable are genes required under the particular conditions actually achieved in this model—**intratracheal lung infection in mice over the time frame where 198/27 persist** [1]. The sources do **not** provide a direct catalog of all gene classes that would be missed, so any discussion of “untestable” categories is an **analytical inference from the infection dynamics and strain differences**, not a directly enumerated finding [1][2].

## Evidence Body 1: Mouse infection phenotypes define whether a pooled in vivo screen is feasible

The central empirical result comes from the mouse infection study comparing **M. intracellulare** strains [1]. That study reports that the clinical strains **M.i.198** and **M.i.27** were more virulent than the type strain **ATCC13950** in mice, with higher bacterial burdens and more severe lung pathology [1]. Most importantly for experimental design, **ATCC13950 was rapidly cleared from mouse lungs within four weeks**, whereas the clinical strains persisted better over that period [1].

That result constrains a pooled Tn library experiment at the level of **screen logic**, not just strain preference. A pooled in vivo fitness screen depends on recovering a sufficiently complex bacterial population after host selection to compare the output pool to the input pool; if the whole parental strain is largely eliminated by the host within four weeks, then the dominant event is **strain-level failure in the model**, not informative competition among mutants [inference from 1]. In practical terms, rapid whole-strain clearance would make it difficult to distinguish mutants that are specifically attenuated from mutants simply carried along in a collapsing population [inference from 1].

The same study also links the more persistent strains to stronger histopathologic consequences in the lung, including more pronounced inflammatory lesions than the type strain [1]. This matters because bacterial fitness genes are only testable if the host-pathogen environment in which they act actually develops. If ATCC13950 is cleared before substantial persistence-associated pathology emerges, then genes that matter only during prolonged residence in inflamed lung tissue may never face the relevant selective pressure in that background [inference from 1]. Thus, the clearance result is not only a problem of low output CFU; it also means **the biological states needed to reveal some fitness determinants may never occur** [inference from 1].

Source [1] further notes that susceptibility differed in alternative mouse immune backgrounds, including **interferon-γ receptor-deficient mice** [1]. That indicates that measured “in vivo fitness” is conditional on host immunity, not an intrinsic universal property of a bacterial gene. Therefore, even when 198 or 27 are used, the screen identifies genes needed in **that specific host immune context**, not all genes that could matter across mouse backgrounds or human infection states [1].

## Evidence Body 2: Genetic tractability of ATCC13950 highlights the design tradeoff

The second source reports successful construction of knockout mutants in **M. intracellulare ATCC13950** using a thermosensitive plasmid with negative selection [2]. This shows that ATCC13950 is experimentally tractable for targeted genetics [2]. That matters because it clarifies why one might initially consider ATCC13950 for mutational work: it has an available genetic manipulation framework in the provided sources [2].

But when [2] is read together with [1], a key design conflict appears. The strain with demonstrated genetic tractability in the provided literature is **ATCC13950** [2], while the strain shown to be unsuitable for sustained lung infection in mice is also **ATCC13950** [1]. Conversely, the strains with better in vivo persistence for a lung screen are **198 and 27** [1], but the provided sources do not show comparable genetic engineering workflows for those strains [2]. So the rapid clearance of ATCC13950 does not merely suggest a different strain; it forces a tradeoff between **genetic convenience** and **biological suitability for in vivo selection** [1][2].

This tradeoff directly constrains the design of the intratracheal library experiment. If investigators prioritize easy mutant construction and build the library in ATCC13950, the screen risks failing because the host eliminates the background strain too quickly [1][2]. If they instead use 198 or 27 to preserve in vivo recoverability, they gain a usable infection model but may face technical hurdles for library construction and validation that are **not resolved in the provided sources** [2]. That unresolved feasibility issue does not negate the conceptual need to avoid ATCC13950 for the in vivo screen; it simply means the biologically correct background may be harder to engineer [1][2].

A second implication follows from the same contrast. Because ATCC13950 is cleared rapidly, a library experiment in 198 or 27 will have to be designed around the period when those strains remain abundant enough for output recovery [1]. The exact optimal time points, inoculum sizes, and bottleneck thresholds are **not given in the provided sources**, but the general inference is clear: the screen must be timed to capture differential survival **before host clearance or severe bottlenecking erodes library complexity** [inference from 1]. That design pressure exists because the ATCC13950 comparison shows what happens when the strain-background/host combination is too nonpermissive [1].

## Evidence Body 3: What the strain shift from ATCC13950 to 198/27 changes about the class of genes discoverable

The virulence comparison in [1] does more than justify strain selection; it also changes the **selection landscape** of the screen. A library built in **198 or 27** will be screened in a strain background already capable of persisting and causing more severe lung pathology in mice [1]. As an inference from that fact, the recovered hits are most likely to be genes required for:

- surviving the **early innate and developing adaptive pressures** in mouse lungs over the period where 198/27 persist [inference from 1];
- maintaining bacterial burden in a lung environment with the level of inflammation and pathology these strains actually induce [inference from 1];
- fitness in the specific host-pathogen interaction generated by **intratracheal inoculation** in the mouse model used in [1] [1].

The same logic implies categories that may remain poorly testable or untestable in this system.

One category is **genes acting only in very late or chronic infection stages**. Since the core constraint was that ATCC13950 is cleared by four weeks, the move to 198/27 is meant to secure persistence over that initial period [1]. But the sources do not establish a very long chronic infection model extending far beyond the reported comparison window [1]. Therefore, genes whose contribution appears only during later chronic adaptation are unlikely to be strongly exposed by a screen centered on earlier persistence [inference from 1].

A second category is **genes required in anatomical sites other than the lung**. The question specifies an **intratracheal** experiment and the key source focuses on lung burdens and lung pathology [1]. Thus, genes whose major role is in dissemination, bloodstream survival, or persistence in extrapulmonary sites would not be adequately tested in a lung-recovery screen; specific dissemination data are **not found in provided sources** [1].

A third category is **genes whose importance depends on host immune states not represented in the chosen screen**. Because [1] shows altered susceptibility in interferon-γ receptor-deficient mice, the set of bacterial determinants required in one immune background may differ from those required in another [1]. A screen run only in immunocompetent mice, for example, could miss genes that matter primarily under altered IFN-γ signaling conditions, and vice versa [inference from 1].

A fourth category is **genes that are only detectable in a weaker or different strain background**. This is an inference from the strain comparison in [1]. If 198 or 27 carry robust persistence-associated traits that ATCC13950 lacks, then some functions may be buffered, redundant, or simply less limiting in the more virulent backgrounds [inference from 1]. Yet those same functions cannot be cleanly interrogated in ATCC13950 by pooled lung screening because the whole strain is cleared too rapidly [1]. So the very move that makes the screen feasible may also hide genes whose fitness effects would be visible only in a less virulent genomic context [inference from 1].

## Cross-Cutting Synthesis

Taken together, the sources point to a single overarching conclusion: **the rapid clearance of ATCC13950 does not just suggest using 198 or 27; it fundamentally redefines both the feasible experimental design and the biological question the screen can answer** [1][2].

Across the evidence bodies, there is strong convergence on the following chain of reasoning. Source [1] shows that ATCC13950 fails to persist in mouse lungs for even the first month, while 198 and 27 persist better and induce more severe lung disease [1]. Source [2] shows that ATCC13950 has a workable genetics toolkit [2]. Synthesizing those two lines, the design problem becomes: the strain that is easiest to manipulate is not the strain that supports a meaningful in vivo lung selection, and the strains that support selection are not the strains for which equivalent genetic convenience is shown in the provided sources [1][2].

That synthesis answers the root question more directly than treating the sources separately. The clearance of ATCC13950 constrains the intratracheal Tn library experiment in **three linked ways**:

1. **Background choice is constrained**: the library should not be screened in ATCC13950 if the goal is to recover a selected output pool after several weeks, because host-mediated elimination of the parental background would dominate the result [1].  
2. **Timing is constrained**: the readout must occur during the period when 198/27 still provide sufficient bacterial recovery and before bottlenecking becomes overwhelming; precise timing is not given, but the need for such timing follows from the clearance comparison [inference from 1].  
3. **Interpretation is constrained**: hits from 198/27 will be genes required for fitness in a more virulent, more persistent strain background in this mouse lung model—not a universal inventory of all genes relevant to M. intracellulare infection [1].

There is also a useful tension across the evidence. Using 198/27 corrects the immediate failure mode of ATCC13950 clearance, but it does not create an unrestricted fitness assay. Instead, it shifts the assay toward determinants of **persistence in a strain already adapted to persist better in mice** [1]. That means the screen gains power for one question—what genes support lung survival in a persistent clinical strain—but loses power for others—what genes explain the difference between a rapidly cleared type strain and a persistent clinical isolate, or what genes matter only in later chronic disease or other immune contexts [1][2].

No single source resolves that whole design space. [1] tells us which strains persist and which do not [1]. [2] tells us ATCC13950 is engineerable [2]. Only by combining them do we see the deeper implication: **ATCC13950 clearance creates both a feasibility boundary and a discovery boundary**. Feasibility is lost if one uses ATCC13950 directly; discovery breadth is narrowed when one shifts to 198/27 because the screen now samples only the selective pressures present in that specific persistent-strain mouse lung model [1][2].

## Alternative Explanations

A plausible core explanation is that ATCC13950 is rapidly cleared because it lacks determinants needed for persistence in mouse lungs, making it intrinsically unsuitable as a pooled in vivo screening background [1]. A competing explanation is less gene-specific: the intratracheal mouse model may impose a severe **host bottleneck** or otherwise be poorly matched to ATCC13950, so the issue is not “missing virulence genes” in a narrow sense but a model-strain incompatibility that collapses the population before mutant-level differences can be resolved [inference from 1].

The provided sources only partly distinguish these possibilities. Source [1] supports a genuine strain-dependent biological difference because 198 and 27 behave differently from ATCC13950 in the same general mouse setting, with higher burdens and more pathology [1]. But [1] does not identify the exact mechanistic basis of that difference—whether it reflects immune evasion, intracellular survival, growth rate, stress tolerance, or some combination [1]. Source [2] addresses mutant construction in ATCC13950, not the mechanistic cause of its rapid clearance [2]. So the evidence clearly distinguishes **screen feasibility** between strain backgrounds, but it does **not** fully distinguish whether the underlying cause is a specific virulence deficit versus a broader strain-model mismatch [1][2].

A second alternative explanation concerns “missing genes” in a 198/27 screen. One might argue that genes not recovered as hits are unimportant in vivo. The evidence does not support that inference. Non-detection could instead reflect that the relevant condition never occurred in the assay—late chronic disease, another tissue niche, another immune background, or a weaker strain background where the function is not redundant [1]. Thus, absence of a phenotype in this screen would not equal biological irrelevance [1].

## Limitations & Boundaries

**Taxonomic boundary.** These conclusions are limited to the **M. intracellulare** strains explicitly discussed in the sources—ATCC13950, M.i.198, and M.i.27 [1][2]. They should not be generalized to all MAC organisms or all mycobacteria without additional evidence.

**Methodological boundary.** Neither source directly reports an **intratracheal Tn mutant library infection experiment** in 198 or 27 [1][2]. The design implications discussed here are therefore **inferences** from comparative mouse infection data [1] plus genetic tractability data for ATCC13950 [2], not direct outcomes of a published Tn-seq study.

**Inferential boundary.** The sources do not enumerate exact molecular categories of “untestable” genes [1][2]. The most defensible categories are context-defined ones: genes acting only during later chronic infection, outside the lung, in different host immune settings, or in less virulent strain backgrounds [inference from 1]. More specific pathway-level claims are **not found in provided sources**.

**Host-model boundary.** Because [1] includes altered susceptibility in interferon-γ receptor-deficient mice, conclusions about in vivo fitness are conditional on host genotype and immune context [1]. A gene required in one mouse background may not be required in another.

**Operational boundary.** Source [2] demonstrates targeted mutagenesis in ATCC13950, but comparable engineering feasibility for **198 or 27** is **not shown in the provided sources** [2]. So while the biological rationale for choosing 198/27 is strong [1], the practical ease of constructing and validating a high-complexity library in those strains remains unresolved from the current evidence [2].

## References

[1] *Virulence of Mycobacterium intracellulare clinical strains in a mouse ...* PMC10069106.  
[2] *Construction of knockout mutants in Mycobacterium intracellulare ATCC13950 strain using a thermosensitive plasmid containing negative selection ...* PubMed 39041356.
