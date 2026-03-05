# Research Article

# TMEM106C, BSG, COPE, CDCA8, KPNA2, LIG1, UQCRH, and CCT5: Predictive of Survival and Immunotherapy Resistance in Hepatocellular Carcinoma

Kai Yu , 1,2,3,4 Minqi Chen,1,2,3 Wanchao Hou,1,2,3,4,5 Jinhua Lu,1,2,3 Qianhan Liu,5 Wanrong Zeng,5 Zhengcai Du,1,2,3,5 Xiaotao Hou, 1,2,3,4 Erwei Hao ,1,2,3,4 and Jiagang Deng 1,2,3,4

1 Guangxi Key Laboratory of Efficacy Study on Chinese Materia Medica, Guangxi University of Chinese Medicine, Nanning, China   
2 Guangxi Key Laboratory of TCM Formulas Theory and Transformation for Damp Diseases, Guangxi University of Chinese Medicine, Nanning, China   
3 Guangxi Collaborative Innovation Center of Study on Functional Ingredients of Agricultural Residues, Guangxi University of Chinese Medicine, Nanning, China   
4 University Engineering Research Center of Reutilization of Traditional Chinese Medicine Resources, Nanning, China   
5 College of Pharmacy, Guangxi University of Chinese Medicine, Nanning, China

Correspondence should be addressed to Erwei Hao; ewhao@163.com and Jiagang Deng; dengjg53@126.com

Received 28 October 2025; Revised 10 December 2025; Accepted 23 December 2025

Guest Editor: Peipei Gong

Copyright $^ ©$ 2026 Kai Yu et al. Human Mutation published by John Wiley & Sons Ltd. This is an open access article under the terms of the Creative Commons Attribution License, which permits use, distribution and reproduction in any medium, provided the original work is properly cited.

Introduction: Hepatocellular carcinoma (HCC) remains a leading cause of cancer-related mortality worldwide, with cellular senescence playing a context-dependent role in tumor progression and the immunosuppressive microenvironment. This study is aimed at identifying senescence-related gene signatures through integrated single-cell and transcriptomic analyses to construct a robust prognostic model for predicting survival and immunotherapy response in HCC patients.

Methods: We obtained single-cell RNA sequencing (scRNA-seq) data from the Gene Expression Omnibus (GEO) database and transcriptomic data from The Cancer Genome Atlas (TCGA). The scRNA-seq data were processed using the Seurat and Harmony packages for cell clustering and batch correction. Senescence scores were calculated via the AUCell package, and differentially expressed genes were identified using the limma package. Prognostic genes were selected through univariate and LASSO Cox regression (glmnet package) to construct a risk model, which was validated in multiple independent cohorts. Immune infiltration was assessed with single-sample gene set enrichment analysis (ssGSEA), TIMER, and MCPCounter algorithms, and response to immune checkpoint blockade was predicted using the tumor immune dysfunction and exclusion (TIDE) platform. Experimental validation included qRT-PCR, Cell Counting Kit-8 (CCK-8), wound healing, and Transwell assays in HCC cell lines. Results: A total of 80,997 identified cells were allocated to eight clusters, with an evidently higher percentage of natural killer (NK) cells in HCC samples. A higher senescence score was also seen in HCC samples, and poor prognosis was noticed in the patients of high senescence score group. Further, the DEGs were intersected with the genes highly expressed in Population 4 of NK cells to reveal their enrichment in cell cycle and cell division. Further, eight genes (TMEM106C, BSG, COPE, CDCA8, KPNA2, LIG1, UQCRH, and CCT5) with differential expression in HCC were applied to construct the risk model, which could stratify HCC patients into different risks and predict the prognosis. Besides, the high immune infiltration and expression levels of immune checkpoint–relevant genes yet poor immunotherapy response were noticed in HCC patients of high risk. Further validation tests have suggested that the knockdown of CDCA8 repressed the malignant phenotypes of HCC cells.

Discussion: This integrated analysis establishes a senescence-related gene signature as a robust tool for prognostic stratification and immunotherapy response prediction in HCC. The model highlights the complex interplay between cellular senescence and the immunosuppressive tumor microenvironment, offering insights for personalized treatment strategies. Furthermore, the identified biomarker CDCA8 represents a promising therapeutic target warranting further investigation.

Conclusion: These discoveries provide novel evidence on senescence in HCC, which may tailor the pharmacological interventions to improve the clinical management.

Keywords: cellular senescence; gene signature; hepatocellular carcinoma; prognosis; single-cell RNA sequencing

# 1. Introduction

As the primary malignancy of hepatocytes, hepatocellular carcinoma (HCC) ranks sixth in the most prevalent malignancy and the fourth major cause of cancer-associated mortality across the globe [1, 2]. Liver cirrhosis and chronic hepatitis, alcohol consumption, and some metabolic dysfunction, chronic infection of hepatitis B virus or hepatitis C virus are the main risk factors for HCC [3, 4]. Over the past decades, there has been significant advance made in the treatment of HCC, which has offered the chance of long-term response, including surgery, orthotopic liver transplantation, and some ablative techniques like thermal ablation [5, 6]. Despite these modalities, a great number of patients are not eligible, thus making it of paramount importance to identify some new strategy to improve early HCC detection and prediction of therapeutic responses and survival for HCC patients [7].

It has been documented that cellular senescence in the liver could trigger the growth arrest in cells and has mostly been related to the repressed growth and progression in HCC [4]. Senescent cells are normally metabolically active and could secrete cytokines termed “senescence-associated secretory phenotype” (SASP) factors. Therefore, cellular senescence can repress the progression of HCC via enhancing the clearance of hepatocytes through an orchestrated action of innate and adaptive immunity [8]. Senescent cells engage in intercellular crosstalk via dynamic changes in antigens presented by the major histocompatibility complex and/or surface proteins [9]. Senescent cells create either an anti-inflammatory or pro-inflammatory environment that dynamically influences tissue homeostasis and HCC development through such intricate intercellular communication [10, 11]. The identification of senescencerelated genes (SRGs) with potential diagnostic or prognostic efficacy in HCC has therefore become the objective of this study.

In the meantime, a study has been carried out to recognize transcriptome-wide changes that contribute to malignant transformation of different tissue [12]. Increasing evidences have been also applying genetic prognostic models based on the Cancer Genome Atlas (TCGA) database to a wide range of human malignancies like HCC [13]. Accumulating studies have already addressed the senescence signatures in HCC with the application of both bulk RNA-seq and scRNA-seq, which have successfully pinpointed the HCC-specific senescence pathways [14]. Here, in this study, we further characterized the SRGs in HCC by applying the data from publicly available databases and constructed a relevant prognostic model for immunotherapy response and survival prediction in HCC, with the hope to improve the efficacy of clinical management on HCC.

# 2. Methods

2.1. Data Source. The following data were collected for our analyses:

1. The scRNA-seq data of HCC containing three HCC and three healthy liver samples were downloaded from the dataset GSE162616 [15].

2. TCGA was accessed to download the data of clinical information and gene expression of patients with liver hepatocellular carcinoma (LIHC). The FPKM value in the RNA-seq data was transformed to transcripts with TPM and the $\log _ { 2 }$ transformation was carried out. Samples with survival $> 3 0$ days were retained, and 342 HCC samples and 50 control samples were accordingly collected.

3. The clinical information of HCC patients and the gene expression data were obtained from the dataset GSE43619 (platform: GPL10558). A total of 88 tumor samples were included [16].

4. The ICGC-LIRI-JP cohort (http://lifeome.net/ database/hccdb/home.html) was downloaded from the HCCDB database [17]. A total of 211 HCC and 177 control samples were incorporated.

2.2. Data Processing. The “Read10X” function of the “Seurat” R package was applied to read the scRNA-seq data of each sample [18, 19]. Cells with gene count between 200 and 3000 and with mitochondrial gene count $< 1 0 \%$ were retained and standardized using the “SCTransform” function. Following the dimensionality reduction via principal component analysis (PCA), the intersample batch effects were removed using the “Harmony” R package [20]. The “RunUMAP” function was applied for dimensionality reduction, and the “FindNeighbors” and “FindClusters” functions (parameters: $\mathrm { d i m } s = 1 : 2 5$ and resolution $= 0 . 1$ were employed for clustering the cells. The obtained cell clusters were finally annotated using the markers in the Cell-Marker2.0 database.

Additionally, the “AUCell” R package was applied to calculate the senescence score in different cell populations [21].

2.3. DEGs and Functional Enrichment Analyses. The data from TCGA were applied for the analysis to reveal the DEGs with the help of the “limma” R package [22]. The relevant DEGs were sorted at the parameters $\left| \log 2 \mathrm { F C } \right| > 1$ and adjusted $\boldsymbol { p }$ value $< 0 . 0 5$ . The effects of DEGs were explored according to the three terms of gene ontology (GO) enrichment analysis.

2.4. Construction and Validation of the Risk Model. The prognostically relevant genes were firstly sorted via

univariate Cox regression analysis and reduced using LASSO Cox regression analysis by the “glmnet” R package [23]. The key genes and their coefficients were obtained via stepwise regression and the risk score for the model was calculated using the Formula (1).

$$
\text {R i s k} = \Sigma \beta i \times \text {E x p i} \tag {1}
$$

( $\lvert \beta$ in the formula is the coefficient number, and i represents the gene level of expression.)

The patients were then stratified into high- or low-risk groups based on the median of the calculated risk score, and the Kaplan–Meier (KM) curve was plotted for survival prognostication. The relevant receiver operator characteristic (ROC) curve was plotted, and the AUC value was calculated based on the “timeROC” R package [24].

2.5. Immune Infiltration Analysis. The immune cell infiltration degree was estimated using two complementary algorithms, “MCPCounter” and “TIMER”, to ensure robust and comprehensive profiling of the tumor microenvironment. The scores of 28 types of tumor-infiltrating lymphocytes (TILs) were further calculated using the $\mathrm { ^ { \alpha } G S V A ^ { \prime \prime } \Delta R }$ package [25], which enables a sensitive, nonparametric assessment of immune cell activity based on gene set variation analysis, thereby providing a detailed landscape of lymphocyte subsets within the samples.

2.6. Immunotherapy Response Prediction. The difference on the predicted immunotherapy response in patients of the two groups was compared using the “TIDE” algorithm. Meanwhile, the level of immune checkpoint–relevant genes in the two groups was also compared, and the corresponding results were visualized in a heatmap.

2.7. Cell Culture and Transfection. Human immortal adult liver epithelial cell line THLE-2 (C5664, RRID: CVCL_ 3803) and HCC cell line HuH7 (C5176, RRID: CVCL_ 0336) were all purchased from BD Bio (Hangzhou, China) and cultured as follows: THLE-2 cells were grown in bronchial epithelial cell growth medium (CC-3170, Lonza, Basel, Switzerland) containing $1 0 \%$ fetal bovine serum (FBS, F814- 500, BD Bio, China), epidermal growth factor (5 ng/mL, 01- 107, Merck Sigma, Darmstadt, Germany), and Phosphoethanolamine $7 0 \mathrm { n g / m L }$ , P0503, Merck Sigma, Germany). HCC cells HuH7 were grown in high-glucose DMEM (L1004-500, BD Bio, China) supplemented with $1 0 \%$ FBS. All cells were identified via short tandem repeat analysis and confirmed negative for mycoplasma contamination, which were incubated in an incubator at $3 7 ^ { \circ } \mathrm { C }$ with $5 \%$ $\mathrm { C O } _ { 2 }$ .

Based on the results and the existing studies [26], CDCA8 was applied as the target gene of interest for the knockdown assay. Accordingly, the small interfering RNA targeting CDCA8 and the corresponding negative control with scramble target sequence were all customized and ordered from GenePharma (Shanghai, China), which were then transfected into HCC cells HuH7 using Lipofectamine 2000 transfection reagent (11668027, Invitrogen, Carlsbad,

CA, United States) as per the manuals. The target sequence of the small interfering RNAs was listed in Table S1.

2.8. Quantitative Reverse Transcription Polymerase Chain Reaction (qRT-PCR). The TriZol reagent (15596-026, Invitrogen, United States) was employed to isolate total cellular RNA as per the manuals and the concentration of isolated RNA was thereafter quantified in a spectrophotometer (ND-2000, ThermoFisher Scientific, Waltham, MA, United States). A commercial 1st strand cDNA synthesis kit (D7170S, Beyotime, Shanghai, China) was applied to synthesize the cDNA from $1 \mu \mathrm { g }$ of total RNA, and the PCR was then performed using SYBR Green qPCR Mix assay kit (D7260, Beyotime, China) and CFX384 real-time PCR detection system (Bio-Rad, Hercules, CA, United States) with the indicated primers (detailed information is available in Table S2). The relative mRNA level was gauged with the $2 ^ { - \Delta \Delta \mathsf { c t } }$ method using GAPDH as internal control [27].   
2.9. Cell Viability Assay. The transfected HCC cells HuH7 were seeded in a 96-well plate at the concentration of $2 \times$ $1 0 ^ { 3 }$ cells per well and cultured for 24, 48, and $^ { 7 2 \mathrm { h } }$ , following which 10-μL CCK-8 cell viability test solution from the assay kit (C0037, Beyotime, China) was added for an additional 4- h culture. Thereafter, the OD value was read using a microplate reader (iMark, Bio-Rad, United States) at $4 5 0 \mathrm { n m }$ .   
2.10. Cell Migration Assay. The migration of HCC cells HuH7 following the transfection was explored via scratch assay. Concretely, the transfected cells were grown in a 6- well plate at the concentration of $1 \times 1 0 ^ { 5 }$ cells/well and cultured overnight. Thereafter, a 200-μL pipette tip was applied to make a scratch on the monolayer once cells were completely confluent, and cells were further incubated in an incubator at $3 7 ^ { \circ } \mathrm { C }$ for $4 8 \mathrm { h }$ . An inverted optical microscope (IM-300, Optika Microscopes, Ponteranica, Italy) was adopted to observe the migrated cells and the degree of wound closure $( \% )$ was additionally evaluated.   
2.11. Cell Invasion Assay. Prethawed matrix gel (C0372, Beyotime, China) was added to the top transwell chamber (pore: $8 \mu \mathrm { m } ,$ , code. 3422, Corning, Inc., Corning, NY, United States) beforehand and $2 \times 1 0 ^ { 4 }$ transfected HuH7 cells were populated in the chamber with $2 0 0 \mathrm { - } \mu \mathrm { L }$ serum-depleted media, whereas the bottom transwell chamber was filled with $7 5 0 – \mu \mathrm { L }$ complete culture media with $1 0 \%$ FBS. Following the culture period of $4 8 \mathrm { { h } }$ , a cotton swab was applied to remove the cells in the upper chamber, and those cells invaded to the bottom chamber were serially fixed in $4 \%$ paraformaldehyde (P0099, Beyotime, China) for 10 min and stained in crystal violet (C0121, Beyotime, China) for another 10 min. All invaded cells were finally observed under an inverted optical microscope to quantify the number as needed.   
2.12. Statistical Analyses. All computational analysis was realized using R software (Version 3.6.0), and all data of laboratory assays were processed via GraphPad Prism software (Version 8.0.2). The Wilcoxon test was applied to compare the difference in two continuous variables, and the log–rank

![](images/5e741751c1d6d3d42cd08f4237e2414e4a713641b4a0229eaccde616ae489dd8.jpg)  
(a)

![](images/9ea0e255226584ebd9c73eb226266d5d499c830a9f925a2a011a9aee656aa8b0.jpg)  
(b)   
1: Continued.

![](images/f2d8218e8b7ae88a96db46624e7f78afbe3b42c3750992bf79d1a88eb2b7ba02.jpg)  
Cell_type   
B cells   
$\mathrm { C D 4 + }$ T cells   
${ \mathrm { G Z M B } } +$ T cells   
Hepatocytes

Myeloid cells 1

Myeloid cells 2

NK cells

Plasma B cells

![](images/2c9c60fa3be50bba5d3bd991abfebf0c46f396f06bd876371c081db5a60ef9e7.jpg)  
  
(d)   
1: Continued.

![](images/94335021ce2102580848afd63a48d546a3977c75a28d29864d633e7200450616.jpg)  
(e)

![](images/378b7b7b40b641f68a44566d8fabfb5ea667836fedac5a4386de50fd303dc896.jpg)  
(f )   
1: Identification of SRGs in HCC via scRNA-seq. (a) UMAP plot on the single cell in HCC based on the dataset GSE162616 to reveal Figurespecific cell clusters. (b) The expressions of cell marker genes specific to each cell cluster in bubble plot. (c–d) Difference in the percentage of each cell cluster in the HCC and healthy samples. (e) UMAP plot on the reclustering result of NK cells. (f) The calculated senescence score of each population of NK cells.

test was adopted to compare the survival of patients in different groups. For the experimental data, unpaired $t$ -test, one-way, and two-way ANOVA were applied to compare the data. All data with statistical significance were denoted by the asterisks at the threshold of $\textstyle p < 0 . 0 5$ , and those without statistical significance were marked with “ns” (nonsignificant, $p > 0 . 0 5 ) ,$ ).

# 3. Results

3.1. Identification of SRGs in HCC via scRNA-seq. The data of scRNA-seq were analyzed in the beginning to reveal some SRGs in HCC. Following the procedures of cell filtering, standardization, dimensionality reduction, and clustering, 80,997 cells were identified and allocated to eight main clusters with their distinct markers (Figure 1a,b). The calculation on the percentage of these eight cell clusters in HCC and healthy samples suggested that the percentage of NK cells was evidently higher in HCC samples (Figure 1c,d). Thereafter, all NK cells were extracted and reclustered into five main populations. The senescence score of these populations was additionally calculated, revealing a relatively higher score of Population 4 (Figure 1e,f). These findings revealed the specific cell populations for our research and paved the way for our additional analyses on the genes of interest in HCC.   
3.2. Relationship Between the Senescence Score and the Progression of HCC. The senescence score of samples in TCGA was calculated via ssGSEA, and a higher senescence score was seen in HCC samples than that in healthy samples (Figure 2a). Then, the HCC samples were allocated to the

high or low score group by the median value of the senescence score, and the survival of patients in these two groups was compared. A poor prognosis was noticed in the high score group (Figure 2b), and the senescence score gradually increased with the severity of the clinical stages (Figure 2c,d). To validate our discoveries, similar analyses were also implemented on the ICGC-LIHC-JP cohorts, and similar results were seen as well. In other words, the senescence score was higher in HCC samples, and a higher senescence score was indicative of a worse prognosis (Figure 2e,f), thus demonstrating the involvement of senescence in HCC.

3.3. Sorting on the Feature Genes and Functional Enrichment Analysis. The DEGs of HCC and normal samples in TCGA were firstly analyzed and the relevant results were displayed in a Volcano plot (Figure 3a). The analyzed DEGs were then intersected with the genes highly expressed in Population 4 of NK cells, and 222 common genes were obtained (Figure 3b). GO enrichment analysis was then initiated on these common genes. The corresponding results have manifested that these genes were mainly enriched in DNA conformation change and nuclear division, chromosome segregation (Figure 3c). These findings thus hint at the potential modulatory effects of these overlapped genes on cell cycle and cell division so as to participate in the progression of HCC.   
3.4. Construction and Validation on the Efficacy of the Risk Model. The univariate Cox regression analysis was then performed on the 222 common genes to sort the prognostically relevant genes. Further, LASSO regression analysis and stepwise regression were applied to reduce the number of these

![](images/53db0377181c0109729a62a710477564222a5b06039eb7f444099e993c7237aa.jpg)

![](images/2f64bfedacf4038467ac84f0da8b0b56099b46c05443015bb000d01be368c312.jpg)  
Group   
+ Group = High   
+ Group = Low

![](images/2b56a60d6304c04dc413e14b40b80b2fbc56e4eb7080017dae453116f09dd53a.jpg)  
(a)

![](images/35a95f48e0ac4903a3c62f8676ac266a535b03703f3f1af50197626b2ae18e43.jpg)  
(b)   
  
(d)   
2: Continued.

![](images/5c9100238b79abf4ab5d8738e2255317d874865e874f424c2126f55472ad62b1.jpg)  
(e)

(f )   
2: Relationship between the senescence score and the progression of HCC. (a) Comparison on the senescence score in HCC and Figurenormal samples using the data from TCGA. (b) The association between the survival probability $( \% )$ and the senescence score using the data from TCGA. (c–d) The relationship between the clinical stages and the senescence score. (e) Comparison on the senescence score in HCC and normal samples based on the data from ICGC-LIHC-JP cohort. (f) The association between the survival probability $( \% )$ and the senescence score using the data from ICGC-LIHC-JP cohort. The data with statistical significance were denoted with asterisks $^ { ( ^ { * * * } { } ^ { * } { } ^ { } ) } { } ^ { < 0 . 0 0 0 1 } _ { , } ^ { , }$ ).   
![](images/22bf04d8d437d3c834089e87af9471b119a32ac83c7bcc521046da524d99355c.jpg)  
Group   
+ Group = High   
+ Group = Low

prognostically relevant genes. Finally, eight feature genes were identified and applied to construct the risk model using the formula below (Figures 4a,b):

Risk score $: = 0 . 3 0 1 * T M E M 1 0 6 C + 0 . 3 7 4 * B S G + ( - 0 . 5$ ∗ COPE $\mathbf { \Phi } + 0 . 3 4 1 * C D C A 8 + 0 . 3 4 3 * K P N A 2 + ( - 0 . 7 7 6 *$ LIG1 $) \ + 0 . 2 8 2 * U Q C R H + 0 . 3 0 7 * C C T 5$

The risk score of each sample in TCGA cohort was calculated, and the samples were allocated based on the median of the calculated risk score to the high- or low-risk group. The efficacy of the risk model was then validated in the cohorts of TCGA-LIHC. Based on the results, the poorer prognosis was observed in patients of high-risk group than that of low-risk group (Figure 4c). Additional validation using ICGC-LIHC and GSE43619 cohorts has shown that high-risk group of patients tend to have a shorter overall survival (Figure $\mathrm { 4 d , e }$ ). The ROC curve and the AUC values were further plotted and calculated. In TCGA-LIHC, the AUC value of the risk model in predicting the 1-, 2-, 3-, 4- , and 5-year survival was 0.87, 0.75, 0.72, 0.71, and 0.75 (average: 0.76, Figure 4f). As to the ICGC-LIHC-JP cohorts, the AUC value of the risk model in predicting the 1-, 2-, 3-, and 4-year survival was 0.65, 0.73, 0.75, and 0.74 (average $> 0 . 7 \AA$ , Figure 4g). Besides, in the dataset GSE43619, the AUC value of the risk model in evaluating the 1-, 2-, 3-, 4-, and 5-year survival was 0.89, 0.9, 0.78, 0.61, and 0.57 (average: 0.75, Figure 4h). These discoveries hence demonstrated the efficacy of risk score in stratification of HCC patients into different risks.

Furthermore, a series of laboratory assays were carried out to validate the potential involvement of the eight feature

genes in HCC. Based on the data from quantification test in HCC cells HuH7 and human immortal adult liver epithelial cell line THLE-2, the differential expression of the eight feature genes in HCC cells was observed, with a profound elevated expression of TMEM106C, CDCA8, KPNA2 and UQCRH in HCC cells (Figure S1a). Given that CDCA8 is significantly overexpressed in HCC cells and has been clearly documented in the literature to promote mitotic chromosome segregation and HCC progression [26], it was selected for subsequent functional validation experiments. We validated the efficiency following CDCA8 knockout (Figure S1b). Subsequently, according to the results of CCK-8 (Figure S1c), scratch (Figure S1d), and Transwell assays (Figure S1e), the knockdown of CDCA8 via small interfering RNA could repress the viability, migration, and invasion of HuH7 cells in vitro (Figures S1c, S1d, and S1e).

3.5. Nomogram for Precise Prognostication. To improve the prognostic assessment of risk score in clinical practice, both univariate and multivariate Cox regression analyses were carried out as needed. The results have manifested that both clinical stage and risk score were the independent prognosis factors (Figure 5a,b), hinting that these two factors may have a profound impact on the survival of HCC patients. Thereafter, a nomogram incorporating the clinical stage and risk score was established (Figure 5c). The corresponding calibration curve and decision curve analysis showed that the nomogram is close to the actual prediction on the 1-, 3- and 5-year survival (Figure 5d) and that the integration of clinical stage and risk score can provide more support on

![](images/444d6814a459534da9ee19e53aacfaf0fbe6dadd9ea33381977dd9345947c1d1.jpg)  
? Up   
Down   
No signif

![](images/6ef7c280678a0f4b69f778e0d5f20e720f323ad29aef653eb7d682a748674b34.jpg)

(a)   
(b)   
![](images/1a66a290cf0171caf5ca1ef6ad544f092b9cc6d24c8f57629d7589b6e0d4870f.jpg)  
Ontology

![](images/04dad07ef91e602d1e91f21b37568b5d30417a444534fd55947601f9f118fada.jpg)

BP

![](images/83952a0a4beef46e82a843866d7720b96722fe093fbf54e741c7a00d71a613c7.jpg)

CC

![](images/ae04e32f8b0783f0cba1a0ba53d8b84d86fda8a16ecb746b7343b56abaaceda9.jpg)  
(c)   
3: Sorting on the feature genes and functional enrichment analysis. (a) Volcano plot on the DEGs from the HCC and normal Figuresamples based on the data from TCGA, with downregulated DEGs marked in blue, upregulated DEGs marked in red, and those without statistical significance marked in grey. (b) Venn diagram showing the common genes of the DEGs and the genes highly expressed in Population 4 of NK cells. (c) GO enrichment analysis result on the common genes from Venny analysis.

MF

![](images/e73849d97a9c242d258fdbacdf39c96db5072ea3061676221fca4e8eb5703fca.jpg)  
Type   
Protective   
Risk

![](images/fbc92cc090412025251b81ff1bda688e62e1ed741cc7a011b29d64c95771953c.jpg)  
(a)   
Hazardratio   
(b)   
4: Continued.

![](images/952f140bd6076100dc2a951bab16d7717943393d314c8b6ee6998de2b244df3a.jpg)

![](images/927000c29577eac0ce79696847e12e7324c9e21e07352136e157197cbd71f1e2.jpg)  
Risktype   
+ High   
Low

![](images/cfd586f5092c21545fd33b32e9911416284c669f864fe47b37659e1b7fd9454d.jpg)  
(c)

![](images/8dfd63ec1e720fed4453e622cb54864d423dcd123be377a204fa47e0c84018b5.jpg)  
Risktype   
High   
+ Low

![](images/60de1ea8d3d845293b52e1311668d8a6a8ab89ee232752dedc0252765d0d5529.jpg)  
(e)

![](images/d2935f3e8dff080d9ac373b1cea6f1e0805dbdc8ec8502cb610087197ab42f28.jpg)  
Risktype   
+ High   
Low

(d)

(f )   
4: Continued.   
![](images/e0a2d8ea0837b77723d2c7753116d329ce413004f1117e286feab3abd8a381a6.jpg)  
Type   
1−Years, AUC $= 0 . 8 7$ , 95%CI (0.81−0.92)   
2−Years, AUC $= 0 . 7 5$ , 95%CI (0.68−0.82)   
3−Years, AUC $= 0 . 7 2$ , 95%CI (0.65−0.8)   
4−Years, AUC $= 0 . 7 1$ , 95%CI (0.63−0.79)   
5−Years, AUC $= 0 . 7 5$ , 95%CI (0.67−0.83)

![](images/edbdca1c7c38a75157e14f685789f2637585cee4e1e9c50ad99090994d8369ef.jpg)  
Type   
1−Years, AUC $= 0 . 6 5$ , $9 5 \% \mathrm { C I }$ (0.47−0.83)   
2−Years, AUC $= 0 . 7 3$ , 95%CI (0.61−0.86)   
3−Years, AUC $= 0 . 7 5$ , 95%CI (0.64−0.86)   
4−Years, AUC $= 0 . 7 4$ , 95%CI (0.58−0.89)

(g)

(h)   
4: Construction and validation on the efficacy of the risk model. (a) Genes in the risk model and the correlation coefficient. (b) FigureMultivariate forest plot of the genes in the risk model. (c–e) The overall survival in patients of high-/low-risk group using the data from TCGA-LIHC (c), ICGC-LIHC (d) and dataset GSE42619 (e). (f–h) The calculated AUC values based on the data from TCGA-LIHC (f), ICGC-LIHC (g) and dataset GSE42619 (h). $^ { * } P ^ { < 0 . 0 5 }$ , $^ { * * } p < 0 . 0 1$ , and $^ { * * * } P < 0 . 0 0 1 ,$ ).   
![](images/0ecf17085521b3ba85097809636a3f1e0203b9ca2c3ca5b384d15cc3a8949ba4.jpg)  
  
1−Years, AUC $= 0 . 8 9$ , 95%CI(0.82−0.96)  
2−Years, AUC = 0.9, 95%CI (0.82−0.97)   
3−Years, AUC = 0.78, 95%CI (0.65−0.92)   
4−Years, AUC = 0.61, 95%CI (0.4−0.83)   
5−Years, AUC = 0.57, $9 5 \% C \mathrm { I }$ (0.3−0.84)

clinical decision than the application of clinical stage or other prognostic model alone (Figure 5e), thus demonstrating the potential of nomogram on precise prognostication in HCC.

3.6. Landscape of Immune Infiltration. The immune infiltration status of TCGA-LIHC data was analyzed in the following three algorithms to reveal the potential effects of tumor microenvironment (TME) on the prognostication of HCC. Firstly, the immune infiltration score of each sample in TCGA-LIHC was determined using ssGSEA, revealing that the score was evidently higher in the samples of high risk. In particular, the infiltration degree of myeloid-derived suppressor cells (MDSC), T cells (regulatory T cells, activated $\mathrm { \bar { C } D 4 ^ { + } }$ T cells, central memory $\mathrm { C D 8 ^ { + } }$ T cells), and dendritic cells (activated dendritic cells and immature dendritic cells) was evidently higher in the samples of high risk (Figure 6a).

Secondly, the infiltration status of TILs was evaluated using the TIMER algorithm, and the corresponding results have manifested that the score of TILs in the samples of high risk (Figure 6b). Additionally, MCPCounter analysis suggested the high infiltration of TILs in the samples of high risk (Figure 6c). These evidences collectively demonstrated the high immune infiltration in HCC patients of high risk.

3.7. Predictive Value of Risk Score on the Immunotherapy Response in HCC Patients. The TIDE algorithm was employed to evaluate the therapeutic response of HCC patients to the immune checkpoint inhibitors (ICIs) using the data from TCGA-LIHC. It was illustrated that the percentage of patients at high risk to ICIs was evidently lower than that of low risk (Figure 7a), suggesting the poor response to immunotherapy. Further analyses have unveiled that the TIDE score and the immune evasion-related score (exclusion score) were higher in HCC patients at high risk (Figure $^ { 7 \mathrm { b } , \mathrm { c } ) }$ ). Such discoveries hinted at the possible involvement of immune evasion in these patients at high risk. Additionally, comparison of the expression levels of immune checkpoint–relevant genes showed higher expression levels of these genes in HCC patients at high risk (Figure 7d).

# 4. Discussion

HCC continues to pose a significant clinical challenge due to its high recurrence rate and suboptimal response to current therapies, particularly immunotherapies [28]. Although cellular senescence has been implicated in tumor biology, its specific role in shaping the HCC immune microenvironment

<table><tr><td>Features</td><td>p.value</td><td>Hazard ratio (95% CI)</td><td></td><td></td><td></td><td></td></tr><tr><td>Age</td><td>0.231</td><td>1.01 (1,1.02)</td><td></td><td></td><td></td><td></td></tr><tr><td>Gender</td><td>0.229</td><td>0.8 (0.56,1.15)</td><td></td><td></td><td></td><td></td></tr><tr><td>AJCC stage</td><td>&lt;0.001</td><td>2.77 (1.89,4.05)</td><td></td><td></td><td></td><td></td></tr><tr><td>Grade</td><td>0.724</td><td>1.07 (0.74,1.55)</td><td></td><td></td><td></td><td></td></tr><tr><td>Riskscore</td><td>&lt;0.001</td><td>2.72 (2.19,3.38)</td><td></td><td></td><td></td><td></td></tr><tr><td></td><td></td><td></td><td>0.50</td><td>0.71</td><td>1.0</td><td>1.41</td></tr><tr><td></td><td></td><td></td><td></td><td></td><td colspan="2">Hazard ratio</td></tr></table>

(a)

(c)   
5: Continued.   

<table><tr><td>Features</td><td>p.value</td><td>Hazard ratio (95% CI)</td><td></td><td></td><td></td><td></td></tr><tr><td>Age</td><td>0.776</td><td>1 (0.98,1.01)</td><td></td><td></td><td></td><td></td></tr><tr><td>Gender</td><td>0.076</td><td>0.69 (0.46,1.04)</td><td>1- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</td><td>1- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</td><td>1- 1- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</td><td>1 - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</td></tr><tr><td>AJCC stage</td><td>&lt;0.001</td><td>2.13 (1.44,3.16)</td><td></td><td></td><td></td><td></td></tr><tr><td>Grade</td><td>0.07</td><td>0.68 (0.44,1.03)</td><td>1- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</td><td>1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- -</td><td>1- 1- 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1-</td><td>1- 1- 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1- - 1-</td></tr><tr><td>Riskscore</td><td>&lt;0.001</td><td>2.75 (2.13,3.56)</td><td></td><td></td><td></td><td></td></tr><tr><td></td><td></td><td></td><td>0.50</td><td>0.71</td><td>1.0</td><td>1.41</td></tr><tr><td></td><td></td><td></td><td colspan="4">Hazard ratio</td></tr></table>

(b)

![](images/64e443a8fee1934e566a94e4fef667007374f0d947db0d62eb3cff6478b5cd24.jpg)

![](images/256c48ba06b3f32dad714c641fa97b5d1f0b573c993f95bdb7f771c9afb19923.jpg)

![](images/4f81ece5878be05a6b2ffd0fb744e9f107e707e6aba7b5f9b6a4fcf34e9c287e.jpg)

![](images/d61dc80f2d659312f90ae8bd5e8463c1d2fa5caf26e42f17707b0c4577bdafc5.jpg)  
1−Year   
3−Year   
5−Year

![](images/7a559091ee7b3cb1b38e3e1f6a2b9283a33d0aaa3b64477031311adea0ad3179.jpg)  
(d)

(e)   
5: Nomogram for precise prognostication. (a–b) Univariate and multivariate Cox regression analysis on the risk score and clinical Figurestage. (c) Nomogram incorporating risk score and clinical stage. (d–e) Calibration curve and decision curve of the nomogram. The data with statistical significance were denoted with asterisks $^ { ' * * * } P ^ { < 0 . 0 0 1 ) }$ ).   
![](images/7556f51614a914efa2d4c4bd1697c075600e659b9b7c648e31bc8c71de41f5ce.jpg)  
Nomogram All   
Riskscore None   
AJCC stage

and its translational potential as a predictive biomarker remain poorly defined, underscoring the urgent need for integrative analyses. To address this gap, our study innovatively combined single-cell and bulk transcriptomic data to identify a high-senescence NK cell subpopulation and subsequently constructed an eight-gene senescence-related signature. This signature not only robustly stratifies HCC patients into distinct prognostic groups but also, for the first time, reveals a critical link between a senescence-high phenotype and a dysfunctional immune microenvironment characterized by high infiltration yet poor predicted response to immune checkpoint inhibitors. Collectively, our work provides a novel, clinically applicable tool for risk assessment and highlights cellular senescence as a key determinant of immunotherapy resistance, offering a promising avenue for developing combination strategies to improve outcomes in HCC patients.

Accurate prediction for patients' survival outcomes and treatment responsiveness is fundamental for advancing personalized treatment in precision oncology [29, 30]. With the help of scRNA-seq, a variety of cell types are implicated in the progression of HCC, like cancer-associated fibroblasts [31], tumor-associated neutrophils [32], and cancer stem cells [33], to name a few. Cellular senescence in HCC has been underscored to play a crucial role and regarded as a fail–safe program which can inhibit cell growth and promote tissue repair or the progression of chronic inflammatory liver diseases to trigger carcinogenesis [34, 35]. While linking scRNA-seq with senescence in the field of oncology, a senescence-based gene signature has been proposed in the research of colorectal cancer, which also identified the role of SPP1-positive macrophages in the senescence of colorectal cancer [36]. In our current study, with the purpose of exploring some senescence-related biomarkers in HCC, scRNA-seq analysis was firstly applied to identify the cell

cluster for our research. Based on the dataset GSE162616, NK cells were recognized as the cell cluster with a relatively higher percentage in HCC sample. It has been documented that NK cells take up $2 5 \% { - } 5 0 \%$ of lymphocytes in the liver and that the number of NK cells in the tumor tissues and blood derived from patients with HCC is positively linked to the prognosis and patients' survival, thus demonstrating the role of NK cells in liver immunity [37]. These evidences collectively demonstrated the critical role of senescence in HCC development.

Thereafter, we are aimed at figuring out the potential biomarkers for our research. Toward this end, the genes highly expressed in Population 4 of NK cells (the population of NK cells with the highest senescence score) were intersected with the DEGs in both HCC and normal tissue based on the TCGA data. The subsequent enrichment analysis has revealed the enrichment of these common genes in chromosome segregation, DNA conformation change and nuclear division. Chromosome segregation refers to the partitioning of genetic material into two daughter cells and is one of the most critical processes in cell division [38]. A lesion in the chromosome segregation may lead to the occurrence of chromosome instability, a property which is related to diverse cancer cells and contributes to aging [39, 40]. DNA conformation change is also a crucial mechanism for gene regulation during the development and disease like senescence [41, 42]. Besides, the altered architecture of cell nuclei is often observed in malignant cells and is associated with the cancers, which provides a crucial diagnostic feature [43]. These evidences thus hinted at the possible modulation of these overlapped genes on cell cycle to control the progression of HCC. Then, to narrow down the number of genes of interest for our research, the prognostically relevant genes were additionally identified from the overlapped

![](images/0c6be45e7d83db0cb6b83dd70e75b18ad7f6ff41c03d15aa294babae1e111cfb.jpg)

![](images/2aefcdd6f748851e053bcad6e464962fb15f197b7d5a286741ee4c8cae3ad711.jpg)  
(a)   
(b)   
6: Continued.

![](images/2cc4b8825612d300e272a6c8b5ee96b9a3e776a88e5b8e4f0861d2d682091b54.jpg)  
6: Landscape of immune infiltration. (a) The infiltration score of tumor-infiltrating lymphocytes in TCGA-LIHC with high/low risk Figurescore. (b–c) Difference in the TIMER score and MCPCounter score of the tumor-infiltrating lymphocytes in TCGA-LIHC with high/low risk score. The data with statistical significance were denoted with asterisks $^ { * } p < 0 . 0 5$ , $^ { * * } p < 0 . 0 1$ , $^ { * * * } p < 0 . 0 0 1$ , and $^ { * * * } p < 0 . 0 0 0 1 )$ ) and those without statistical significance were denoted with “ns” $\left( p > 0 . 0 5 \right)$ .

genes, and eight key genes were accordingly identified. TMEM106C belongs to the transmembrane protein family which contributes to the malignant phenotypes and poor prognosis of HCC [44]. BSG is alternatively known as cluster of differentiation 147 and plays a fundamental role in the intercellular recognition implicated in immunologic phenomena, differentiation and development, which can also predict the prognosis in HCC [45, 46]. COPE belongs to the COPI coatomer complex with effects in HCC awaiting to be elucidated in detail [47]. CDCA8 is essential for chromosomal segregation during mitosis, which acts as an oncogene promoting the progression of HCC [26]. KPNA2 is a member of the karyopherin α/importin $\alpha$ family, which

involves in the classical nuclear protein import pathway and promotes the progression of HCC [48]. LIG1 is also shown to express highly in cancer cell lines and its involvement in HCC requires additional validation [49]. UQCRH is a mitochondrial hinge protein promoting the proliferation, migration and energy metabolism of HCC [50, 51]. Besides, CCT5 belongs to the chaperonin-containing TCP1 complex which is upregulated in liver tumors and can predict the shortened overall survival and disease-free survival [52]. These eight genes were incorporated to construct a risk score model which has a strong prognostication efficacy.

The patients of HCC were allocated to high or low risk score by the median value and the immune infiltration status

![](images/1da43f47d8909eeffe7dd28c0b98fb0ab58d198f9773da3aca574f40769239b6.jpg)  
False   
True

![](images/b01c306f52af27da174b83be29f6adcf2b5938311dccc55edb19391c682929a5.jpg)  
  
(b)

![](images/4036e1190ceebc852270cbc30c4ae4240fde20dc7b900d4ac85d916fe8631262.jpg)

![](images/d8c699f8e65484e25fa84d4fa1eb593bcbf67fc1f57f85b4619cbf18728785d5.jpg)  
(c)   
  
7: Predictive value of risk score on the immunotherapy response in HCC patients. (a) Percentage of patients responding to therapies Figureusing immune checkpoint inhibitors. (b–c) The calculated TIDE score and exclusion score in patients of high-/low-risk group. (d) The heatmap showing the expression levels of immune checkpoint-related genes in patients of high-/low-risk group. The data with statistical significance were denoted with asterisks $^ { ' * * * } P ^ { < } 0 . 0 0 0 1 \mathrm { } _ { , } ^ { }$ ).

was determined. The TME has been documented to be composed of various cell types, including mesenchymal cells and resident and infiltrated immune cells [53]. Prediction of clinical outcome and development of relevant immunotherapies involve systematic interrogation of tumor-infiltrating immune cells [54]. As the major component cells of TILs, T cells are proved to exert either antitumor or tumorpromoting effects on HCC [55]. Relevant results of this study have manifested the higher percentage of immune cells in HCC patients of high risk score. Specifically, the percentage of T cells (central memory $\mathrm { C D 8 ^ { + } }$ T cells, activated $\mathrm { C D 4 } ^ { + }$ T cells, and regulatory T cells), dendritic cells (activated dendritic cells and immature dendritic cells), and MDSCs were higher in HCC patients of high risk score. Similar results were also noticed in some existing researches addressing the TILs in HCC [56–60]. These findings collec-

tively underscore that a high-risk senescence-related gene signature is associated with an immunosuppressive tumor microenvironment characterized by abundant yet dysfunctional immune infiltration, which may underlie the diminished response to immunotherapy observed in these patients.

This study has several limitations that should be acknowledged. First, the prognostic model was developed and validated using retrospective data from public repositories. To establish its clinical utility, future work should involve prospective validation in a multicenter cohort, with standardized sample collection and long-term follow-up to assess the model's performance in real-world clinical settings. Second, our analysis is primarily based on transcriptomic data. Protein-level validation of the key signature genes (e.g., via immunohistochemistry on tissue microarrays or

Western blot) is necessary to confirm their expression and biological relevance in HCC tissues. Integrating proteomic data in future studies would provide a more complete functional picture. Third, the cohorts used predominantly represent certain geographic and ethnic populations. Extending validation to more diverse, independent cohorts—particularly from regions with different etiological backgrounds—is essential to evaluate the generalizability of the senescence signature. Finally, although in vitro experiments supported the role of CDCA8, the lack of in vivo functional validation limits the mechanistic understanding of how these genes influence the tumor immune microenvironment. Future studies should employ genetically engineered mouse models or patient-derived xenografts with modulation of key genes (e.g., CDCA8 knockdown/overexpression) to systematically investigate their impact on tumor growth, senescence induction, and response to immunotherapy in a physiological context. Addressing these points will strengthen the translational potential of our findings and provide deeper insights into senescence-mediated immunomodulation in HCC.

# 5. Conclusion

This study constructed an eight-gene senescence-related signature (TMEM106C, BSG, COPE, CDCA8, KPNA2, LIG1, UQCRH, and CCT5) from a high-senescence NK cell subpopulation in HCC. The validated model stratifies patients into distinct prognostic groups and uniquely predicts poorer response to immune checkpoint inhibitors in high-risk patients, linking cellular senescence to an immunosuppressive microenvironment. Functional assays confirmed the oncogenic role of CDCA8. These findings provide a practical tool for risk assessment and highlight senescence modulation as a potential strategy to overcome immunotherapy resistance in HCC.

# Nomenclature

<table><tr><td>HCC</td><td>hepatocellular carcinoma</td></tr><tr><td>SASP</td><td>senescence-associated secretory phenotype</td></tr><tr><td>SRGs</td><td>senescence-related genes</td></tr><tr><td>TCGA</td><td>the Cancer Genome Atlas</td></tr><tr><td>RNA-seq</td><td>RNA sequencing</td></tr><tr><td>scRNA-seq</td><td>single-cell RNA sequencing</td></tr><tr><td>LIHC</td><td>liver hepatocellular carcinoma</td></tr><tr><td>PCA</td><td>principal component analysis</td></tr><tr><td>DEGs</td><td>differentially expressed genes</td></tr><tr><td>GO</td><td>gene ontology</td></tr><tr><td>BP</td><td>biological process</td></tr><tr><td>MF</td><td>molecular function</td></tr><tr><td>CC</td><td>cellular component</td></tr><tr><td>ROC</td><td>receiver operator characteristic</td></tr><tr><td>AUC</td><td>area under the curve</td></tr><tr><td>TILs</td><td>tumor-infiltrating lymphocytes</td></tr><tr><td>FBS</td><td>fetal bovine serum</td></tr><tr><td>NK</td><td>natural killer</td></tr><tr><td>TME</td><td>tumor microenvironment</td></tr><tr><td>MDSC</td><td>myeloid-derived suppressor cells</td></tr><tr><td>ICIs</td><td>immune checkpoint inhibitors</td></tr></table>

# Data Availability Statement

The datasets generated and/or analyzed during the current study are available in the GSE162616 repository (https:// www.ncbi.nlm.nih.gov/geo/query/acc.cgi?ac $: = 1$ GSE162616), GSE42619 repository (https://www.ncbi.nlm.nih.gov/geo/ query/acc.cgi?ac $: = 1$ GSE42619), and GSE43619 repository (https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc $=$ GSE43619).

# Ethics Statement

Ethical approval was not required for this study because it is not involved in any human experiments.

# Consent

The authors have nothing to report.

# Disclosure

All authors read and approved the manuscript.

# Conflicts of Interest

The authors declare no conflicts of interests.

# Author Contributions

All authors contributed to this present work: K.Y., J.D., and E.H. designed the study; J.L., Q.L., and W.Z. acquired the data; K.Y. and M.C. interpreted the data. K.Y. and W.H. drafted the manuscript, Z.D. and X.H. revised the manuscript.

# Funding

This study was supported by the Natural Science Foundation of Guangxi Zhuang Autonomous Region (10.13039/ 100012547; 2025GXNSFBA069220) and the Talent Education Program of Guangxi Science and Technology Project (No: Guike AA23026008).

# Acknowledgements

The authors have nothing to report.

# Supporting Information

Additional supporting information can be found online in the Supporting Information section. Supporting Information 1. Figure S1. Laboratory validation using HCC cells HuH7 to test the involvement of the feature genes in HCC. (a) The quantified mRNA levels of the eight feature genes (for the risk score model) in HCC cells HuH7 and human immortal adult liver epithelial cell line THLE-2. (b) The knockdown efficiency of CDCA8-specific small interfering RNAs in HCC cells HuH7. (c) The quantified $\mathrm { O D } _ { 4 5 0 }$ value in HCC cells HuH7 with or without the silencing of CDCA8 at 0, 24, 48 and $^ { 7 2 \mathrm { h } }$ based on the results of CCK-8 assay. (d–e) Scratch and Transwell assay on

evaluating the in vitro migration and invasion of HCC cells HuH7 with or without the silencing of CDCA8. The data with statistical significance were denoted with asterisks $^ { \ast \ast \ast } p < 0 . 0 0 1$ , vs. THLE-2; $^ { \wedge } p < 0 . 0 1$ , $^ { \wedge \wedge } p < 0 . 0 0 1$ , and $^ { \wedge \wedge } p < 0 . 0 0 0 1 $ ) and those without statistical significance were denoted with “ns” $\left( p > 0 . 0 5 \right)$ .

Supporting Information 2. Table S1. The target sequence for transfection via liposome.

Supporting Information 3. Table S2. Forward and reverse primers for PCR assay.

# References

[1] Y. Zhou, J. Gu, H. Yu, et al., “Screening and Identification of ESR1 as a Target of Icaritin in Hepatocellular Carcinoma: Evidence From Bibliometrics and Bioinformatic Analysis,” Current Molecular Pharmacology 17 (2024): https://doi.org/ 10.2174/0118761429260902230925044009.   
[2] G. Ge, X. Jiang, X. Tian, Y. Zhou, and G. Cao, “The Role of Salvia miltiorrhiza Compounds in Hepatocellular Carcinoma: A Preliminary Investigation Based on Computational Analysis and Liquid Chromatography-Tandem Mass Spectrometry,” Current Pharmaceutical Analysis 21, no. 4 (2025): 249–264, https://doi.org/10.1016/j.cpan.2025.04.001.   
[3] R. Nevola, R. Ruocco, L. Criscuolo, et al., “Predictors of Early and Late Hepatocellular Carcinoma Recurrence,” World Journal of Gastroenterology 29, no. 8 (2023): 1243–1260, https:// doi.org/10.3748/wjg.v29.i8.1243.   
[4] L. Qi, Y. Tan, Y. Zhou, et al., “Proteogenomic Identification and Analysis of KIF5B as a Prognostic Signature for Hepatocellular Carcinoma,” Current Gene Therapy 25, no. 4 (2025): 532–545, https://doi.org/10.2174/ 0115665232308821240826075513.   
[5] S. L. Renne, S. Sarcognato, D. Sacchi, et al., “Hepatocellular Carcinoma: A Clinical and Pathological Overview,” Pathologica 113, no. 3 (2021): 203–217, https://doi.org/10.32074/ 1591-951X-295.   
[6] R. Mu, M. Chang, C. Feng, et al., “Analysis of the Expression of PRDX6 in Patients With Hepatocellular Carcinoma and Its Effect on the Phenotype of Hepatocellular Carcinoma Cells,” Current Genomics 25, no. 1 (2024): 2–11, https://doi.org/ 10.2174/0113892029273682240111052317.   
[7] J. Calderaro, T. P. Seraphin, T. Luedde, and T. G. Simon, “Artificial Intelligence for the Prevention and Clinical Management of Hepatocellular Carcinoma,” Journal of Hepatology 76, no. 6 (2022): 1348–1361, https://doi.org/10.1016/j.jhep.2022.01.014.   
[8] J. C. Acosta, A. Banito, T. Wuestefeld, et al., “A Complex Secretory Program Orchestrated by the Inflammasome Controls Paracrine Senescence,” Nature Cell Biology 15, no. 8 (2013): 978–990, https://doi.org/10.1038/ncb2784.   
[9] L. Chibaya, J. Snyder, and M. Ruscetti, “Senescence and the Tumor-Immune Landscape: Implications for Cancer Immunotherapy,” Seminars in Cancer Biology 86, pt 3 (2022): 827– 845, https://doi.org/10.1016/j.semcancer.2022.02.005.   
[10] S. Ferreira-Gonzalez, D. Rodrigo-Torres, V. L. Gadd, and S. J. Forbes, “Cellular Senescence in Liver Disease and Regeneration,” Seminars in Liver Disease 41, no. 1 (2021): 50–66, https://doi.org/10.1055/s-0040-1722262.

[11] T. F. Greten and T. Eggert, “Cellular Senescence Associated Immune Responses in Liver Cancer,” Hepatic Oncology 4, no. 4 (2017): 123–127, https://doi.org/10.2217/hep-2017-0011.   
[12] D. Saul and R. L. Kosinsky, “Single-Cell Transcriptomics Reveals the Expression of Aging- and Senescence-Associated Genes in Distinct Cancer Cell Populations,” Cells 10, no. 11 (2021): 3126, https://doi.org/10.3390/cells10113126.   
[13] W. Yuan, Y. Xu, Z. Wu, et al., “Cellular Senescence-Related Genes: Predicting Prognosis in Hepatocellular Carcinoma,” BMC Cancer 23, no. 1 (2023): 1001, https://doi.org/10.1186/ s12885-023-11288-1.   
[14] X. He, F. Liu, and Q. Gong, “Identification of a Senescence-Related Transcriptional Signature to Uncover Molecular Subtypes and Key Genes in Hepatocellular Carcinoma,” PLoS One 19, no. 10 (2024): e0311696, https://doi.org/10.1371/ journal.pone.0311696.   
[15] H. Liu, R. Zhao, R. Qin, et al., “Panoramic Comparison Between NK Cells in Healthy and Cancerous Liver Through Single-Cell RNA Sequencing,” Cancer Biology & Medicine 19, no. 9 (2022): 1334–1351, https://doi.org/10.20892/j.issn.2095- 3941.2022.0050.   
[16] B. Dong, J. S. Lee, Y. Y. Park, et al., “Activating CAR and $\beta$ - Catenin Induces Uncontrolled Liver Growth and Tumorigenesis,” Nature Communications 6, no. 1 (2015): 5944, https:// doi.org/10.1038/ncomms6944.   
[17] Q. Lian, S. Wang, G. Zhang, et al., “HCCDB: A Database of Hepatocellular Carcinoma Expression Atlas,” Genomics, Proteomics & Bioinformatics 16, no. 4 (2018): 269–275, https:// doi.org/10.1016/j.gpb.2018.07.003.   
[18] Z. Tan, X. Chen, J. Zuo, S. Fu, H. Wang, and J. Wang, “Comprehensive Analysis of scRNA-Seq and Bulk RNA-Seq Reveals Dynamic Changes in the Tumor Immune Microenvironment of Bladder Cancer and Establishes a Prognostic Model,” Journal of Translational Medicine 21, no. 1 (2023): 223, https:// doi.org/10.1186/s12967-023-04056-z.   
[19] A. Zulibiya, J. Wen, H. Yu, et al., “Single-Cell RNA Sequencing Reveals Potential for Endothelial-to-Mesenchymal Transition in Tetralogy of Fallot,” Congenital Heart Disease 18, no. 6 (2023): 611–625, https://doi.org/10.32604/chd.2023.047689.   
[20] I. Korsunsky, N. Millard, J. Fan, et al., “Fast, Sensitive and Accurate Integration of Single-Cell Data With Harmony,” Nature Methods 16, no. 12 (2019): 1289–1296, https:// doi.org/10.1038/s41592-019-0619-0.   
[21] T. Lu, R. Xu, C. Wang, et al., “Bioinformatics Analysis and Single-Cell RNA Sequencing: Elucidating the Ubiquitination Pathways and Key Enzymes in Lung Adenocarcinoma,” Journal of Thoracic Disease 15, no. 7 (2023): 3885–3907, https:// doi.org/10.21037/jtd-23-795.   
[22] M. E. Ritchie, B. Phipson, D. Wu, et al., “Limma Powers Differential Expression Analyses for RNA-Sequencing and Microarray Studies,” Nucleic Acids Research 43, no. 7 (2015): e47, https://doi.org/10.1093/nar/gkv007.   
[23] S. Engebretsen and J. Bohlin, “Statistical Predictions With Glmnet,” Clinical Epigenetics 11, no. 1 (2019): 123, https:// doi.org/10.1186/s13148-019-0730-1.   
[24] X. Li, J. Lei, Y. Shi, Z. Peng, M. Gong, and X. Shu, “Developing a RiskScore Model Based on Angiogenesis-Related lncRNAs for Colon Adenocarcinoma Prognostic Prediction,” Current Medicinal Chemistry 31, no. 17 (2024): 2449–2466, https:// doi.org/10.2174/0109298673277243231108071620.

[25] S. Hänzelmann, R. Castelo, and J. Guinney, “GSVA: Gene Set Variation Analysis for Microarray and RNA-seq Data,” BMC Bioinformatics 14, no. 1 (2013): 7, https://doi.org/10.1186/ 1471-2105-14-7.   
[26] E. Chen, Y. He, J. Jiang, et al., “CDCA8 Induced by NF-YA Promotes Hepatocellular Carcinoma Progression by Regulating the MEK/ERK Pathway,” Experimental Hematology & Oncology 12, no. 1 (2023): 9, https://doi.org/10.1186/s40164- 022-00366-y.   
[27] K. J. Livak and T. D. Schmittgen, “Analysis of Relative Gene Expression Data Using Real-Time Quantitative PCR and the $2 ^ { - \bar { \Delta } \Delta C _ { T } }$ Method,” Methods 25, no. 4 (2001): 402–408, https:// doi.org/10.1006/meth.2001.1262.   
[28] K. Y. Shen, Y. Zhu, S. Z. Xie, and L. X. Qin, “Immunosuppressive Tumor Microenvironment and Immunotherapy of Hepatocellular Carcinoma: Current Status and Prospectives,” Journal of Hematology & Oncology 17, no. 1 (2024): 25, https://doi.org/10.1186/s13045-024-01549-2.   
[29] Z. Wu, B. Uhl, O. Gires, and C. A. Reichel, “A Transcriptomic Pan-Cancer Signature for Survival Prognostication and Prediction of Immunotherapy Response Based on Endothelial Senescence,” Journal of Biomedical Science 30, no. 1 (2023): 21, https://doi.org/10.1186/s12929-023-00915-5.   
[30] C. Xue, X. Gu, Q. Zheng, et al., “Effects of 3-HAA on HCC by Regulating the Heterogeneous Macrophages—A scRNA-Seq Analysis,” Advanced Science 10, no. 16 (2023): e2207074, https://doi.org/10.1002/advs.202207074.   
[31] L. Yu, N. Shen, Y. Shi, et al., “Characterization of Cancer-Related Fibroblasts (CAF) in Hepatocellular Carcinoma and Construction of CAF-Based Risk Signature Based on Single-Cell RNA-seq and Bulk RNA-seq Data,” Frontiers in Immunology 13 (2022): 1009789, https://doi.org/10.3389/fimmu. 2022.1009789.   
[32] D. Yang, Y. Zhou, Y. Zhang, et al., “Comprehensive Analysis of scRNA-Seq and Bulk RNA-Seq Data reveals Dynamic Changes in Tumor-Associated Neutrophils in the Tumor Microenvironment of Hepatocellular Carcinoma and Leads to the Establishment of a Neutrophil-Related Prognostic Model,” Cancer Immunology, Immunotherapy : CII 72, no. 12 (2023): 4323–4335, https://doi.org/10.1007/s00262- 023-03567-4.   
[33] H. Zheng, Y. Pomyen, M. O. Hernandez, et al., “Single-Cell Analysis Reveals Cancer Stem Cell Heterogeneity in Hepatocellular Carcinoma,” Hepatology 68, no. 1 (2018): 127–140, https://doi.org/10.1002/hep.29778.   
[34] X. Cai, A. Guillot, and H. Liu, “Cellular Senescence in Hepatocellular Carcinoma: The Passenger or the Driver?,” Cells 12, no. 1 (2023): 132, https://doi.org/10.3390/cells12010132.   
[35] Q. Shi, Y. Zeng, C. Xue, Q. Chu, X. Yuan, and L. Li, “Development of a Promising PPAR Signaling Pathway-Related Prognostic Prediction Model for Hepatocellular Carcinoma,” Scientific Reports 14, no. 1 (2024): 4926, https://doi.org/ 10.1038/s41598-024-55086-6.   
[36] S. Yu, M. Chen, L. Xu, E. Mao, and S. Sun, “A Senescence-Based Prognostic Gene Signature for Colorectal Cancer and Identification of the Role of SPP1-Positive Macrophages in Tumor Senescence,” Frontiers in Immunology 14 (2023): 1175490, https://doi.org/10.3389/fimmu.2023.1175490.   
[37] C. Sun, H. Y. Sun, W. H. Xiao, C. Zhang, and Z. G. Tian, “Natural Killer Cell Dysfunction in Hepatocellular Carcinoma and NK Cell-Based Immunotherapy,” Acta Pharmacologica Sinica

36, no. 10 (2015): 1191–1199, https://doi.org/10.1038/ aps.2015.41.   
[38] M. I. Anjur-Dietrich, C. P. Kelleher, and D. J. Needleman, “Mechanical Mechanisms of Chromosome Segregation,” Cells 10, no. 2 (2021): 465, https://doi.org/10.3390/cells10020465.   
[39] K. Tanaka and T. Hirota, “Chromosome Segregation Machinery and Cancer,” Cancer Science 100, no. 7 (2009): 1158–1165, https://doi.org/10.1111/j.1349-7006.2009.01178.x.   
[40] L. Tovini and S. E. McClelland, “Towards Restoring Proper Chromosome Segregation and Preventing Ageing,” EMBO Reports 21, no. 5 (2020): e50322, https://doi.org/10.15252/ embr.202050322.   
[41] B. Chen, Q. Huang, Z. Qu, et al., “Probing Transient DNA Conformation Changes With an Intercalative Fluorescent Excimer,” Angewandte Chemie 60, no. 12 (2021): 6624–6630, https://doi.org/10.1002/anie.202014466.   
[42] J. Qian, X. Zhou, K. Tanaka, and A. Takahashi, “Alteration in the Chromatin Landscape During the DNA Damage Response: Continuous Rotation of the Gear Driving Cellular Senescence and Aging,” DNA Repair 131 (2023): 103572, https://doi.org/10.1016/j.dnarep.2023.103572.   
[43] D. Zink, A. H. Fischer, and J. A. Nickerson, “Nuclear Structure in Cancer Cells,” Nature Reviews Cancer 4, no. 9 (2004): 677– 687, https://doi.org/10.1038/nrc1430.   
[44] J. Duan, Y. Qian, X. Fu, et al., “TMEM106C Contributes to the Malignant Characteristics and Poor Prognosis of Hepatocellular Carcinoma,” Aging 13, no. 4 (2021): 5585–5606, https:// doi.org/10.18632/aging.202487.   
[45] X. Zhu, S. Wang, M. Shao, J. Yan, and F. Liu, “The Origin and Evolution of Basigin (BSG) Gene: A Comparative Genomic and Phylogenetic Analysis,” Developmental and Comparative Immunology 72 (2017): 79–88, https://doi.org/10.1016/ j.dci.2017.02.007.   
[46] Y. Chen, W. Huang, J. Ouyang, J. Wang, and Z. Xie, “Identification of Anoikis-Related Subgroups and Prognosis Model in Liver Hepatocellular Carcinoma,” International Journal of Molecular Sciences 24, no. 3 (2023): 2862, https://doi.org/ 10.3390/ijms24032862.   
[47] H. K. Ahn, Y. W. Kang, H. M. Lim, I. Hwang, and H. S. Pai, “Physiological Functions of the COPI Complex in Higher Plants,” Molecules and Cells 38, no. 10 (2015): 866–875, https://doi.org/10.14348/molcells.2015.0115.   
[48] J. Zhang, X. Zhang, L. Wang, et al., “Multiomics-Based Analyses of KPNA2 Highlight Its Multiple Potentials in Hepatocellular Carcinoma,” PeerJ 9 (2021): e12197, https://doi.org/ 10.7717/peerj.12197.   
[49] E. Martínez-Terroba, T. Ezponda, C. Bértolo, et al., “The Oncogenic RNA-Binding Protein SRSF1 Regulates LIG1 in Non-Small Cell Lung Cancer,” Laboratory Investigation 98, no. 12 (2018): 1562–1574, https://doi.org/10.1038/s41374- 018-0128-2.   
[50] E. R. Park, S. B. Kim, J. S. Lee, et al., “The Mitochondrial Hinge Protein, UQCRH, Is a Novel Prognostic Factor for Hepatocellular Carcinoma,” Cancer Medicine 6, no. 4 (2017): 749–760, https://doi.org/10.1002/cam4.1042.   
[51] H. Wang, Y. Zhang, and S. Du, “Integrated Analysis of Lactate-Related Genes Identifies POLRMT as a Novel Marker Promoting the Proliferation, Migration and Energy Metabolism of Hepatocellular Carcinoma via Wnt $\boldsymbol { \beta }$ -Catenin Signaling,” American Journal of Cancer Research 14, no. 3 (2024): 1316– 1337, https://doi.org/10.62347/ZTTG4319.

[52] J. Xu, Y. Zhang, C. Liu, P. Yan, and Z. Yang, “Roles of the miR-139-5p/CCT5 Axis in Hepatocellular Carcinoma: A Bioinformatic Analysis,” International Journal of Medical Sciences 18, no. 15 (2021): 3556 –3564, https://doi.org/10.7150/ijms.57504.   
[53] B. Cioni, A. Zaalberg, J. R. van Beijnum, et al., “Androgen Receptor Signalling in Macrophages Promotes TREM-1- Mediated Prostate Cancer Cell Line Migration and Invasion,” Nature Communications 11, no. 1 (2020): 4498, https:// doi.org/10.1038/s41467-020-18313-y.   
[54] S. Yu, Y. Wang, J. Hou, et al., “Tumor-In filtrating Immune Cells in Hepatocellular Carcinoma: Tregs Is Correlated With Poor Overall Survival, ” PLoS One 15, no. 4 (2020): e0231003, https://doi.org/10.1371/journal.pone.0231003.   
[55] X. Zheng, W. Jin, S. Wang, and H. Ding, “Progression on the Roles and Mechanisms of Tumor-In filtrating T Lymphocytes in Patients With Hepatocellular Carcinoma, ” Frontiers in Immunology 12 (2021): 729705, https://doi.org/10.3389/ fimmu.2021.729705.   
[56] D. Di Blasi, T. Boldanova, L. Mori, L. Terracciano, M. H. Heim, and G. De Libero, “Unique T-Cell Populations De fine Immune-Inflamed Hepatocellular Carcinoma,” Cellular and Molecular Gastroenterology and Hepatology 9, no. 2 (2020): 195 –218, https://doi.org/10.1016/j.jcmgh.2019.08.004.   
[57] J. Cai, J. Zhao, D. Liu, et al., “Efficacy and Safety of Central Memory T Cells Combined With Adjuvant Therapy to Prevent Recurrence of Hepatocellular Carcinoma With Microvascular Invasion: A Pilot Study,” Frontiers in Oncology 11 (2021): 781029, https://doi.org/10.3389/fonc.2021.781029.   
[58] Z. Wang, L. He, W. Li, et al., “GDF15 Induces Immunosuppression via CD48 on Regulatory T Cells in Hepatocellular Carcinoma,” Journal for Immunotherapy of Cancer 9, no. 9 (2021): e002787, https://doi.org/10.1136/jitc-2021-002787.   
[59] W. Li, G. Chen, H. Peng, et al., “Research Progress on Dendritic Cells in Hepatocellular Carcinoma Immune Microenvironments,” Biomolecules 14, no. 9 (2024): 1161, https:// doi.org/10.3390/biom14091161.   
[60] M. Li, L. Wang, L. Cong, et al., “Spatial Proteomics of Immune Microenvironment in Nonalcoholic Steatohepatitis-Associated Hepatocellular Carcinoma,” Hepatology 79, no. 3 (2024): 560– 574, https://doi.org/10.1097/HEP.0000000000000591.