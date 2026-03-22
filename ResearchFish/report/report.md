<roadmap>
roadmap:
  anchor:
    core_question: "How do histone deacetylase inhibitors (HDACis) impair innate immune signaling?"

  citation_map:

    derivative:
      narrative_role: >
        Foundational work the anchor directly builds upon, inherits from, or extends.
        These establish that deacetylase activity is required for type I IFN signaling and
        innate antiviral gene expression, and outline acetylation-dependent regulation
        of STAT1/ISGF3. They provide the mechanistic bedrock for understanding HDACi-induced
        dysregulation of innate immunity discussed in the anchor.
      papers:
        - id: "ext_PNAS_ISG_HDAC2003"
          title: "Induction of interferon-stimulated gene expression and antiviral state require histone deacetylase activity"
          year: 2003
          relevance: "Demonstrates that HDAC activity is essential for IFN-stimulated gene (ISG) induction and the antiviral state; HDACis block ISRE-driven transcription."
          cognitive_nodes:
            claim:      ["HDAC activity is required for transcriptional induction of ISGs and for establishing an antiviral state."]
            mechanism:  ["Deacetylation at ISG promoters and/or co-regulator cycling enables ISGF3-dependent transcription."]
            evidence:   ["HDAC inhibitors such as TSA block IFN-induced ISRE reporter activation and ISG expression; antiviral protection is lost."]
            boundary:   ["Findings shown in cell lines; upstream IRF3 activation can still occur independently."]
            experiment: ["Reporter assays with ISRE promoters; qPCR/immunoblots of ISGs; viral protection assays ± HDACi ± IFN."]
        - id: "ext_JBC_STAT1_HDAC2004"
          title: "Requirement of histone deacetylase activity for signaling by STAT1"
          year: 2004
          relevance: "Shows that HDAC activity is necessary for STAT1 signaling; HDACis prevent STAT1 phosphorylation and downstream responses to IFN."
          cognitive_nodes:
            claim:      ["HDAC activity is essential for STAT1 signaling downstream of IFN receptors."]
            mechanism:  ["HDAC inhibition reduces STAT1 Tyr701 phosphorylation and nuclear accumulation independent of receptor levels."]
            evidence:   ["Butyrate, TSA, SAHA prevent IFNγ-induced STAT1 phosphorylation and IRF1 induction."]
            boundary:   ["Observed primarily for IFNγ/STAT1; receptor expression unaffected."]
            experiment: ["Immunoblotting of phospho-STAT1; nuclear translocation assays; IRF1 transcription analyses ± HDACi."]
        - id: "Kramer_2009_STAT1_switch"
          title: "A phosphorylation–acetylation switch regulates STAT1 signaling"
          year: 2009
          relevance: "Proposes that STAT1 acetylation at Lys410/413 counteracts phosphorylation, nuclear translocation, and ISG transcription; implies HDACs promote STAT1 deacetylation to enable signaling."
          cognitive_nodes:
            claim:      ["STAT1 acetylation opposes IFN-induced STAT1 phosphorylation and function."]
            mechanism:  ["Acetylated STAT1 fails to undergo efficient phosphorylation/nuclear import; HDAC activity maintains STAT1 in a deacetylated, signal-competent state."]
            evidence:   ["HDAC inhibition or p300 overexpression increases STAT1 acetylation and reduces phosphorylation and ISG expression."]
            boundary:   ["Contested by later studies; cell-type dependence likely."]
            experiment: ["Mutational analysis of STAT1 K410/K413; acetylation and phosphorylation immunoblots; reporter gene assays."]
        - id: "ref_39"
          title: "Positive and negative regulation of the innate antiviral response and beta interferon gene expression by deacetylation"
          year: 2006
          relevance: "Shows that deacetylation is required for IFNβ enhanceosome activity and indicates HDACis prevent virus/dsRNA-induced IFNβ expression; supports need for deacetylation in early innate responses."
          cognitive_nodes:
            claim:      []
            mechanism:  []
            evidence:   []
            boundary:   []
            experiment: []
        - id: "PNAS_2019_HDAC4_IFN"
          title: "Histone deacetylase 4 promotes type I interferon signaling and restricts DNA/RNA virus replication"
          year: 2019
          relevance: "Identifies HDAC4 as a positive regulator of IFN-I signaling; genetic loss reduces ISG induction and antiviral defense, implying HDAC inhibition can blunt IFN responses."
          cognitive_nodes:
            claim:      ["HDAC4 is required for optimal IFN-I signaling and antiviral restriction."]
            mechanism:  ["HDAC4 interacts with components of the IFN pathway (STATs/ISGF3 or co-regulators) to enable ISG transcription."]
            evidence:   ["HDAC4 knockdown/knockout reduces ISG expression and enhances HSV-1/VACV replication; rescue experiments confirm specificity."]
            boundary:   ["Findings in selected cell types and viruses; isoform specificity matters."]
            experiment: ["CRISPR/siRNA of HDAC4; viral replication assays; ISG qPCR; co-IP with signaling proteins."]
        - id: "PNAS_2012_Hdac3_inflammatory"
          title: "Requirement for the histone deacetylase Hdac3 for the inflammatory gene response"
          year: 2012
          relevance: "Shows Hdac3 is required for inflammatory gene induction downstream of TLR/NF-κB; broad HDAC inhibition can attenuate innate inflammatory transcription."
          cognitive_nodes:
            claim:      ["Hdac3 is essential for full inflammatory gene activation."]
            mechanism:  ["Hdac3 coordinates deacetylation needed for productive chromatin engagement by NF-κB and coactivators."]
            evidence:   ["Hdac3-deficient macrophages show impaired TLR-induced gene expression; ChIP indicates altered chromatin dynamics."]
            boundary:   ["Context and gene-selectivity; effects vary by gene/promoter."]
            experiment: ["Hdac3 KO macrophages; TLR stimulation; RNA-seq; ChIP of NF-κB/cofactors ± LPS."]

    supportive:
      narrative_role: >
        Supporting evidence that validates and elaborates how HDACis blunt innate signaling:
        impair JAK–STAT/ISGF3 transcription, dampen upstream DNA sensing (cGAS–STING),
        and reduce innate effector functions (NK cytotoxicity, antigen processing), as
        observed by the anchor’s scRNA-seq and functional assays.
      papers:
        - id: "ref_30"
          title: "In vivo analysis of the effect of panobinostat on cell-associated HIV RNA and DNA levels and latent HIV infection"
          year: 2016
          relevance: "Confirms panobinostat reverses latency but does not reduce reservoir, motivating scrutiny of immune impairments during HDACi treatment."
          cognitive_nodes:
            claim:      []
            mechanism:  []
            evidence:   []
            boundary:   []
            experiment: []
        - id: "ext_JEM_BRD4_2018"
          title: "HDAC stimulates gene expression through BRD4 availability in interferon-stimulated gene programs"
          year: 2018
          relevance: "Shows HDAC1/2 promote ISG transcription by regulating BRD4 availability; HDACi reduces ISG expression consistent with impaired IFN responses."
          cognitive_nodes:
            claim:      ["HDAC1/2 activity can facilitate, not repress, ISG transcription."]
            mechanism:  ["HDACs modulate chromatin and BRD4 occupancy at ISG promoters, enabling productive elongation."]
            evidence:   ["HDAC overexpression boosts ISG54; HDAC inhibition reduces ISG expression; ChIP shows BRD4 redistribution."]
            boundary:   ["Isoform- and gene-specific effects; pharmacologic vs genetic perturbations may differ."]
            experiment: ["Gain/loss of HDAC1/2; ChIP-seq for BRD4; ISG expression assays ± IFN ± HDACi."]
        - id: "ref_38"
          title: "Latency reversal agents modulate HIV antigen processing and presentation to CD8 T cells"
          year: 2020
          relevance: "HDACis reduce cytosolic peptidase activities, altering antigen processing; infers impaired innate-adaptive crosstalk under HDACi."
          cognitive_nodes:
            claim:      ["LRAs, including HDACis, alter proteasome/peptidase activities and antigen presentation."]
            mechanism:  ["Reduced peptidase activities change peptide repertoire on MHC-I, affecting immune recognition."]
            evidence:   ["Ex vivo infected CD4 T-cells ± HDACi show altered peptidase activity and presented peptides."]
            boundary:   ["Cell type-specific; LRA-specific differences."]
            experiment: ["Mass spectrometry of presented peptides; enzymatic assays of peptidases ± HDACi."]
        - id: "ref_50"
          title: "Histone deacetylase inhibitors suppress natural killer cell cytolytic activity"
          year: 2007
          relevance: "Demonstrates HDACis directly impair NK cytotoxic function and activation receptor expression."
          cognitive_nodes:
            claim:      ["HDACis inhibit NK cell cytotoxicity at therapeutic concentrations."]
            mechanism:  ["Decreased NKp46/NKp30, impaired granule exocytosis, reduced NF-κB activation in NK cells."]
            evidence:   ["IL-2–activated NK cells treated with SAHA/valproate show suppressed lysis of leukemic targets."]
            boundary:   ["Effects measured in vitro; IL-2 activation context."]
            experiment: ["Cytotoxicity assays; flow cytometry for receptors; degranulation assays ± HDACi."]
        - id: "ref_37"
          title: "Histone Deacetylase Inhibitors Impair the Elimination of HIV-Infected Cells by Cytotoxic T-Lymphocytes"
          year: 2014
          relevance: "Shows HDACis hinder CTL killing of infected cells; supports broad immune effector impairment during HDACi exposure."
          cognitive_nodes:
            claim:      []
            mechanism:  []
            evidence:   []
            boundary:   []
            experiment: []
        - id: "Panobinostat_cGAS-STING_2025"
          title: "Panobinostat suppresses cGAS–STING pathway activation and reduces antitumor immune responses"
          year: 2025
          relevance: "Screens epigenetic drugs and identifies panobinostat as a suppressor of cGAS–STING signaling and type I IFN production."
          cognitive_nodes:
            claim:      ["Panobinostat suppresses cGAS–STING activation and downstream IFN responses."]
            mechanism:  ["Interferes with cGAS–STING signaling components and/or transcription of cGAS–STING-dependent genes."]
            evidence:   ["Reporter assays and cytokine readouts show diminished STING activation under panobinostat."]
            boundary:   ["Demonstrated in cancer/immunology models; mechanism may be cell-type specific."]
            experiment: ["Drug screen of epigenetic modulators; STING agonist stimulation ± panobinostat; IFN/ISG measurements."]
        - id: "HDAC6_TRIM56_cGASSTING_2024"
          title: "HDAC6 deacetylates TRIM56 to negatively regulate cGAS–STING signaling"
          year: 2024
          relevance: "Defines isoform-specific regulation: HDAC6 restrains cGAS–STING; inhibiting HDAC6 enhances IFN, implying broad-spectrum HDACis blend opposing isoform effects."
          cognitive_nodes:
            claim:      ["HDAC6 negatively regulates cGAS–STING and IFN production by deacetylating TRIM56."]
            mechanism:  ["TRIM56 acetylation status controls cGAS–STING activation; HDAC6 promotes deacetylation, attenuating signaling."]
            evidence:   ["HDAC6 deficiency enhances cGAS–STING and IFN in vitro and in vivo; biochemical assays on TRIM56 acetylation."]
            boundary:   ["Isoform-specific; class I pan-HDAC inhibitors may have net different effects."]
            experiment: ["HDAC6 KO/siRNA; STING activation assays; acetyl-TRIM56 immunoprecipitation; IFN measurements."]
        - id: "IFNg_STAT1_block_2012"
          title: "Histone deacetylase inhibitors block IFNγ-induced STAT1 phosphorylation"
          year: 2012
          relevance: "Corroborates that HDACis impair STAT1 phosphorylation and downstream signaling in response to IFNγ."
          cognitive_nodes:
            claim:      ["HDACis inhibit IFNγ-induced STAT1 Tyr701 phosphorylation."]
            mechanism:  ["Increased STAT1 acetylation and/or altered upstream kinase engagement underlies impaired phosphorylation."]
            evidence:   ["Cell signaling analyses show reduced p-STAT1 after HDACi treatment upon IFNγ stimulation."]
            boundary:   ["Primarily IFNγ; IFNα/β pathways likely similarly affected via STAT1/2."]
            experiment: ["Western blots of p-STAT1; time-course ± HDACi ± IFNγ."]

    contrastive:
      narrative_role: >
        Alternative or conflicting findings highlighting context- and isoform-specific
        outcomes: instances where HDAC activity represses certain inflammatory genes or where
        the STAT1 acetylation switch is disputed. These underscore that HDACi effects on innate
        signaling are pathway-, gene-, and isoform-dependent.
      papers:
        - id: "Antunes_2011_STAT1"
          title: "STAT1 signaling is not regulated by a phosphorylation–acetylation switch"
          year: 2011
          relevance: "Challenges the STAT1 acetylation-switch model; questions whether acetylation at K410/413 regulates STAT1 phosphorylation."
          cognitive_nodes:
            claim:      ["STAT1 signaling does not depend on the proposed phosphorylation–acetylation switch."]
            mechanism:  ["Acetylation at K410/413 not required to regulate STAT1 phosphorylation in tested systems."]
            evidence:   ["Mutant/biochemical analyses fail to reproduce switch effects across conditions."]
            boundary:   ["Cell-type and methodological differences may explain discrepancies."]
            experiment: ["STAT1 mutagenesis; phosphorylation/acetylation assays; IFN response readouts."]
        - id: "RelA_p65_TSA_1998"
          title: "The p65 (RelA) subunit of NF-κB interacts with HDACs; HDAC inhibition increases TNF-induced IL-8"
          year: 1998
          relevance: "Shows that HDAC inhibition can enhance certain NF-κB–dependent inflammatory genes (e.g., IL-8), contrasting with global innate suppression in other contexts."
          cognitive_nodes:
            claim:      ["HDACs associate with NF-κB; HDAC inhibition can increase NF-κB target gene expression."]
            mechanism:  ["HDAC inhibition increases RelA acetylation, enhancing transcription at specific promoters."]
            evidence:   ["TSA increases basal and TNF-induced IL-8 transcription."]
            boundary:   ["Gene- and promoter-selective; innate responses are not uniformly suppressed by HDACis."]
            experiment: ["Reporter assays; ChIP for RelA; cytokine measurements ± TSA ± TNF."]
        - id: "Frontiers_2024_HDAC8_RIGI"
          title: "Histone deacetylase 8 promotes innate antiviral immunity by supporting RIG-I–mediated interferon production"
          year: 2024
          relevance: "Reports HDAC8 as a positive regulator of RIG-I signaling; implies that selective HDAC8 inhibition could dampen, not enhance, innate signaling, differing by isoform."
          cognitive_nodes:
            claim:      ["HDAC8 supports RIG-I–mediated IFN induction and antiviral defense."]
            mechanism:  ["HDAC8 facilitates downstream signaling from RIG-I to IRF3/7 and IFN production."]
            evidence:   ["HDAC8 perturbation alters VSV replication and IFN levels."]
            boundary:   ["Virus- and cell-type specific; class-selective inhibitors differ from pan-HDACis."]
            experiment: ["Viral infection assays; IFN/ISG measurement; HDAC8 knockdown/overexpression."]

  synthesis:
    key_themes:
      - "HDAC activity is required at multiple nodes of innate immunity: for JAK–STAT/ISGF3-driven ISG transcription and for certain upstream sensors/cofactors."
      - "Broad-spectrum HDACis impair innate immune signaling outputs (ISGs) and effector functions (NK cytotoxicity), contributing to immune evasion during latency reversal."
      - "Isoform- and pathway-specificity: class I HDACs (HDAC1/2/3/4) often promote IFN signaling; HDAC6 can restrain cGAS–STING; net effects of pan-HDACis blend opposing influences."
      - "Context dependence: NF-κB-controlled genes can be enhanced by HDACi, while IFN programs are commonly blunted; cell type and promoter architecture govern outcomes."
    consensus_points:
      - "Multiple studies agree that deacetylase activity is needed for efficient ISG induction and antiviral state; HDACis diminish STAT1/ISGF3-dependent transcription."
      - "HDACis impair cytotoxic effector functions, notably NK cell degranulation and receptor expression, and can alter antigen processing in targets."
      - "HDAC isoform selectivity matters; pan- versus isoform-selective inhibition yields different innate immune consequences."
    open_debates:
      - "Whether a STAT1 phosphorylation–acetylation switch universally regulates IFN signaling remains disputed."
      - "The extent to which HDACis modulate upstream DNA/RNA sensing (cGAS–STING, RIG-I/MDA5) varies by isoform, compound, and model."
      - "Gene-specific NF-κB responses to HDACis can increase or decrease; determinants of this directionality are incompletely defined."
    knowledge_gaps:
      - "Systematic, isoform-resolved mapping of HDAC roles across innate pathways in primary human immune subsets."
      - "Pharmacodynamic windows and dosing strategies that preserve latency reversal while minimizing innate immune suppression."
      - "Mechanistic integration of chromatin deacetylation with non-histone substrate acetylation (e.g., STAT1, TRIM56) across signaling contexts."
</roadmap>

<report>
Title: Mechanisms by Which HDAC Inhibitors Impair Innate Immune Signaling

Introduction
Histone deacetylases (HDACs) regulate acetylation of histone and non-histone proteins, shaping chromatin accessibility and signaling. Broad-spectrum HDAC inhibitors (HDACis) such as vorinostat (SAHA), panobinostat, and valproic acid are used as latency-reversing agents (LRAs) to reactivate HIV-1 from latency, yet they often fail to reduce the viral reservoir, partly because they dysregulate immune functions required for clearing reactivated cells (ref_30; ref_37; ref_50). The anchor study reported that panobinostat reprograms CD4 T cells to be refractory to type I IFN, dampening IFN-driven antiviral gene expression and broader innate immune signaling, and that exogenous IFN cannot fully overcome this inhibition. Here, we synthesize the mechanistic literature explaining how HDACis impair innate immune signaling at multiple nodes—from IFN receptor signaling to upstream nucleic acid sensing and downstream effector functions.

1. Deacetylation is required for type I IFN signaling and ISG transcription
Foundational work established that HDAC activity is necessary for induction of interferon-stimulated genes (ISGs) and establishment of the antiviral state. In classic PNAS studies, HDAC inhibitors such as trichostatin A (TSA) suppress IFN-induced ISRE-dependent transcription and abrogate antiviral protection, demonstrating that deacetylation enables ISGF3-dependent transcription (ext_PNAS_ISG_HDAC2003: claim, evidence). Mechanistically, deacetylation at ISG promoters and cofactor cycling are required to form a transcriptionally competent complex (ext_PNAS_ISG_HDAC2003: mechanism).

At the level of the JAK–STAT cascade, HDAC activity is essential for STAT1 signaling. JBC 2004 showed that butyrate, TSA, and SAHA prevent IFNγ-induced STAT1 Tyr701 phosphorylation and nuclear accumulation without altering IFN receptor expression, leading to deficient induction of STAT1 target genes (ext_JBC_STAT1_HDAC2004: claim, evidence, experiment). This aligns with the anchor’s observation that panobinostat-treated T cells become refractory to exogenous type I IFN despite preserved upstream sensing of interferon in control conditions.

The specific relationship between STAT1 acetylation and phosphorylation remains debated. Krämer et al. proposed a phosphorylation–acetylation switch in which STAT1 acetylation at Lys410/413 counteracts phosphorylation, nuclear translocation, and ISG transcription; HDAC activity maintains STAT1 in a deacetylated, signal-competent state (Kramer_2009_STAT1_switch: claim, mechanism, evidence). Conversely, other work found STAT1 signaling was not governed by this switch in their systems (Antunes_2011_STAT1: claim), highlighting potential cell-type or stimulus-specific regulation.

Beyond STAT1, deacetylation contributes to early innate responses at the IFN-β locus. Work in MCB demonstrated that deacetylation is required for IFNβ enhanceosome activity; protein deacetylase inhibitors prevent virus/dsRNA-induced IFNβ expression even though IRF3 activation still occurs (ref_39). This dichotomy resonates with the anchor’s conclusion that IRF3-driven programs can remain inducible while IFN signaling outputs are suppressed by HDACis.

Recent mechanistic insights show that HDACs can act as coactivators at ISG loci. JEM 2018 reported that HDAC1/2 promote ISG transcription by maintaining BRD4 availability at interferon-responsive promoters; HDAC inhibition reduced ISG expression and redistributed BRD4 (ext_JEM_BRD4_2018: claim, mechanism, evidence). Isoform-specific studies further identify HDAC4 as a positive regulator of type I IFN signaling: HDAC4 deficiency reduces ISG induction and enhances DNA/RNA virus replication, implying that inhibition of HDAC4 may blunt IFN responses (PNAS_2019_HDAC4_IFN: claim, evidence).

Taken together, these studies explain the anchor’s transcriptomic finding that panobinostat broadly downregulates IFN signaling and ISG modules and renders T cells refractory to exogenous IFN. They also rationalize why adding type I IFNs cannot fully restore ISG induction in the presence of a pan-HDACi.

2. Upstream innate sensing pathways: cGAS–STING and RIG-I/MDA5
HDAC roles extend upstream of IFNAR signaling to nucleic acid sensors. Selective and pan-inhibitors can differentially tune cGAS–STING. Isoform-focused work indicates HDAC6 deacetylates TRIM56 to negatively regulate cGAS–STING; HDAC6 deficiency enhances STING activation and IFN production in vitro and in vivo (HDAC6_TRIM56_cGASSTING_2024: claim, mechanism, evidence). In contrast, an epigenetic drug screen identified panobinostat as a suppressor of cGAS–STING activation and IFN responses, reducing reporter activity and cytokine outputs upon STING agonism (Panobinostat_cGAS-STING_2025: claim, evidence). These seemingly opposing findings underscore isoform- and compound-specific effects that a broad-spectrum inhibitor blends into a net phenotype—consistent with the anchor’s observation of dampened IFN signaling programs after panobinostat.

For RNA sensing pathways, isoform-specific dependencies also emerge. Recent work suggests HDAC8 supports RIG-I–mediated interferon production and antiviral immunity against VSV (Frontiers_2024_HDAC8_RIGI: claim, evidence). Thus, inhibition of HDAC8 could dampen RIG-I responses, while inhibition of HDAC6 may enhance STING responses—reinforcing that the net effect of a given HDACi on innate signaling reflects its isoform selectivity and cellular context.

In parallel, Hdac3 has been shown to be required for a broad inflammatory gene response downstream of TLR/NF-κB stimulation in macrophages (PNAS_2012_Hdac3_inflammatory: claim, evidence), implying that HDAC inhibition can attenuate TLR-induced innate transcription at many loci.

3. Gene- and pathway-specific outcomes: IRF3 and NF-κB
Not all innate signaling outputs are uniformly suppressed by HDACis. The MCB 2006 study (ref_39) suggests IRF3 activation and nuclear translocation can proceed while IFNβ transcription is still dependent on deacetylation, indicating promoter-specific chromatin requirements. For NF-κB, early biochemical work showed that HDACs associate with RelA/p65 and that HDAC inhibition can increase p65 acetylation, enhancing transcription of certain targets such as IL-8 (RelA_p65_TSA_1998: claim, evidence). Thus, in some contexts HDACis may potentiate specific pro-inflammatory genes even as they blunt IFN programs—consistent with the anchor’s emphasis that not all antiviral or inflammatory genes behave similarly under HDACi exposure.

4. HDACis impair innate effector functions and antigen processing
Beyond signaling, HDACis diminish key effector functions. In NK cells, SAHA and valproic acid at therapeutic concentrations reduce cytolytic activity, downregulate activating receptors NKp46/NKp30, and impair granule exocytosis and NF-κB activation (ref_50: claim, mechanism, evidence). In adaptive cytotoxicity, HDACis reduce CTL-mediated elimination of infected cells (ref_37), and latency reversal agents including HDACis reduce cytosolic peptidase activities in CD4 T cells, altering antigen processing and MHC-I peptide display (ref_38: claim, mechanism, evidence). These effects diminish immune recognition and killing of reactivated, infected targets—directly relevant to HIV shock-and-kill strategies and consistent with the anchor’s functional findings that panobinostat-treated cells are less susceptible to immune elimination unless sensitized by exogenous IFN and antibody-dependent mechanisms.

5. Integrating mechanisms with the anchor’s observations
The anchor reported that panobinostat exposure:
- Globally reduced expression of genes mediating IFN-driven antiviral immunity and rendered T cells refractory to exogenous IFN-I.
- Did not prevent IRF3-driven programs entirely but reduced downstream IFN signaling outputs.
- Increased Env surface accumulation on reactivating cells and imposed a pre-budding block (not the focus here), and that exogenous IFNα/β sensitized targets for NK-mediated ADCC without restoring canonical IFN signaling.

Mechanistically, these observations align with the requirement for HDAC activity at multiple points:
- At ISG promoters and within the ISGF3/STAT1 axis (ext_PNAS_ISG_HDAC2003; ext_JBC_STAT1_HDAC2004; ref_39; ext_JEM_BRD4_2018; PNAS_2019_HDAC4_IFN), explaining the failure of exogenous IFN to induce ISGs under panobinostat.
- At upstream DNA sensing where panobinostat suppresses cGAS–STING activation (Panobinostat_cGAS-STING_2025), potentially reducing basal tonic IFN signaling that maintains an antiviral state.
- In effector cells, where HDACis impair NK cytotoxicity (ref_50) and CTL function (ref_37), necessitating strategies (e.g., type I IFN preconditioning and ADCC) to overcome these deficits, as demonstrated by the anchor.

Discussion: Themes, consensus, debates, and gaps
Key themes:
- HDAC activity is required for robust innate immune signaling at several levels, especially for JAK–STAT/ISGF3-dependent ISG transcription. HDACis blunt these outputs, contributing to an immunosuppressed state that undermines clearance of reactivated infected cells.
- Isoform- and pathway-specificity is crucial: HDAC1/2/3/4 often act positively on IFN programs, while HDAC6 restrains cGAS–STING; pan-HDACis blend these effects, often yielding net IFN suppression in T cells like those analyzed in the anchor.
- Innate effector functions are direct targets of HDACis: NK cell degranulation and receptor expression decline; antigen processing in target cells is altered, compounding signaling defects.

Consensus points:
- Multiple studies (ext_PNAS_ISG_HDAC2003; ext_JBC_STAT1_HDAC2004; ref_39; ext_JEM_BRD4_2018; PNAS_2019_HDAC4_IFN) agree that deacetylase activity is a positive requirement for ISG induction and antiviral states. HDACis, therefore, suppress IFN signaling outputs.
- HDACis reduce NK cytolytic function (ref_50) and CTL killing (ref_37), and modify antigen processing (ref_38), supporting a broad immunosuppressive profile relevant to cure strategies.

Open debates:
- The STAT1 phosphorylation–acetylation switch proposed by Krämer et al. (Kramer_2009_STAT1_switch) is not universally observed (Antunes_2011_STAT1). Resolving this requires isoform- and cell-type-specific acetylation mapping and standardized assays.
- Effects on upstream sensors are isoform-dependent: inhibiting HDAC6 can enhance STING signaling (HDAC6_TRIM56_cGASSTING_2024), yet panobinostat suppresses STING outputs (Panobinostat_cGAS-STING_2025). Determining the net consequences across primary cell types under clinically relevant exposures remains an open area.

Knowledge gaps and implications:
- We lack comprehensive, isoform-resolved maps of HDAC function across innate pathways in primary human immune subsets. Such maps would guide rational selection of LRAs and co-therapies that minimize innate suppression.
- Optimizing dosing and timing to preserve latency reversal while retaining innate effector integrity is a critical translational challenge.
- Mechanistic integration across histone and non-histone substrates (e.g., STAT1, TRIM56) underlies context-specific outcomes and should be interrogated with proteome-wide acetylation and chromatin occupancy profiling under clinical HDACi exposures.

Conclusions
HDACis impair innate immune signaling principally by disabling type I IFN signaling outputs (e.g., ISG transcription via ISGF3/STAT1), with contributions from upstream sensor modulation (cGAS–STING, RIG-I) and downstream effector inhibition (NK/CTL function, antigen processing). These mechanisms explain the anchor’s observations of panobinostat-induced IFN refractoriness and support combination strategies that counterbalance innate suppression—for example, preconditioning with type I IFNs to boost ADCC while acknowledging that canonical ISG induction may remain blunted. Future efforts should emphasize isoform-selective HDAC modulation and schedule optimization to maintain antiviral innate immunity during latency reversal.

References (by id/title)
- ext_PNAS_ISG_HDAC2003. Induction of interferon-stimulated gene expression and antiviral state require histone deacetylase activity.
- ext_JBC_STAT1_HDAC2004. Requirement of histone deacetylase activity for signaling by STAT1.
- Kramer_2009_STAT1_switch. A phosphorylation–acetylation switch regulates STAT1 signaling.
- ref_39. Positive and negative regulation of the innate antiviral response and beta interferon gene expression by deacetylation.
- PNAS_2019_HDAC4_IFN. Histone deacetylase 4 promotes type I interferon signaling, restricts viral replication.
- PNAS_2012_Hdac3_inflammatory. Requirement for Hdac3 for inflammatory gene response.
- ext_JEM_BRD4_2018. HDAC stimulates gene expression through BRD4 availability in ISG programs.
- Panobinostat_cGAS-STING_2025. Panobinostat suppresses cGAS–STING activation.
- HDAC6_TRIM56_cGASSTING_2024. HDAC6 deacetylates TRIM56 to negatively regulate cGAS–STING.
- Frontiers_2024_HDAC8_RIGI. HDAC8 promotes RIG-I–mediated IFN production.
- ref_50. Histone deacetylase inhibitors suppress NK cell cytolytic activity.
- ref_37. Histone Deacetylase Inhibitors Impair CTL elimination of HIV-infected cells.
- ref_38. LRAs modulate antigen processing and presentation.
- ref_30. Panobinostat reactivates latency in vivo without reservoir reduction.
- RelA_p65_TSA_1998. HDAC inhibition increases IL-8 via NF-κB p65 acetylation.
- Antunes_2011_STAT1. STAT1 signaling not governed by phosphorylation–acetylation switch.
</report>