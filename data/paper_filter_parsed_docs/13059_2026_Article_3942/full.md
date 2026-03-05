# RESEARCH

# Open Access

![](images/8b9b309c05130e8fe8d8ffcab3367a63423b56f05948534414aeb6037826cbba.jpg)

# Evaluating deconvolution methods using real bulk RNA-expression data for robust prognostic insights across cancer types

Minghan Li1†, Yuqing Su1†, Yizhou Tang1 , Yuehfan Lee1 and Weidong Tian1,2,3*

† Minghan Li and Yuqing Su contributed equally to this work.   
*Correspondence: weidong.tian@fudan.edu.cn   
1 State Key Laboratory of Genetic Engineering, Department of Computational Biology, School of Life Sciences, Fudan University, Shanghai, China 2 Children’s Hospital of Fudan University, Shanghai, China 3 Children’s Hospital of Shandong University, Jinan, China

# Abstract

Background: Deconvolution of bulk RNA-expression data unlocks the cellular complexity of cancer, yet traditional pseudobulk benchmarks may not always be reliable in real-world settings where absolute cell proportions are unknown.

Results: Here, we introduce a novel real-data framework, leveraging 18 real bulk RNAexpression cohorts (5,891 samples) across nine cancer types to evaluate fve deconvolution methods based on diferentially proportioned (DP) and prognosis-related (PR) cell types. Across three innovative benchmark scenarios—consistency with scRNAseq, reproducibility across cohorts, and reproducibility of prognostic relevance— ReCIDE and BayesPrism stand out as two robust deconvolution methods. Application of a pan-cancer analysis based on the deconvolution of TCGA cohorts identifes matrix cancer-associated fbroblasts (mCAF) as a prognostic marker with consistent efects across multiple cancers. Building on this fnding, we fnd a prognostic indicator combining classical monocytes and mCAF cell proportions to be signifcant in fve TCGA cohorts, which we further validate in fve independent GEO cohorts.

Conclusions: This study broadens deconvolution benchmarking, ofering actionable tools for precision oncology and guiding method selection for translational research.

# Introduction

Te cellular heterogeneity of cancer critically impacts patient outcomes and treatment strategies, yet unraveling this complexity in clinical samples remains a difcult task [1–4]. Single-cell RNA sequencing (scRNA-seq) has begun to pierce this veil, revealing gene expression at unprecedent resolution [5–7], but its cost restricts large-scale studies linking cell types to patient prognosis [8]. Conversly, bulk RNA-seq and microarray data from repositories like TCGA and GEO [9–12], rich with clinical information, ofer a scalable alternative. Deconvolution methods bridge these domains, estimating cell type proportions from bulk data using scRNA-seq references to probe disease associations [13, 14].

Yet, a notable challenge persists. Despite advances in methods like CIBERSORT [15], DWLS [16], MuSiC [17], Bisque [18], BayesPrism [19], and our recently developed ReCIDE [20], current benchmarking studies for deconvolution methods invariably lean on pseudobulk data or fow cytometry [21–24], assuming known absolute cell type proportions. In real bulk RNA-expression deconvolution, such precision is a mirage, confounded by biological and technical noise, underminging deconvolution’s clinical utility [25, 26]. To address this, we propose a novel benchmark strategy: evaluating methods based on relative changes in diferentially proportioned (DP) cell types—those shifting signifcantly between conditions—a metric robust across datasets and aligned with clinical research priorities.

Here, we assessed fve deconvolution methods across 18 real bulk RNA-expression cohorts from nine cancer types, totalling 5,891 samples using three scenarios: (1) DP cell type alignment with scRNA-seq, (2) reproducibility of DP cell types between cohorts, and (3) reproducibility of prognositic-related (PR) cell types between cohorts. Our analysis suggested that ReCIDE and BayesPrism tend to exhibit robust performance across these benchmarks. Additionally, pan-cancer analyses identifed matrix cancerassociated fbroblasts (mCAF) as a prognostic marker with signifcantly similar efects across multiple cancers. Building on mCAF, we further identifed a combination of cell types—classical monocytes and mCAF (classical_mono $\% + \mathrm { m C A F \% }$ )—as a signifcant prognostic indicator in fve TCGA cohorts, which was further validated across fve independent GEO cohorts. Tis real-data approach not only refnes method selection but also advances precision oncology by linking cellular insights to patient outcomes.

# Results

# Benchmark design

Traditional benchmarks of deconvolution methods typically rely on pseudobulk expression data. However, accumulating evidence indicates that pseudobulk and real bulk RNA-seq represent distinct modalities, and strong performance on pseudobulk does not necessarily translate to reliable performance on real bulk data [25, 26]. We confrmed this discrepancy using a paired breast cancer dataset (GSE176078 [27]), in which each sample was profled by both scRNA-seq and bulk RNA-seq. Pseudobulk profles were generated with SimBu [28], and deconvolution accuracy was assessed using scRNAseq-derived ground truth proportions. As expected, pseudobulk consistently produced higher sample-level Pearson correlation coefcients (PCC) than real bulk (Fig.  1A, Methods). Moreover, method performance rankings were less consistent between pseudobulk and real bulk than within either data type alone $\scriptstyle { p < 0 . 0 0 1 }$ , Fig. 1B, Table S1). Tis fnding suggests that rankings derived from pseudobulk may not be directly transferable to real bulk settings and underscores the necessity of evaluating methods directly on real bulk data. We further observed that commonly used metrics such as averaged samplelevel PCC obscure substantial heterogeneity in cell-type-specifc performance (Fig. 1C).

To address these limitations, we focused our evaluation on diferentially proportioned (DP) cell types, defned by condition-level changes rather than sample-level variation. Because DP cell types refect disease-relevant biological contrasts, they provide a more robust basis for benchmarking. In the GSE176078 dataset, which contains two conditions ( $\mathrm { E R + }$ breast cancer and TNBC), four DP cell types (Monocyte_Macrophage,

![](images/8b0ed7dda59c5fbb3a5cf1d5e3d1814c4ca8ab68382864fa8e87ec8c26d5d029.jpg)

![](images/d4a05b8e6bb8e530839d1e041037cdd9b6d5d67eeb8bd03aa4d48c302ee919d8.jpg)

![](images/71222db2badddd67f9a7fb112b218c28248610c870b538e9a166b472b2f0884a.jpg)

![](images/0463543d74aaa731e778999588895021092c98d4d7d9c601bcecaf4d7e8fd34a.jpg)

![](images/ff283e9b7329dabed1340d92664550f7a50fd2195bf191c1f7e2e491f43120c1.jpg)  
Fig. 1 Rationale for evaluating diferentially proportioned (DP) cell types. A Sample-level PCCs across pseudobulk and real bulk cohorts. B Consistency of method rankings within pseudobulk and real bulk cohorts, and between these two data types. C Consistency of method rankings between average sample-level PCCs and cell type-level PCCs, and across diferent cell types. D Consistency of method rankings between DP and non-DP cell types in real bulk cohorts. E Rankings of cell type-level PCCs for DP and non-DP cell types in real bulk cohorts. In panels (B-D), ranking consistency was quantifed using Spearman correlation

Cycling_Myeloid, DCs, and Endothelial_CXCL12) were identifed from scRNA-seq data using a Wilcoxon test $\mathrm { ( F D R < 0 . 2 ) }$ ). Tese DP cell types exhibited signifcantly higher method ranking consistency $( p < 0 . 0 0 1 )$ and generally greater estimation accuracy than non-DP cell types in real bulk data (Fig. 1D, E, Fig. S1). Tus, focusing on DP cell types reduces noise from irrelevant variation while highlighting disease-related signals.

Importantly, DP cell types can be identifed using condition-level diferences without requiring matched scRNA-seq and bulk data, and they are expected to remain consistent across cohorts with the same disease contrast. Tis enables reproducibility to be assessed directly from bulk datasets. Building on this rationale, we designed three benchmark scenarios.  Te frst evaluates the consistency of DP cell types between deconvolution results and scRNA-seq data. Te second assesses the reproducibility of DP cell types across independent bulk cohorts. Te third extends the concept by defning prognosisrelated (PR) cell types, whose proportions are signifcantly associated with survival, and evaluates their reproducibility across cohorts where survival data are available. Together, these scenarios address both biological relevance and clinical utility, aligning the benchmarks with translational research priorities.

For benchmarking, we selected fve widely used deconvolution methods that had previously ranked among the top performers (CIBERSORT [15], DWLS [16], MuSiC

[17], Bisque [18], and BayesPrism [19]) (Cobos et  al. [22], 2020; Chu et  al. [19], 2022) and incorporated our newly developed method, ReCIDE [20] (Fig. 2A, B). During preliminary analyses, we found that Bisque exhibited reference-dependent bias: its results

![](images/d2d3ad76e8f61338769aa69b1f2c59515becad0d3ecf064459ffeb37371b1507.jpg)

![](images/920a8c738d3acf42fe3374b6455f717e26055582db10438e39768f60a7ee102f.jpg)

![](images/ca44d68a491a495a3fb5445afb8cf44337a685bf121882d8a9ad987b8130ad38.jpg)

Fig. 2 Schematic representation of the benchmarking study and the experimental design of our research. A Summary of datasets, deconvolution methods, and evaluation metrics involved in this study. B-E Illustration of the three evaluation scenarios. C Scenario 1 assesses consistency of diferentially proportioned (DP) cell types between deconvolution results and scRNA-seq data. D Scenario 2 evaluates reproducibility of DP cell types across TCGA and GEO cohorts. E Scenario 3 examines reproducibility of prognosis-related (PR) cell types across TCGA and GEO cohorts   
![](images/6f1cf36cd55488861222566c16f2d8fb05b83d4646810aae9279a3339c65a767.jpg)  
representtheitldddlrisimrdio

varied substantially with shifts in cell type proportions in the scRNA-seq reference, a behavior not observed in other methods (Fig. S2). Because this bias could confound assessments of DP consistency across cohorts, Bisque was excluded from all subsequent analyses.

We initially assembled datasets from 10 cancer types representing 13 cancer entities (including subtypes), with each cancer type comprising one scRNA-seq cohort and two bulk cohorts (one from GEO and one from TCGA), all corresponding to the same disease contrast conditions. Tese contrast conditions include tumor vs. adjacent normal tissue (for seven cancers) and cancer subtypes (for three cancers). For DP and PR-based evaluations, eight cancer types and fve cancer entities were selected, based on sample size or available survival information (Table S2, Methods). Detailed information on data acquisition and DP/PR cell type identifcation is provided in the "Methods" and Data Availability section.

# Consistency of DP cell types between deconvolved bulk and scRNA‑seq data

We assessed how well deconvolution methods identify diferentially proportioned (DP) cell types in real bulk expression data by comparing their results with those defned by scRNA-seq, using fve methods. Te F1-score served as the primary evaluation metric. We applied both conservative and permissive criteria to account for discrepancies in sample sizes between scRNA-seq and bulk cohorts (Fig.  3A). Under conservative criteria, precision represents the fraction of deconvolution-identifed DP cell types that are confrmed in scRNA-seq, whereas under permissive criteria, precision additionally includes cell types whose proportional changes exhibit trends consistent with the deconvolution results, even if they are not statistically DP in scRNA-seq. Recall measures the proportion of scRNA-seq DP cell types recovered by deconvolution. Te calculations for recall, precision, and F1-score are detailed in the "Methods" section.

We began by analyzing colon adenocarcinoma (COAD), which includes a large scRNA-seq cohort of 35 normal and 53 tumor samples with 19 cell types. For the evaluation, we excluded three cell types with extremely low proportions in either condition (Methods). From the scRNA-seq dataset, we identifed 12 DP cell types, including seven enriched and fve reduced in tumors (Fig.  3B). While deconvolution methods showed variations in absolute proportions (e.g., median proportion of B cells in tumor vs. normal tissue: 0.031 vs. 0.10 in scRNA-seq vs. BayesPrism 0.087 vs. 0.171, DWLS 0.135 vs. 0.184, ReCIDE 0.176 vs. 0.184 in GEO-COAD; Fig. S3), the relative trends from Bayes-Prism, DWLS, and ReCIDE closely matched scRNA-seq fndings. Tese methods consistently detected a signifcant downregulation of B cells in tumors, demonstrating their ability to capture proportional shifts even when absolute values difered.

Next, we assessed F1-scores to evaluate consistency between deconvolution methods and scRNA-seq-defned DP cell types. Under conservative criteria, BayesPrism achieved the highest F1-score of 0.57 (8/16 DP cell types validated; recall 0.67, precision 0.5), followed by ReCIDE at 0.54 (7/14 validated; recall 0.58, precision 0.5). MuSiC lagged behind with a low F1-score (0.12, recal $= 0 . 0 8 3$ , precision $= 0 . 2$ ).  Under permissive criteria, all methods showed improved F1-scores. For example, BayesPrism’s F1-score increased to 0.68 (precision $= 0 . 6 9$ ), ReCIDE’s to 0.64 (precision $= 0 . 7 1$ ), and MuSiC’s to 0.14 (precision $_ { . = 0 . 4 }$ ).

![](images/6e4663f7ba43fe9634645095457e42df403c0e4108cfd254f4c8b7d30b237a73.jpg)

![](images/6f1b76fc4824e238269ec362f6440978a45877749b91bed242c59441a1aee588.jpg)

![](images/3cab8fec00a49fcbc110e890f49159c44f9a92ee57436d275dc706fb113dc911.jpg)

![](images/a58316ef77ebe38193544bfd30b10516cbe1a2a2e256cb999981ecd96553dc9d.jpg)  
Fig. 3 The consistency between the DP cell types identifed by the deconvolution methods and the scRNA-seq reference. A Detailed description of the calculation for conservative and permissive F1-score. B Detailed representation of conservative and permissive F1-score within the GEO-COAD dataset. C, D Results of the consistency between deconvolution results and scRNA-seq standard across eight cancer types for fve methods. PRAD was excluded because no DP cell types were detected in its scRNA-seq data. C Conservative F1-scores. D Permissive F1-scores

We also observed that MuSiC and CIBERSORT frequently assigned zero proportions to some cell types, such as NK cells in the GEO-COAD cohort, where MuSiC and CIBERSORT assigned zero proportions to $9 9 . 0 \%$ and $8 1 . 9 \%$ of samples, respectively (Fig. S4). To avoid bias from overestimating consistency due to unsuccessful deconvolution, we excluded samples where the estimated proportion of a cell type was below $0 . 1 \%$ when evaluating the signifcance of proportion changes (Methods). Tis exclusion

likely contributed to the lower consistency observed between MuSiC, CIBERSORT, and scRNA-seq trends.

Expanding our analysis to eight cancer types, BayesPrism and ReCIDE demonstrated superior consistency with scRNA-seq-derived DP cell types (Fig.  3C, D). Tese two methods showed minimal diferences between the two metrics (0.35 vs. 0.33 for conservative F1-score, 0.44 vs. 0.46 for permissive F1-score), both outperforming DWLS, the third-ranked method, by over $1 5 \%$ in both metrics. In contrast, MuSiC and CIBER-SORT had lower F1-scores, with conservative F1-scores of 0.24 and 0.22, and permissive F1-scores of 0.28 and 0.29, respectively, refecting their limitations in handling heterogeneous data within this framework. Te average F1-scores of most methods were higher under permissive conditions, as deconvolution-defned DP cell types were easier to validate under these criteria, leading to higher precision and F1-scores (Fig. S5).

To evaluate the impact of minor DP cell types (defned as those with $< 1 \%$ abundance in either condition in scRNA-seq), we repeated the analysis excluding these cell types. Te ranking performance remained largely consistent with the full analysis (Fig. S6), demonstrating the robustness and stability of the DP-based benchmark evaluation.

In summary, BayesPrism and ReCIDE are the top performers in this benchmark scenario. Teir consistent alignment with scRNA-seq data far surpasses that of other methods, highlighting their higher clinical utility.

# Reproducibility of DP cell types across deconvolved bulk cohorts

Assessing the reproducibility of diferentially proportioned (DP) cell types across bulk cohorts with matching disease conditions is crucial for real-world applicability. Tis was demonstrated by Fonseca et  al.’s validation [29] of ciliated endometrial-type epithelial cells enrichment in multiple ovarian cancer cohorts using MuSiC. In this benchmark analysis, we evaluated the reproducibility of DP cell types across paired bulk cohorts using fve deconvolution methods.

Reproducibility was measured  using the Jaccard index (Jaccard), which calculates the overlap of DP cell types between paired cohorts. Accuracy was assessed using the F1-score, which compares shared DP cell types to those defned by scRNA-seq (Fig. 4A). We applied both conservative and permissive criteria: conservative criteria required statistical signifcance in both cohorts for a shared DP cell type, while permissive criteria accepted a signifcant association in one cohort with a consistent trend in the other. For F1-scores, precision is the fraction of shared DP cell types matching scRNA-seq among all discovered shared DP cell types, while recall measures the proportion of scRNA-seq DP cell types recovered among shared ones, balancing both metrics (Methods).

We frst assessed reproducibility in colon adenocarcinoma (COAD), where 12 DP cell types were identifed from the scRNA-seq dataset. Under conservative criteria, ReCIDE detected 15 DP cell types across TCGA and GEO cohorts, with 8 shared (Jaccard $= 0 . 5 3$ ) (Fig. 4B). Of these eight, fve showed consistent trends with scRNA-seq in which four exhibited signifcant changes in scRNA-seq, resulting in an F1-score of 0.43 (recall $= 0 . 3 3$ , precision $= 0 . 6 3$ ). BayesPrism identifed 16 DP cell types, with 6 shared (Jaccard $= 0 . 3 8$ ), in which three showed consistent trends with scRNA-seq and one is a DP in scRNA-seq, yielding an F1-score of 0.25 (recall $= 0 . 1 7$ , precision $= 0 . 5$ ). CIB-ERSORT identifed eight DP cell types, but only two overlapped (Jaccard $= 0 . 2 5$ ), with

![](images/ec7495c59d65a4a2c06f36cc19cbdc0d05eec070740f5710e79b599b6ba0c3d0.jpg)

![](images/0140e8d34ce226e0fb2421e5ecbbe3fcc389a51f2ffa6b691c779cf22cd1a4bb.jpg)

![](images/e86b0a4492bc2e251a1d2eed39109d2e58d88ebae4231c1f5249433375f11ab2.jpg)  
Fig. 4 Reproducibility of DP cell type identifcation across cohorts. A Detailed description of the calculation for conservative and permissive Jaccard indices. B Detailed representation of conservative and permissive Jaccard indices for fve methods in COAD (TCGA and GEO cohorts). C-F Results of the reproducibility and consistency across eight cancer types for fve methods. C Conservative Jaccard index. D Conservative F1-scores for shared DP cell types vs. scRNA-seq. E Permissive Jaccard index. F Permissive F1-scores for shared DP cell types vs. scRNA-seq

no consistent trends (F1-score $= 0$ ). Under permissive criteria, ReCIDE identifed three additional shared DP cell types (Jaccard $= 0 . 7 3$ ), increasing the number of aligned cell types to seven, yielding an F1-score of 0.56 (recal $= 0 . 5$ , precision $= 0 . 6 4$ ). BayesPrism added three more shared cell types (Jaccard $= 0 . 5 6$ ), with fve aligned trends, yielding an F1-score of 0.42 (recall $= 0 . 3 3$ , precision $_ { \cdot = 0 . 5 6 }$ ). CIBERSORT’s Jaccard index increased to 0.5, but its F1-score remained at 0.

Across eight cancer types, ReCIDE ranked frst with Jaccard index of 0.41 (conservative) and 0.73 (permissive), demonstrating the strongest cross-cohort reproducibility (Fig.  4C, E), followed by BayesPrism (0.34 and 0.61, respectively).  As for F1-score, ReCIDE is slightly bettet than BayesPrism under conservation criteria (0.27 vs 0.26, Fig.  4D), while BayesPrism outperformed ReCIDE in permissive criteria (0.54 vs 0.46, Fig. 4F). MuSiC and DWLS underperformed in various metrics, with CIBERSORT ranking fourth in F1-score under permissive criteria and third in the other metrics. Similar to scenario one, the F1-scores of most methods improved under the permissive criteria primarily due to the increased number of shared cell type, which led to higher recall and precision (Fig. S7).

In summary, ReCIDE and BayesPrism exhibited superior performance in the reproducibility benchmark, with ReCIDE excelling in consistency across cohorts and Bayes-Prism showing stronger alignment with scRNA-seq data.

# Reproducibility of prognosis‑related cell types across deconvolved bulk cohorts

Identifying prognosis-related (PR) cell types that correlate with cancer patient survival is crucial for patient stratifcation and the development of targeted therapies. We selected fve cancer entities—COAD, HPV-HNSC, LUAD, LUSC, and PAAD—all with paired cohorts that include survival data (one from TCGA and one from GEO). LUAD and LUSC are subtypes of NSCLC, and $\mathrm { \Delta H P V + H N S C }$ is a subtype of HNSC. Tese fve cancer entities were used to evaluate the reproducibility of fve deconvolution methods in detecting PR cell types across paired cohorts.

Reproducibility was assessed using both conservative and permissive criteria. Conservative criteria required statistical signifcance for a shared PR cell type in both cohorts, while permissive criteria accepted signifcance in one cohort if the trend was consistent in the other. Multivariate Cox regression was performed to identify PR cell types (Methods). In the COAD dataset (Fig. 5A), BayesPrism identifed two PR cell types in the TCGA cohort and ReCIDE identifed one, but neither identifed any in the GEO cohort. However, under permissive criteria, all PR cell types identifed by both methods were validated in the GEO cohort.

Given the limited number of PR cell types (usually one or a few per cohort), calculating the Jaccard index for each cancer entity individually resulted in unstable reproducibility estmiates. Terefore, we combined PR cell types across all fve cancer entities to compute a more stable Jaccard index (Fig. 5B). Under conservative criteria, no method identifed a shared PR cell type that was signifcant in both cohorts across the fve cancer types. Under permissive criteria, most methods detected shared PR cell types in at least two cancer types. ReCIDE achieved the highest Jaccard index of 0.67, followed by BayesPrism at 0.56. CIBERSORT and DWLS had Jaccard indices of 0.5 and 0.25, respectively. MuSiC performed poorly, failing to identify shared PR cell types in any cancer type. When we relaxed the false discovery rate (FDR) threshold for identifying PR cell types (from 0.05 to 0.10 and 0.15), ReCIDE and BayesPrism maintained their top positions, with other methods showing little change in ranking (Fig. S8).

In summary, ReCIDE and BayesPrism outperformed other methods in consistently identifying PR cell types across cohorts, underscoring their value for deconvolutionbased prognostic analysis.

![](images/7b7bcb2f44d32bcd6e96a35ae100cc4cf0184b72feb220ff1e153b9327d1f2b0.jpg)  
A   
B

![](images/97cc4eb82cb96e731b54e37dda3c675dffac882b112568cd923abdf303f40120.jpg)

![](images/66d372565ef4511460bc8d3217ed1529aba0bafa9f80694a706d0927b1380491.jpg)  
  
Fig. 5 Reproducibility of PR cell type identifcation across cohorts and overall method performance. A Detailed representation of conservative and permissive Jaccard for fve methods in COAD (TCGA and GEO cohorts). B Permissive Jaccard index across fve cancer entities for fve methods. C Detailed rankings of the fve deconvolution methods across all scenarios and metrics. D Average rankings of the fve deconvolution methods across all scenarios

# Comprehensive performance across three evaluation scenarios

We evaluated fve deconvolution methods across three scenarios: (1) consistency of diferentially proportioned (DP) cell types with scRNA-seq (Scenario 1), (2) reproducibility of DP cell types across bulk cohorts (Scenario 2), and (3) reproducibility of prognosis-related (PR) cell types (Scenario 3). Each method was assessed using the F1-score or Jaccard index under both conservative and permissive criteria, with detailed results provided in previous subsections. To summarize overall performance, we averaged the ranks of each method across these metrics (Fig. 5C, D).

ReCIDE emerged as the top performer, with an average rank of 1.29, demonstrating its robust ability to detect and reproduce both DP and PR cell types. BayesPrism closely followed, with an average rank of 1.71, often ranking near the top in various scenarios. In contrast, the average ranks of CIBERSORT, DWLS, and MuSiC were 3.57, 3.71, and 4.71, respectively, across these benchmarks.

# Pan‑cancer prognostic analysis based on deconvolution results

We constructed a pan-cancer single-cell atlas by aggregating scRNA-seq data from 10 cancer types (Methods). Cells were classifed into eight major types based on their original annotations: epithelial cells, cancer cells, tissue-specifc cells, and fve immune and stromal cell types (T & NK cells, myeloid cells, fbroblasts, endothelial cells, and B cells). Te fve major immune and stromal types were further clustered and reannotated using published marker genes to harmonize subtypes across datasets, yielding 33 subtypes (Fig.  6). Tese subtypes, together with the three unsplit major cell types, were used for pan-cancer deconvolution analyses.

We selected 11 cancer entities with available TCGA bulk cohorts and survival data (PRAD and $\mathrm { \Delta H P V + H N S C }$ were excluded because the number of death events was less than 15). We applied ReCIDE and BayesPrism to deconvolve these cohorts using their respective scRNA-seq references with unifed cell type label. Multivariate Cox regression was performed to assess the relationship between cell subtype proportions and patient survival outcomes (Methods). Hazard ratios (HR) were calculated, where - $- \ln ( \mathrm { H R } ) > 0$ indicates a favorable prognosis and $- \ln ( \mathrm { H R } ) < 0$ denotes a poor prognosis (Fig. 7A). A one-sided Wilcoxon Signed-Rank Test with FDR correction identifed cell subtypes with signifcantly consistent prognostic efects across the 11 cancer entities (Fig. 7B).

ReCIDE identifed matrix cancer-associated fbroblasts (mCAF) as signifcantly correlated with pan-cancer prognosis $\scriptstyle ( p = 0 . 0 3 2 )$ ), showing a signifcant negative correlation with survival in $\mathrm { E R } + \mathrm { B C }$ , HPV- HNSC, and KIRC, and a similar trend in seven other cancer entities (Fig.  7A, Fig. S9). BayesPrism did not identify any cell subtype with signifcant consistency in prognostic efects across pan-cancer cohorts (Fig. S10).

To understand why mCAF was signifcantly associated with prognosis, we identifed genes specifcally expressed in mCAF compared to other fve CAF subtypes and performed GO enrichment analysis. mCAF was enriched in pathways related to "cellular response to TGF-beta stimulus" and "cellular response to VEGF stimulus" (Fig.  7C), suggesting that mCAF contributes to angiogenesis, supporting tumor growth and metastasis [30].

![](images/4c9fcf8d0027b5324fdd0e92a33bc50c2d5c6a02570fe7cef1736a62f0fded01.jpg)  
A

![](images/9bbf203f0fe24689693217ada401895734a7836029929b792735a7dd15a53d82.jpg)

Myeloid_cells (MYCs)

DCs

1cDC_CLEC9A   
② cDC_CD1C   
3cDC_LAMP3   
4 pDC_LILRA4

●Monocyte (Mo)

5 classical_mono   
6 non_classical_mono

![](images/d22b587827e6306f9e450a956e207b7c1447fe412fcae2463967efc2cd31bd47.jpg)

Macrophage   
8Ma

![](images/b74dbfdce1b67d942af071411c1611367fb1cc35b8ce6319a4ac76ba8266abe6.jpg)

3Cancer_cells(CACs)

![](images/d636062d792fe55c958c13c27169a4de48af3b25377210b95236b15107990dda.jpg)

T&NK_cells(T&NKs)

![](images/b96d347037862c674be36e2fdafd92c6bc2f91d4e1862ab0d36fee95ac5ada5f.jpg)

●NK_cell (NKs)

![](images/554103ee723a553fd52b4a778704388938d1c1ffb45be5d16ab5fb7a8bca4e9e.jpg)

9NK_FGFBP2

![](images/f68d54b8fa9e822f527f1d868ab0fc7d63438686f5341ef98992aabb25a94c79.jpg)

10 NK_XCL1

![](images/5cdb911c36af3e6185e903bf061d029a0789fb2105a1cd32aacd7149672fc2c3.jpg)

T_CD8_cells (CD8T)

![](images/e5967eb9774f4a8b420c1a4723ce650e8d91256daa17b92d38ae356f6fac7b91.jpg)

11CD8_GZMK

![](images/2faf482e22b7780eccea4226566248775454dd23c0baed3819c23126c18fd864.jpg)

12CD8_HAVCR2

![](images/7a28410792aa9fc1d3fdb1dce3fc395adf98d14b6ce6af7422bc14adedbd1cd3.jpg)

13 CD8 ZNF683

![](images/042a624e559540ac880a7e286edf0397151473d7374c12c09cb4dfb093f7f219.jpg)

T_CD4_cells (CD4T)

![](images/a9010faf0fcae18ba0151951dc8174bcf4d0de6002fade9acffc5017b9895484.jpg)

![](images/141c62fcd1bc42f8f670152fa49e412aa47badff68585429ec5488561549f757.jpg)

![](images/1c8a39e91939a4c5be682970f39cacd57477b6c15bae551037e2e7f18f9584d3.jpg)

![](images/e8df92b70f7cecdf28d418cde0eee41375f8cd4959139d266a80ee6da4840a0c.jpg)

14 CD4_CCR7   
15 CD4_CXCL13   
16 CD4_FOXP3   
17 CD4_GZMA

![](images/6d0dd2fce0cfc4fd167d2c59a2cc5fddf2e8afd2c7ead74ccb9a17a1cb6ee4b7.jpg)

4Tissue_specific celltypes (TSCs)

![](images/d24611f639c2912dfa860f4a792155a6eaee824ac979d70e6df76289c9acf708.jpg)

Epithelial_cells (EPCs)

![](images/8f3fb3ca69a446178a60412bae0f6134780a8c29a3863d9d7efd39f990e22f36.jpg)

![](images/ad7b1ff663a89b2b096656b183e0561d51165cddd8733f9f291833d05167caa7.jpg)

![](images/f2289a7943540fc84ef3033695afeb61234e01cbe3c4787948a1b2cff2856939.jpg)

![](images/6b0080419e405e88b105dd8f095a200a6a06df23c87db197d97c76a48d6e9074.jpg)

●Endothelial_cells (ECs)

18 3Arteries   
19 9Hypoxia   
20 Lymphatics   
21 Tip_cells  
22 Veins

B_cells (Bs)

26 ASC   
27 7Bcycling   
28 Bgc   
29 Bm   
30 Bn

Fibroblasts (FBs)

31 iCAF   
32 mCAF   
33 meCAF   
34 pCAF   
35 Pericyte

36 SMC

![](images/55b9c78e550cb973e93af1156c559d03a6c214d9de861347b2ab420fe8728269.jpg)  
B

![](images/19a82546e389ffca4c39a7997266b447b2adabb8f011cb87e4ea9f09424bb313.jpg)

![](images/f221ac627c60da3bc9a7e0481a16eaf5fe83a8253e56f0175e9aecabc6ef2f39.jpg)

![](images/172dacce512fed6a4f65f0a0a00594b1dd9464272be198b62047ae10a0e177b9.jpg)

![](images/d6335908134c236f8ffbe9ba48e1768a6ddb64ae0e84e28c4f88395d86384cac.jpg)

![](images/6311cee7937c8dd6db4bfdd51336eede67ca111e01ede5bc2418938dc69fa451.jpg)  
Fig. 6 Pan-cancer cell atlas composition. A UMAP visualization of the atlas, featuring eight major cell types and 36 subtypes (nine T & NK_cells, eight myeloid_cells, six fbroblasts, fve endothelial_cells, fve B_cells, three others). B The composition of cell subtypes within each major cell type, with marker genes listed for annotation

Building on the mCAF fnding, we explored whether combining mCAF with other cell types could serve as a pan-cancer prognostic indicator. Combining mCAF with classical monocyte proportions signifcantly correlated with survival in fve of the 11 TCGA entities (Fig. 7D, Fig. S11A). We validated this indicator in fve independent  GEO  cohorts from fve cancer entities (including LUAD and LUSC as subtypes of NSCLC), fnding it signifcant in three entities (Fig.  7E, Fig. S11B). Further validation in two additional  GEO  cohort—one  COAD  cohort (GSE17536 [31]) and one  LUAD  cohort (GSE30219 [32])—also showed signifcant negative correlations with prognosis $( \mathtt { p _ { L U A D } } = 0 . 0 0 2$ , $\mathsf { P _ { L U A D } } = 0 . 0 1 1$ ) (Fig.  7F). Tese results suggested the reliability of the prognostic indicator for patient stratifcation across multiple cancer types, underscoring its clinical utility in pan-cancer prognostic studies.

![](images/11369347d63e8cfcdf49c92cbc16498e63f7a5a1c00528c83391ca4911009eac.jpg)

![](images/46ea257ee9b5f50948e3a5f3a7a679ecaebe651b01d5d2be396ac793afc10800.jpg)

![](images/560f36fd2093db385bc620bd66902c175677b81aa26102a9d31829320f3b3c09.jpg)

![](images/6eee5ddbb94216ff14f9e12d8605a24cb47e21bd831bf921147039f32f2c907c.jpg)  
Fig. 7 Pan-cancer prognostic analysis results. A Heatmap of prognostic correlations between 33 cell subtypes and survival across 11 cancer entities, missing values indicate that, for the corresponding cell type, the number of deconvolution results with a cell proportion greater than $0 . 1 \%$ was insufcient to support survival analysis (with fewer than 15 death events). Results with $- | \mathsf { n } ( \mathsf { H R } )$ values greater than 1 or less than 1 are displayed as 1 and 1, respectively. B Boxplot of -ln(HR) values across 11 cancer entities, with signifcant pan-cancer prognostic cell types (one-sided Wilcoxon Signed-Rank Test, FDR-corrected) highlighted. C GO enrichment results of mCAFs marker genes. D-F Kaplan–Meier survival curves in TCGA and GEO cohorts for prognostic indicators, p values were derived from multivariate Cox regression. D TCGA cohorts. E GEO cohorts used in benchmark. F Additional GEO cohorts (GSE17536 and GSE30219)

# Discussion

Deconvolution methods are essential for analyzing the cellular composition of tumor microenvironments, with widespread applications in cancer research [33, 34]. While earlier studies used pseudobulk data for performance evaluation, recent research highlights that strong pseudobulk performance does not necessarily guarantee

reliable results with real bulk data [25, 26]. To address this, we introduced a novel evaluation framework that emphasizes the consistency and reproducibility of diferentially proportioned (DP) cell types across disease conditions in real bulk cohorts.

Our central hypothesis posits that DP cell types, being biologically relevant and mechanism-driven, should replicate across cohorts. While complete replication may be unlikely due to factors like patient heterogeneity and batch efects, substantial replication is expected as cohorts share similar disease conditions and underlying biological mechanisms. Although cohort diferences may infuence DP cell proportions, this variability may afect all methods similarly, ensuring the validity of evaluating method consistency. Our benchmark results show that core biological signals can be reliably captured, even amidst cohort-specifc variability, validating the robustness of our evaluation framework.

In our analysis, we emphasized the consistency and reproducibility of DP cell types without considering the magnitudes of proportional changes. Tis decision stemmed from the concern that such magnitudes are often afected by batch efects and variations in cell composition across bulk cohorts. To assess this, we conducted a median absolute error (MAE) analysis comparing log2 fold changes (log2FC) of DP cell types. MAE analysis revealed that in Scenario one, BayesPrism, ReCIDE, and CIBERSORT ranked highest, while in Scenario two, ReCIDE, CIBERSORT, and BayesPrism led the rankings (Fig. S12). Tese variations refect the difering contexts of the scenarios: Scenario 1 compares detailed scRNA-seq data to bulk RNA-seq signals, while Scenario 2 compares two bulk RNA-seq datasets, subject to batch efects and cell composition variations. In contrast, our approach, focusing on the presence or absence of DP cell types, consistently ranked methods across both scenarios, suggesting that our qualitative approach is currently more reliable and robust than focusing solely on quantitative accuracy.

While our benchmarks primarily focused on cancer datasets, we extended our analysis to non-cancer diseases like COVID-19 and systemic lupus erythematosus (SLE), where global shifts in cellular composition are less pronounced. We applied the same deconvolution framework to four non-cancer datasets (GSE161731 [35], GSE202805 [36] for COVID-19; GSE121239 [37], GSE81622 [38] for SLE), assessing the consistency and reproducibility of DP cell types across cohorts and comparing them to scRNA-seq data (Fig. S13). Our fndings, including F1-score and Jaccard index, mirrored those from cancer data: ReCIDE and BayesPrism showed better performance than other methods, highlighting the utility of our DP-based framework in a broader disease context. However, further benchmarks will be needed for a more comprehensive evaluation.

Across all benchmark scenarios, ReCIDE and BayesPrism tended to exhibit distinct advantages, while MuSiC showed limited performance with real-world data, potentially due to its sensitivity to noise. Further analysis of scenario one’s results, separated by microarray and RNA-seq cohorts, revealed some diferences between the platforms (Fig. S14). However, both ReCIDE and BayesPrism consistently consistently showed solid performance on either platform, underscoring the robustness of their performance.

In conclusion, our framework provides a real-data-driven evaluation of deconvolution methods that may mitigate some limitations of pseudobulk approaches. Tis

work contributes to the ongoing efort to refne deconvolution tools in translational cancer research and ofers a potentially robust method for evaluating performance across diverse biological datasets.

# Conclusion

Previous studies have noted that pseudobulk RNA-seq benchmarks may not fully refect deconvolution performance in real bulk data, where biological heterogeneity and cohort efects are more pronounced. Using representative examples, our analyses further illustrate that performance metrics and method rankings derived from pseudobulk settings do not always translate to real datasets. To address this gap, we evaluated deconvolution methods using a framework centered on diferentially proportioned (DP) cell types, which capture reproducible cellular changes across biological conditions. Tis benchmark emphasizes consistency between bulk and scRNA-seq data, reproducibility across independent bulk cohorts, and robustness of prognosis-related (PR) cell types in datasets with survival information. Incorporating PR cell types provides a clinically relevant evaluation axis for assessing method robustness, with consistent survival associations supported by existing biological and clinical literature. Across the scenarios examined, several existing methods show stable and reproducible behavior under DP-based evaluation, indicating that biologically meaningful cellular signals can be reliably recovered when assessed using real data–driven criteria. Together, these results highlight the value of benchmarking strategies that prioritize reproducibility, cross-dataset consistency, and clinical relevance, and provide a practical reference for deconvolution method evaluation in translational genomics.

# Methods

# Data collection

# Benchmark and pan‑cancer studies

scRNA‑seq data We collected scRNA-seq datasets from 10 cancer types that met the following criteria: (1) each dataset included more than fve samples, (2) samples represented two disease contrast conditions (e.g., tumor vs. adjacent normal or distinct cancer subtypes), and (3) cell type annotations were provided by the original authors. Te cancer types included were breast cancer (BRCA) [39], colon adenocarcinoma (COAD) [40], esophageal carcinoma (ESCA) [41], head and neck squamous cell carcinoma (HNSC) [42], kidney renal clear cell carcinoma (KIRC) [43], liver hepatocellular carcinoma (LIHC) [44], non-small cell lung cancer (NSCLC) [45], pancreatic adenocarcinoma (PAAD) [46], prostate adenocarcinoma (PRAD) [47], and stomach adenocarcinoma (STAD) [48].

Te contrast conditions spanned two categories: (1) tumor vs. adjacent normal tissue for COAD, LIHC, ESCA, KIRC, STAD, and PRAD, and (2) cancer subtype comparisons for BRCA $\mathbf { \mathrm { E R } } + \mathbf { \mathrm { v } } \mathbf { \mathrm { s } }$ . TNBC), HNSC $\mathrm { ( H P V + v s . H P V - ) }$ , and NSCLC (LUAD vs. LUSC).

In our benchmark evaluation, the cell type annotations for the scRNA-seq reference datasets strictly provided by the original authors, without any re-annotation. Detailed information on dataset sources, contrast conditions, sample sizes, and cell type annotations is provided in Tables S3 and S4.

# Bulk RNA‑seq expression data

For each of the 10 cancer types with scRNA-seq data, we obtained two matched bulk cohorts from TCGA and GEO, corresponding to the same primary tumor origin, histopathology, and disease contrast conditions. Cohort sizes ranged from 20 to 885, yielding 20 bulk datasets in total: 12 RNA-seq and 8 microarray [27, 31, 49–57]. Prognostic information was available for 14 cohorts, including all TCGA datasets and 4 GEO cohorts.

In the pan-cancer analysis, we additionally collected one microarray cohort of COAD (GSE17536 [31]) and one of LUAD (GSE30219 [32]) for validation of prognostic indicators.

Detailed information on download sources, disease contrast conditions, sample sizes, and sequencing platforms is provided in Table  S2. Survival data were available for all TCGA cohorts and for GEO cohorts of four cancer types (COAD, HNSC, LUCA, and PAAD).

Additional studies To inspect consistency between pseudobulk and real bulk-based estimation, we obtained a paired breast cancer dataset (GSE176078) from GEO. Tis dataset contains 24 samples with both scRNA-seq and bulk RNA-seq profles, encompassing three conditions $\mathrm { E R } + ,$ TNBC, $\mathrm { H E R 2 + } )$ ) with 11, 9, and 4 samples, respectively. Only the ER and TNBC conditions were included in our analysis.

For non-cancer diseases, we analyzed peripheral blood mononuclear cell (PBMC) scRNA-seq data from COVID-19 and systemic lupus erythematosus (SLE). COVID-19 data were obtained from the COVID-19 Cell Atlas (https://covid19cellatlas.org/ [58]) and include 104 samples (81 COVID-19 patients, 23 healthy controls). SLE data were obtained from GSE174188 [59], comprising 251 samples (152 SLE patients, 99 healthy controls). In both diseases, the comparative conditions were healthy versus diseased. Matched bulk cohorts were obtained from GEO: for COVID-19, GSE161731 [35] (77 patients, 16 controls) and GSE202805 [36] (42 patients, 10 controls); for SLE, GSE81622 [38] (15 patients, 25 controls; lupus nephritis samples excluded) and GSE121239 [37], from which we used only the frst sequencing run (65 patients, 20 controls).

Comprehensive information on data sources, disease and control conditions, sample sizes for both scRNA-seq and bulk datasets, as well as cell type annotations for the scRNA-seq datasets, is provided in Table S5.

# Overview of deconvolution methods

CIBERSORT was obtained from https://github.com/Moonerss/CIBERSORT and utilized following the instructions provided at https://github.com/Moonerss/CIBER SORT/blob/main/README.md. Te inputs included the bulk data and MGM (Marker Gene Matrix). MGM construction began by initially selecting 100 marker genes for each cell type using the cosg() function from the COSG R package [60]. Marker genes with a SecondFC (Second Fold Change) greater than 1.5 were retained [22], and the mean expression values of marker genes for each cell type were utilized to construct the MGM. All other parameters were left at their default settings.

DWLS (R package v0.1.0) was obtained from https://github.com/dtsoucas/DWLS and utilized by following the tutorials provided at https://github.com/dtsoucas/ DWLS/blob/master/Manual.docx. Inputs for DWLS included the bulk data, raw counts gene expression matrix of reference scRNA-seq data, and cell type labels. To enhance computational efciency, the fndmarker() function from the Seurat package, invoked by the buildSignatureMatrixUsingSeurat() function in DWLS, was substituted with the cosg() function from the COSG R package. All other parameters were maintained at their default settings.

BayesPrism (R package v2.0) was obtained from https://github.com/Danko-Lab/Bayes Prism and utilized by following the tutorial available at https://github.com/Danko-Lab/ BayesPrism/blob/main/tutorial_deconvolution.pdf. Inputs for BayesPrism included the bulk data, the raw counts gene expression matrix of reference scRNA-seq data, cell. type.label, and cell.state.label. Te annotations of cell.type.label and cell.state.label were processed following Hu et al. [24]. Te key parameter in the new.prism() function was confgured to account for malignant cells. When malignant cells are not included in the scRNA-seq reference, only cell.type.label is specifed. All other parameters remained set to the method’s default options.

Bisque (R package v1.0.5) was obtained from https://github.com/cozygene/bisque and utilized by following the guidelines provided in the tutorials available at https://github. com/cozygene/bisque/blob/master/vignettes/bisque.Rmd. Inputs for Bisque included the bulk data, the raw counts gene expression matrix of reference scRNA-seq data, cell type labels, and reference sample labels. All other parameters were confgured to the default settings of the algorithm.

MuSiC (R package v1.0.0) was obtained from https://github.com/xuranw/MuSiC and implemented by following the instructions provided in the tutorials at https://xuranw. github.io/MuSiC/articles/MuSiC.html. Inputs to MuSiC included the bulk data, the raw counts gene expression matrix of reference scRNA-seq data, cell type labels, and reference sample labels. All other parameters were left at their default settings.

ReCIDE (R package v1.0.0) was obtained from https://github.com/TianLab-Bioin fo/ReCIDE and implemented by following the instructions provided in the tutorials at https://github.com/TianLab-Bioinfo/ReCIDE/blob/main/README.md. Inputs to ReCIDE included the bulk data, the raw counts gene expression matrix of reference scRNA-seq data, cell type labels, and reference sample labels. All other parameters were left at their default settings.

# Identifcation of DP and PR cell types

# Sample and cell type fltering

In some scRNA-seq samples, certain cell types may have extremely low proportions (e.g., $< 0 . 1 \%$ ) or even be absent, likely due to sequencing artifacts. Including these samples in the identifcation of DP cell types could lead to false positives. Similarly, some deconvolution methods may assign very low or zero proportions to certain cell types, potentially infating statistical signifcance and resulting in false positives. To avoid these biases, we applied the following fltering steps: for scRNA-seq data, we excluded samples where the proportion of a given cell type was below $0 . 1 \%$ . If more than half of the samples in a condition were excluded, the corresponding cell type was removed from DP identifcation. For

deconvolution data, we similarly excluded samples with a cell type proportion below $0 . 1 \%$ when comparing proportional changes. Te same fltering process was applied before PR cell type identifcation.

# Detection of DP cell types

Of the 10 collected cancer types, LIHC and PAAD were excluded from the DP benchmark: LIHC because its scRNA-seq data were generated by equally mixing immune and non-immune cells, and PAAD because the TCGA cohort included only four adjacent normal samples (Table S2). Consequently, eight cancer types were retained for the DPbased benchmark evaluation.

In the process of identifying DP cells,  for tumor and epithelial cells, we applied the cell-type proportion comparison strategy of Lee et al. [61] Specifcally, tumor and other epithelial cells were grouped into a single epithelial compartment within each condition, and diferences in epithelial proportions were compared across conditions. No merging was performed for other cell types.

To detet DP cell types in either scRNA-seq or bulk cohorts in each of these eight cancer ctypes, we frst implemented the fltering step. Ten, we conducted a two-sided Wilcoxon test to assess whether the proportions of a given cell type difered signifcantly between disease contrast conditions, followed by FDR correction. Since scRNA-seq datasets typically have fewer than 20 samples per condition, we set the FDR threshold to 0.1 for identifying DP cell types. For deconvolution-based DP, the FDR threshold was set to 0.05. Te details of the identifed DP cell types across all cohorts in this study are provided in Table S6.

# Identifcation of PR cell types

Te 10 collected cancer types corresponded to 13 cancer entities when considering subtypes, fve of which—COAD, LUAD, LUSC, HPV⁻ HNSC, and PAAD—had survival information available in matched bulk expression cohorts. Tese fve entities were used to evaluate the reproducibility of PR cell types.

PR cell types were identifed using multivariate Cox regression, controlling for confounders where applicable, followed by FDR correction with a threshold of 0.05. Details of the PR cell types identifed across all cohorts are provided in Table S7.

# Computation of PCCs in paired single‑cell and bulk RNA‑seq analyses

In the analysis of the GSE176078 dataset, we primarily utilized two evaluation metrics to calculate the discrepancy between the deconvolution results and the ground truth: the sample-level PCC and the cell-type-level PCC. Te sample-level PCC quantifes the correlation between the estimated and true cell-type proportions within a given sample. Let the estimated proportions be

$$
\widehat {p} = [ \widehat {p} _ {1}, \widehat {p} _ {2}, \dots , \widehat {p} _ {k} ] \tag {1}
$$

and the true proportions be

$$
p = \left[ p _ {1}, p _ {2}, \dots , p _ {k} \right] \tag {2}
$$

where $k$ is the number of cell types. Te sample-level PCC is computed as:

$$
P C C _ {s a m p l e} = \frac {\sum_ {i = 1} ^ {k} \left(\widehat {p} _ {i} - \bar {\widehat {p}}\right) \left(p _ {\mathrm {i}} - \bar {p}\right)}{\sqrt {\sum_ {i = 1} ^ {k} \left(\widehat {p} _ {i} - \bar {p}\right) ^ {2}} \sqrt {\sum_ {i = 1} ^ {k} \left(p _ {i} - \bar {p}\right) ^ {2}}} \tag {3}
$$

where $\overline { { \widehat { p } } }$ and $\overline { { p } }$ are the means of the estimated and true proportions across all cell types in that sample.

Te cell-type-level PCC evaluates, for a given cell type, the correlation between estimated and true proportions across all samples.

Let the estimated proportions across n samples be

$$
\widehat {p} = \left[ \widehat {p} _ {1}, \widehat {p} _ {2}, \dots , \widehat {p} _ {n} \right] \tag {4}
$$

and the true proportions be

$$
p = \left[ p _ {1}, p _ {2}, \dots , p _ {n} \right] \tag {5}
$$

where $_ n$ is the number of samples. Te cell-type–wise PCC is defned as:

$$
P C C _ {c e l l t y p e} = \frac {\sum_ {i = 1} ^ {n} \left(\widehat {p} _ {i} - \bar {\widehat {p}}\right) \left(p _ {i} - \bar {p}\right)}{\sqrt {\sum_ {i = 1} ^ {n} \left(\widehat {p} _ {i} - \bar {\widehat {p}}\right) ^ {2}} \sqrt {\sum_ {i = 1} ^ {n} \left(p _ {i} - \bar {p}\right) ^ {2}}} \tag {6}
$$

where $\overline { { \widehat { p } } }$ and $\overline { { p } }$ denote the means of the estimated and true proportions across all samples.

# Evaluation metrics in benchmark

# Scenario 1: consistency of DP cell types with scRNA‑seq

Conservative and permissive F1-scores were used to evaluate the consistency between deconvolution results and scRNA-seq-defned diferentially proportioned (DP) cell types, calculated using the formula:

$$
F 1 = 2 \times \frac {\text {P r e c i s i o n} \times \text {R e c a l l}}{\text {P r e c i s i o n} + \text {R e c a l l}}. \tag {7}
$$

Recall represents the fraction of scRNA-seq-defned DP cell types that were also identifed by deconvolution, which is consistent for both conservative and permissive criteria. Precision, however, is defned diferently under the two criteria. Under conservative criteria, precision corresponds to the fraction of deconvolution-based DP cell types that are validated by scRNA-seq (i.e., DP cell types in scRNA-seq). Under permissive criteria, precision includes cell types with consistent trends in the same direction of proportional change in scRNA-seq, even if they do not reach statistical signifcance.

# Scenario 2: reproducibility of DP cell types across cohorts

Conservative and permissive Jaccard idex measured the reproducility of DP cell types across cohorts, i.e., the fraction of shared DP cell types among the union of DP cell types of paired bulk cohorts. Shared DP cell types are clearly defned under conservative criteria, while under permissive criteria, a DP cell type is considered shared if it exhibits a statistically signifcant proportional change in one cohort, with the same direction of proportional change observed in the other cohort (regardless of statistical signifcance

in the latter). Additionally, F1-scores were used to assess the consistency of shared DP cell types against scRNA-seq-defned DP cell types. In Scenario 2, both the conservative F1-score and permissive F1-score were calculated based on the permissive F1-score approach from Scenario 1. Te diference between them lies in the variation of shared DP cell types under the conservative and permissive criteria.

# Scenario 3: reproducibiltity of PR cell types acrss cohorts

Te conservative and permissive Jaccard index was used to evaluate the consistency of PR cell types across bulk datasets. Shared PR cell types between cohorts were defned in the same way as shared DP cell types in Scenario 2.

# Pan‑cancer single‑cell atlas construction and visualization

We aggregated single cells from the scRNA-seq datasets of 10 cancer types, generating a comprehensive pan-cancer atlas comprising 1.05 million cells. Based on the original cell type annotations provided by the authors, cells were grouped into eight major types: epithelial cells, cancer cells, tissue-specifc cells, T & NK cells, myeloid cells, fbroblasts, endothelial cells, and B cells.

To harmonize subtype annotations across datasets for the fve major immune and stromal cell types (T & NK cells, myeloid cells, fbroblasts, endothelial cells, and B cells), we combined all cells of each type, normalized expression using Seurat [62] v4.4.0’s NormalizeData(), selected 2,000 variable genes with  FindVariableFeatures(), and corrected batch efects via  IntegrateData(). Principal component analysis (PCA) was performed using RunPCA() (top 30 components), followed by unsupervised clustering (FindNeighbors(), FindClusters()) and UMAP visualization (RunUMAP()). Clusters were annotated based on published marker genes [30, 63–66] and considered distinct cell subtypes, with the marker gene list provided in Fig. 5B. Across the fve major cell types, we identifed 33 subtypes: 9 T & NK, 8 myeloid, 6 fbroblast, and 5 each for B cells and endothelial cells. For pan-cancer deconvolution analyses, these 33 subtypes, together with the three unsplit cell types (epithelial, cancer, and tissue-specifc cells), were collectively used.

# GO enrichment analysis

Marker genes distinguishing mCAF from other fbroblast subtypes were identifed with Seurat’s FindMarkers() $( | \mathrm { l o g 2 F C } | > 1$ , adj.p.val $< 0 . 0 5$ ). GO enrichment analysis was performed with clusterProfler [67] v4.10.0’s enrichGO().

# Statistical tests

Wilcoxon tests were performed using stat_compare_means() from ggpubr v0.6.0 R package, Fisher’s tests with fsher.test() from stats v4.3.3 R package, and hierarchical clustering using pheatmap() from pheatmap v1.0.12 R package. Wilcoxon signed-rank test were performed using wilcox.test() from stats v4.3.3 R package. Multivariate Cox regression for survival analysis was conducted with the coxph() function from the survival $\mathrm { \Delta } \mathrm { v } 3 . 5 \mathrm { \textrm { R } }$ package. Kaplan–Meier plots were generated using the ggsurvplot() function from survminer v0.4.9 R package.

# Supplementary Information

The online version contains supplementary material available at https://doi.org/10.1186/s13059-026-03942-1.

Additional fle 1: Fig. S1. Heatmap of the performance rankings of the fve deconvolution methods across all cell types in the GSE176078 dataset. Fig. S2. Reference-dependence bias of Bisque. Fig. S3. Comparison of deconvolution results for B cell proportions among diferent methods in GEO-COAD versus B cell proportions in COAD scRNA-seq data. Fig. S4. Deconvolution results of fve deconvolution methods for NK cell type in the GEO-COAD dataset. Fig. S5. Performance of the fve deconvolution methods across metrics used for F1-score calculation in Scenario one. Fig. S6. Impact of minor cell types on performance evaluation. Fig. S7. Performance of the fve deconvolution methods across metrics used for F1-score calculation in Scenario two. Fig. S8. Reproducibility of prognostic-related cell type identifcation for each deconvolution methods when the FDR threshold was set to 0.1 and 0.15. Fig. S9. Kaplan– Meier survival curves in 11 TCGA entities for mCAF proportion. Fig. S10. The pan-cancer prognostic analysis results of BayesPrism across 11 cancer entities. Fig. S11. Kaplan–Meier survival curves in 11 TCGA and fve GEO entities for prognostic indicators. Fig. S12. Quantitative evaluation of deconvolution performance using median absolute erroranalysis of DP cell-type consistency. Fig. S13. Performance of deconvolution methods in DP-based evaluation using non-cancer datasets. Fig. S14. Impact of bulk cohort platform on performance evaluation. Method performance was assessed separately in microarray and RNA-seq cohorts.

Additional fle 2: Table S1. Rankings of deconvolution results for the fve deconvolution methods across all pseudobulk and realbulk samples in the GSE176078 dataset. Table S2. Bulk datasets used in the benchmark and pan-cancer analysis. Table S3. scRNA-seq datasets used in the benchmark and pan-cancer analysis. Table S4. The cell type annotations used for each cancer type in the benchmark. Table S5. Datasets besides benchmark evaluation and pan-cancer analysis. Table S6. All DP cell types detected by deconvolution methods and their corresponding p-values in scRNAseq data. For deconvolution results, the FDR threshold was set at 0.05; for DP cell types in scRNA-seq data, the FDR threshold was 0.1. Condition 1 and Condition 2 correspond to those in Table S2. Table S7. All PR cell types detected by deconvolution methods.

# Acknowledgements

We thank members of Tian Lab for discussions and helpful comments. The computations in this research were performed using the CFFF platform of Fudan University. We also gratefully acknowledge the support provided by the National High-Level Talent Training Center for Biology at Fudan University, China, to Minghan Li.

# Peer review information

Andrew Cosgrove and Claudia Feng were the primary editors of this article and managed its editorial process and peer review in collaboration with the rest of the editorial team. The peer-review history is available in the online version of this article.

# Authors’ contributions

L.M. and S.Y. contributed equally to this work. T.W. and L.M. designed the study. L.M. and S.Y. performed the analyses and wrote the manuscript. T.W. supervised the project, provided critical revisions, and approved the fnal version. T.Y. and L.Y. contributed to the manuscript revision process. All authors read and approved the fnal manuscript.

# Funding

This work was supported by the National Natural Science Foundation of China [32170667, 32370719].

# Data availability

The download links or GEO accession numbers for all scRNA-seq and bulk RNA-seq data used in this study are listed in **Table $S 2 ^ { * * }$ - **5.**. All code (under a MIT license) and related data fles for the analyses are publicly available on GitHub at https://github.com/TianLab-Bioinfo/Benchmark-realdata [68] and https://zenodo.org/records/18153909 [69].

# Declarations

# Ethics approval and consent to participate

No new animal data was generated in this study and no additional ethical approval was required.

# Consent for publication

All authors consent to the publication of this manuscript.

# Competing interests

The authors declare no competing interests.

Received: 7 April 2025 Accepted: 7 January 2026

Published online: 21 January 2026

# References

1. Du W, Elemento O. Cancer systems biology: embracing complexity to develop better anticancer therapeutic strategies. Oncogene. 2015;34:3215–25.

2. Cha YJ, Park EJ, Baik SH, Lee KY, Kang J. Clinical signifcance of tumor-infltrating lymphocytes and neutrophil-to-lymphocyte ratio in patients with stage III colon cancer who underwent surgery followed by FOLFOX chemotherapy. Sci Rep. 2019;9:11617.   
3. Idos GE, Kwok J, Bonthala N, Kysh L, Gruber SB, Qu C. The prognostic implications of tumor infltrating lymphocytes in colorectal cancer: a systematic review and meta-analysis. Sci Rep. 2020;10:3360.   
4. Maibach F, Sadozai H, Seyed Jafari SM, Hunger RE, Schenk M. Tumor-infltrating lymphocytes and their prognostic value in cutaneous melanoma. Front Immunol. 2020;11:2105.   
5. Huang D, et al. Advances in single-cell RNA sequencing and its applications in cancer research. J Hematol Oncol. 2023;16:98.   
6. Aissa AF, et al. Single-cell transcriptional changes associated with drug tolerance and response to combination therapies in cancer. Nat Commun. 2021;12:1628.   
7. Tang F, et al. mRNA-seq whole-transcriptome analysis of a single cell. Nat Methods. 2009;6:377–82.   
8. Jovic D, Liang X, Zeng H, Lin L, Xu F, Luo Y. Single-cell RNA sequencing technologies and applications: a brief overview. Clin Transl Med. 2022;12:e694.   
9. Clough E, Barrett T. The gene expression omnibus database. Methods Mol Biol. 2016;1418:93–110.   
10. Hutter C, Zenklusen JC. The cancer genome atlas: creating lasting value beyond its data. Cell. 2018;173:283–5.   
11. Edgar R, Domrachev M, Lash AE. Gene expression omnibus: NCBI gene expression and hybridization array data repository. Nucleic Acids Res. 2002;30:207–10.   
12. Barrett T, et al. Ncbi geo: archive for functional genomics data sets–update. Nucleic Acids Res. 2013;41:D991-995.   
13. Im Y, Kim Y. A comprehensive overview of RNA deconvolution methods and their application. Mol Cells. 2023;46:99–105.   
14. Avila Cobos F, Vandesompele J, Mestdagh P, De Preter K. Computational deconvolution of transcriptomics data from mixed cell populations. Bioinformatics. 2018;34:1969–79.   
15. Newman AM, et al. Robust enumeration of cell subsets from tissue expression profles. Nat Methods. 2015;12:453–7.   
16. Tsoucas D, Dong R, Chen H, Zhu Q, Guo G, Yuan G-C. Accurate estimation of cell-type composition from gene expression data. Nat Commun. 2019;10:2975.   
17. Wang X, Park J, Susztak K, Zhang NR, Li M. Bulk tissue cell type deconvolution with multi-subject single-cell expression reference. Nat Commun. 2019;10:380.   
18. Jew B, et al. Accurate estimation of cell composition in bulk expression through robust integration of single-cell information. Nat Commun. 2020;11:1971.   
19. Chu T, Wang Z, Pe’er D, Danko CG. Cell type and gene expression deconvolution with BayesPrism enables Bayesian integrative analysis across bulk and single-cell RNA sequencing in oncology. Nat Cancer. 2022;3:505–17.   
20. Li M, Su Y, Gao Y, Tian W. Recide: robust estimation of cell type proportions by integrating single-reference-based deconvolutions. Brief Bioinform. 2024;25:bbae422.   
21. Newman AM, Gentles AJ, Liu CL, Diehn M, Alizadeh AA. Data normalization considerations for digital tumor dissection. Genome Biol. 2017;18:128.   
22. Avila Cobos F, Alquicira-Hernandez J, Powell JE, Mestdagh P, De Preter K. Benchmarking of cell type deconvolution pipelines for transcriptomics data. Nat Commun. 2020;11:5650.   
23. Tran KA, et al. Performance of tumour microenvironment deconvolution methods in breast cancer using single-cell simulated bulk mixtures. Nat Commun. 2023;14:5758.   
24. Hu M, Chikina M. Heterogeneous pseudobulk simulation enables realistic benchmarking of cell-type deconvolution methods. Genome Biol. 2024;25:169.   
25. Garmire LX, et al. Challenges and perspectives in computational deconvolution of genomics data. Nat Methods. 2024;21:391–400.   
26. Hippen AA, et al. Performance of computational algorithms to deconvolve heterogeneous bulk ovarian tumor tissue depends on experimental factors. Genome Biol. 2023;24:239.   
27. Wu SZ, et al. A single-cell and spatially resolved atlas of human breast cancers. Nat Genet. 2021;53:1334–47.   
28. Dietrich A, Sturm G, Merotto L, Marini F, Finotello F, List M. Simbu: bias-aware simulation of bulk RNA-seq data with variable cell-type composition. Bioinformatics. 2022;38:ii141-7.   
29. Fonseca MAS, et al. Single-cell transcriptomic analysis of endometriosis. Nat Genet. 2023;55:255–67.   
30. Ma C, et al. Pan-cancer spatially resolved single-cell analysis reveals the crosstalk between cancer-associated fbroblasts and tumor microenvironment. Mol Cancer. 2023;22:170.   
31. Marisa L, et al. Gene expression classifcation of colon cancer into molecular subtypes: characterization, validation, and prognostic value. PLoS Med. 2013;10:e1001453.   
32. Rousseaux S, et al. Ectopic activation of germline and placental genes identifes aggressive metastasis-prone lung cancers. Sci Transl Med. 2013;5:186ra166.   
33. Schelker M, et al. Estimation of immune cell content in tumour tissue using single-cell RNA-seq data. Nat Commun. 2017;8:2032.   
34. Tirosh I, et al. Dissecting the multicellular ecosystem of metastatic melanoma by single-cell RNA-seq. Science. 2016;352:189–96.   
35. McClain MT, et al. Dysregulated transcriptional responses to SARS-CoV-2 in the periphery. Nat Commun. 2021;12:1079.   
36. Singhal A, Kumar D. Global Transcriptomic analysis of PBMC derived from COVID-19 acute-severe patients and convalescents. Datasets. Gene Expression Omnibus. GSE202805. 2025.   
37. Petri M, et al. Association between changes in gene signatures expression and disease activity among patients with systemic lupus erythematosus. BMC Med Genomics. 2019;12:4.   
38. Zhu H, et al. Whole-genome transcription and DNA methylation analysis of peripheral blood mononuclear cells identifed aberrant gene regulation pathways in systemic lupus erythematosus. Arthritis Res Ther. 2016;18:162.   
39. Bassez A, et al. A single-cell map of intratumoral changes during anti-PD1 treatment of patients with breast cancer. Nat Med. 2021;27:820–32.

40. Pelka K, et al. Spatially organized multicellular immune hubs in human colorectal cancer. Cell. 2021;184:4734-4752. e4720.   
41. Zhang X, et al. Dissecting esophageal squamous-cell carcinoma ecosystem by single-cell transcriptomic analysis. Nat Commun. 2021;12:5291.   
42. Kürten CHL, et al. Investigating immune and non-immune cell interactions in head and neck tumors by single-cell RNA sequencing. Nat Commun. 2021;12:7338.   
43. Alchahin AM, et al. A transcriptional metastatic signature predicts survival in clear cell renal cell carcinoma. Nat Commun. 2022;13:5747.   
44. Sharma A, et al. Onco-fetal Reprogramming of Endothelial Cells Drives Immunosuppressive Macrophages in Hepatocellular Carcinoma. Cell. 2020;183:377-394.e321.   
45. Salcher S, et al. High-resolution single-cell atlas reveals diversity and plasticity of tissue-resident neutrophils in nonsmall cell lung cancer. Cancer Cell. 2022;40:1503-1520.e1508.   
46. Peng J, et al. Single-cell RNA-seq highlights intra-tumoral heterogeneity and malignant progression in pancreatic ductal adenocarcinoma. Cell Res. 2019;29:725–38.   
47. Hirz T, et al. Dissecting the immune suppressive human prostate tumor microenvironment via integrated single-cell and spatial transcriptomic analyses. Nat Commun. 2023;14:663.   
48. Kumar V, et al. Single-Cell Atlas of Lineage States, Tumor Microenvironment, and Subtype-Specifc Expression Programs in Gastric Cancer. Cancer Discov. 2022;12:670–91.   
49. Cao W, et al. Multi-faceted epigenetic dysregulation of gene expression promotes esophageal squamous cell carcinoma. Nat Commun. 2020;11:3675.   
50. Wichmann G, et al. The role of HPV RNA transcription, immune response-related gene expression and disruptive TP53 mutations in diagnostic and prognostic profling of head and neck cancer. Int J Cancer. 2015;137:2846–57.   
51. von Roemeling CA, et al. Neuronal pentraxin 2 supports clear cell renal cell carcinoma by activating the AMPAselective glutamate receptor-4. Cancer Res. 2014;74:4796–810.   
52. Woo HG, et al. Integrative analysis of genomic and epigenomic regulation of the transcriptome in liver cancer. Nat Commun. 2017;8:839.   
53. Tang H, et al. A 12-gene set predicts survival benefts from adjuvant chemotherapy in non-small cell lung cancer patients. Clin Cancer Res. 2013;19:1577–86.   
54. Moftt RA, et al. Virtual microdissection identifes distinct tumor- and stroma-specifc subtypes of pancreatic ductal adenocarcinoma. Nat Genet. 2015;47:1168–78.   
55. Penney KL, et al. Association of prostate cancer risk variants with gene expression in normal and tumor tissue. Cancer Epidemiol Biomarkers Prev. 2015;24:255–60.   
56. Oh SC, et al. Clinical and genomic landscape of gastric cancer with a mesenchymal phenotype. Nat Commun. 2018;9:1777.   
57. Chang K, et al. The Cancer Genome Atlas Pan-Cancer analysis project. Nat Genet. 2013;45:1113–20.   
58. Stephenson E, et al. Single-cell multi-omics analysis of the immune response in COVID-19. Nat Med. 2021;27:904–16.   
59. Perez RK, et al. Single-cell RNA-seq reveals cell type–specifc molecular and genetic associations to lupus. Science. 2022;376:eabf1970.   
60. Dai M, Pei X, Wang X-J. Accurate and fast cell marker gene identifcation with COSG. Brief Bioinform. 2022;23:bbab579.   
61. Lee H-O, et al. Lineage-dependent gene expression programs infuence the immune landscape of colorectal cancer. Nat Genet. 2020;52:594–603.   
62. Hao Y, et al. Integrated analysis of multimodal single-cell data. Cell. 2021;184:3573-3587.e3529.   
63. Yang Y, et al. Pan-cancer single-cell dissection reveals phenotypically distinct B cell subtypes. Cell. 2024;187:4790- 4811.e4722.   
64. Qian J, et al. A pan-cancer blueprint of the heterogeneous tumor microenvironment revealed by single-cell profling. Cell Res. 2020;30:745–62.   
65. Li J, Wang D, Tang F, Ling X, Zhang W, Zhang Z. Pan-cancer integrative analyses dissect the remodeling of endothelial cells in human cancers. Natl Sci Rev. 2024;11:nwae231.   
66. Li W, et al. A single-cell pan-cancer analysis to show the variability of tumor-infltrating myeloid cells in immune checkpoint blockade. Nat Commun. 2024;15:6142.   
67. Yu G, Wang L-G, Han Y, He Q-Y. Clusterprofler: an R package for comparing biological themes among gene clusters. OMICS. 2012;16:284–7.   
68. Li M. Benchmark-realdata. Github. 2025. https://github.com/TianLab-Bioinfo/Benchmark-realdata.   
69. Li M. Evaluating deconvolution methods using real bulk RNA-expression data for robust prognostic insights across cancer types. 2026. Zenodo. https://doi.org/10.5281/zenodo.18153909.

# Publisher’s Note

Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional afliations.