# Novel fatty acid metabolism-related molecular subtyping and prognostic signature for breast cancer

Jiaqi $\mathbf { D u } ^ { 1 \# }$ , Xianglin Liu2#, Zixin Jin3#, Qingliang Jiang1 , Yangyang $\mathbf { L i } ^ { 2 }$ , Chen Liu1 , Bin Wang4 , Yandong Liu3

1 Department of Biliary Tract Surgery I, Shanghai Eastern Hepatobiliary Surgery Hospital, Naval Military Medical University, Shanghai, China; 2 Department of Breast and Thyroid Surgery, Shanghai Changhai Hospital, Naval Military Medical University, Shanghai, China; 3 Department of General Surgery, 905th Hospital of People’s Liberation Army Navy, Shanghai, China; 4 Department of Thyroid, Breast and Hernia Surgery, Shanghai Changzheng Hospital, Naval Medical University, Shanghai, China

Contributions: (I) Conception and design: J Du, X Liu, Z Jin; (II) Administrative support: Y Liu, B Wang, C Liu; (III) Provision of study materials or patients: Q Jiang, Y Li; (IV) Collection and assembly of data: J Du, X Liu; (V) Data analysis and interpretation: Y Liu, Z Jin; (VI) Manuscript writing: All authors; (VII) Final approval of manuscript: All authors.

# These authors contributed equally to this work.

Correspondence to: Yandong Liu, PhD. Department of General Surgery, 905th Hospital of People’s Liberation Army Navy, No. 1328 Huashan Road, Shanghai 200052, China. Email: liuyandong@smmu.edu.cn; Bin Wang, PhD. Department of Thyroid, Breast and Hernia Surgery, Shanghai Changzheng Hospital, Naval Medical University, No. 415 Fengyang Road, Shanghai 200003, China. Email: wangbin12048@163.com; Chen Liu, PhD. Department of Biliary Tract Surgery I, Shanghai Eastern Hepatobiliary Surgery Hospital, Naval Military Medical University, No. 225 Changhai Road, Shanghai 200438, China. Email: dinoliu@126.com.

Background: Breast cancer (BRCA) is one of the most prevalent malignant tumors in women worldwide, characterized by significant heterogeneity. Fatty acid metabolism (FAM) plays a crucial biological role in the initiation and progression of cancer. This study aims to identify novel, effective biomarkers related to FAM for improved risk stratification and treatment selection in BRCA patients.

Methods: Gene expression data from 1,217 BRCA patients were obtained from The Cancer Genome Atlas (TCGA) database. A comprehensive machine learning approach, incorporating ten different methods, was used to develop a FAM-related gene prognostic model (FAMGM). The Kaplan-Meier method and correlation analysis were employed to assess differences in overall survival (OS) and immune characteristics between high- and low-risk groups. External validation was performed using independent datasets. Singlecell RNA sequencing (scRNA-seq) data from 26 BRCA patients were analyzed, and the potential functions and mechanisms of the model genes were investigated using single-sample gene set enrichment analysis (ssGSEA), CellChat, and other algorithms. Finally, spatial transcriptomics (ST) analysis was conducted to examine the expression of model genes in the malignant regions of tumors.

Results: The FAMGM, developed using CoxBoost and random survival forest (RSF) methods, was identified as the optimal prognostic model. FAMGM demonstrated stable and robust performance in predicting clinical outcomes for BRCA. The high-risk group showed poor survival prognosis, typically associated with advanced clinical stages, reduced immune cell infiltration, and increased tumor mutational burden (TMB). Model genes were predominantly enriched in macrophages and appeared to influence tumor progression through the upregulation of multiple signaling pathways. Additionally, these model genes exhibited higher expression in malignant tumor regions.

Conclusions: FAMGM holds significant potential as a prognostic marker and could be used in the subsequent diagnosis, treatment, prognostic prediction, and mechanistic research of BRCA.

Keywords: Breast cancer (BRCA); fatty acid metabolism (FAM); machine learning; single-cell RNA sequencing (scRNA-seq)

Submitted Jul 03, 2025. Accepted for publication Oct 27, 2025. Published online Jan 27, 2026.

doi: 10.21037/tcr-2025-1424

View this article at: https://dx.doi.org/10.21037/tcr-2025-1424

# Introduction

Breast cancer (BRCA) ranks among the most prevalent malignancies affecting women globally. In recent years, BRCA has become the second most common cancer worldwide, following lung cancer, with an annual incidence of approximately 2.31 million new cases, representing $1 1 . 6 \%$ of all new cancer cases, and this number continues to rise (1). Based on hormone receptor status and molecular characteristics, BRCA can be categorized into four subtypes: luminal A, luminal B, human epidermal growth factor receptor 2 (HER2) overexpressing, and triple-negative BRCA (TNBC) (basal-like) (1,2). Despite advancements in treatment strategies, BRCA remains a significant health challenge. The marked heterogeneity of this disease leads to wide variations in subtypes and clinical characteristics among patients, with diverse manifestations in appearance, clinical behavior, and genetics, complicating treatment responses and prognostic outcomes (3). Consequently, there is an urgent need for novel biomarkers to enhance BRCA

# Highlight box

# Key findings

This study established a novel prognostic model based on fatty acid metabolism (FAM)-related gene prognostic model (FAMGM), offering new insights for the diagnosis and therapeutic management of breast cancer (BRCA) patients.

# What is known and what is new?

FAM plays a critical role in the initiation and progression of cancer, and cancer cells frequently alter their metabolic processes during proliferation and dissemination. Existing studies have identified several genes involved in FAM, and these features can influence the development and progression of BRCA.   
This study constructed a novel prognostic model, FAMGM, and identified two molecular subtypes of BRCA based on FAM-related genes. It also revealed a close association between FAMGM and the tumor microenvironment, particularly macrophages, and demonstrated the potential of FAMGM as a prognostic biomarker for BRCA.

# What is the implication, and what should change now?

This study offers a new prognostic tool for BRCA patients and provides important insights to guide personalized treatment strategies.

detection, guide innovative therapeutic strategies, and monitor prognostic outcomes (4). Researches have indicated that cancer cells frequently modify metabolic processes during their proliferation and spread, with alterations in fatty acid metabolism (FAM) being a hallmark of tumor cells (5,6). Compared to normal cells, BRCA cells typically exhibit increased fatty acid uptake, de novo lipogenesis, and fatty acid oxidation (7). Furthermore, the breast tumor microenvironment is often enriched with adipocytes capable of secreting and producing fatty acids, which in turn can enhance the aggressiveness of cancer cells and impact disease progression (8). The strong association between fatty acids and BRCA underscores the potential for targeting FAMrelated genes as a novel therapeutic strategy for BRCA.

Fatty acids in the human body are essential lipids with crucial biological functions. They not only provide and store energy but also serve as signaling molecules and key components of cell membranes (9). FAM encompasses multiple pathways, including fatty acid transport, lipolysis, fatty acid oxidation, storage in lipid droplets as triglycerides and cholesterol esters, as well as de novo synthesis and integration (10). Unlike normal cells, cancer cells, with their rapid proliferation rates, often require increased fatty acid synthesis. Consequently, FAM must be reprogrammed to meet the demands of cancer cells. This reprogramming is vital for the survival and proliferation of cancer cells and plays a critical role in the differentiation and migration of tumor-associated immune cells (11). Researchers have identified specific genes involved in FAM that significantly impact the development and progression of BRCA. These genes are linked to various molecular subtypes of BRCA and may serve as promising therapeutic targets (12-15). In recent years, deep exploration of clinical data and gene sequencing information from public databases has led to the identification of numerous biomarkers related to the prognosis of BRCA. Although these biomarkers show great potential, their clinical utility needs further validation and assessment in real-world cohorts. Therefore, more scientific and standardized methods are required to continually identify more accurate and sensitive prognostic features for BRCA.

In this study, we first identified 16 differentially expressed genes (DEGs) related to FAM within The Cancer Genome

Atlas (TCGA)-BRCA cohort. Using an unsupervised clustering algorithm, we then classified the cohort into two molecular subtypes and compared their differences in immune infiltration, survival outcomes, and clinical characteristics. Subsequently, we developed an advanced FAM-related gene prognostic model (FAMGM) using comprehensive machine learning algorithms to evaluate the prognosis, immune features, mutation landscape, and immunotherapy response in BRCA patients. Additionally, single-cell RNA sequencing (scRNA-seq) and spatial transcriptomics (ST) were utilized to map the cellular landscape of BRCA, identifying the tumor macrophage population most enriched for FAMGM. Through singlesample gene set enrichment analysis (ssGSEA) analysis, we quantified FAMGM and found significant activation of pathways such as MAPK, p53, glycolysis, and FAM in macrophages with high FAMGM enrichment. Furthermore, interactions between the high FAMGM group and other cell types were observed to be more frequent and robust. ST analysis indicated that the FAMGM model genes were highly expressed to varying degrees in malignant tumor regions. These findings suggest that FAMGM is closely linked to the malignant progression of tumors. Overall, this study highlights the significant correlation between FAMGM and various clinical and molecular features of BRCA. The establishment of FAMGM may aid in optimizing personalized treatment strategies and open new avenues for developing targeted therapies against BRCA. We present this article in accordance with the TRIPOD reporting checklist (available at https://tcr.amegroups.com/ article/view/10.21037/tcr-2025-1424/rc).

# Methods

# Data collection

The study was conducted in accordance with the Declaration of Helsinki and its subsequent amendments. Initially, we utilized the GSEA database to identify gene sets related to FAM within the Molecular Signatures Database (MsigDB) v7.1 (http://software.broadinstitute. org/gsea/msigdb/index.jsp) (16). A total of 8 gene sets were selected: FATTY_ACID_OXIDATION, GOBP_FATTY_ ACID_CATABOLIC_PROCESS, GOBP_FATTY_ ACID_TRANSPORT, HALLMARK_FATTY_ACID_ METABOLISM, KEGG_FATTY_ACID_METABOLISM, REACTOME_FATTY_ACID_METABOLISM, REACTOME_TRANSPORT_OF_FATTY_ACIDS, and

WP_FATTY_ACID_BIOSYNTHESIS. Following the elimination of repetitive genes, 450 FAM-related genes were incorporated into subsequent analyses. Bulk RNA sequencing (RNA-seq) data and clinical information for BRCA patients were retrieved from the TCGA database (http://gdc.cancer.gov) (17) and the Gene Expression Omnibus (GEO) database (http://www.ncbi.nlm.nih. gov/geo/) (18). The TCGA-BRCA cohort includes 1,217 samples, while the GEO dataset (GSE96058) comprises 3,069 samples. Additionally, the scRNA-seq dataset (GSE176078), obtained from the GEO database, consists of 11 estrogen receptor $\mathrm { ( E R ) + }$ , $5 { \mathrm { ~ H E R 2 + } }$ , and 10 TNBC samples. ST data from patients were acquired through the $1 0 \times$ Genomics official website, with specific datasets accessible via the following link: https://www.10xgenomics. com/datasets/human-breast-cancer-visium-freshfrozen-whole-transcriptome-1-standard and https:// www.10xgenomics.com/datasets/human-breast-cancerwhole-transcriptome-analysis-1-standard-1-2-0.

# Differential expression analysis of FAM-related genes

We conducted a differential expression analysis of TCGA-BRCA samples from both tumor and normal tissues using the R package “limma” (http://bioconductor.org/packages/ release/bioc/html/limma.html, version 3.48.3) (19). Genes with a P value of less than 0.05 and an absolute log fold change (|logFC|) greater than 0.585 (indicating a FC of more than 1.5) were identified as DEGs after applying the Benjamini-Hochberg method for multiple testing correction. The intersection of FAM-related genes with these DEGs was identified as the differentially expressed FAM genes, which were further subjected to mutational landscape and copy number variation (CNV) analysis. To investigate the biological functions and pathway processes of these differentially expressed FAM genes, we employed the R package “clusterProfiler” (http://bioconductor.org/packages/ release/bioc/html/clusterProfiler.html, version 4.4.4) (20) to perform Kyoto Encyclopedia of Genes and Genomes (KEGG) and Gene Ontology (GO) analyses. The GO analysis provided information about the involvement of target genes in biological processes (BPs), cellular components (CCs), and molecular functions (MFs), while the KEGG analysis offered pathway annotations for the target genes.

# Establishing molecular subtypes of TCGA-BRCA

We employed the R package “survival” (http://bioconductor.

org/packages/survivalr/, version 2.41-1) to perform univariate Cox regression analysis on differentially expressed FAM genes within the TCGA-BRCA cohort, aiming to identify genes associated with prognosis, where a P value of less than 0.05 was deemed statistically significant. Following this, unsupervised hierarchical clustering analysis was conducted on BRCA patient samples using the R package “ConsensusClusterPlus” (http://www.bioconductor.org/ packages/release/bioc/html/ConsensusClusterPlus.html, version 1.60.0) (21) to ascertain the optimal number of clusters. The R package “survival” was also utilized to evaluate survival differences across subtype groups and to generate Kaplan-Meier survival curves. Additionally, clinical data from the TCGA-BRCA cohort were integrated to analyze the relationship between molecular subtypes and clinical characteristics [such as age, sex, and tumor stage (T stage)] using the Chi-squared test. A Sankey diagram was used to visualize the clinical characteristics of samples within each subtype.

# Immune cell infiltration analysis

We utilized the CIBERSORT algorithm from the R package “IOBR” to evaluate the abundance of 22 types of human immune cells in the TCGA-BRCA dataset, followed by a visualization of the differences in immune cell profiles among subtype groups. To more precisely identify immune cell subtypes of interest and validate the CIBERSORT findings, the ssGSEA algorithm was also applied to determine the differences in immune cell composition between subtypes.

Moreover, the reference file “infiltration_estimation_ for_tcga” was downloaded from the TIMER database (http://timer.cistrome.org/) (22) to facilitate immune cell infiltration analysis. The extent of immune cell infiltration in BRCA patients was assessed using seven different algorithms: TIMER, CIBERSORT, CIBERSORT-ABS, QUANTISEQ, MCPCOUNTER, XCELL, and EPIC. The R package “ggplot2” was used to compute the correlation between risk scores and immune cell infiltration.

# Construction of the FAMGM based on combined machine learning

To develop the FAMGM, we first integrated the differentially expressed FAM prognostic genes that were common to both the TCGA-BRCA and GSE96058 datasets. The TCGA-BRCA cohort was designated as the training

set, while the GSE96058 cohort served as the external validation set. We constructed 101 model combinations using 10 machine learning algorithms, including support vector machine (SVM), least absolute shrinkage and selection operator (LASSO), gradient boosting machine (GBM), random forest, elastic net, stepwise Cox, ridge, CoxBoost, super partial correlation (SuperPC), and partial least squares with Cox regression (plsRcox). The concordance index (C-index) for each model was calculated within both cohorts, and models were ranked by the average C-index from highest to lowest across the two cohorts (23). The model with the highest average C-index was identified as the optimal model. C-index calculations were performed using the R package “Hmisc”. Samples in the training and validation sets were scored based on the selected model and categorized into high- and low-risk groups according to the median score within each cohort. The R package “survminer” was utilized for survival analysis. To assess the predictive performance of the FAMGM, we used the R package “timeROC” to generate time-dependent receiver operating characteristic (ROC) curves and calculated the area under the curve (AUC) values.

# Development and assessment of a nomogram based on FAMGM

To assess the potential of FAMGM as an independent prognostic marker for BRCA patients, we performed univariate and multivariate Cox regression analyses using the TCGA-BRCA cohort, evaluating the significance of FAMGM in conjunction with relevant clinical parameters. A nomogram was then constructed by integrating age, T stage, node stage (N stage), metastasis stage (M stage), and risk score using the R package “rms” (24). By summing the scores for each variable, a comprehensive survival prediction model for individual patients was established. The accuracy of the nomogram was evaluated using calibration curves and the C-index.

# Association between the FAMGM signature and BRCA molecular subtypes

To further assess the relationship between the risk model and BRCA molecular subtypes, we compared the distribution of risk scores across intrinsic subtypes. According to the PAM50 classification in the TCGA cohort, patients were categorized into four subtypes: basallike, HER2-enriched, luminal A, and luminal B. Median

risk score differences among subtypes were evaluated using the Wilcoxon test. Additionally, to examine the subtype composition within the high- and low-risk groups, stacked bar plots were generated, and Chi-squared tests were conducted to assess statistical significance.

# Somatic mutation analysis and immunotherapy prediction

We obtained BRCA-related gene mutation data from the TCGA database and analyzed the mutation status of each gene in the TCGA-BRCA cohort using the R package “maftools” (version 2.8.0, https://bioconductor. org/packages/release/bioc/html/maftools.html) (25). Genes were ranked by mutation frequency, and the top 20 most frequently mutated genes were visualized. The calculation of tumor mutational burden (TMB) and the analysis of CNV were also performed using the “maftools” package. The Tumor Immune Dysfunction and Exclusion (TIDE; http://tide.dfci.harvard.edu/) (26) online tool was used to assess specific transcriptomic biomarkers, indicating potential clinical benefits of immunotherapy across different risk groups. TIDE scores were generated for each sample from this platform, and the Wilcoxon test was used to compare TIDE score differences between different risk groups. A higher TIDE score suggests a higher likelihood of tumor immune evasion and reduced effectiveness of treatment. Furthermore, we evaluated additional immunotherapy predictive biomarkers for each sample, including CD8A/PD-L1 expression levels, cytolytic activity (CYT), microsatellite instability (MSI), and tertiary lymphoid structure (TLS) scores. The CYT score was calculated as the average expression value of GZMA and PRF1. The TLS score was derived using the gene set variation analysis (GSVA) algorithm based on the expression of TLS signature genes (CCR6, CD1D, CD79B, CETP, EIF1AY, LAT, PTGDS, RBP5, and SKAP1). Differences in these biomarker scores between different risk groups were also assessed using the Wilcoxon test.

# Drug sensitivity analysis

To evaluate patient sensitivity to chemotherapy drugs, we used data from the Genomics of Drug Sensitivity in Cancer (GDSC; https://www.cancerrxgene.org/) database. The R package “pRRophetic” (https://github.com/paulgeeleher/ pRRophetic) (27) was employed to predict drug sensitivity, comparing the differences in half-maximal inhibitory concentration $\mathrm { ( I C _ { 5 0 } ) }$ values for 138 chemotherapy drugs

across different risk groups.

# Immunohistochemical analysis using the Human Protein Atlas (HPA) database

T h e H PA ( h t t p s : / / w w w. p r o t e i n a t l a s . o r g / ) o f f e r s comprehensive data on the tissue and cellular distribution of 26,000 human proteins. Researchers utilize highly specific antibodies and various immunoassay techniques, including immunoblotting, immunofluorescence, and immunohistochemistry, to detail the expression of each protein across 64 cell lines, 48 types of normal human tissues, and 20 types of cancer tissues. We employed this database to examine the immunohistochemical profiles of the model genes in both normal and BRCA tissues.

# scRNA-seq analysis

We retrieved scRNA-seq data from the GEO database under accession code GSE176078 for this study. We analyzed a total of 100,064 cells from $1 1 \ \mathrm { E R } +$ , $5 { \mathrm { ~ H E R 2 + } }$ , and 10 TNBC samples. The data were processed using the R package “Seurat”, which involved quality control, batch effect correction, and data integration. Mitochondrial gene expression percentages were calculated with the “PercentageFeatureSet” function, and cells with mitochondrial expression ${ \leq } 2 0 \%$ were retained. The raw data were normalized using the “NormalizeData” function, and the top 2,000 highly variable genes were selected using the “FindVariableFeatures” function. Data scaling was done with the “ScaleData” function, and principal component analysis (PCA) was conducted with the “RunPCA” function. Clustering of cells was performed at a resolution of 0.2 using the “FindNeighbors” and “FindClusters” functions, and visualization was achieved with the “RunUMAP” function, incorporating 30 PCA dimensions and default parameters. Lastly, single-cell sequencing data were annotated using the “SingleR” package and marker genes.

# GSEA and GSVA

GSEA and GSVA are methodologies used for genomic enrichment analysis. In this study, we utilized ssGSEA to assess the enrichment levels of the model genes. Based on the median enrichment score, samples were categorized into high FAMGM and low FAMGM groups. GSEA was used to explore differences in signaling pathways between high and low FAMGM groups. GSVA, an unsupervised

and non-parametric method, converts gene expression data from individual gene levels to gene set enrichment levels by integrating scores from target gene sets, allowing for the assessment of potential biological changes. Specifically, GSVA was applied to evaluate pathway activity profiles within the high FAMGM group. GMT files, sourced from public databases such as MSigDB, were used for annotating pathways and gene sets during the analysis.

# Cell metabolic activity analysis

The R package “scMetabolism” (version 0.2.1) (28) was employed to quantify metabolic activity at the single-cell level by integrating scRNA-seq data with information on metabolic pathways. This method enabled us to discern dynamic changes in metabolic pathways across different groups, underscoring the significance of metabolism in disease progression.

# Cell-cell communication and pseudotime analysis

CellChat (version 1.4.0) was utilized to infer the interactions between various cell types within the BRCA microenvironment. We specifically examined categories such as “secreted signals” and “cell-cell contact” from the CellChat database, focusing on comparative analysis of macrophages between high and low FAMGM groups. This method aided in identifying dysregulated signaling pathways, characterized by the upregulation or downregulation of specific ligand-receptor interactions in different conditions.

For exploring the dynamic developmental trajectories of cell populations, we conducted pseudotime analysis using the R packages “CytoTRACE” and “Monocle2”. “CytoTRACE” (version 0.3.3) was employed to evaluate the differentiation levels of macrophage subpopulations and to determine the initial states of their developmental trajectories, while “Monocle2” (version 2.26.0) provided further insights into the trajectory features of different macrophage subpopulations. These analyses offered a comprehensive view of evolving cell states and lineage relationships at single-cell resolution.

# ST analysis

We utilized the R package “Seurat” for the processing and visualization of ST data. Normalization of ST data was performed using the SCT method. Unsupervised clustering

was then applied to group similar ST data points. The cell cluster annotation was based on hematoxylin and eosin (HE) stained slices and highly variable genes identified within each cluster. Scores for cell-specific features (FAMGM model genes) were calculated using the ssGSEA algorithm on scRNA-seq data. The SpatialDimPlot and SpatialFeaturePlot functions were used together to visualize cellular expression levels within the ST data.

# Statistical analysis

Statistical analyses were conducted using R software version 4.3.0. Comparisons were carried out with the Student’s $t \cdot$ -test or the Wilcoxon rank-sum test. A P value of less than 0.05 was considered statistically significant.

# Results

# Differential expression analysis of FAM-related genes in TCGA-BRCA

The expression data and clinical information utilized in this study were sourced from the TCGA and GEO databases. Initially, we gathered eight gene sets related to FAM from the MSigDB v7.1 database. Upon extracting and deduplicating these gene sets, we identified a total of 450 FAM-related genes (Figure S1A, table available at https:// cdn.amegroups.cn/static/public/tcr-2025-1424-1.xlsx). Differential expression analysis of the TCGA-BRCA cohort was then conducted to compare normal and BRCA tissues, resulting in the identification of 2,062 up-regulated and 2,446 down-regulated genes (Figure 1A). A Venn diagram was subsequently employed to pinpoint the DEGs involved in FAM, yielding 132 key genes (Figure 1B). Furthermore, we examined the mutation landscape and CNV of these 132 genes in BRCA. The analysis revealed a high frequency of copy number amplifications in genes such as ADIPOR1 and MAPKAPK2, and a high frequency of deletions in genes such as $A C A D V L$ and ALOX15B (Figure S1B). Among the 252 samples analyzed, 90 $( 3 5 . 7 1 \% )$ samples exhibited somatic mutations, with PTPRG and ACACB showing the highest mutation rates at $4 \%$ (Figure 1C). A Circos plot was used to map the chromosomal locations of these 132 genes (Figure 1D). Subsequently, GO and KEGG enrichment analyses were performed on the identified genes. The KEGG analysis revealed that these genes were primarily associated with metabolic pathways, PPAR signaling, fatty acid degradation, and FAM (Figure 1E). The GO analysis

![](images/3ea1e219a37617a095fd273334534d125db812c1bcf5c167509aca070c6295ef.jpg)  
A   
B

![](images/8587d6040a0d27fd1242ef92d8af472b2cde4a2d9ab888dcae11fa6357b9126d.jpg)

![](images/6e26df4351d4a59dbeb7afe292a4805e55a188419037659a330fe1a3f2a49027.jpg)  
C

![](images/70935bcf21a5f0ee60fa714bd76715ae1e9a7b4d22f074d84139d9717ad308a7.jpg)

![](images/0263caa76156f235c9a98d823fdd23e7e7a4d6ec86afd53f657bc3b38b235665.jpg)  
E   
F

![](images/dbde0ec86e707450881e8635e16b123272ef007e0d5e9bf718c7dc8ee0d38070.jpg)

![](images/5ab35efe200183ca6b0f2ef728440651f5b8ab22e7c4f1ce09b9c40d52487206.jpg)

![](images/228cac28683d351eb305d6a05b1acf487786e124bac1616a543e35f31a035b64.jpg)  
H   
Figure 1 Identification of DEGs related to FAM in BRCA. (A) Volcano plot showing up-/down-regulated genes of the BRCA versus the normal group. Blue dots represent down-regulated genes, while red dots represent up-regulated genes. (B) The Venn diagram illustrates the shared genes between DEGs and FAM-related genes. (C) Diagram of somatic mutations for the top 20 FAM-related genes. (D) Circos plot depicting the locations of the 132 FAM-related genes. (E) KEGG analysis of the 132 FAM-related genes. (F-H) Enrichment of the 132 FAM-related genes in BP, CC, and MF in GO enrichment analysis. BP, biological process; BRCA, breast cancer; CC, cellular component; DEG, differentially expressed gene; FAM, fatty acid metabolism; GO, Gene Ontology; KEGG, Kyoto Encyclopedia of Genes and Genomes; MF, molecular function; TMB, tumor mutational burden.

indicated that they were mainly linked to small molecule metabolic processes, lipid metabolism, mitochondrial function, endoplasmic reticulum activity, and oxidoreductase activity (Figure 1F-1H).

Molecular subtype classification based on FAM-related genes

To further explore the influence of FAM-related genes on BRCA prognosis, we extracted 132 DEGs from the TCGA-BRCA cohort. Univariate Cox regression analysis identified

16 significant genes associated with prognosis (Figure 2A, Table S1). Consensus clustering based on the expression profiles of these 16 prognostic genes was performed, with the optimal number of clusters determined by the lowest “proportion of ambiguous clusters” (PAC). The analysis revealed that when $_ { \mathrm { k } = 2 }$ , the distinction between the two clusters was most pronounced, resulting in two distinct subtypes: cluster 1 (C1, 465 samples) and cluster 2 (C2, 617 samples) (Figure 2B,2C, Figure S2). A heatmap of the clustering for $k { = } 2$ was generated (Figure 2D, table available at https://cdn.amegroups.cn/static/public/tcr-2025-1424- 2.xlsx). Kaplan-Meier survival analysis indicated that patients classified in the C1 subtype had a poorer prognosis compared to those in the C2 subtype (Figure 2E). The heatmap in Figure $2 F$ illustrates the expression patterns of the 16 genes across the subtypes and their correlations with clinical characteristics. Figure 2G provides a detailed correlation analysis between the subtypes and clinical parameters. The results indicate that the C1 subtype is predominantly associated with advanced clinical stages, while the C2 subtype is associated with early clinical stages, aligning with the survival outcomes.

Recognizing the close interplay between FAM and the immune microenvironment, we assessed immune cell infiltration across the two subtypes. CIBERSORT analysis of 22 immune cell types revealed statistically significant differences in 15 of them. Higher infiltration levels of resting natural killer (NK) cells, M0 and M2 macrophages, and activated mast cells were observed in the high-risk C1 group, whereas naive and memory B cells, plasma cells, CD8+ T cells, follicular helper T cells, regulatory T cells (Tregs), gamma delta T cells, M1 macrophages, resting dendritic cells, resting mast cells, and neutrophils exhibited higher infiltration in the low-risk C2 group (Figure 2H).

The ssGSEA algorithm further validated the CIBERSORT findings, yielding consistent results (Figure 2I). Notably, macrophages, especially the M0 and M2 subtypes, constituted a significant proportion of immune cells in the CIBERSORT assessment.

# Development and validation of the FAMGM based on integrative computational framework

To develop a more precise prognostic model for FAMrelated genes, we selected 16 prognostic genes that were significantly associated with overall survival (OS) from the previous analysis. These genes were processed through 101 combinations of machine learning algorithms to construct the FAMGM. We subsequently calculated the C-index for each model combination within both the training cohort (TCGA-BRCA) and the validation cohort (GSE96058). Among the 101 models, the combination of CoxBoost and random survival forest (RSF) algorithms achieved the highest average C-index (Figure 3A). Consequently, we used these two algorithms for gene selection and model construction. CoxBoost identified nine key genes, which were further refined by the RSF algorithm. This process resulted in a model composed of nine core genes: ACSL1, ALDH2, SUCLA2, APOD, ACSL5, CNR1, ECHDC2, PSME1, and SLC27A2 (Figure 3B,3C, Table S2). We then calculated the FAMGM score for each patient in both cohorts. Patients were stratified into high- and low-risk groups based on the median score within their respective cohorts, with Kaplan-Meier curves demonstrating a significantly better prognosis for patients in the low-risk group compared to the high-risk group (Figure 3D,3E). In the TCGA-BRCA training cohort, the AUC values for 1-, 2-, 3-, 4-, and 5-year survival were 0.984, 0.98, 0.987,

![](images/d686f305dd55eea6157bd1756cc0b480ace4fb7fa8430143b85de62ea66614fd.jpg)

![](images/29d8121dd45d381c1f0bb910d006205f83113d7bf0c94f7f8593a9c614d5becc.jpg)

![](images/744197b8bb727d1a8e1652b08cd9c6518a986a1e252b97bda718f090bf018256.jpg)  
C

![](images/a83298cae39a9b1b2608dcad3a9bfb598914310ca75fe3513c3bf3b9219fbe9b.jpg)  
D

![](images/7f23dcd5cb6ccdafa1a7b7c9e6c38f5ba781a6844217d7d6e9c458a66dac16ce.jpg)  
E

![](images/457213855470b58d43f3183ca5e0ca88668332c270cf807c04ab9283ad9e18d2.jpg)  
F

![](images/0593012222b30cef47e7383677afea93efe2b387f108bfe85bb3935b77025452.jpg)  
G

![](images/d21e4f11ec357094ab3f18fba53e2f0c97eb1534f29e5ba6f78266abd05d8329.jpg)

![](images/ce557823b053ad49738eadf02ea3e95ab78df7f8a569a0843f80d8f5390f10f0.jpg)  
  
Figure 2 BRCA patients were categorized into two clusters based on the expression of FAM-related genes. (A) The 16 FAM-related genes associated with prognosis. (B) CDF curves displayed consensus distributions from ${ \mathrm { k } } = 2$ to $_ { \mathrm { k } = 6 }$ . (C) Area fraction under the CDF curve for $_ { \mathrm { k } = 2 - 6 }$ . The horizontal axis indicated the number of categories (k), while the vertical axis indicated the relative changes in the area under the CDF curves. (D) Consensus clustering matrixes were generated for values of $k { = } 2$ . (E) Kaplan-Meier curve of the different molecular subtypes. (F) Heatmap of the 16 FAM-related genes in different subtypes and their association with clinical characteristics. (G) Alluvial diagram showing the changes of patients’ cluster, age, TNM stage, and race. demographic. (H) Box plot showed the difference of immune infiltration assessed with CIBERSORT in the high-risk compared to the low-risk group. (I) Box plot showed the difference of immune cell subtypes validated by ssGSEA algorithm in the high-risk compared to the low-risk group. *, $\mathrm { P } { < } 0 . 0 5$ ; **, $\mathrm { { P } { < } 0 . 0 1 }$ ; ***, $\mathrm { P { < } 0 . 0 0 1 }$ . BRCA, breast cancer; CDF, cumulative distribution function; CI, confidence interval; diagn, diagnosis; FAM, fatty acid metabolism; M, metastasis; N, node; NK, natural killer; ssGSEA, single-sample gene set enrichment analysis; T, tumor; TNM, tumor-node-metastasis.

![](images/2ca6cdb5e43247835e1812948ef2c585d2a0c81a38f0bf819f7a48af683b0ee1.jpg)  
A

![](images/c5a6153420c8e41e1d3453bbbed61f0ac414de9e82d9c6afb4177e49dc1735b9.jpg)  
B

![](images/1ad18c294b151e2d8f48d5faff5e206ee9b4723403dc6bcb9a906a41c62b94fd.jpg)  
C

![](images/f6d9ffacbec99b761452ac446c921f622d0866e6ca14722dfe0e7acedad24ede.jpg)  
D

![](images/47c699e252d9e800403ec38bcbcf8ec998c24f197d80b8ec39ab3ab39eead806.jpg)  
E

![](images/979ce8826617ed515ae08d03783454d1c26115978527512d878077511d080044.jpg)

![](images/c3b551f18d6cfb95bfbffd32539dbc8b03e80e6a33316596bee9410406ffae6e.jpg)

![](images/7cdf8f5b045ea62a57b707cb6040387807d2aef44806122d793fa1b0850d98f9.jpg)

![](images/d95da8d17c3f6077fcfb5788b2a6b0ee163b41e7a66d37309b9ea107c83a93bb.jpg)

![](images/d790de37cf0f7944175f39f6c884d8dade8381020298b961f98261a2346c53ec.jpg)

![](images/1e21a033ff40e583fbc06e04ef48d3b759c494af7a3cb96800847b804f03d234.jpg)  
  
Figure 3 Construction and validation of FAMGM through the machine learning-based integrative program. (A) Through a comprehensive computational framework, a combination of 101 machine learning algorithms was generated. The C-index of each model was calculated through the TCGA-BRCA and GSE96058 cohorts and sorted by the average C-index. (B,C) The number of signatures determined by the minimum error of CoxBoost and RSF algorithms and the importance of the nine most valuable genes. (D) Kaplan-Meier survival curves for risk groups in TCGA-BRCA. (E) Kaplan-Meier survival curves for risk groups in GSE96058. (F) ROC curves for TCGA-BRCA and GSE96058 cohorts. (G) Comparison between the FAMGM and the other published models in the TCGA-BRCA. AUC, area under the curve; BRCA, breast cancer; C-index, concordance index; FAMGM, fatty acid metabolism-related gene prognostic model; ROC, receiver operating characteristic; RSF, random survival forest; TCGA, The Cancer Genome Atlas.

0.987, and 0.991, respectively. However, in the GSE96058 validation cohort, the AUC values were approximately 0.6 (Figure 3F). To facilitate a comprehensive comparison between FAMGM and other prognostic signatures, we incorporated previously published models into the TCGA-BRCA dataset. Notably, FAMGM exhibited superior AUC values relative to all other models in the TCGA-BRCA cohort, underscoring the exceptional predictive performance of our model (Figure 3G).

# FAMGM is an independent predictor for survival of BRCA patients

To clarify the relationship between FAMGM and clinical characteristics in BRCA, we analyzed data from the TCGA-BRCA cohort. Our results showed that the risk score was significantly correlated with age, T, N, and M stages (Figure 4A). Patients in the high-risk group predominantly exhibited features of advanced clinical stages, whereas those in the low-risk group were more likely to present early-stage characteristics. We then performed univariate and multivariate Cox regression analyses to evaluate the association between the risk score, other clinical features, and patient prognosis (Figure 4B,4C). The univariate Cox analysis demonstrated that age, T, N, M stages, and risk score were significantly associated with OS (all $\mathrm { P { < } 0 . 0 0 1 }$ ). In the multivariate Cox analysis, even after adjusting for other confounding factors, FAMGM remained an independent prognostic factor $\mathrm { ( P { < } 0 . 0 0 1 ) }$ . As a result, FAMGM was confirmed to be an independent predictor of prognosis in BRCA patients. To enhance the modeled clinical applicability, we developed a clinicopathological nomogram incorporating age, T, N, M stages, and the risk score, which achieved an optimal C-index (0.887) (Figure 4D). This nomogram provided predictions for 1-, 3-, and 5-year survival, aiding clinical decision-making. The accuracy of the nomogram was validated using calibration curves, which demonstrated a good agreement between the predicted and observed 1-, 3-, and 5-year survival rates (Figure 4E), highlighting the nomogram’s reliable predictive power.

Given the critical role of hormone receptor status in guiding BRCA treatment decisions, we explored the association between FAMGM and the four molecular subtypes of BRCA. The results revealed significant variations in risk scores among intrinsic subtypes. The basal-like and HER2-enriched subtypes exhibited the highest median risk scores, whereas the luminal A subtype showed the lowest $( \mathrm { P } { < } 0 . 0 0 1 $ ) (Figure 4F). This pattern

aligns with the established clinical consensus that basallike and HER2-enriched subtypes are more aggressive and associated with poorer prognoses. Furthermore, analysis of subtype distribution between the high- and low-risk groups demonstrated a significant imbalance, as confirmed by the Chi-squared test $( \mathrm { P } { < } 0 . 0 0 1 )$ ) (Figure 4G). The high-risk group was enriched in basal-like and HER2- enriched subtypes, while the low-risk group predominantly comprised the luminal A subtype, which is typically linked to favorable outcomes. Collectively, these findings indicate that FAMGM-based risk stratification is strongly correlated with the intrinsic molecular subtypes of BRCA.

# Immune and genomic variation landscape in risk groups

Somatic mutations are widely characteristic of BRCA, as demonstrated by our initial mapping of the mutation landscape within the TCGA-BRCA cohort (Figure 5A). The analysis identified missense mutations and singlenucleotide polymorphisms as the most prevalent among the different categories of mutations, with $\mathrm { C } { > } \mathrm { T }$ transitions being the most common type of single-nucleotide variation. We then quantified the mutation frequency for each gene across the samples and visualized the top 20 mutated genes’ mutation profiles in both high- and low-risk groups using a waterfall plot (Figure 5B). This analysis encompassed 955 BRCA samples, with mutations detected in 821 samples, corresponding to a mutation rate of $8 5 . 9 7 \%$ . TP53, a wellknown tumor suppressor gene, had the highest mutation frequency in both groups, with a higher mutation frequency observed in the high-risk group compared to the lowrisk group. Given the significance of TMB in predicting patient responses to immunotherapy, we assessed the correlation between the risk score and TMB. The TMB values were log-transformed as depicted in Figure S3. The results demonstrated a statistically significant difference in TMB between the high- and low-risk groups, with the high-risk group showing elevated TMB levels (Figure 5C). Additionally, the risk score was found to be significantly positively correlated with TMB (Figure 5D). Furthermore, leveraging the TIMER database, we employed seven different algorithms to analyze immune cell profiles between the risk groups. The findings revealed that 87 immune cell types were significantly correlated with the risk score $( \mathrm { P } { < } 0 . 0 5 )$ (Figure 5E). Notably, most immune cell levels were inversely correlated with the risk score, indicating that patients in the low-risk group may exhibit higher levels of immune cell infiltration.

![](images/b16fdd8a83220eaba0b7c2a27ba036a10ea188588994a37f59be50490aaf3b79.jpg)

![](images/b724a97b9ac014cef0b987de2cde64ea781fdbef17c2bdc2cca6c381fb38ccd1.jpg)

![](images/fd4ad84857b7631190e3b10df0193572f4f624209ec0fe7e50c78196f0a14d94.jpg)

![](images/83d675cd5297bfd4923942594110548469ca65c9da23950fd643d984b17de8fe.jpg)

![](images/a99b7ff4b89953ee78527a531c232c3a30ffa8da811a5746b31c74112151ddae.jpg)

![](images/cc81a707dee75207aeca1f3afdd7c485854ac7f0b22f940dad67341294ca3b9d.jpg)

![](images/2dd021c9076297eea5733ce4b80b0e565101c2775551b72fc04f874c09c0b35e.jpg)  
Figure 4 Construction of the nomogram relying on Riskscore and clinical parameters. (A) Heatmap displaying the relationship between Riskscore and clinical characteristics. (B) Univariate Cox regression analysis of the Riskscore and clinical characteristics in the TCGA-BRCA cohort. (C) Multivariate Cox regression analysis of the Riskscore and clinical characteristics in the TCGA-BRCA cohort. (D) The nomogram based on TNM stage, age, and risk score. (E) Calibration curve to evaluate the consistency of predicted and actual OS. (F) Boxplot illustrating the distribution of risk scores across the four molecular subtypes of BRCA. (G) Stacked bar plot depicting the proportional distribution of the four molecular subtypes between the high- and low-risk groups. *, $\mathrm { P } { < } 0 . 0 5$ ; **, $\mathrm { { P } { < } 0 . 0 1 }$ ; ***, $\mathrm { P { < } 0 . 0 0 1 }$ . BRCA, breast cancer; CI, confidence interval; HER2, human epidermal growth factor receptor 2; M, metastasis; N, node; OS, overall survival; T, tumor; TCGA, The Cancer Genome Atlas; TNM, tumor-node-metastasis; y, years.

![](images/20ac82ac42395624ed2c4ec3a41cacc56a20507c45ae763084d07db05400db36.jpg)  
A

![](images/ab86c02f2f50b0fed2282d7251d9ad41d5820e4d404f8dacec5be15207daad92.jpg)  
B

![](images/3a2e92eb7b9f7bde47dd6b5a44c0779af2f2e43d8e3b5da900e58407e990afd3.jpg)  
C

![](images/d4bdca05da0a950d65838d89f42e957c671a09995372751941042b840cbdbdcb.jpg)  
E

![](images/755a8a7a53410f1f236b5fa23fa60cf19505a353f6ad327bf3206fb2caa6fc30.jpg)  
D   
Figure 5 Immune and genomic variation landscape associated with FAMGM. (A) The somatic mutation profile for the TCGA-BRCA cohort. (B) Waterfall plots showing the clusters of genes with the highest frequency of somatic mutations in high- and low-risk groups. (C) Comparisons of TMB expression between the high- and low-risk groups. (D) Correlation analysis between the Riskscore and TMB expression. (E) The bubble plot showed the correlation coefficients between various types of immune cells and FAMGM. BRCA, breast cancer; FAMGM, fatty acid metabolism-related gene prognostic model; SNV, single nucleotide variation; TCGA, The Cancer Genome Atlas; TMB, tumor mutational burden.

# Predictive effects of FAMGM in immunotherapy

Immunotherapy has become a cornerstone in the treatment of many cancers. We evaluated differences in immunerelated scores, including CD8A/PD-L1 expression level, MSI score, CYT score, and TLS score, between high- and low-risk groups to predict their response to immunotherapy. The analysis revealed significant correlations between CD8A/PD-L1 expression level, TLS score, and the risk score, with both displaying a significant inverse relationship with the FAMGM score (Figure 6A,6B, Figure S4A,S4B). Furthermore, the high-risk group exhibited a lower TIDE score compared to the low-risk group, and the TIDE score was significantly negatively correlated with the FAMGM score (Figure 6C,6D). These findings suggest that the highrisk group may represent an immune subtype that is more responsive to immunotherapy and could derive greater benefits from it. Additionally, to investigate the potential connection between our model and drug sensitivity, we utilized the GDSC database to analyze the $\mathrm { I C } _ { 5 0 }$ values of 138 chemotherapeutic agents in BRCA samples, assessing the relationship between risk score and drug efficacy. The results identified 80 drugs with significantly different $\mathrm { I C } _ { 5 0 }$ values between the high- and low-risk groups $( \mathrm { P } { < } 0 . 0 1 )$ (table available at https://cdn.amegroups.cn/static/public/ tcr-2025-1424-3.xlsx), with the most significant differences observed for rapamycin, erlotinib, and LFM-A13. Notably, the $\mathrm { I C } _ { 5 0 }$ values for these three drugs were higher in the high-risk group (Figure 6E-6G). Overall, these findings indicated a potential link between our model and immune markers as well as drug sensitivity, offering valuable insights for personalized treatment strategies in BRCA.

# The model genes affect the progression of BRCA through the involvement of macrophages

Single-cell sequencing data from 26 BRCA patients were annotated using clearly defined marker genes (Figure 7A, Figure S5A). The pie chart (Figure S5B) illustrates that TNBC patients exhibit higher percentages of macrophages and B cells infiltration compared to other BRCA types, while $\mathrm { E R } +$ patients show higher percentages of endothelial and epithelial cells. We then assessed the expression and distribution of FAMGM model genes across the six cell types, as shown in FeaturePlot and violin plots (Figure 7B, Figure S5C). Further, using the ssGSEA algorithm, we calculated the FAMGM model gene scores for each cell type (Figure 7C). Notably, FAMGM was more highly enriched in

macrophages compared to other cell types. Therefore, the role of FAMGM in macrophages was further investigated.

We isolated macrophages characterized by CD68 and CD163 expression levels (Figure S5A) and categorized them into seven subgroups (Figure 7D). All macrophages were then stratified into high and low groups according to the median FAMGM score. To elucidate the impact of FAMGM on tumor progression, we analyzed gene pathways associated with tumor progression in both groups. The results demonstrated that the high FAMGM group exhibited significant activation of key tumor progression pathways, including AKT, MAPK, NF-KB, NOTCH, p53, and TGFB signaling pathways (Figure 7E). Further GSEA enrichment analysis revealed significant activation of the pentose phosphate and glycolysis/gluconeogenesis pathways, as well as upregulation of arachidonic acid, $\beta .$ -alanine, butyrate, fatty acid, pyruvate, and tryptophan metabolism in the high FAMGM group (Figure 7F, Figure S5D). This suggested that FAMGM may influence the metabolic reprogramming of macrophages. To test this hypothesis, we performed metabolic activity analysis using the “scMetabolism” package, which revealed metabolic pathways such as fatty acids and glycolysis were significantly upregulated in macrophages from the high FAMGM group (Figure 7G). The upregulation of these metabolic pathways indicated an enhanced capacity for tumor progression, emphasizing the high metabolic characteristics of cancer cells. Thus, our findings suggested a strong association between FAMGM enrichment in macrophages and the malignancy of tumor progression.

# Analysis of differentiation trajectory and cell communication of macrophages

Previously, FAMGM was found to be significantly enriched in macrophages. Given the functional plasticity of macrophages in the tumor microenvironment, we further examined the relationship between macrophage differentiation trajectories, cell communication, and FAMGM enrichment. CytoTRACE analysis of macrophages (Figure 8A) identified cluster 6 as the differentiation origin, exhibiting the highest differentiation potential, while cluster 5 represented the terminal state. Macrophages in the high FAMGM group exhibited higher CytoTRACE scores, indicating a less differentiated phenotype and significantly increased malignancy (Figure 8B). Pseudotime trajectory analysis revealed dynamic FAMGM enrichment patterns across two cell fates, with differentiation initiated from

![](images/39cac6e34e8e5314bf0e148a004e6b9b42842610028add128bb621cf21ba3f4b.jpg)  
A

![](images/8e5aa720a17693d78b2b94f2cd6368f4ca448a8ab2e2f6044635ea340f222399.jpg)

![](images/657a7fc085a9b255afa587feab32a807b6ad96e0760df8436509309f40ffa2d8.jpg)

![](images/0876f60e5b6cd6e3d790787cb438355f67760e4e80133f2b509a73fa257ad777.jpg)  
B

![](images/55e74860a975aea70fbfb7f35f501189c06091ff92c6cedd4821820426342827.jpg)  
F

![](images/78ab6fd1fecd4a274b04b41c6d86fb91c5246eab8c6eca7864b5a999e9a9df64.jpg)

![](images/4aaa54cfc3d68608c4a0a1ed8633a6e1db24cd06b51ca354a8d15d77bca2307b.jpg)  
C

![](images/e0ed09c09ab3d1a42394500c04ce2e9433ccada48356324728d21390b5a85ee0.jpg)  
G

![](images/ef4b2b7974697583b6e21a2e0edfc8155a2a7dbce3d34c604bf2edcb2e0f56c8.jpg)  
Figure 6 Immunotherapy and drug sensitivity. (A,B) The relationship between the Riskscore and Immune index, including CD8A/PD-L1 expression (A) and TLS score (B). (C) Comparisons of TIDE scores between the high- and low-risk groups. (D) Correlation analysis between the Riskscore and TIDE score. (E-G) Comparisons of $\mathrm { I C } _ { 5 0 }$ levels of chemotherapy drugs between the high- and low-risk groups, including rapamycin (E), erlotinib (F), and LFM-A13 (G). $\mathrm { I C } _ { 5 0 } ,$ half-maximal inhibitory concentration; TIDE, Tumor Immune Dysfunction and Exclusion; TLS, tertiary lymphoid structure.

cluster 6 and maturation progressing from right to left (Figure 8C-8E). The relationship between macrophage developmental trajectories and FAMGM enrichment was further illustrated in Figure 8F and Figure S6A. FAMGM displayed a temporally regulated expression pattern during

differentiation, with ACSL1, ACSL5, ALDH2, APOD, SLC27A2, PSME1, and CNR1 highly expressed in later stages, whereas ECHDC2 and SUCLA2 predominated in early stages (Figure 8G). These findings suggest that FAMGM may contribute to BRCA malignancy progression

![](images/68cc773c94add28cab983f1457ce2556b1346e76ff28e960064598dd455c5ec7.jpg)  
A

![](images/3cb0131db8c4d3125fc920a4a7d33269a4cfacacc14433a51aa62e329e4b4709.jpg)  
B

![](images/6f646606ba6d37d51b685193125e05f35daf315ce3315e1358b95eb8d37e6e5b.jpg)  
C

![](images/9aaabbd56bd87615d316a0fbdf81ff36a54376ad93c3bb917c15f79fa19a1c31.jpg)  
F

![](images/d07718ab65b42e78bde412cf0751b1ba2d75447faae6ca2084121fc64bd0ef53.jpg)

![](images/babb24ce95c91b47f1f4a03033dbfdb60dfe391b767af28d09b58161706ce471.jpg)

![](images/48d8935694852eeba6b30e3d8714eb65e47c504e09956f012b2ebe3e9f040ce4.jpg)  
D

![](images/aeda8789f7cbfb2be8c0816b3bb909d801c513eede7bcce8ad390686b4eae1ba.jpg)

![](images/6e2cfce361e19cfde5c005e63a685c962c11799d8b5e5c8d4493bf198b1da025.jpg)

![](images/9ba111172d30c3457a3d352424f9d277da973063d43adfeb6d5f369851c65e9d.jpg)

![](images/41f7b40f960fc138fb35ba291aae4315ef0ade22121ebce68134365f957a5cc4.jpg)  
F

![](images/f7ec589c52a9a3aaac74c5483d7d23969f4ab0d02e92bdde3ebd9999f9b55593.jpg)

![](images/d710608529b1a492d060dd57eb9f1ffc2849b6d0c9545876eadc49355859d3ed.jpg)

![](images/7aa062485d5dc71ac2d513e073bea1dd699ccc31eadd17ad308decd91e452171.jpg)

![](images/ba71af4a8dd460d58c5847024d00a9a55ca807e2ec40be890b232f999179c0c7.jpg)  
Figure 7 The model genes influence the progression of BRCA through macrophages. (A) UMAP plot showing seven major cell types in BRCA samples. (B) Violin plot showing the expression of FAMGM genes in different cell types. (C) Dot plot showing the expression of FAMGM genes in different cell types. (D) UMAP plot showing seven macrophages’ subsets. (E) Comparisons of the expression levels of 6 signaling pathways between high- and low-FAMGM enrichment groups. (F) Representative GSEA plots. (G) Dot plot highlights the metabolic conditions between high- and low-FAMGM enrichment groups. BRCA, breast cancer; FAMGM, fatty acid metabolism-related gene prognostic model; GSEA, gene set enrichment analysis; UMAP, Uniform Manifold Approximation and Projection.

![](images/97c91f4dc783cd45175346da6185852b44cef97c96e7ff3a23230cfa8965c6d9.jpg)

![](images/50af0124676591e35ea4917616cb752f8d36b78bb11f5e0d83cb2aad5f261393.jpg)

![](images/b01f4c2eb4ca81ab8925283738f954806237513260ad73aed1f95eb291d7f422.jpg)

![](images/5ec4dbb8702b8c6447db788e090d1e13b9bc25cc46f5d300b35081830a2660fe.jpg)

![](images/e183c5fdc2d9de794b7551ca5f53a1176ed76c3099d7a9a993a535c527633989.jpg)

![](images/ef2e6b0eaf79ae9381f306ef1c224e4a12e11ca2d751ebe5b2442d541694bd7e.jpg)

![](images/c4a74ee555a10871a40529bbe958da0db4de1e8ee7e9aee2bba37e18eb5a5bfe.jpg)

![](images/17e7289abc0a4f0e0994a843d8a656b71ad9c22cf03b6d4d5b10f40f65fec3fe.jpg)

![](images/47a2791829d930ca72a821f3a5bf40f48fa3f0e5fc9468439960a9d14148b54d.jpg)

![](images/2c92a5f810faa75ac0fd769e07a671a8b6d617b88e11f9e92f0ee8d939da535b.jpg)

![](images/e960addb9ee7fdc90968ec869a751d4048e2cb87f2086c92be7e8107d91aef39.jpg)

![](images/edfb59911777cda6e7fc799bc93223788fd74e75c43b2a85ba692a568f82f4da.jpg)

![](images/cf821a21d47ef1c453e3425563712c3774b3f5c768bf6c346ee1832633ff2f7d.jpg)  
Figure 8 The relationship between macrophage differentiation trajectories, cell communication, and FAMGM enrichment. (A) Cell differentiation level. (B) Comparisons of CytoTRACE scores between high- and low-FAMGM enrichment groups. (C) Developmental trajectories of macrophages subsets. (D) Trajectories of developmental states of macrophages subsets. (E) Temporal trajectories of macrophages subset development. (F) FAMGM distribution map in macrophages subsets. (G) Heatmap showed pseudotime of model genes. (H,I) Heatmaps depict the differential number (H) and strength (I) intercellular interactions, accompanied by an overview of cell-cell interactions. (J) Heatmaps visualizing ligand-receptor pairs CXCL, EGF, CD86, IL10, APRIL, and ITGB2 signaling pathways in all cell clusters. FAMGM, fatty acid metabolism-related gene prognostic model; ssGSEA, single-sample gene set enrichment analysis.

by dynamically regulating macrophage differentiation.

We next aimed to investigate whether the heightened enrichment of FAMGM in Macrophages coincided with altered intercellular communication in BRCA. To address this, we conducted a CellChat analysis to identify differences in cell communication between the high FAMGM and low FAMGM groups. The results indicated that macrophages in the high FAMGM group had more frequent and stronger interactions with other cells compared to those in the low FAMGM group (Figure 8H,8I, Figure S6B,S6C). To broaden our investigation, we explored additional signaling pathways and discovered that macrophages in the high FAMGM group regulated BRCA via SEMA4, SEMA7, and SELPLG pathways (Figure 8J). Interestingly, our analysis revealed that the high FAMGM group, compared to the low FAMGM group, exhibited increased activation of the CXCL, EGF, CD86, IL10, APRIL, and ITGB2 signaling pathways (Figure S6D). Collectively, these findings indicated that the enrichment of FAMGM in macrophages could potentially regulate the initiation and progression of BRCA through a complex network of signaling pathways.

# The model genes demonstrate high expression levels in malignant areas of BRCA

We sourced ST data from the $1 0 \times$ Genomics website and analyzed two slices, each initially containing 36,601 genes. To investigate FAMGM enrichment patterns across different regions, we analyzed slices 1 and 2 separately (Figure 9A,9B, Figure S7A,S7B) without merging the data. Initially, dimensional reduction and point clustering in each ST array allowed us to identify and categorize spatial locations into different major clusters. Six major cell clusters were identified in slice 1, while eight were identified in slice 2. We examined the expression of model genes in tissue sections. The analysis revealed that ECHDC2, ALDH2, and PSME1 exhibited higher expression in the slices (Figure 9C, Figure S7C). Subsequently, to explore spatial expression features further, we used the ssGSEA algorithm to assess the ST features of FAMGM. We observed that FAMGM was significantly enriched in clusters 2 and 4 of slice 1, and in clusters 6 and 7 of slice 2 (Figure 9D, Figure S7D). Figure 9E and Figure S7E displayed the enrichment levels of model genes within the spatial locations of the slices. To further explore the malignancy within regions of high FAMGM enrichment, we conducted chromosomal CNV analysis on two slices using SPATA2 (Figure 9F, Figure S7F). The resulting CNV heatmaps were depicted in Figure 9G

and Figure S7G. In the first slice, significant amplification events were observed on chromosome 1. Clusters 2 and 4, which were enriched in FAMGM, predominantly exhibited amplifications on chromosomes 1, 6, 12, and 17, and a deletion on chromosome 4 (Figure 9H). Similarly, in the second slice, the primary chromosomal alteration was an amplification event on chromosome 1. Clusters 6 and 7, which were enriched in FAMGM, demonstrated amplifications on chromosomes 1, 11, and 12, a deletion on chromosome 16, and a tendency for amplification on chromosome 17 (Figure S7H). We further analyzed the average CNV distribution across chromosomes 1, 6, 12, and 17 in both slices, finding that regions with high FAMGM enrichment frequently displayed CNV events (Figure 9I, Figure S7I).

Lastly, under the Creative Commons Attribution (CCBY) license, we employed the HPA database (https://www. proteinatlas.org/) to validate the expression of the model genes at the protein level in BRCA and adjacent normal tissues. Immunohistochemical analysis revealed higher protein expression levels of SUCLA2, APOD, and PSME1 in BRCA samples, with lower levels observed in normal tissues (Figure S8). Collectively, these findings suggested an accumulation of CNV events in regions of high FAMGM enrichment, indicating that these regions were associated with malignant characteristics, and implying a potential spatial correlation between the high expression of model genes and increased tumor malignancy.

# Discussion

Tang et al. developed a prognostic model for FAM in BRCA using univariate Cox and LASSO analyses (29). Similarly, Qian et al. employed the LASSO-Cox method to create gene signatures associated with FAM to predict BRCA prognosis and immune response (30). However, these models often depend on individual preferences for algorithm selection or lack validation across multiple datasets, which can result in suboptimal performance.

This study systematically elucidated the pivotal role of FAMGM in BRCA progression and their clinical translational potential. Through integrated genomic analysis, 132 DEGs significantly associated with FAM were identified, and their co-occurrence with high-frequency mutations and CNVs in BRCA samples was revealed, indicating that FAM reprogramming is a fundamental molecular hallmark of BRCA. Univariate Cox regression and unsupervised consensus clustering based on survival

![](images/57ab35aa2b783658e7e807f8f8f0194189d048ac8ff12afd8efb53c5b7dabca3.jpg)  
A

![](images/ade8ca6ea133ffd9fdf67ddd2155489923b9d8e308baa46cd0186d4fe498a549.jpg)  
Ident 0 1 2 3 4 5

![](images/58948c84945fa2a792338abf88be27f52e56ea680fdb339e79290a5fbaec54d8.jpg)  
B

![](images/3eda5fc67bfdcaee0facd0838c0ec224f1680c26b8eeb1c65dbb541515865879.jpg)  
C

![](images/3331683f42376e1d29ebcce6f9b76f81a21f4ed5d0a608be1e0a2c7e8592a176.jpg)  
D

![](images/8b698e6f2817e0ddf5a80c694bd3aa89c368a0d264e3168b31ff390a0527dc69.jpg)  
E

![](images/fdb7f18b6e7d0105a235ecb2ed2774f81655aafef4b24ee65c4826f8da844936.jpg)

![](images/6b6f895685795e15f12ead48789b9d8f64406aadce31d69dfe7f994ff638148f.jpg)

![](images/359aa5f5e2c03dd2dde32fb97ac36f8bacae2cd227b148e72f0566772e228efe.jpg)  
I   
Figure 9 Regions of high FAMGM enrichment accumulate chromosomal alterations. (A) ST map for slide 1 of tumor tissues in BRCA. (H&E staining, $1 0 \times )$ . (B) UMAP plot showing the six spot clusters identified using unbiased clustering of the spot clusters in slide 1. (C) ST map of slide 1 illustrating the expression patterns of FAMGM model genes. (H&E staining, $1 0 \times ,$ ). (D) The dot plot depicting enrichment of FAMGM in six spot clusters. (E) Distribution map of FAMGM enrichment in slide 1. (F) ST map of slide 1 illustrates areas (encircled) where FAMGM Enrichment is elevated. (G) The heatmap illustrates extensive CNV in slide 1, with red denoting amplifications and blue indicating deletions. (H) CNV surface plots indicate chromosomal alterations at the spatial resolution of slide 1. (I) Average CNV of chromosomes 1, 6, 12, and 17 in slice 1. BRCA, breast cancer; CNV, copy number variation; FAMGM, fatty acid metabolism-related gene prognostic model; H&E, hematoxylin and eosin; ST, spatial transcriptomics; UMAP, Uniform Manifold Approximation and Projection.

data successfully defined two molecular subtypes (C1/C2) with distinct prognostic outcomes, with the C1 subtype associated with significantly poorer survival compared to the C2 subtype. The FAMGM prognostic model, developed using machine learning algorithms, exhibited outstanding clinical predictive performance, offering a novel tool for precise prognosis assessment in BRCA. Further multiomics analyses demonstrated that single-cell sequencing identified a specific enrichment of FAMGM signature genes in tumor-associated macrophages (TAMs), with expression patterns closely linked to protumor signaling pathways and metabolic reprogramming. ST further confirmed the association between FAMGM signature genes and malignant tumor phenotypes. Collectively, these multiomics findings underscore the central role of the FAM regulatory network in BRCA malignancy progression, highlighting its molecular characteristics as potential prognostic biomarkers and providing a theoretical basis for developing therapeutic strategies targeting the tumor metabolic microenvironment.

Machine learning algorithms have emerged as a powerful tool for analyzing multi-omics data, significantly contributing to cancer diagnosis, prognosis prediction, and treatment planning (31). To develop a robust prognostic model, we created a novel computational framework that integrates 101 combinations derived from 10 different machine learning algorithms. Ultimately, we successfully constructed a robust FAMGM, comprising just nine genes (ACSL1, ALDH2, SUCLA2, APOD, ACSL5, CNR1, ECHDC2, PSME1, and SLC27A2). Long-chain acyl-CoA synthetase family members 1 and 5 (ACSL1 and ACSL5) were identified as isoenzymes of the long-chain fatty acid CoA ligase family. ACSL1 was found to promote BRCA invasion and metastasis by activating long-chain fatty acids (32), whereas ACSL5 exhibited pro-apoptotic, tumor-suppressive functions that potentially influenced BRCA prognosis (33). ALDH2, an aldehyde dehydrogenase critical for maintaining tumor cell stemness, was highly expressed in triple-negative and luminal B subtypes of BRCA (34). The SUCLA2 enhanced cancer cell resistance to anoikis by regulating redox homeostasis, positioning it as a potential tumor regulator (35). APOD inhibited BRCA cell proliferation and served as a favorable prognostic biomarker (36). CNR1, a G protein-coupled receptor in the endocannabinoid system, had a role in BRCA that remained to be fully elucidated (37). ECHDC2 is involved in fatty acid $\beta \cdot$ -oxidation and is predicted to disrupt cancer cell energy supply by inhibiting glycolysis and shifting metabolism towards oxidative phosphorylation,

thereby suppressing cancer progression (38). PSME1 is a component of immunoproteasome, playing a key role in the presentation of tumor antigens via major histocompatibility complex (MHC) class I molecules. SLC27A2 encodes a protein involved in regulating lipid metabolism and potentially impacts tumor progression, making it a prospective therapeutic target in BRCA (39). Based on the median FAMGM levels, survival rates were lower in the high-risk group compared to the low-risk group across both training and validation cohorts. It is important to note that overfitting remains a significant challenge when modeling large-scale biological data and predicting disease outcomes using machine learning algorithms. Prognostic models often exhibit strong performance in training datasets but may underperform in validation datasets due to excessive complexity (40). To mitigate overfitting, we utilized the average C-index from both validation and training sets as a ranking criterion, minimizing overfitting effects. Notably, our carefully curated FAMGM model demonstrated superior predictive value in the TCGA dataset compared to other published models, highlighting the unique predictive capabilities of our algorithm.

In the context of immunotherapy, PD-L1, MSI, and TMB are typically regarded as the three most definitive predictive biomarkers (41). While there was no significant difference in MSI between the two groups, our study observed higher TMB and PD-L1 levels in the high-risk group. This finding suggests that patients in the high-risk group may respond more favorably to immune checkpoint inhibitors, potentially indicating stronger antitumor immunity. The TIDE tool, commonly used to predict the likelihood of tumor immune evasion, showed elevated scores in the low FAMGM group, supporting the link between immune evasion and low FAMGM and suggesting a higher sensitivity to immunotherapy in the high-risk group. This aligns with our analysis, highlighting that FAMGM might be a valuable biomarker for early identification of patients likely to respond to immunotherapy.

Furthermore, our study offers insights into the relationship between FAMGM characteristics and drug sensitivity in BRCA patients. We observed a significant correlation between the $\mathrm { I C } _ { 5 0 }$ values of certain chemotherapy drugs and FAMGM expression levels. Notably, FAMGM was most strongly correlated with rapamycin, erlotinib, and LFM-A13, with the low FAMGM group showing increased sensitivity to these three drugs. Previous studies have reported that rapamycin can prevent cyclophosphamideinduced loss of primordial follicles and inhibit tumor

proliferation in BRCA xenograft mouse models (42). Combining rapamycin with itraconazole can arrest cells in the G0/G1 phase of the cell cycle, potentially serving as a therapeutic option for patients with TNBC (43). Erlotinib has also been demonstrated to effectively inhibit the growth of cancer cells and the characteristics of cancer stem cells in TNBC when used in conjunction with monensin. This combination regulates both the EGFR/ERK and PI3K/ AKT signaling pathways and reduces the protein levels of SOX2 and CD133 (44). LFM-A13, a specific inhibitor of Bruton’s tyrosine kinase and Polo-like kinases, has been shown to suppress 7,12-dimethylbenz(a)anthracene (DMBA)-induced BRCA progression in mice by inhibiting cancer cell proliferation and promoting apoptosis. Importantly, LFM-A13 does not harm cells of the immune system or other tissues and demonstrates enhanced efficacy when combined with paclitaxel (45). This combination could represent a promising strategy for BRCA treatment.

Currently, single-cell sequencing is extensively used in cancer research to reveal genetic and transcriptomic differences between individual cells. This technology can capture variations in gene expression, metabolic states, and other characteristics among different tumor cells, providing a precise assessment of gene functions within specific cell types and elucidating the molecular mechanisms underlying tumor initiation and progression (46). In our study, the core FAMGM genes were found to be significantly enriched in macrophages. TAMs, including classically activated M1 macrophages, M2 macrophages, and unactivated M0 macrophages, were regarded as critical components of the tumor microenvironment. M1 macrophages exhibited pro-inflammatory properties by secreting proinflammatory cytokines to activate the immune system and promote antitumor immunity (47). In contrast, M2 macrophages, which possessed limited antigen-presenting capabilities, were observed to secrete anti-inflammatory cytokines that promoted tumor growth, invasion, and metastasis, thereby facilitating tumor progression (48). The link between FAM and macrophages was primarily demonstrated through metabolic reprogramming that regulated macrophage function, thus affecting immune regulation and tumor progression. TAMs were seen to support immunosuppression and tumor advancement via fatty acid oxidation, characteristic of the M2 phenotype. In liver cancer, FAM reprogramming was reported to enhance the pro-tumor function of TAMs (49), and $\mathrm { S 1 0 0 a 4 + }$ alveolar macrophages were noted to accelerate precancerous lung lesions through palmitic acid metabolism (50). In our study,

FAMGM genes were shown to activate signaling pathways in macrophages, such as AKT, p53, and NF-γB, as well as metabolic pathways including the pentose phosphate pathway and glycolysis. Previous studies demonstrated that AKT activation upregulated fatty acid synthase (FASN) to enhance fatty acid synthesis and drive tumor growth (51), while NF-γB pathway activation promoted the secretion of pro-inflammatory factors (e.g., IL6 and TNF-α), induced lipolysis, and released free fatty acids (FFAs) for tumor utilization (52). These findings advanced our understanding of the role of FAMGM in BRCA and its association with malignant tumor progression. Future efforts will focus on elucidating the specific roles of each model gene within cellular populations and further exploring the complex relationship between FAM and BRCA.

Nevertheless, there are certain limitations in this study. Firstly, the training dataset we utilized comes from the TCGA database, where there is a notable disparity in the number of cancers versus normal samples. Secondly, the data were entirely sourced from public databases, which may lead to selection bias, and the quality of genomic data could directly influence the accuracy and reliability of our findings. Thirdly, we categorized BRCA samples into high and low FAMGM groups based on the median FAMGM score, but identifying an optimal FAMGM cutoff for better stratification of BRCA patients might be more suitable. Lastly, this study is based on a retrospective analysis, and its conclusions require validation through larger-scale prospective studies. Additionally, further in vivo and in vitro experiments are necessary to substantiate our findings.

# Conclusions

Our study developed a robust prognostic model based on FAM-related genes. Through consensus clustering, we identified two molecular subtypes of BRCA, uncovering their distinct prognostic outcomes and clinical characteristics, which may enhance the molecular classification of BRCA. By employing a machine learning algorithm framework, we established FAMGM, which demonstrated superior performance across multiple cohorts. FAMGM serves as an effective tool for accurately predicting patient prognosis and identifying patient groups that are more likely to benefit from immunotherapy or chemotherapy, thereby providing a scientific basis for personalized treatment decisions. In essence, our study clarifies the potential biological roles of FAM-related genes in BRCA, offering a theoretical foundation and background

support for future clinical translational research.

# Acknowledgments

None.

# Footnote

Reporting Checklist: The authors have completed the TRIPOD reporting checklist. Available at https://tcr. amegroups.com/article/view/10.21037/tcr-2025-1424/rc

Peer Review File: Available at https://tcr.amegroups.com/ article/view/10.21037/tcr-2025-1424/prf

Funding: This work was supported by the National Natural Science Foundation of China (No. 82200540), the Shanghai Changning District Health Care Committee Youth Project (No. 2023QN224), and the Shanghai Municipal Science and Technology Commission-Morning Star Cultivating Program (No. 22YF1458400).

Conflicts of Interest: All authors have completed the ICMJE uniform disclosure form (available at https://tcr.amegroups. com/article/view/10.21037/tcr-2025-1424/coif). The authors have no conflicts of interest to declare.

Ethical Statement: The authors are accountable for all aspects of the work in ensuring that questions related to the accuracy or integrity of any part of the work are appropriately investigated and resolved. The study was conducted in accordance with the Declaration of Helsinki and its subsequent amendments.

Open Access Statement: This is an Open Access article distributed in accordance with the Creative Commons Attribution-NonCommercial-NoDerivs 4.0 International License (CC BY-NC-ND 4.0), which permits the noncommercial replication and distribution of the article with the strict proviso that no changes or edits are made and the original work is properly cited (including links to both the formal publication through the relevant DOI and the license). See: https://creativecommons.org/licenses/by-nc-nd/4.0/.

# References

1. Bray F, Laversanne M, Sung H, et al. Global cancer statistics 2022: GLOBOCAN estimates of incidence and

mortality worldwide for 36 cancers in 185 countries. CA Cancer J Clin 2024;74:229-63.   
2. Guiu S, Michiels S, André F, et al. Molecular subclasses of breast cancer: how do we define them? The IMPAKT 2012 Working Group Statement. Ann Oncol 2012;23:2997-3006.   
3. Yeo SK, Guan JL. Breast Cancer: Multiple Subtypes within a Tumor? Trends Cancer 2017;3:753-60.   
4. Dawson SJ, Rueda OM, Aparicio S, et al. A new genomedriven integrated classification of breast cancer and its implications. EMBO J 2013;32:617-28.   
5. Menendez JA, Lupu R. Fatty acid synthase and the lipogenic phenotype in cancer pathogenesis. Nat Rev Cancer 2007;7:763-77.   
6. Kuo CY, Ann DK. When fats commit crimes: fatty acid metabolism, cancer stemness and therapeutic resistance. Cancer Commun (Lond) 2018;38:47.   
7. Puig T, Vázquez-Martín A, Relat J, et al. Fatty acid metabolism in breast cancer cells: differential inhibitory effects of epigallocatechin gallate (EGCG) and C75. Breast Cancer Res Treat 2008;109:471-9.   
8. Rybinska I, Agresti R, Trapani A, et al. Adipocytes in Breast Cancer, the Thick and the Thin. Cells 2020;9:560.   
9. Röhrig F, Schulze A. The multifaceted roles of fatty acid synthesis in cancer. Nat Rev Cancer 2016;16:732-49.   
10. Monaco ME. Fatty acid metabolism in breast cancer subtypes. Oncotarget 2017;8:29487-500.   
11. Luo Y, Wang H, Liu B, et al. Fatty Acid Metabolism and Cancer Immunotherapy. Curr Oncol Rep 2022;24:659-70.   
12. Xu S, Chen T, Dong L, et al. Fatty acid synthase promotes breast cancer metastasis by mediating changes in fatty acid metabolism. Oncol Lett 2021;21:27.   
13. Yousuf U, Sofi S, Makhdoomi A, et al. Identification and analysis of dysregulated fatty acid metabolism genes in breast cancer subtypes. Med Oncol 2022;39:256.   
14. Jin Q, Yuan LX, Boulbes D, et al. Fatty acid synthase phosphorylation: a novel therapeutic target in HER2- overexpressing breast cancer cells. Breast Cancer Res 2010;12:R96.   
15. Kuo CY, Ann DK. When fats commit crimes: fatty acid metabolism, cancer stemness and therapeutic resistance. Cancer Commun (Lond) 2018;38:47.   
16. Liberzon A, Subramanian A, Pinchback R, et al. Molecular signatures database (MSigDB) 3.0. Bioinformatics 2011;27:1739-40.   
17. Wang Z, Jensen MA, Zenklusen JC. A Practical Guide to The Cancer Genome Atlas (TCGA). Methods Mol Biol 2016;1418:111-41.

18. Barrett T, Wilhite SE, Ledoux P, et al. NCBI GEO: archive for functional genomics data sets--update. Nucleic Acids Res 2013;41:D991-5.   
19. Liu S, Wang Z, Zhu R, et al. Three Differential Expression Analysis Methods for RNA Sequencing: limma, EdgeR, DESeq2. J Vis Exp 2021. doi: 10.3791/62528.   
20. Wu T, Hu E, Xu S, et al. clusterProfiler 4.0: A universal enrichment tool for interpreting omics data. Innovation (Camb) 2021;2:100141.   
21. Wilkerson MD, Hayes DN. ConsensusClusterPlus: a class discovery tool with confidence assessments and item tracking. Bioinformatics 2010;26:1572-3.   
22. Li B, Severson E, Pignon JC, et al. Comprehensive analyses of tumor immunity: implications for cancer immunotherapy. Genome Biol 2016;17:174.   
23. Chu G, Ji X, Wang Y, et al. Integrated multiomics analysis and machine learning refine molecular subtypes and prognosis for muscle-invasive urothelial cancer. Mol Ther Nucleic Acids 2023;33:110-26.   
24. Zhang S, Tong YX, Zhang XH, et al. A novel and validated nomogram to predict overall survival for gastric neuroendocrine neoplasms. J Cancer 2019;10:5944-54.   
25. Mayakonda A, Lin DC, Assenov Y, et al. Maftools: efficient and comprehensive analysis of somatic variants in cancer. Genome Res 2018;28:1747-56.   
26. Fu J, Li K, Zhang W, et al. Large-scale public data reuse to model immunotherapy response and resistance. Genome Med 2020;12:21.   
27. Geeleher P, Cox N, Huang RS. pRRophetic: an R package for prediction of clinical chemotherapeutic response from tumor gene expression levels. PLoS One 2014;9:e107468.   
28. Wu Y, Yang S, Ma J, et al. Spatiotemporal Immune Landscape of Colorectal Cancer Liver Metastasis at Single-Cell Level. Cancer Discov 2022;12:134-53.   
29. Tang Y, Tian W, Xie J, et al. Prognosis and Dissection of Immunosuppressive Microenvironment in Breast Cancer Based on Fatty Acid Metabolism-Related Signature. Front Immunol 2022;13:843515.   
30. Qian L, Liu YF, Lu SM, et al. Construction of a fatty acid metabolism-related gene signature for predicting prognosis and immune response in breast cancer. Front Genet 2023;14:1002157.   
31. Swanson K, Wu E, Zhang A, et al. From patterns to patients: Advances in clinical machine learning for cancer diagnosis, prognosis, and treatment. Cell 2023;186:1772-91.   
32. Qi L, Yao Y, Zhang T, et al. A four-mRNA model to improve the prediction of breast cancer prognosis. Gene

2019;721:144100.   
33. Quan J, Bode AM, Luo X. ACSL family: The regulatory mechanisms and therapeutic implications in cancer. Eur J Pharmacol 2021;909:174397.   
34. Han Y, Fu Y, Shi Q, et al. The ALDH2, IGSF9, and PRDM16 Proteins as Predictive Biomarkers for Prognosis in Breast Cancer. Clin Breast Cancer 2023;23:e140-50.   
35. Boese AC, Kang J, Hwang JS, et al. Succinyl-CoA ligase ADP-forming subunit beta promotes stress granule assembly to regulate redox and drive cancer metastasis. Proc Natl Acad Sci U S A 2023;120:e2217332120.   
36. Bobin-Dubigeon C, Nazih H, Blanchard V, et al. Circulating HDL and Non-HDL Associated Apolipoproteins and Breast Cancer Severity. J Clin Med 2022;11:1345.   
37. Ding F, Qiu C, Li W, et al. CNR1 may reverse progesterone-resistance of endometrial cancer through the ERK pathway. Biochem Biophys Res Commun 2021;548:148-54.   
38. He J, Yi J, Ji L, et al. ECHDC2 inhibits the proliferation of gastric cancer cells by binding with NEDD4 to degrade MCCC2 and reduce aerobic glycolysis. Mol Med 2024;30:69.   
39. Zhang B, Zhang Y, Chang K, et al. Risk assessment model based on nucleotide metabolism-related genes highlights SLC27A2 as a potential therapeutic target in breast cancer. J Cancer Res Clin Oncol 2024;150:258.   
40. Gygi JP, Kleinstein SH, Guan L. Predictive overfitting in immunological applications: Pitfalls and solutions. Hum Vaccin Immunother 2023;19:2251830.   
41. Cho YA, Lee H, Kim DG, et al. PD-L1 Expression Is Significantly Associated with Tumor Mutation Burden and Microsatellite Instability Score. Cancers (Basel) 2021;13:4659.   
42. Tanaka Y, Amano T, Nakamura A, et al. Rapamycin prevents cyclophosphamide-induced ovarian follicular loss and potentially inhibits tumour proliferation in a breast cancer xenograft mouse model. Hum Reprod 2024;39:1519-32.   
43. Wu HT, Li CL, Fang ZX, et al. Induced Cell Cycle Arrest in Triple-Negative Breast Cancer by Combined Treatment of Itraconazole and Rapamycin. Front Pharmacol 2022;13:873131.   
44. Fang T, Hu S, Song X, et al. Combination of monensin and erlotinib synergistically inhibited the growth and cancer stem cell properties of triple-negative breast cancer by simultaneously inhibiting EGFR and PI3K signaling pathways. Breast Cancer Res Treat 2024;207:435-51.

45. Sahin K, Tuzcu M, Yabas M, et al. LFM-A13, a potent inhibitor of polo-like kinase, inhibits breast carcinogenesis by suppressing proliferation activity and inducing apoptosis in breast tumors of mice. Invest New Drugs 2018;36:388-95.   
46. Li L, Xiong F, Wang Y, et al. What are the applications of single-cell RNA sequencing in cancer research: a systematic review. J Exp Clin Cancer Res 2021;40:163.   
47. Wang H, Wang X, Zhang X, et al. The promising role of tumor-associated macrophages in the treatment of cancer. Drug Resist Updat 2024;73:101041.   
48. Cheng H, Wang Z, Fu L, et al. Macrophage Polarization in the Development and Progression of Ovarian Cancers: An Overview. Front Oncol 2019;9:421.

49. Xie Q, Zeng Y, Zhang X, et al. The significance of lipid metabolism reprogramming of tumor-associated macrophages in hepatocellular carcinoma. Cancer Immunol Immunother 2024;73:171.   
50. Zhang W, Ohno S, Steer B, et al. S100a4 Is Secreted by Alternatively Activated Alveolar Macrophages and Promotes Activation of Lung Fibroblasts in Pulmonary Fibrosis. Front Immunol 2018;9:1216.   
51. Zadra G, Photopoulos C, Loda M. The fat side of prostate cancer. Biochim Biophys Acta 2013;1831:1518-32.   
52. Xu R, Ma L, Chen T, et al. Sophorolipid Suppresses LPS-Induced Inflammation in RAW264.7 Cells through the NF- ${ \bf \nabla \cdot } \kappa \mathrm { B }$ Signaling Pathway. Molecules 2022;27:5037.

Cite this article as: Du J, Liu X, Jin Z, Jiang Q, Li Y, Liu C, Wang B, Liu Y. Novel fatty acid metabolism-related molecular subtyping and prognostic signature for breast cancer. Transl Cancer Res 2026;15(1):29. doi: 10.21037/tcr-2025-1424