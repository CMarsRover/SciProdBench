The four‑week clearance of the type strain ATCC13950 mainly constrains what comparisons you can make and which phases of infection you can probe with Tn‑seq, rather than whether you can run the Mi.198/Mi.27 Tn libraries at all.

1. How the rapid clearance of ATCC13950 constrains experimental design
Key facts from the work by Tateishi et al. and related studies:

ATCC13950 (type strain of M. intracellulare) is eliminated from mouse lungs within ~4 weeks after intratracheal infection [1–3].
Because of this, the authors state explicitly that “it is impossible to perform TnSeq in mouse lungs infected with ATCC13950 because ATCC13950 is eliminated within 4 weeks of infection” and that Tn‑seq cannot be used to detect genes required for persistent infection in mice infected with ATCC13950 [1,2].
High‑density Tn libraries and in vivo Tn‑seq were therefore performed only in virulent clinical strains, notably Mi.198 (hypervirulent) and Mi.27, with readouts from Day 1 up to Week 16 post‑infection [1].
This has several concrete consequences for the design of the intratracheal Tn‑mutant‑library infection experiment:

No in vivo Tn‑seq for the type strain

ATCC13950 can be used for:
Genome‑wide in vitro essentiality by Tn‑seq in rich or defined media [4].
In vitro hypoxic pellicle/biofilm essentiality (hypoxia‑adaptation genes) [1,4].
But it cannot be used for:
Direct Tn‑seq measurement of mutant fitness in the mouse lung over time.
Time‑course in vivo fitness profiling (e.g. Day 1 → Week 4 → Week 8, etc.).
So, the in vivo arm must be restricted to strains like Mi.198 and Mi.27 that do persist in lungs long enough to support Tn‑seq.

Loss of a clean “reference strain” baseline in vivo

ATCC13950 is the reference strain for:
“Universal” essential genes (basic growth functions).
Hypoxic pellicle‑associated genes in vitro [1,4].
Because you cannot run in vivo Tn‑seq in ATCC13950, you cannot directly compare:
“Genes required for lung infection in ATCC13950” vs
“Genes required for lung infection in Mi.198/Mi.27”.
Instead, the authors are forced to compare:

In vivo required genes in Mi.198/Mi.27 to
In vitro hypoxic‑pellicle and growth essentiality in ATCC13950 [1].
This is an indirect mapping (lung fitness of clinical strains → hypoxic/biofilm fitness of type strain), not a direct “same in vivo condition, different strain” comparison.

Time‑window of interpretable in vivo selection

Mi.198 and Mi.27 remain in the lungs up to at least 16 weeks and can be sampled repeatedly; their Tn libraries yield hundreds of in vivo fitness genes over Day 1–Week 16 [1].
For ATCC13950, by the time you would want to study true chronic/persistent lung infection, the strain is already cleared. Any transient bottlenecks before Week 4 are not informative about chronic adaptation, and you can’t follow the same library beyond that.
Practical upshot: all in vivo Tn‑seq–based conclusions about persistence must be drawn from Mi.198/Mi.27 only, with no possibility to ask “is this persistence requirement universal across strains, including the type strain?”
Library construction and validation choices

High‑density, well‑validated Tn libraries are expensive and laborious. Given that ATCC13950 cannot be maintained in vivo beyond Week 4, it does not make sense to create and animal‑test a lung‑infection library in this strain.
Instead, ATCC13950 is reserved for in vitro Tn‑seq (growth and hypoxia), while Mi.198 and Mi.27 are used for in vivo Tn‑seq. This division is dictated by rapid clearance, not by biology alone.
2. Which categories of in vivo fitness genes remain untestable (or only partially testable)?
Because you cannot carry out lung Tn‑seq with ATCC13950, certain classes of genes or questions remain untestable in this system.

2.1. Type‑strain–specific persistence genes in vivo
You cannot identify any genes that would be required specifically for persistent infection of the lungs by ATCC13950, because:

The strain never establishes a stable, chronic lung infection: it is cleared.
Tn‑seq requires large, relatively stable bacterial populations at each time point to generate meaningful fitness scores.
Thus, any ATCC13950‑specific pathways that might (hypothetically) allow a low‑grade, long‑term infection in another host setting are invisible to this mouse‑lung model.

Examples of what falls into this “untestable” bucket for the type strain:

Late‑stage stress‑response pathways that only turn on after Week 4 in vivo, such as:
Long‑term oxidative/nitrosative stress management beyond initial macrophage encounter.
Long‑term nutrient scavenging systems required only once easy carbon/nitrogen sources are exhausted.
Genes supporting ultra‑slow growth or quiescence in situ, which might matter for latency‑like states but not for early exponential growth.
In Mi.198/Mi.27, analogous categories can be detected, but you cannot ask whether the same categories are used by ATCC13950 in mouse lungs.

2.2. “Universal” vs strain‑specific persistence requirements
One of the central biological questions is:

Which persistence genes are universal to M. intracellulare vs which are only needed in certain clinical lineages?

The experimental system can:

Identify genes required for long‑term lung infection in Mi.198 and Mi.27.
Compare those to:
In vitro essentiality in ATCC13950.
In vitro hypoxic pellicle essentiality in ATCC13950.
Highlight overlaps such as gluconeogenesis genes (e.g., pckA, glpX), glycine cleavage genes, and ESX/type VII secretion components (eccC5, eccD5, mycP5, espG5) that are important both for hypoxic pellicle formation in ATCC13950 and for in vivo persistence in Mi.198/Mi.27 [1].
But it cannot test:

Whether all genes required for in vivo persistence in Mi.198/Mi.27 are also required for in vivo persistence of ATCC13950 (because ATCC13950 never persists).
Whether some pathways are dispensable in the type strain but obligatory in virulent clinical strains (or vice versa) in the lung environment.
So, “universality” of lung‑persistence genes across strain backgrounds remains untestable, given this rapid clearance.

2.3. ATCC13950‑specific host‑interaction modules in lungs
Some genes are not essential for basic growth or hypoxic pellicle formation in vitro, but could still be important in vivo for:

Evading particular aspects of mouse immunity.
Modulating granuloma architecture.
Exploiting specific metabolic niches in lung tissue.
Because ATCC13950 is rapidly cleared, any type‑strain‑specific host‑interaction modules that might have modest but real contributions to lung fitness cannot be mapped by in vivo Tn‑seq:

Weak or late‑emerging fitness effects (e.g., subtle enhancement of survival after Week 4) will never be observed.
The system only allows you to see such genes in Mi.198/Mi.27; whether they exist or function similarly in ATCC13950 in vivo cannot be tested.
2.4. Genes whose in vivo phenotype depends on very late time points
Even in Mi.198/Mi.27, the window of Tn‑seq sensitivity is strongest where bacterial numbers and diversity remain high (roughly from Day 1 through intermediate weeks). Mutants whose:

Fitness cost appears only very late (e.g., >12–16 weeks), or
Primarily affects the probability of long‑term persistence/regrowth after treatment or immune suppression
are intrinsically harder to measure, and are completely inaccessible in ATCC13950, which never reaches this phase.

In other words, “deep‑chronic‑phase” fitness genes of the type strain are structurally untestable in this mouse model.

3. What can be tested and how the system is used instead
Despite these limitations, the system is still powerful, and its design reflects the constraints:

ATCC13950:

Used for genome‑wide in vitro essentiality and hypoxic pellicle/biofilm Tn‑seq, yielding hundreds of growth‑ and hypoxia‑adaptation genes [1,4].
These define a “reference map” of basic functions and hypoxia‑associated pathways.
Mi.198 and Mi.27:

Used for intratracheal Tn‑mutant‑library infection with readouts from Day 1 to Week 16 in mouse lungs.
629 (Mi.27) and 512 (Mi.198) genes identified as required for in vivo infection at ≥1 time point [1].
Subsets of these overlap with ATCC13950 hypoxic pellicle genes, pointing to:
Gluconeogenesis (pckA, glpX).
Glycine cleavage (gcvT).
Type VII secretion / ESX‑5 system (eccC5, eccD5, mycP5, espG5).
Lipid metabolism (e.g., isocitrate lyase) and transporters (MmpL11), etc. [1].
The authors then infer, rather than directly demonstrate in the type strain, that:

Pathways which are essential for hypoxic pellicle growth in ATCC13950 and for lung persistence in Mi.198/Mi.27 likely represent core hypoxia‑and‑persistence modules in M. intracellulare.
But because of the clearance constraint, they cannot close the loop by showing in vivo Tn‑seq evidence in ATCC13950 itself.

Direct answer to your question
How does the rapid clearance of ATCC13950 constrain the design?

It prevents any in vivo Tn‑seq experiment in mouse lungs using ATCC13950, because the strain is cleared within four weeks.
Therefore, the intratracheal Tn mutant library infection experiment must:
Use persistent, virulent clinical strains (Mi.198, Mi.27) for all in vivo fitness measurements.
Restrict ATCC13950 to in vitro Tn‑seq (basic growth and hypoxic pellicle), using those datasets only as a proxy reference when interpreting clinical‑strain lung fitness data.
It eliminates the possibility of a proper type‑strain control arm in vivo, forcing the study to rely on cross‑context comparisons (ATCC13950 hypoxic pellicle vs Mi.198/Mi.27 lung infection) instead of same‑context, multi‑strain comparisons.
What kinds of in vivo fitness genes remain untestable in this system?

In this specific mouse‑lung, intratracheal‑Tn‑seq framework, the following remain untestable or only incompletely testable:

Type‑strain–specific in vivo persistence genes
Any genes that would be required for long‑term survival of ATCC13950 in lungs (beyond Week 4), including late‑onset stress responses, ultra‑slow‑growth/latency mechanisms, or type‑strain‑specific immune evasion factors.

Strain‑universal vs strain‑specific persistence determinants across in vivo conditions
You cannot tell which Mi.198/Mi.27 lung‑persistence genes are also required for lung persistence in ATCC13950, because the type strain never persists long enough to be studied by Tn‑seq in vivo.

Type‑strain–specific host‑interaction and granuloma‑modulation genes in lungs
Genes that influence lung pathology or immune modulation in ATCC13950 but are:

Nonessential for in vitro growth/hypoxic pellicle, and
Only reveal their fitness role in the lung environment,
cannot be systematically mapped.
Very late‑phase (“deep chronic”) fitness genes in the type strain
Genes whose contribution to fitness appears only after extended infection periods (beyond 4 weeks) are inaccessible in ATCC13950 and only partially accessible even in Mi.198/Mi.27.

In short, the system is excellent for defining in vivo fitness genes of virulent clinical strains and for linking them to core hypoxic/biofilm pathways mapped in the type strain, but it cannot directly test type‑strain persistence genes or universality of lung‑persistence requirements across strain backgrounds, because ATCC13950 is cleared too quickly from mouse lungs.

References
[1] Functional genomics reveals strain‑specific genetic requirements conferring hypoxic growth in Mycobacterium intracellulare. https://pmc.ncbi.nlm.nih.gov/articles/PMC12726824/

[2] Functional genomics reveals strain‑specific genetic requirements conferring hypoxic growth in Mycobacterium intracellulare (preprint versions and reviewer responses). https://elifesciences.org/articles/99426

[3] Virulence of Mycobacterium intracellulare clinical strains in a mouse model of lung infection. https://pmc.ncbi.nlm.nih.gov/articles/PMC10069106/

[4] Genome‑wide identification of essential genes in Mycobacterium intracellulare by transposon sequencing. https://www.nature.com/articles/s41598-020-62287-2