# Protective role of PCED1B-expressing naive CD4+ T cells in sepsis

Weifeng Shang1 , Hang Qian2 , Dongjie Chen3 , Sheng Zhang1 , Xiaojun Pan1 , Sisi Huang1 , Zhenliang Wen1 , Jiao Liu2 , Dechang Chen1

1 Department of Critical Care Medicine, Ruijin Hospital North, Shanghai Jiao Tong University School of Medicine, Shanghai 201801, China;   
2 Department of Critical Care Medicine, Ruijin Hospital, Shanghai Jiao Tong University School of Medicine, Shanghai 200025, China;   
3 Department of Pancreatic Surgery, Zhongshan Hospital, Fudan University, Shanghai 200032, China.

# Abstract

Background: Sepsis is a global health challenge associated with high morbidity and mortality rates. Early diagnosis and treatment are challenging because of the limited understanding of its underlying mechanisms. This study aimed to identify effective biomarkers for diagnosing and treating sepsis through an integrated multi-method approach.

Methods: Publicly available single-cell RNA sequencing (scRNA-seq) and bulk RNA-seq datasets were analyzed for naive $\mathrm { C D 4 ^ { + } }$ T cell-specific genes. Based on these hub genes, Mendelian randomization (MR) analysis, followed by the MR-Bayesian model averaging (MR-BMA) algorithm, was implemented to explore the causality between these genes and sepsis. In addition, singlecell-type expression analysis, cell–cell communication detection, metabonomic evaluation, clinical samples, and both in vivo and in vitro studies were conducted to unveil the underlying mechanisms of potential therapeutic targets.

Results: scRNA-seq revealed significant depletion of naive $\mathrm { C D 4 ^ { + } }$ T cells in sepsis, identifying 33 key genes. Both MR and MR-BMA analyses confirmed that elevated proportion of naive $\mathrm { C D 4 ^ { + } }$ T cell in total $\mathrm { \bar { C } D 4 ^ { + } }$ T cells were related to sepsis occurrence (odds ratio $[ \mathrm { O R } ] = 0 . 9 0$ , $9 5 \%$ confidence interval [CI], 0.83–0.97, $P = 0 . 0 0 7 _ { \cdot }$ ) and 28-day mortality associated with sepsis $\mathrm { \Delta } \mathrm { Q R } = 0 . 7 5$ $9 5 \%$ CI, 0.64–0.88, $P < 0 . 0 0 1$ ). Notably, among the 33 hub genes, PC-esterase domain containing 1B (PCED1B) exhibited a strong causal association with 28-day mortality in patients with sepsis $\mathrm { ( O R = 0 . 6 4 }$ , $9 5 \%$ CI, 0.51–0.81, $P < 0 . 0 0 1 )$ ), which was further validated by bulk RNA-seq analysis. PCED1B mediated the impact of proportion of naive $\mathrm { C D 4 ^ { + } }$ T cell in $\mathrm { C D 4 ^ { + } }$ T cell on sepsis-related mortality. In addition, clinical samples and both in vivo and in vitro experiments validated the elevated expression of PCED1B in naive $\mathrm { C D 4 ^ { + } }$ T cells derived from sepsis patients and mice. Mechanistic investigations revealed $P C E D 1 B ^ { + }$ $\mathrm { C D 4 ^ { + } }$ T cells may interact with monocytes/dendritic cells through the macrophage migration inhibitory factor (MIF)– $\mathrm { ( C D 7 4 ^ { + } C D 4 4 ) }$ axis, concurrently engaging with B cells/plasmablasts through the MIF– $\mathrm { ^ { \prime } C D 7 4 ^ { + } C X C R 4 }$ ) axis, thereby regulating multiple metabolic alterations in sepsis.

Conclusion: The interplay between PCED1B and naive $\mathrm { C D 4 ^ { + } }$ T cells, as revealed by this study, is instrumental in developing immunotherapeutic strategies for sepsis.

Keywords: Sepsis; Naive $\mathrm { C D 4 ^ { + } }$ T cell; Mendelian randomization; Expression quantitative trait loci; Single-cell RNA sequencing

# Introduction

Sepsis is defined as life-threatening organ dysfunction resulting from a dysregulated response to infection.[1] It is a highly heterogeneous disease with varied clinical manifestations, posing a serious threat to global health and safety.[2] Reports indicate that in 2017, approximately 48.9 million cases of sepsis occurred worldwide, resulting in nearly 11 million deaths.[3] In China, the incidence of sepsis in intensive care units is estimated to range from $2 0 . 6 \%$ to $5 0 . 8 \%$ , with mortality rates between $1 0 . 3 \%$ and $4 4 . 4 \%$ .[4] Reducing the incidence and mortality of sepsis depends on preventing its onset and interrupting its progression.[5] Current prevention measures involve identifying high-risk groups, controlling infections, mitigating cytokine storms, and ensuring vascular protection.

# Access this article online

Quick Response Code:

![](images/01f684510d6ec48790be81301524d0ca2645e4315c25cd7d95c93bef94ba5f0a.jpg)

Website:

www.cmj.org

DOI:

10.1097/CM9.0000000000003943

However, a limited understanding of the complex pathophysiology of sepsis hinders efforts to halt its progression from infection.[5] Although antibiotic management and organ support therapy remain primary treatments, specific interventions are lacking.[6] Consequently, there is an urgent need to elucidate sepsis pathogenesis and identify novel targets for effective prevention and treatment.

Immune dysregulation plays a crucial role in the development of sepsis.[7] In the early stages, infection can trigger a potentially excessive cytokine-mediated inflammatory response, leading to tissue damage, endothelial dysfunction, and

Weifeng Shang, Hang Qian, and Dongjie Chen contributed equally to this work.

Correspondence to: Dechang Chen, Department of Critical Care Medicine, Ruijin Hospital, Shanghai Jiao Tong University School of Medicine, No. 197 Ruijin 2nd Road, Shanghai 200025, China

E-Mail: 18918520002@189.cn;

Jiao Liu, Department of Critical Care Medicine, Ruijin Hospital North, Shanghai Jiao Tong University School of Medicine, Shanghai 201801, China

E-Mail: catherine015@163.com

Copyright $\circledcirc$ 2026 The Chinese Medical Association, produced by Wolters Kluwer, Inc. under the CC-BY-NC-ND license. This is an open access article distributed under the terms of the Creative Commons Attribution-Non Commercial-No Derivatives License 4.0 (CCBY-NC-ND), where it is permissible to download and share the work provided it is properly cited. The work cannot be changed in any way or used commercially without permission from the journal.

Chinese Medical Journal 2026;139(4)

Received: 27-08-2025; Online: 06-01-2026 Edited by: Jing Ni

organ failure.[8] Subsequently, altered immune cell phenotypes, diminished antigen presentation, cellular energy deficits, and immune cell death result in immunosuppression, heightening susceptibility to secondary infections and mortality.[8] There is a strong association between specific immune cells, particularly T cells, and sepsis development.[9,10] For instance, Sjaastad et $a l ^ { [ 9 ] }$ performed an animal study showing significantly lower numbers of $\mathrm { C D 1 1 a ^ { - } C D 4 9 d ^ { - } }$ naive $\mathrm { C D 4 ^ { + } }$ T cells in the cecal ligation and puncture (CLP) group compared with the sham group. Furthermore, Inoue et $a \hat { l } ^ { [ 1 0 ] }$ demonstrated that naive $\mathrm { C D 4 ^ { + } }$ T cells were significantly reduced in elderly patients with sepsis compared with their younger adult counterparts, which may explain the poorer survival rates among the elderly. Naive $\bar { \mathrm { C D 4 ^ { + } } }$ T cells serve as progenitors of all effector T-cell subsets. Upon interaction with the antigen–major histocompatibility complex (MHC) complex, naive $\mathrm { C D 4 ^ { + } }$ T cells become activated and differentiate into certain types of effector cells, playing a vital role in coordinating the immune response to various infections.[11] However, most studies focus on single or partial subtypes of naive $\mathrm { C D 4 ^ { + } }$ T cells, lacking a comprehensive perspective of the host immune response to sepsis, and often fail to uncover related molecular mechanisms.[12] Furthermore, although primarily observational, these studies are prone to confounding and reverse causality, rendering the causal link between naive $\mathrm { C D 4 ^ { + } }$ T cells and sepsis ambiguous.

The advent of sequencing technologies has facilitated comprehensive assessments and analyses of immune cells. Currently, the primary sequencing techniques are single-cell RNA sequencing (scRNA-seq) and bulk RNA sequencing (bulk RNA-seq). scRNA-seq, which analyzes gene expression profiles at single-cell resolution, aids in identifying distinct immune cell subsets and their gene profiles in diseases, elucidating cell fate branch points, and revealing intercellular communication networks.[13] Conversely, bulk RNA-seq provides a tissue-wide transcriptional landscape but may obscure critical differences between individual cells.[14] The application of these two techniques in sepsis research has shown promise, yet their combined use remains unexplored.[15–17] In addition, Mendelian randomization (MR) is an indispensable tool that uses genetic variations as instrumental variables (IVs) to assess the causal effects of exposures on outcomes.[18] Given that genetic variations are randomly transmitted to offspring through gametes and occur before disease, MR is less susceptible to confounding and reverse causality.[19]

In the present study, we systematically profiled the immune cell landscape in sepsis using scRNA-seq analysis, focusing on the significantly reduced naive $\bar { \mathrm { C D 4 ^ { + } } }$ T cells. By combining single-cell and bulk RNA sequencing data, we seek to identify key molecular signatures associated with these immune cells. Furthermore, we employ MR analysis to assess potential causal relationships between naive $\mathrm { C D 4 ^ { + } }$ T cell-related markers and sepsis susceptibility and outcomes. This study aims to provide novel insights into the immune mechanisms underlying sepsis and to identify potential targets for future therapeutic intervention.

# Methods

# Data acquisition

The sepsis scRNA-seq dataset EGAS00001006283 was downloaded from the European Genome-phenome Archive (https://ega-archive.org/studies/EGAS00001006283), which includes peripheral blood scRNA-seq data from 6 healthy controls and 26 septic patients for analysis. Two samples from the sepsis group and two samples from the control group in GSE167363 (https://www.ncbi.nlm.nih. gov/geo/query/acc.cgi?acc $=$ GSE167363) dataset were also utilized for validation. Furthermore, we screened bulk RNA-seq data and related clinical information from GSE95233 (https://www.ncbi.nlm.nih.gov/geo/query/acc. cgi?ac GSE95233) and GSE65682 (https://www.ncbi.nlm. nih.gov/geo/query/acc.cgi?acc=GSE65682), which included peripheral blood of 51 septic patients $+ 2 2$ HCs from GSE95233, 479 patients $+ 4 2$ HCs from GSE65682, respectively. For MR exposure data, comprehensive genome-wide association studies (GWAS) statistics on naive $\mathrm { C D 4 ^ { + } }$ T cells were obtained from the publicly available GWAS catalog (accession numbers from GCST90001391 to GCST90002121), which included naive $\mathrm { C D 4 ^ { + } }$ T cell percentage of $\mathrm { C D 4 ^ { + } }$ T cells and naive $\mathrm { C D 4 ^ { + } }$ T cell percentage of total T cells.[20] Expression quantitative trait loci (eQTL) summary statistics were obtained from the Cap Analysis of Gene Expression (CAGE) method,[21] which consisted of 2765 individuals (predominantly European) with gene expression measured at the transcriptional level in peripheral blood. For MR outcome data, summary statistics for sepsis phenotypes were obtained from the Integrative Epidemiology Unit (IEU) Open GWAS with summary-level data from the UK Biobank (https://gwas. mrcieu.ac.uk/). The UK Biobank is a large cohort of adult volunteers from the UK, described in detail elsewhere.[22] Sepsis phenotypes included sepsis, critical care (total cases: 1380; total controls: 429,985) and sepsis, 28-day death in critical care (total cases: 347; total controls: 431,018). All participants of these studies were of European ancestry. Admissions for sepsis were confirmed in the UK Biobank using the International Classification of Disease (ICD) code-linked secondary care data. ICD-10 codes A02, A39, A40, and A41 were used to identify sepsis cases, consistent with recent literature.[23] Cases were included if the code appeared in either primary or secondary diagnostic positions in Hospital Episode Statistics data provided by the UK Biobank. Controls were defined as individuals not categorized as cases. Analyses were performed using regenie v2.2.4 (Regeneron Genetics Center), adjusted for age, sex, chip, and the first 10 principal components (PCs).[24] In addition, we selected infectious diseases, encompassing any infection, bacterial infection, and viral infection,[25] as well as inflammatory bowel disease (IBD), including ulcerative colitis (UC) and Crohn’s disease (CD), as outcome data for our MR analysis [Figure 1, Supplementary Table 1, http://links.lww.com/CM9/C721].

# scRNA-seq analysis

The count matrix and clinical information were combined to create an object using the Seurat package in R software (version 4.2.3; R Foundation Inc., Vienna, Austria).[26]

![](images/3b0751178a438009211cb11090a3946cfa294d8fe2d89511b362a8cb738ee32a.jpg)  
A

![](images/0befcd95e0fc10ec8c1cda18e10ffdf9fd69bbda8cc540f58b8f437404a0e8c4.jpg)  
B

![](images/645beb1f362bea95cd74e23004499deaa91725c9db4daf26223b897466a43510.jpg)  
C   
Figure 1: Analysis approach of this study. (A) Screening of naive $\complement \mathsf { D } 4 ^ { + } \intercal$ cells in scRNA-seq samples and identification of hub genes associated with naive $\complement \mathsf { D 4 ^ { + } } \intercal$ cells. (B) Mendelian randomization (MR) analysis processes of naive $\mathtt { C D 4 ^ { + } }$ T cells and their hub genes with sepsis outcomes. (C) Validation and functional analysis of PCED1B and naive $\complement \mathsf { D } 4 ^ { + } \intercal$ cell MR results. CD: Crohn’s disease; DEGs: Differentially expressed genes; eQTL: Expression quantitative trait locus; IBD: Inflammatory bowel disease; MR: Mendelian randomization; MR-BMA: MR-Bayesian method averaging; PCED1B: PC-esterase domain containing 1B; qRT-PCR: Quantitative reverse transcription polymerase chain reaction; UC: Ulcerative colitis; WB: Western blot.

First, poor-quality cells and genes were filtered out (specifically, cells expressing ${ < } 1 0 0$ or ${ > } 4 0 0 0$ genes, ${ > } 1 0 \%$ mitochondrial reads, ${ > } 2 \%$ hemoglobin reads or a $\log _ { 1 0 }$ (unique molecular identifier [UMI]) per gene) $< 0 . 6$ were removed. Genes expressed in ${ < } 1 0$ cells or with a total count $< 3$ were also excluded). The Seurat package was then used for normalization and scaling of the expression matrix using default settings. The Harmony package was used to evaluate and remove batch effects across

samples.[27] To reduce the dimensionality of the expression matrix, principal component analysis (PCA) was performed based on 2000 highly variable genes. Unsupervised cell clusters were obtained through a graph-based clustering approach (using the top $2 0 ~ \mathrm { P C s }$ were selected; resolution $= 0 . 5$ ) and visualized by Uniform Manifold Approximation and Projection (UMAP) dimensionality reduction. Clusters were annotated to known biological cell types according to the expression of canonical

markers from the literature.[28,29] Differentially expressed genes (DEGs) among each cell type were identified using the FindAllMarkers function under the criteria: $\operatorname { L o g } _ { 2 }$ Fold Change (logFC) ${ > } 0 . 2 5$ ; min.pct ${ > } 0 . 2 5$ ; adjusted $P < 0 . 0 5$ . Pathway analysis and visualization based on these DEGs were performed using the Metascape online tool (https:// www.metascape.org).

# MR analysis

This MR study adhered to the Strengthening the Reporting of Observational Studies in Epidemiology using MR (STROBE-MR) guidance [Supplementary Table 2, http:// links.lww.com/CM9/C721].[30] Three assumptions must be satisfied for MR analysis: (1) Relevance: The IVs must be strongly associated with the exposures of interest; (2) Independence: The IVs must be independent of unmeasured confounders; and (3) Exclusion restriction: The IVs should affect the outcome solely through the exposures of interest.[31] In this MR study, naive $\bar { \mathrm { C D 4 ^ { + } T } }$ cells, their associated hub genes, and sepsis and sepsis-related death served as exposure and outcome, respectively.

Single nucleotide polymorphisms (SNPs) were used as IVs for MR analysis based on the following criteria: (1) SNPs with a $P$ value of $< 5 \times 1 0 ^ { - 8 }$ (which represents the genomewide significance threshold); for naive $\mathrm { C D 4 ^ { + } }$ T cells, the significance level for IVs corresponding to each immune trait was set at $1 \times 1 0 ^ { - 5 }$ based on recent studies.[32,33] (2) To ensure independence, we applied linkage disequilibrium (LD) clumping with a $1 0 \mathrm { \ i M B }$ window, excluding SNPs exhibiting large $P$ values at an $R ^ { 2 }$ threshold of $\ge 0 . 1$ in relation to LD, using the European population as a reference. (3) $F .$ -statistics were used to assess the strength of the IVs, retaining only strong IVs $F$ -statistics ${ > } 1 0$ ) for each exposure evaluated. (4) We analyzed whether the SNPs were independent of confounding factors at genome-wide significance levels using the Phenoscanner V2 website (http://phenoscanner.medschl.cam.ac.uk), and SNPs associated with potential confounding factors were excluded. (5) Outcomes associated with SNPs were removed. Following these steps, the remaining SNPs were used as IVs. When only one SNP was available for the IV, the Wald ratio was used. For scenarios with more than two SNPs, the inverse variance weighted MR (IVW-MR) method served as the primary analysis, and the pooled causal estimate was estimated by combining SNP-specific Wald ratio of each SNP with the outcome. IVW assumes that all genetic variants are valid, representing the most powerful method for MR estimation, although it is prone to pleiotropic bias.[34] Consequently, IVW-MR was used as the primary method in this study for estimating the causal effect of naive $\mathrm { C D 4 ^ { + } }$ T cells and their associated hub genes on the risk of sepsis and sepsis-related death. Furthermore, additional MR analyses, including MR-Egger regression and the weighted median approach, were used as supportive methods. MR-Egger regression offers a test for unbalanced pleiotropy and substantial heterogeneity but requires a larger sample size for the same exposure variation.[35] The weighted median approach provides consistent estimates of effect when at least half of the weighted variance contributed by horizontal pleiotropy is valid.[36]

# Sensitivity analysis

Heterogeneity was assessed using Cochran’s Q statistic,[34] and MR-Egger intercept tests were used to assess potential horizontal pleiotropy.[35] Importantly, MR pleiotropy residual sum and outlier (MR-PRESSO) tests were implemented for comprehensive assessments of heterogeneity and detection of outliers exhibiting potential horizontal pleiotropy.[37] When the percentage of horizontal pleiotropy variants was less than $1 0 \%$ , the causal estimates obtained from the MR-PRESSO outlier adjustment were deemed more accurate than those from IVW and MR-Egger regression.[37] $P$ values greater than 0.05 indicated the absence of heterogeneity or pleiotropy among the SNPs.

# MR-Bayesian model averaging

Considering the substantial correlation among hub genes, we employed the MR-BMA approach to identify dominant genes. Compared with conventional multivariable MR methods, MR-BMA is particularly useful for investigating high-dimensional datasets characterized by significant genetic correlation. It is important to note that, although MR-BMA is designed to pinpoint potential causal risk factors from a pool of candidate traits, achieving certainty in this selection is frequently elusive.

Following the results from the univariable MR (UVMR) in the primary analysis, we identified subcategories demonstrating enrichment of significant gene traits. These traits served as inputs for UVMR analyses exhibiting evidence of association. We computed the posterior probability (PP) for each specific model after pooling and clustering SNPs with $r ^ { 2 }$ values below 0.1 at a distance of $^ { 1 0 , 0 0 0 } \mathrm { k b }$ . To assess the relative importance of traits, we used the marginal inclusion probability (MIP), representing the sum of the PP across all models. The highest MIP rank indicates the strongest “true causal” candidate traits. Furthermore, we computed the model-averaged causal estimate (MACE), reflecting the average direct effect of each metabolic trait on the outcomes. We then prioritized the best models based on their PP values, using a PP threshold of 0.02. To detect invalid instruments, we used Q statistics and Cook’s distance to identify outliers. After eliminating outlying SNPs, we repeated the aforementioned steps to acquire optimal model and estimation values (PP, MIP, causal estimates, and MACE). Using MR-BMA, we identified dominant factors associated with increased risks of sepsis.[38]

# Colocalization analysis

Colocalization was used as a sensitivity analysis to investigate whether two traits exhibiting an association in MR analyses share the same causal variant at a specific locus. The colocalization method assumes a maximum of one causal variant per trait within the examined genomic region. For MR analyses demonstrating evidence of association, colocalization analysis was performed by generating windows of $\pm ~ 1 0 0 ~ \mathrm { { \dot { k } b } }$ around the top SNP used as a proxy for the exposure. The coloc package in R (version 4.2.3; R Foundation, Vienna, Austria) uses

approximate Bayes factor computation to generate PPs for five hypotheses regarding whether a single variant is shared between two traits: hypothesis 0 (H0): no genetic association in the region for either trait; H1/H2: a genetic association exclusive to the first/second trait in the region; H3: both traits associated but with distinct causal variants; and $H 4$ : both traits associated and sharing a single causal variant.[39] A PP value of ${ \ge } 0 . 8 0$ was considered supportive evidence of colocalization.

# Bulk RNA-seq analysis

DEG analysis was performed on the GSE95233 and GSE65682 datasets using the limma package, with $| \mathrm { L o g } _ { 2 } \mathrm { F C } | > 1$ and false discovery rate (FDR) $< 0 . 0 5$ . Only genes exhibiting consistent upregulatation or downregulation trends across both datasets were considered robust DEGs. Based on the median expression of PCED1B in GSE65682, we categorized sepsis patients into “High PCED1B” and “Low PCED1B” subgroups. The survival package in R (version 4.2.3) was used to perform survival analysis among these subgroups.

# Cell–cell communication analysis

Cell–cell communication analysis was conducted on the scRNA-seq data using the CellChat package in R (version 4.2.3).[40] CellChat serves as a tool for quantitative inference and analysis of cell-to-cell communication networks derived from scRNA-seq data. Significance in the interaction between distinct cell subpopulations is attributed to ligand-receptor pairs identified by CellChat, with a $P$ value threshold set below 0.05.

# scRNA-seq metabolism analysis

To decipher the complex metabolic environment within sepsis, we used the scMetabolism package in R (version 4.2.3), merging scRNA-seq data with details on metabolic pathways.[41] This approach enabled the identification of evolving regulation of metabolism between PCED $1 \mathrm { B ^ { + } }$ naive $\mathrm { C D 4 ^ { + } }$ T cells and PCED1B− naive CD4 + Tcells.

# CLP model

The animal study protocols were reviewed and approved by the Animal Policy and Welfare Committee of Ruijin Hospital, affiliated with the Shanghai Jiao Tong University School of Medicine (No. RJ2025008). This study adheres to the ARRIVE (Animals in Research: Reporting In Vivo Experiments guidelines),[42] and used nine male C57BL/6 mice (specific pathogen free, 8 weeks old, $2 3 \mathrm { - } 2 8 \ \mathrm { g }$ ). The CLP model was developed to mimic the progression of sepsis. The mice were anesthetized with $1 \%$ pentobarbital sodium, and their abdominal cavities were surgically opened to expose the cecum. The cecum was then ligated using surgical sutures at half the distance from the bottom of the ileal valve.[43] Subsequently, a 22-gauge needle was used to puncture the remaining cecum, which was then returned to the abdominal cavity, and the abdomen was sutured closed. Resuscitation involved subcutaneously injecting $5 \mathrm { m L } / 1 0 0 \mathrm { g }$ of

prewarmed saline solution into all mice. The sham group underwent anesthesia and abdominal opening, but did not undergo CLP. The experiment was designed to consider three time points: 8 h, 24 h, and 7 days post-modeling. At each time point, three mice were randomly selected from each group for subsequent experiments.

# Isolation of mouse naive CD4+T cells

Spleens were isolated from 8-week-old male C57BL/6 mice. Cell suspensions were prepared by mechanically dissociating the spleens in phosphate-buffered saline (PBS) containing $2 \%$ fetal bovine serum (FBS). Naive $\mathrm { C D 4 ^ { + } }$ T cells with approximately $9 0 \%$ purity were then isolated from mice using the EasySep™ Mouse Naive $\mathrm { C D 4 ^ { + } }$ T Cell Isolation Kit (Stem Cell, Vancouver, Canada) instructions.

# Primary naive CD4+ T cell culture and lentiviral infection

Mouse naive $\mathrm { C D 4 ^ { + } }$ T cells were cultured in Roswell Park Memorial Institute (RPMI)-1640 medium supplemented with $1 0 \%$ FBS at $3 7 ^ { \circ } \mathrm { C }$ under $5 \%$ $\mathrm { C O } _ { 2 }$ . To determine the optimal stimulating dose of lipopolysaccharide (LPS), we treated $1 \times 1 0 ^ { 6 }$ naive $\mathrm { C D 4 ^ { + } }$ T cells with varying concentrations of LPS: $1 0 ~ \mathrm { n g / m L }$ , $2 ~ \mu \mathrm { g / m L }$ , and $5 ~ \mu \mathrm { g / m L }$ . The cells were cultured for $6 \mathrm { { h } }$ under conditions simulating an in vitro sepsis environment. For lentiviral infection of primary $\mathrm { C D 4 ^ { + } }$ T cells, naive $\mathrm { C D 4 ^ { + } }$ T cells were seeded in 12-well culture dishes in RPMI-1640 medium supplemented with $1 0 \%$ FBS. The constructed overexpression vectors for PCED1B (OE-PCED1B) and an overexpression negative control (OE-NC) lentiviral vector plasmids (Miaoling, Wuhan, China) were transfected into 293T cells. The viral supernatant was collected after $^ { 7 2 \mathrm { h } }$ and co-cultured with naive $\mathrm { C D 4 ^ { + } }$ T cells along with $0 . 1 \%$ polybrene for $^ { 2 \mathrm { ~ h ~ } }$ at $3 7 ^ { \circ } \mathrm { C }$ and $2 6 8 \times g$ . The culture continued for an additional 6 h before LPS was added, and the cells were collected 6 h post-LPS treatment for further experiments.

# Isolation of PBMCs

Two milliliters of fresh anticoagulated peripheral venous blood were collected into a $1 5 \mathrm { - m L }$ centrifuge tube. The blood was centrifuged at $5 0 0 \times g$ for 5 minutes. After plasma removal, the remaining blood was diluted with an equal volume of PBS and thoroughly mixed. An equal volume of human lymphocyte separation medium (Ficoll) was slowly added beneath the diluted blood, followed by centrifugation at $8 0 0 \times g$ for 20 minutes, with both acceleration and deceleration set to 1. Following centrifugation, the tube was divided into three layers, with the interface buffy coat layer containing peripheral blood mononuclear cells (PBMCs). The PBMCs layer was aspirated into a new $1 5 ~ \mathrm { m L }$ centrifuge tube, and $1 0 ~ \mathrm { m L }$ of Dulbecco’s phosphate-buffered saline (DPBS) was added and mixed. The tube was then centrifuged at $8 0 0 \times g$ for 5 minutes, and the supernatant was discarded. The PBMCs were resuspended in an appropriate volume of DPBS, and cell counting was performed. Peripheral blood samples were collected from three septic patients without septic shock and three HCs at Ruijin Hospital, Shanghai Jiao Tong University School

of Medicine. The study protocol was approved by the Research Ethics Committee of Ruijin Hospital, School of Medicine, Shanghai Jiao Tong University (No. 2021-213). Written informed consent was obtained from all subjects involved in the study.

# Isolation of human naive CD4+ T cells

The PBMCs were resuspended in a buffer containing PBS with $2 \%$ FBS and $1 \mathrm { m m o l / L }$ ethylenediaminetetraacetic acid (EDTA) at a concentration of $\mathrm { \bar { \it S } } \times 1 0 ^ { 7 }$ cells/mL. Naive $\mathrm { C D 4 ^ { + } }$ T cells, unmarked by magnetic beads and of high purity, were isolated from freshly prepared PBMCs using the EasySep Hu Naïve $\mathrm { C D 4 ^ { + } }$ T Cell Isolation Kit II (Stem Cell, Vancouver, Canada) according to the manufacturer’s instructions.

# Flow cytometry

Human PBMCs were resuspended in staining buffer and incubated with an fragment crystallizable (Fc) receptor blocking reagent for $1 0 ~ \mathrm { { m i n } }$ at room temperature in the dark. Subsequently, they were incubated with CD4 and CD45RA antibodies (BD Biosciences , San Jose, CA) for 15 min at room temperature. Following centrifugation and resuspension in staining buffer, the stained cells were analyzed using a CytoFLEX flow cytometer (Beckman Coulter, Brea, CA, USA) and FlowJo software (version 10; TreeStar, Ashland, OR, USA).

# Quantitative real-time PCR

Total RNA was extracted from PBMCs or naive $\mathrm { C D 4 ^ { + } }$ T cells isolated from human or mouse peripheral blood, as well as from the fresh blood of CLP and sham mice, using $\mathrm { T R I z o l ^ { \textregistered } }$ reagent (Invitrogen Corporation, Grand Island, NY, USA) according to the manufacturer’s protocol. Complementary DNA (cDNA) was synthesized from $1 ~ \mu \mathrm { g }$ of total RNA using a Vazyme reverse transcription kit (Nanjing, China). Quantitative real-time polymerase chain reaction (qRT-PCR) was performed using SYBR Green Master Mix (Thermo Fisher Scientific, Waltham, MA, USA). Relative gene expression levels were quantified using the $2 ^ { - \Delta \Delta \mathrm { C t } }$ method, with glyceraldehyde-3-phosphate dehydrogenase (GAPDH) serving as the internal control. Primer sequences are summarized in Supplementary Table 3, http://links.lww.com/CM9/C721.

# Western blotting

Proteins extracted from human naive $\mathrm { C D 4 ^ { + } }$ T cells were separated by sodium dodecyl sulfate-polyacrylamide gel electrophoresis (SDS–PAGE) and transferred to polyvinylidene fluoride membranes. Following blocking, membranes were incubated overnight with anti-PCED1B and anti-GAPDH primary antibodies. The expression level of GAPDH was used as an internal standard. The following day, membranes were incubated with horseradish peroxidase-conjugated secondary antibodies for one hour at room temperature and subsequently developed with enhanced electrochemiluminescence (ECL) reagent (Thermo Scientific, Vantaa, Finland). Protein bands were

quantified using ImageJ software (US National Institutes of Health, Bethesda, MD).

# Statistical analysis

All statistical analyses were performed using R or GraphPad Prism (version 9; La Jolla, CA, USA). Continuous variables were compared between groups using the Wilcoxon test, while Fisher’s exact test was employed for categorical variables. Spearman correlation was used to evaluate correlation coefficients, and Kaplan–Meier curves with the log-rank test were used to compare survival rates between high and low PCED1B groups. Data were visualized using the ggplot2 package in R (version 4.2.3). $P _ { \mathrm { \Phi } } < 0 . 0 5$ was considered statistically significant. The statistical significance of MR effect estimates was defined as an FDR of ${ < } 5 \%$ to adjust for multiple testing. We classified exposure-outcome associations with an IVW or WR $P$ value $< 0 . 0 5$ in MR into two groups. Strong causal evidence was considered when the FDR-corrected $P$ value $< 0 . 0 5$ and MR-BMA $P$ value $< 0 . 0 5$ . Meanwhile, suggestive evidence was considered when the FDR-corrected $P$ value $< 0 . 0 5$ , but the MR-BMA $P$ value ${ > } 0 . 0 5$ .

# Results

# Screening naive CD4+ T cells in scRNA-seq samples

To explore cellular diversity in sepsis, we downloaded published single-cell RNA-seq profiles from 26 septic samples and 6 HCs in the EGAS00001006283 dataset. Following initial quality control, we acquired single-cell transcriptomes from a total of 272,993 cells. To explore the cellular composition of samples, we applied PCA on variably expressed genes across all cells and identified seven major clusters according to canonical markers in the original literature: B cells/plasmablasts, mast cells/ eosinophils, monocytes/DCs, neutrophil progenitors, neutrophils, NK cells, and T cells [Figure 2A]. Notably, T cell abundance was significantly reduced in sepsis compared to normal controls [Figure 2B]. Given that T cells are crucial in the immune response during sepsis, we classified four clusters of T-cell subpopulations: naive $\mathrm { C D 4 ^ { + } }$ T cells, memory $\mathrm { C D 4 ^ { + } }$ T cells, naive $\mathrm { C D 8 ^ { + } }$ T cells, and $\mathrm { C D 8 ^ { + } }$ T cells [Figure 2C]. As shown in Figure 2D, the fraction of naive $\mathrm { C D 4 ^ { + } }$ T cells was significantly lower in sepsis compared with HCs (Fisher’s exact test, $P < 0 . 0 5$ ). Furthermore, cell–cell communication analysis suggested that naive $\mathrm { C D 4 ^ { + } }$ T cells may interact with neutrophils through the ANXA1-FPR2 axis [Supplementary Figure 1, http://links.lww.com/CM9/C721]. These findings indicate that the depletion of naive $\mathrm { C D 4 ^ { + } }$ T cells may contribute to the immunosuppressive properties of sepsis.

# Identification of hub genes associated with naive CD4+ T cell

Next, DEG analysis was performed to functionally explore the potential role of $\mathrm { \bar { C } D 4 ^ { + } }$ T cells in sepsis, using scRNA-seq (EGAS00001006283) and bulk RNA-seq datasets (GSE95233, GSE65682). A total of 294 DEGs among the four T cell clusters [Figure 2E] and 1804 DEGs among the seven original clusters [Figure 2F] were

![](images/e6e2f9d13648c617b5d5f12148292e673932c6875e8c25ec0a6c104166cfbdfb.jpg)  
A   
UMAP_1

![](images/ff0929da58a59120bed6993e4726298c59b493754723a5ae5d8f124c8f429924.jpg)

![](images/42d0a846453b6f2b80f20ec735701012a5f38cd18c2df1d4fa064b7cb8bd2cef.jpg)  
B

![](images/4150ef0cde675939a2591c62a4d11f504ed05476301309b2cf3d59b53a5a14cc.jpg)  
  
UMAP_1

![](images/a936caad60e1d3b189a7464fe5ef3347b9181078aaf55a863cfe4c5ca2b8f30b.jpg)  
UMAP_1

![](images/b0cd353cebe367e0260095c5e5a36e2d2c4f905c7ad48be5fc66bd0329309c73.jpg)  
D

![](images/239ea6dfd3ded486aa03c56bf7220fa49362e825eeac59121cbfbf6d0f028cf7.jpg)  
E

![](images/d731fe934399eaa6505b067ee3d2cae6bd89e7920a3f8ab7cfbebecae091ecff.jpg)  
G

![](images/7e909a9edb50a7b5e61ed2db518c098eff7ae834f7cd0e1075918d3b642a5565.jpg)  
H

![](images/16945bfb80ca4b9c419ed7a201b5bb36b1e5c21885c8012deff28f4ae944e073.jpg)

![](images/310d84b0b7a1bc1439a803b41e151a1d08dbdbfd706e0203b80a2bf30d2a0e99.jpg)

![](images/05ce82587ff5eb95a25f42ed86011708005e0f9e54cce042a7ec1e5372dd426a.jpg)  
  
Figure 2: Identification of naive CD4+ T cell-specific genes.(A) UMAP plot displaying the integrated cell map in patients with sepsis and HCs, consisting of seven annotated cell types; (B) Cell fractions of the seven annotated cell types in septic patients and HCs; (C) UMAP plot displaying the integrated cell map in septic patients and HCs, of four annotated T cell subtypes. (D) Cell fraction of annotated four T-cell subtypes in patients with sepsis and HCs; Volcano plot showing DEGs among T-cell subtypes (E) and all annotated cell subtypes (F). (G) Venn plot showing the intersection between DEGs generated by the two methods. Volcano plot revealing DEGs between septic patients and HCs in GSE65682 (H) and GSE95233 (I). (J) Venn plot showing the intersection between DEGs generated from bulk RNA-seq and scRNA-seq datasets. DEGs: Differentially expressed genes; FC: Fold change; HC: Healthy control; Nosig: Not significant; scRNA-seq: Single cell RNA sequencing; UMAP: Uniform Manifold Approximation and Projection.

identified. Following the intersection, we identified 265 robust DEGs in the scRNA-seq dataset [Figure 2G]. Meanwhile, DEG analysis was conducted between septic patients and HCs in two bulk RNA-seq datasets, resulting in a merged total of 754 DEGs [Figure 2H and I]. Ultimately, 33 hub genes were identified by intersecting the DEGs derived from scRNA-seq and bulk RNA-seq data; these genes were not only associated with naive $\mathrm { C D 4 ^ { + } }$ T cells but also correlated with the incidence and progression of sepsis [Figure 2J]. Pathway enrichment analysis revealed that these hub genes were predominantly involved in the positive regulation of the T-cell receptor signaling pathway, T-cell differentiation, and regulation of the T-cell receptor signaling pathway [Supplementary Figure 2, http://links.lww.com/CM9/C721].

# Selection of IVs for MR

Based on naive $\mathrm { C D 4 ^ { + } }$ T cells and their associated hub genes, MR analysis was then conducted to explore the causal relationship between these elements and sepsis. We conducted a series of quality control procedures to obtain IVs. A total of 50 and $4 0 \ \mathrm { S N P s }$ were selected to proxy proportion of naive $\mathrm { C D 4 ^ { + } }$ T cell in $\mathrm { C D 4 ^ { + } }$ T cell and proportion of naive $\mathrm { C D 4 ^ { + } }$ T cell in T cell, respectively [Supplementary Table 4, http://links.lww.com/CM9/ C721]. The number of SNPs for each naive $\mathrm { C D 4 ^ { + } }$ T cell hub gene ranged from 1 to 47. The $F$ statistics of all IVs were greater than 10, indicating the absence of potentially weak instrument bias [Supplementary Table 5, http:// links.lww.com/CM9/C721].

# Causality of naive CD4+ T cells with sepsis outcomes

Among the tested naive $\mathrm { C D 4 ^ { + } }$ T cell phenotypes, IVW-MR results suggested a negative association between naive $\mathrm { C D 4 ^ { + } }$ T cell $\% { \mathrm { C D 4 } } ^ { + }$ T cell and both sepsis susceptibility (odds ratio $[ \mathrm { O R } ] = 0 . 9 0$ , $9 5 \%$ confidence

interval [CI], 0.83–0.97, $P = 0 . 0 0 7$ ) and sepsis-related death $( \mathrm { O R } = 0 . 7 5 $ , $9 5 \%$ CI, 0.64–0.88, $P _ { \mathrm { \ell } } < 0 . 0 0 1$ ). In addition, naive $\mathrm { C D 4 ^ { + } }$ T cell $\% \mathrm { T }$ cell was also associated with sepsis-related mortality $\left( \mathrm { O R } = 0 . 8 5 \right.$ , $9 5 \%$ CI, 0.72– 0.99, $P = 0 . 0 3 5$ ) [Figure 3A]. Results from MR-Egger

A   

<table><tr><td colspan="3">Exposure</td><td>Outcome</td><td>Method</td><td>SNPs</td><td>OR(95%CI)</td><td>P</td><td>OR(95%CI)</td></tr><tr><td>Naive CD4+</td><td>T cell %CD4+</td><td>T cell</td><td>Sepsis susceptibility</td><td>IVW</td><td>50</td><td>0.90(0.83,0.97)</td><td>0.007</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %CD4+</td><td>T cell</td><td>Sepsis susceptibility</td><td>MR Egger</td><td>50</td><td>0.95(0.83,1.08)</td><td>0.429</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %CD4+</td><td>T cell</td><td>Sepsis susceptibility</td><td>WM</td><td>50</td><td>0.85(0.75,0.96)</td><td>0.007</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %CD4+</td><td>T cell</td><td>Sepsis-related death</td><td>IVW</td><td>50</td><td>0.75(0.64,0.88)</td><td>0.001</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %CD4+</td><td>T cell</td><td>Sepsis-related death</td><td>MR Egger</td><td>50</td><td>0.76(0.58,1.00)</td><td>0.053</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %CD4+</td><td>T cell</td><td>Sepsis-related death</td><td>WM</td><td>50</td><td>0.80(0.62,1.04)</td><td>0.099</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %T cell</td><td></td><td>Sepsis-related death</td><td>IVW</td><td>40</td><td>0.85(0.72,0.99)</td><td>0.035</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %T cell</td><td></td><td>Sepsis-related death</td><td>MR Egger</td><td>40</td><td>0.86(0.68,1.09)</td><td>0.213</td><td></td></tr><tr><td>Naive CD4+</td><td>T cell %T cell</td><td></td><td>Sepsis-related death</td><td>WM</td><td>40</td><td>0.83(0.65,1.06)</td><td>0.132</td><td></td></tr><tr><td></td><td></td><td></td><td></td><td></td><td></td><td>0.40</td><td>0.60</td><td>0.80</td></tr></table>

B   

<table><tr><td>Exposure</td><td>Outcome</td><td>Method</td><td>SNPs</td><td>OR(95%CI)</td><td>P</td><td>OR(95%CI)</td></tr><tr><td>FHIT</td><td>Sepsis susceptibility</td><td>IVW</td><td>26</td><td>1.22(1.04,1.44)</td><td>0.017</td><td></td></tr><tr><td>FHIT</td><td>Sepsis susceptibility</td><td>MR Egger</td><td>26</td><td>1.42(1.09,1.85)</td><td>0.016</td><td></td></tr><tr><td>FHIT</td><td>Sepsis susceptibility</td><td>WM</td><td>26</td><td>1.44(1.15,1.80)</td><td>0.002</td><td></td></tr><tr><td>TXK</td><td>Sepsis susceptibility</td><td>IVW</td><td>18</td><td>1.22(1.02,1.46)</td><td>0.033</td><td></td></tr><tr><td>TXK</td><td>Sepsis susceptibility</td><td>MR Egger</td><td>18</td><td>0.96(0.70,1.31)</td><td>0.790</td><td></td></tr><tr><td>TXK</td><td>Sepsis susceptibility</td><td>WM</td><td>18</td><td>1.09(0.86,1.40)</td><td>0.467</td><td></td></tr><tr><td>PCED1B</td><td>Sepsis susceptibility</td><td>IVW</td><td>40</td><td>0.84(0.74,0.94)</td><td>0.003</td><td></td></tr><tr><td>PCED1B</td><td>Sepsis susceptibility</td><td>MR Egger</td><td>40</td><td>0.75(0.59,0.97)</td><td>0.031</td><td></td></tr><tr><td>PCED1B</td><td>Sepsis susceptibility</td><td>WM</td><td>40</td><td>0.85(0.71,1.01)</td><td>0.070</td><td></td></tr><tr><td>TIAM1</td><td>Sepsis susceptibility</td><td>IVW</td><td>21</td><td>1.18(1.02,1.37)</td><td>0.025</td><td></td></tr><tr><td>TIAM1</td><td>Sepsis susceptibility</td><td>MR Egger</td><td>21</td><td>1.11(0.87,1.41)</td><td>0.429</td><td></td></tr><tr><td>TIaM1</td><td>Sepsis susceptibility</td><td>WM</td><td>21</td><td>1.21(0.98,1.48)</td><td>0.074</td><td></td></tr><tr><td>EPHX2</td><td>Sepsis susceptibility</td><td>IVW</td><td>44</td><td>1.15(1.03,1.28)</td><td>0.010</td><td></td></tr><tr><td>EPHX2</td><td>Sepsis susceptibility</td><td>MR Egger</td><td>44</td><td>1.10(0.92,1.31)</td><td>0.030</td><td></td></tr><tr><td>EPHX2</td><td>Sepsis susceptibility</td><td>WM</td><td>44</td><td>1.16(0.98,1.37)</td><td>0.093</td><td></td></tr><tr><td>PCED1B</td><td>Sepsis-related death</td><td>IVW</td><td>40</td><td>0.64(0.51,0.81)</td><td>0.001</td><td></td></tr><tr><td>PCED1B</td><td>Sepsis-related death</td><td>MR Egger</td><td>40</td><td>0.60(0.36,0.98)</td><td>0.047</td><td></td></tr><tr><td>PCED1B</td><td>Sepsis-related death</td><td>WM</td><td>40</td><td>0.67(0.46,0.97)</td><td>0.036</td><td></td></tr><tr><td>EPHX2</td><td>Sepsis-related death</td><td>IVW</td><td>44</td><td>1.34(1.08,1.65)</td><td>0.007</td><td></td></tr><tr><td>EPHX2</td><td>Sepsis-related death</td><td>MR Egger</td><td>44</td><td>1.28(0.90,1.83)</td><td>0.180</td><td></td></tr><tr><td>EPHX2</td><td>Sepsis-related death</td><td>WM</td><td>44</td><td>1.39(1.00,1.94)</td><td>0.052</td><td></td></tr><tr><td>EIF3L</td><td>Sepsis-related death</td><td>IVW</td><td>2</td><td>0.14(0.02,0.82)</td><td>0.029</td><td></td></tr><tr><td>TCF7</td><td>Sepsis-related death</td><td>Wald ratio</td><td>1</td><td>0.040 (0.003,0.390)</td><td>0.006</td><td></td></tr><tr><td>TRABD2A</td><td>Sepsis-related death</td><td>IVW</td><td>13</td><td>1.54(1.10,2.16)</td><td>0.013</td><td></td></tr><tr><td>TRABD2A</td><td>Sepsis-related death</td><td>MR Egger</td><td>13</td><td>0.89(0.49,1.62)</td><td>0.718</td><td></td></tr><tr><td>TRABD2A</td><td>Sepsis-related death</td><td>WM</td><td>13</td><td>1.25(0.82,1.92)</td><td>0.297</td><td></td></tr></table>

![](images/b2d9e914a066bc931e3740c525dcd129868a042809b9d699cf9ca57e2d9d68bd.jpg)  
C

![](images/54b341e3effa37c7df42a800245aa1b4fed73fcff409c4b798f24162db6635ec.jpg)  
D   
Figure 3: Investigating causal relationships between naive $\complement 4 ^ { + } \intercal$ cells, their associated hub genes, and sepsis outcomes. (A) MR analysis on the causal effect of naive $\complement \mathsf { D } 4 ^ { + } \intercal$ cells on sepsis outcomes; (B) MR analysis on the causal effect of hub genes of naive $\complement \mathsf { D } 4 ^ { + }$ T cells on sepsis outcomes; (C and D) PCED1B mediated the causal effect of naive $\complement \mathsf { D } 4 ^ { + }$ T cells on sepsis outcomes. OR and $\beta$ both represent effect values. CI: Confidence interval; EIF3L: Eukaryotic Translation initiation factor 3 subunit L; EPHX2: Epoxide hydrolase 2; FHIT: Fragile histidine triad diadenosine triphosphatase; IVW: Inverse-variance weighted; MR: Mendelian randomization; OR: Odds ratio; PCED1B: PC-esterase domain containing 1B; SNP: Single nucleotide polymorphisms; TCF7: Transcription factor 7; TIAM1: TIAM Rac1 associated GEF 1; TRABD2A: TraB domain containing 2A; TXK: TXK tyrosine kinase; WM: Weighted mode.

regression and the weighted median method aligned with those from IVW. Furthermore, neither the MR-Egger regression test nor the MR-PRESSO test indicated evidence of horizontal pleiotropy (all $P$ values ${ > } 0 . 0 5 1$ ). The corrected $P$ values for the FDR were all below 0.05 [Supplementary Table 6, http://links.lww.com/CM9/C721]. Furthermore, MR-BMA results indicated that naive $\mathrm { C D 4 ^ { + } }$ T cell $\% { \mathrm { C D 4 } } ^ { + }$ T cell was not correlated with the risk of sepsis-related mortality. Nonetheless, after accounting for outliers, we repeated the analysis and found that naive $\mathrm { C D 4 ^ { + } }$ T cell $\% \mathrm { C D 4 ^ { + } }$ T cell played a dominant role in the risk of sepsis-related mortality [Supplementary Table 7, http://links.lww.com/CM9/C721]. Therefore, a strong causal relationship exists between the naive $\mathrm { C D 4 ^ { + } }$ T cell $\% \mathrm { C D 4 ^ { + } }$ T cell and both the incidence and 28-day mortality of sepsis. In addition, colocalization analyses indicated that the effects of naive $\mathrm { C D 4 ^ { + } }$ T cell $\% { \mathrm { C D 4 } } ^ { + }$ T cell on sepsis-related death were not likely influenced by confounding from variants in LD [Supplementary Table 8, http://links.lww.com/CM9/C721].

# Causality of naive CD4+ T cell hub genes with sepsis outcomes

Regarding sepsis susceptibility, the IVW method initially identified five hub genes significantly associated with sepsis susceptibility. Three distinct MR analysis methods revealed inconsistent effects solely for the TXK gene. Thus, four genes met the criteria as eligible hub genes implicated in the occurrence of sepsis. Three hub genes were significantly positively associated with the risk of sepsis, including EPHX2 $( \mathrm { O R } = 1 . 1 5 $ , $9 5 \%$ CI, 1.03–1.28, $P =$ 0.010), FHIT (OR = 1.22, 95% CI, 1.04–1.44, $P = 0 . 0 1 7$ ), and TIAM1 $( \mathrm { O R } = 1 . 1 8 $ , $9 5 \%$ CI, 1.02–1.37, $P = 0 . 0 2 6 )$ ). In contrast, one hub gene (PCED1B) was significantly negatively associated with the risk of sepsis [Figure 3B].

For sepsis-related mortality, IVW or Wald ratio initially identified five hub genes significantly associated with sepsis-related mortality. Similarly, three MR analysis methods found inconsistent directions of effect solely for TRABD2A. Consequently, four genes were categorized as eligible hub genes involved in the pathogenesis of sepsis. Notably, while EPHX2 showed a risk effect $\mathrm { { ' O R } } = \bar { 1 } . 3 4$ , $9 5 \%$ CI, 1.08–1.65, $P = 0 . 0 0 7$ ), the other three genes demonstrated

protective associations: PCED1B $\mathrm { ( O R = 0 . 6 4 }$ , $9 5 \%$ CI, 0.51–0.81, $\textit { P } \ < 0 . 0 0 1$ ), EIF3L $\mathrm { \Delta O R } = 0 . 1 4$ , $9 5 \%$ CI, 0.02–0.82, $P = 0 . 0 2 9$ ), and TCF7 $\mathrm { { . O R = 0 . 0 4 } }$ , $9 5 \%$ CI, 0.003–0.39, $P = 0 . 0 0 6$ ) [Figure 3B]. Consequently, four genes were identified as key hub genes significantly involved in the pathogenesis of sepsis. Various sensitivity analyses, including MR-Egger regression and MR-PRESSO, corroborated the robustness of the above findings [Supplementary Tables 9 and 10, http://links.lww.com/CM9/C721]. Following FDR correction, the correlation between PCED1B and sepsis-related mortality was the only association that retained $P$ values below 0.05 [Supplementary Table 9, http:// links.lww.com/CM9/C721]. MR-BMA results showed that the four hub genes were not associated with the risk of sepsis. The results remained unchanged after removing the outliers (rs3774959) [Supplementary Table 11, http://links. lww.com/CM9/C721]. Nevertheless, MR-BMA results highlighted PCED1B as a dominant factor influencing the risk of sepsis-related mortality after removal of the outlier (rs244950) [Table 1]. Therefore, a strong causal association exists between PCED1B and 28-day mortality among sepsis patients. However, there was minimal evidence that PCED1B shared the same variants as sepsis-associated mortality in colocalization analyses (PP For $H 4 = 1 0 . 6 \%$ ) [Supplementary Table 8 and Supplementary Figure 3, http://links.lww.com/CM9/C721].

# Follow-up analysis

In the aforementioned MR results, a correlation was observed between elevated levels of naive $\mathrm { C D 4 ^ { + } }$ T cell $\% { \mathrm { C D 4 } } ^ { + }$ T cell and a decreased risk of sepsis and sepsis-related mortality. Furthermore, increased PCED1B expression was associated with a decreased risk of sepsis-related mortality. Consequently, we investigated the relationship between naive $\mathrm { C D 4 ^ { + } }$ T cell $\% { \mathrm { C D 4 } } ^ { + }$ T cell and PCED1B, as well as the relationship between PCED1B and infections and IBD. We identified that naive $\mathrm { C D 4 ^ { + } }$ T cell $\% \mathrm { C D 4 ^ { + } T }$ cell was positively associated with PCED1B expression $\mathrm { { ' O R } = 1 . 1 0 }$ , $9 5 \%$ CI, 1.02–1.19, $P = 0 . 0 1 9$ ), which was subsequently associated with an increased risk of sepsis-related mortality, with a mediated proportion of $1 4 . 9 \hat { 2 } \%$ [Figure 3C and D]. In addition, we found a positive association between PCED1B and IBD $( \mathrm { O R } = 1 . 1 6 7 $ , $9 5 \%$ CI, 1.086–1.254, $P { < } 0 . 0 0 1$ ), UC $\mathrm { \langle O R } = 1 . 0 0 0 , 9 5 \% \mathrm { C l }$ I,

<table><tr><td colspan="8">Table 1: Ranking of naive CD4+ T cell hub genes for sepsis-related death using MR-BMA.</td></tr><tr><td>Risk factor or model</td><td>MIP</td><td>Rank by MIP</td><td>MACE</td><td>PP</td><td>Rank by PP</td><td>Causal estimates</td><td>Pvalues</td></tr><tr><td colspan="8">Model averaging using 32 SNPs</td></tr><tr><td>EIF3L</td><td>0.703</td><td>1</td><td>-0.426</td><td>0.102</td><td>1</td><td>-0.634</td><td>0.043</td></tr><tr><td>PCED1B</td><td>0.525</td><td>2</td><td>-0.161</td><td>0.050</td><td>2</td><td>-0.375</td><td>0.339</td></tr><tr><td>TCF7</td><td>0.523</td><td>3</td><td>-0.049</td><td>0.047</td><td>3</td><td>-0.143</td><td>0.903</td></tr><tr><td>EPHX2</td><td>0.455</td><td>4</td><td>-0.001</td><td>0.036</td><td>4</td><td>-0.124</td><td>0.996</td></tr><tr><td colspan="8">Model averaging using 31 SNPs [excluding outliers (rs244950)]</td></tr><tr><td>PCED1B</td><td>0.740</td><td>1</td><td>-0.267</td><td>0.104</td><td>1</td><td>-0.376</td><td>0.024</td></tr><tr><td>TCF7</td><td>0.524</td><td>2</td><td>-0.041</td><td>0.039</td><td>2</td><td>-0.120</td><td>0.880</td></tr><tr><td>EIF3L</td><td>0.508</td><td>3</td><td>-0.037</td><td>0.038</td><td>3</td><td>-0.154</td><td>0.972</td></tr><tr><td>EPHX2</td><td>0.475</td><td>4</td><td>-0.044</td><td>0.035</td><td>4</td><td>-0.175</td><td>0.793</td></tr></table>

MIP: Marginal inclusion probability; MACE: Model-average causal effect; MR-BMA: MR based on Bayesian model averaging; PP: Posterior probability; SNPs: Single nucleotide polymorphisms.

1.000–1.001, $P = 0 . 0 1 2$ ), and a negative association with viral infections $( \mathrm { O R } = 0 . 9 9 9 $ , $9 \%$ CI, 0.999–1.000, $P = 0 . 0 1 4$ ) [Supplementary Figures 4 and 5, http://links. lww.com/CM9/C721]. A series of sensitivity analyses confirmed the robustness of these results [Supplementary Tables 12 and 13, http://links.lww.com/CM9/C721].

# Validation of PCED1B in scRNA-seq and bulk RNA-seq dataset

To validate whether PCED1B exhibited cell type-specific enrichment in septic patients, we further performed single-cell type expression analysis using scRNA-seq data from EGAS00001006283 and GSE167363. The results confirmed that PCED1B was enriched in naive $\mathrm { C D 4 ^ { + } }$ T cells [Figure 4A; Supplementary Figure 6 and 7, http:// links.lww.com/CM9/C721]. Based on bulk RNA-seq data, we also found that PCED1B was downregulated in the septic samples compared to HCs [Figure 4B] and served as a protective factor in sepsis [Figure 4C], consistent with the results from MR analysis.

# Mechanism exploration between PCED1B and naive CD4+ T cell

Considering all aforementioned results, we hypothesized that there exists an interplay of PCED1B and naive $\mathrm { C D 4 ^ { + } }$ T cells in sepsis. Cell–cell communication analysis was performed for PCED1B− naive $\mathrm { C D 4 ^ { + } }$ T cells and PCED1B+ naive $\mathrm { C D 4 ^ { + } }$ T cells. As indicated in Figure 4D and E, PCED $1 \mathrm { B } ^ { + }$ naive $\mathrm { C D 4 ^ { + } }$ T cells exhibited strong interaction with monocytes/DCs through the macrophage migration inhibitory factor (MIF)– $\mathrm { C D } 7 4 ^ { + } \mathrm { C D } 4 4$ ) axis, as well as with B cells/plasmablasts through the MIF–(CD74+ CXCR4) axis, whereas PCED1B– naive $\mathrm { C D 4 ^ { + } }$ T cells interacted strongly with memory CD T cells via the interleukin (IL)-16-CD4 axis. Moreover, metabolic enrichment analysis revealed that PCED1B+ naive $\mathrm { C D 4 ^ { + } }$ T cells were mainly enriched in purine metabolism, propanoate metabolism, N-glycan biosynthesis, glycerophospholipid metabolism, glycerolipid metabolism, and glutathione metabolism pathways. In contrast, PCED1B– naive $\mathrm { C D 4 ^ { + } }$ T cells predominantly enriched

![](images/062015584228d3fd6dea41f8f0d6b00c9def7a0bbb124a0eea082951ec7113c4.jpg)

![](images/b1cea0a5afb5e3b447eaceb22d9fe9320c8edb1218d7cf1c0e1e0c62d87e3f8d.jpg)

![](images/7ffe24e213c75feefcdf36faa59edfe74dd9f042710fe66c21eb758b85056890.jpg)

![](images/4796f205df3c91a391ed733e26e3c1d5cf2507c40497331818447afffe9d7612.jpg)

![](images/5619912fb86a0582b02ed694e360a424f65a1dab317e53530dccd0a3341ff78b.jpg)

![](images/48e0c5296aacd4dc97fae74bb95b3d9dd1d47c5f8d81d773d2d116f5c4ea6707.jpg)

![](images/343d470c4ea5d26ab35297083875d99ef3b7c9575121e3c4fa926c4c40fb18c9.jpg)

![](images/49bcebd867048ed26e610c93839d279b50fe3abb95821dc6687e8a72ccefa27e.jpg)

![](images/e44422c27a4539cce871faab62dbf2d2be8a8fe6d3e4811b51719c2ab8b4a736.jpg)

![](images/abde757a89809640f4cdf2e3f877f9db8111bb16e30754331416a7458d9649bc.jpg)  
Figure 4: Functional analysis of PCED1B and naive $\mathtt { C D 4 ^ { + } }$ T cells. (A) Expression of PCED1B in EGAS00001006283 and GSE167363 datasets; (B) Expression of PCED1B in GSE95233 and GSE65682 datasets; (C) Kaplan–Meier curve indicating a positive association between PCED1B expression and survival time in GSE65682. Network plot (D) and dot plot (E) depict the communication between PCED1B-CD4 naive T cells and PCED $1 8 ^ { + } \complement \mathsf { D 4 }$ naive T cells. (F) Metabolic enrichment analysis between PCED1B–CD4 naive T cells and PCED1B+CD4 naive T cells; (G) Volcano plot revealing DEGs between PCED1B–CD4 naive T cells and PCED $1 8 ^ { + } \complement \mathsf { D } 4$ naive T cells; (H and I) Enrichment analysis of DEGs between PCED1B–CD4 naive T cells and PCED1B+CD4 naive T cells. $^ { \ast } P { < } 0 . 0 0 1$ . DEGs: Differentially expressed genes; PCED1B: PC-esterase domain containing 1B.

pathways related to amino sugar and nucleotide sugar metabolism, cysteine and methionine metabolism, fatty acid degradation, fatty acid elongation, lysine degradation, and the valine, leucine, and isoleucine degradation pathway [Figure 4F]. To determine the relationship between PCED1B+ naive $\mathrm { C D 4 ^ { + } }$ T cells and PCED1B– naive $\mathrm { C D 4 ^ { + } }$ T cells, we conducted differential gene enrichment analysis [Figure 4G], revealing a total of 333 DEGs, with the main enriched pathways involving cellular response to cytokine stimulus, cytokine signaling in the immune system, and regulation of leukocyte cell-cell adhesion [Figure 4H and I].

# Clinical samples and experimental validation

PBMCs and naive $\mathrm { C D 4 ^ { + } }$ T cells were isolated from the peripheral blood of sepsis patients and healthy volunteers. Compared with healthy volunteers, sepsis patients exhibited a significantly lower number of naive $\bar { \mathrm { C D 4 ^ { + } } }$ T cells and reduced PCED1B gene expression in PBMCs [Figure 5A and B], whereas $\check { P } C E D 1 \tilde { B }$ gene and protein expression were higher in naive $\mathrm { C D 4 ^ { + } }$ T cells [Figure 5C and D]. To further investigate the underlying mechanisms, we conducted in vitro and in vivo experiments in mice. Blood

samples were collected from the eyeballs of mice at $^ { \textrm { \scriptsize 8 h } }$ , $2 4 \textup { h }$ , and 7 days post-sepsis induction, representing the early, severe, and recovery phases of sepsis. We observed a dynamic expression pattern of the PCED1B gene in the CLP group compared with the sham group. PCED1B expression initially increased, followed by a decrease, and then an increase again as the CLP mice transitioned from the emergence to the worsening and finally the recovery phases of sepsis symptoms [Figure 5E].

Subsequently, we performed qRT-PCR for PCED1B on naive $\mathrm { C D 4 ^ { + } }$ T cells extracted from the spleens of mice in the CLP $2 4 \mathrm { ~ h ~ }$ and sham $2 4 \mathrm { ~ h ~ }$ groups; we found that PCED1B expression in naive $\mathrm { C D 4 ^ { + } }$ T cells increased in the CLP group [Figure 5F]. Then, we isolated naive $\mathrm { C D 4 ^ { + } }$ T cells from the spleens of healthy mice and stimulated them in vitro with varying concentrations of LPS for $^ { 6 \mathrm { ~ h ~ } }$ . We assessed the expressions of IL-6 and IL-10, observing that the inflammatory response peaked at an LPS concentration of $5 ~ { \mu \mathrm { g / m L } }$ [Figure 5G and H].

Finally, cells were infected with lentiviruses carrying either OE-NC or OE-PCED1B. Following infection, a $5 ~ \mu \mathrm { g / m L }$

![](images/870596654566dad091cc6279c6f5246908e6e02d56b7ba1025a4a9aeb15df6b6.jpg)  
A

![](images/24ce02d815b49145f1d65a36f3d2a498d51f3a43ce7d24a49b94087272175ec0.jpg)  
B

![](images/fda730a5251c4ca79fe2a6868cc9ddf47cf351f58d8ea96384ad377e392a9930.jpg)  
C

![](images/b15aef5c76d62e2cbadc5c174c9ad2243524cd861c3984af704822a6a2668d4a.jpg)  
D

![](images/091dad037cff3c0d30002330ca20cbe46f0118785d9d28f346f4a37b3e394c09.jpg)

![](images/1c846e356f5c05eff5db6b84ef978535e48580eb499462e5b8568974573cb635.jpg)  
E

![](images/018058b6edc55f7c07cb7d95f02a3d7215f63f71088b4ad687818f3f62730292.jpg)  
F

![](images/a5d6e656d9f85ec5bc61b3f054fdbdf49d1f6775c24bbecb39b0daaf6bbd6075.jpg)  
G

![](images/88f7abb1cb3f730134dcaf626cf2d838fee61e20154f9c63ebc41ffa559d91f3.jpg)  
H

![](images/e90e29a849604a7efb1aec9ff5cd88fd605cbe62b8413209ccbcafd10f9118db.jpg)  
T

![](images/7e5657b62d41102dce0400df5e8ebeb4c9b524c7348b7c45da9112d25aecac78.jpg)

![](images/b50bfc416bdd37871e5d7e7a7ce3e1da7fd92fc9894019ae17158326c65d4ae7.jpg)  
K   
Figure 5: PCED1B in sepsis patients and mice. (A) Flow cytometry analysis showing the percentage of naive $\mathtt { C D 4 ^ { + } }$ T cells; (B) PCED1B gene table in human PBMC; (C) PCED1B gene expression and (D) protein expression in naive $\complement \mathsf { D } 4 ^ { + } \daleth$ cells from human PBMC; (E) PCED1B gene expression in peripheral blood at different time points in CLP mice; (F) PCED1B gene expression in CLP mouse spleen naive $\complement \mathsf { D 4 ^ { + } } \intercal$ cells; (G and H) Expression of inflammatory genes in naive $\complement \mathsf { D } 4 ^ { + } \intercal$ cells from mouse spleens following in vitro stimulation with different LPS doses; (I, J, and K) Enrichment analysis of DEGs between PCED1B– $\mathsf { C D 4 ^ { + } }$ naive T cells and PCED ${ \tt B } ^ { + } { \tt C } { \tt D } 4 ^ { + }$ naive T cells; (J) Expression of PCED1B and inflammatory genes following OE-PCED1B, with and without LPS stimulation. NS indicates not statistically significant; $^ { * } P < 0 . 0 5$ ; $^ { \dag } P _ { < 0 . 0 1 }$ ; $^ { \ddagger } P < 0 . 0 0 1$ . CLP: Cecal ligation and puncture; IL: Interleukin; LPS: Lipopolysaccharide; PBMC: Peripheral blood mononuclear cells; PCED1B: PC-esterase domain containing 1B.

concentration of LPS was added to sustain the stimulation, and genetic analyses were conducted to assess the expression of PCED1B, IL-6, and IL-10. The OE-PCED1B group exhibited a significant increase in PCED1B, IL-6, and IL-10, with the increase in IL-10 being more pronounced than that of IL-6. However, the addition of LPS to the OE-PCED1B group resulted in a decrease in PCED1B expression, an increase in IL-10 expression, and a decrease in IL-6 expression compared with the OE-PCED1B group without LPS stimulation [Figure 5I–K].

# Discussion

Sepsis occurs when an infection overwhelms the ability of local tissues to contain it, leading to dysregulation of numerous physiological responses that culminate in organ dysfunction and increased mortality. Animal experiments have shown a substantial decline in total lymphocyte counts within the thymus, spleen, and blood in the CLP-induced sepsis group, alongside a significant reduction in the quantity of naive and central memory $\mathrm { C D 4 ^ { + } }$ T cells within the spleen, compared to the sham operation group.[44] Clinical studies have indicated significant differences in circulating immune cell types between patients with high- and low-risk sepsis, with risk scores significantly negatively correlated with naive $\mathrm { C D 4 ^ { + } }$ T cells.[45]

Consistent with previous literature, the present MR study demonstrated a negative association between the proportion of naive $\mathrm { C D 4 ^ { + } }$ T cell $\% { \mathrm { C D 4 } } ^ { + }$ T cell and both sepsis susceptibility and mortality. Dysregulation of immune responses is a crucial reason for the high mortality associated with sepsis, particularly in individuals with underlying diseases.[44] Traditionally, sepsis-induced organ dysfunction and mortality have been attributed to a complex interaction between initial inflammatory responses and subsequent anti-inflammatory reactions.[7] However, a persistent, coexisting inflammatory and anti-inflammatory state driven by dysfunctional innate immunity and suppressed adaptive immunity, as revealed by genomic analyses of tissue samples from septic patients and severely injured trauma patients, contributes to ongoing organ damage and death in sepsis.[7] One of the most detrimental T-cell abnormalities associated with sepsis is apoptosis, which leads to a significant decline in $\mathrm { \Delta C D 4 ^ { + } }$ T-cell populations.[46,47] T-lymphocytes play a fundamental role in immune responses, with $\mathrm { C D 4 ^ { + } }$ T cells being pivotal in facilitating cellular immunity and supporting humoral immunity.[48]

Naive $\mathrm { C D 4 ^ { + } }$ T cells differentiate into effector T cells, including $\mathrm { C D 4 ^ { + } }$ T cells, following exposure to antigenic stimuli, thereby initiating an immune response. Cell-communication analysis of naive $\mathrm { C D 4 ^ { + } }$ T cell subpopulation indicates that these cells interact with neutrophils through the Annexin A1 (ANXA1)/Formyl Peptide Receptor 2 (FPR2) axis. AnxA1 primarily acts through FPR2, promoting the resolution of inflammation.[49] Neutrophils are the most prevalent and indispensable cell type in innate immunity, crucial for the containment and elimination of microorganisms, and a prerequisite for long-term survival in sepsis.[50] These findings further suggest that naive $\mathrm { C D 4 ^ { + } }$ T cells play a significant role in sepsis development.

In addition, our naive $\mathrm { C D 4 ^ { + } }$ T cells hub gene enrichment analyses revealed predominant enrichment in T lymphoid-related pathways, underscoring the importance of lymphocyte recovery—especially naive $\mathrm { C D 4 ^ { + } }$ T cells—to prevent further exacerbation of sepsis.

Moreover, a key finding of this research is the negative association observed between PCED1B levels and the risk of sepsis-related mortality. Our animal study also revealed that PCED1B levels are associated with sepsis severity. Despite these observations, the current literature lacks extensive publications on PCED1B. Notably, one cohort study showed that low expression of PCED1B was associated with poor prognosis in multiple myeloma, thereby suggesting a potential role for these esterases in myeloma biology.[51] We did not find any literature linking PCED1B with sepsis. Therefore, we investigated the causality between PCED1B and various infectious and inflammatory diseases, intriguingly noting a similar trend in studies exploring PCED1B’s role in other infections, suggesting that PCED1B may possess anti-infective properties. Furthermore, our MR analyses demonstrated a positive association between PCED1B and the development of IBD and UC, further supporting the potential role of PCED1B in modulating inflammation. We thus speculate that the impact of PCED1B on sepsis may involve balancing the interaction between immunity and infection.

Interestingly, our MR results indicated a positive association between naive $\mathrm { C D 4 ^ { + } }$ T cells and PCED1B, with scRNA-seq data analysis revealing upregulation of PCED1B expression in naive $\mathrm { C D 4 ^ { + } }$ T cells. Therefore, we propose that PCED1B mediates a causal relationship between naive $\mathrm { C D 4 ^ { + } }$ T cells and the development of sepsis. Bulk RNA-seq analysis further corroborated the downregulation of PCED1B expression in PBMCs from patients with sepsis and the improved prognosis of sepsis patients with higher PCED1B expression. The increased expression of PCED1B in naive $\mathrm { C D } \bar { 4 } ^ { + }$ T cells from both sepsis patients and mice was validated through clinical samples, in vivo, and in vitro experiments. Furthermore, we identified a link between PCED1B overexpression and the regulation of inflammatory genes. These findings imply that PCED1B could serve as a potential drug target for sepsis.

Cellular communication results demonstrated that PCED1B+ naive $\mathrm { C D 4 ^ { + } }$ T cells exhibited strong interaction with monocytes/DCs through the MIF– $\mathrm { ^ { \prime } C D 7 4 ^ { + } C D 4 4 }$ ) axis, and with B cells/plasmablasts via the MIF– $\mathrm { ( C D 7 4 ^ { + } C X C R 4 ) }$ ) axis. MIF is a pleiotropic inflammatory cytokine with upstream regulatory roles in both innate and adaptive immunity.[52] MIF exhibits chemokine-like properties, facilitating “directed” cell migration and playing a crucial role in inflammation and atherogenic leukocyte recruitment. Its molecular functions are based on non-recognition interactions with CXC chemokine receptors CXCR2 and CXCR4. MIF also interacts with surface CD74, promoting its phosphorylation and the subsequent recruitment of CD44, resulting in ERK1/2 phosphorylation.[53] Numerous studies have highlighted MIF as a pivotal biomarker for the diagnosis and prognosis of sepsis.[54] Moreover, PCED1B+ CD4 naive T cells were primarily enriched in metabolic pathways,

including purine metabolism, propanoate metabolism, N-glycan biosynthesis, glycerophospholipid metabolism, glycerolipid metabolism, and glutathione metabolism, which may contribute to sepsis development across various pathways. For instance, isosteviol sodium has been shown to protect against multiple organ injuries in septic mice by modulating glycerophospholipid metabolism and reducing macrophage-driven inflammation.[55] PCED1B gene analysis revealed that primary pathways indicated significant enrichment in cytokine-related pathways. Sepsis is a severe clinical condition associated with the host’s response to infection. The severity of the infection is characterized by an activation cascade that triggers autoamplifying cytokine production, commonly referred to as a “cytokine storm,” ultimately culminating in sepsis.[56] Therefore, it is plausible that PCED1B may contribute to preventing the occurrence of cytokine storms, thereby improving the prognosis of sepsis.[57] Modulating PCED1B may contribute to the development of therapeutic agents for treating sepsis and preventing sepsis-related mortality.

This study demonstrates several strengths, being, to our knowledge, the integration of transcriptomic and genomic data to validate findings. The synthesis of phenomics, transcriptomics, and genomics enables a comprehensive understanding of the relationships between phenotypes and functional genes. Moreover, the application of the MR-BMA method allowed us to prioritize the most strongly correlated cell or gene, even amidst a high degree of correlation among cells or genes.[58] Lastly, we identified the novel gene PCED1B, associated with sepsis mortality, which has not been previously reported in the literature.

However, our study possesses several limitations. First, it focuses exclusively on the association between naive $\mathrm { C D 4 ^ { + } }$ T cells, their hub genes, and sepsis, along with their underlying mechanisms. A more comprehensive elucidation of the pathogenic mechanism of sepsis necessitates further exploration of the roles of various immune cell types and related molecules in the pathogenesis of sepsis. Second, due to the absence of validated protein quantitative trait loci (pQTL) to substitute as targets for PCED1B, we could not evaluate the causal impact of PCED1B targets on sepsis at the protein level. Further investigations that rely on pQTL are warranted to corroborate findings. Third, the identified biomarkers should be validated in larger sample sizes and multi-center studies to ensure their utility and generalizability. Finally, our observations are primarily focused on European populations, which limits the extrapolation of our findings to other ethnic groups. Future research should strive to include diverse, multi-ethnic samples to ascertain whether the relationships observed in European populations are consistent across other racial and ethnic contexts.

In conclusion, the present study provides compelling evidence that PCED1B represents a novel and promising prognostic biomarker for naive $\mathrm { C D 4 ^ { + } }$ T cells in sepsis. Our findings indicate a strong negative association between PCED1B expression and the risk of sepsis-related mortality, suggesting that PCED1B could serve as a prognostic indicator for patients with sepsis. Additionally, our

mechanistic analyses revealed that PCED $\mathrm { \Omega ^ { 1 } B { + } C D 4 ^ { + } }$ T cells play a crucial role in modulating immune responses and metabolic alterations during sepsis through interactions with monocytes, DCs, B cells, and plasmablasts. This evidence supports the potential of PCED1B as a therapeutic target for managing sepsis. Future studies should focus on validating PCED1B in larger, multicenter clinical trials and exploring its underlying mechanisms to develop effective strategies for early diagnosis, risk stratification, and targeted treatment of sepsis.

# Acknowledgements

The authors thank all the participants and investigators of the eQTLGen Consortium, the UK Biobank, the FinnGen study, and the IEU open GWAS project developed by The MRC Integrative Epidemiology Unit (IEU) at the University of Bristol.

# Funding

This work was supported by grants from the National Natural Science Foundation of China (Nos. 82241044, 82172152, and 82102244) and Three-Year Initiative Plan for Strengthening Public Health System Construction in Shanghai (No. GWVI-11.2-XD37).

# Conflicts of interest

None.

# References

1. Singer M, Deutschman CS, Seymour CW, Shankar-Hari M, Annane D, Bauer M, et al. The third international consensus definitions for sepsis and septic shock (Sepsis-3). JAMA 2016;315:801–810. doi: 10.1001/jama.2016.0287.   
2. Stearns-Kurosawa DJ, Osuchowski MF, Valentine C, Kurosawa S, Remick DG. The pathogenesis of sepsis. Annu Rev Pathol 2011;6:19–48. doi: 10.1146/annurev-pathol-011110-130327.   
3. Rudd KE, Johnson SC, Agesa KM, Shackelford KA, Tsoi D, Kievlan DR, et al. Global, regional, and national sepsis incidence and mortality, 1990-2017: Analysis for the Global Burden of Disease Study. Lancet 2020;395:200–211. doi: 10.1016/s0140-6736(19)32989-7.   
4. Liu YC, Yao Y, Yu MM, Gao YL, Qi AL, Jiang TY, et al. Frequency and mortality of sepsis and septic shock in China: A systematic review and meta-analysis. BMC Infect Dis 2022;22:564. doi: 10.1186/s12879-022-07543-8.   
5. Shang W, Zhang S, Yang L, Liu J, Chen D. Gut microbiota: A novel target for sepsis treatment. Chin Med J 2025;138:1513–1515. doi: 10.1097/CM9.0000000000003630.   
6. Hu B, Ji W, Bo L, Bian J. How to improve the care of septic patients following “Surviving Sepsis Campaign: International Guidelines for Management of Sepsis and Septic Shock 2021”? J Intensive Med 2023;3:144–146. doi: 10.1016/j.jointm.2022.08.001.   
7. Delano MJ, Ward PA. The immune system’s role in sepsis progression, resolution, and long-term outcome. Immunol Rev 2016;274:330–353. doi: 10.1111/imr.12499.   
8. Torres LK, Pickkers P, van der Poll T. Sepsis-induced immunosuppression. Annu Rev Physiol 2022;84:157–181. doi: 10.1146/ annurev-physiol-061121-040214.   
9. Sjaastad FV, Kucaba TA, Dileepan T, Swanson W, Dail C, Cabrera-Perez J, et al. Polymicrobial sepsis impairs antigen-specific memory CD4 T cell-mediated immunity. Front Immunol 2020;11:1786. doi: 10.3389/fimmu.2020.01786.   
10. Inoue S, Suzuki K, Komori Y, Morishita Y, Suzuki-Utsunomiya K, Hozumi K, et al. Persistent inflammation and T cell exhaustion in severe sepsis in the elderly. Crit Care 2014;18:R130. doi: 10.1186/ cc13941.

11. Tubo NJ, Pagán AJ, Taylor JJ, Nelson RW, Linehan JL, Ertelt JM, et al. Single naive $\mathrm { C D 4 + }$ T cells from a diverse repertoire produce different effector cell types during infection. Cell 2013;153:785– 796. doi: 10.1016/j.cell.2013.04.007.   
12. Rubio I, Osuchowski MF, Shankar-Hari M, Skirecki T, Winkler MS, Lachmann G, et al. Current gaps in sepsis immunology: new opportunities for translational research. Lancet Infect Dis 2019;19:e422–e436. doi: 10.1016/s1473-3099(19)30567-5.   
13. Papalexi E, Satija R. Single-cell RNA sequencing to explore immune cell heterogeneity. Nat Rev Immunol 2018;18:35–45. doi: 10.1038/nri.2017.76.   
14. Slovin S, Carissimo A, Panariello F, Grimaldi A, Bouché V, Gambardella G, et al. Single-cell RNA sequencing analysis: A stepby-step overview. Methods Mol Biol 2021;2284:343–365. doi: 10.1007/978-1-0716-1307-8_19.   
15. Zhang T, Lian G, Fang W, Tian L, Ma W, Zhang J, et al. Comprehensive single-cell analysis reveals novel anergic antigen-presenting cell subtypes in human sepsis. Front Immunol 2023;14:1257572. doi: 10.3389/fimmu.2023.1257572.   
16. Cheng Y, Xu L, Wang J, Cao X, Chen D, Zhang P, et al. Analysis of bulk RNA-seq data from sepsis patients reveals sepsis-associated lncRNAs and targeted cell death-related genes contributing to immune microenvironment regulation. Front Immunol 2023;14:1026086. doi: 10.3389/fimmu.2023.1026086.   
17. Chen L, Jin S, Yang M, Gui C, Yuan Y, Dong G, et al. Integrated single cell and bulk RNA-Seq analysis revealed immunomodulatory effects of ulinastatin in sepsis: A multicenter cohort study. Front Immunol 2022;13:882774. doi: 10.3389/fimmu.2022.882774.   
18. Burgess S, Small DS, Thompson SG. A review of instrumental variable estimators for Mendelian randomization. Stat Methods Med Res 2017;26:2333–2355. doi: 10.1177/0962280215597579.   
19. Smith GD, Ebrahim S. ‘Mendelian randomization’: Can genetic epidemiology contribute to understanding environmental determinants of disease? Int J Epidemiol 2003;32:1–22. doi: 10.1093/ije/ dyg070.   
20. Orrù V, Steri M, Sidore C, Marongiu M, Serra V, Olla S, et al. Complex genetic signatures in immune cells underlie autoimmunity and inform therapy. Nat Genet 2020;52:1036–1045. doi: 10.1038/ s41588-020-0684-4.   
21. Lloyd-Jones LR, Holloway A, McRae A, Yang J, Small K, Zhao J, et al. The genetic architecture of gene expression in peripheral blood. Am J Hum Genet 2017;100:228–237. doi: 10.1016/j. ajhg.2016.12.008.   
22. Bycroft C, Freeman C, Petkova D, Band G, Elliott LT, Sharp K, et al. The UK Biobank resource with deep phenotyping and genomic data. Nature 2018;562:203–209. doi: 10.1038/s41586- 018-0579-z.   
23. Zekavat SM, Lin SH, Bick AG, Liu A, Paruchuri K, Wang C, et al. Hematopoietic mosaic chromosomal alterations increase the risk for diverse types of infection. Nat Med 2021;27:1012–1024. doi: 10.1038/s41591-021-01371-0.   
24. Hamilton FW, Thomas M, Arnold D, Palmer T, Moran E, Mentzer AJ, et al. Therapeutic potential of IL6R blockade for the treatment of sepsis and sepsis-related death: A Mendelian randomisation study. PLoS Med 2023;20:e1004174. doi: 10.1371/journal. pmed.1004174.   
25. Dönertaş HM, Fabian DK, Valenzuela MF, Partridge L, Thornton JM. Common genetic associations between age-related diseases. Nat Aging 2021;1:400–412. doi: 10.1038/s43587-021-00051-5.   
26. Stuart T, Butler A, Hoffman P, Hafemeister C, Papalexi E, Mauck WM, 3rd, et al. Comprehensive integration of single-cell data. Cell 2019;177:1888–1902.e21. doi: 10.1016/j.cell.2019.05.031.   
27. Korsunsky I, Millard N, Fan J, Slowikowski K, Zhang F, Wei K, et al. Fast, sensitive and accurate integration of single-cell data with Harmony. Nat Methods 2019;16:1289–1296. doi: 10.1038/ s41592-019-0619-0.   
28. Kwok AJ, Allcock A, Ferreira RC, Cano-Gamez E, Smee M, Burnham KL, et al. Neutrophils and emergency granulopoiesis drive immune suppression and an extreme response endotype during sepsis. Nat Immunol 2023;24:767–779. doi: 10.1038/s41590-023- 01490-5.   
29. Qiu X, Li J, Bonenfant J, Jaroszewski L, Mittal A, Klein W, et al. Dynamic changes in human single-cell transcriptional signatures during fatal sepsis. J Leukoc Biol 2021;110:1253–1268. doi: 10.1002/jlb.5ma0721-825r.   
30. Skrivankova VW, Richmond RC, Woolf BAR, Yarmolinsky J, Davies NM, Swanson SA, et al. Strengthening the reporting of

observational studies in epidemiology using mendelian randomization: The STROBE-MR statement. JAMA 2021;326:1614–1621. doi: 10.1001/jama.2021.18236.   
31. Boef AG, Dekkers OM, le Cessie S. Mendelian randomization studies: a review of the approaches used and the quality of reporting. Int J Epidemiol 2015;44:496–511. doi: 10.1093/ije/dyv071.   
32. Wang C, Zhu D, Zhang D, Zuo X, Yao L, Liu T, et al. Causal role of immune cells in schizophrenia: Mendelian randomization (MR) study. BMC Psychiatry 2023;23:590. doi: 10.1186/s12888-023- 05081-4.   
33. Gu J, Yan GM, Kong XL, Zhang YY, Huang LH, Lu HM. Assessing the causal relationship between immune traits and systemic lupus erythematosus by bi-directional Mendelian randomization analysis. Mol Genet Genomics 2023;298:1493–1503. doi: 10.1007/ s00438-023-02071-9.   
34. Burgess S, Butterworth A, Thompson SG. Mendelian randomization analysis with multiple genetic variants using summarized data. Genet Epidemiol 2013;37:658–665. doi: 10.1002/gepi. 21758.   
35. Bowden J, Davey Smith G, Burgess S. Mendelian randomization with invalid instruments: Effect estimation and bias detection through Egger regression. Int J Epidemiol 2015;44:512–525. doi: 10.1093/ije/dyv080.   
36. Bowden J, Davey Smith G, Haycock PC, Burgess S. Consistent estimation in Mendelian randomization with some invalid instruments using a weighted median estimator. Genet Epidemiol 2016;40:304–314. doi: 10.1002/gepi.21965.   
37. Verbanck M, Chen CY, Neale B, Do R. Detection of widespread horizontal pleiotropy in causal relationships inferred from Mendelian randomization between complex traits and diseases. Nat Genet 2018;50:693–698. doi: 10.1038/s41588-018-0099-7.   
38. Zuber V, Colijn JM, Klaver C, Burgess S. Selecting likely causal risk factors from high-throughput experiments using multivariable Mendelian randomization. Nat Commun 2020;11:29. doi: 10.1038/s41467-019-13870-3.   
39. Giambartolomei C, Vukcevic D, Schadt EE, Franke L, Hingorani AD, Wallace C, et al. Bayesian test for colocalisation between pairs of genetic association studies using summary statistics. PLoS Genet 2014;10:e1004383. doi: 10.1371/journal.pgen.1004383.   
40. Jin S, Guerrero-Juarez CF, Zhang L, Chang I, Ramos R, Kuan CH, et al. Inference and analysis of cell-cell communication using CellChat. Nat Commun 2021;12:1088. doi: 10.1038/s41467-021- 21246-9.   
41. Wu Y, Yang S, Ma J, Chen Z, Song G, Rao D, et al. Spatiotemporal immune landscape of colorectal cancer liver metastasis at single-cell level. Cancer Discov 2022;12:134–153. doi: 10.1158/2159-8290. Cd-21-0316.   
42. Kilkenny C, Browne WJ, Cuthill IC, Emerson M, Altman DG. Improving bioscience research reporting: the ARRIVE guidelines for reporting animal research. PLoS Biol 2010;8:e1000412. doi: 10.1371/journal.pbio.1000412.   
43. Drechsler S, Osuchowski M. Cecal ligation and puncture. Methods Mol Biol 2021;2321:1–8. doi: 10.1007/978-1-0716-1488-4_1.   
44. Sharma A, Yang WL, Matsuo S, Wang P. Differential alterations of tissue T-cell subsets after sepsis. Immunol Lett 2015;168:41–50. doi: 10.1016/j.imlet.2015.09.005.   
45. Zheng Y, Liu B, Deng X, Chen Y, Huang Y, Zhang Y, et al. Construction and validation of a robust prognostic model based on immune features in sepsis. Front Immunol 2022;13:994295. doi: 10.3389/fimmu.2022.994295.   
46. Boomer JS, To K, Chang KC, Takasu O, Osborne DF, Walton AH, et al. Immunosuppression in patients who die of sepsis and multiple organ failure. JAMA 2011;306:2594–2605. doi: 10.1001/ jama.2011.1829.   
47. Hotchkiss RS, Tinsley KW, Swanson PE, Schmieg RE, Jr., Hui JJ, Chang KC, et al. Sepsis-induced apoptosis causes progressive profound depletion of B and CD4+ T lymphocytes in humans. J Immunol 2001;166:6952–6963. doi: 10.4049/jimmunol.166.11.6952.   
48. Martin MD, Badovinac VP, Griffith TS. CD4 T cell responses and the sepsis-induced immunoparalysis state. Front Immunol 2020;11:1364. doi: 10.3389/fimmu.2020.01364.   
49. Machado MG, Tavares LP, Souza GVS, Queiroz-Junior CM, Ascenção FR, Lopes ME, et al. The Annexin A1/FPR2 pathway controls the inflammatory response and bacterial dissemination in experimental pneumococcal pneumonia. FASEB J 2020;34:2749– 2764. doi: 10.1096/fj.201902172R.

50. Nathan C. Neutrophils and immunity: Challenges and opportunities. Nat Rev Immunol 2006;6:173–182. doi: 10.1038/nri1785.   
51. Kumari R, Majumder MM, Lievonen J, Silvennoinen R, Anttila P, Nupponen NN, et al. Prognostic significance of esterase gene expression in multiple myeloma. Br J Cancer 2021;124:1428– 1436. doi: 10.1038/s41416-020-01237-1.   
52. Bilsborrow JB, Doherty E, Tilstam PV, Bucala R. Macrophage migration inhibitory factor (MIF) as a therapeutic target for rheumatoid arthritis and systemic lupus erythematosus. Expert Opin Ther Targets 2019;23:733–744. doi: 10.1080/14728222.2019.1656718.   
53. Grieb G, Kim BS, Simons D, Bernhagen J, Pallua N. MIF and CD74 – Suitability as clinical biomarkers. Mini Rev Med Chem 2014;14:1125–1131. doi: 10.2174/138955751566615020314331 7.   
54. Toldi J, Nemeth D, Hegyi P, Molnar Z, Solymar M, Farkas N, et al. Macrophage migration inhibitory factor as a diagnostic and predictive biomarker in sepsis: Meta-analysis of clinical trials. Sci Rep 2021;11:8051. doi: 10.1038/s41598-021-87613-0.   
55. Wang S, Tan KS, Beng H, Liu F, Huang J, Kuai Y, et al. Protective effect of isosteviol sodium against LPS-induced multiple

organ injury by regulating of glycerophospholipid metabolism and reducing macrophage-driven inflammation. Pharmacol Res 2021;172:105781. doi: 10.1016/j.phrs.2021.105781.   
56. Zhang H, Dong N, Yao Y. Optimal strategy for treatment of sepsis based on the host inflammatory reaction and immune response. J Intensive Med 2023;4:175–180. doi:10.1016/j. jointm.2023.10.002.   
57. Chousterman BG, Swirski FK, Weber GF. Cytokine storm and sepsis disease pathogenesis. Semin Immunopathol 2017;39:517–528. doi: 10.1007/s00281-017-0639-8.   
58. Skrivankova VW, Richmond RC, Woolf BAR, Davies NM, Swanson SA, VanderWeele TJ, et al. Strengthening the Reporting of Observational Studies in Epidemiology using Mendelian Randomisation (STROBE-MR): Explanation and elaboration. BMJ 2021;375:n2233. doi: 10.1136/bmj.n2233.