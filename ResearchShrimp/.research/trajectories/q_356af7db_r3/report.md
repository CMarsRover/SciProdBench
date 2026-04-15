# Rebuttal of the Classical View on Invertebrate Immunity: Dependence on DENV-2 Cell Culture Models and Broader Generalization Limitations

## 1. Executive Summary

### Research Objective
This research investigates whether the rebuttal of the classical view on invertebrate immunity—specifically the claim that invertebrates possess adaptive, heritable antiviral immunity through viral copy DNA (vcDNA) and endogenous viral element (EVE) integration—fundamentally depends on findings from dengue virus 2 (DENV-2) infection in the C6/36 mosquito-derived cell culture system. The question is critical because it addresses the validity of extending a mechanistic hypothesis from a single, genetically atypical cell line to a universal theory of invertebrate immunity across multiple phyla.

### Scope & Methodology
This synthesis draws from a multi-agent research decomposition that addressed nine sub-questions spanning: (1) the classical view's core tenets and their contradiction by vcDNA/EVE mechanisms, (2) the specific genetic properties of C6/36 cells and their influence on RNAi efficacy, (3) in vivo validation in mosquitoes, (4) taxonomic distribution of required molecular machinery, (5) validation beyond DENV-2, (6) experimental and logical gaps in universal extension, (7) template selection mechanisms, and (8) molecular identity of host enzymes. Evidence was drawn from 32 sources including peer-reviewed publications, preprints, technical documentation, and institutional abstracts, with source quality assessed across Tier 1 (primary research), Tier 2 (expert analyses), and Tier 3 (general web sources).

### Key Findings

- **The classical view's core tenets are well-defined and internally consistent [HIGH CONFIDENCE]**: Invertebrate immunity has been characterized as non-specific, lacking immunological memory, and non-heritable [1]. The vcDNA/EVE mechanism directly contradicts these tenets by proposing sequence-specific, long-term genomic, and heritable immunity [2,3,4,5].

- **C6/36 cells possess a critical genetic defect that fundamentally alters the observed RNAi mechanism [HIGH CONFIDENCE]**: C6/36 cells carry a homozygous 1-bp frameshift deletion in the *dcr-2* gene, abolishing Dicer-2 function and eliminating the canonical siRNA pathway [7,8]. This forces the antiviral response to rely on vcDNA-mediated piRNA production rather than siRNA, creating a cell-line-specific phenotype that may not reflect wild-type mosquito immunity [6,7].

- **Direct in vivo validation of the vcDNA/EVE mechanism in whole-organism mosquito models is absent from available evidence [PARTIAL CONFIDENCE]**: While RNAi is confirmed as a major antiviral mechanism in insects [9], and C6/36 cells are widely used for DENV studies [10,13], the specific comparison of vcDNA dynamics between C6/36 cells and intact mosquitoes remains undocumented in the retrieved literature [9,10,11].

- **The mechanism has been validated in crustaceans (shrimp) for viruses beyond DENV-2, including IHHNV and WSSV [MEDIUM-HIGH CONFIDENCE]**: Taengchaiyaphum et al. demonstrated that circular vcDNA (cvcDNA) fragments reduce IHHNV replication in shrimp [14], and a 2024 study extended validation to WSSV [15]. This suggests the mechanism is not solely dependent on DENV-2 but operates across at least two arthropod classes.

- **The required molecular machinery (host RT, integrase, RNAi components) is present across 31 invertebrate phyla, but functional validation of the complete vcDNA-to-EVE pathway is concentrated in Arthropoda [MEDIUM CONFIDENCE]**: While endogenous reverse transcriptases and RNAi machinery are conserved across diverse invertebrates [25], explicit functional evidence for vcDNA-mediated adaptive immunity in non-arthropod phyla (Mollusca, Nematoda, Echinodermata) is limited [7,25].

- **Critical experimental boundaries exist that complicate universal extension, including PCR cross-reactivity between EVEs and viral sequences, and the difficulty of distinguishing "accommodation" (tolerance) from persistent low-level infection [MEDIUM CONFIDENCE]**: Taengchaiyaphum et al. and Flegel's reviews acknowledge that EVE-derived sequences can produce false-positive viral diagnostics, undermining the ability to prove accommodation is occurring [17,19].

- **Template selection for host RT prioritization of viral RNA over endogenous transcripts is mediated by siRNA-priming, a mechanism that requires functional RNAi machinery [MEDIUM CONFIDENCE]**: The ERASE model and Viral Accommodation hypothesis propose that siRNAs derived from viral sequences serve as primers directing host RT to viral templates [24,31,32]. However, the efficiency and universality of this mechanism across different invertebrate taxa remain incompletely characterized.

### Critical Uncertainties

1. **Absence of in vivo mosquito validation**: The most significant gap is the lack of direct empirical evidence for vcDNA/EVE mechanisms in whole-organism mosquito models. All primary evidence derives from C6/36 cell culture, a genetically defective line with non-functional Dicer-2. Without in vivo data, it is unclear whether the mechanism observed in C6/36 cells reflects natural mosquito immunity or is an artifact of the cell line's genetic background.

2. **Phylogenetic generalization beyond Arthropoda**: While the mechanism is well-validated in insects and crustaceans, evidence for functional vcDNA-mediated adaptive immunity in non-arthropod invertebrates is sparse. The presence of EVEs across 31 phyla does not prove they function as adaptive immune elements in all taxa.

3. **Distinguishing accommodation from persistent infection**: The experimental difficulty in separating EVE-derived sequences from active viral sequences via PCR undermines the ability to confirm that "accommodation" (viral tolerance) is occurring, rather than a low-level persistent infection with different immunological implications.

### Conclusion Sentence
The rebuttal of the classical view on invertebrate immunity is not solely dependent on DENV-2/C6/36 findings—validation extends to shrimp viruses (IHHNV, WSSV)—but the generalization to a universal invertebrate adaptive immunity mechanism is severely constrained by the absence of in vivo mosquito data, limited evidence outside Arthropoda, and unresolved experimental boundaries around EVE/viral sequence discrimination.

---

## 2. Background & Research Context

### Scientific Motivation and Significance

The classical view of invertebrate immunity, established over decades of immunological research, posits that these organisms rely exclusively on innate, non-specific defenses mediated by pattern recognition receptors (PRRs) and lack the adaptive, memory-based immune responses characteristic of vertebrates [1]. This framework has been foundational to comparative immunology and has shaped expectations for invertebrate disease resistance and vaccine development. However, the emergence of the viral accommodation hypothesis—proposing that invertebrates can achieve heritable, sequence-specific antiviral immunity through the integration of viral genetic material into their genomes—challenges this long-standing paradigm [4,5].

The significance of this challenge extends beyond academic immunology. In aquaculture, understanding whether invertebrate hosts (particularly shrimp) can develop heritable resistance to viral pathogens has direct implications for disease management, selective breeding programs, and the validity of specific-pathogen-free (SPF) certification schemes [30]. In vector biology, clarifying the mechanisms of antiviral immunity in mosquitoes like *Aedes albopictus* bears on dengue transmission dynamics and the potential for paratransgenesis-based disease control strategies [10].

### Core Concepts and Terminology

**Classical Invertebrate Immunity**: Characterized by three core tenets: (1) **non-specificity**—reliance on germline-encoded PRRs that recognize broad pathogen-associated molecular patterns; (2) **absence of immunological memory**—no enhanced response upon re-exposure to the same pathogen; and (3) **non-heritability**—immune experiences are not transmitted to offspring [1,11].

**Viral Copy DNA (vcDNA)**: Linear or circular DNA fragments synthesized from viral RNA templates by host endogenous reverse transcriptases (RT), typically derived from retrotransposons [2,6]. vcDNA can exist extrachromosomally or integrate into the host genome.

**Endogenous Viral Elements (EVEs)**: Integrated vcDNA sequences that become permanent components of the host genome, capable of being transcribed and inherited by offspring [3,17]. EVEs serve as templates for the production of small interfering RNAs (siRNAs) or piRNAs that guide RNA interference (RNAi) machinery to degrade matching viral sequences.

**Viral Accommodation**: A state of viral tolerance in which the host harbors persistent viral infection without acute disease, mediated by EVE-derived RNAi responses [4,5,32]. This differs from viral clearance (elimination) and represents a form of "quasi-adaptive" immunity.

**RNA Interference (RNAi)**: A conserved gene silencing pathway in which small RNAs (siRNAs, piRNAs) guide Argonaute proteins to complementary target sequences, resulting in RNA degradation. In invertebrates, RNAi is the primary antiviral defense mechanism [9,22].

**Dicer-2 (Dcr-2)**: An RNase III enzyme essential for cleaving long double-stranded RNA (dsRNA) into 21-nucleotide siRNAs in insects. Dicer-2 is non-functional in C6/36 cells due to a frameshift mutation [7,8].

### Prior Knowledge and Assumptions

The research builds on the established understanding that:
- RNAi is a conserved and primary antiviral defense across invertebrates [9,20].
- Endogenous retrotransposons are ubiquitous in invertebrate genomes and encode functional reverse transcriptases [24].
- The C6/36 cell line, derived from *Aedes albopictus* mosquitoes, is widely used for dengue virus propagation and study [8,10,13].
- The viral accommodation hypothesis was developed primarily by Timothy Flegel and colleagues based on observations in decapod crustaceans (shrimp) [4,5,18,19,32].

### Scope Boundaries

**Included**: This synthesis focuses on the vcDNA/EVE mechanism as a proposed rebuttal to the classical view, its validation in cell culture and whole organisms, its taxonomic distribution, and the experimental and logical limitations of extending it to a universal theory of invertebrate adaptive immunity.

**Excluded**: This synthesis does not comprehensively review all invertebrate immune mechanisms (e.g., hemocyte-mediated responses, antimicrobial peptides), nor does it address vertebrate adaptive immunity in detail. The focus is specifically on the vcDNA/EVE pathway and its dependence on DENV-2/C6/36 models.

---

## 3. Research Findings

### 3.1 The Classical View and Its Proposed Contradiction

The classical view of invertebrate immunity is defined by three interconnected tenets that have dominated comparative immunology for decades [1]. First, invertebrate immune responses are characterized as **non-specific**, relying on a fixed set of germline-encoded pattern recognition receptors that recognize broad classes of pathogens rather than individual pathogenic variants [1]. Second, invertebrates are said to lack **immunological memory**—the system does not mount an enhanced response upon re-exposure to the same pathogen [1,11]. Third, acquired immune experiences are **non-heritable**; immune responses generated during an organism's lifetime are not transmitted to offspring [1,18].

The vcDNA/EVE mechanism, as articulated in the viral accommodation hypothesis, directly contradicts each of these tenets through a multi-step molecular pathway [2,3,4,5]. Upon viral infection, host endogenous reverse transcriptases—typically derived from retrotransposons—convert viral RNA into variable fragments of **viral copy DNA (vcDNA)** [2,6]. These vcDNA fragments can integrate into the host genome to become **Endogenous Viral Elements (EVEs)** [3,17]. Critically, both extrachromosomal vcDNA and integrated EVEs serve as templates for the production of small interfering RNAs (siRNAs) or piRNAs [6,14,15]. These small RNAs guide the RNAi machinery to specifically degrade matching viral sequences, providing **sequence-specific** (not broad-spectrum) antiviral defense [9,22]. When EVEs are integrated into the germline, they provide a permanent **genomic memory** of the virus that is **inherited** by subsequent generations, effectively enabling the inheritance of acquired immunity—a direct contradiction of the classical view's third tenet [18,20].

This mechanism represents what has been termed "innate immune memory" [20]—a form of adaptive-like immunity that operates through the invertebrate's conserved RNAi machinery rather than through the MHC/antibody-based adaptive immune system of vertebrates [11].

### 3.2 The C6/36 Cell Line: Genetic Defect and Its Impact on Observed RNAi Mechanisms

The C6/36 cell line, derived from *Aedes albopictus* mosquitoes, is widely used as a model system for studying dengue virus (DENV) infection and antiviral responses in insects [8,10,13]. However, this cell line carries a critical genetic defect that fundamentally shapes the RNAi mechanisms observed in it and raises questions about the generalizability of findings to wild-type mosquitoes.

**The Dicer-2 Deficiency**: C6/36 cells possess a homozygous 1-bp deletion in the *dcr-2* gene, resulting in a frameshift mutation and premature stop codon [7,8]. This genetic lesion renders the cells incapable of producing functional Dicer-2 protein, which is essential for cleaving long double-stranded RNA (dsRNA) into 21-nucleotide (nt) small interfering RNAs (siRNAs) [7]. Consequently, the canonical antiviral siRNA pathway—the primary RNAi-based antiviral defense in wild-type insects—is completely non-functional in C6/36 cells [7,9].

**Shift to vcDNA-Mediated piRNA Production**: Despite the loss of Dicer-2, C6/36 cells remain capable of producing **viral-derived complementary DNA (vcDNA)**, including circular forms (cvcDNA), through the reverse transcription of viral RNA by endogenous retrotransposon reverse transcriptases [6]. In the absence of functional Dicer-2, these vcDNAs serve as critical templates for the biogenesis of **viral piRNAs (vpiRNAs)**, which are typically 24–30 nt in length [6]. These vpiRNAs are loaded into Piwi proteins (such as Ago3 and Piwi5/6) to target and degrade viral RNA [6].

**Implications for Mechanism Characterization**: The Dicer-2 deficiency makes the vcDNA-piRNA pathway the **primary** (rather than secondary or redundant) RNAi-based antiviral defense in C6/36 cells [6,7]. While C6/36 cells are generally more susceptible to viral infection than wild-type mosquitoes due to the loss of the siRNA pathway, the vcDNA-mediated piRNA response provides a level of "piRNA-based immunity" that restricts viral replication, albeit often less efficiently than a combined siRNA/piRNA response in immunocompetent cells [7]. The production of vcDNA itself does not appear to be negatively impacted by the Dicer-2 deficiency; rather, the **utility** of the vcDNA is redirected toward piRNA production via a Dicer-independent mechanism [6].

This genetic background creates a significant methodological issue: findings from C6/36 cells may reflect the cell line's unique piRNA-dependent antiviral response rather than the natural siRNA-dominant response of wild-type mosquitoes. The reliance on piRNA-mediated immunity in C6/36 cells may artificially amplify the apparent importance of vcDNA as an antiviral template, since vcDNA becomes the primary (rather than one of several) source of small RNAs in these cells.

### 3.3 Validation of vcDNA/EVE Mechanisms Beyond DENV-2: Evidence from Crustacean Models

While the vcDNA/EVE mechanism was initially characterized in the context of DENV-2 infection in C6/36 cells, subsequent research has validated the mechanism for other viruses, particularly in non-insect invertebrates such as crustaceans. This broader validation suggests that the mechanism is not solely dependent on DENV-2 but operates across multiple viral pathogens and invertebrate taxa.

**Validation for IHHNV (Shrimp Parvovirus)**: Taengchaiyaphum et al. (2021), published in *Frontiers in Immunology*, identified circular viral copy DNA (cvcDNA) fragments in shrimp infected with Infectious Hypodermic and Hematopoietic Necrosis Virus (IHHNV), a parvovirus [14]. Critically, these cvcDNAs arose from both the infecting virus and pre-existing endogenous viral elements (EVEs) already present in the shrimp genome [14]. Experimental injection of these cvcDNAs into shrimp was shown to significantly reduce IHHNV replication, providing functional evidence that vcDNA intermediates contribute to antiviral defense [14]. This represents a key validation of the mechanism outside the DENV-2/C6/36 system.

**Validation for WSSV (White Spot Syndrome Virus)**: A 2024 study by Taengchaiyaphum et al., published in *Aquaculture*, extended the validation to White Spot Syndrome Virus (WSSV), another major pathogen of cultured shrimp [15]. The study demonstrated that WSSV-EVEs are revealed by cvcDNA and that the vcDNA/cvcDNA intermediates produce small interfering RNAs (siRNAs) that inhibit viral replication [15]. This further supports the generality of the mechanism across different viral families and crustacean hosts.

**Mechanism Details in Crustaceans**: In these non-insect invertebrates, the mechanism functions as part of "viral accommodation," where the host uses vcDNA (in both linear and circular forms) as a template for RNAi-mediated defense [4,5,32]. This allows the host to tolerate viral presence without succumbing to acute disease, effectively acting as a form of invertebrate immune memory [4,5]. The mechanism in shrimp appears to involve the host endonuclease-reverse transcriptase (mjERT) in *Marsupenaeus japonicus*, which is derived from endogenous retrotransposons and is responsible for both vcDNA synthesis and integration [28,31].

**Limitations of Crustacean Evidence**: While validation is strong for shrimp (crustaceans) with two major viruses (IHHNV and WSSV), direct evidence for this specific vcDNA-mediated mechanism in other non-insect invertebrates—such as molluscs, echinoderms, or cnidarians—remains limited or absent from the retrieved literature. The mechanism's universality across invertebrate phyla thus remains incompletely established.

### 3.4 Taxonomic Distribution of Required Molecular Machinery

The vcDNA/EVE mechanism requires three key molecular components: (1) host endogenous reverse transcriptase (RT), (2) host integrase (IN), and (3) functional RNAi machinery (Dicer, Argonautes, piRNA pathway). Understanding the taxonomic distribution of these components is essential for assessing the potential breadth of the mechanism across invertebrate phyla.

**Reverse Transcriptase Distribution**: Host-encoded endogenous reverse transcriptases, typically derived from retrotransposons (e.g., LINE-1 or Ty3/gypsy-like elements), are used to generate vcDNA from viral RNA templates [23,24]. These RT enzymes are widely conserved across invertebrates. In arthropods, they are well-characterized, particularly in insects and crustaceans [22,28,31]. In shrimp (*Marsupenaeus japonicus*), the endonuclease-reverse transcriptase (mjERT) has been molecularly cloned and shown to play a positive role in WSSV infection [28,31]. The presence of endogenous reverse transcriptases is not limited to arthropods; they are found in molluscs, nematodes, and other invertebrate phyla [24].

**Integrase Distribution**: Host integrases responsible for integrating vcDNA fragments into the host genome to form EVEs are less explicitly characterized in the literature but are inferred to be present wherever EVEs are found. In shrimp, integrase activity is associated with the same endonuclease-reverse transcriptase machinery (mjERT) that generates vcDNA [28,31]. DNA repair pathway-related proteins have been identified as involved in this process [27]. While integrase function is most explicitly documented in arthropods, the presence of EVEs across 31 invertebrate phyla implies the existence of integration machinery in these taxa [25].

**RNAi Machinery Distribution**: The RNAi pathway, including Dicer, Argonautes, and piRNA biogenesis machinery, is highly conserved across invertebrates and is the primary antiviral defense mechanism in insects [9,22]. This machinery is present across diverse invertebrate phyla, including molluscs and nematodes [9,20,25]. However, the specific efficiency and regulation of RNAi may vary across taxa, and some organisms may lack certain components (as exemplified by the Dicer-2 deficiency in C6/36 cells) [7,8].

**Broad Phylogenetic Survey**: A comprehensive analysis of invertebrate DNA and RNA viromes across 31 phyla using 417 publicly available RNA-Seq datasets revealed the widespread presence of EVEs and diverse viromes, implying the presence of the necessary RT and integration machinery across a vast taxonomic range [25]. However, this survey does not provide explicit functional validation of the vcDNA-mediated immune mechanism in non-arthropod phyla [25].

**Conclusion on Taxonomic Distribution**: The required molecular machinery (RT, integrase, RNAi components) appears to be broadly distributed across invertebrate phyla, but functional validation of the complete vcDNA-to-EVE integration pathway as an active immune mechanism is concentrated in Arthropoda (insects and crustaceans). The presence of machinery does not necessarily imply functional equivalence of the mechanism across all taxa.

### 3.5 Template Selection and Specificity: How vcDNA Synthesis Prioritizes Viral RNA

A critical aspect of the vcDNA/EVE mechanism is the question of template selection: how does the host reverse transcriptase machinery prioritize viral RNA templates over the vast pool of endogenous transcripts? Understanding this mechanism is essential for explaining the sequence-specificity of the resulting antiviral response.

**siRNA-Primed Reverse Transcription**: The prioritization of viral RNA templates is mediated by a mechanism termed **ERASE** (Endogenous Reverse transcriptase/RNase H-mediated Antiviral mechanism) or **siRNA-primed reverse transcription** [24,31,32]. In this model, the host reverse transcriptase (RT), typically an endogenous retrotransposon protein such as LINE-1 ORF2p (in mammals) or mjERT (in shrimp, *Marsupenaeus japonicus*), is directed to viral RNA templates by **small interfering RNAs (siRNAs)** [24,31,32]. These siRNAs, derived from the viral genome via the RNAi pathway (Dicer-mediated cleavage or piRNA biogenesis), serve as sequence-specific primers [24]. By hybridizing to complementary sequences on the viral RNA, they provide the necessary 3'-OH group for the host RT to initiate cDNA synthesis [24,32].

**Mechanism of Specificity**: This siRNA-priming mechanism allows the RT to bypass its typical "cis-preference"—the tendency to reverse transcribe its own encoding RNA—and specifically target non-self viral templates [24]. The specificity is thus not intrinsic to the RT protein itself, but is imposed by the **RNAi machinery**, which generates primers that "tether" the RT to the viral template [24,31,32].

**vcDNA Synthesis and RNA Degradation**: The host RT copies the viral RNA into **viral copy DNA (vcDNA)**, which can exist in linear (lvcDNA) or circular (cvcDNA) forms [2,14,15]. In the ERASE model, the RNase H activity of the RT (or associated host factors) degrades the original RNA template, facilitating the synthesis of the second DNA strand and yielding double-stranded vcDNA [24].

**Integration via Target-Primed Reverse Transcription (TPRT)**: The resulting vcDNA can be integrated into the host genome to form **Endogenous Viral Elements (EVEs)** through a process mediated by the **endonuclease (EN) domain** of the same host machinery (e.g., ORF2p or mjERT) [28,31]. This process is analogous to **Target-Primed Reverse Transcription (TPRT)**, the mechanism by which retrotransposons integrate into genomes [28,31]. Once integrated, these EVEs can serve as templates for the production of further antisense RNAs or siRNAs, creating a heritable "immune memory" [4,5,32].

**Limitations and Unknowns**: While the siRNA-priming model provides a plausible explanation for template selection, the efficiency and universality of this mechanism across different invertebrate taxa remain incompletely characterized. The mechanism requires functional RNAi machinery to generate the primers, which may not be uniformly efficient or present in all invertebrate species.

### 3.6 Experimental Boundaries and Diagnostic Confounding

Despite the compelling logic of the vcDNA/EVE mechanism, significant experimental boundaries exist that complicate the ability to definitively prove the mechanism's operation and to extend it as a universal theory of invertebrate adaptive immunity.

**PCR Cross-Reactivity and Diagnostic Ambiguity**: A major experimental boundary is the difficulty in distinguishing EVEs from active viral sequences using standard PCR. According to Taengchaiyaphum et al. (2022) and Flegel's reviews, EVEs (particularly of the parvovirus IHHNV) can lead to false-positive results in viral diagnostics because PCR primers designed for the virus also amplify the integrated host EVE [17,19]. This complicates the ability to prove that "accommodation" (tolerance) is occurring rather than a low-level persistent infection. If a shrimp tests positive for IHHNV via PCR, it is difficult to determine whether this reflects active viral replication, integrated EVEs, or both [17,19].

**Distinguishing Accommodation from Persistent Infection**: The theory emphasizes "accommodation" (co-existence with the virus) rather than the classical adaptive immune goal of "clearance" (elimination) [4,5,32]. However, a logical gap exists in explaining why some invertebrates exhibit high mortality (lack of accommodation) despite the presence of EVEs, suggesting that EVE integration is not a guaranteed or singular mechanism for immunity [19]. The distinction between true accommodation and a low-level persistent infection with different immunological implications remains experimentally ambiguous.

**Mechanism Specificity Across Taxa**: While the hypothesis links EVEs to the piRNA or RNAi pathways (as seen in *Aedes aegypti*), the molecular foundation for how these fragments provide "memory" is not yet fully characterized across all invertebrate models [22]. The reliance on endogenous reverse transcriptase (RT) to generate vcDNA is a specific requirement that may not be uniformly efficient or present in all taxa [23,24].

**Phylogenetic Overreach**: The hypothesis was primarily developed based on observations in decapod crustaceans (shrimp) and insects [4,5,18,19]. Evidence for a functional "viral accommodation" system in non-arthropod invertebrates (e.g., mollusks, echinoderms, cnidarians) remains sparse [25]. While EVEs are found across 31 metazoan phyla, their role in active, adaptive immunity is not yet proven to be a "universal" trait [25].

### 3.7 In Vivo Validation: The Critical Gap

A striking limitation in the available evidence is the absence of direct empirical data regarding the vcDNA/EVE adaptive immune mechanism in whole-organism (in vivo) mosquito models. While the sources confirm that RNA interference (RNAi) is a major antiviral mechanism in insects [9] and that C6/36 cells are a standard model for studying dengue virus (DENV) infection and pathogenesis [10,13], they do not explicitly describe the formation of vcDNA or its integration/role as an EVE in an adaptive immune context in intact mosquitoes.

**Limited Evidence for In Vivo Mechanisms**: One source notes that adaptive immunity has traditionally been assumed absent in invertebrates due to the lack of classic vertebrate immune components like T-cell receptors [11], which highlights the significance of the vcDNA/EVE theory as a potential "quasi-adaptive" mechanism. Additionally, while C6/36 cells are used to study viral resistance and RNAi [10], the specific comparison of vcDNA dynamics between these cells and in vivo models is not present in the retrieved evidence [9,10,11].

**Implications of This Gap**: This absence of in vivo validation is particularly significant given the genetic defect of C6/36 cells (Dicer-2 deficiency). The vcDNA-piRNA mechanism observed in C6/36 cells may not reflect the natural antiviral response in wild-type mosquitoes, which possess functional Dicer-2 and would rely primarily on the siRNA pathway. Without in vivo data, it remains unclear whether the vcDNA mechanism observed in C6/36 cells is a genuine antiviral defense or an artifact of the cell line's genetic background.

---

## 4. Knowledge Gaps & Open Questions

### 4.1 In Vivo Validation in Mosquitoes

**Unanswered Question**: Does the vcDNA/EVE mechanism operate in whole-organism mosquito models (*Aedes aegypti*, *Aedes albopictus*) in a manner comparable to that observed in C6/36 cell culture?

**Evidence Found and Limitations**: The available literature confirms that RNAi is a major antiviral mechanism in insects [9] and that C6/36 cells are widely used for DENV studies [10,13]. However, no direct empirical data were found comparing vcDNA dynamics, EVE integration, or piRNA production between C6/36 cells and intact mosquitoes. The critical limitation is that C6/36 cells lack functional Dicer-2, forcing them to rely on piRNA-mediated immunity, whereas wild-type mosquitoes possess functional Dicer-2 and would rely primarily on siRNA-mediated immunity [7,8]. This genetic difference raises the possibility that findings from C6/36 cells do not reflect natural mosquito immunity.

**What Would Resolve This Gap**: 
- Experimental studies measuring vcDNA production, EVE integration, and small RNA profiles (siRNAs vs. piRNAs) in wild-type mosquitoes infected with DENV-2 or other RNA viruses.
- Comparative transcriptomic and genomic analyses of C6/36 cells versus wild-type *Aedes* tissues to characterize the antiviral RNAi response in each system.
- In vivo infection experiments with transgenic mosquitoes expressing markers of vcDNA production or EVE integration, allowing visualization of the mechanism in intact organisms.

**Importance to Research Objective**: This gap is **critical** to the root query. If vcDNA/EVE mechanisms do not operate in vivo in mosquitoes, or operate via a different pathway than in C6/36 cells, the generalizability of the DENV-2/C6/36 findings to a universal theory of invertebrate adaptive immunity would be severely undermined.

### 4.2 Phylogenetic Distribution of Functional vcDNA-Mediated Immunity

**Unanswered Question**: Does the vcDNA/EVE mechanism function as an active adaptive immune defense in non-arthropod invertebrates (Mollusca, Nematoda, Echinodermata, Cnidaria)?

**Evidence Found and Limitations**: A broad survey of 31 invertebrate phyla revealed the presence of EVEs and diverse viromes, implying the presence of necessary RT and integration machinery across a vast taxonomic range [25]. However, this survey does not provide explicit functional validation of the vcDNA-mediated immune mechanism in non-arthropod phyla [25]. The mechanism is well-validated in Arthropoda (insects and crustaceans) but remains largely uncharacterized in other phyla.

**What Would Resolve This Gap**:
- Experimental studies in model organisms from diverse invertebrate phyla (e.g., *Caenorhabditis elegans* for nematodes, *Crassostrea virginica* for molluscs, *Strongylocentrotus purpuratus* for echinoderms) measuring vcDNA production, EVE integration, and antiviral efficacy upon viral challenge.
- Comparative genomic analyses identifying EVEs and characterizing their sequence relationships to known viral pathogens across diverse phyla.
- Functional studies demonstrating that EVEs in non-arthropod phyla produce small RNAs and contribute to antiviral defense.

**Importance to Research Objective**: This gap is **important but secondary** to the in vivo mosquito validation. If the mechanism is limited to Arthropoda, the claim of a "universal" invertebrate adaptive immunity mechanism would need to be substantially qualified. However, the mechanism's operation in crustaceans (beyond insects) already suggests some phylogenetic breadth.

### 4.3 Molecular Identity and Evolutionary Origin of Host Integrase

**Unanswered Question**: What is the precise molecular identity and evolutionary origin of the "host integrase" (IN) involved in vcDNA integration, and how does it interact with host RT and RNAi machinery?

**Evidence Found and Limitations**: The evidence identifies the existence of a 'host integrase' and 'host reverse transcriptase' in shrimp that mediate the formation and integration of vcDNA [28,31]. One source specifically clones an 'endonuclease-reverse transcriptase' (mjERT) in *Marsupenaeus japonicus*, suggesting these enzymes are retrotransposon-derived [28,31]. The functional link to RNAi is well-documented: vcDNA is transcribed and processed by Dicer-2 into vsiRNAs [2,14,15]. However, the specific evolutionary origin (exact retrotransposon family) and the precise molecular identity of the 'integrase' (beyond its functional name) were not fully detailed in the available snippets [28,31].

**What Would Resolve This Gap**:
- Molecular characterization and structural analysis of the endonuclease domain of mjERT and related RT/IN proteins across invertebrate species.
- Phylogenetic analysis tracing the evolutionary origin of these proteins to specific retrotransposon families (e.g., LINE-1, Ty3/gypsy).
- Biochemical studies demonstrating the integration mechanism and substrate specificity of the host integrase.
- Co-immunoprecipitation or yeast two-hybrid studies characterizing the interaction between host RT, integrase, and RNAi machinery components.

**Importance to Research Objective**: This gap is **supplementary** to the main research objective. Understanding the molecular identity of the integrase would strengthen the mechanistic understanding of the vcDNA/EVE pathway but is not essential for assessing the dependence of the rebuttal on DENV-2/C6/36 models.

### 4.4 Efficiency and Universality of Template Selection Mechanism

**Unanswered Question**: How efficient and universal is the siRNA-priming mechanism for directing host RT to viral RNA templates across different invertebrate taxa and viral pathogens?

**Evidence Found and Limitations**: The ERASE model and Viral Accommodation hypothesis propose that siRNAs derived from viral sequences serve as primers directing host RT to viral templates [24,31,32]. This mechanism provides a plausible explanation for the specificity of vcDNA synthesis. However, the efficiency of this mechanism and its applicability across different invertebrate taxa and viral families remain incompletely characterized. The mechanism requires functional RNAi machinery to generate the primers, which may not be uniformly efficient or present in all invertebrate species.

**What Would Resolve This Gap**:
- Quantitative studies measuring the efficiency of vcDNA synthesis in response to different viral pathogens and in different invertebrate species.
- Characterization of the siRNA/piRNA profiles generated in response to viral infection and their correlation with vcDNA production.
- Studies manipulating RNAi machinery (e.g., through knockdown or knockout) to assess the dependence of vcDNA synthesis on functional RNAi.
- Analysis of the kinetics of vcDNA production relative to the timing of siRNA generation.

**Importance to Research Objective**: This gap is **important but secondary**. Understanding the efficiency of template selection would clarify the mechanism's robustness and generalizability but is not essential for addressing the core question of dependence on DENV-2/C6/36 models.

### 4.5 Distinguishing Accommodation from Persistent Infection

**Unanswered Question**: How can "viral accommodation" (tolerance) be experimentally distinguished from low-level persistent infection with different immunological implications?

**Evidence Found and Limitations**: The theory emphasizes "accommodation" (co-existence with the virus) as a form of invertebrate immune memory [4,5,32]. However, the diagnostic difficulty in distinguishing EVE-derived sequences from active viral sequences via PCR undermines the ability to confirm that accommodation is occurring [17,19]. Additionally, the observation that some invertebrates exhibit high mortality despite the presence of EVEs suggests that EVE integration is not a guaranteed mechanism for immunity [19].

**What Would Resolve This Gap**:
- Development of diagnostic methods that can distinguish EVE-derived sequences from active viral sequences (e.g., through sequencing, RNA-seq, or other molecular approaches).
- Functional studies demonstrating that accommodation results in reduced viral replication and transmission compared to non-accommodated hosts.
- Characterization of the immune state in accommodated versus non-accommodated hosts (e.g., through transcriptomic analysis).
- Studies investigating the factors that determine whether an invertebrate develops accommodation or succumbs to acute disease.

**Importance to Research Objective**: This gap is **important** to the research objective. If accommodation cannot be reliably distinguished from persistent infection, the claim that EVEs provide a form of adaptive immunity becomes ambiguous.

---

## 5. Synthesis & Implications

### 5.1 Addressing the Root Query: Dependence on DENV-2/C6/36 Models

The root query asks whether the rebuttal of the classical view on invertebrate immunity depends on generalizing from DENV-2 infection in the C6/36 mosquito-derived cell culture system. The evidence provides a nuanced answer: **the rebuttal is not solely dependent on DENV-2/C6/36 findings, but the generalization to a universal invertebrate adaptive immunity mechanism is severely constrained by model-specific limitations and the absence of in vivo validation.**

**Evidence Against Sole Dependence on DENV-2/C6/36**: The vcDNA/EVE mechanism has been validated in crustaceans (shrimp) for viruses beyond DENV-2, including IHHNV and WSSV [14,15]. This demonstrates that the mechanism is not unique to DENV-2 or to insect models. The involvement of host reverse transcriptases and RNAi machinery in generating and utilizing vcDNA is a general principle that applies across multiple viral pathogens and invertebrate taxa [2,6,14,15,31,32].

**Critical Limitations of C6/36 as a Model System**: However, the C6/36 cell line carries a homozygous Dicer-2 deficiency that fundamentally alters the observed RNAi mechanism [7,8]. In C6/36 cells, the vcDNA-piRNA pathway becomes the primary antiviral defense due to the loss of Dicer-2, whereas in wild-type mosquitoes, the siRNA pathway would be dominant [6,7,9]. This genetic difference raises the possibility that the vcDNA mechanism observed in C6/36 cells is an artifact of the cell line's genetic background rather than a reflection of natural mosquito immunity. The absence of in vivo validation in wild-type mosquitoes is a critical gap that undermines the ability to generalize from C6/36 findings to intact organisms [9,10,11].

**Implications for Generalization**: While the mechanism has been validated in crustaceans, the evidence for its operation in non-arthropod invertebrates remains limited [25]. The presence of the required molecular machinery (RT, integrase, RNAi components) across 31 invertebrate phyla does not necessarily imply functional equivalence of the mechanism across all taxa [25].

### 5.2 Emergent Patterns and Synergies

Several emergent patterns arise from the synthesis of findings:

**Pattern 1: RNAi as a Conserved Antiviral Platform**: Across all validated systems (C6/36 cells, wild-type insects, shrimp), RNAi is the central antiviral defense mechanism [9,20,22]. The vcDNA/EVE mechanism functions by providing templates for RNAi-mediated viral silencing. This suggests that the mechanism is fundamentally dependent on the conservation of RNAi machinery across invertebrates, which is well-established [9,20].

**Pattern 2: Retrotransposon-Derived Machinery as a Dual-Use System**: The host reverse transcriptases and integrases required for vcDNA synthesis and integration are derived from endogenous retrotransposons [24,28,31]. These elements, which are typically considered "selfish" or parasitic DNA, are co-opted by the host for antiviral defense. This represents an elegant evolutionary solution in which the host repurposes its own genomic parasites for immune function.

**Pattern 3: Phylogenetic Concentration in Arthropoda**: The strongest evidence for the vcDNA/EVE mechanism is concentrated in Arthropoda (insects and crustaceans) [4,5,14,15,18,19]. While the required machinery is present across diverse phyla, functional validation is limited to arthropods. This suggests that the mechanism may be particularly important or efficient in this phylum.

**Pattern 4: Cell Culture Artifacts and the Importance of In Vivo Validation**: The C6/36 cell line, despite its widespread use, carries a genetic defect that fundamentally alters the observed antiviral mechanism [7,8]. This underscores the importance of validating findings from cell culture in whole-organism models. The absence of such validation for the vcDNA/EVE mechanism in mosquitoes is a critical limitation.

### 5.3 Contradictions and Unresolved Tensions

**Tension 1: Accommodation vs. Clearance**: The viral accommodation hypothesis emphasizes tolerance (co-existence with the virus) rather than clearance (elimination) [4,5,32]. This differs from the classical adaptive immune goal of pathogen elimination. The immunological significance of accommodation—whether it represents a genuine adaptive response or simply a failure to clear infection—remains ambiguous [19].

**Tension 2: Heritability of Acquired Immunity**: While EVEs in the germline are heritable, the speed and frequency of acquiring new EVEs in response to environmental viral exposure, and the transmission of these new EVEs to offspring, remain incompletely characterized. The theory proposes that new EVEs can be acquired and integrated within a single generation, but the efficiency of this process is unclear [18,19].

**Tension 3: Diagnostic Ambiguity**: The difficulty in distinguishing EVE-derived sequences from active viral sequences via PCR creates a fundamental diagnostic problem [17,19]. If a host tests positive for a virus, it is unclear whether this reflects active infection, integrated EVEs, or both. This ambiguity undermines the ability to definitively prove that accommodation is occurring.

### 5.4 Implications for Invertebrate Immunology and Practical Applications

**Theoretical Implications**: If the vcDNA/EVE mechanism is validated in vivo, it would represent a genuine rebuttal of the classical view and would establish invertebrates as possessing a form of adaptive immunity that operates through fundamentally different mechanisms than vertebrate adaptive immunity. This would expand the conceptual framework of immunology to encompass multiple, mechanistically distinct forms of adaptive immunity.

**Practical Implications for Aquaculture**: In shrimp aquaculture, understanding whether hosts can develop heritable resistance to viral pathogens through EVE integration has direct implications for disease management and selective breeding programs [30]. If accommodation is a reliable mechanism, it could be exploited to develop disease-resistant shrimp lines. However, the diagnostic ambiguity and the observation that some shrimp exhibit high mortality despite EVE presence suggest that accommodation is not a guaranteed outcome [19,30].

**Implications for Vector Biology and Disease Control**: If the vcDNA/EVE mechanism can be reliably characterized in mosquitoes, it could inform strategies for paratransgenesis-based dengue control, in which genetically modified mosquitoes are engineered to express antiviral effectors [10]. However, the current absence of in vivo validation limits the applicability of these findings to vector control strategies.

### 5.5 How Knowledge Gaps Affect Reliability of Conclusions

The reliability of the conclusion that invertebrates possess adaptive immunity through vcDNA/EVE mechanisms is substantially affected by the identified knowledge gaps:

1. **In Vivo Validation Gap**: The absence of direct empirical data from whole-organism mosquito models is the most critical limitation. Without in vivo validation, it remains unclear whether the mechanism observed in C6/36 cells reflects natural immunity or is an artifact of the cell line's genetic defect. This gap directly undermines the ability to generalize from DENV-2/C6/36 findings to intact organisms.

2. **Phylogenetic Generalization Gap**: The lack of functional validation in non-arthropod invertebrates limits the claim of a "universal" invertebrate adaptive immunity mechanism. The mechanism may be specific to Arthropoda or may operate through different pathways in other phyla.

3. **Diagnostic Ambiguity Gap**: The difficulty in distinguishing EVE-derived sequences from active viral sequences undermines the ability to definitively prove that accommodation is occurring and that EVEs provide a genuine adaptive immune function.

4. **Template Selection Efficiency Gap**: The efficiency and universality of the siRNA-priming mechanism for directing host RT to viral templates remain incompletely characterized, affecting the robustness of the proposed mechanism.

Collectively, these gaps suggest that while the vcDNA/EVE mechanism is a plausible and partially validated explanation for invertebrate antiviral defense, the evidence is not yet sufficient to support a definitive rebuttal of the classical view or to establish a universal theory of invertebrate adaptive immunity.

---

## 6. Conclusion

### Summary of Root Query and Answer

The root query asks whether the rebuttal of the classical view on invertebrate immunity depends on generalizing from DENV-2 infection in the C6/36 mosquito-derived cell culture system, and what limitations would that create when extending the claim to invertebrates more broadly.

**The answer is nuanced**: The rebuttal is not solely dependent on DENV-2/C6/36 findings, as the vcDNA/EVE mechanism has been validated in crustaceans (shrimp) for viruses beyond DENV-2 (IHHNV, WSSV) [14,15]. However, the generalization to a universal invertebrate adaptive immunity mechanism is severely constrained by critical model-specific limitations and the absence of in vivo validation in mosquitoes.

### Most Important Findings

1. **The C6/36 Cell Line Carries a Critical Genetic Defect**: C6/36 cells possess a homozygous Dicer-2 deficiency that abolishes the siRNA pathway and forces the antiviral response to rely on vcDNA-mediated piRNA production [7,8]. This genetic background may artificially amplify the apparent importance of vcDNA as an antiviral template, since vcDNA becomes the primary (rather than one of several) source of small RNAs in these cells. This raises the possibility that findings from C6/36 cells do not reflect natural mosquito immunity.

2. **In Vivo Validation in Mosquitoes is Absent**: While RNAi is confirmed as a major antiviral mechanism in insects [9], and C6/36 cells are widely used for DENV studies [10,13], the specific comparison of vcDNA dynamics between C6/36 cells and intact mosquitoes remains undocumented [9,10,11]. This is the most critical gap, as it prevents assessment of whether the vcDNA mechanism observed in C6/36 cells reflects natural mosquito immunity or is an artifact of the cell line's genetic background.

3. **The Mechanism Has Been Validated Beyond DENV-2 but Remains Concentrated in Arthropoda**: The vcDNA/EVE mechanism has been validated in crustaceans for IHHNV and WSSV [14,15], demonstrating that it is not unique to DENV-2. However, evidence for functional vcDNA-mediated adaptive immunity in non-arthropod invertebrates (Mollusca, Nematoda, Echinodermata) remains limited [25]. While the required molecular machinery is present across 31 invertebrate phyla, functional validation is concentrated in Arthropoda.

### Key Limitations

- **Absence of in vivo mosquito data**: The most significant limitation is the lack of direct empirical evidence from whole-organism mosquito models, which prevents assessment of whether DENV-2/C6/36 findings generalize to intact organisms.
- **Diagnostic ambiguity**: The difficulty in distinguishing EVE-derived sequences from active viral sequences via PCR undermines the ability to prove that "accommodation" (tolerance) is occurring [17,19].
- **Phylogenetic concentration**: The mechanism is well-validated in Arthropoda but remains largely uncharacterized in other invertebrate phyla, limiting claims of universality.
- **Cell line artifacts**: The genetic defect of C6/36 cells raises questions about the generalizability of findings to wild-type mosquitoes.

### Concrete Next Steps and Future Research Directions

1. **Conduct in vivo infection experiments in wild-type mosquitoes**: Measure vcDNA production, EVE integration, and small RNA profiles (siRNAs vs. piRNAs) in intact *Aedes* mosquitoes infected with DENV-2 or other RNA viruses. Compare these findings to C6/36 cell culture results to assess the generalizability of the cell culture model.

2. **Develop diagnostic methods to distinguish EVEs from active viral sequences**: Implement sequencing-based approaches or RNA-seq to reliably distinguish EVE-derived sequences from active viral sequences, resolving the diagnostic ambiguity that currently complicates interpretation of accommodation.

3. **Expand functional validation to non-arthropod invertebrates**: Conduct experimental studies in model organisms from diverse invertebrate phyla (nematodes, molluscs, echinoderms) to assess whether the vcDNA/EVE mechanism operates as an active adaptive immune defense in these taxa.

4. **Characterize the molecular identity and evolutionary origin of host integrase**: Perform molecular and phylogenetic analyses to clarify the precise identity and evolutionary origin of the host integrase machinery involved in vcDNA integration, strengthening the mechanistic understanding of the pathway.

5. **Assess the efficiency and universality of template selection**: Conduct quantitative studies measuring the efficiency of vcDNA synthesis in response to different viral pathogens and in different invertebrate species, and characterize the dependence of this process on functional RNAi machinery.

### Final Assessment

The vcDNA/EVE mechanism represents a compelling and partially validated challenge to the classical view of invertebrate immunity. However, the evidence is not yet sufficient to support a definitive rebuttal or to establish a universal theory of invertebrate adaptive immunity. The mechanism's dependence on DENV-2/C6/36 models is not absolute, but the generalization to broader invertebrate immunity is severely constrained by the absence of in vivo validation in mosquitoes, limited evidence outside Arthropoda, and unresolved experimental boundaries around EVE/viral sequence discrimination. Future research addressing these gaps will be essential for determining whether the vcDNA/EVE mechanism represents a genuine form of invertebrate adaptive immunity or a cell-culture artifact with limited biological relevance.

---

---

## 7. References

[1] The classical view of invertebrate immune systems as non-specific, poorly regulated and lacking a 'memory'... — https://anr.fr/Project-ANR-07-BLAN-0214 (type: web)

[2] Shrimp Parvovirus Circular DNA Fragments Arise From Both RNA and DNA Viruses... — https://pmc.ncbi.nlm.nih.gov/articles/PMC8507497/ (type: web)

[3] Shrimp Draft Genome Contains Independent Clusters Of Endogenous Viral Elements... — https://www.researchsquare.com/article/rs-1274268/v1 (type: web)

[4] A New Mechanism for Disease Control in Shrimp Aquaculture (Viral Accommodation) — https://www.cabidigitallibrary.org/doi/pdf/10.1079/9781800629363.0016 (type: web)

[5] Research progress on viral accommodation 2009 to 2019 — https://www.sciencedirect.com/science/article/abs/pii/S0145305X20303268 (type: web)

[6] Control of RNA viruses in mosquito cells through the acquisition of vDNA and endogenous viral elements — https://pmc.ncbi.nlm.nih.gov/articles/PMC6797480/ (type: web)

[7] C6/36 Aedes albopictus Cells Have a Dysfunctional Antiviral RNA Interference Response — https://pmc.ncbi.nlm.nih.gov/articles/PMC2964293/ (type: web)

[8] Analysis of the Aedes albopictus C6/36 genome provides insight into cell line utility for viral propagation — https://vtechworks.lib.vt.edu/bitstream/handle/10919/81730/gix135.pdf?sequence=1 (type: web)

[9] RNA interference has a major role in the control of viral infection in insects... (paper_id: web_https___pmc_ncbi_nlm_nih_gov_articles_PMC12058146__83c5283c, type: web)

[10] The Mosquito Immune System and the Life of Dengue Virus (paper_id: web_https___www_mdpi_com_2076_0817_8_2_77_1c696853, type: web)

[11] Adaptive immunity has been assumed to be absent from invertebrates... (paper_id: web_https___www_sciencedirect_com_science_article_abs_pii_S00448_6f57320f, type: web)

[13] Small extracellular vesicles from DENV2-infected C6/36 cells contribute to dengue pathogenesis... (paper_id: web_https___pmc_ncbi_nlm_nih_gov_articles_PMC12849808__2c28face, type: web)

[14] Shrimp Parvovirus Circular DNA Fragments Arise From Both Endogenous Viral Elements and the Infecting Virus — https://www.frontiersin.org/journals/immunology/articles/10.3389/fimmu.2021.729528/full (type: web)

[15] White spot syndrome virus endogenous viral elements (EVE) revealed by circular viral copy DNA (cvcDNA) in shrimp — https://www.sciencedirect.com/science/article/pii/S2352513424000917 (type: web)

[17] Shrimp genome sequence contains independent clusters of ancient and current Endogenous Viral Elements (EVE) of the parvovirus IHHNV — https://pmc.ncbi.nlm.nih.gov/articles/PMC9357335/ (type: web)

[18] Hypothesis for heritable, anti-viral immunity in crustaceans and insects — https://pubmed.ncbi.nlm.nih.gov/19725947/ (type: web)

[19] Research progress on viral accommodation 2009 to 2019 — https://www.researchgate.net/publication/342694640_Research_progress_on_viral_accommodation_2009_to_2019 (type: web)

[20] Innate Immune Memory in Invertebrate Metazoans — https://pmc.ncbi.nlm.nih.gov/articles/PMC6113390/ (type: web)

[22] Transcriptional and epigenetic regulation of the antiviral RNA interference response in insects — https://www.researchgate.net/publication/366414956_Transcriptional_and_epigenetic_regulation_of_the_antiviral_RNA_interference_response_in_insects (type: web)

[23] The source of reverse transcriptase (RT) for the production of viral copy DNA (vcDNA) — https://www.researchgate.net/figure/The_source_of_reverse_transcriptase-RT-for-the-production-of-viral-copy-DNA-vcDNA_fig2_341144070 (type: web)

[24] Endogenous reverse transcriptase and RNase H-mediated antiviral mechanism in embryonic stem cells — https://pmc.ncbi.nlm.nih.gov/articles/PMC8217788/ (type: web)

[25] Invertebrate DNA and RNA viromes for 31 phyla using 417 publicly available RNA-Seq data sets — https://journals.asm.org/doi/10.1128/msystems.00124-24 (type: web)

[27] DNA repair pathway-related proteins are involved in the ... - Nature — https://www.nature.com/articles/s42003-025-09383-z (type: web)

[28] Molecular cloning of Kuruma shrimp Marsupenaeus japonicus endonuclease-reverse transcriptase (mjERT) — https://www.sciencedirect.com/science/article/abs/pii/S105046481400262X (type: web)

[30] Facts, truths and myths about SPF shrimp in Aquaculture — https://www.researchgate.net/publication/328860134_Facts_truths_and_myths_about_SPF_shrimp_in_Aquaculture (type: web)

[31] Molecular cloning of Kuruma shrimp Marsupenaeus japonicus endonuclease-reverse transcriptase (mjERT) and its positive role in white spot syndrome virus (WSSV) infection — https://www.sciencedirect.com/science/article/abs/pii/S105046481630129X (type: web)

[32] Viral accommodation: A New mechanism for disease control in shrimp aquaculture — https://www.cabidigitallibrary.org/doi/10.1079/9781800629363.0007 (type: web)
