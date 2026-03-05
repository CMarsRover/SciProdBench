# RESEARCH

# Open Access

# Multiple trait association analysis revealed common genetic loci between lung cancer and heart failure

![](images/cc5f9f085658aff579aca048a0a794897ed1dc09876fcb56f267d6699ad3e971.jpg)

Linquan Mu1†, Yi zhou2†, Songpu Li3,4 and Feng Liu5,6,7*

# Abstract

Background Lung cancer (LC) and heart failure (HF) frequently co-occur with substantial clinical consequences, yet their shared genetic architecture remains poorly characterized. Emerging evidence suggests common pathophysiological pathways may underlie this comorbidity, particularly involving neural signaling and inflammatory processes.

Methods We conducted cross-trait meta-analyses of genome-wide association studies (GWAS) encompassing 23 cancer types and 14 cardiovascular diseases using MTAG and CPASSOC. Tissue-specific expression patterns were evaluated using GTEx data, while single-cell RNA sequencing analyzed differential gene expression in HF patients and LC cases compared to healthy controls. Pharmacological screening was performed using DrugBank and PharmGKB databases to identify potential therapeutic candidates.

Results Our analyses identified 48 pleiotropic single nucleotide polymorphisms clustered within chromosome 15q25.1 that were significantly associated with both LC and HF $( p < 1 \times 1 0 ^ { - 7 6 } )$ . These variants implicated key genes including CHRNA3, CHRNA5, HYKK, and PSMA4, which demonstrated enrichment in neuroactive ligand-receptor interaction pathways and specific expression in cardiac tissues and immune cells. Twenty candidate drugs targeting cholinergic pathways were identified.

Conclusions These findings uncover a shared genetic locus and neural pathways underlying LC-HF comorbidity, offering mechanistic insights and therapeutic opportunities. The results highlight the need for integrated cardiologyoncology approaches in managing these complex conditions.

Keywords Lung cancer, Heart failure, Genetic correlation, Neural signaling, Single-cell analysis

# Graphical Abstract

Graphical overview of the integrative pipeline employed to uncover the shared genetic architecture between lung cancer and heart failure. The workflow sequentially applies genome-wide LD-score regression to estimate genetic correlation, cross-trait analyses to pinpoint pleiotropic loci, gene- and pathway-level enrichment to highlight

† Linquan Mu and Yi zhou contributed equally to this work and share first authorship.

*Correspondence:

Feng Liu

liufeng019@swmu.edu.cn

Full list of author information is available at the end of the article

![](images/124c388b5720f64ddb632e414c2c537f5655d0bdc9c47c674283899a374e7415.jpg)

![](images/dce06a671fea7ab850f85e23d7df32a706993a02ba628f8fdddf8bda6d43cc6b.jpg)

© The Author(s) 2026. Open Access This article is licensed under a Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International License, which permits any non-commercial use, sharing, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if you modified the licensed material. You do not have permission under this licence to share adapted material derived from this article or parts of it. The images or other third party material in this article are included in the article’s Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creati vecommons.org/licenses/by-nc-nd/4.0/.

convergent biology, tissue-specific eQTL colocalization to map regulatory effects, cross-phenotype network interrogation to reveal broader disease connections, and drug–target matching to identify repurposing opportunities, culminating in a PheWAS summary that contextualizes the clinical relevance of the identified variants

![](images/d22facabad08e1beb54611f5d1d940dae5486b5229b3dd08ba8db340c4a18145.jpg)

![](images/bfac4c91d450e62ea2899c072aa98d9e274e6c387371e94717c2282650f2819e.jpg)  
Global genetic correlation analysis

![](images/2482e1272fd9d9e6cd2f073ac98fc41efd0534b30876b5380c4b1d76f5fdf585.jpg)  
Cross trait analysis

![](images/56952b8b828285bc3e91133aa89aa0a9aea78b8b26c9effbd46b87dfd959745a.jpg)  
Shared gentic and pathway

![](images/757247367af20eeae44108a6eae59b0e84ad5d7e036e6732a58a2828e28cf183.jpg)  
Histogram of eQTLsnp tissue expression

![](images/e6798174e6b9b93fc9837de48a4a8fa5b66d495be55360339885a4a617415dec.jpg)  
Cross trait analysis

![](images/cc242aefc49e8f3d436035a2c75324e4060cea465bb6f7e0b91e048ccc5af4d0.jpg)  
drug effects

![](images/ca84119f4b621828db6b73ef98076a2516a6bcdcff801020a5c676cb366c0837.jpg)  
Phenotypic association analysis

# Introduction

Cancer and cardiovascular diseases (CVDs) are among the most prevalent and fatal diseases worldwide [1], with overlapping risk factors—including hypertension, obesity, smoking, and metabolic disorders—underscoring their interrelated pathophysiology [2–4]. Emerging evidence demonstrates bidirectional risk escalation: cancer survivors face elevated CVD incidence, while CVD patients exhibit higher cancer susceptibility [5–9].

Among these, lung cancer (LC) and heart failure (HF) are particularly lethal. LC remains the most prevalent cancer-related death [10], whereas HF, the end-stage manifestation of CVDs, imposes severe morbidity and mortality [11]. Clinically, LC-HF comorbidity is frequent and exacerbates patient outcomes [12–15], yet the shared genetic architecture remains poorly characterized. Both diseases show significant heritability (HF: ${ \sim } 2 6 \%$ ; LC: ${ \sim } 1 3 . 7 \% )$ ) [16, 17], and recent GWAS have identified risk loci for each [18–21]. Notably, genetic predisposition to LC correlates with HF development [12], suggesting common mechanistic pathways. Despite extensive clinical evidence highlighting the common occurrence of LC and HF, the shared genetic etiology between these conditions remains not fully understood. Genome-wide association studies (GWAS), particularly those involving large sample studies conducted in recent years, have identified single nucleotide variants (SNVs) associated with many complex diseases [22]. These studies have significantly expanded the catalog of HF- and LC-related loci compared to earlier research, greatly enhancing our understanding of these conditions [21, 23, 24].

Here, we systematically analyzed large-scale GWAS data to delineate shared genetic variants between LC and HF. We identified 48 pleiotropic SNPs, with colocalization implicating CHRNA3, CHRNA5, HYKK, and PSMA4 as key loci. Single-cell transcriptomics validated these associations, while enrichment analyses highlighted roles in neurotransmitter signaling and metabolic regulation. Tissue-specific signals localized to cardiac (left ventricle, appendage) and subcutaneous adipose tissues, with cellular enrichment in monocytes and $\mathrm { C D 4 + T }$ cells. Pharmacogenetic screening further revealed candidate therapeutics targeting LC, neuroregulation, and hypertension. Our findings elucidate genetic convergence between LC and HF, offering translational opportunities for dual-pathway interventions.

# Results

# GWAS datasets and quality control

Our analysis incorporated comprehensive GWAS data from 23 cancer types (including histological and anatomical subtypes) and 14 cardiovascular diseases (Fig.  1A). The cancer datasets, derived from European populations, encompassed a broad spectrum of malignancies:

hematologic (e.g., leukemia, lymphoma), solid tumors (e.g., lung, breast, colorectal cancers), and rare neoplasms (e.g., salivary gland, cholangiocarcinoma). All cancer datasets maintained rigorous quality thresholds, with sample sizes > 40,000 individuals and ${ > } 3$ million single nucleotide variants (SNVs) per study.

The cardiovascular datasets similarly represented European populations and covered four major CVD categories: cerebrovascular diseases, thrombotic disorders, aortic aneurysms, and other cardiovascular conditions. These datasets predominantly originated from leading consortiums including CARDIoGRAM, METASTROKE, UK Biobank, and the AFGen Consortium, with most studies exceeding 300,000 participants and 3  million SNVs.

To systematically interrogate the shared genetic architecture between cancers and CVDs, we developed an integrative analytical framework (Fig. 1B) that simultaneously evaluates: [1] common SNVs exhibiting pleiotropic effects [2], shared susceptibility genes [3], convergent biological pathways [4], tissue-specific expression patterns, and [5] cell-type enrichment profiles across disease spectra.

# Genetic correlation analysis

We performed genome-wide genetic correlation analysis between 23 cancer types and 14 cardiovascular diseases (CVDs) using linkage disequilibrium score regression (LDSC) [25]. The most prominent findings revealed significant positive genetic correlations between lung cancer subtypes and heart failure (HF). Notably, the overall genetic correlation between lung cancer and HF was particularly strong in European populations $( \mathrm { r g } = 0 . 2 3 5 2$ , $p \ = \ 1 . 4 4 3 4 \mathrm { e } ^ { - \ 0 5 } ,$ ), with small cell lung carcinoma $( \mathrm { r g } ~ =$ 0.228, $p = 0 . 0 1 4 2 )$ and squamous cell lung carcinoma (rg $= 0 . 1 6 3 8$ , $p = 0 . 0 2 2 3$ ) showing consistent positive associations. This relationship was further validated in multiethnic cohorts, which included 5,791 African ancestry cases, 20,883 African ancestry controls, 1,170 admixed ancestry cases, 13,217 admixed ancestry controls, 12,665 East Asian ancestry cases, 245,263 East Asian ancestry controls, 95,524 European ancestry cases, and 1,270,968 European ancestry controls. These cohorts spanned various countries, including 26,674 African ancestry participants (U.S., NR), 14,387 other admixed ancestry participants (NR), 257,928 East Asian ancestry participants (NR, Japan, China), and 1,366,492 European ancestry participants (U.S., Finland, U.K.). The analysis in these multi-ethnic cohorts $\mathrm { \Delta T g } = 0 . 2 2 7 6$ , $p = 1 . 6 5 6 2 \mathrm { e } ^ { - 0 5 } ,$ )further reinforced the shared genetic basis between lung cancer and heart failure.

Additionally, small cell lung carcinoma exhibited a positive correlation with myocardial infarction $( \mathrm { r g } = 0 . 1 7 0 3$ , $\begin{array} { r } { p = 0 . 0 0 1 8 , } \end{array}$ ), while prostate cancer demonstrated

![](images/53878bcae02c1118d75aa003b36337ea0078d184cfb350c5ce3e6f51ca03f6f5.jpg)  
A

![](images/32cc6874eb3f2db654984cdce0dccb31affffb2fff52ebf53239626fd3aa9479.jpg)  
B   
Fig. 1 Interrogation of genetic components between pancancer and cardiovascular diseases. A Traits include pan-cancer and cardiovascular diseases. B Overview of our study

differential associations—a weak negative correlation with HF $( \mathrm { r g } = - 0 . 0 9 0 9$ , $\begin{array} { r } { p = 0 . 0 1 2 8 , } \end{array}$ ) but a positive correlation with pulmonary embolism $\mathrm { ^ { ' } p g } { = } 0 . 1 2 6 7$ , $p { = } 0 . 0 1 1 9 ,$ ). Collectively, these results, detailed in Fig. 2 and Table S1, identify eight significant trait pairs linking lung cancer and HF, highlighting their potential shared genetic etiology. The robust and reproducible associations across populations suggest that common genetic mechanisms may contribute to the comorbidity of lung cancer and cardiovascular diseases.

# Causal inference analysis

To elucidate the potential causal relationship between lung carcinoma (LC) and heart failure (HF), we conducted bidirectional Mendelian randomization (MR) analyses using genetic variants as instrumental variables. This approach addresses limitations inherent in observational studies that have previously examined associations between LC, HF, and related metabolic factors (e.g., BMI, HDL). Our comprehensive analysis, incorporating multiple MR models (Table S2), consistently demonstrated absence of causal effects in either direction: HF as exposure showed no significant effect on LC risk (IVW $\beta =$ −0.049, $\scriptstyle p = 0 . 6 8 8 )$ , nor did LC as exposure influence HF development (IVW $\beta = - 0 . 0 4 2$ , $\begin{array} { r } { p = 0 . 6 8 8 , } \end{array}$ ). These robust

null findings suggest that the well-documented epidemiological associations between LC and HF likely arise from shared biological pathways or confounding factors rather than direct causal mechanisms. The results provide important clarification for understanding the complex interplay between these conditions, indicating that their frequent co-occurrence may be driven by common underlying risk factors rather than causative relationships.

# Identification of shared genetic variants between LC and HF

Through cross-trait meta-analysis integrating MTAG (Multi-Trait Analysis of GWAS) [26] and CPASSOC (Cross-Phenotype Association Analysis) methodologies [27], we identified 48 SNVs significantly shared between LC and HF. These pleiotropic variants met stringent significance thresholds (PMTAG & PCPASSOC) $< 5 \times 1 0 ^ { - 8 }$ and were further validated by cross-trait colocalization analysis [28]. Remarkably, all the shared 48 SNVs clustered within a 196-kb region on chromosome 15q (positions 78,730,313 − 78,926,445), exhibiting high statistical significance $( P < 1 \times 1 0 ^ { - 7 6 } ,$ ), as shown in Table S3. This genomic region has been previously implicated in both congenital heart disorders and lung cancer, particularly

![](images/408b62126552ef83ac7366bb64a333ad67b76514628d08961d0e4c0876a4dd31.jpg)  
Fig. 2 Genetic correlation between pancancer and cardiovascular diseases. Heatmap of genetic correlation (rg) calculated by LDSC for 23 cancers and 14 cardiovascular diseases

through the CHRNA5–CHRNA3 locus, thereby providing independent support for our findings [29–31].

Gene mapping revealed these variants primarily localize to key functional genes: IREB2 (16 SNVs), CHRNA5 [12], HYKK [9], CHRNA3 [6], with additional variants in CHRNB4, PSMA4, and intergenic regions. Functional annotation of 45 SNVs through Gene Ontology analysis (GO) demonstrated significant enrichment for neurotransmission and synaptic activity processes (Fig. 3A). Parallel Kyoto Encyclopedia of Genes and Genomes (KEGG) pathway analysis of 29 SNVs highlighted involvement in neuroactive ligand-receptor interactions and lysine degradation pathways (Fig. 3B).These results collectively identify chromosome 15q as a critical genomic locus contributing to the shared genetic architecture of LC and HF, with neurotransmission-related pathways emerging as potential mechanistic links between these conditions.

Phenotypic association analysis of shared genetic variants Through systematic interrogation of GWAS Catalog data [32], we characterized phenotypic associations of the 48 identified SNVs at genome-wide significance $P < 5 \times$ $1 0 ^ { - } ~ \mathfrak { s }$ 8). Strikingly, all variants demonstrated association with post-bronchodilator FEV1 measures, while subsets

showed significant links to lung cancer (8/48 SNVs) and chronic obstructive pulmonary disease (COPD) (Fig. 4A). PheWeb-based enrichment analysis further revealed these variants to be overrepresented in respiratory, circulatory, and neoplastic disease categories (Fig. 4B), though metabolite analysis in METSIM and mGWAS-Explorer yielded no significant associations.To elucidate functional mechanisms, we performed comprehensive expression quantitative trait locus (eQTL) mapping using the Genotype-Tissue Expression (GTEx) database and xQTLbiolinks platform. The variants exhibited pronounced tissue-specific enrichment in cardiac (left ventricle and atrial appendage) and subcutaneous adipose tissues (Fig. 4C), with cellular-level analyses identifying monocytes and $\mathrm { C D 4 ^ { + } }$ T cells as key immune cell populations harboring these associations (Fig. 4D). These findings collectively position the identified SNVs at the intersection of pulmonary function, cardiovascular biology, and immune regulation, providing mechanistic insights into their pleiotropic effects across organ systems.

# Integrative functional genomics reveals shared pathways between LC and HF

Conventional proximity-based gene annotation methods often overlook the complex pleiotropic effects of GWAS

![](images/880520a239660987bc013f80397c09304c246cd548820158c7ea9fc2210458d4.jpg)

![](images/8c5ec84ce47835512d0e2e2988e687ef0a5a96b0efe87994b7fa9b84494bc156.jpg)  
Fig. 3 Functional annotation results of shared genes between LC and HF. A GO pathway enrichment of the shared genes between LC and HF, categorized by SNV location. B B KEGG pathway enrichment of the shared genes between LC and HF, categorized by SNV location

![](images/ef837f08aad50a8c14f23c7b9bff7070628450516863dfbb613c99a4e5dab69d.jpg)  
A   
B

![](images/c09ee12311c4e85e851284832dc957ebb271e5f1244b3eb93ca693d4dd6cd778.jpg)

![](images/3a8334fcb30f4496da72fd39f0ab75d84d8bf2b2663b4b49d97058003b8dd582.jpg)  
C

![](images/390f64f809e1356a0348e06b0d20007fae8836e61a8965cff65b1a9df92cb94d.jpg)  
D   
Fig. 4 Functional annotation results of shared genes between LC and HF. A Shared SNVs with genome-wide significant loci in the GWAS catalog. B Two representative SNVs with strongly associated signal loci in PheWeb. C Tissue regions enriched in expression for eQTLs of shared SNVs. D Cellular regions enriched in expression for eQTLs of shared SNVs

variants. To overcome this limitation, we implemented a tripartite analytical approach integrating TWAS-Fusion [33], SMR [34], and MAGMA [35] methods. This robust convergence analysis identified four core genes: CHRNA3, CHRNA5, HYKK, and PSMA4, which are consistently associated with both phenotypes across all methodologies.

GO enrichment analysis demonstrated significant overrepresentation of terms related to neural signaling and synaptic function. The most highly enriched cellular component terms included the acetylcholinegated channel complex $( \mathrm { F D R } = 9 . 1 \times 1 0 ^ { - 5 } ,$ ), postsynaptic

membrane $( \mathrm { F D R } = 8 . 8 \times 1 0 ^ { - 3 } )$ ), and monoatomic ion channel complex $( \mathrm { F D R } = 8 . 8 \times 1 0 ^ { - 3 }$ ), suggesting a strong association with cholinergic neurotransmission and neuronal excitability(Fig.  5A, Table S4). Complementary KEGG analysis demonstrated equally compelling results, with neuroactive ligand-receptor interactions emerging as the most significantly enriched pathway $\mathrm { \prime } P { = } 0 . 0 0 9 7 6 \mathrm { \ ) }$ . These results collectively highlight the dual roles of these genes in neurotransmission and cellular metabolism (Fig. 5B).

These convergent findings from orthogonal analytical approaches establish CHRNA3/CHRNA5-HYKK-PSMA4 as a functionally coherent gene network operating at the

![](images/7228d4ce075ad68d7cca97f179067fcc3304ed5ed49a749a61dca5ad2c38054a.jpg)

![](images/22a5043d5f4f538bf71d8104d0586017ad472ce61d022d53e7dcef00ae4eb6c2.jpg)  
B   
Fig. 5 Functional annotation results of comorbid risk genes. A GO pathway enrichment of the comorbid risk genes. B KEGG pathway enrichment of comorbid risk genes

intersection of neuronal signaling and cardiopulmonary pathophysiology. The remarkable consistency across independent methodologies and functional databases strongly supports their biological relevance in mediating pleiotropic effects between LC and HF.

# Single-cell transcriptomic profiling reveals disease-specific expression patterns of comorbidity-associated genes

Building upon our genetic findings, we performed comprehensive single-cell resolution analyses to characterize the expression patterns of identified comorbidity risk genes (CHRNA3, CHRNA5, HYKK, and PSMA4) in both HF and LC. For HF, we analyzed a high-quality integrated dataset comprising 220,752 nuclei and 49,723 cells from 45 individuals (18 HF patients and 27 healthy controls), representing 15 major cardiac cell populations(Fig. 6A) [36]. Through rigorous quality control and harmonized processing using Seurat and Harmony pipelines, we established a robust cellular atlas encompassing fibroblasts, endothelial cells, immune subsets (myeloid cells, T cells, NK cells, B cells), and structural components (pericytes, smooth muscle cells).

While the cellular distribution patterns of comorbidity genes showed no significant variation across cell types, differential expression analysis revealed striking diseaseassociated dysregulation. In HF, CHRNA3, HYKK, and PSMA4 exhibited marked expression differences between patients and controls (Wilcoxon te $\mathrm { s t } , P { < } 0 . 0 0 0 1 ,$ ), with tissue-level aggregate scoring confirming these findings. Parallel analysis of LC specimens demonstrated similarly significant dysregulation of CHRNA5, HYKK, and PSMA4 in malignant versus normal lung tissues (Wilcoxon $P { < } 0 . 0 0 0 1$ )(Fig.  6C-D). The consistent differential

expression of these genes across both disease contexts, particularly in key cell populations, strengthens their potential role as molecular mediators of LC-HF comorbidity. These single-cell resolution findings complement our genetic analyses and provide mechanistic insights into how shared risk variants may influence disease pathophysiology through cell-type specific expression changes.The single-cell transcriptional profiling of lung cancer specimens, including malignant tissues, adjacent normal tissues, and healthy controls (Fig.  6B), revealed consistent dysregulation patterns mirroring our cardiac findings. Specifically, CHRNA5, HYKK, and PSMA4 demonstrated highly significant differential expression between LC patients and healthy controls (Wilcoxon test, $P { < } 0 . 0 0 0 1 $ ). Tissue-level aggregation analysis using the AddModuleScore function further validated these expression differences (Wilcoxon test, $P { < } 0 . 0 0 0 1 _ { . }$ ), confirming the robustness of our observations across analytical approaches.

The convergent dysregulation of these comorbidityassociated genes in both LC and HF contexts - with CHRNA5/HYKK/PSMA4 in lung cancer and CHRNA3/ HYKK/PSMA4 in heart failure - suggests their potential role as molecular nodes linking these pathophysiologically distinct conditions. Notably, HYKK and PSMA4 emerged as consistently dysregulated across both diseases, while the nicotinic receptor subunits showed disease-specific patterns (CHRNA5 in LC versus CHRNA3 in HF). This distinctive yet overlapping expression profile positions these genes as compelling candidates for therapeutic intervention in comorbid patients. The robust statistical significance $P { < } 0 . 0 0 0 1 )$ across all comparisons strengthens the biological plausibility of targeting this

![](images/e64d2078343efaaf3bff16a05c63f73a7c33ac5b6ea0baffbeac0d72e4126ffa.jpg)  
A

![](images/e95202b402ebff415f002b40a4e6543b33d79a080f4f47c9adc4b77466d9fc29.jpg)  
C

![](images/7e714340fd12b6f8806f9c6c5697ce48ecd2dc12609451b258f993d080ceb295.jpg)

![](images/6f531b06cccbcfa3bbde68c8ba6b450da46b5f3234d66fe14671b4f5fb95ba8c.jpg)

![](images/73fc1a5660a5d90b3162a9978c49b985427e389c2c15ee7b30063ef99fdf68ca.jpg)

![](images/b62a2dc6fe5ef6fc35e529206647fce2a59574f40252572980808faaeb102edd.jpg)  
  
D

![](images/dc895d34506f233d0bea871c0f41f724ba949a7814ae220d8cd5b81ea705de31.jpg)

![](images/9f2087a77f00b229e4da292e4a3e503eb4dd9eaecde77c3d07efb905646f4b33.jpg)

![](images/3831ca5953d0abeb563a66ffca4fc3317222e768397f34f4a75e0845f62f662e.jpg)  
Fig. 6 Single-cell RNA sequencing analysis reveals comorbid risk genes in HF and LC. A Umap plot illustrating the clustering of various cell types in HF. B tSNE plot illustrating the clustering of various cell types in LC. C-D Comorbid risk gene expressions in HF and LC, the first row represents the expression differences of four genes between HF and normal tissues. The second row represents the expression differences of the four genes between LC, adjacent non-cancerous tissue, and normal individuals

gene network to simultaneously modulate both disease processes, potentially offering a novel treatment strategy for this high-risk patient population.

# Drug for LC and HF

We found that drug targets related to LC and HF were significantly enriched for the candidate genes CHRNA3, CHRNA5, HYKK, and PSMA4. We referenced several large drug-gene databases in our analysis, including DrugCentral [37], DGIdb [38], PharmGKB [39], and DrugBank [40], which provided comprehensive data support. Based on their potential role in treating both LC and HF, we identified 20 candidate drugs (Table S5) that have shown promise in treating both LC and CVDs. These drugs are mainly divided into five functional categories, 12 in the cholinergic pathway, 3 in the complement system, 3 antihypertensive drugs, 1 related to cardiac electrophysiological functions, and 1 with unknown therapeutic effects. This classification not only highlights the diverse mechanisms of action but also offers clear directions for clinical application. The findings indicate that these drugs hold significant potential for treating comorbid LC and HF, offering a scientific basis for further clinical research and practice.

# Discussion

In recent years, increasing human life expectancy has led to a growing prevalence of comorbid cancer and CVDs, which has become a significant public health concern.

While numerous studies have highlighted the comorbidity between various cancers and cardiovascular diseases [41, 42], our investigation revealed novel insights at the genetic level. Utilizing aggregate-level statistics from GWAS, we identified extensive and robust genetic correlations between LC and and a spectrum of CVDs. Notably, no significant genetic correlation was observed between prostate cancer and heart failure after applying the Bonferroni correction $( p < 0 . 0 5 / 2 3 )$ , despite the uncorrected p-value $= 0 . 0 1 2 8 $ . Similarly, a positive genetic correlation between prostate cancer and pulmonary embolism $( p = 0 . 0 4 5 )$ did not meet the corrected significance threshold. Additionally, negative associations were observed between multiple myeloma and myocardial infarction, and between bladder cancer and subarachnoid hemorrhage. These findings, detailed in Fig. 2 and Table S1, contradict the earlier statement suggesting no significant correlations for other cancer types analyzed. Among the strongest associations identified, LC and HF showed a significant positive correlation in both the UKB and HERME cohorts (rg = 0.2352, $p = 1 . 4 4 3 4 \mathrm { e } ^ { - 0 5 }$ ; $\mathrm { r g } = 0 . 2 2 7 6 ,$ , $p \ = \ 1 . 6 5 6 2 0 \mathrm { e } ^ { - \ 0 5 } )$ . Although inverse variance weighting (IVW) analysis did not show a significant causal effect between LC and HF, this association may be confounded by shared risk factors. Importantly, our findings are corroborated by a recent large-scale clinical trial from the UK Biobank cohort, which prospectively followed 455,804 participants free of lung cancer at baseline, and 478,756 participants free of cardiovascular disease

(CVD). The study reported substantial comorbidity rates between lung cancer (LC) and heart failure (HF), but did not infer a causal link between the two conditions [12].

This study further analyzed the relationships between LC and HF, highlighting the multifaceted variations, genes, biological pathways, and traits that are shared among cell and tissue types. These findings provide deeper insights into the common genetic underpinnings of LC and HF. Notably, our analysis revealed that LC and HF share the highest number of SNVs $( N = 4 8 )$ ). Strikingly, all 48 shared SNVs cluster within a specific region on chromosome 15 (15q), precisely spanning genomic positions 78,730,313 to 78,926,445.This chromosomal locus is significant, as prior studies have consistently linked chromosome 15 abnormalities to both cardiovascular disease and lung cancer risk [29–31]. Furthermore, functional annotation indicated that these SNVs are predominantly active in the heart (left ventricle, atrial appendage) and subcutaneous adipose tissue. At the cellular level, significant enrichment was observed in monocytes and $\mathrm { C D 4 ^ { + } }$ T cells, suggesting potential cell-type-specific regulatory mechanisms.

Four genes (CHRNA3, CHRNA5, HYKK, and PSMA4) were mapped to the 15q25.1 locus via SNP annotation. These genes are known to affect nicotine dependence [43–45],with polymorphisms (e.g., rs1051730) conferring heightened susceptibility to LC, COPD, and peripheral vascular disease [46, 47]. Critically, their genetic variations correlate with both smoking behaviors and disease risk [48]. Furthermore, single-cell RNA sequencing of heart failure (HF) patients versus healthy controls revealed statistically significant dysregulation of CHRNA3, HYKK, and PSMA4 (Wilcoxon test, $P <$ 0.0001). Parallel analysis in LC tissues, adjacent nontumor tissues, and normal lung tissues confirmed pronounced expression differences in these same genes between LC patients and healthy individuals (Wilcoxon test, $P \ < \ 0 . 0 0 0 1 _ { . }$ ). This consistent dysregulation across both conditions implicates these genes as core mediators of LC-HF comorbidity.

Functional enrichment analysis highlighted the central involvement of these genes in neuronal signaling and synaptic transmission. This aligns with emerging evidence that neurotransmitters directly modulate tumor progression [49–52] and cardiovascular pathophysiology [53–55]. Notably, in silico drug screening revealed that multiple approved LC therapeutics also target neurotransmitter pathways relevant to CVDs and hypertension. This pharmacological overlap is mechanistically supported by recent findings demonstrating functional synapses between LC cells and neurons that facilitate metastasis and aggressiveness [56–58]. Importantly, several high-priority drug candidates identified here

await clinical validation, underscoring their translational potential.

Clinically, this study makes three significant contributions: First, we establish CHRNA3, HYKK, and PSMA4 as genetic drivers of LC-HF comorbidity by demonstrating their concordant dysregulation across germline, transcriptional, and functional levels. Second, we identify neurotransmitter and synaptic dysfunction as a central pathogenic pathway mechanistically linking both conditions. Finally, we pinpoint promising drug candidates with dual activity against LC and HF, which urgently warrant prioritized clinical investigation.

Our study presents several strengths. First, it complements epidemiological studies, providing a genomic perspective on the correlation between lung cancer and heart failure. Second, 48 SNVs were identified using multiple methods, which jointly contribute to the genetic basis of both diseases. Third, we explored how these SNVs influence gene expression involved in neural signaling and synaptic function. Finally, we identified a novel drug from existing medications, which could serve as a potential therapeutic target for treating both diseases.

Several constraints warrant acknowledgment. First, The exclusive reliance on GWAS data limited variant detection to common SNVs, precluding analysis of rare variants, indels, and structural variations. Second, Restricted genetic diversity in our predominantly European cohort may obscure population-specific risk variants. Third, While genetic variation was comprehensively examined, critical environmental modulators (particularly smoking-induced epigenetic modifications) [59] were not systematically evaluated. Fourth, Mechanistic interpretations were constrained by current reference databases, exemplified by the inability to determine directionality for $7 5 \%$ of disease-associated genes due to limitations in GTEx expression quantitative trait loci models [60]. Future expansions in data diversity and analytical frameworks will enhance mechanistic understanding of LC-HF pathogenesis.

# Materials and methods

# Study populations

We collected GWAS datasets for 30 types of cancer from European populations, with each dataset containing more than 1 million SNVs. Summary statistics for the other 14 CVDs were derived from UK Biobank (https://w ww.ukbiobank.ac.uk/), FinnGen (https://www.​f​i​nngen.​f​i​/ en) or numerous large consortia2,4–6. A summary of the GWAS cohorts used in this study, including study names, populations, and sample sizes, is provided in Table 1.

# Genome-wide genetic correlation

We computed genome-wide genetic correlation between traits using linkage disequilibrium (LD) score regression

Table 1 Summary of GWAS cohorts used in this study   

<table><tr><td>REAGENT or RESOURCE</td><td>SOURCE</td><td>IDENTIFIER</td></tr><tr><td>Pan-Cancer</td><td></td><td></td></tr><tr><td>Acute myeloid leukemia</td><td>GCST90042758</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Urinary bladder carcinoma</td><td>GCST90041857</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Brain cancer</td><td>GCST90435625</td><td>https://doi.org/10.1038/s41588-018-0184-yIF: 29.0 Q1 B1</td></tr><tr><td>Lobular carcinoma in situ</td><td>GCST90043925</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Ductal carcinoma in situ breast cancer</td><td>GCST90079128</td><td>https://doi.org/10.1038/s41586-021-04103-zIF: 48.5 Q1 B1</td></tr><tr><td>Invasive breast cancer</td><td>GCST90435602</td><td>https://doi.org/10.1038/s41588-018-0184-yIF: 29.0 Q1 B1</td></tr><tr><td>Breast cancer</td><td>GCST90011804</td><td>https://doi.org/10.1038/s41467-020-18246-6IF: 15.7 Q1 B1</td></tr><tr><td>Bile duct breast cancer</td><td>GCST90043859</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Chronic lymphocytic leukemia</td><td>GCST90043911</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Colon cancer</td><td>GCST90043851</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Colorectal cancer</td><td>GCST90018808</td><td>https://doi.org/10.1038/s41588-021-00931-xIF: 29.0 Q1 B1</td></tr><tr><td>Lung adenocarcinoma</td><td>GCST004744</td><td>https://doi.org/10.1038/ng.3892IF: 29.0 Q1 B1</td></tr><tr><td>Small cell lung carcinoma</td><td>GCST004746</td><td>https://doi.org/10.1038/ng.3892IF: 29.0 Q1 B1</td></tr><tr><td>Lung cancer(meta GWAS)</td><td>GCST004748</td><td>https://doi.org/10.1038/ng.3892IF: 29.0 Q1 B1</td></tr><tr><td>Squamous cell Lung carcinoma</td><td>GCST004750</td><td>https://doi.org/10.1038/ng.3892IF: 29.0 Q1 B1</td></tr><tr><td>Hodgkins Lymphoma</td><td>GCST90042738</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Leukemia</td><td>GCST90042803</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Liver cancer</td><td>GCST90041897</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Lymphoma</td><td>GCST90042740</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Major Salivary Gland Carcinoma</td><td>GCST90041792</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>multiple myeloma</td><td>GCST90042760</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Non-Hodgkins lymphoma</td><td>GCST90042741</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Oral cavity cancer</td><td>GCST90041793</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Cancer of oropharynx</td><td>GCST90435573</td><td>https://doi.org/10.1038/s41588-018-0184-yIF: 29.0 Q1 B1</td></tr><tr><td>Pancreatic cancer</td><td>GCST90041814</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Prostate carcinoma</td><td>GCST90274714</td><td>https://doi.org/10.1038/s41588-023-01534-4IF: 29.0 Q1 B1</td></tr><tr><td>Rectal cancer</td><td>GCST90043857</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Cancer of major Salivary glands</td><td>GCST90041792</td><td>https://doi.org/10.1038/s41588-021-00954-4IF: 29.0 Q1 B1</td></tr><tr><td>Cancer of tongue</td><td>GCST90435569</td><td>https://doi.org/10.1038/s41588-018-0184-yIF: 29.0 Q1 B1</td></tr><tr><td>cardiovascular diseases</td><td></td><td></td></tr><tr><td>stroke</td><td>METASTROKE collaboration</td><td>https://doi.org/10.1038/ng.2480IF: 29.0 Q1 B1</td></tr><tr><td>Intracerebral hemorrhage</td><td>METASTROKE collaboration</td><td>https://doi.org/10.1038/ng.2481IF: 29.0 Q1 B1</td></tr><tr><td>Hemorrhage stroke</td><td>GCST90297589</td><td>https://doi.org/10.1186/s13073-023-01265-5IF: 11.2 Q1 B1</td></tr><tr><td>pulmonary embolism</td><td>GCST90077667</td><td>https://doi.org/10.1038/s41586-021-04103-zIF: 48.5 Q1 B1</td></tr><tr><td>Aortic aneurysm</td><td>GCST90084034</td><td>https://doi.org/10.1038/s41586-021-04103-zIF: 48.5 Q1 B1</td></tr><tr><td>Abdominal aortic aneurysm</td><td>GCST90084033</td><td>https://doi.org/10.1038/s41586-021-04103-zIF: 48.5 Q1 B1</td></tr><tr><td>Thoracic aortic aneurysm</td><td>GCST90027266</td><td>https://doi.org/10.1016/j.ajhg.2021.06.016IF: 8.1 Q1 B1</td></tr><tr><td>Coronary artery disease</td><td>CARDIoGRAMplusC4D</td><td>https://doi.org/10.1038/ng.784IF: 29.0 Q1 B1</td></tr><tr><td>Atrial fibrillation</td><td>GCST006414</td><td>https://doi.org/10.1038/s41588-018-0171-3IF: 29.0 Q1 B1</td></tr><tr><td>Heart failure</td><td>GCST009541</td><td>https://doi.org/10.1038/s41467-019-13690-5IF: 15.7 Q1 B1</td></tr><tr><td>Heart failure</td><td>GCST90162626</td><td>https://doi.org/10.1038/s41467-022-34216-6IF: 15.7 Q1 B1</td></tr><tr><td>Arterial hypertension</td><td>GCST007228</td><td>https://doi.org/10.1016/S2213-2600(18)30409-0IF: 32.8 Q1 B1</td></tr><tr><td>Peripheral artery disease</td><td>GCST90018890</td><td>https://doi.org/10.1161/CIRCGEN.119.002862IF: 5.5 Q1 B2</td></tr><tr><td>Myocardial infarction</td><td>GCST011364</td><td>https://doi.org/10.1093/eurheartj/ehaa1040IF: 35.6 Q1 B1</td></tr><tr><td>Cardiomyopathy</td><td>GCST90296097</td><td>https://doi.org/10.1038/s41467-023-43771-5IF: 15.7 Q1 B1</td></tr></table>

(LDSC). Briefly, it quantifies the separate contributions of polygenic effects by examining the relationship between LD scores and test statistics of SNVs from GWAS summary results, producing a genetic correlation based on the deviation of chi-square statistics from the null hypothesis. LDSC also applies a self-estimated

intercept during the analysis to account for shared subjects between studies. The derived estimates range from − 1 to 1, with − 1 indicating a perfect negative genetic correlation and 1 indicating a perfect positive genetic correlation. We used pre-computed LD scores obtained from $\sim 1$ million common SNVs in the well-imputed HapMap3

European ancestry panel. A Bonferroni-corrected $P$ value threshold of 0.0015 (0.05/32) was used to define statistical significance.

# Mendelian randomization (MR) analysis

The study employed five different Mendelian randomization (MR) methods: Weighted Median Regression, Inverse Variance Weighting (IVW), MR-Egger, Simple Mode, and Weighted Mode. Among these, the primary statistical model applied was IVW with random effects, which offers robust estimation of causal relationships between genetic variants and outcomes. To account for potential horizontal pleiotropy of instrumental variables (IVs), we utilized two advanced approaches: MR-Egger regression and the MR-Pleiotropy Residual Sum and Outlier (MR-PRESSO) method. The MR-PRESSO method is particularly valuable as it not only detects horizontal pleiotropy but also identifies and removes outliers among the IVs. Following the removal of these outliers, we repeated the MR-Egger and MR-PRESSO tests to ensure the consistency of the results.

To assess the heterogeneity across the IVs, we used Cochran’s Q statistic, which quantifies the variation in IV estimates and helps identify potential biases. Additionally, to verify the robustness and stability of our causal effect estimates, we conducted a leave-one-out sensitivity analysis. This analysis systematically excluded each SNV to identify any individual variant that might disproportionately influence the overall results. All MR analyses were performed using the R package TwoSampleMR(version 4.1.3).

# Cross-trait meta-analysis

To identify pleiotropic loci shared between two traits, we conducted a cross-trait meta-analysis of GWAS summary statistics using the Multi-Trait Analysis of GWAS (MTAG) method. MTAG employs generalized inversevariance-weighted meta-analysis for multiple traits, and it effectively handles potential sample overlap between GWAS datasets. The underlying assumption of MTAG is that all single nucleotide variants (SNVs) share a consistent variance-covariance matrix of effect sizes across traits. As initially described, MTAG is a consistent estimator, and its effect estimates yield a lower genome-wide mean squared error compared to the corresponding single-trait GWAS estimates. Furthermore, MTAG provides stronger statistical power for detecting associations and minimizes false discovery rate (FDR) inflation, particularly for traits with high correlation. However, recognizing that the assumptions in MTAG—such as equal SNV heritability across traits and the same genetic covariance between traits—may not always hold true, we performed a sensitivity analysis using the cross-phenotype association analysis (CPASSOC) method. CPASSOC integrates

GWAS summary statistics from multiple traits to detect shared variants while adjusting for population structure and cryptic relatedness. It provides two test statistics: SHom and SHet. SHom is derived from a fixed-effect meta-analysis and can be interpreted as the maximum weighted sum of trait-specific genetic effects. While useful, SHom may lack power when there is between-study heterogeneity, which is common in meta-analyses involving multiple traits. To address this, we adopted SHet, an extension of SHom that improves power by accommodating heterogeneous effects resulting from differences in study designs, environmental factors, populations, or phenotypes—common in practical applications. To ensure the selection of independent SNVs, we performed PLINK clumping with the following parameters: --clump-p1 $5 \times 1 0 ^ { - 8 }$ , --clump-p2 $1 \times 1 0 ^ { - 5 }$ , --clump- $\cdot \mathrm { r } 2 0 . 1$ , and --clump-kb 1000. Significant pleiotropic SNVs were defined as variants that met the criteria of having P values below $5 \times 1 0 ^ { - 8 }$ in both the individual GWAS studies and in the meta-analysis (i.e., PMTAG and PCPASSOC). For functional annotation of the variants identified through MTAG and CPASSOC, we used the ANNOVAR tool.

# Colocalization analysis

We used the R package coloc to determine whether the association signals for lung carcinoma and heart failure traits co-localized. For 48 shared SNVs between traits, we extracted the variants within $5 0 0 ~ \mathrm { k b }$ of the index SNV and calculated the probability that the two traits share one common causal variant (H4). Loci with a probability greater than 0.5 were considered to colocalize.

# SNV phenotype analysis

To investigate trait pleiotropy and evidence of association of urinary trait loci with other traits, we extracted from the GWAS Catalog pleiotropic loci shared between two traits at $P { < } 5 { \times } 1 0 ^ { - 8 }$ .

# Metabolomics analysis

Metabolomics analysis was performed using plasma samples from the METSIM study52, which included 6,136 Finnish male participants and 1,391 plasma metabolites $\dot { p }$ -value $< 1 0 ^ { \wedge }$ (−6)). Additionally, using the mGWAS-Explorer53 API (https://www.mgwas.ca), which integr ates data from 65 European population-based mGWAS databases, no significant associations $( p < 1 \times 1 0 ^ { \land } ( - 5 ) )$ were found between various metabolites and genetic variants.

# GTEx tissue specific expression analysis

We evaluated all genome-wide significant SNVs for evidence of eQTL using the GTEx database(www.gtexportal.org). We additionally searched median gene expression levels in 53 tissues from the GTEX database

and standardized gene expression values to map tissuespecific and cell-specific expression of genes near and/or in eQTL (eGenes). All analyses are based on R package xQTLbiolinks.

# Gene-based association analysis

We employed three distinct methods—TWAS-Fusion, SMR, and MAGMA—to identify genes shared between lung carcinoma and HF traits. The input files for all genelevel analyses were the complete GWAS summary statistics derived from the MTAG meta-analysis. In each method, the p-value threshold was adjusted using Bonferroni correction to control for multiple comparisons.

TWAS (Transcriptome-Wide Association Study) identifies tissue-specific gene-trait associations by integrating GWAS data with cis-SNV-based gene expression models. We performed TWAS using the FUSION software, leveraging post-mortem tissue expression profiles from GTEx (version 6), which includes pre-computed models.

Summary-data-based Mendelian Randomization (SMR) analysis combines GWAS data with eQTL studies to pinpoint genes whose expression levels are associated with complex traits due to either pleiotropy or causality. A significant SMR association could indicate a causal relationship, where the causal variant influences disease risk through changes in gene expression, pleiotropy, where the causal variant has pleiotropic effects on both gene expression and disease risk, or linkage, where separate causal variants affect gene expression and disease. To distinguish pleiotropy from linkage, SMR employs the HEIDI-outlier test. In our analysis, we utilized cis-eQTL summary data for whole blood from eQTLGen, a metaanalysis of 31,684 blood samples, as well as from GTEx V8 for nine relevant tissues, including artery aorta, subcutaneous adipose, artery coronary, artery tibial, heart atrial appendage, heart left ventricle, kidney cortex, liver, and whole blood. Genes significantly associated with lung carcinoma and HF trait pairs were defined by passing the Bonferroni-corrected $p$ -value thresholds and having a PHEIDI value greater than 0.05.

MAGMA (Multi-marker Analysis of GenoMic Annotation) is a robust method that employs multiple regression to properly account for linkage disequilibrium (LD) between markers and detect multi-marker effects. We conducted MAGMA analysis using the default settings and the European ancestry panel from the 1000 Genomes Project (Phase 3) as the LD reference.

# Over-representation enrichment analysis

We used the “clusterProfiler” package to perform GO (Gene Ontology) and KEGG (Kyoto Encyclopedia of Genes and Genomes) pathway enrichment analysis on the genes. Benjamini–Hochberg procedure was used to account for multiple tests $\left( \mathrm { F D R } < 0 . 0 5 \right)$ .

# Single cell analysis

The publicly available and in-house FASTQ files generated by $1 0 \times$ Genomics were aligned and quantified against the GRCh38 human reference genome using Cell Ranger software (Version 6.1.2) with default settings. The output from Cell Ranger and the count matrix were processed using the Read10X function from the Seurat package (Version 4.0.4) and the read.table function, respectively. The count matrix was then converted to the dgCMatrix format for further analysis. To eliminate potential interference from doublets, we removed predicted doublets using Scrublet. The merge function was employed to integrate individual datasets into a unified object, and the RenameCells function was used to ensure that all cell labels were unique. In total, 269,794 cells from various studies were pooled for analysis. Quality control was conducted based on several criteria. Cells with fewer than 200 detected genes or more than $2 0 \%$ mitochondrial content were excluded. Additionally, cells with over 6,000 detected genes were removed to further minimize the presence of doublets. To normalize the data, we used the global-scaling method “LogNormalize,” ensuring that the total gene expression for each cell was standardized with a scale factor of 10,000. The top 2,000 most variable genes were selected for downstream analysis using the FindVariableFeatures function. To regress out unwanted sources of variation, we used the ScaleData function, specifying UMI count and mitochondrial percentage as variables to regress. Principal component analysis (PCA) was performed on the highly variable features to reduce dimensionality, with the first 30 principal components selected for further analysis. To address batch effects, we applied the RunFastMNN function from the SeuratWrappers package (Version 0.3.0) for batch correction. Clustering was performed based on the edge weights between pairs of cells, using a shared nearest-neighbor graph generated by the Louvain algorithm implemented in the FindNeighbors and Find-Clusters functions. The resulting clusters were visualized using the UMAP method. For subclustering, a similar approach was applied, including normalization, selection of variably expressed features, dimensionality reduction, batch correction using RunFastMNN, and clustering. To annotate the cell clusters, differentially expressed markers were identified using the FindAllMarkers function, applying the default nonparametric Wilcoxon rank-sum test with Bonferroni correction.

# Drug target analysis

We utilized the following four drug databases: DrugCentral is a comprehensive drug information resource that integrates data from multiple sources, offering detailed information on drug properties. DGIdb is a database that focuses on drug-gene interactions, providing information

on how drugs interact with specific genes, which can be used to identify potential drug targets and explore drug repurposing opportunities based on genetic interactions. PharmGKB is a pharmacogenomics database that compiles data on genetic variations and their impact on drug response. DrugBank is a comprehensive resource that combines detailed information on FDA-approved drugs, investigational drugs, and their targets, offering insights into drug mechanisms, therapeutic potential, interactions, and pharmacokinetic properties.

# Conclusion

We performed integrative analyses of large-scale datasets to investigate the genetic interplay between pan-cancers and CVDs. We identified the most significant genetic association between LC and HF, although a causal relationship between the two conditions was not established. Furthermore, our analyses uncovered key target genes and pathways implicated in their shared etiology. These target genes were further validated at the transcriptomic level using single-cell sequencing, and concurrently, we identified potential therapeutic agents for managing these comorbidities through drug repurposing analyses. Collectively, our findings elucidate the genetic basis underlying the clinically observed co-morbidity of LC and HF, and propose targeted therapeutic strategies that may ultimately improve patient prognosis.

# Abbreviations

LC Lung Cancer

HF Heart Failure

GWAS Genome-Wide Association Study

SNV Single Nucleotide Variant

MTAG Multi-Trait Analysis of GWAS

CPASSOC Cross-Phenotype Association Analysis

LDSC Linkage Disequilibrium Score Regression

eQTL Expression Quantitative Trait Locus

# Supplementary Information

The online version contains supplementary material available at https://doi.or g/10.1186/s40959-025-00438-y.

Supplementary Material 1.

Supplementary Material 2.

Supplementary Material 3.

Supplementary Material 4.

Supplementary Material 5.

# Acknowledgements

We would like to express our sincere gratitude to all the individuals and clinical research staff for their dedicated assistance in data collection, analysis, and overall support throughout the study.

# Institutional Review Board Statement

Ethical review and approval were waived for this study because it exclusively used publicly available genomic datasets with pre-existing ethical approvals from original studies.

# Generative AI statement

The author(s) declare that no Generative AI was used in the creation of this manuscript.

# Conflicts of interest

The authors declare that the research was conducted in the absence of any commercial or financial relationships that could be construed as a potential conflict of interest.

# Authors’ contributions

LQ: Conceptualization, Data curation, Formal Analysis, Funding acquisition, Investigation, Methodology, Resources, Software, Validation, Visualization, Writing – original draft, Writing – review & editing, Project administration. YZ: Data curation, Formal Analysis, Investigation, Methodology, Resources, Software, Validation, Visualization, Writing – review & editing. SP: Writing – review & editing. FL: Conceptualization, Funding acquisition, Project administration, Supervision, Validation, Writing – review & editing.

# Funding

This research was funded by Key Laboratory of Medical Electrophysiology, Ministry of Education & MedicalElectrophysiological Key Laboratory of Sichuan Province, Institute of CardiovascularResearch, Southwest Medical University (HR24077 to F.L.).

# Data availability

This paper analyzes publicly available datasets, which are detailed in the Supplementary Data table. Cancer-related data were obtained from the publicly accessible GWAS Catalog dataset, as listed in Supplementary Data 1. Cardiovascular data were retrieved from publicly available cardiovascular disease GWAS databases, also presented in Supplementary Data 1.All codes supporting the conclusions of this article will be made available by the authors, without undue reservation.

# Declarations

# Ethics approval and consent to participate

Ethical review and approval was not required for this study in accordance with the local legislation and institutional requirements. The data analyzed in this study were obtained from publicly available databases.

# Competing interests

The authors declare no competing interests.

# Author details

1 The Second People’s Hospital of Yibin, Yibin 644000, China

2 Nanjing Medical University, Nanjing 211166, China

3 Intelligent Information Technology Research Center, Jingchu University of Techology, Jingmen 448000, China

4 Jingmen Cryptometry Application Techology Research Center, Jingmen 448000 , China

5 Key Laboratory of Medical Electrophysiology, Ministry of Education and Medical Electrophysiological Key Laboratory of Sichuan Province, Collaborative Innovation Center for Prevention of Cardiovascular Diseases, Institute of Cardiovascular Research, Southwest Medical University, Luzhou, China

6 Department of Cardiovascular Surgery, The Affiliated Hospital of Southwest Medical University, Luzhou 646000, China

7 Cardiovascular Remodeling and Dysfunction Key Laboratory of Luzhou, Luzhou 646000, China

# Received: 4 August 2025 / Accepted: 23 December 2025

# Published online: 12 January 2026

# References

1. Wilcox NS, Amit U, Reibel JB, Berlin E, Howell K, Ky B. Cardiovascular disease and cancer: shared risk factors and mechanisms. Nat Rev Cardiol. 2024;21(9):617–31. https://doi.org/10.1038/s41569-024-01017-x.   
2. Meijers WC, de Boer RA. Common risk factors for heart failure and cancer. Cardiovasc Res. 2019;115(5):844–53. https://doi.org/10.1093/cvr/cvz035.

3. de Boer RA, Meijers WC, van der Meer P, van Veldhuisen DJ. Cancer and heart disease: associations and relations. Eur J Heart Fail. 2019;21(12):1515–25. https ://doi.org/10.1002/ejhf.1539.   
4. Koene RJ, Prizment AE, Blaes A, Konety SH. Shared risk factors in cardiovascular disease and cancer. Circulation. 2016;133(11):1104–14. https://doi.org/10.1 161/circulationaha.115.020406.   
5. Aboumsallem JP, Moslehi J, de Boer RA. Reverse cardio-oncology: cancer development in patients with cardiovascular disease. J Am Heart Assoc. 2020;9(2):e013754. https://doi.org/10.1161/jaha.119.013754.   
6. Bell CF, Lei X, Haas A, Baylis RA, Gao H, Luo L, et al. Risk of cancer after diagnosis of cardiovascular disease. JACC: CardioOncology. 2023;5(4):431–40. https:/ /doi.org/10.1016/j.jaccao.2023.01.010.   
7. Stoltzfus KC, Zhang Y, Sturgeon K, Sinoway LI, Trifiletti DM, Chinchilli VM. and N. G. Zaorsky: Fatal heart disease among cancer patients. Nat Commun, 11(1), 2011 (2020) https://doi.org/10.1038/s41467-020-15639-5   
8. Battisti NML, Welch CA, Sweeting M, de Belder M, Deanfield J, Weston C, et al. Prevalence of cardiovascular disease in patients with potentially curable malignancies: A National registry dataset analysis. JACC CardioOncol. 2022;4(2):238–53. https://doi.org/10.1016/j.jaccao.2022.03.004.   
9. Florido R, Daya NR, Ndumele CE, Koton S, Russell SD, Prizment A, et al. Cardiovascular disease risk among cancer survivors: the Atherosclerosis Risk In Communities (ARIC) study. J Am Coll Cardiol. 2022;80(1):22–32. https://doi.or g/10.1016/j.jacc.2022.04.042.   
10. Siegel RL, Giaquinto AN, Jemal A. Cancer statistics, 2024. CA Cancer J Clin. 2024;74(1):12–49. https://doi.org/10.3322/caac.21820.   
11. Bozkurt B, Coats AJS, Tsutsui H, Abdelhamid CM, Adamopoulos S, Albert N, et al. Universal definition and classification of heart failure: a report of the Heart Failure Society of America, Heart Failure Association of the European Society of Cardiology, Japanese Heart Failure Society and Writing Committee of the Universal Definition of Heart Failure: endorsed by the Canadian Heart Failure Society, Heart Failure Association of India, Cardiac Society of Australia and New Zealand, and Chinese Heart Failure Association. Eur J Heart Fail. 2021;23(3):352–80. https://doi.org/10.1002/ejhf.2115.   
12. Zhang S, Liu L, Shi S, He H, Shen Q, Wang H, et al. Bidirectional association between cardiovascular disease and lung cancer in a prospective cohort study. J Thorac Oncol. 2024;19(1):80–93. https://doi.org/10.1016/j.jtho.2023.0 9.004.   
13. Wu YY, Hsu YL, Huang YC, Su YC, Wu KL, Chang CY, et al. Characterization of the pleural microenvironment niche and cancer transition using single-cell RNA sequencing in EGFR-mutated lung cancer. Theranostics. 2023;13(13):4412–29. https://doi.org/10.7150/thno.85084.   
14. Duan R, Ye K, Li Y, Sun Y, Zhu J, Ren J. Heart failure-related genes associated with oxidative stress and the immune landscape in lung cancer. Front Immunol. 2023;14:1167446. https://doi.org/10.3389/​f​​i​mmu.2023.1167446.   
15. Bertero E, Robusto F, Rulli E, D’Ettorre A, Bisceglia L, Staszewsky L, et al. Cancer incidence and mortality according to Pre-Existing heart failure in a Community-Based cohort. JACC CardioOncol. 2022;4(1):98–109. https://doi.or g/10.1016/j.jaccao.2021.11.007.   
16. Lindgren MP, PirouziFard M, Smith JG, Sundquist J, Sundquist K, Zöller B. A Swedish nationwide adoption study of the heritability of heart failure. JAMA Cardiol. 2018;3(8):703–10. https://doi.org/10.1001/jamacardio.2018.1919.   
17. Samadder NJ, Riegert-Johnson D, Boardman L, Rhodes D, Wick M, Okuno S, et al. Comparison of universal genetic testing vs guideline-directed targeted testing for patients with hereditary cancer syndrome. JAMA Oncol. 2021;7(2):230–7. https://doi.org/10.1001/jamaoncol.2020.6252.   
18. McKay JD, Hung RJ, Han Y, Zong X, Carreras-Torres R, Christiani DC, et al. Large-scale association analysis identifies new lung cancer susceptibility loci and heterogeneity in genetic susceptibility across histological subtypes. Nat Genet. 2017;49(7):1126–32. https://doi.org/10.1038/ng.3892.   
19. Timofeeva MN, Hung RJ, Rafnar T, Christiani DC, Field JK, Bickeböller H, et al. Influence of common genetic variation on lung cancer risk: meta-analysis of 14 900 cases and 29 485 controls. Hum Mol Genet. 2012;21(22):4980–95. http s://doi.org/10.1093/hmg/dds334.   
20. Byun J, Han Y, Li Y, Xia J, Long E, Choi J, et al. Cross-ancestry genome-wide meta-analysis of 61,047 cases and 947,237 controls identifies new susceptibility loci contributing to lung cancer. Nat Genet. 2022;54(8):1167–77. https://d oi.org/10.1038/s41588-022-01115-x.   
21. Chang L, Zhou G, Ou H, Xia J. mGWAS-Explorer: Linking SNPs, genes, metabolites, and diseases for functional insights. Metabolites. 2022;12(6):526. https:// doi.org/10.3390/metabo12060526.

22. Claussnitzer M, Cho JH, Collins R, Cox NJ, Dermitzakis ET, Hurles ME, et al. A brief history of human disease genetics. Nature. 2020;577(7789):179–89. http s://doi.org/10.1038/s41586-019-1879-7.   
23. Shi J, Shiraishi K, Choi J, Matsuo K, Chen TY, Dai J, et al. Genome-wide association study of lung adenocarcinoma in East Asia and comparison with a European population. Nat Commun. 2023;14(1):3043. https://doi.org/10.1038 /s41467-023-38196-z.   
24. Gorman BR, Ji SG, Francis M, Sendamarai AK, Shi Y, Devineni P, et al. Multiancestry GWAS meta-analyses of lung cancer reveal susceptibility loci and elucidate smoking-independent genetic risk. Nat Commun. 2024;15(1):8629. https://doi.org/10.1038/s41467-024-52129-4.   
25. Bulik-Sullivan B, Finucane HK, Anttila V, Gusev A, Day FR, Loh PR, et al. An atlas of genetic correlations across human diseases and traits. Nat Genet. 2015;47(11):1236–41. https://doi.org/10.1038/ng.3406.   
26. Turley P, Walters RK, Maghzian O, Okbay A, Lee JJ, Fontana MA, et al. Multi-trait analysis of genome-wide association summary statistics using MTAG. Nat Genet. 2018;50(2):229–37. https://doi.org/10.1038/s41588-017-0009-4.   
27. Zhu X, Feng T, Tayo BO, Liang J, Young JH, Franceschini N, et al. Meta-analysis of correlated traits via summary statistics from GWASs with an application in hypertension. Am J Hum Genet. 2015;96(1):21–36. https://doi.org/10.1016/j.aj hg.2014.11.011.   
28. Wallace C. Statistical testing of shared genetic control for potentially related traits. Genet Epidemiol. 2013;37(8):802–13. https://doi.org/10.1002/gepi.2176 5.   
29. Wacholder S, Chatterjee N, Caporaso N. Intermediacy and gene-environment interaction: the example of CHRNA5-A3 region, smoking, nicotine dependence, and lung cancer. J Natl Cancer Inst. 2008;100(21):1488–91. https://doi. org/10.1093/jnci/djn380.   
30. Liu Y, Liu P, Wen W, James MA, Wang Y, Bailey-Wilson JE, et al. Haplotype and cell proliferation analyses of candidate lung cancer susceptibility genes on chromosome 15q24-25.1. Cancer Res. 2009;69(19):7844–50. https://doi.org/1 0.1158/0008-5472.Can-09-1833.   
31. Tsipouras P, Del Mastro R, Sarfarazi M, Lee B, Vitale E, Child AH, et al. Genetic linkage of the Marfan syndrome, ectopia lentis, and congenital contractural arachnodactyly to the fibrillin genes on chromosomes 15 and 5. The International Marfan Syndrome Collaborative Study. N Engl J Med. 1992;326(14):905–9. https://doi.org/10.1056/nejm199204023261401.   
32. MacArthur J, Bowler E, Cerezo M, Gil L, Hall P, Hastings E, et al. The new NHGRI-EBI catalog of published genome-wide association studies (GWAS catalog). Nucleic Acids Res. 2017;45(D1):D896-d901. https://doi.org/10.1093/ nar/gkw1133.   
33. Gusev A, Ko A, Shi H, Bhatia G, Chung W, Penninx BW, et al. Integrative approaches for large-scale transcriptome-wide association studies. Nat Genet. 2016;48(3):245–52. https://doi.org/10.1038/ng.3506.   
34. Zhu Z, Zhang F, Hu H, Bakshi A, Robinson MR, Powell JE, et al. Integration of summary data from GWAS and eQTL studies predicts complex trait gene targets. Nat Genet. 2016;48(5):481–7. https://doi.org/10.1038/ng.3538.   
35. de Leeuw CA, Mooij JM, Heskes T, Posthuma D. MAGMA: generalized geneset analysis of GWAS data. PLoS Comput Biol. 2015;11(4):e1004219. https://do i.org/10.1371/journal.pcbi.1004219.   
36. Koenig AL, Shchukina I, Amrute J, Andhey PS, Zaitsev K, Lai L, et al. Single-cell transcriptomics reveals cell-type-specific diversification in human heart failure. Nat Cardiovasc Res. 2022;1(3):263–80. https://doi.org/10.1038/s4416 1-022-00028-6.   
37. Ursu O, Holmes J, Bologa CG, Yang JJ, Mathias SL, Stathias V, et al. DrugCentral 2018: an update. Nucleic Acids Res. 2019;47(D1):D963-d970. https://doi.org/1 0.1093/nar/gky963.   
38. Cotto KC, Wagner AH, Feng YY, Kiwala S, Coffman AC, Spies G, et al. DGIdb 3.0: a redesign and expansion of the drug-gene interaction database. Nucleic Acids Res. 2018;46(D1):D1068-d1073. https://doi.org/10.1093/nar/gkx1143.   
39. Barbarino JM, Whirl-Carrillo M, Altman RB, Klein TE. PharmGKB: a worldwide resource for pharmacogenomic information. Wiley Interdiscip Rev Syst Biol Med. 2018;10(4):e1417. https://doi.org/10.1002/wsbm.1417.   
40. Knox C, Wilson M, Klinger CM, Franklin M, Oler E, Wilson A, et al. Drug-Bank 6.0: the DrugBank knowledgebase for 2024. Nucleic Acids Res. 2024;52(D1):D1265-d1275. https://doi.org/10.1093/nar/gkad976.   
41. Lenneman CG, Sawyer DB. Cardio-oncology: an update on cardiotoxicity of cancer-related treatment. Circ Res. 2016;118(6):1008–20. https://doi.org/10.11 61/circresaha.115.303633.

42. Banke A, Schou M, Videbaek L, Møller JE, Torp-Pedersen C, Gustafsson F, et al. Incidence of cancer in patients with chronic heart failure: a long-term followup study. Eur J Heart Fail. 2016;18(3):260–6. https://doi.org/10.1002/ejhf.472.   
43. Amos CI, Wu X, Broderick P, Gorlov IP, Gu J, Eisen T, et al. Genome-wide association scan of Tag SNPs identifies a susceptibility locus for lung cancer at 15q25.1. Nat Genet. 2008;40(5):616–22. https://doi.org/10.1038/ng.109.   
44. Schwartz AG, Cote ML, Wenzlaff AS, Land S, Amos CI. Racial differences in the association between SNPs on 15q25.1, smoking behavior, and risk of nonsmall cell lung cancer. J Thorac Oncol. 2009;4(10):1195–201. https://doi.org/1 0.1097/JTO.0b013e3181b244ef.   
45. Hancock DB, Wang JC, Gaddis NC, Levy JL, Saccone NL, Stitzel JA, et al. A multiancestry study identifies novel genetic associations with CHRNA5 methylation in human brain and risk of nicotine dependence. Hum Mol Genet. 2015;24(20):5940–54. https://doi.org/10.1093/hmg/ddv303.   
46. Kaur-Knudsen D, Nordestgaard BG, Bojesen SE. CHRNA3 genotype, nicotine dependence, lung function and disease in the general population. Eur Respir J. 2012;40(6):1538–44. https://doi.org/10.1183/09031936.00176811.   
47. van Zuydam NR, Stiby A, Abdalla M, Austin E, Dahlström EH, McLachlan S, et al. Genome-wide association study of peripheral artery disease. Circulation: Genomic and Precision Medicine. 2021;14(5):e002862. https://doi.org/10.116 1/circgen.119.002862.   
48. Halldén S, Sjögren M, Hedblad B, Engström G, Hamrefors V, Manjer J, et al. Gene variance in the nicotinic receptor cluster (CHRNA5-CHRNA3-CHRNB4) predicts death from cardiopulmonary disease and cancer in smokers. J Intern Med. 2016;279(4):388–98. https://doi.org/10.1111/joim.12454.   
49. Hanahan D, Monje M. Cancer hallmarks intersect with neuroscience in the tumor microenvironment. Cancer Cell. 2023;41(3):573–80. https://doi.org/10. 1016/j.ccell.2023.02.012.   
50. Mancusi R, Monje M. The neuroscience of cancer. Nature. 2023;618(7965):467–79. https://doi.org/10.1038/s41586-023-05968-y.   
51. Monje M, Borniger JC, D’Silva NJ, Deneen B, Dirks PB, Fattahi F, et al. Roadmap for the emerging field of cancer neuroscience. Cell. 2020;181(2):219–22. https ://doi.org/10.1016/j.cell.2020.03.034.   
52. Winkler F, Venkatesh HS, Amit M, Batchelor T, Demir IE, Deneen B, et al. Cancer neuroscience: state of the field, emerging directions. Cell. 2023;186(8):1689– 707. https://doi.org/10.1016/j.cell.2023.02.002.

53. Arnold SV, Silverman DN, Gosch K, Nassif ME, Infeld M, Litwin S, et al. Betablocker use and heart failure outcomes in mildly reduced and preserved ejection fraction. JACC: Heart Failure. 2023;11(8):893–900. https://doi.org/10.1 016/j.jchf.2023.03.017.   
54. Hernandez AF, Udell JA, Jones WS, Anker SD, Petrie MC, Harrington J, et al. Effect of empagliflozin on heart failure outcomes after acute myocardial infarction: insights from the EMPACT-MI trial. Circulation. 2024;149(21):1627– 38. https://doi.org/10.1161/circulationaha.124.069217.   
55. Patel J, Rassekh N, Fonarow GC, Deedwania P, Sheikh FH, Ahmed A, et al. Guideline-directed medical therapy for the treatment of heart failure with reduced ejection fraction. Drugs. 2023;83(9):747–59. https://doi.org/10.1007/ s40265-023-01887-4.   
56. Ireland AS, Micinski AM, Kastner DW, Guo B, Wait SJ, Spainhower KB, et al. MYC drives temporal evolution of small cell lung cancer subtypes by reprogramming neuroendocrine fate. Cancer Cell. 2020;38(1):60-78.e12. https://doi .org/10.1016/j.ccell.2020.05.001.   
57. Redin E, Sridhar H, Zhan YA, Pereira Mello B, Zhong H, Durani V, et al. SMARCA4 controls state plasticity in small cell lung cancer through regulation of neuroendocrine transcription factors and REST splicing. J Hematol Oncol. 2024;17(1):58. https://doi.org/10.1186/s13045-024-01572-3.   
58. Tendler S, Dunphy MP, Agee M, O’Donoghue J, Aly RG, Choudhury NJ, et al. Imaging with [(89)Zr]Zr-DFO-SC16.56 anti-DLL3 antibody in patients with high-grade neuroendocrine tumours of the lung and prostate: a phase 1/2, first-in-human trial. Lancet Oncol. 2024;25(8):1015–24. https://doi.org/10.101 6/s1470-2045(24)00249-3.   
59. Aune D, Schlesinger S, Norat T, Riboli E. Tobacco smoking and the risk of abdominal aortic aneurysm: a systematic review and meta-analysis of prospective studies. Sci Rep. 2018;8(1):14786. https://doi.org/10.1038/s41598-01 8-32100-2.   
60. Zheng S, Tsao PS, Pan C. Abdominal aortic aneurysm and cardiometabolic traits share strong genetic susceptibility to lipid metabolism and inflammation. Nat Commun. 2024;15(1):5652. https://doi.org/10.1038/s41467-024-49921-7.

# Publisher’s Note

Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional affiliations.