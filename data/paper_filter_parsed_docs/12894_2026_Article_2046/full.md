# RESEARCH

# Open Access

![](images/5569e63c9b84d9d36bd434a68713310c4dc5a1e5b1dbcfe5edaf12c36da08c2a.jpg)

# MXRA8, a key palmitoylation-related gene, promotes bladder cancer progression via remodeling tumor microenvironment and predicts poor prognosis

Hailong Wang1 , Ye Xiong2 , Tianchi ${ \mathsf { H } } \mathsf { e } ^ { 2 }$ , Mingyang ${ \mathsf { H e } } ^ { 2 } ,$ Jun Deng3 , Dianbin Song1 and Zhipeng Wang2*

# Abstract

Objective The objective of this study was to comprehensively characterize the expression profiles and prognostic significance of palmitoylation-related genes (PRGs) in bladder cancer (BLCA).

Methods Transcriptomic, clinical, and somatic mutation data of BLCA patients were obtained from The Cancer Genome Atlas (TCGA) and the GEO dataset (GSE13507), and batch effects were corrected using the ComBat method. Consensus clustering was performed to identify PRG-related molecular subtypes. Prognostic differentially expressed genes (DEGs) were further used for gene subtyping, and a PRG-based prognostic risk model was constructed by applying the least absolute shrinkage and selection operator (LASSO) and multivariate Cox regression. CIBERSORT assessed immune infiltration, while scRNA-seq data from Tumor Immune Single-cell Hub (TISCH) analyzed core gene expression in cell clusters. The biological function of the core gene was validated by Reverse Transcription Quantitative Polymerase Chain Reaction (RT-qPCR), Western blotting, wound-healing, colony-formation, and EdU assays.

Results Two distinct PRG-related molecular subtypes and two gene subtypes were identified. The nine core genes (including MXRA8) showed robust predictive performance (AUC > 0.7 for 1-, 3-, and 5-year overall survival) and was incorporated into a nomogram along with clinical parameters. MXRA8 was highly expressed in BLCA tissues at both transcript and protein levels and predominantly expressed in fibroblast and myofibroblast clusters. Functionally, silencing MXRA8 significantly suppressed BLCA cell proliferation, migration, and invasion.

Conclusions The PRG-based risk score serves as a robust and clinically applicable tool for prognostic evaluation and predicting chemotherapy response. Furthermore, MXRA8 may serve as a potential molecular hub for developing precision medicine–oriented therapeutic strategies in BLCA.

Keywords Bladder cancer (BLCA), Palmitoylation-related genes (PRGs), Molecular subtypes, MXRA8

*Correspondence: Zhipeng Wang wang260516@163.com 1 Department of Urology, Affiliated Hospital of Chengde Medical University, Chengde, Hebei 067000, China

2 Department of Urology, The Second Hospital of Hebei Medical University, 215 Heping West Road, Shijiazhuang 050000, China 3 Department of Urology, The First Affiliated Hospital, Jiangxi Medical College, Nanchang University, Nanchang 330000, China

![](images/add6797335582a858decf7b9caaf7d822786e3489276f320f7c653992e7c828a.jpg)

BMC

© The Author(s) 2026. Open Access This article is licensed under a Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International License, which permits any non-commercial use, sharing, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if you modified the licensed material. You do not have permission under this licence to share adapted material derived from this article or parts of it. The images or other third party material in this article are included in the article’s Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creati vecommons.org/licenses/by-nc-nd/4.0/.

# Introduction

Bladder cancer (BLCA) is one of the most common malignancies of the urinary system in the world, with an estimated 570,000 new diagnoses and more than 200,000 deaths annually, which seriously threatens human health [1]. According to pathological classification, BLCA can be divided into non-muscle-invasive bladder cancer (NMIBC) and muscle-invasive bladder cancer (MIBC), of which about $7 0 \%$ are NMIBC [2]. Although early-stage patients often achieve favorable outcomes through transurethral resection of bladder tumor (TURBT) combined with intravesical chemotherapy, a substantial proportion eventually progress to MIBC due to high tumor heterogeneity, strong metastatic potential, and frequent recurrence [3]. Patients with MIBC typically require combined chemoradiotherapy or radical cystectomy; however, the overall prognosis remains poor, with a 5-year survival rate below $5 0 \%$ [4]. Therefore, identifying novel molecular markers and elucidating the underlying mechanisms of BLCA development are valuable for early detection, individualized therapy, and prognostic prediction.

Post-translational modifications (PTMs) are critical mechanisms regulating cellular signaling, metabolic homeostasis, and disease progression [5]. Among various lipid modifications, protein palmitoylation has recently gained increasing attention for its pivotal role in multiple cancers. Palmitoylation refers to the reversible covalent attachment of palmitic acid to cysteine residues of target proteins via a thioester bond, catalyzed by a series of acyltransferases (the ZDHHC family) and depalmitoylating enzymes such as APT1 and APT2 [6]. This dynamic and reversible modification profoundly influences protein membrane localization, stability, subcellular trafficking, and signal transduction [7]. Accumulating evidence has demonstrated that palmitoylation participates in the regulation of several cancer-related pathways, including PI3K/AKT, MAPK, and Wnt $\beta$ -catenin signaling [8, 9]. For instance, in breast cancer, ZDHHC9-mediated palmitoylation of RAS enhances its membrane localization and oncogenic activity [10], while in colorectal cancer, ZDHHC5 promotes EGFR pathway activation, thereby accelerating tumor proliferation and invasion [11]. These studies indicate that palmitoylation contributes to tumor progression and immune regulation in various cancers. However, unlike in breast or colorectal cancer, the biological functions and clinical relevance of palmitoylation-related genes (PRGs) in BLCA remain largely unexplored, and the connection between PRGs and the tumor microenvironment (TME) has not been systematically investigated.

The progression of BLCA is closely associated with the immune microenvironment. Tumor-associated macrophages (TAMs), regulatory T cells (Tregs), and immunosuppressive cytokines such as IL-10 and TGF- $\beta$

contribute to the formation of an immunosuppressive milieu that facilitates tumor immune escape [12]. Recent studies have suggested that palmitoylation also plays a crucial role in immune regulation, for example, by modulating PD-L1 stability or Treg receptor signaling [13]. Therefore, a systematic investigation of PRGs in BLCA is needed to fill this gap, which may provide new insights into molecular subtyping and potential immunotherapeutic targets.

This study sought to elucidate the potential mechanisms of palmitoylation in BLCA progression and to provide novel biomarkers and theoretical evidence for precise molecular classification and personalized immunotherapy of BLCA.

# Methods

# Data acquisition and preprocessing

Transcriptome RNA sequencing data of BLCA (412 tumor and 19 normal samples), together with associated clinical and somatic mutation data $\left( n = 4 0 7 \right)$ ), were retrieved from The Cancer Genome Atlas (TCGA, ht tps://portal.gdc.cancer.gov/). In addition, an external BLCA cohort (GSE13507, $n = 1 6 5$ ) with available clinical information was downloaded from the Gene Expression Omnibus (GEO, https://www.ncbi.nlm.nih.gov/gds).

PRGs were identified through comprehensive literature screening and the Molecular Signatures Database (MSigDB, https://www.gsea-msigdb.org/gsea/msigdb /). A total of 30 genes involved in palmitoylation modification and lipid acyl-transfer processes were collected (Table S1) [14–18]. These genes represent a conservative core set of palmitoylation-related regulators that have been repeatedly reported across prior studies and functionally linked to palmitoylation-dependent biological processes. To ensure data consistency, batch effects were corrected using the “ComBat” algorithm. All RNA sequencing data were normalized to $\log 2 ( \mathrm { T P M } + 1 )$ format. The effectiveness of batch correction was confirmed by PCA plots before and after ComBat adjustment (Fig S4). Immunohistochemistry (IHC) images of protein expression were retrieved from the Human Protein Atlas (HPA, https://www.proteinatlas.org/).

# Differential expression analysis and PRG subtypes

The “limma” R package was employed to assess the differential expression of PRGs in TCGA-BLCA, using |log2 fold change $> 1 . 5$ and $\mathrm { F D R } < 0 . 0 5$ as cutoff criteria. Univariate Cox regression (“survival” R package) was applied to identify PRGs significantly linked to overall survival (OS, $P { < } 0 . 0 5 )$ ). According to differentially expressed and prognostic PRGs, unsupervised consensus clustering was conducted using the “ConsensusClusterPlus” package (reps $= 5 0$ , pItem $_ { . = 0 . 8 }$ , clusterAlg $\bf \lambda = \mu _ { \mathrm { k m } } ^ { \mathrm { * } } .$ , maxK = 9, and seed $= 1 2 3 4 5 6 .$ ). Cluster selection was guided by the

within-cluster consistency matrix and changes in the cumulative distribution function (CDF) curve. The correlation was highest at $\mathbf { k } = 2$ ; therefore, patients were classified into two molecular subtypes: PRG subtype A and PRG subtype B.

# Functional enrichment analysis and immune infiltration evaluation

Pathway activity across PRG subtypes was assessed using the “GSVA” package to explore the impact of PRGs on metabolic and immune regulatory networks. Immune infiltration characteristics among PRG subtypes were evaluated with the CIBERSORT algorithm, estimating the relative abundance of 22 tumor-infiltrating immune cells (TICs). Gene Set Enrichment Analysis (GSEA) was performed using the “clusterProfiler” package, referencing the Hallmark, KEGG, and GO gene sets from the MSigDB database [19].

# Gene subtyping and prognostic model construction

Differentially expressed genes (DEGs) between PRG subtypes were identified using “limma.” Univariate Cox regression was then used to screen for prognosis-related DEGs $( P { < } 0 . 0 5 )$ . According to DEGs expression profiles, patients were classified into two genetic subtypes (genotype A and genotype B) by unsupervised consensus clustering, and the clinical significance and PRGs expression patterns were compared between groups.

The TCGA-BLCA and GSE13507 datasets were randomly divided into training and validation cohorts (1:1 ratio). In the training cohort, a PRG-based risk score model (PRG-score) was established using Least Absolute Shrinkage and Selection Operator (LASSO) regression followed by multivariate Cox regression analysis [20, 21]. The PRG-score was calculated as follows:

$$
\text {P R G s - s c o r e} = \sum_ {i = 1} ^ {n} E x p _ {i} \beta_ {i}.
$$

Where $\beta _ { \mathrm { i } }$ represents the regression coefficient of each gene and $\mathrm { E x p } _ { \mathrm { i } }$ denotes its normalized expression level. Patients were categorized into high- and low-risk groups based on the median risk score. Kaplan-Meier (K-M) curves and time-dependent receiver operating characteristics (ROC) curves were used to assess model performance. A nomogram integrating age, sex, TNM stage, and PRGs-score was constructed to predict 1-, 3-, and 5-year survival. Validation was performed in the test and combined cohorts, and “Sankey diagram” were used to visualize associations between risk score, prognostic outcomes, PRG subtypes and gene subtypes.

# TME, tumor mutation burden (TMB), and drug sensitivity analysis

Correlations between risk genes and TICs were analyzed, and differences in TME composition between risk groups were assessed. The “maftools” R package was used to

analyze somatic mutation landscapes and calculate the TMB for each patient.

Drug sensitivity in high- and low-risk groups was predicted using baseline data from the Genomics of Drug Sensitivity in Cancer 2 (GDSC2, https://www.cancerrxge ne.org/) database. The oncoPredict tool was employed to estimate the half-maximal inhibitory concentration $\left( \mathrm { I C } _ { 5 0 } \right)$ of major chemotherapeutic drugs for BLCA, including gemcitabine, oxaliplatin, and cisplatin.

# IHC and Single-Cell analysis

Three key prognostic genes (CARD11, CSPG4, and MXRA8) were identified based on correlations with OS. IHC images were obtained from the HPA database to compare expression between normal bladder and BLCA tissues. Single-cell RNA-seq data for BLCA (GSE130001) were obtained from the Tumor Immune Single-cell Hub (TISCH, http://tisch.comp-genomics.org/), and their expression patterns were explored across different cell clusters. Cell type annotations provided by TISCH were used to identify major cell populations, and marker gene expression across clusters was visualized in a bubble plot to validate cell type assignments (Fig S3D).

# Verification of MXRA8 expression

The expression of the key gene MXRA8 was further validated using RT-qPCR in ten pairs of BLCA and adjacent normal tissues collected from the Affiliated Hospital of Chengde Medical University. All participants provided written informed consent. Total RNA was extracted using TRIzol reagent, and cDNA was synthesized using the Takara PrimeScript RT kit. RT-qPCR was performed using SYBR Green (Roche, Switzerland), with $\beta$ -actin as the internal reference. Relative expression levels were calculated using the 2^-ΔΔCt method. Each experiment was performed in triplicate. Primer sequences are provided in Table S4.

# Western blot assay

Total protein was extracted from BLCA tissues or transfected cells using RIPA buffer containing protease and phosphatase inhibitors, and quantified using a BCA kit. Equal amounts $( 2 0 \mu \ g )$ of protein were fractionated using $1 0 \%$ SDS-PAGE and blotted onto PVDF membranes, which incubated in $5 \%$ skim milk for $1 . 5 \mathrm { ~ h ~ }$ to block nonspecific binding. The membranes were left to incubate at $4 ~ ^ { \circ } C$ overnight with rabbit anti-human MXRA8 (Cat No. 31581-1-AP, 1:1000, Proteintech) and $\beta$ -tubulin (Cat No. 10094-1-AP, 1:6000, Proteintech) primary antibodies and then incubated with HRP-conjugated secondary antibody (1:5000) at room temperature for 1 h. Protein bands were detected using ECL reagents, and band intensities were quantified with ImageJ. Relative MXRA8 levels were

adjusted against $\beta$ -tubulin. All experiments were performed in triplicate.

# Cell culture and small interfering RNA (siRNA) transfection

Human BLCA cell lines BIU and T24 were maintained in RPMI-1640 or DMEM medium containing $1 0 \%$ fetal bovine serum (FBS) and $1 \%$ penicillin–streptomycin at $3 7 ^ { \circ } \mathrm { C }$ with $5 \% \mathrm { C O } _ { 2 }$ . All cell lines were obtained from Procell Life Science & Technology Co., Ltd. (Wuhan, China) and authenticated by the Cell Bank of the Chinese Academy of Sciences (Shanghai, China). MXRA8 siRNAs and negative control siRNA were synthesized by GenePharma (Shanghai, China). Cells were seeded in 6-well plates $( 5 0 \mathrm { - } 6 0 \%$ confluence) and transfected with Lipofectamine 2000 (Invitrogen) according to the manufacturer’s protocol. The siRNA sequences are provided in Table S4.

# Colony formation and edu proliferation assays

After siRNA transfection for $2 4 \ \mathrm { h } .$ , T24 and BIU cells were seeded into 6-well plates at 1000 cells/well and cultured for 14 days in medium containing $1 0 \%$ FBS. Colonies were fixed with $4 \%$ paraformaldehyde for 30 min and stained with $1 \%$ crystal violet for $3 0 \mathrm { { m i n } }$ . For EdU assays, transfected cells were seeded in 96-well plates at 5000 cells/well, incubated for $2 4 \mathrm { h }$ , and then treated with EdU reagent for $^ { 2 \mathrm { ~ h ~ } }$ following the manufacturer’s protocol (C10310-1, RiboBio). Fluorescent images were captured using a fluorescence microscope.

# Wound-Healing and transwell migration assays

Cells were plated in 6-well plates and grown to $\sim 9 0 \%$ cell density. A scratch was created with a $2 0 0 ~ \mu \mathrm { L }$ pipette tip, and floating cells were washed away using PBS. Cells were incubated in serum-free medium, and wound images were captured at $^ \textrm { \scriptsize 0 h }$ and $2 4 \mathrm { ~ h ~ }$ with microscope. The wound closure rate was quantified with ImageJ software.

For Transwell assays, $4 \times 1 0 ^ { 4 }$ transfected cells were suspended in $2 0 0 ~ \mu \mathrm { L }$ serum-free medium and added to the upper chamber, while $8 0 0 ~ \mu \mathrm { L }$ medium containing $2 0 \%$ FBS was added to the lower chamber. After $2 4 \ \mathrm { h }$ incubation, cells on the lower surface were fixed with $4 \%$ paraformaldehyde and stained with $1 \%$ crystal violet. Migrated cells were counted under a microscope.

# Statistical analysis

All bioinformatics analyses were performed using R 4.3.2, and experimental data were visualized using GraphPad Prism 9.5.1. Student’s t-test was used to compare the means between the two groups, and one-way or twoway ANOVA was used to compare the means between multiple groups. $P { < } 0 . 0 5$ was considered statistically significant.

# Results

# Differential expression and molecular subtyping of PRGs

To systematically assess alterations in the expression of PRGs in BLCA, we analyzed the transcription levels of 30 PRGs in the TCGA-BLCA dataset. Among them, 17 genes were significantly differentially expressed between tumor tissues and normal bladder tissues $( P { < } 0 . 0 5$ , Fig.  1A). Subsequently, we merged the TCGA and GSE13507 datasets and corrected for batch effects using the ComBat algorithm to ensure comparability of the data. All further analyses were based on this integrated dataset.

Survival analysis demonstrated that 19 PRGs were significantly associated with OS (Fig S1). Inter-gene correlation network analysis revealed extensive interactions among PRGs (Fig. 1B). Positive correlations are indicated by pink lines, negative correlations by blue lines, with line width representing correlation strength.

Consensus clustering was used to classify patients, and cluster stability was highest when $\mathrm { K } = 2$ (Fig.  1C-D). Therefore, all BLCA samples were classified into PRG subtype A and PRG subtype B. Principal component analysis (PCA) revealed clear differences in expression patterns between the two subtypes (Fig S2A). Heatmap analysis indicated that the majority of PRGs were highly expressed in PRG subtype B, whereas PRG subtype A exhibited relatively lower expression (Fig.  2A). In addition, there were statistical differences in age, sex, tumor grade, and TNM stage among the different subtypes (Fig. 2A).

# Enrichment analysis and immune cell differentiation

To explore the functional differences between PRG subtypes, we performed GSVA and GSEA enrichment analysis on the two subtypes. GSVA revealed that PRG subtype A was significantly enriched in multiple immune-related and signaling pathways, including systemic lupus erythematosus, complement and coagulation cascades, autoimmune thyroid disease, and cell adhesion molecules. In contrast, PRG subtype B were primarily enriched in metabolic pathways including N-glycan biosynthesis, inositol phosphate metabolism, and ubiquitin mediated proteolysis (Fig. 2B).

CIBERSORT analysis demonstrated that PRG subtype A displayed higher levels of immune cell infiltration compared with PRG subtype B, indicating an immunedominant phenotype for PRG subtype A, whereas PRG subtype B exhibited a metabolic-dominant profile (Fig. 2E).

To further explore the relationship between PRGs and tumor molecular characteristics, 1,470 DEGs between the two PRG subtypes were identified (Table S2). GO analysis revealed that these DEGs were primarily involved in biological processes such as epidermis

![](images/211619627e1e3f5b060672eb129a2e65ee03e73ce2bac0890af6ac8a42dd432d.jpg)  
A

![](images/0619fbc6c92cc533a26d73e3502c96f0c946a3b1710fa3c63b76290cfd4cf584.jpg)  
B

![](images/81dbf0b57168be9fec47d1dcca7d482432c67c519a755fe6b586ea38c5538c68.jpg)  
C   
D

![](images/95ea8138a211c68ab3f044011dc4b1730c6ab294d01ebb990abb1e33ad2bcea7.jpg)  
Fig. 1 Differentially expressed PRGs and PRG subtypes. A Expression of PRGs in tumor tissues and normal tissues. B Network diagram showing correlation between PRGs. C-D Consistency clustering of BLCA samples with $k = 2$

development, wound healing, positive regulation of cell adhesion, and granule chemotaxis (Fig. 2C). KEGG analysis revealed enrichment in cytoskeleton in muscle cells, Cornified envelope formation, and cytokine − cytokine receptor interaction (Fig. 2D).

# Identification of PRG-Related Gene Subtypes

To further explore the molecular heterogeneity associated with palmitoylation, 461 prognostic DEGs related to OS were identified by univariate Cox regression analysis (Table S3). Based on consensus clustering of these DEGs, patients were reclassified into gene subtype A and gene subtype B (Fig. 3A, Fig S2B).

![](images/1d9a70f37f01bd9e192cc3229a518ed3902b77639b6af51581f95eefbdde4980.jpg)  
A

![](images/96943f6478ed4b3c9406637ce41462f2fec2466aea2f23dccf16f7307894cee9.jpg)  
B

![](images/468a245e0f945c47b8e28a605810f00b8b349281e2d16c9e9ad94abeb3398c04.jpg)  
C

D   
E   
![](images/f9d48f07e23e0ea28f28268b904de60442603260c17525765dcefe9e8956d024.jpg)  
PRGcluster 白A白B

![](images/bb605df9ff14caea01e3e71331127d90784165327333b1ad99f0638608401cb2.jpg)  
Fig. 2 Clinical correlation and enrichment analysis. A Correlation between PRGs and clinicopathological features. B GSVA enrichment assay. C GO enrichment analysis. D KEGG enrichment analysis. E Differences in immune cell expression between PRG subtypes

![](images/5a0fce7c4551282c64cd347b2a8f0feef664e059d815f0482ee6962b25fd78dd.jpg)  
A

![](images/0ddc00d09fa759533ecdcda76d9dfd0d19746402784c2c6f6fc68885ed74ba42.jpg)  
C

B   
D   
![](images/161641e9271a2a400b0b168ad093cb87d0daa094b642038a8ac64d442137befc.jpg)  
geneCluster 白A白B

![](images/88301285103dc907e03001320246f709e3050b99ae321bb4719c3ef56d1d1840.jpg)

![](images/5442fc118a987cc909e6f6cade7f76f270647826007197c225a98ca0d48562e4.jpg)  
E

![](images/efd600204ae9fc03d068ed8ada23c180be9bfe3df2217b71ce97f01c7d8d805c.jpg)  
F

![](images/e2b359704c3d54537038fb6435a6547edfd5e8de8f15440e8ec314700ed72814.jpg)  
G   
Fig. 3 PRGs related gene subtypes. A Genotypic consistency clustering of BLCA samples, $k = 2$ . B KM curves for two gene subtypes. C Correlation of PRG subtypes, gene subtypes and clinicopathological features. D Expression levels of PRGs in different gene subtypes. E LASSO coefficient path diagram for nine prognostic PRGs. F Trend plot of coefficient versus λ. G Sankey diagram

K-M analysis demonstrated that patients in gene subtype B exhibited significantly longer overall survival compared with those in subtype A $( P { < } 0 . 0 5$ , Fig.  3B). PRGs expression patterns differed significantly between the two gene subtypes, with 19 PRGs showing statistically significant differences (Fig.  3D). Heatmap analysis indicated close correlations among PRG subtypes, gene subtypes, and clinicopathological characteristics (Fig. 3C), suggesting that palmitoylation status contributes to molecular heterogeneity in BLCA.

# Construction and verification of risk scoring system for PRGs

In the pooled dataset $\left( n = 5 3 1 \right)$ ), we randomly divided patients into a training set $\left( n = 2 6 6 \right)$ ) and a testing set $n = 2 6 5 $ ) at a 1:1 ratio. Nine core genes (SERINC5, CARD11, PPL, FAM3D, MXRA8, CSPG4, IGFBP3, TSPAN8, and SERPINB7) were ultimately identified by LASSO and multivariate Cox regression analysis of 461 DEGs associated with prognosis (Fig.  3E-F). Based on these nine core genes, we constructed a PRG-based risk score model (PRG-score) as follows:

PRG-Score $=$ (0.364243531403658 SERINC5) (0.228628075574111 * CARD11) $^ +$ (0.152611049850301 * PPL) - (0.098858240294532 FAM3D) $^ +$ (0.182642456289577 * MXRA8) $^ +$ (0.197109980549025 * CSPG4) + (0.133012290591711 IGFBP3) - (0.0838933263180504 * TSPAN8) $^ +$ (0.112560130954154 * SERPINB7).

Patients were subsequently classified into high- and low-risk groups according to the median PRG-score. The Sankey diagram revealed a clear association between PRG subtypes, gene subtypes, risk class, and survival outcome (Fig.  3G). Risk scores were significantly higher in PRG subtype A and gene subtype A than in subtype B (Fig. S2C).

Differential expression analysis indicated that nine PRGs were upregulated in the high-risk group, whereas four PRGs were upregulated in the low-risk group (Fig. 4A). To validate the predictive accuracy of the scoring system, we evaluated its performance in the training, test, and pooled set. The K-M analysis demonstrated that patients in the high-risk group had markedly worse overall survival compared with those in the low-risk group (Fig.  4B-D). ROC curve analysis confirmed the robust prognostic performance of the model in predicting 1-, 3-, and 5-year survival (Fig. 4E-G).

The heatmap illustrated distinct expression patterns of the nine core genes between risk groups, with CSPG4 and MXRA8 significantly upregulated and CARD11 downregulated in the high-risk group (Fig.  4H-J). Scatter plots of risk score distribution and survival showed that survival time decreased significantly with increasing risk score (Fig S2D). These results are consistent across

all sets, indicating the high accuracy of our scoring system. Furthermore, a nomogram integrating clinical parameters accurately predicted individual survival probabilities, and calibration curves demonstrated excellent concordance between predicted and observed outcomes (Fig. 4K-L).

# PRG-Score and TME

To investigate the link between PRGs-score and the TME, we analyzed the association between nine model genes and immune cell infiltration (Fig.  5A). CARD11 and FAM3D exhibited a positive association with Tregs, CSPG4 exhibited a positive association with $\mathrm { C D 8 ^ { + } }$ T cells, and MXRA8 exhibited a positive association with Macrophages M2. In different risk groups, we found that Macrophages M0, Neutrophils, and T cells CD4 memory resting were positively correlated with risk score, while Monocytes, T cells CD8, and Tregs were negatively correlated with risk score (Fig S2E). StromalScore, Immune-Score and ESTIMATEScore in the high-risk group were higher than those in the low-risk group (Fig. 5B), indicating a more pronounced immunosuppressive microenvironment in the high-risk group. Analysis of cancer stem cell (CSC) index showed that risk score was negatively correlated with CSC index (Fig.  5C), suggesting that higher palmitoylation activity may be associated with reduced stemness.

Mutation analysis revealed that driver genes such as TP53, TTN, and ARID1A had higher mutation frequencies in the high-risk group (Fig. 5D-E), but there was no significant difference in overall TMB levels $R { = } 0 . 0 0 6 3$ , $P { = } 0 . 9 1$ ; Fig S3B-C).

# Drug susceptibility and key gene validation

The oncoPredict algorithm was employed to predict drug sensitivity profiles. The results showed that patients in the low-risk group had lower IC50 values (Fig. 5F-H) for commonly used drugs such as Gemcitabine, Oxaliplatin and Cisplatin, suggesting that they were more sensitive to drug response. To further investigate the biological function of the core genes, we analyzed the correlations between the nine core genes and patient prognosis. The results showed that the expression of CSPG4 and MXRA8 was negatively correlated with prognosis, while CARD11 expression was positively correlated with prognosis $( P { < } 0 . 0 5$ , Fig. 5I-K). Other core genes alone had no clinical significance for prognosis and were not included in subsequent analyses (Fig S3A).

To clarify the expression characteristics and cellular localization of core genes in different cell populations of BLCA, we first obtained the BLCA single-cell RNA sequencing dataset (BLCA-GSE130001) from TISCH database (http://tisch.comp-genomics.org/). The cells in this single-cell dataset can be divided into Endothelial,

![](images/ceb32822f07d53d4636411006b7ef9065d9337a14966814eb4d625822fecc311.jpg)  
A

![](images/66572e095c0435a53446c900c956a6c179a4c66cd01dcb5fc51de20aac2bc754.jpg)  
B

![](images/06f943457e104cca69c39f0b5246ca76ad61267d59b4f7009af1b0d951ada249.jpg)  
C

![](images/d2210853ee89ecdf93a18a1501631c350374cdf3bcf19d2e991a8cbc4727a9ac.jpg)  
D

![](images/a7bf10e7b7c229e08812ce8793baeafe64f0af3c7f8693ed0c21427351d2571e.jpg)  
E

![](images/bef3b7476bfad87247428c53b2170931c22a2c3354105648692a982cd2b3907b.jpg)

![](images/3ca9c2c161aa22f414f5c7fbdd148ed89ce230c1fc6b7b774abccd0eb90b678f.jpg)  
G

![](images/f8bb51f2707d5ea20fd320b59c068a8cee22601fd4e764a20096f7e605c32e79.jpg)

![](images/4208692310604528d419678099d7ede709a7d49e0d436d9c5558de42a4d4ac57.jpg)

![](images/78f16cc33bcb69a5315b0ab9d27f0053f8571d1adc81d22f078376173fd30c43.jpg)

![](images/909354d76de086ececacb0ab142f5da45c7325ce4a795acb2b141999dcee85d3.jpg)

![](images/2e46294171521633aa90414bee785b2d934555408476d2ad709ee581c2d4058b.jpg)  
L   
Fig. 4 Construction of nomograms. A PRGs expression level in different scoring groups. B-D K-M curves corresponding to different scoring groups in training set, test set and pooled set are shown respectively. E-G ROC curves for different scoring groups in the training set, test set, and pooled set. H-J The expression of 9 risk score genes in different score groups of training set, test set and pooled set is shown separately. K To assess nomograms for 1-, 3-, and 5-year OS in patients with BLCA. L Calibration curve of nomogram

![](images/db932548682af3ec9342a5491ecd78fff9498080f7569b7d5ff20a67c2bf011b.jpg)  
A

![](images/9ef2fad6f8d5005971f492f43d7a22b2c952189ec0a9cfceed7dc8b81cafc573.jpg)  
B

![](images/db8f16364c73d2599506b600b04c951a425861267ebb92e4d4b3535694eccbc9.jpg)  
C

![](images/1eb37f5f1ae627b653c16a4a0457d80c2f91341e1e2a0a2a0984f2f4195255a0.jpg)  
D

![](images/4781c1920daec7bd72dfc66807c20fa300d679351515e25b1f4d55cefa8b703b.jpg)  
E

![](images/4f027e35c19896bac000c021d8473cdbbe9e4e351029c00ab4b410797752f001.jpg)  
F

![](images/95e38140abaed39651877d519e83b97c9818925d416d7ef4d787c287ab31da4e.jpg)  
G

![](images/a2a35ec6cd7984874ca3afec3d8a2c5e9a08a58933b29dc9781b1b5ef4eac73b.jpg)  
H

![](images/d09907deebca4df64e1094372111d3333c88c734bf692adc3c14585b383947c1.jpg)

![](images/f9b2a717c6c8502cd285b671d5367ebd0243ddadeeae3b7a5f3e8a5f96e07956.jpg)  
J

![](images/487e61ed283fcf9b0a93faf94982dfd352632c4e53344d852a543ef8ac6918da.jpg)  
K   
Fig. 5 (See legend on next page.)

(See figure on previous page.)

Fig. 5 Correlation analysis of PRGs risk score with TME, TMB and drug sensitivity. A Association between the nine risk score genes and TICs abundance. B Expression levels of StromalScore, ImmuneScore and ESTIMATEScore in different scoring groups. C The relationship between PRGs scoring system and CSC index. D-E Waterfall plot of somatic mutation characteristics for different scoring groups. F-H IC50 values of commonly used drugs (Gemcitabine, Oxaliplatin and Cisplatin) in different scoring groups. I Relationship between CARD11 expression and prognosis. J Relationship between CSPG4 expression and prognosis. K Relationship between MXRA8 expression and prognosis

Epithelial, Fibroblasts and Myofibroblasts. The distribution ratio of each cell subtype in BLCA tissue is detailed in Fig.  6A-B (Fig S3D). For the selected core genes (CARD11, CSPG4 and MXRA8), we analyzed their expression distribution and enrichment in each cell cluster. The results showed that MXRA8 was mainly overexpressed in Fibroblasts and Myofibroblasts, CSPG4 was mainly upregulated in Myofibroblasts, and CARD11 was only expressed in Epithelial (Fig. 6C-D).

IHC images corresponding to CARD11, CSPG4 and MXRA8 were retrieved and obtained from the HPA database (Fig. 6E). The results suggested that there was no significant difference in the expression of CSPG4 between BLCA tissues and normal tissues; MXRA8 was moderately and highly expressed in BLCA tissues, but its expression level was lower in normal tissues; CARD11 was also up-regulated in BLCA tissues, but the overall expression level was lower than MXRA8, which was consistent with the gene expression characteristics in single cell dataset analysis. Through a review of relevant literature, we found that CSPG4 is expressed at low levels in BLCA, while MXRA8 is highly expressed in prostate cancer, but it has not been further investigated in BLCA [22]. Therefore, we selected MXRA8 for further in vitro validation.

# In vitro validation

In order to systematically verify the expression and function of MXRA8 in BLCA, we collected 10 pairs of BLCA tissues and adjacent normal tissues, and detected its mRNA and protein expression levels by RT-qPCR and WB. The results showed that both the mRNA and protein levels of MXRA8 were significantly elevated in BLCA tissues (Fig.  7A-C). Notably, MXRA8 protein expression was not uniformly elevated across all BLCA samples in the WB analysis, suggesting inter-tumoral heterogeneity. Consistent with this observation, single-cell RNAseq analysis indicated that MXRA8 is mainly enriched in fibroblasts and myofibroblasts, implying that differences in stromal composition may influence MXRA8 protein levels detected by bulk WB.

Subsequently, we designed specific siRNAs (si-MXRA8-1 and si-MXRA8-2) and negative control siRNA (NC siRNA) for MXRA8 and transfected them into human BLCA T24 and BIU cell lines. The knockdown efficiency was verified by RT-qPCR. The results showed that si-MXRA8 -1 and si-MXRA8 -2 could effectively

down-regulate the expression level of MXRA8 in T24 and BIU cell lines (Fig. 7D-F).

To investigate the effect of MXRA8 on the malignant biological behavior of BLCA, we performed functional experiments: colony formation assay and EDU proliferation assay. The results showed that down-regulation of MXRA8 expression had a significant impact on the proliferation ability of T24 and BIU cells (Fig. 7G-I). The results of wound healing and Transwell experiments showed that the migration and invasion ability of T24 and BIU cells were significantly reduced after knockdown of MXRA8 compared with negative control group (Fig. 7J-L).

In conclusion, the results of in vitro cell experiments suggest that core PRGs (MXRA8) are abnormally expressed in BLCA tissues and participate in tumor progression by promoting proliferation, migration and invasion of BLCA cells, providing experimental evidence that MXRA8 may serve as a potential therapeutic target for BLCA.

# Discussion

BLCA remains a major clinical challenge due to its high heterogeneity, high recurrence rate, and poor prognosis of muscle-invasive subtypes [23, 24]. Global data show that it has the highest incidence of malignant tumors in the urinary system, with a 5-year survival rate of less than $5 0 \%$ for patients with muscular invasion [25], requiring precise prognostic tools and novel therapeutic targets. Among PTMs, palmitoylation is a dynamically reversible lipid modification that regulates protein function through palmitoyltransferase (ZDHHC family) and deacylase (APT1/APT2) and has been shown to participate in cell proliferation, migration and immune escape in a variety of tumors [26, 27]. However, the systemic role of PRGs in BLCA remains unclear. In this study, we comprehensively analyzed the expression patterns and regulatory network of PRGs in BLCA, using multi-omics integration and in vitro experiments, and established a clinically applicable prognostic model. MXRA8 was identified as a key carcinogenic target, providing new insights into the molecular mechanism and individualized treatment of BLCA.

One of the core findings of this study is the completion of double-layer molecular typing. Two PRGs molecular subtypes (PRG subtype A and PRG subtype B) were identified. Prognostic-related DEGs were further screened based on DEGs between PRG subtypes. Two gene- subtypes A and B were constructed by

![](images/cc9d14d4712cf915cc056f40643d697a995ae70248c9ccee7e3386012bdc2a31.jpg)  
A

![](images/7af3c3ada7371f8ffa3065e8d66a31441b3d01b441d3463e809abe1457b16a44.jpg)

![](images/998cdd6f03fc55b5fe2d44b765146e96527e6f9c92ee5d9afa2ab0d772598815.jpg)  
B

![](images/8fc78e2fc3d220510e26988995ceae53a863738555f584e2f78fb01e375cf21f.jpg)  
C

![](images/4b9bb7ce97158b8884eb284431723069a4af4e189c95dba8532ab3c174739afe.jpg)

![](images/2c28c5d8e493f88a23d7f86f32fe150289a0b745575633496c2c4f2876e07a1f.jpg)

![](images/5d5094ee2981caa938398bb1a9dc545895be144669bd5304d81f5da0067c0db8.jpg)  
D

![](images/98def18ba0a126aefcd4bca844a966fd2a42c9e9fdf2d71a992eb1c60737229b.jpg)  
E   
Fig. 6 IHC difference and single cell analysis. A BLCA Single Cell Dataset (GSE130001) Cell Type Classification. B Statistics of different cell types. C Expression of CARD11, CSPG4 and MXRA8 in the BLCA Single Cell Dataset (GSE130001). D Expression of CARD11, CSPG4 and MXRA8 in different cell types. E IHC differences of CARD11, CSPG4 and MXRA8 in tumor and normal tissues

consensus clustering. The two-layer subtypes exhibited significant clinical and biological differences. PRG subtype A, associated with poor prognosis, was enriched in immune-related pathways (such as complement and coagulation cascades and cell adhesion molecules cams) and has higher levels of immune cell infiltration; PRGs- subtype B is dominated by metabolic pathways (such as N-glycan biosynthesis and inositol phosphate metabolism). This classification is highly consistent with the known “immune-metabolic” dichotomous subtype characteristics of BLCA, further confirming the functional conservation of tumor subtypes [28]. Based on this, 461 prognostic-related DEGs were selected from 1470 DEGs among PRG subtypes by univariate Cox analysis. Gene subtypes had

significant difference in OS. Gene subtype B had better prognosis and was closely related to clinical characteristics such as age, sex, TNM stage and expression pattern of PRGs. These results further confirm the central role of palmitoylation-related molecular signatures in regulating BLCA heterogeneity. To assess the relevance of PRG subtypes, we compared them with established BLCA molecular classifications, such as basal and luminal subtypes. The immune-enriched PRG subtype A partially overlaps with basal-like tumors, characterized by high immune infiltration, whereas the metabolism-enriched PRG subtype B resembles luminal-like tumors, with lower immune infiltration and increased metabolic activity. These findings indicate that PRG classification captures immunometabolic

![](images/5fceec6a7387d3fcf33fd9c7ada4b43bcd45b2b9517f971a76492dc85eae82ca.jpg)  
A

![](images/c002e361195b68487ba79d73cfcc22d4a75ed38a532d1401bb3c5ac42384e377.jpg)  
B

![](images/0c2a07e622f0c7b8b0686a24b2be190ec6bc0138a4459385bef5a7e5acc09f27.jpg)  
C

![](images/c0ce6d257e58309cb253efb0c1a9fce415e0b82cbfdf30b56ffaee2eab5d9420.jpg)  
D

![](images/f65401f1a014ae1a8b4891641c2c8c0e866e1766077fc42a7746590b464c733a.jpg)  
E   
F

![](images/11a0088707a73277f071c8d9acbec461e291baeb0671e59bba052c5d216521dc.jpg)

![](images/4c406f23a439faf4f475f76c62006f774a80158f50fddcf2cd5cc9407fe24065.jpg)  
G

![](images/b000624590c8dd44b5a168b9882d880eeeb5c4e807925eb5375e80aea9a63669.jpg)  
H

![](images/a57005c2a3e771e7a003702f2cdd122c18f1b276216732368d049c1fd037dd3d.jpg)

![](images/8cd46b109ad75737353810c22e837e55bc2f8bcc8ec4e8a46d13f84129936408.jpg)

![](images/25d7a733e5b7a17abfbba50aa3777e3d14cd761130e654f18d3689683cb2aff3.jpg)

![](images/c5f952bfe4d1394e3c5ae9757a8b93413b46e684eda0428ae826f72b454d8916.jpg)  
K

![](images/1a965c2535fdafd9b07e7783cac42c19389ae73a961d29df7ac3c85de135923d.jpg)  
L

![](images/6bf68fe8d044c61b88c13c48be565bb2bd43fe071af7852821a85a401d933fd9.jpg)

![](images/73f4f52bc258653fa4e85403cff9cbf5f5cdeec6973b23ae3811a61adea9ae1c.jpg)

![](images/1dd3f9b04a35c089d6bed89dd53441f3ff1dcdef79ac947d41b329fdf2b875ad.jpg)  
Fig. 7 In vitro functional validation of MXRA8. A PCR was used to detect MXRA8 mRNA expression in 10 pairs of BLCA tissues. B-C MXRA8 was expressed in 10 pairs of BLCA tissues. D Knockout efficiency of siRNA in T24 and BIU cell lines. E-F Knockdown effect of MXRA8 in T24 and BIU cell lines. G Colony formation experiments. H-I EDU experiment. J-K Wound healing experiments. L Transwell experiment. $^ { \varkappa } \mathsf { P } < 0 . 0 5$ , $\mathsf { \Psi } ^ { \ast \ast } \mathsf { P } < 0 . 0 1$ , $\texttt { \textbf { * * * p } } < 0 . 0 0 1$

features complementary to traditional subtypes, providing insights into tumor heterogeneity and potential guidance for subtype-specific therapies. g YF

Previous studies have shown that palmitoylation can affect the membrane expression of immune checkpoint molecules such as PD-L1 by regulating their ubiquitination stability and shape the immunosuppressive microenvironment [29]. In this study, PRG subtype A broadly enriched immune pathways may promote the infiltration of immunosuppressive cells such as Tregs and Macrophages M2 by enhancing palmitoylation modifications of these molecules. Notably, our immune infiltration analysis showed that high-risk tumors were enriched with immunosuppressive immune cells, particularly M2 macrophages and Tregs. Previous studies have demonstrated that these cell populations can impair the efficacy of immune checkpoint inhibitors (ICIs) by suppressing cytotoxic T-cell activation and promoting immune tolerance, which may partially explain the limited response rates of immunotherapy in BLCA [30, 31]. Although high-risk tumors exhibited higher ImmuneScore and StromalScore, the predominance of suppressive immune subsets suggests an “immune-infiltrated but immunosuppressed” tumor microenvironment. Given that palmitoylation has been reported to regulate immune checkpoint signaling and immune cell function, our findings indicate that palmitoylation-related genes, especially MXRA8, may contribute to primary resistance to ICIs by shaping an immunosuppressive stromal–immune niche in BLCA [32]. This finding is consistent with Wu et al.‘s conclusion that palmitoylation regulates immune escape in BLCA [33]. In addition, abnormal activation of the PRG subtype B-enriched N-glycan biosynthetic pathway has been shown to be associated with low invasiveness of bladder cancer, and palmitoylation may be involved in the regulation of this pathway by regulating the membrane localization of glycosyltransferase, providing a potential mechanism for the difference in prognosis of PRG subtypes [34].

Another important contribution was the construction and validation of a PRGs risk score model containing nine genes (SERINC5, CARD11, PPL, FAM3D, MXRA8, CSPG4, IGFBP3, TSPAN8 and SERPINB7). Current prognostic models of BLCA are mostly based on single molecular types (such as lncRNA, methylation sites) [35, 36]. However, this study focuses on palmitoylation, a key PTMs, integrating multi-dimensional functionrelated genes, with the advantage of taking into account molecular modification status, TME characteristics and drug sensitivity prediction at the same time. The model exhibited robust prognostic performance in the TCGA and GEO datasets, with areas under the ROC curves for predicting 1-, 3-, and 5-year OS all exceeding 0.7, outperforming traditional clinicopathological parameters.

It should be noted that the nomogram of PRGs-score integrated with age, gender, TNM stage. The calibration curve shows that the predicted value is highly consistent with the actual survival, providing clinicians with more accurate individualized survival assessment tools and meeting the unmet demand for “highly interpretable and practical” prognostic tools for BLCA [25]. In the present study, patients were dichotomized using a median-based PRGs-score cut-off to ensure robustness and reproducibility, while future prospective and multicenter studies will be required to optimize clinically applicable thresholds. Moreover, given that the PRGs-score is derived from a limited number of genes, it may facilitate future development of standardized clinical assays, such as qPCR- or targeted RNA-based platforms, using routine tumor specimens.

In addition, drug sensitivity analysis showed that lowrisk patients had lower IC50 for gemcitabine, cisplatin, and oxaliplatin. This is consistent with Liu’s mechanism that “abnormal palmitoylation can lead to changes in the function of chemotherapeutic drug targets such as DNA repair proteins”, suggesting that PRGs-score can indirectly predict chemotherapy response by reflecting the level of palmitoylation modification of tumor cells, providing molecular basis for individualized selection of clinical chemotherapy regimens [37].

This study systematically demonstrates the central role of MXRA8 as a key oncogenic PRG in BLCA. Multi-layer verification using RT-qPCR, Western blotting, and IHC revealed that MXRA8 mRNA and protein levels were significantly upregulated in BLCA tissues compared with normal bladder tissues. Single-cell RNA sequencing further indicated that MXRA8 is predominantly expressed in fibroblasts and myofibroblasts, the core components of the tumor microenvironment (TME) that regulate extracellular matrix (ECM) remodeling and promote tumor invasion and metastasis [38, 39]. As a transmembrane glycoprotein, the membrane localization and stability of MXRA8 are dependent on palmitoylation modification, which has been reported to regulate membrane localization and signal transduction efficiency of TGF- $\cdot \beta$ receptors [40, 41] .

Based on these observations, we propose a dual role for MXRA8 in BLCA progression. First, its high expression in TME stromal cells suggests a role in stromal–tumor crosstalk, enhancing TGF- $\beta$ signaling, promoting fibroblast-to-myofibroblast transformation, accelerating ECM remodeling, and mediating cytokine-dependent communication with cancer cells. Second, functional experiments in BLCA cell lines (T24 and BIU) demonstrated that MXRA8 directly promotes proliferation, migration, and invasion, indicating a cell-autonomous effect. Together, these findings suggest that MXRA8 contributes to BLCA progression

through both stromal-mediated mechanisms and intrinsic effects within tumor cells, highlighting the need for future studies to dissect the relative contributions of these two modes of action.

Functional knockdown experiments further confirmed that MXRA8 depletion significantly inhibits proliferation, migration, and invasion of BLCA cells. This pleiotropic effect differs from that of DCBLD2, a plasmalemma tension-related gene that primarily affects tumor migration, and is consistent with observed inhibition of the PI3K/AKT pathway [42]. MXRA8 may exert pleiotropic effects by influencing cell-autonomous functions, such as proliferation and invasion, as well as matrixmediated processes, including ECM remodeling and cytokine signaling. The detailed mechanisms underlying these effects, including the specific palmitoylation sites, regulatory enzymes, and downstream pathways, remain to be elucidated through additional experiments such as site-directed mutagenesis, co-immunoprecipitation, and mass spectrometry.

This study system integrates transcriptomics, mutomics, single-cell RNA sequencing data and clinical datasets. Through the complete analysis chain of “differential expression-PRG subtypes- gene subtypes -modeling-validation”, the regulatory role of palmitoylation was revealed step by step to ensure the reliability of the research conclusions. Through bioinformatics tools such as HPA and TISCH and in vitro experiments such as RT-qPCR, WB and functional assay, the core gene MXRA8 was verified from the “tissue-cell-molecule” three levels, which improved the transformation relevance of the research results. This study comprehensively analyzed the association of PRGs with TME immune cell infiltration, TMB and drug sensitivity, and constructed a regulatory network of “palmitoylation-bilayer molecular subtype-TMEtherapeutic response”, providing a holistic view of the role of palmitoylation in BLCA.

However, this study has several limitations. First, it was a retrospective analysis based on public databases and 10 pairs of clinical tissues, which may introduce selection bias and lacked stratification by pathological subtype. In addition, the number of normal samples in TCGA was low $( n = 1 9 )$ was unspecified, which may limit the robustness of differential expression analysis for PRGs. Furthermore, the experimental validation sample size was relatively small, and potential confounding factors in tumor microenvironment analyses—such as spatial heterogeneity, prior treatments, and patient comorbidities—could have influenced the observed associations. In the future, multi-center, large-sample prospective studies, combined with liquid biopsy techniques such as urine exosomes, are needed to verify the non-invasive predictive value of PRGs-scores. Second, although

the carcinogenic effect of MXRA8 was confirmed, its palmitoylation modification site, regulatory enzyme, and downstream pathway were not identified. Further investigations can be conducted through palmitoylation modification omics, ZDHHC family silencing, and PI3K inhibitor intervention. Third, 30 PRGs were screened based on literature and MSigDB, which may miss novel key genes. Future studies integrating more comprehensive multi-omics data—including transcriptomics, palmitoylation modification omics, and proteomics—could identify additional PRGs relevant to BLCA. Finally, the association between PRGs-score and immunotherapy response was not investigated, and its predictive value should be further validated in cohorts receiving immune checkpoint inhibitor therapy.

# Conclusion

In this study, we systematically analyzed the expression characteristics of PRGs in BLCA for the first time, completed the double-layer typing of PRG subtypes and gene subtypes, constructed a prognostic model based on PRGs, and identified MXRA8 as a potential therapeutic target by clinical tissue verification and cell function experiments. Studies have confirmed that palmitoylation is involved in BLCA progression by regulating molecular subtypes, TME and drug sensitivity, providing new ideas for accurate disease typing, prognostic assessment and therapeutic target development. Targeting MXRA8 or its associated palmitoylation pathway may improve patient outcomes, and PRGs risk score models could serve as practical tools to guide individualized clinical treatment decisions.

# Abbreviations

PRGs Palmitoylation-related genes

BLCA Bladder cancer

TCGA The Cancer Genome Atlas

DEGs Differentially expressed genes

LASSO Least absolute shrinkage and selection operator

TISCH Tumor Immune Single-cell Hub

RT-qPCR Reverse Transcription Quantitative Polymerase Chain Reaction

NMIBC Non-muscle-invasive bladder cancer

MIBC Muscle-invasive bladder cancer

TURBT Transurethral resection of bladder tumor

PTMs Post-translational modifications

TME Tumor microenvironment

TAMs Tumor-associated macrophages

GEO Gene Expression Omnibus

MSigDB Molecular Signatures Database

CDF Cumulative distribution function

TICs Tumor-infiltrating immune cells

GSEA Gene Set Enrichment Analysis

ROC Receiver operating characteristics

K-M Kaplan-Meier

GDSC2 Genomics of Drug Sensitivity in Cancer 2

$1 \mathsf { C } _ { - 5 0 }$ Half-maximal inhibitory concentration

FBS Fetal bovine serum

ECM Extracellular matrix

# Supplementary Information

The online version contains supplementary material available at https://doi.or g/10.1186/s12894-026-02046-z.

Supplementary Material 1.

Supplementary Material 2.

Supplementary Material 3.

Supplementary Material 4.

Supplementary Material 5.

Supplementary Material 6.

Supplementary Material 7.

Supplementary Material 8.

# Acknowledgements

We would like to express our sincere gratitude for the valuable data provided by these public databases.

# Authors’ contributions

ZW: Protocol, Data collection, Data analysis, Manuscript writing; MH: Protocol, Data collection, Data analysis, Manuscript writing; TH: Protocol, Manuscript writing; YX: Protocol, Data collection; JD: Data analysis; DS: Protocol, Data analysis; HW: Protocol, Data collection, Data analysis, Manuscript writing. All authors read and approved the final manuscript.

#

This study was supported by Science and Technology Program Fund of Health Committee of Jiangxi Province (202210361) and Clinical Research Cultivation Program of First Clinical Hospital of Nanchang University (YFYLCYJPY202313). No additional external funding was received for this study.

# Data availability

Data analyzed by the present study can be gained from TCGA (https://portal.g dc.cancer.gov/) databases (Under accession: TCGA-BLCA) and GEO (http://ww w.ncbi.nlm.nih.gov/geo/) (Under accession: GSE13507).

# Declarations

# Ethics approval and consent to participate

All organizations included in this study obtained ethical approval from the Ethics Committee of the Affiliated Hospital of Chengde Medical University Approval ID: CYFYLL2025393). All patients signed informed consent forms. This study followed the Declaration of Helsinki.

# Consent for publication

All authors have granted their consent for its publication.

# Competing interests

The authors declare no competing interests.

Received: 12 November 2025 / Accepted: 2 January 2026

Published online: 08 January 2026

# References

1. Sung H, Ferlay J, Siegel RL, et al. Global cancer statistics 2020: GLOBOCAN estimates of incidence and mortality worldwide for 36 cancers in 185 countries. CA Cancer J Clin. 2021;71(3):209–49. https://doi.org/10.3322/caac.21660.   
2. Babjuk M, Burger M, Compérat EM et al. European Association of Urology Guidelines on Non-muscle-invasive Bladder Cancer (TaT1 and Carcinoma In Situ) – 2019 Update. Eur Urol, (2019). 76(5): pp. 639–657 https://doi.org/10.1016/j.e ururo.2019.08.016.   
3. Alfred Witjes J, Max Bruins H, Carrión A, et al. European association of urology guidelines on Muscle-invasive and metastatic bladder cancer: summary of

the 2023 guidelines. Eur Urol. 2024;85(1):17–31. https://doi.org/10.1016/j.euru ro.2023.08.016.   
4. Lenis AT, Lec PM, Chamie K, et al. Bladder Cancer: Rev Jama. 2020;324(19):1980–91. https://doi.org/10.1001/jama.2020.17598.   
5. Walsh CT, Garneau-Tsodikova S, Gatto GJ Jr. Protein posttranslational modifications: the chemistry of proteome diversifications. Angew Chem Int Ed Engl. 2005;44(45):7342–72. https://doi.org/10.1002/anie.200501023.   
6. Linder ME, Deschenes RJ. Palmitoylation: policing protein stability and traffic. Nat Rev Mol Cell Biol. 2007;8(1):74–84. https://doi.org/10.1038/nrm2084.   
7. Blanc M, David F, Abrami L, et al. SwissPalm: protein palmitoylation database. F1000Res. 2015;4:261. https://doi.org/10.12688/f1000research.6464.1.   
8. Lu Q, Wu J, Yu X, et al. Palmitoylation in cancer: decoding its roles in signal transduction, tumor immunity, and emerging therapeutic opportunities. Front Immunol. 2025;16:1640016. https://doi.org/10.3389/​f​​i​mmu.2025.16400 16.   
9. Ko PJ, Dixon SJ. Protein palmitoylation and cancer. EMBO Rep. 2018;1019. http s://doi.org/10.15252/embr.201846666.   
10. Swarthout JT, Lobo S, Farh L, et al. DHHC9 and GCP16 constitute a human protein fatty acyltransferase with specificity for H- and N-Ras. J Biol Chem. 2005;280(35):31141–8. https://doi.org/10.1074/jbc.M504113200.   
11. Brunner RM, Srikanchai T, Murani E, et al. Genes with expression levels correlating to drip loss prove association of their polymorphism with water holding capacity of pork. Mol Biol Rep. 2012;39(1):97–107. https://doi.org/10. 1007/s11033-011-0714-5.   
12. Koll FJ, Banek S, Kluth L, et al. Tumor-associated macrophages and Tregs influence and represent immune cell infiltration of muscle-invasive bladder cancer and predict prognosis. J Transl Med. 2023;21(1):124. https://doi.org/10. 1186/s12967-023-03949-3.   
13. Shi X, Zhao X, He Y, et al. Posttranslational remodeling micelle reverses cell-surface and Exosomal PD-L1 immunosuppression in tumors resistant to PD-L1 antibody therapy. J Control Release. 2025;384:113961. https://doi.org/1 0.1016/j.jconrel.2025.113961.   
14. Liu Z, Liu C, Xiao M, et al. Bioinformatics analysis of the prognostic and biological significance of ZDHHC-Protein acyltransferases in kidney renal clear cell carcinoma. Front Oncol. 2020;10:565414. https://doi.org/10.3389/fonc.20 20.565414.   
15. Li M, Zhang L, Chen CW. Diverse roles of protein palmitoylation in cancer Progression, Immunity, Stemness, and beyond. Cells; 2023. p. 12. 18https://do i.org/10.3390/cells12182209.   
16. Feng R, Cheng D, Chen X, et al. Identification and validation of palmitoylation metabolism-related signature for liver hepatocellular carcinoma. Biochem Biophys Res Commun. 2024;692:149325. https://doi.org/10.1016/j.bbrc.2023. 149325.   
17. Kong Y, Liu Y, Li X, et al. Palmitoylation landscapes across human cancers reveal a role of palmitoylation in tumorigenesis. J Transl Med. 2023;21(1):826. https://doi.org/10.1186/s12967-023-04611-8.   
18. Chen Y, Li Y, Wu L. Protein S-palmitoylation modification: implications in tumor and tumor immune microenvironment. Front Immunol. 2024;15:1337478. https://doi.org/10.3389/​f​​i​mmu.2024.1337478.   
19. Subramanian A, Tamayo P, Mootha VK, et al. Gene set enrichment analysis: a knowledge-based approach for interpreting genome-wide expression profiles. Proc Natl Acad Sci U S A. 2005;102(43):15545–50. https://doi.org/10.1 073/pnas.0506580102.   
20. Dai H, Wang X, Wu Q, et al. Integrating genetic crosstalk between atherosclerosis and lung adenocarcinoma to advance precision diagnosis and treatment. Cell Div. 2025;20(1):27. https://doi.org/10.1186/s13008-025-00172-y.   
21. Dai H, Zhang X, Zhao Y, et al. ADME gene-driven prognostic model for bladder cancer: a breakthrough in predicting survival and personalized treatment. Hereditas. 2025;162(1):42. https://doi.org/10.1186/s41065-025-00409-4.   
22. Miao M, Song Y, Jin M, et al. Single-cell RNA combined with bulk RNA analysis to explore oxidative stress and energy metabolism factors and found a new prostate cancer oncogene MXRA8. Aging. 2024;16(5):4469–502. https://doi.or g/10.18632/aging.205599.   
23. Neoadjuvant chemotherapy in invasive bladder cancer: update of a systematic review and meta-analysis of individual patient data advanced bladder cancer (ABC) meta-analysis collaboration. Eur Urol. 2005;48(2):202–5. https:// doi.org/10.1016/j.eururo.2005.04.006. discussion 205-6.   
24. Shahid M, Kim M, Jin P, et al. S-Palmitoylation as a functional regulator of proteins associated with cisplatin resistance in bladder cancer. Int J Biol Sci. 2020;16(14):2490–505. https://doi.org/10.7150/ijbs.45640.   
25. Kaufman DS, Shipley WU, Feldman AS. Bladder Cancer Lancet. 2009;374(9685):239–49. https://doi.org/10.1016/s0140-6736(09)60491-8.

26. Xiu C, Ji K, Zhao G, et al. The emerging role of palmitoyl acyltransferase zDHHC5 in health and disease: A review. Int J Biol Macromol. 2025;330(Pt 4):148281. https://doi.org/10.1016/j.ijbiomac.2025.148281.   
27. Cui H, Cai X, Qian Q, et al. ZDHHC11-mediated AXL palmitoylation promotes osimertinib resistance in non-small-cell lung cancer. Proc Natl Acad Sci U S A. 2025;122(44):e. https://doi.org/10.1073/pnas.2502778122.   
28. Meng L, Zhu X, Ji X, et al. Advances in the immunological microenvironment and immunotherapy of bladder cancer. Front Immunol. 2025;16:1609871. htt ps://doi.org/10.3389/​f​​i​mmu.2025.1609871.   
29. Shi YY, Fan G, Tan R, et al. Treating ICB-resistant cancer by inhibiting PD-L1 via DHHC3 degradation induced by cell penetrating peptide-induced chimera conjugates. Cell Death Dis. 2024;15(9):701. https://doi.org/10.1038/s41419-02 4-07073-y.   
30. Alsaafeen BH, Ali BR, Elkord E. Resistance mechanisms to immune checkpoint inhibitors: updated insights. Mol Cancer. 2025;24(1):20. https://doi.org/10.118 6/s12943-024-02212-7.   
31. Dai H, Yu Z, Zhao Y, et al. Integrating machine learning models with multiomics analysis to Decipher the prognostic significance of mitotic catastrophe heterogeneity in bladder cancer. Biol Direct. 2025;20(1):56. https://doi.org/10. 1186/s13062-025-00650-x.   
32. Hu Q, Shi Y, Wang H, et al. Post-translational modifications of immune checkpoints: unlocking new potentials in cancer immunotherapy. Exp Hematol Oncol. 2025;14(1):37. https://doi.org/10.1186/s40164-025-00627-6.   
33. Wu Q, Lv J, Li X. Membrane palmitoylated protein MPP1 inhibits immune escape by regulating the USP12/ CCL5 axis in urothelial carcinoma. Int Immunopharmacol. 2025;146:113802. https://doi.org/10.1016/j.intimp.2024.11380 2.   
34. Yang G, Tan Z, Lu W, et al. Quantitative glycome analysis of N-glycan patterns in bladder cancer vs normal bladder cells using an integrated strategy. J Proteome Res. 2015;14(2):639–53. https://doi.org/10.1021/pr5006026.   
35. Puia D, Ivănuță M, Pricop C. DNA methylation in bladder cancer: diagnostic and therapeutic Perspectives-A narrative review. Int J Mol Sci. 2025;26(15). htt ps://doi.org/10.3390/ijms26157507.

36. Shan L, Liu W, Zhan Y. Retraction Note: LncRNA HAND2-AS1 exerts antioncogenic effects on bladder cancer via restoration of RARB as a sponge of microRNA-146. Cancer Cell Int. 2025;25(1):298. https://doi.org/10.1186/s1293 5-025-03936-2.   
37. Liu Z, Wang H, Han Y, et al. ZDHHC20-mediated S-palmitoylation of KAP1/ TRIM28 promotes DNA damage repair. Oncogene. 2025. https://doi.org/10.10 38/s41388-025-03604-9.   
38. Chimenti I, Pagano F, Cozzolino C, et al. The role of cardiac fibroblast heterogeneity in myocardial fibrosis and its novel therapeutic potential. Int J Mol Sci. 2025;1226. https://doi.org/10.3390/ijms26125882.   
39. Zhuang J, Lu $\mathrm { \Delta Q }$ Shen B, et al. TGFβ1 secreted by cancer-associated fibroblasts induces epithelial-mesenchymal transition of bladder cancer cells through lncRNA-ZEB2NAT. Sci Rep. 2015;5:11924. https://doi.org/10.1038/srep11924.   
40. Zhao S, Yang Y, Li H, et al. Protein palmitoylation: A potential therapeutic target in cardiovascular diseases. Acta Pharm Sin B. 2025;15(10):5127–44. http s://doi.org/10.1016/j.apsb.2025.07.041.   
41. Li W, Li W, Zou L, et al. Membrane targeting of inhibitory Smads through palmitoylation controls TGF-β/BMP signaling. Proc Natl Acad Sci U S A. 2017;114(50):13206–11. https://doi.org/10.1073/pnas.1710540114.   
42. Wang Z, Li S, Zheng F, et al. Construction and validation of prognosis and treatment outcome models based on plasma membrane tension characteristics in bladder cancer. PeerJ. 2025;13:e. https://doi.org/10.7717/peerj.18816.

# Publisher’s Note

Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional affiliations.