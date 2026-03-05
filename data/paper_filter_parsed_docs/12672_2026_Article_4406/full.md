# RESEARCH

# Open Access

# Single-cell profiling of immunogenic cell death in melanoma reveals prognostic signatures and therapeutic targets

![](images/a8f33207ff1562c2e3cfe41d66585d2f59e47b8e19821362a1951b07b4b81a04.jpg)

Jingwen Huang1,2†, Taoxuan Jiang2†, Yiyang Han2 and Chunsheng Yang2*

† Jingwen Huang and Taoxuan Jiang have contributed equally to this work.

*Correspondence: Chunsheng Yang 760020210109@xzhmu.edu.cn 1 Southampton Education School, University of Southampton, Southampton SO17 1BJ, UK 2 Department of Dermatology, The Second People’s Hospital of Huai’an, The Affiliated Huai’an Hospital of Xuzhou Medical University, No.62, Huaihai Road, Huai’an 223002, China

# Abstract

Background Cutaneous melanoma is one of the most aggressive forms of skin cancer, marked by rapid progression, early metastasis, and high resistance to conventional therapies. Although targeted therapies and immune checkpoint blockade have improved patient outcomes, many still relapse or fail to respond. This underscores the need for novel biomarkers to refine risk stratification and predict therapeutic responses. Immunogenic cell death (ICD) is a critical process linking tumor cell death to immune activation, which could enhance melanoma treatment responses.

Objective This study investigates the role of ICD in melanoma by integrating bulk transcriptomic data with single-cell RNA sequencing (scRNA-seq) to develop a prognostic model based on ICD, and to explore its clinical relevance.

Methods Bulk transcriptomic data were sourced from TCGA and GEO, while singlecell RNA-seq data were obtained from GSE215120. ICD-related genes were curated from the literature, and ICD scores were calculated using ssGSEA and GSVA. Machine learning algorithms were used to construct and validate a prognostic model. Immune infiltration and tumor microenvironment (TME) were analyzed to assess the relationship between ICD activity and immune responses.

Results High ICD scores correlated with poor prognosis, and ICD activity was predominantly observed in stromal and myeloid cells. MYO10, identified as a key gene in the ICD signature, was associated with immune evasion and poor clinical outcomes. The ICD-based risk score (ICDRS) demonstrated superior prognostic power in multiple melanoma cohorts and reflected immune activation and TME characteristics.

Conclusion The ICDRS, incorporating MYO10, provides a robust prognostic tool for melanoma and highlights MYO10 as a potential therapeutic target for improving immune responses in melanoma therapy.

Keywords Cutaneous melanoma, Immunogenic cell death, Single cell, MYO10, Immune microenvironment

![](images/003f3b6dd6ef786f679b9623d3134e9e3d5a28624c7c1b50800d5c753748b694.jpg)

# Discover

© The Author(s) 2026. Open Access This article is licensed under a Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International License, which permits any non-commercial use, sharing, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if you modified the licensed material. You do not have permission under this licence to share adapted material derived from this article or parts of it. The images or other third party material in this article are included in the article’s Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creativecommons.org/licens es/by-nc-nd/4.0/.

# 1 Introduction

Cutaneous melanoma is one of the most aggressive forms of skin cancer, characterized by rapid progression, early metastasis, and frequent resistance to conventional therapies [1–3]. Although targeted therapy and immune checkpoint blockade have revolutionized the treatment landscape and significantly improved outcomes for a subset of patients, many individuals still experience relapse or fail to respond [4]. This highlights an urgent need for novel biomarkers that can refine risk stratification, predict therapeutic benefit, and reveal new therapeutic targets. In particular, understanding how tumor-intrinsic programs shape the immune microenvironment is crucial for improving the efficacy and durability of immunotherapy in melanoma.

Immunogenic cell death (ICD) has emerged as a central concept linking tumor cell demise to the induction of effective anti-tumor immunity [5]. Unlike non-immunogenic forms of cell death, ICD is accompanied by the release and exposure of damage-associated molecular patterns that promote antigen presentation, dendritic cell activation, and cytotoxic T cell priming [6]. Therapies capable of inducing ICD can therefore convert poorly immunogenic tumors into lesions that are more susceptible to immune attack [7]. However, the molecular landscape of ICD in melanoma, and its relationship with prognosis and response to therapy, remains incompletely defined. Most existing studies rely on bulk transcriptomic data, which obscure the cellular heterogeneity of the tumor microenvironment and do not capture cell type–specific ICD-related programs.

Single-cell RNA sequencing (scRNA-seq) offers a powerful solution to this limitation by enabling high-resolution profiling of distinct malignant and immune cell populations within individual tumors [8]. Through scRNA-seq, it is possible to map ICD-related signatures to specific cell subsets, delineate their functional states, and characterize the interactions between tumor cells and the surrounding immune milieu [9]. Yet, a systematic integration of ICD biology with single-cell data and large-scale prognostic modeling in melanoma has been lacking. At the same time, the rapid growth of publicly available cohorts and high-dimensional omics data calls for rigorous methodological frameworks that leverage modern machine learning to identify robust prognostic markers.

In this study, we comprehensively investigated the role of ICD in melanoma by integrating bulk transcriptomic datasets with scRNA-seq data. We first curated a set of ICD-related genes and used them to characterize molecular subtypes, immune infiltration patterns, and clinical outcomes in melanoma patients. To construct a robust and generalizable ICD-related prognostic model, we systematically evaluated 101 different machine learning strategies, encompassing a broad spectrum of algorithms and combinations. This exhaustive approach allowed us to identify an optimal model with superior performance and stability across multiple independent cohorts, reducing the risk of overfitting and enhancing clinical applicability.

By projecting our prognostic model onto single-cell datasets, we further deconvoluted the cellular architecture underlying ICD-associated risk. This analysis enabled us to pinpoint the specific tumor and immune cell populations that carry high-risk transcriptional programs and to explore how these programs correlate with immunosuppressive features of the microenvironment. Notably, our multi-layered analyses converged on the unconventional myosin MYO10 as a pivotal gene in the prognostic signature. MYO10, a motor protein involved in cytoskeletal organization and cell motility, emerged as a key node linking malignant cell behavior, immune landscape remodeling, and unfavorable

clinical outcomes [10]. Elevated MYO10 expression was associated with more aggressive tumor phenotypes and a microenvironment less permissive to effective anti-tumor immunity.

Overall, our work provides an integrated view of ICD in melanoma spanning bulk cohorts, single-cell resolution, and machine learning–based risk modeling. By establishing an ICD-related prognostic signature and identifying MYO10 as a core gene within this model, we offer new insights into the mechanisms connecting tumor cell–intrinsic programs, immunogenic cell death, and the immune microenvironment. These findings suggest that MYO10 and the ICD-associated signature may serve as valuable biomarkers for prognosis and immunotherapy decision-making, as well as promising entry points for the development of novel therapeutic strategies aimed at enhancing tumor immunogenicity in melanoma.

# 2 Methods

# 2.1 Bulk transcriptomic datasets

RNA-seq data of skin cutaneous melanoma (SKCM) and corresponding clinical information were obtained from The Cancer Genome Atlas (TCGA-SKCM) portal. Only samples with complete survival information and gene expression profiles were retained. Raw FPKM values were transformed to TPM and log2-transformed before analysis.

Independent external validation cohorts were collected from the Gene Expression Omnibus (GEO) database, including GSE19234, GSE22153, GSE53118, GSE54467, GSE59455, GSE65904 and additional melanoma cohorts used for single-gene validation of MYO10 [11–16]. For microarray datasets, probe IDs were mapped to official gene symbols according to the corresponding platform annotation files. When multiple probes mapped to the same gene, their average expression was used. All microarray data were log2-transformed and quantile-normalized. When multiple cohorts were combined, batch effects were adjusted using the “ComBat” function in the sva R package.

Clinical and pathological variables, including age at diagnosis, sex, American Joint Committee on Cancer (AJCC) stage, primary versus metastatic status, and available treatment information (e.g., immune checkpoint inhibitor [ICI] therapy, targeted therapy, or no systemic therapy), were extracted from the original annotations for each cohort and harmonized where possible.

# 2.2 Single-cell RNA-seq dataset

Single-cell transcriptomic data of melanoma lesions were downloaded from GEO under accession GSE215120 [17]. Cells with $< 2 0 0$ detected genes, $> 5 \mathrm { , 0 0 0 }$ detected genes, or $> 1 0 \%$ mitochondrial gene counts were excluded. Genes expressed in fewer than three cells were removed. The remaining data were normalized and scaled using the Seurat package (v4.0). When multiple samples were analyzed jointly, potential batch effects among patient samples were mitigated using the Seurat integration workflow (FindIntegrationAnchors and IntegrateData), following the developer’s recommendations. Highly variable genes were identified, and principal component analysis (PCA) was performed followed by Uniform Manifold Approximation and Projection (UMAP) for dimensionality reduction. Cells were clustered using a shared nearest neighbour algorithm with a resolution chosen to match biological granularity. Clusters were annotated into major

cell types (epithelial/malignant, NK/T, endothelial, fibroblast and myeloid cells) based on canonical marker genes and reference-based annotation (e.g., SingleR) as needed.

# 2.3 Definition of immunogenic cell death (ICD)–related genes and scoring

ICD-related genes were retrieved from GeneCards (https://www.genecards.org) by searching the keyword “immunogenic cell death” [18, 19]. All genes annotated as related to immunogenic cell death were downloaded together with their GeneCards “relevance score”. The final ICD-related gene set contained top 100 genes; the complete list is provided in Supplementary Table S1 to enhance transparency and reproducibility.

For bulk RNA-seq and microarray cohorts, an ICD score was calculated for each sample using single-sample gene-set enrichment analysis (ssGSEA) and gene set variation analysis (GSVA). Unless stated otherwise, the ssGSEA-derived score was used for downstream bulk analyses.

For single-cell data, ICD activity at the single-cell level was quantified using five independent algorithms: AUCell, UCell, singscore, ssGSEA and Seurat’s AddModuleScore. Scores from the different methods were scaled and averaged to obtain an integrated ICD-Scoring value for each cell. Cells and samples were dichotomized into ICD_high and ICD_low groups according to the median or an optimal cut-off determined by maximally selected rank statistics (R package survminer).

# 2.4 Cell–cell communication analysis

To infer intercellular communication patterns, we applied a ligand–receptor–based framework to the GSE215120 single-cell data. Known ligand–receptor pairs were collected from published databases, and interactions were evaluated between the major cell types. For each pair of cell types, the number of significant ligand–receptor pairs and the overall interaction strength were calculated. Comparisons were performed between ICD_high and ICD_low groups to determine how ICD activity influenced the connectivity and hierarchy of the tumor microenvironment.

# 2.5 Candidate gene selection

ICD-related genes were first filtered in the TCGA-SKCM cohort using univariate Cox proportional hazards regression for overall survival (OS). Genes with $P { < } 0 . 0 5$ were retained as candidates for model construction.

# 2.6 Machine-learning algorithms and risk-score derivation

To obtain a robust ICD-based prognostic signature, we systematically evaluated 101 different machine-learning strategies, including single algorithms and two-stage combinations of random survival forest (RSF), CoxBoost, elastic net Cox regression with multiple α values, Lasso Cox, ridge Cox, partial least squares Cox (plsRcox), survival support vector machine (survivalSVM), gradient boosting machine (GBM), supervised principal components (SuperPC) and stepwise Cox regression (forward, backward and both directions). All models were implemented in R using corresponding packages (e.g., randomForestSRC, CoxBoost, glmnet, plsRcox, gbm, superpc).

TCGA-SKCM served as the sole training cohort for model development. For each model, we performed k-fold cross-validation $( \mathrm { k } = 1 0 )$ ) within TCGA-SKCM, randomly splitting patients into k approximately equal folds. In each run, k − 1 folds were used for

model fitting and hyperparameter tuning, and the remaining fold was used for validation. This process was repeated k times so that each fold served as the validation set once, and the average Harrell’s concordance index (C-index) across folds was used to assess internal performance. All training, tuning and cross-validation procedures were strictly confined to TCGA-SKCM.

TCGA-SKCM served as the training cohort. For each model, patients were randomly split into internal folds and subjected to cross-validation to estimate Harrell’s concordance index (C-index).

# 2.7 Evaluation and validation of the prognostic model

The fitted models were applied to external GEO cohorts without re-training. For each dataset, the C-index for OS was computed using the survcomp package. The mean C-index across all validation cohorts was used to rank the 101 strategies. After model selection, the final RSF + plsRcox model trained in TCGA-SKCM was frozen and directly applied to the external GEO cohorts (GSE19234, GSE22153, GSE53118, GSE54467, GSE59455 and GSE65904) to calculate ICDRS, without any re-fitting or recalibration of model coefficients.

Patients in each cohort were classified into high- and low-risk groups according to the median ICDRS. Kaplan–Meier survival curves were generated and compared using the log-rank test (R packages survival and survminer). Time-dependent receiver operating characteristic (ROC) curves and the corresponding area under the curve (AUC) at 1, 3 and 5 years were computed using the timeROC package. Principal component analysis based on the expression of ICDRS genes was used to visualize the distribution of highand low-risk patients in each dataset.

# 2.8 Immune infiltration and tumor microenvironment analysis

Relative fractions of tumor-infiltrating immune cells were estimated using seven published deconvolution algorithms: TIMER, CIBERSORT, CIBERSORT-ABS, QUAN-TISEQ, MCPcounter, xCell and EPIC. Default parameters and recommended signature matrices (e.g., LM22 for CIBERSORT) were used. Immune infiltration levels were compared between ICDRS high- and low-risk groups by Wilcoxon rank-sum tests.

The global tumor microenvironment (TME) status was quantified with the ESTI-MATE algorithm, which provides StromalScore, ImmuneScore, ESTIMATEScore (sum of stromal and immune components) and tumor purity. Spearman correlation coefficients between ICDRS and each TME index were calculated.

To characterize specific functional immune states, we compiled gene sets representing each step of the cancer–immunity cycle (antigen release, antigen presentation, T-cell priming/activation, recruitment of effector cells, T-cell infiltration, recognition of cancer cells and killing of cancer cells), as well as an IFN-γ signature and antigen-presenting machinery (APM) activity. ssGSEA was used to compute enrichment scores for each step in each sample. Correlations between ICDRS and these immune signatures were visualized as a “butterfly” plot, in parallel with correlations between ICDRS and DNArepair/proliferation pathways (e.g., cell cycle, DNA replication and various DNA damage-repair modules).

# 2.9 Correlation analysis of genes and identification of MYO10

For selected genes of interest, Pearson or Spearman correlation analyses were performed between gene expression and ICDRS across TCGA-SKCM. Correlation coefficients (r) and false discovery rate (FDR)–adjusted q values were calculated using the Benjamini–Hochberg procedure. Genes with $| \mathbf { r } | > 0 . 4$ and $\mathsf { q } < 0 . 0 5$ were considered strongly associated with ICDRS. Classical immune-activating genes (e.g., IRF1, CD14) were predominantly negatively correlated, whereas several genes showed strong positive correlations. Among these, MYO10 exhibited one of the strongest positive correlations with ICDRS and was therefore selected as the key ICD-related gene for in-depth analysis.

# 2.10 Prognostic analysis of MYO10

The association between MYO10 expression and survival endpoints was evaluated using multiple cohorts. In each dataset, patients were stratified into MYO10-high and MYO10-low groups according to the median expression or an optimal cut-off. Univariate Cox proportional hazards models were fitted for overall survival (OS), diseasespecific survival (DSS), relapse-free survival (RFS) and progression-free survival (PFS) where available. Hazard ratios (HRs) and $9 5 \%$ confidence intervals (CIs) from individual cohorts were visualized in a forest plot.

Kaplan–Meier survival curves were generated to compare high vs. low MYO10 expression in TCGA-SKCM and representative GEO cohorts (e.g., GSE53118, GSE54467). Differences in survival were assessed by log-rank tests.

# 2.11 Functional enrichment analysis related to MYO10

In the TCGA-SKCM cohort, differentially expressed genes (DEGs) between MYO10- high and MYO10-low tumors were identified using the limma package. Genes with |log2 fold change| $> 1$ and $\mathrm { F D R } < 0 . 0 5$ were considered significant. Gene Ontology (GO) enrichment and Kyoto Encyclopedia of Genes and Genomes (KEGG) pathway analyses were conducted using the clusterProfiler package, with $\mathrm { F D R } < 0 . 0 5$ as the significance threshold. Enrichment results were summarized at the biological process, cellular component and molecular function levels, and key immune-related pathways were highlighted.

# 2.12 Prediction of drug sensitivity

To explore the potential impact of MYO10 on therapeutic response, we predicted the sensitivity of melanoma samples to a panel of small-molecule compounds using a ridgeregression framework trained on pharmacogenomic datasets from the Genomics of Drug Sensitivity in Cancer (GDSC) project, following previously described methods. Briefly, gene expression profiles from melanoma cohorts were input into pre-trained models to estimate the half-maximal inhibitory concentration (IC50) for each drug. Predicted IC50 values were compared between MYO10-high and MYO10-low groups using Wilcoxon rank-sum tests. Drugs for which high MYO10 expression corresponded to significantly lower IC50 were considered “high expression indicates sensitivity”, whereas the opposite pattern was interpreted as “high expression indicates resistance”.

# 2.13 Cell culture, MYO10 knockdown and colony formation assay

The human melanoma cell line A375 was obtained from a certified cell bank and cultured in Dulbecco’s Modified Eagle Medium (DMEM) supplemented with $1 0 \%$ fetal bovine serum (FBS) and $1 \%$ penicillin–streptomycin at $3 7 ~ ^ { \circ } \mathrm { C }$ in a humidified incubator with $5 \% \mathrm { C O } _ { 2 }$ $5 \%$ .

Short hairpin RNAs (shRNAs) targeting human MYO10 (sh-MYO10) and a nontargeting control shRNA (sh-control) were cloned into lentiviral vectors. A375 cells were infected with lentivirus in the presence of polybrene and selected with puromycin to generate stable knockdown lines. MYO10 knockdown efficiency was confirmed by quantitative real-time PCR and/or Western blotting.

For colony formation assays, A375 sh-control and sh-MYO10 cells were seeded into 6-well plates at a low density (approximately 400–800 cells per well) and cultured for 10–14 days until visible colonies formed. Colonies were fixed with $4 \%$ paraformaldehyde, stained with $0 . 1 \%$ crystal violet and air-dried. Colonies containing more than $\sim 5 0$ cells were counted under a microscope. The number of colonies per well was compared between groups using Student’s t test.

# 2.14 Statistical analysis

All computational analyses were performed in R software (version 4.x) unless otherwise specified. Continuous variables between two groups were compared using the Wilcoxon rank-sum test or Student’s t test as appropriate; categorical variables were compared using the chi-square or Fisher’s exact test. Correlations were assessed using Pearson or Spearman coefficients. Survival analyses relied on Cox proportional hazards models and Kaplan–Meier curves with log-rank tests. To assess whether ICDRS and MYO10 expression provided prognostic information independent of established clinicopathological factors, multivariable Cox proportional hazards models were additionally fitted in each cohort, including age, sex, AJCC stage and treatment category (when available) as covariates alongside ICDRS or MYO10. Multiple testing was controlled using the Benjamini–Hochberg FDR method, and an adjusted q value $< 0 . 0 5$ (or nominal $P { < } 0 . 0 5$ when applicable) was considered statistically significant.

# 3 Results

# 3.1 Single-cell landscape of immunogenic cell death–related signatures and cell–cell communication patterns in melanoma

At the single-cell level, we first delineated the cellular composition of melanoma lesions (Fig. 1A–B). UMAP embedding identified 14 transcriptional clusters, which were further consolidated into five major compartments, including epithelial (malignant) cells, NK/T cells, endothelial cells, fibroblasts and myeloid cells. Using a curated set of ICD-related genes, we quantified ICD activity in each cell type with five independent scoring algorithms (AUCell, UCell, singscore, ssGSEA and an additive score), which showed highly consistent patterns across methods (Fig. 1C). Projection of the integrated ICD-Scoring value onto the UMAP space revealed that high-ICD cells formed discrete subregions preferentially enriched in non-epithelial compartments (Fig. 1D). Violin plots confirmed that endothelial, fibroblast and myeloid cells harbored significantly higher ICD scores than epithelial and NK/T cells, indicating that ICD programs were predominantly activated in stromal and myeloid populations (Fig. 1E).

![](images/8593c6f1a9cc75890f244f7fd08e9e6766c0aa4e85d957402767769032b215f3.jpg)  
A

![](images/6e7c6e0303d01fec5800df00542fd4262727907ac2dfac2ea6f61ead214043fe.jpg)  
B   
C

![](images/1fd9f3716a66c424a502936cf584ebf6f90b6b56de42d9b4d85f420f60fd2c53.jpg)

![](images/97491313356474d82da3a733eec4d74fb4534d2698ca8f4ba1b7b3480e159147.jpg)  
D

![](images/97bac3aa8973d4e5832fa6b69eab3c8100287478358dd7be44e544c06a669540.jpg)  
E

![](images/d31b94ed84321c41124c4519a454248fc092df33920b6c61bdc8139f73b613ed.jpg)  
F

![](images/76f78883452a630203221a7eb2cca3ffdde9eaea4bb5c32b0b3983c5ba451639.jpg)  
G

![](images/7592867f6a6c66225048e4ba28a113d6e9e6abf455189ea05f06eb485580ec3b.jpg)

![](images/b09e85e54382c6675905f46de812d12f288eec9a2b8e3aa9e49613a545fa9d8e.jpg)

![](images/13f4e213c866a69981d1e1d6e9de680e32de7f34119897386cc422b01c402d75.jpg)  
1   
Fig. 1 Single-cell landscape of immunogenic cell death (ICD)–related signatures and cell–cell communication patterns in melanoma. A, B UMAP embeddings of melanoma lesions, revealing 14 transcriptional clusters, grouped into five major compartments: epithelial (malignant) cells, NK/T cells, endothelial cells, fibroblasts, and myeloid cells. C ICD activity scores calculated for each cell type using five independent scoring algorithms (AUCell, UCell, singscore, ssGSEA, and an additive score), showing consistent patterns across the methods. D Projection of integrated ICD scores onto UMAP space, highlighting subregions enriched in high-ICD cells, primarily in non-epithelial compartments. E Violin plots demonstrating significantly higher ICD scores in endothelial, fibroblast, and myeloid cells compared to epithelial and NK/T cells, indicating stronger ICD activation in stromal and myeloid populations. F–H Intercellular communication analysis based on ICD status. F ICD_high tumors exhibit more ligand–receptor interactions and stronger communication networks compared to ICD_low tumors. G Enhanced interaction strength in fibroblasts, endothelial cells, myeloid cells, and NK/T cells in ICD_high tumors. H Pathway analysis showing increased information flow in cytokine, chemokine, and extracellular matrix remodeling pathways in ICD_high tumors. I Gene ranking based on correlation with ICD scoring expression, identifying candidates for mechanistic and prognostic analyses

We next evaluated how ICD status shapes intercellular communication (Fig. 1F–H). Compared with the ICD_low group, ICD_high tumors displayed a striking increase in both the number of inferred ligand–receptor interactions and the overall interaction strength, indicating a globally intensified communication network (Fig. 1F). In ICD_low samples, fibroblasts dominated as the principal senders and receivers of signals, whereas other cell types participated only weakly. By contrast, ICD_high samples showed broadly enhanced incoming and outgoing interaction strength in fibroblasts, endothelial cells, myeloid cells and NK/T cells, suggesting a more interconnected and immune-engaged microenvironment (Fig. 1G). Pathway-level analysis further revealed that most signaling pathways, particularly those related to cytokines, chemokines and extracellular matrix remodeling, exhibited higher information flow in the ICD_high state, whereas only a minority of pathways were attenuated (Fig. 1H). Finally, genes were ranked according to their correlation with ICD-Scoring expression, and a subset of strongly positively correlated genes was highlighted in the upper tail of the distribution to provide candidates for downstream mechanistic and prognostic analyses (Fig. 1I).

# 3.2 Performance comparison of 101 machine-learning–based prognostic models

To obtain a robust ICD-related prognostic signature, we systematically constructed 101 survival models by combining multiple machine-learning algorithms, including random survival forest (RSF), CoxBoost, elastic net with different α values, Lasso, ridge, partial least-squares Cox (plsRcox), survivalSVM, gradient boosting machine (GBM), SuperPC and stepwise Cox regression. Harrell’s concordance index (C-index) was calculated in six independent melanoma cohorts, and the models were ranked according to the mean C-index across all datasets (Fig. 2). Overall, most models achieved C-indices above 0.60 in the majority of cohorts, indicating that ICD-related gene expression patterns carry reproducible prognostic information. Among all candidates, models centered on plsRcox, RSF and CoxBoost consistently performed better than the others. In particular, the ${ \mathrm { R S F } } +$ $^ +$ plsRcox combination achieved the highest overall discrimination, with a C-index of about 0.71 in the gse19234 cohort and approximately 0.62–0.64 in the remaining cohorts, giving the best average C-index (0.632). Other top-ranking models, such as plsRcox alone, CoxBoost $^ +$ SuperPC, ridge regression and ${ \mathrm { R S F } } +$ survivalSVM, also showed relatively stable performance across the six cohorts. Although several Step-Cox-based models displayed favourable results in individual datasets, they suffered from marked performance declines in at least one external cohort, suggesting limited generalizability. These findings highlight the value of large-scale algorithm screening and support RSF + plsRcox as the optimal ICD-based prognostic model for subsequent analyses.

# 3.3 Benchmarking the ICD-related risk score (ICDRS) against previously published melanoma signatures

To benchmark our ICD-related risk score against previously published signatures, we collected a series of melanoma prognostic models from PubMed and recalculated their C-indices in seven independent cohorts (Fig. 3A). In each cohort, all published signatures together with our model (labelled “PMID: ICDRS”) were ranked by C-index. In the TCGA and GSE53118 cohorts, ICDRS achieved the highest C-index and clearly outperformed all literature-derived models. In the GSE19234, GSE22153, GSE54467, GSE59455 and GSE65904 cohorts, ICDRS remained within the top group of signatures (generally

<table><tr><td colspan="2">RSF-P+PfSxct</td><td>0.74</td><td>0.323</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0</td><td></td><td></td><td></td><td></td><td></td></tr><tr><td colspan="2">Coxtbox-Survivin-SVM</td><td>0.75</td><td>0.323</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0</td><td></td></tr><tr><td colspan="2">Coxtbox-Boost-GBM</td><td>0.76</td><td>0.323</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.397</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0</td></tr><tr><td colspan="2">Coxtbox-RDF</td><td>0.77</td><td>0.323</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.597</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td></td><td></td><td></td><td></td><td></td><td></td></tr><tr><td colspan="2">Coxtbox-Boost+GBM</td><td>0.78</td><td>0.323</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.697</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>-</td><td></td><td></td><td></td><td></td><td></td></tr><tr><td colspan="2">Coxtbox-Boost+Emalt-alpha-1</td><td>0.79</td><td>0.323</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.967</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.457</td><td>0.857</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>0.828</td><td>0.117</td><td>0.263</td><td>-</td><td></td><td></td><td></td><td></td><td></td><td></td></tr></table>

Fig. 2 Performance comparison of 101 machine-learning–based prognostic models. Comparison of 101 survival models constructed using various machine learning algorithms (RSF, CoxBoost, elastic net, Lasso, etc.). The models were ranked based on the mean C-index across six independent melanoma cohorts. The RSF + plsRcox model exhibited the highest C-index, indicating superior performance and stability

![](images/5faaac33e0971d4c5753158be3757b8885296bc67c9e57356da938dabbd112d1.jpg)  
Fig. 3 Benchmarking the ICD-related risk score (ICDRS) against previously published melanoma signatures. A Comparison of ICDRS with previously published melanoma prognostic models across seven independent cohorts. ICDRS outperformed existing models in TCGA and GSE53118 cohorts, and ranked in the top group in other datasets. B Kaplan-Meier survival analysis across melanoma cohorts, showing significantly shorter overall survival in high-risk patients based on ICDRS, with a clear distinction between high- and low-risk groups

within the top 2–8 out of dozens of models) and consistently showed higher predictive accuracy than the vast majority of PubMed signatures, indicating good robustness and generalizability of the ICDRS model across datasets.

The prognostic value of ICDRS was further confirmed by Kaplan–Meier survival analysis (Fig.  3B). Using the same cut-off in each dataset, patients were stratified into high- and low-risk groups according to ICDRS. In the TCGA training cohort, the highrisk group had a markedly shorter overall survival than the low-risk group (log-rank $P { < } 0 . 0 0 0 1 { \mathrm { ; } }$ ). Similar trends were observed in the external validation cohorts GSE19234 $P { = } 0 . 0 0 0 1 8 )$ , GSE22153 $P { < } 0 . 0 0 0 1 \rangle$ ), GSE53118 $P { < } 0 . 0 0 0 1 )$ ) and GSE54467 $P { < } 0 . 0 0 0 1 )$ . Even in the more challenging GSE59455 cohort, ICDRS still provided significant risk stratification $( P = 0 . 0 0 8 9 )$ ), and in GSE65904 the survival difference between high- and low-risk patients remained highly significant $( P = 0 . 0 0 0 6 4 )$ ). These results demonstrate that the ICDRS model not only performs competitively or better than existing PubMed signatures in terms of C-index, but also robustly separates patients with distinct survival outcomes in multiple independent melanoma cohorts.

# 3.4 Performance evaluation of the ICD-related prognostic model across multiple cohorts

Time-dependent ROC analysis was used to assess the predictive accuracy of the ICDrelated risk score in seven melanoma cohorts (Fig.  4A). The model achieved AUCs of 0.65, 0.69 and 0.70 at 1, 3 and 5 years in TCGA, and showed even better medium- to long-term performance in several external datasets, with AUCs of 0.71/0.81/0.72 in GSE19234, 0.75/0.67/0.67 in GSE22153, 0.71/0.65/0.75 in GSE53118 and $0 . 7 3 / 0 . 6 6 / 0 . 7 5$ in GSE54467. Although the AUCs were relatively lower in GSE59455 (0.60/0.60/0.51) and GSE65904 (0.61/0.67/0.61), the model still retained acceptable discrimination. Overall, most cohorts displayed AUC values around or above 0.65 at multiple time points, indicating that the ICD-based risk score possesses stable and durable prognostic power.

Principal component analysis based on the ICD-related signature further illustrated the separation of risk groups (Fig.  4B). In all cohorts, patients classified as high- and low-risk occupied largely distinct regions in the PC1–PC2 space, with high-risk samples clustering on one side of PC1 and low-risk samples on the opposite side. The marginal density plots of PC scores also showed clearly different distributions between the two groups. These findings suggest that the ICD-related risk score captures major transcriptional differences among patients and effectively distinguishes biological states associated with unfavourable versus favourable outcomes.

![](images/3857085b9e1a6a4175a2d7e2c9dd8b9ffb682c3fd4687d2bb61bcf61de33c81f.jpg)

![](images/925e57293fc62fd868570dc41eb972c37b00c9123ded7b6eb3ed9a9492fa3aae.jpg)

![](images/9c9b9c0dc6592cc88fc1154f74440d40bfa0f41c6a4ccf5ae2b558273a6fae90.jpg)

![](images/67bcc1da325d8b87a673b374d1892108b64271fdc9006cf181948f4aa9533c94.jpg)

![](images/b692282b2bc0e298c539253c8b0503728982eb83c8aef3f676f2c859e8dcf94d.jpg)

![](images/5ea36e1eb7bcf8629371ab915598167ecb4bf0a9379cdcc8427c784615ba4e8b.jpg)

![](images/3c09ccbabd491199d778dff086d68f4dd94e43c883a5f8964fd3f7e52e8ca584.jpg)

![](images/9476a26a95f0723e4dca88377259768109b11d4c32d43cf8ef95f70cf1822bc2.jpg)

![](images/f50a986bc13752024609e773a80f460cecb472bdd9c672e6c942a6cc7a5ecf41.jpg)

![](images/be3771c96645a6b9aad8c2cebb8fd33a54bd5bde1bfea98dff419360577eb2e1.jpg)

![](images/a2d8e3d30209ee8540b677f4c3a60a25ab7e8f15cfc9048737d268e5c0aa5701.jpg)

![](images/5f3a14b97d6515e0350962e2cf2dcfb89bb3829a43f295ac476fed4438234925.jpg)

![](images/710824084d91344807295866e7e050f912b87c9d4fd155b33a7245bcbdf95e3c.jpg)

![](images/40c77079d9c360b5c29722d67788d1e790c2158211da32a2c287492a302f5c6e.jpg)  
Fig. 4 Performance evaluation of the ICD-related prognostic model across multiple cohorts. A Time-dependent ROC curves evaluating the ICDRS in seven melanoma cohorts. The model achieved high AUC values at 1, 3, and 5 years, demonstrating robust predictive accuracy. B Principal Component Analysis (PCA) based on ICD-related signature, illustrating clear separation between high-risk and low-risk groups in all cohorts, reinforcing the predictive capability of the ICDRS

# 3.5 Association of the ICD-related risk score with immune infiltration and the tumor microenvironment

To explore how the ICD-based risk model relates to the tumor immune microenvironment, we compared immune cell infiltration between the high- and low-risk groups using seven deconvolution algorithms (TIMER, CIBERSORT, CIBERSORT-ABS, QUANTISEQ, MCPcounter, xCell and EPIC; Fig. 5A). Across almost all methods, lowrisk tumors were characterized by higher levels of multiple immune effector populations, including $\mathrm { C D 8 ^ { + } }$ T cells, activated $\mathrm { C D 4 ^ { + } }$ memory T cells, NK cells, M1-like macrophages and dendritic cells. In contrast, high-risk tumors showed a relative depletion of these anti-tumor cell subsets and, in several algorithms, an enrichment of immunosuppressive or less differentiated myeloid populations such as M0/M2 macrophages. The highrisk group therefore corresponds to an “immune-cold” phenotype, whereas the low-risk group displays an “immune-inflamed” microenvironment, and this pattern is highly consistent across platforms.

We further quantified the global tumor microenvironment (TME) status using the ESTIMATE algorithm (Fig.  5B). The ICD-related risk score was negatively correlated with the StromalScore $( r = - 0 . 4 1 )$ ), ImmuneScore $( r = - 0 . 6 4 )$ ) and overall ESTIMATE-Score ${ r = - 0 . 6 0 ; }$ ; all $\mathsf { q } = 0$ ), indicating that higher risk is associated with reduced stromal and, in particular, immune cell content. Conversely, the risk score showed a strong positive correlation with tumor purity $( r = 0 . 6 1$ , $\mathsf { q } = 0$ ), suggesting that high-risk tumors are more dominated by malignant cells and less infiltrated by non-tumor components. Taken together, these data demonstrate that the ICD-derived risk model not only predicts prognosis, but also reflects the degree of immune activation in the TME, with lowrisk patients harbouring highly infiltrated, immune-active tumors and high-risk patients exhibiting immune-desert or immune-suppressed lesions.

![](images/bae24e6a24f954f7b34d39bdc7b9ec7e8997c5d15fe7570137bf95a990f8383b.jpg)

![](images/90848cd86e1b3d06b7e369cb3e2086becb3e63e42b588b3db66bf6f46428dcda.jpg)  
Fig. 5 Association of ICDRS with immune infiltration and tumor microenvironment (TME). A Comparison of immune cell infiltration between high-risk and low-risk groups using seven deconvolution algorithms. Low-risk tumors showed higher levels of immune effector cells (e.g., $\mathbb { C } \mathbb { D } 8 + \mathbb { T }$ cells, NK cells, dendritic cells), while high-risk tumors displayed a depletion of these cells and an enrichment of immunosuppressive myeloid cells. B ESTIMATE algorithm analysis revealing that high-risk tumors have lower stromal and immune scores, with a stronger positive correlation to tumor purity, suggesting an immune-suppressive microenvironment in high-risk cases

# 3.6 ICD risk score is inversely associated with activation of the cancer–immunity cycle

We next investigated how the ICD-related risk score is linked to anti-tumor immunity (Fig.  6). Correlation analysis showed that the risk score was broadly and significantly negatively associated with almost all steps of the cancer–immunity cycle, including cancer antigen presentation, T-cell priming and activation, recruitment of CD8⁺ T cells, NK cells, Th1 cells and dendritic cells, T-cell infiltration into tumors, recognition of cancer cells and the final killing of tumor cells. Consistently, high-risk tumors displayed weaker IFN-γ signature and antigen-processing machinery activity, indicating impaired interferon response and antigen presentation. In contrast, the ICD risk score was positively correlated with proliferation-related pathways such as cell cycle and DNA-damage repair, suggesting that high-risk tumors are characterized by an immune-cold yet highly proliferative phenotype.

# 3.7 MYO10 is the key ICD-related gene positively associated with risk and poor prognosis, and promotes melanoma cell clonogenicity

Correlation analysis between the ICD-related risk score and representative genes showed two opposite patterns (Fig. 7). Classical immune-activating genes such as IRF1 and CD14 were strongly negatively correlated with the risk score $\prime r = - 0 . 6 8$ and − 0.70, respectively), indicating that high-risk tumors lose important interferon and myeloid activation signals. In contrast, a subset of genes including MYO10, KIT, LAPTM4B, SLC3A2, BZW2, ICAM1, HSP90AB1, TNFAIP2 and CD40 displayed significant positive correlations with the risk score. Among them, MYO10 showed one of the strongest positive associations ${ r = } 0 . 4 6$ , $\mathsf { q } = 0$ ), suggesting that MYO10 is a key driver gene tightly linked to the high-risk phenotype defined by the ICD model.

We therefore performed a systematic single-gene analysis of MYO10 across multiple melanoma cohorts (Fig. 8). Multicohort Cox regression demonstrated that high MYO10 expression consistently conferred an increased hazard of death or progression, affecting overall survival (OS), disease-specific survival (DSS), relapse-free survival (RFS) and progression-free survival (PFS) in most datasets (Fig. 8A). Kaplan–Meier curves further confirmed that patients with high MYO10 expression had significantly worse OS in the

![](images/012400e648fd668432d7e7518203ce7cf0a6adeb060ff342a1d0292b3229a5be.jpg)  
Fig. 6 Association of ICDRS with the activation of the cancer-immunity cycle. Correlation analysis between ICDRS and various steps in the cancer-immunity cycle (e.g., cancer antigen presentation, T-cell priming, tumor cell killing). High-risk tumors showed impaired immune responses, including weaker IFN-γ signature and reduced antigenprocessing machinery activity, indicating a “cold” immune phenotype

![](images/c5aa5bd960aee53e0596c8e9a490279f5bb2939c7591d1c4d21cdd8060b3f1c5.jpg)

![](images/62c81fe5a766f044e9f0fa230fad198a44e2555985013e6da18ff175d8a366c6.jpg)

![](images/f236db456036088effe4e7f546ad36c7ba3d89fe6e4142564b482923a3feb3a1.jpg)

![](images/0068033db9e86440521974df464b8afc4cae9e41d5f67185cbf40f1508b1b923.jpg)

![](images/48365a2759e1650825c2802433a97c2029cb4e08820113d708148c42c1916521.jpg)

![](images/8d81bc158f671868ffc463f49623f1c221bba37669708d52c0491bedd74acf55.jpg)

![](images/f2a3981867db1aca0b8d8cc0c2fc9f25b347cab7ffbf6a72a4951898705bf3c9.jpg)

![](images/1cb95094a68feb365671d5314fafb0182c080880ae81295bd8c61bc6283763f6.jpg)

![](images/4d0e2e765befebd8cf8a30d1c2c39e1942dc87c5b1289c15b47a55e4091df712.jpg)

![](images/a02fede3652a5a7f4c4e6d2befa16ab60c75896e26d748cac06b115b0a8d1509.jpg)

![](images/77dad01281ccbff3aac967e1aebcafadf5f71ffaf198e0d6645e90d23bc68da4.jpg)

![](images/d288912ca8e999b4df7090ef519d20f67fcc2e36e25357b75d38a515ec87c755.jpg)

![](images/62e88bdf19c1b357678e13e0b28e1c42faf5ae5a0c6f2553bbb4b01547b89c2f.jpg)

![](images/27eb6506be9165e9a80cd20a80a407892a2b50b042266ec6ea7597f22d5a0da6.jpg)

![](images/661f32627a49b903727f4345b83e49a152a1919bb49b046717ebb85e4bf7a495.jpg)

![](images/5edad2d3fb28c230c64d029eb49eb11cb62e0ad1b1f025458ad17a16eefcabb5.jpg)  
Fig. 7 Correlation analysis of ICD-related risk score with candidate genes. Correlation plots showing the relationship between the ICD-related risk score (riskScore) and the expression of several candidate genes. Each plot shows the Pearson correlation coefficient (r) and the corresponding q-value

TCGA_SKCM, GSE53118 and GSE54467 cohorts, and worse DSS in TCGA_SKCM (Fig. 8B–E).

To investigate the biological context of MYO10, we compared transcriptomes between MYO10-high and MYO10-low tumors. GO and KEGG enrichment analyses revealed that MYO10-associated genes were mainly involved in immune regulation and cell– cell interaction, including immune system process, leukocyte activation, cytokine and chemokine signaling, antigen processing and presentation, cell adhesion molecules and several receptor-mediated signaling pathways (Fig.  8F–G). Drug-response prediction based on multiple melanoma cohorts indicated that high MYO10 expression was associated with altered sensitivity to a wide panel of targeted agents and chemotherapeutics: MYO10-high tumors tended to be more sensitive to certain kinase inhibitors but more resistant to others, particularly several PI3K–AKT pathway inhibitors (Fig. 8H), suggesting that MYO10 status may have potential value in guiding therapeutic choice.

Finally, we validated the functional role of MYO10 in vitro using colony-formation assays (Fig. 8I). Knockdown of MYO10 in A375 melanoma cells (sh-MYO10) markedly reduced both the number and size of colonies compared with the sh-control group, indicating that MYO10 promotes the clonogenic growth of melanoma cells. Taken together, these data identify MYO10 as the core positively correlated gene within the ICD-based

![](images/a811cc4db1fbb5559ebdde67b780580d530eb1d3ae8dc4d99d7c554fcec45ec3.jpg)  
A

![](images/eeaddd2eca613ee3da5127cb210f7d62bdec7598c6d104384a17365d9e657d35.jpg)  
B

![](images/55fd6680b884a59cacd6938a593dc093df13e696c889c640b6de9c4d8fe9a7bc.jpg)  
C

![](images/ed05d7e61c7b9d163121da2f12df9badc36869ebc728eb7d80f147cc41a664cc.jpg)  
D

![](images/40707f78fb892d7e67611a31727c23ae714f67587bb046ec9563de9deed3b0b6.jpg)  
E

![](images/6965c3b1b867ae299b91fe074a6f395930fe05923e0bca29090cdd831a0a367a.jpg)  
F

![](images/4210a3f00ae5138921446401e4a0733b4576114d24865204d059c15152ed4712.jpg)  
G

![](images/a82bdd25b00f6fd7233e231d9ff3380660d7c901f96b974a79f5e2ca5e03a6dc.jpg)

![](images/939176eb8902e10914d935c28c40f378f933d6d06fb4e86637474391f1b0deca.jpg)  
H

![](images/39ac91fa98caaca1355a49cecaa125e1edbc0224ec6c17f830696c09d2da55d2.jpg)  
1   
Fig. 8 MYO10 promotes melanoma cell clonogenicity and is linked to therapeutic resistance. A Multicohort Cox regression analysis showing that high MYO10 expression significantly increases the risk of death or progression in melanoma patients. B–E Kaplan-Meier survival curves indicating worse survival outcomes for patients with high MYO10 expression in the TCGA, GSE53118, and GSE54467 cohorts. F–G MYO10-related gene expression analysis, showing enrichment in immune-related pathways and cell–cell interactions, with implications for immune regulation in melanoma. H Drug response prediction indicating that high MYO10 expression is associated with both resistance to certain PI3K-AKT inhibitors and sensitivity to specific kinase inhibitors. I Colony formation assays validating that MYO10 promotes melanoma cell clonogenicity, with MYO10 knockdown significantly reducing colony growth

prognostic signature, tightly linked to high risk, unfavorable prognosis, distinct immune/ signaling programs and enhanced proliferative capacity in melanoma.

still experience relapse or fail to respond to these treatments, necessitating the identification of novel biomarkers that can guide treatment decisions [20]. A crucial area of exploration in melanoma research is the role of immunogenic cell death (ICD), a process whereby tumor cells undergo a type of death that induces a robust immune response [21]. The identification and understanding of ICD in melanoma could pave the way for more effective therapies by enhancing immune-mediated tumor rejection.

ICD is distinct from other forms of cell death in that it activates the immune system by exposing damage-associated molecular patterns (DAMPs) that promote antigen presentation, dendritic cell activation, and cytotoxic T-cell priming [22]. Although ICD has been shown to enhance the effectiveness of immune therapies in various cancers, its role in melanoma remains incompletely understood [23]. Previous studies have relied predominantly on bulk transcriptomic data, which mask the cellular heterogeneity within the tumor microenvironment (TME) [24]. This limitation highlights the need for more precise techniques like single-cell RNA sequencing (scRNA-seq), which can capture the complex interactions between tumor cells and immune cells at a higher resolution.

By integrating bulk transcriptomic data with scRNA-seq, this study offers a comprehensive investigation into the molecular mechanisms underlying ICD in melanoma. Through the identification of ICD-related gene signatures and their relationship with immune infiltration and clinical outcomes, we developed an ICD-related prognostic model. The application of machine learning (ML) algorithms helped construct a robust and reproducible model that accurately predicted patient outcomes across multiple independent cohorts. This model is valuable because it reduces the risk of overfitting, making it clinically applicable across diverse populations.

Our results showed that ICD activity is not uniform across different cell types in the TME. Specifically, stromal and myeloid cells exhibited significantly higher ICD scores compared to epithelial or NK/T cells, suggesting that these cell populations may play a central role in shaping the immune landscape of melanoma. This aligns with previous findings that stromal cells can influence tumor progression and immune evasion. Additionally, the integration of ICD scoring with single-cell data revealed important insights into how tumor cells and immune cells interact within the microenvironment, particularly how ICD status influences intercellular communication.

At first glance, the observation that a high ICDRS is associated with worse prognosis and an “immune-cold” tumor microenvironment may appear paradoxical, given the classical view that ICD promotes anti-tumor immunity. Several mechanisms may help to reconcile this discrepancy. First, chronic or dysregulated ICD-related signaling can lead to sustained release of DAMPs and inflammatory mediators, which over time may drive immune exhaustion or tolerance rather than durable cytotoxic responses. Second, the tumor-intrinsic stress pathways that trigger ICD, such as endoplasmic reticulum stress and oxidative stress, are often closely linked to aggressive phenotypes, including enhanced proliferation, invasion and resistance to therapy, as reflected by the strong association between ICDRS and cell-cycle/DNA-repair signatures in our study. Third, high ICDRS tumors were characterized by increased infiltration of immunosuppressive myeloid cells and reduced effector T- and NK-cell activity, indicating that ICD-related signals may be “hijacked” by the tumor and its microenvironment to create a state of immune evasion. Thus, in advanced melanoma, the ICD-related transcriptional program captured by ICDRS likely reflects a complex and context-dependent balance between

immunostimulatory and immunosuppressive processes, with the latter predominating in high-risk tumors.

One of the most striking findings from this study was the identification of MYO10, a motor protein involved in cytoskeletal organization and cell motility, as a central gene within the ICD-related signature [25]. High MYO10 expression was associated with poor prognosis and an immune-suppressive TME, indicating that MYO10 plays a critical role in melanoma progression. The correlation between MYO10 and immune cell infiltration, particularly the reduction of immune effector cells in high-risk tumors, underscores the potential of MYO10 as a therapeutic target. Furthermore, MYO10 expression was associated with resistance to certain targeted therapies, further highlighting its clinical relevance in guiding therapeutic strategies.

The prognostic value of the ICD-related risk score (ICDRS) was confirmed through robust statistical analyses, including Kaplan-Meier survival curves and time-dependent receiver operating characteristic (ROC) curves. In multiple melanoma cohorts, the ICDRS demonstrated superior performance in distinguishing high- and low-risk patients, with low-risk patients exhibiting a more immune-active TME and better overall survival outcomes. The correlation between high ICDRS and an “immune-cold” phenotype, marked by reduced immune cell infiltration and impaired cancer–immunity cycle activation, suggests that the ICDRS can serve as a valuable tool for identifying patients who are less likely to respond to immunotherapies. Importantly, multivariable analyses showed that both ICDRS and MYO10 expression retain prognostic associations after adjusting for standard clinical covariates, supporting their potential utility as independent biomarkers for risk stratification in melanoma.

The development of the ICDRS and its validation in independent cohorts represents a significant advancement in melanoma prognosis and treatment. This study provides a roadmap for future research focused on targeting the immune microenvironment and enhancing the efficacy of immunotherapies. MYO10, in particular, emerges as a promising biomarker for both prognosis and therapy selection, warranting further investigation into its role in melanoma pathogenesis and its potential as a therapeutic target.

Several limitations of our study should be acknowledged. First, our single-cell analyses were based on one publicly available scRNA-seq dataset (GSE215120), which may not fully capture the heterogeneity of melanoma across different clinical and treatment contexts. Second, the functional validation of MYO10 was performed in a single melanoma cell line in vitro, and therefore cannot recapitulate the full complexity of in vivo tumor– immune interactions. Third, our prognostic models were retrospectively developed and validated using existing cohorts with variable clinical annotation, and prospective validation in larger, well-annotated patient cohorts is needed. Finally, in vivo experimental studies will be required to determine whether targeting MYO10 or the ICDRS-defined program can enhance responses to immunotherapy and improve clinical outcomes in melanoma.

In conclusion, this work bridges the gap between molecular signatures of ICD, single-cell transcriptomics, and machine learning-based prognostic modeling to provide a deeper understanding of melanoma’s immune landscape. By highlighting MYO10 as a key gene associated with poor prognosis and immune evasion, it opens new avenues for improving the treatment of melanoma and advancing the field of cancer immunotherapy.

# Supplementary Information

The online version contains supplementary material available at https://doi.org/10.1007/s12672-026-04406-5.

Supplementary Material 1.

# Author contributions

Jingwen Huang, Taoxuan Jiang, Yiyang Han, and Chunsheng Yang made a significant contribution to the work reported, whether that is in the conception, study design, execution, acquisition of data, analysis and interpretation, or in all these areas; took part in drafting, revising or critically reviewing the article; gave final approval of the version to be published; have agreed on the journal to which the article has been submitted; and agree to be accountable for all aspects of the work.

# Funding

This work was supported by the Innovation of Graduate Student Training Projects in Jiangsu Province (No. KYCX23-2973), the Development Foundation of Affiliated Hospital of Xuzhou Medical University (No. XYFY202242), Medical research projects of Jiangsu Provincial Health Commission (No. Z2023073) and Huai’an Science and Technology Plan Health Projects (No. HABL2023070).

# Data availability

The datasets analyzed in this study were obtained from public repositories, including The Cancer Genome Atlas (TCGA; https://portal.gdc.cancer.gov/) and the Gene Expression Omnibus (GEO; https://www.ncbi.nlm.nih.gov/geo/) under accession numbers GSE19234, GSE22153, GSE53118, GSE54467, GSE59455, GSE65904.

# Declarations

# Ethics approval and consent to participate

Not applicable.

# Consent for publication

Not applicable.

# Competing interests

The authors declare no competing interests.

Received: 19 November 2025 / Accepted: 5 January 2026

Published online: 16 January 2026

# References

Long GV, Swetter SM, Menzies AM, Gershenwald JE, Scolyer RA. Cutaneous melanoma. Lancet. 2023;402(10400):485–502. https://doi.org/10.1016/S0140-6736(23)00821-8.   
2. Leonardi GC, Falzone L, Salemi R, et al. Cutaneous melanoma: from pathogenesis to therapy (Review). Int J Oncol. 2018;52(4):1071–80. https://doi.org/10.3892/ijo.2018.4287.   
3. Michielin O, van Akkooi ACJ, Ascierto PA, Dummer R, Keilholz U, ESMO Guidelines Committee. Electronic address: clinicalguidelines@esmo.org. Cutaneous melanoma: ESMO clinical practice guidelines for diagnosis, treatment and follow-up†. Ann Oncol. 2019;30(12):1884–901. https://doi.org/10.1093/annonc/mdz411.   
4. Bertolotto C. Cutaneous and uveal melanoma: two different cancers in therapeutic needs. C R Biol. 2021;344(3):219–31. https://doi.org/10.5802/crbiol.63.   
5. Ahmed A, Tait SWG. Targeting Immunogenic cell death in cancer. Mol Oncol. 2020;14(12):2994–3006. https://doi.org/10.10 02/1878-0261.12851.   
6. Liu Z, Xu X, Liu K, Zhang J, Ding D, Fu R. Immunogenic cell death in hematological malignancy therapy. Adv Sci (Weinh). 2023;10(13):e2207475. https://doi.org/10.1002/advs.202207475.   
7. Li Z, Lai X, Fu S, et al. Immunogenic cell death activates the tumor immune microenvironment to boost the immunotherapy efficiency. Adv Sci (Weinh). 2022;9(22):e2201734. https://doi.org/10.1002/advs.202201734.   
8. Ma P, Amemiya HM, He LL, et al. Bacterial droplet-based single-cell RNA-seq reveals antibiotic-associated heterogeneous cellular States. Cell. 2023;186(4):877–e89114. https://doi.org/10.1016/j.cell.2023.01.002.   
9. Liu J, Shi Y, Zhang Y. Multi-omics identification of an Immunogenic cell death-related signature for clear cell renal cell carcinoma in the context of 3P medicine and based on a 101-combination machine learning computational framework. EPMA J. 2023;14(2):275–305. https://doi.org/10.1007/s13167-023-00327-3.   
10. Mayca Pozo F, Geng X, Miyagi M, Amin AL, Huang AY, Zhang Y. MYO10 regulates genome stability and cancer inflammation through mediating mitosis. Cell Rep. 2023;42(5):112531. https://doi.org/10.1016/j.celrep.2023.112531.   
11. Bogunovic D, O’Neill DW, Belitskaya-Levy I, et al. Immune profile and mitotic index of metastatic melanoma lesions enhance clinical staging in predicting patient survival. Proc Natl Acad Sci U S A. 2009;106(48):20429–34. https://doi.org/10. 1073/pnas.0905139106.   
12. Jönsson G, Busch C, Knappskog S, et al. Gene expression profiling-based identification of molecular subtypes in stage IV melanomas with different clinical outcome. Clin Cancer Res. 2010;16(13):3356–67. https://doi.org/10.1158/1078-0432.CC R-09-2509.   
13. Mann GJ, Pupo GM, Campain AE, et al. BRAF mutation, NRAS mutation, and the absence of an immune-related expressed gene profile predict poor outcome in patients with stage III melanoma. J Invest Dermatol. 2013;133(2):509–17. https://doi. org/10.1038/jid.2012.283.

14. Jayawardana K, Schramm SJ, Haydu L, et al. Determination of prognosis in metastatic melanoma through integration of clinico-pathologic, mutation, mRNA, microRNA, and protein information. Int J Cancer. 2015;136(4):863–74. https://doi.org/ 10.1002/ijc.29047.   
15. Budden T, Davey RJ, Vilain RE, et al. Repair of UVB-induced DNA damage is reduced in melanoma due to low XPC and global genome repair. Oncotarget. 2016;7(38):60940–53. https://doi.org/10.18632/oncotarget.10902.   
16. Cabrita R, Lauss M, Sanna A, et al. Tertiary lymphoid structures improve immunotherapy and survival in melanoma. Nature. 2020;577(7791):561–5. https://doi.org/10.1038/s41586-019-1914-8.   
17. Zhang C, Shen H, Yang T, et al. A single-cell analysis reveals tumor heterogeneity and immune environment of acral melanoma. Nat Commun. 2022;13(1):7250. https://doi.org/10.1038/s41467-022-34877-3.   
18. Xie J, Zhao S, Wu D, et al A metabolism-driven prognostic model and PSMD14-SP1-GYS1 axis reveal therapeutic vulnerabilities in melanoma. J Invest Dermatol. 2025. https://doi.org/10.1016/j.jid.2025.08.044.   
19. Xie J, Zhang P, Liu Y, et al. USP5-Mediated PD-L1 deubiquitination regulates immunotherapy efficacy in melanoma. J Transl Med. 2025;23(1):778. https://doi.org/10.1186/s12967-025-06812-9.   
20. Dankort D, Curley DP, Cartlidge RA, et al. Braf(V600E) cooperates with Pten loss to induce metastatic melanoma. Nat Genet. 2009;41(5):544–52. https://doi.org/10.1038/ng.356.   
21. Wang J, Ma J, Tai Z, et al. Nanocarrier-Mediated Immunogenic cell death for melanoma treatment. Int J Nanomed. 2023;18:7149–72. https://doi.org/10.2147/IJN.S434582.   
22. Srivastava J, Yadav VK, Jimenez RV, et al. Blocking nitrosylation induces Immunogenic cell death by sensitizing NRAS-Mutant melanoma to MEK inhibitors. Cancer Res. 2025;85(12):2268–87. https://doi.org/10.1158/0008-5472.CAN-24-0693.   
23. Zhao X, Zhao Z, Li B, et al. ACSL4-mediated lipid rafts prevent membrane rupture and inhibit Immunogenic cell death in melanoma. Cell Death Dis. 2024;15(9):695. https://doi.org/10.1038/s41419-024-07098-3.   
24. Ren J, Yang J, Na S, et al. Comprehensive characterisation of Immunogenic cell death in melanoma revealing the association with prognosis and tumor immune microenvironment. Front Immunol. 2022;13:998653. https://doi.org/10.3389/​f​i​m mu.2022.998653.   
25. Peuhu E, Jacquemet G, Scheele CLGJ, et al. MYO10-filopodia support basement membranes at pre-invasive tumor boundaries. Dev Cell. 2022;57(20):2350–e23647. https://doi.org/10.1016/j.devcel.2022.09.016.

# Publisher’s Note

Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional affiliations.