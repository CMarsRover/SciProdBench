# Multi-omic profiling reveals age-related immune dynamics in healthy adults

https://doi.org/10.1038/s41586-025-09686-5

Received: 2 October 2024

Accepted: 29 September 2025

Published online: 29 October 2025

Open access

Q Check for updates

Qiuyu Gong1,8, Mehul Sharma1,8, Marla C. Glass1 , Emma L. Kuan1 , Aishwarya Chander1 , Mansi Singh1 , Lucas T. Graybuck1 , Zachary J. Thomson1 , Christian M. LaFrance1 , Samir Rachid Zaim1 , Tao Peng1 , Lauren Y. Okada1 , Palak C. Genge1 , Katherine E. Henderson1 , Elisabeth M. Dornisch1 , Erik D. Layton1 , Peter J. Wittig1 , Alexander T. Heubeck1 , Nelson M. Mukuka1 , Julian Reading1 , Garrett Strawn1 , Teminijesu Titus-Adewunmi1 , Kathleen Abadie1 , Charles R. Roll1 , Veronica Hernandez1 , Vaishnavi Parthasarathy1 , Tyanna J. Stuckey1 , Blessing Musgrove1 , Elliott Swanson1 , Cara Lord1 , Morgan D. A. Weiss1 , Cole G. Phalen1 , Regina R. Mettey1 , Kevin J. Lee1 , John B. Johanneson1 , Erin K. Kawelo1 , Jessica Garber1 , Upaasana Krishnan1 , Megan Smithmyer2 , E. John Wherry3,4, Laura A. Vella4,5, Sarah E. Henrickson4,5, Mackenzie S. Kopp1 , Adam K. Savage1 , Lynne A. Becker1 , Paul Meijer1 , Ernest M. Coffey1 , Jorg J. Goronzy6 , Mikael Sigvardsson1 , Cate Speake2 , Thomas F. Bumol1 , Ananda W. Goldrath1 , Troy R. Torgerson1 , Xiao-jun Li1 , Peter J. Skene1 ✉, Jane H. Buckner7 & Claire E. Gustafson1 ✉

The generation and maintenance of immunity is a dynamic process that is dependent on age1–3 . Here, to better understand its progression, we profled peripheral immunity in more than 300 healthy adults (25 to 90 years of age) using single-cell RNA sequencing, proteomics and fow cytometry, following 96 adults longitudinally across 2 years with seasonal infuenza vaccination. The resulting resource generated a single-cell RNA-sequencing dataset of more than 16 million peripheral blood mononuclear cells with 71 immune cell subsets from our Human Immune Health Atlas and enabled us to interrogate how immune cell composition and states shift with age, chronic viral infection and vaccination. From these data, we demonstrate robust, non-linear transcriptional reprogramming in T cell subsets with age that is not driven by systemic infammation or chronic cytomegalovirus infection. This age-related reprogramming led to a functional T helper 2 $( \mathsf { T } _ { \mathsf { H } } 2 )$ cell bias in memory T cells that is linked to dysregulated B cell responses against highly boosted antigens in infuenza vaccines. Collectively, this study reveals unique features of the immune ageing process that occur prior to advanced age and provides novel targets for age-related immune modulation. We provide interactive tools for exploring this extensive human immune health resource at https://apps.allenimmunology.org/aif/insights/dynamicsimm-health-age/.

Tracking the dynamics of healthy immunity over the lifespan is critical for understanding susceptibility to infections, responses to vaccines and the onset of immune-related diseases that occur differentially across the ageing spectrum. Although many studies on immune age utilize single snapshots of the immune system to infer common features of this ageing process1–3 , the function of immune cells is always dictated by some element of time. Innate immune cells (that is, monocytes and neutrophils) heavily engage in rapid and stochastic responses (hours to days), whereas adaptive immune cells (T and B cells) mediate slower but more durable memory responses (days to decades). Indeed, recent studies focused on longitudinal monitoring in the context of infection, vaccination and homeostasis have offered a unique view of

age-associated changes in the immune system and provided deeper insights into the dynamic interplay of human immunity over time4–6 .

The widespread implementation of single-cell RNA sequencing (scRNA-seq) has revolutionized our ability to dissect the complexities of the immune system, enabling deep interrogation of individual immune cells7 . Combining scRNA-seq and other high-plex methods with longitudinal sampling offers unprecedented insights into the ongoing adaptation of the immune system at a single-cell level and the interactions between immune cells and their surrounding microenvironment. Notably, memory T cells and B cells have pivotal roles in long-term immunity, collectively orchestrating responses to pathogens and vaccines and uniquely adapting throughout a lifetime. The memory

1 Allen Institute for Immunology, Seattle, WA, USA. 2 Center for Interventional Immunology, Benaroya Research Institute at Virginia Mason, Seattle, WA, USA. 3 Department of Pharmacology and Translational Therapeutics, University of Pennsylvania School of Medicine, Philadelphia, PA, USA. 4 Institute for Immunology and Immune Health, University of Pennsylvania Perelman School of Medicine, Philadelphia, PA, USA. 5 Department of Pediatrics, Children’s Hospital of Philadelphia and the University of Pennsylvania Perelman School of Medicine, Philadelphia, PA, USA. 6 Division of Immunology and Rheumatology, Department of Medicine, Stanford University School of Medicine, Stanford, CA, USA. 7 Center for Translational Immunology, Benaroya Research Institute at Virginia Mason, Seattle, WA, USA. 8 These authors contributed equally: Qiuyu Gong, Mehul Sharma. ✉e-mail: peter.skene@alleninstitute.org; claire.gustafson@alleninstitute.org

![](images/f327aaebfe2883d477cf4b2877baaccd600443544b2ca526c73b7961839f411e.jpg)  
a   
Young adults 25–35 yr

![](images/09ac23c15192f0260c66fa018b696447074fdc5e0c62f088b083f84b57ddfb2c.jpg)  
Older adults 55–65 yr

![](images/b32a1fe03d9b75c795d9f7b83bf4c0fedf59efb5900d3d711e73498cf9f37c75.jpg)

![](images/1c55a0bd314a7ffa023f7794c53d33ca4afd0a28b9dd9764002544ce2b26b218.jpg)

![](images/6e4abaf8c49fbac7acc8bbe6a2458dde734370591b54a1bde94b1005b4a8fe87.jpg)

![](images/506132ec822211cb93f7a94477fba78b81719ae837168da53771a90fce3cf0bb.jpg)

![](images/2e272055e63eb74f9fc24644f291bf8bb68446bd02b12a9ea71a6590f8a8d980.jpg)

![](images/516e19d3c143ef24ad045e00c825200df6c422d7bcb062b1ab0e51ba42712be4.jpg)

![](images/1034594e6c0c4528215a7bed6549a4b4d6300d5d23bf30a55b121b6b3018a550.jpg)

![](images/42382bb05e35e27d39dba70f3a45518c64ee548b0e3e722a57f14eb2da0a018d.jpg)  
d

![](images/ff6dfa8abc180c46c195fcd781fa8ce03a69ef6ea5083684373c39fd99d3cefa.jpg)

![](images/dd2c52216d0c15ec10409cec9db64986519ad112e18b12608e05f6abf87e689d.jpg)  
f

![](images/cd7001671319d31bf1404c99a83e9f3ee622a2ca6910e34e812c9fb2f4be3261.jpg)  
g

![](images/ef5628dc2be2e9324d8bef73b95091f0c6c2bad56a9cbe4649cf8017df429a57.jpg)

![](images/40517bf1df206883b3cdb5e7ded002d75f4cc43b39df39fc822a7240594d9777.jpg)

![](images/1be574af01d14b98e7a34ac807cc30def177316c8950cb4894fdfb73de307b5c.jpg)

![](images/d6677f9a0090848804293c1a40c973b38905d21d1b376ed619c8d728b89defed.jpg)

![](images/c042d6d984c080c766b21a11091f272e5eaaad78cd5f4a6734cb5b9541638f82.jpg)

![](images/3b11bd6fcbae5931278bde3e6c435fc3215f898f9b8df5d26a4f918222461fbd.jpg)

Fig. 1 | See next page for caption.   
![](images/6c333827c3394c5b86444537d394880e8c8a37d15cf3427db2fd569658c27121.jpg)  
Time since rst draw (days) Young Older

responses in mice and humans can be maintained for decades8,9 . However, mouse memory T cells progressively accumulate unique transcriptional programmes over time8 . Similarly, transcriptional alterations in T cells of humans have been increasingly recognized as a feature of advanced ageing10,11, and are associated with diminished

immune responses and increased vulnerability to infections among older adults12. However, the breadth, variation and, in turn, stability of these changes across the peripheral immune compartment and their link to concurrent age-related immune dysfunction in people, including impaired vaccine-specific antibody production and a

# Article

Fig. 1 | Maintenance of age-related changes in the healthy human immune cell transcriptome over time. a, Overview of the Sound Life cohort of healthy young adults $( n = 4 9 )$ ) and older adults $( n = 4 7 )$ . Blood draws included flu (and no flu) vaccination time courses and stand-alone visits (outside the normal time-point collections). Created in BioRender. Gustafson, C. (2025) https:// BioRender.com/jvjdw16. b, Volcano plot of age-related protein expression differences in the circulating plasma proteome at baseline (flu vaccination year 1, day 0). Two-sided adjusted P values from linear model with multiple-testing correction. c, Normalized CXCL17 and WNT9A protein expression over time in young adult and older adult plasma. Each donors’ samples are connected by a line. Linear regression line with $9 5 \%$ confidence interval in grey. Spearman’s rank correlation coefficients with two-sided P values. Distribution by age group is shown along the right margin of each plot. d, Uniform manifold approximation and projection (UMAP) of the 13.7-million PBMC longitudinal human immune aging dataset. DC, dendritic cell. e, The number of DEGs from DEseq2 analysis (minimal $1 0 \%$ gene expression cut-off, log2(fold change) $> 0 . 1$ and $P _ { \mathrm { a d j } } { < } 0 . 0 5 )$ of immune cells subsets from young adults and older adults at flu vaccination year 1, day 0. Heat map shows DEGs comparing males versus

females (sex), CMV+ versus CMV− individuals (CMV), day 0 versus day 7 influenza vaccination (Flu vax) and day 0 versus day 7 no-vaccination (No vax) groups. ASDC, AXL+ SIGLEC6+ dendritic cells; BaEoMaP, Basophil, eosinophil and mast progenitor cells; cDC1 and cDC2, conventional dendritic cells; CLP, common lymphoid progenitor; CMP, common myeloid progenitor; DN T, double negative T cells; ILC, innate lymphoid cells; MAIT, mucosal-associated invariant T cells; pDC, plasmacytoid dendritic cells. f, Bubble plot of the change in frequency (using centred log ratio (CLR) transformation) and number of DEGs at flu vaccination year 1, day 0 between young adults and older adults. Bubble size shows a combined metric of change defined as $- \mathrm { l o g } _ { 1 0 } ( P _ { \mathrm { a d j } }$ from CLR frequency comparison) × DEG counts. $P _ { \mathrm { a d j } }$ for CLR frequencies from Wilcoxon rank-sum test with Benjamini–Hochberg correction. g, RAM (upregulated genes), calculated as a composite score of the top upregulated DEGs for each subset with more than 20 DEGs, over time in young and older adults. Each donors’ samples are connected with a thin line. Linear regression line shown with $9 5 \%$ confidence interval in grey. Spearman’s rank correlation coefficients with two-sided P values. Distribution by age group is shown along the right margin of each plot.

higher propensity for chronic viral re-activation, have not been fully explained.

Whereas most studies examine features of advanced age (more than 65 years of age), here we focus on individuals at the cusp of ageing (55- to 65-year-old adults; the ‘older’ group) compared with younger adults (25–35 years old; the ‘young’ group), to gain insight into the transition period between functional and diminished immunity. We longitudinally examined peripheral immune cells in these 96 healthy young adults and older adults over 2 years, with annual influenza (flu) vaccination and eight to ten time points per donor. These studies were further expanded to a secondary cohort of 234 healthy adults with age ranges into more advanced ageing (40 to more than 90 years of age). Using scRNA-seq, high-dimensional plasma proteomics and spectral flow cytometry, we investigated the cellular and molecular underpinnings of age-related changes in immune responsiveness to acute and chronic perturbation, revealing insights into the immune dysregulation that occurs during the healthy ageing process prior to advanced age.

# Maintenance of human immunity over time

Studies on the longitudinal dynamics of immune responses in healthy individuals are limited. To address this gap, the Sound Life Project was launched, in which we prospectively recruited13 49 young adults (25–35 years of age) and 47 older adults (55–65 years of age), who were followed over 2 years (Supplementary Table 1). During this time, donors received two seasonal influenza vaccinations and up to ten blood draws (Fig. 1a). As part of this project, peripheral blood mononuclear cells (PBMCs) and plasma were collected at each time point for immune profiling using scRNA-seq, spectral flow cytometry and plasma proteomics, generating a rich resource on human immune health and age described here. We first analysed the circulating proteome, and found that frequencies of cells subsets marked by 69 proteins were differentially expressed with age (65 of these were increased with age and 4 were decreased; adjusted $P$ value $( P _ { \mathrm { a d j } } ) < 0 . 0 5 )$ ), including previously described markers of advanced ageing CXCL17, WNT9A and GDF15 (ref. 14) (Fig. 1b,c). We detected no significant differences in the classic inflammatory proteins TNF, IL-6 or IL-1B, or the recently described age-related marker IL-11 (ref. 15) (Extended Data Fig. 1a). Age-related alterations were maintained over time, with a similar pattern of circulating protein differences being observed one year later (Extended Data Fig. 1b,c). We found no significant changes in the circulating proteome with cytomegalovirus (CMV) infection status (CMV-seropositive (CMV+) or CMV-seronegative (CMV−)) and only one change after influenza vaccination. Thus, we find that circulating hallmarks of ageing persist over time in adults prior to advanced age and without systemic inflammation.

We next interrogated immune cell dynamics in healthy adults using scRNA-seq. Our longitudinal dataset with 71 immune cell subsets labelled using our newly developed Human Immune Health Atlas (Extended Data Fig. 2) consisted of more than 13.7 million PBMCs, with more than 3 million T cells, 1.2 million B cells, 1.1 million natural killer (NK) cells, 2.4 million monocytes, 123,020 dendritic cells and 10,431 haematopoietic precursors, resulting in a rich resource to interrogate age-related changes in peripheral immune cells. Examining RNA expression in 35 T cell, 11 B cell, 7 monocyte, 6 NK cell and 12 other subsets, including dendritic cells and haematopoietic precursors (Fig. 1d), we found that T cells exhibited many transcriptional changes with age (Fig. 1e). Few, if any, age-related transcriptional changes were observed in non-T cell subsets. T cell subsets early in differentiation showed the highest number of age-related differentially expressed genes (DEGs), with naive T cells having the highest number, followed by central memory T $( \mathsf { T } _ { \mathsf { C M } } )$ cells and then effector memory T $( \mathsf { T } _ { \mathtt { E M } } )$ cells. Magnitudes of age-related DEG counts in T cell subsets were similar one year later (Extended Data Fig. 1d). Moreover, patterns of T cell-specific transcriptional changes with age were distinct from those caused by differences in sex, chronic CMV infection or acute influenza vaccination (Fig. 1e). Age-related transcriptional changes did not directly correlate with cell composition (Fig. 1f and Supplementary Table 2). Indeed, core naive CD4 T cells show the most transcriptional changes $_ { n = 3 3 1 }$ DEGs), with no significant difference in frequency $( P _ { \mathrm { a d j } } = 0 . 6 5 )$ with age, whereas core naive CD8 T cells show both transcriptional $_ { n = 1 8 2 }$ DEGs) and frequency changes with age. Thus, T cells exhibit the most transcriptional and compositional alterations that occur prior to advanced ageing, whereas the other innate and adaptive immune compartments present few baseline changes.

The homeostatic ageing process has been linked with transcriptional variation16; however, how immune cell programming varies across human age is largely unknown. To further determine the stability of age-related transcriptional changes in T cells, we analysed transcriptional dynamics over 600 days in the 8 differential immune cell subsets: core naive CD8 T cells; core naive CD4 T cells; CD8 $\mathsf { T } _ { \mathsf { C M } }$ cells; GZMK+ CD27+ CD8 ${ \sf T } _ { \sf E M }$ cells; naive CD4 regulatory T $( \mathsf { T } _ { \mathrm { r e g } } )$ cells; CD4 $\boldsymbol { \mathsf { T } } _ { \mathsf { C M } }$ cells; GZMB− CD27− CD4 ${ \sf T } _ { \sf E M }$ cells; and GZMB− CD27+ CD4 ${ \sf T } _ { \sf E M }$ cells (Fig. 1e). For this analysis, we developed the RNA age metric (RAM), a subset-specific RNA composite score for upregulated (and downregulated) DEGs, as summary metric of age-related transcriptional programming (Extended Data Fig. 3a). As expected, RAM was higher in older adults across all subsets (Extended Data Fig. 3b), with transcriptional reprogramming occurring across the T cell compartment of individuals (Extended Data Fig. 3c). Older adults also maintained higher RAM than young adults over a 2-year period (Fig. 1g and Extended Data Fig. 3d). We further compared RAM (as an indicator of transcriptional

![](images/45e19645de3ac2b18a4daba7b3b76bc8492490c7273b187278b0b4d48505395a.jpg)

![](images/8b18f1e34c7747e07ddb470e911eb17b35ac2be1d7ceb2535cbd07ee0c391a86.jpg)

![](images/248e6e4f5358e280448690b442a904659b617344023ca46a53cfa76d61ca2d1e.jpg)

![](images/1ddeffc79be9e5380ce374bc1b35da6880718aa04b34c06a4d6cddd3f4fa0dce.jpg)

![](images/4a2e88a4b2bd27e93400ae697fe30ab1f7d60abba4b24459ab5928a0cdbe8ce9.jpg)

![](images/930808034fd849aac6e8821f72a758404fbbb352da80c029b823722f8aa98cff.jpg)

![](images/c82486da0dd11797f21299969f94fefe52eac40f46394e893f3d903bef2c64de.jpg)

![](images/be6936774dbd4f4a623408658fd6775daf5dafdeaa19aa15cd0a5bd3195363e4.jpg)

![](images/ecb6df9414b36533e4d4e91a3ac4c388da496a4d0d00b3059dc576f5e022bd06.jpg)

![](images/752ef381531f07f338facb1db6c4d2314bf2cb1dd2619ecd987080d60c393949.jpg)

![](images/60c777590ed2e3b726e2e58e55f4c2b622448fec6c1bb8b3a4c7a81f8b371fb1.jpg)

![](images/9f5e96ab2886ccb70b1ccfdf5491c26365bc78ebec901d2f3be09750f0e56c35.jpg)  
Fig. 2 | See next page for caption.

reprogramming) to two well-established ageing parameters: (1) IMM-AGE6 , based on cellular frequencies from our scRNA-seq data; and (2) Immune Health Metric (IHM)3 , based on whole-blood transcriptomics data that were recently generated from our cohort samples13. All three ageing metrics were significantly correlated (Extended Data

Fig. 4), suggesting that immune ageing occurs at intracellular (RAM), cellular (IMM-AGE) and multi-cellular (IHM) levels. Moreover, these data collectively reveal that the T cell compartment undergoes stable, transcriptional reprogramming before advanced ageing and in the absence of inflammation.

# Article

Fig. 2 | Dynamics of the healthy human immune landscape across age. a, Overview of the follow-up cohort of healthy adults $\scriptstyle \cdot n = 2 3 4 )$ ) ranging in age from 40 to 90 years. Created in BioRender. Gustafson, C. (2025) https://BioRender. com/jvjdw16. b, Normalized protein expression (NPX) of selected age- and inflammation-related serum proteins in our follow-up cohort, with donors ordered by age. c–e, Composition of CD8 T cell (c), CD4 T cell (d) and B cell (e) compartments across ages from the 3.2-million PBMC follow-up scRNA-seq dataset. f,g, Mean RAM (upregulated genes) for the top age-affected immune cell subset across ages for the follow-up cohorts (f) and two external immune ageing datasets17,18 (g). LOESS regression line shown with $9 5 \%$ confidence interval in grey. Spearman’s rank correlation coefficients with two-sided P values. h, Heat map of mean RNA expression by age for selected upregulated genes

identified from initial DEG analysis in the three independent immune ageing datasets. i, RAM comparison for T cell subsets from human mesenteric $\scriptstyle ( n = 2 1 )$ and thoracic $\scriptstyle ( n = 2 1 )$ lymph nodes across ages. LOESS regression line shown with $9 5 \%$ confidence interval in grey. Spearman’s rank correlation coefficients with two-sided P values (Gene Expression Omnibus (GEO) GSE299043). j, RAM comparison for T cell subsets from young adults (20–40 years of age) who are at risk for the development of rheumatoid arthritis (determined by the presence of anti-citrullinated protein autoantibodies; before RA (Pre-RA); $n = 2 3$ ) and healthy controls $\left( n = 6 \right)$ . P values from two-sided Wilcoxon rank-sum test. Box plots show median (centre line), 25th–75th percentiles (box), $1 . 5 \times$ interquartile range (IQR) (whiskers) and all data points (GEO GSE274680).

# Common T cell reprogramming across age

To understand the broader dynamics of proteomic, compositional and transcriptional changes over the course of ageing, we performed immune profiling on a second cohort of healthy adults that spanned into advanced age $\scriptstyle n = 2 3 4$ ; 40 to more than 90 years) (Fig. 2a). The cohort demographics are presented in Supplementary Table 1. Consistent with our longitudinal cohort, proteomic analysis showed that circulating proteins altered with healthy age progressively accumulate across the ageing spectrum (for example, CXCL17, $r = 0 . 7 ,$ $P _ { \mathrm { a d j } } { = } 7 . 5 3 \times 1 0 ^ { - 3 4 } )$ . Although there were modest correlations of IL-6 $( r \bar { = } 0 . 3 5 , P _ { \mathrm { a d j } } = 2 . 9 3 \times 1 0 ^ { - 7 } )$ and IL-11 $( r = 0 . 2 6$ , $P _ { \mathrm { a d j } } { = } 3 . 2 7 \times 1 0 ^ { - 4 } )$ with advanced age, we found no age-related association of the classical inflammatory markers TNF and IL-1B (Fig. 2b), suggesting that distinct types of inflammation may contribute to immune dysregulation later in life.

Using our follow-up scRNA-seq dataset from more than 3.2 million PBMCs, we initially confirmed known hallmarks of immune ageing, including a continuous decrease in core naive CD8 T cells $( r = - 0 . 5 6$ , $P { < } 2 . 2 \times 1 0 ^ { - 1 6 } ,$ ) (Fig. 2c,d) and an expansion of CD27− effector B cells (that is, ‘age-associated B cells’) $( r = 0 . 2 1 $ , $P { = } 0 . 0 0 0 9 8$ ) (Fig. 2e). We then used RAM to track T cell reprogramming and found continuous but non-linear increases in RAM of the eight age-susceptible T cell subsets with age (Fig. 2f). A similar increase was found in two independent scRNA-seq datasets17,18, encompassing more than 1,000 healthy adults (Fig. 2g). Assessing common genes of RAM across subsets, we identified 26 genes that were downregulated with age and 36 that were upregulated with age, including genes associated with effector differentiation (such as PTGER2), intracellular signalling responses (SESN3), cell state polarization (IL16) and apoptosis (STK17A) (Fig. 2h). Utilizing a recently released human tissue atlas19, we also found increasing RAM in multiple T cell subsets in human lymph nodes across age (Fig. 2i), indicating that T cell reprogramming is not just a feature of peripheral blood. Additionally, RAM may be useful to track acceleration of immunological age related to disease onset. To test this theory, we used RAM to analyse transcriptional ageing in a cohort of young adults (20–40 years of age) who were at risk for the development of an age-related autoimmune rheumatoid arthritis20. Notably, we found increased RAM specifically in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells in at-risk adults compared with age-matched healthy controls (Fig. 2j); this T cell subset is known to contribute to the development of autoantibodies in people with clinically diagnosed disease. Thus, these analyses reveal conserved, transcriptional reprogramming in T cell subsets that progressively develops across healthy human age and can be utilized as an indicator of immunological ageing across health and disease.

# Distinct effects of CMV infection and age

CMV is a chronic pathogen that can contribute to low-grade inflammation over time. However, we found no differences in the circulating proteome or increased systemic inflammation between CMV+ and CMV− healthy adults prior to 65 years of age. Thus, to better assess

the effect of CMV infection on the immune landscape, we performed a detailed comparison of the 71 immune cell subsets between CMV+ and CMV− individuals in our longitudinal (CMV+: $n = 4 4$ ; CMV−: $n = 5 2$ ) and follow-up (CMV+, $n = 1 3 6$ ; CMV−, $n = 9 8$ ) cohorts. Using both Wilcoxon and permutation testing, we found three conventional T cell subsets $( \mathsf { K L R F 1 ^ { + / - } G Z M B ^ { + } C D 8 T _ { E M } }$ and KLRF1− GZMB+ CD4 ${ \sf T } _ { \sf E M }$ cells), 2 unconventional T cell subsets (KLRF1+/− effector Vδ1 γδ T cells) and 1 NK cell (adaptive NK cells) to be consistently and significantly increased with CMV infection (Fig. 3a and Supplementary Table 3). These same immune cell subsets showed expansion after CMV seroconversion (Fig. 3b). We next compared the age-associated changes in these expanded subsets in CMV+ individuals. No age-related differences in the frequencies of the terminal-like effector T cell subsets, $\mathsf { K L R F 1 ^ { + / - } G Z M B ^ { + } C D 8 \mathsf { T } _ { E M } }$ cells were detected in CMV+ adults at baseline or over a 2-year period (Fig. 3c,d), possibly due to our cohort age range. There was, however, a significant decrease in adaptive NK cells $( P _ { \mathrm { a d j } } = 0 . 0 1 )$ ) with age, which was maintained over a 2-year period and confirmed by flow cytometry (Fig. 3e,f). Adaptive NK cells from $\mathrm { C M V ^ { + } }$ older individuals also showed a trending decrease in expression of KLRC2, a lineage-defining marker (Fig. 3g), indicating potential changes in intracellular programming. Notably, although CMV infection itself altered the transcriptomes of responding subsets, we found few, if any, age-related transcriptional differences in these subsets (Fig. 3h). CMV infection also did not alter RAM in age-susceptible T cell subsets (Fig. 3i), indicating that chronic CMV infection does not accelerate transcriptional ageing in T cells. Consistently, no differences in senescence or proliferative pathway gene set enrichment were detected with age $( P > 0 . 0 5$ for all comparisons). Thus, we collectively demonstrate that CMV re-shapes the peripheral immune system in a fashion that is maintained over time but transcriptional reprogramming caused by CMV infection is distinct from healthy ageing.

# B cell responses to vaccination with age

It is well known that age affects the ability of an individual to make effective, long-lasting antibody responses to vaccination21–23, but less is known about functional B cell responses in healthy ageing. To study this, we identified 43 young adults and 45 older adults who received the same 2020–2021 inactivated, non-adjuvanted quadrivalent flu vaccine in their first year of sample collection (Fig. 4a). At days 0, 7 and 90 after vaccination, we examined influenza-specific immunoglobulin G (IgG) antibody levels and their functional properties using a custom haemagglutination inhibition (HAI) assay for multiple influenza vaccine strains. Strains in each seasonal flu vaccine are provided in Extended Data Fig. 5a. There were minimal differences between young adults and older adults in flu-specific HAI against most influenza strains, with the notable exception of influenza B/Phuket, which has been a component of the flu vaccine since 2015 (Extended Data Fig. 5b, c). B/Phuket-specific HAI was significantly lower in older adults, both at baseline and at 7 days after vaccination (Extended Data Fig. 5d). To understand differential response capacity independent from baseline levels, we assessed ‘response’ (day 0 versus day 7) and ‘durability’ (day 7 versus day 90) for each vaccine strain, accounting for sex, CMV

![](images/2578f6b9873ecebee3a616fa7cc64f16e2d653bb439b2f8784911aef46832467.jpg)

![](images/48d9253c15e1706c9848e1bb162e546bf420d3928373bda2fa032a3c3e24774b.jpg)

![](images/7ab87e520a954197fb3cf13acb33017f498daf5ec73e46ac3476fe98d4a21c8a.jpg)

![](images/8ac97f2bd1c0fb76e24bc61ae77394da8a02f301b059b9dfb33b43395e77746c.jpg)  
d

![](images/0138960c7b7b5e1b38e7a0e5a76b674cc9bae70cdd99ad0bec48360789a69aaf.jpg)

![](images/599710eac6c07f822adeb298c894afe6d05b559d5cd52c344f72d83ef619a4ca.jpg)

![](images/515984311dc510426adc173ac56d7978c7d2e87c2cff45bcc83c6e840013bd08.jpg)

![](images/a5399949d6d72d9f790d9f9b41c712d66358739f352fc979d2067f054193e418.jpg)  
Fig. 3 | Effect of CMV infection and age on the peripheral immune cell landscape. a, Bubble plot comparison of the change in frequency of cell types (using CLR transformation) between ${ \mathsf { C M V } } +$ adults $( n = 4 4 )$ ) and CMV− adults $\left( n = 5 2 \right)$ at flu vaccination year 1, day 0 in our main cohort and CMV+ adults $\scriptstyle \left( n = 1 3 6 \right)$ and CMV− adults $\scriptstyle ( n = 9 8 )$ ) in our follow-up cohort. Bubble size shows − $\mathbf { l o g } _ { 1 0 }$ (Fisher P value) combined from two-sided adjusted P values derived from the main cohort comparison and follow-up cohort frequency comparison using the Wilcoxon rank-sum test. b,c, UMAP of T cell and NK cell subsets in one young adult CMV sero-converter over time (b) and in CMV+ and CMV− young adults and older adults (c), highlighting immune cell subsets that consistently increase in frequencies in CMV+ individuals. d, Selected subset frequencies among PBMCs over time in young and older adults. Linear regression line shown with $9 5 \%$ confidence interval in grey. Spearman’s rank correlation

and baseline inhibition levels via linear modelling. Although there was cohort heterogeneity in the response to multiple influenza (Fig. 4b), we observed a reduced number of high responders to B/Phuket in older adults that was consistent across flu seasons (Fig. 4c), highlighting both lower baseline inhibition and fewer higher responders in older adults (Fig 4c,d). We found no age-related difference in durability

coefficients with two-sided P values. Distribution by age group is shown along the right margin of each plot. e, Representative flow plots of CD57 and KLRC2 (also known as NKG2C) protein expression in NK cells. Adaptive NK cells are defined as CD57+ KLRC2+ NK cells. f,g, Adaptive NK cell frequencies (f) and mean fluorescence intensity (MFI) of KLRC2 expression on adaptive NK cells (g) in young CMV− adults $( n = 1 2 )$ , young ${ \mathrm { C M V } } +$ adults $( n = 1 2 )$ ), older CMV− adults $( n = 1 2 )$ ) and older CMV+ adults $( n = 1 2 )$ , from spectral flow cytometry analysis. P values from two-sided Wilcoxon rank-sum test. h, Heat map showing mean number of DEGs from CMV+ versus CMV− groups and young versus older CMV+ adults. i, RAM (upregulated genes) in age-susceptible T cell subsets split by age and CMV infection status. P values from two-sided Wilcoxon rank-sum test. Box plots show median (centre line), 25th–75th percentiles (box), 1.5× IQR (whiskers) and all data points.

of HAI responses (Extended Data Fig. 5e–h). These data indicate that although most responses to flu vaccines are intact, the magnitude of the functional antibody response to repetitively boosted flu antigens is reduced prior to advanced age.

We previously observed that memory B cell subsets exhibited transcriptional changes after vaccination (Fig. 1e); thus, we next examined

![](images/fbd3388bb28aabd7c8dc8ed0cb7182eb6d2aea85a39b8b0b76e439390d553a7b.jpg)

![](images/8d660c54217cb067ea6044f7bd83f71eb99bd902afc6602b29a743e0e9225486.jpg)

![](images/20a0366f2fd055c2dda22df0a5d5ee475473afc8773cdd3b179bc31e33e160d9.jpg)

![](images/7c73cce981de8782eec915c5b9a56918b036724c26c9f9868a433b79072969f1.jpg)

![](images/13892539c32a3bcc9592c309cc6a8e5f9dbe5babb9f78575f04034e526aa5360.jpg)

![](images/2f040c117e22c239829ff2da598e5361cffebc1fef261c28760fa60418ca5501.jpg)

![](images/2b8c93ed760d8717ecbd5fcbeb2324464d06dce1414bf3253a5363b1d12c1890.jpg)

![](images/6cf745cacb4ae991cbb54ca65b46c8a598ddc36b939af7635517cddffdb49ff6.jpg)

![](images/7f7ad1469ed6d02d2726f4c50a8ace0b30fe9d48f9a6d21eb682b457907ac370.jpg)

![](images/b8ddb24218b9004d15c6249a732be5685d32d52255e153fb902cb278f6bf1760.jpg)

![](images/f9d32553f8540b108fe59f3f06c923a30407ff4f462b41a6513033e51cf8457a.jpg)

![](images/4f3218e6e1f5633b69cc9e255b5183716ac89ae0882e25d95a2502ab565813a6.jpg)  
Fig. 4 | See next page for caption.

differences in flu vaccine-induced responses in B cells with age. We observed robust increases in plasma cell, CD27− effector memory cell and CD95+ memory B cell frequencies after vaccination in both

young adults and older adults, whereas core memory and type 2 polarized memory B cell subsets showed reduced expansion in older adults (Fig. 4e and Extended Data Fig. 6a). We confirmed these observations

Fig. 4 | Age-associated B cell responses to influenza vaccination. a, Overview of flu vaccination cohort and study design. Created in BioRender. Gustafson, C. (2025) https://BioRender.com/il0up22. b, Circos plot of HAI responses to season flu strains, comparing days 0 and 7 after vaccination in 2020–2021 and 2021–2022 flu seasons. c, HAI response group distribution by age for BYam virus strain (B/Phuket). Response scores are stratified into higher $( \tan 2 5 \%$ ), middle (middle $50 \%$ ) and lower (bottom $2 5 \%$ ). d, HAI mean per cent inhibition for young adults (YA: $n = 4 3 ,$ ) and older adults (OA: $n = 4 5$ ) at day 0, 7 and 90 after vaccination. P values from two-sided paired Wilcoxon signed-rank test. e, UMAP of memory B cell subsets and their differential abundance before vaccination and day 7 after vaccination using Milo. f, Volcano plot of DEGs (DESeq2, two-sided, unadjusted P values) for CD27− effector memory B cells comparing young $\scriptstyle ( n = 2 6 )$ and older $( n = 4 2 )$ adults at day 7 after vaccination. Dark dots signify significantly different genes, light dots indicate nominal significance, and grey

dots show no significant difference with age. g,h, Longitudinal expression of activation genes (g) and immunoglobulin genes (h) in CD27− effector memory B cells, averaged for each age at each timepoint. i, Representative flow cytometry plot of CD19 and IgG protein expression on CD27− effector memory B cells in young $\scriptstyle ( n = 6 )$ and older $\left( n = 6 \right)$ ) adults at day 7 after vaccination. j, B/Phuket-specific IgG levels in plasma at day 0, 7 and 90 after vaccination for young $( n = 4 3 )$ ) and older $( n = 4 5 )$ adults. P values from paired two-sided Wilcoxon signed-rank test for within-group comparisons and unpaired two-sided Wilcoxon rank-sum test for cross-group comparisons. k, B/Phuket-specific IgG2 and IgG3 levels normalized to total B/Phuket-specific IgG levels at day 7 after vaccination for young $( n = 1 0 )$ and older $_ { \it { n } = 1 4 }$ for IgG2; $n = 1 5$ for IgG3) adults. P values from two-sided Wilcoxon rank-sum test. l, Spearman correlations comparing flu-specific responses with RAM for $\mathsf { T } _ { \mathsf { C M } }$ cells. Box plots show median (centre line), 25th–75th percentiles (box), 1.5× IQR (whiskers) and all data points.

using flow cytometry, which showed strong correlations with B cell frequencies detected through RNA sequencing (Extended Data Fig. 6b). Collectively, we observed minimal differences in vaccine-related plasma cells or CD27− effector memory B cell frequencies with age.

We next interrogated transcriptional profiles at day 7 after vaccination. Plasma cells exhibited pathway enrichment indicative of higher activation (Extended Data Fig. 6c), whereas core memory B cells demonstrated lower MYC activation in older adults, aligning with their limited expansion (Extended Data Fig. 6d). By contrast, CD27− effector memory B cells exhibited continuously reduced reactive oxygen species signalling in older adults $( P _ { \mathrm { a d j } } = 0 . 0 4$ ; normalized enrichment score, 1.77; Extended Data Fig. 6e,f), indicative of reduced responsiveness to flu vaccine24. Older adults also had lower expression of genes associated with functional effector memory B cells (Fig. 4f,g), including lineage-defining genes (for example, FCRL5, CD19 and MAS4A1) and activation genes (ZEB2, TBX21 and BATF). Expression of the unswitched isotype immunoglobulin genes IHGM and IGHD was increased in older adults, suggesting reduced B cell affinity maturation. Indeed, a key feature of effective B cell responses to flu vaccination is IgG class-switching and, thereby, increased production of IgG. Notably, CD27− effector memory B cells from older adults displayed consistently lower expression of IgG genes at day 7 (Fig. 4h), highlighting altered class-switching among this memory subset with age. Using a cytometry-based B cell annotation strategy25, we confirmed the reduced frequency of $\mathbf { l g 6 ^ { + } C D 2 7 }$ effector memory B cells in older adults after vaccination (Fig. 4i and Extended Data Fig. 6g). This subset also expressed less CD19 protein in older adults (Extended Data Fig. 6h), corresponding to their age-related gene expression profiles. Thus, CD27− effector memory B cells, an important subset in the development and maintenance of antibody responses to flu vaccination24,26, display altered transcriptome and less IgG with age, which is consistent with lower B/Phuket-specific IgG in older adults (Fig. 4j).

Influenza vaccination classically induces strong IgG1 and IgG3 responses27. Notably, CD27− effector memory B cell subset demonstrated altered IgG isotype expression with IGHG2 being more highly expressed than IGHG1, IGHG3 and IGHG4 in older adults (Fig. 4h). Thus, we hypothesized that flu-specific IgG isotype responses may be altered with age. An assessment of flu strain-specific IgG2 and IgG3 levels showed that levels of IgG3 for all strains increased after vaccination, whereas IgG2 levels only increased for B/Phuket (Extended Data Fig. 7a,b). This increase in B/Phuket haemagglutinin (HA)-specific IgG2 was observed in both young adults and older adults, but to a greater degree in the older adults. Indeed, we observed a significant skewing in the IgG2/IgG3 ratio in older adults $\scriptstyle { \cal P } = 0 . 0 4 8 )$ ), with the relative amount of B/Phuket-specific IgG2 on day 7 increasing in older adults (Fig. 4k). A increasing trend in IGHG2/IGHG3 RNA ratios was also found in flu-specific core memory B cells from older (more than 65 years of age) adults in an independent dataset28 (Extended Data Fig. 7c,d). IgG class-switching requires T cell help. Consistently, flu-specific IgG2/IgG3 skewing, effector memory B cell activation and flu-specific HAI correlated with transcriptional

reprogramming of memory T  cells (Fig.  4l). This suggests that age-related changes in memory T cell reprogramming may contribute to altered B responses to seasonal flu vaccination in older adults.

# $\mathbb { T } _ { \mathbb { H } ^ { 2 } }$ bias and B cell responses with age

Memory CD4 T cells have a critical role in supporting B cell activation, class switching and affinity maturation29. However, activated follicular helper T $( { \sf T } _ { \mathrm { F H } } )$ cells (defined as $\scriptstyle 1 \mathbf { C O S ^ { \ast } C D 3 8 ^ { \ast } P D 1 ^ { \ast } C X C R 5 ^ { \ast } C D 4 ^ { \cdot } }$ T cells) show no frequencies differences at day 7 after vaccination with age (Extended Data Fig. 8a). These data, in tandem with similar frequencies of plasma cells (Extended Data Fig. 6a), indicate that the general process of antigen-specific activation and expansion are maintained throughout healthy adulthood. Thus, we hypothesized that transcriptional reprogramming of memory CD4 T cells may alter their functionality with age. Using recently described transcriptional T cell state signatures30, we compared $\sf { T } _ { \mathrm { F H } }$ states of CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells between age groups. $\mathrm { T } _ { \mathrm { F H } }$ signatures, including expression of the main lineage-defining marker CXCR5, in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells decreased with age (Extended Data Fig. 8b–d). This is consistent with reduced, albeit not statically significant, CXCR5 protein levels on CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells from older adults (Extended Data Fig. 8e). Moreover, CD4 $\mathtt { T _ { C M } }$ cells from older adults had reduced receptor–ligand interaction propensity with core memory B cells (Extended Data Fig. 8f), stemming from reduced CD40LG expression in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells but no reduction in CD40 expression in core memory B cells (Extended Data Fig. 8g). Consistently, CD40 expression by influenza HA-specific core memory B cells was similar between young adults and older adults (more 65 years of age) (Extended Data Fig. 7e). However, in vitro T cell receptor (TCR) activation upregulated CD40LG protein levels to a similar degree on CD4 memory T cells regardless of age, except in more differentiated CD27− CD4 ${ \sf T } _ { \sf E M }$ cells (Extended Data Fig. 8h). Thus, the B cell helper capacity within CD4 $\mathtt { T _ { C M } }$ cells appears to be relatively intact in adults prior to advanced age.

In vitro human studies link skewing of IgG2 and IgG3 class-switching to IL-4 stimulation of B cell subsets31. Thus, we next interrogated differences in T helper 1 $( \mathsf { T } _ { \mathsf { H } } \mathbf { 1 } )$ -like, $\mathrm { T } _ { \mathrm { H } } 2$ -like and T helper 17 $( \mathsf { T } _ { \mathsf { H } } \mathbf { 1 } 7 )$ -like states of the T cell compartment with age. Although we observe no increase of T helper-associated cytokines in the circulation with age (Extended Data Fig. 9a,b), older adults exhibited a significant skewing of $\Gamma _ { \mathrm { H } } 2$ -like state in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells compared with young adults (Fig. 5a). The increased $\mathrm { T } _ { \mathrm { H } } 2$ -like state was maintained over time in older adults (Fig. 5b). Moreover, we found a continuous increase in the $\mathrm { T } _ { \mathrm { H } } 2$ -like state in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells into advanced age (Fig. 5c). Neither $\mathrm { T _ { H } } \mathrm { 1 }$ -like states nor $\mathrm { T _ { H } } \mathrm { 1 7 }$ -like states changed significantly with age or over time. To confirm the association between age and the development of $\Gamma _ { \mathrm { H } } 2$ -like states, we utilized a tri-modal TEA-seq dataset (incorporating scRNA-seq, epitope and chromatin accessibility data) to simultaneously interrogate transcription factor activity and CD4 T cell states32. Using RNA-based pseudotime to order CD4 T cells by transcriptional similarity (Fig. 5d), we analysed the corresponding single-cell assay for transposase-accessible

![](images/fda9b2311b1d73e17e4a0ad33e54dc224f01a1975ebd19479a66232a5053c9e0.jpg)

![](images/8377bff544045760cbdc27a160a64408f49fb85106d04a828882e7518c3a57a2.jpg)

![](images/d6fe2896f76dd940180c0c60d0bc95f1e98dfa48b7baa6dcc0177012d3d56b22.jpg)  
c

![](images/388aab4957378de99bc62c3d4e0cc8144c126dc5f7f9d40624d46c43dda7fa90.jpg)  
d

![](images/7e16b584693b670c248ac32e59350b0e328719966977dab927b8bc8d2973db1a.jpg)  
e

![](images/bbe837f5d31e589fe48c090ad627c84fae2a5f62160868a8155c0e92d1d0a3a5.jpg)  
f

![](images/f34931bd9150a7565ba3cec621db7de761ea7df05dd1ce9273cf797dfd870836.jpg)

![](images/e16bf98bfb218f1a3f5e2d54e42d2226e583ea4c00630507ef15e4a97bf9d545.jpg)  
h

![](images/c17975906079c1077819381d8668a8df532f8ff10c14fb327a875a6ad1311630.jpg)  
i

![](images/f3afbc86f413e2c0f88cbed962676e5c82305137e86b4403bf453bd259fc1550.jpg)  
  
Fig. 5 | Accumulation of altered $\mathbf { T _ { H } } \mathbf { 2 }$ -like states in memory T cells with age. a, Triangle plots of $\mathrm { T _ { H } } \mathrm { \mathbf { 1 } }$ $\mathsf { T } _ { \mathsf { H } } 2$ and ${ \sf T } _ { \sf H } 1 7$ state scores in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells from young adults and older adults $( n = 9 6 )$ . b, $\mathrm { T _ { H } } \mathrm { \mathbf { 1 } }$ and $\mathsf { T } _ { \mathsf { H } } 2$ state scores in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells over time in young and older adults. Linear regression line shown with $9 5 \%$ confidence interval in grey. Spearman’s rank correlation coefficients with two-sided P values. Distribution by age group is shown along the right margin of each plot. c, Triangle plots of $\mathrm { T _ { H } } 1$ , ${ \sf T } _ { \mathrm { H } } 2$ and $\mathrm { T _ { H } } \mathrm { 1 7 }$ state scores in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells from our follow-up cohort $( n = 2 3 4 )$ ). d, RNA-based trajectory analysis of CD4 T cells from the T cell TEA-seq dataset. e, $\mathrm { T _ { H } } \mathrm { 1 } \cdot$ - and $\mathsf { T } _ { \mathsf { H } } 2$ -related transcription factor motif accessibility differences based on Chromvar analysis of scATAC-seq data from TEA-seq across CD4 T cells from children $( n = 8 )$ and older adults $( n = 8 )$ . Teal indicates lower accessibility in older adults compared with children and bronze indicates higher accessibility in older adults compared with children. Top plot shows cell   
subset distribution across path 1. f, Chromatin accessibility tracks of the IL4 gene region in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells. Chr. 5, chromosome 5. g, Concentration of IL-4 secreted from T cells of young $\scriptstyle ( n = 1 6 )$ and older $\scriptstyle ( n = 1 6 )$ ) adults after 4 h and 24 h of stimulation with anti-CD3 and anti-CD28. P values from two-sided Wilcoxon rank-sum test. Box plots show median (centre), 25th–75th percentiles (box), $1 . 5 { \times } 1 0 \mathrm { R }$ (whiskers) and all data points. h, Representative IL-4 and IFNγ expression by memory CD4 T cells, determined by flow cytometry. i, Heat map of IFNγ− IL $\cdot 4 ^ { + }$ memory T cell frequencies from young $( n = 1 2 )$ and older $( n = 1 2 )$ ) adults rested for 4 h without TCR stimulation. P values from two-sided Wilcoxon rank-sum test. j, Spearman correlations of IFNγ− IL-4+ CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells with RAM in $\mathrm { C D 4 T _ { C M } }$ cells and IL-4 secretion after TCR stimulation with frequencies of IFNγ− IL-4+ CD4 $\boldsymbol { \mathrm { T } } _ { \mathrm { C M } }$ cells and normalized B/Phuket-specific IgG2 levels at day 7 after vaccination. Spearman’s rank correlation coefficients with two-sided P values.

chromatin with sequencing (scATAC-seq) data for transcription factor motif enrichment in open chromatin regions and compared this with predicted transcription factor activity. Activity of GATA3, an important $\mathrm { T } _ { \mathrm { H } ^ { 2 } }$ -associated transcription factor, was significantly increased across the memory CD4 compartment with increasing age, including in CXCR5+ and CXCR5− CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells (CD4 $\mathrm { T _ { C M } }$ cells, $P { = } 0 . 0 0 0 1 6 ) ,$ (Fig. 5e). Indeed, GATA3 activity directly correlated with the $\mathrm { T } _ { \mathrm { H } } 2$ -like transcriptional state in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells $( r = 0 . 5 6$ , P = 0.026). Moreover, activities of other $\mathrm { T } _ { \mathrm { H } } 2$ -related transcription factors, including STAT6, STAT5A and IRF4, increased in association with GATA3. The activity of TBX21, the main ${ \sf T } _ { \sf H } \mathbf { 1 }$ -associated transcription factor, did not change significantly with age. Notably, memory CD8 T cell subsets also demonstrated increased GATA3 activity with age (Extended Data Fig. 9c,d), implicating broad $\mathrm { T } _ { \mathrm { H } } 2$ -like skewing across the memory T cell compartment.

Classically, $\mathrm { T } _ { \mathrm { H } } 2$ skewing associates with higher propensity to secrete IL-4. Consistent with higher GATA3 activity and a $\mathrm { T } _ { \mathrm { H } } 2$ -like transcriptional state, older adults exhibited increased chromatin openness at the IL4 locus in CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells (Fig. 5f) and significantly higher IL-4 production from their T cells after TCR activation (Fig. 5g). Increased populations of IFNγ+ IL- $4 ^ { + } \mathbf { C } \mathbf { D } 2 7 ^ { + }$ memory CD8 T cell subsets in older adults were observed after TCR stimulation, although this was not significant $( P { = } 0 . 0 5 6 )$ ) (Extended Data Fig. 9e,f), and this was associated with increased B/Phuket-specific IgG3 at day 7 after vaccination (Extended Data Fig. 9g). Moreover, multiple memory CD4 and CD8 T cell subsets displayed significantly higher spontaneous IL-4 production in older adults, aligning with our trajectory analyses suggesting $\mathrm { T } _ { \mathrm { H } ^ { 2 } }$ -like state predisposition across multiple T cell subsets (Fig. 5h,i). The frequencies of spontaneous IFNγ− IL- $4 ^ { + } \mathsf { C D 4 I _ { C M } }$ $\mathsf { T } _ { \mathsf { C M } }$ cells strongly correlated with CD4 $\mathsf { T } _ { \mathsf { C M } }$ cell RAM $\begin{array} { r } { ( { P = 0 . 0 0 4 3 } ) } \end{array}$ ) and IL-4 production $( P = 0 . 0 0 8 1 )$ (Fig. 5j), demonstrating a direct link between transcriptional state of CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells and downstream functionality. Moreover, B/Phuket-specific IgG2 levels at day 7 after vaccination positively correlated with IL-4 production $( P = 0 . 0 3 7 )$ ). Collectively, we demonstrate that memory T cells in adults becomes progressively skewed towards $\mathrm { T } _ { \mathrm { H } } 2$ -like states prior to advanced age and that this reprogramming associates with reduced memory B cell activation, altered class-switching and diminished antibody function with increasing age and repeated antigen exposure.

# Discussion

Human ageing is a non-linear process33. Similarly, age-associated diseases such as cardiovascular or neurodegenerative diseases have risk profiles that do not increase proportionally with age34–36. Autoimmune disorders such as multiple sclerosis, systemic lupus erythematosus and inflammatory bowel disease also show non-linear risk trajectories with age, with a mean age of diagnosis around 50 years of age37. Understanding the inherent complexities of the immune system over time is essential for elucidating drivers of these age-associated diseases, as well as the healthy ageing process. In this study, we add to this growing and clinically important literature by providing a comprehensive analysis of the ageing human peripheral immune system and its cellular and molecular dynamics over time. We studied features of the healthy peripheral immunity that precede functional decline with advanced ageing (that is, more than 65 years of age), and established that early differentiated T cells were the major immune cell types involved in transcriptional ageing. There was little to no age-related effect on the more terminal memory T cell subsets, in contrast to inflammatory, senescent or exhausted T cell features that are commonly associated in advanced ageing studies38,39. We propose that the reported transition towards exhaustion may occur in more advanced age, reflected in the non-linear trajectories of the RAM noted across our cohorts. These findings, alongside remarkably stable transcriptional programming in many other immune subsets over ages, suggest that immune ageing unfolds not as a steady decline, but as a dynamic, non-linear process shaped by both intrinsic and extrinsic factors.

To better understand the dynamic processes that drives immune alterations, we more deeply interrogated immune responses associated with acute (influenza vaccine) and chronic (CMV infection) perturbations with age. CMV infection, a viral infection that is implicated in chronic immune activation and modulation of protective immunity in adults40, led to the acquisition of longitudinally stable, terminally differentiated cytotoxic T cell subsets and adaptive NK cells. However, CMV-responding subsets did not display transient or cumulative reprogramming as one may expect from recurring or continuous immune perturbation during the ageing process. Given that CMV activation and exposure significantly influence the success of solid-organ transplantation41, further research into the persistent cytotoxic reshaping of the immune cell landscape and its potential role in immune-mediated disease risk across more advanced ages is warranted.

The ability to respond to vaccination is critical for protective immunity. By studying the influenza vaccine responses, we were able to identify molecular mechanisms driving reduced protective responses with age. Specifically, the CD27− effector B cell subset population of older adults demonstrated lower reactive oxygen species signalling pathway activity, lower frequencies of IgG+ cells28, and a reduced gene programme affiliated with long-lived humoral responses in the context of influenza vaccination24, as well as altered IGHG gene expression that associate with higher IgG2/IgG3 skewing in the flu-specific IgG repertoire specifically against highly boosted antigens with increasing age. This skewing is consistent with the expected IgG2-bias switching induced by the addition of IL-4 to human memory B cell in vitro31. The involvement of the effector B cells, along with ${ \sf T } _ { { \sf H } } \mathbf { 1 }$ cells, both of which express Tbet, was also recently shown to be necessary in predicting influenza vaccine responses42. Consistently, the only described Tbet-deficient patient presents with impaired effector B cell development and high levels of $\mathrm { T } _ { \mathrm { H } } 2$ cells43,44. We also find a progressive accumulation of a $\mathrm { T } _ { \mathrm { H } } 2$ bias state in memory T cells across ages. This aligns with the increase in $\mathrm { T } _ { \mathrm { H } ^ { 2 } }$ CD4 T cells previously shown in advanced age17,45. The expression of GATA3, the main $\mathrm { T } _ { \mathrm { H } } 2$ -driving transcription factor, can be modulated by several features linked with age, including DNA damage, TCR signalling strength and IL-2 responses46,47. GATA3 in tandem with functional $\mathrm { T } _ { \mathrm { H } } 2$ skewing is closely associated with reduced TCR signalling strength, including in patients with inborn errors in this pathway48. Thus, we postulate that this age-dependent $\mathrm { T } _ { \mathrm { H } } 2$ bias in CD4 T cells and CD8 T cells is broadly driven by reduction in T cell signalling strength over time. Moreover, the spontaneous generation of IL-4 from $\mathrm { T } _ { \mathrm { H } } 2$ -biased T cells can lead to the development of autoimmune-like disorders, including IgG isotype skewing in mice49. Similarly, we find higher spontaneous levels of IL-4 in memory T cells linked to flu-specific IgG2/IgG3 isotype skewing and accelerated transcriptional reprogramming of CD4 $\mathtt { T _ { C M } }$ cells in young adults at risk for rheumatoid arthritis, an autoimmune disease. Thus, age-related transcriptional programming in T cells may contribute, not just to reduced vaccine responses, but also to dysregulation of immune tolerance and increased risk for certain autoimmune diseases.

Collectively, our study provides a unified model of immune ageing in which $\Gamma _ { \mathrm { H } } 2$ -biased T cell reprogramming with age promotes reduced effector B cell activation, altered antibody class-switching and impaired antibody functionality in settings of repetitive antigen exposure. We also demonstrate that the stable state of peripheral immune cell subsets changes with age and affects immune responsiveness independently of overt systemic inflammation or underlying chronic CMV infection. These studies highlight the importance of considering age in the design of vaccination strategies, cell-based therapies and clinical immune-focused treatments. Future studies to identify mediators of age-specific changes at the sites of active immune responses—secondary lymphoid tissues19,42—and on how differing dynamics of antigen-specific exposures (for example, acute but repetitive versus continuous) shape immunity will provide deeper insight into healthy immunity and its regulation during the ageing process, and its contribution to health and disease.

# Online content

Any methods, additional references, Nature Portfolio reporting summaries, source data, extended data, supplementary information, acknowledgements, peer review information; details of author contributions and competing interests; and statements of data and code availability are available at https://doi.org/10.1038/s41586-025-09686-5.

1. Sayed, N. et al. An inflammatory aging clock (iAge) based on deep learning tracks multimorbidity, immunosenescence, frailty and cardiovascular aging. Nat. Aging 1, 598–615 (2021).   
2. Whiting, C. C. et al. Large-scale and comprehensive immune profiling and functional analysis of normal human aging. PLoS ONE 10, e0133627 (2015).   
3. Sparks, R. et al. A unified metric of human immune health. Nat. Med. 10, 2461–2472 (2024).   
4. Fourati, S. et al. Pan-vaccine analysis reveals innate immune endotypes predictive of antibody responses to vaccination. Nat. Immunol. 23, 1777–1787 (2022).   
5. Van Phan, H. et al. Host–microbe multiomic profiling reveals age-dependent immune dysregulation associated with COVID-19 immunopathology. Sci. Transl. Med. 16, eadj5154 (2024).   
6. Alpert, A. et al. A clinically meaningful metric of immune age derived from high-dimensional longitudinal monitoring. Nat. Med. 25, 487–495 (2019).   
7. Mogilenko, D. A., Shchukina, I. & Artyomov, M. N. Immune ageing at single-cell resolution. Nat. Rev. Immunol. 22, 484–498 (2022).   
8. Soerens, A. G. et al. Functional T cells are capable of supernumerary cell division and longevity. Nature 614, 762–766 (2023).   
9. Akondy, R. S. et al. Origin and differentiation of human memory CD8 T cells after vaccination. Nature 552, 362–367 (2017).   
10. Zhang, H. et al. Aging-associated HELIOS deficiency in naive CD4+ T cells alters chromatin remodeling and promotes effector cell responses. Nat. Immunol. 24, 96–109 (2022).   
11. Lu, J. et al. Heterogeneity and transcriptome changes of human CD8+ T cells across nine decades of life. Nat. Commun. 13, 5128 (2022).   
12. Gustafson, C. E., Kim, C., Weyand, C. M. & Goronzy, J. J. Influence of immune aging on vaccine responses. J. Allergy Clin. Immunol. 145, 1309–1321 (2020).   
13. Smithmyer, M. E. et al. Longitudinally stable T cell function and innate immune activation distinguish healthy adult immunotypes. Sci. Transl. Med. 17, eadt4605 (2025).   
14. Argentieri, M. A. et al. Proteomic aging clock predicts mortality and risk of common age-related diseases in diverse populations. Nat. Med. 30, 2450–2460 (2024).   
15. Widjaja, A. A. et al. Inhibition of IL-11 signalling extends mammalian healthspan and lifespan. Nature 632, 157–165 (2024).   
16. Matsuzaki, T., Weistuch, C., de Graff, A., Dill, K. A. & Balázsi, G. Transcriptional drift in aging cells: a global decontroller. Proc. Natl Acad. Sci. USA 121, e2401830121 (2024).   
17. Terekhova, M. et al. Single-cell atlas of healthy human blood unveils age-related loss of NKG2C+ GZMB− CD8+ memory T cells and accumulation of type 2 memory T cells. Immunity 56, 2836–2854.e9 (2023).   
18. Yazar, S. et al. Single-cell eQTL mapping identifies cell type-specific genetic control of autoimmune disease. Science 376, eabf3041 (2022).   
19. Wells, S. B. et al. Multimodal profiling reveals tissue-directed signatures of human immune cells altered with age. Nat. Immunol. 26, 1612–1625 (2025).   
20. He, Z. et al. Progression to rheumatoid arthritis in at-risk individuals is defined by systemic inflammation and by T and B cell dysregulation. Sci. Transl. Med. 17, eadt7214 (2025).   
21. Frasca, D., Diaz, A., Romero, M. & Blomberg, B. B. The generation of memory B cells is maintained, but the antibody response is not, in the elderly after repeated influenza immunizations. Vaccine 34, 2834–2840 (2016).   
22. Kumar, S. et al. Systemic dysregulation and molecular insights into poor influenza vaccine response in the aging population. Sci. Adv. 10, eadq7006 (2024).   
23. Nakaya, H. I. et al. Systems analysis of immunity to influenza vaccination across multiple years and in diverse populations reveals shared molecular signatures. Immunity 43, 1186–1198 (2015).   
24. Nellore, A. et al. A transcriptionally distinct subset of influenza-specific effector memory B cells predicts long-lived antibody responses to vaccination in humans. Immunity 56, 847–863.e8 (2023).   
25. Glass, D. R. et al. An integrated multi-omic single-cell atlas of human B cell identity. Immunity 53, 217–232.e5 (2020).   
26. Guthmiller, J. J. et al. Long-lasting B cell convergence to distinct broadly reactive epitopes following vaccination with chimeric influenza virus hemagglutinins. Immunity 58, 980–996.e7 (2025).

27. Krammer, F. The human antibody response to influenza A virus infection and vaccination. Nat. Rev. Immunol. 19, 383–397 (2019).   
28. Burton, A. R. et al. The memory B cell response to influenza vaccination is impaired in older persons. Cell Rep. 41, 111613 (2022).   
29. Olatunde, A. C., Hale, J. S. & Lamb, T. J. Cytokine-skewed Tfh cells: functional consequences for B cell help. Trends Immunol. 42, 536–550 (2021).   
30. Yasumizu, Y. et al. Single-cell transcriptome landscape of circulating CD4+ T cell populations in autoimmune diseases. Cell Genom 4, 100473 (2024).   
31. Avery, D. T., Bryant, V. L., Ma, C. S., de Waal Malefyt, R. & Tangye, S. G. IL-21-induced isotype switching to IgG and IgA by human naive B cells is differentially regulated by IL-4. J. Immunol. 181, 1767–1779 (2008).   
32. Thomson, Z. et al. Trimodal single-cell profiling reveals a novel pediatric CD8αα+ T cell subset and broad age-related molecular reprogramming across the T cell compartment. Nat. Immunol. 24, 1947–1959 (2023).   
33. Shen, X. et al. Nonlinear dynamics of multi-omics profiles during human aging. Nat. Aging 4, 1619–1634 (2024).   
34. Rodgers, J. L. et al. Cardiovascular risks associated with gender and aging. J. Cardiovasc. Dev. Dis. 6, 19 (2019).   
35. Poewe, W. et al. Parkinson disease. Nat. Rev. Dis. Primers 3, 17013 (2017).   
36. Ram, U. et al. Age-specific and sex-specific adult mortality risk in India in 2014: analysis of 0·27 million nationally surveyed deaths and demographic estimates from 597 districts. Lancet Glob. Health 3, e767–e775 (2015).   
37. Conrad, N. et al. Incidence, prevalence, and co-occurrence of autoimmune disorders over time and by age, sex, and socioeconomic status: a population-based cohort study of 22 million individuals in the UK. Lancet 401, 1878–1890 (2023).   
38. Mogilenko, D. A. et al. Comprehensive profiling of an aging immune system reveals clonal GZMK+ CD8+ T cells as conserved hallmark of inflammaging. Immunity 54, 99–115.e12 (2021).   
39. Elyahu, Y. et al. Aging promotes reorganization of the CD4 T cell landscape toward extreme regulatory and effector phenotypes. Sci. Adv. 5, eaaw8330 (2019).   
40. Picarda, G. & Benedict, C. A. Cytomegalovirus: shape-shifting the immune system. J. Immunol. 200, 3881–3889 (2018).   
41. Raglow, Z. & Kaul, D. R. A new antiviral option for cytomegalovirus prevention after kidney transplant. JAMA 330, 27–29 (2023).   
42. Wagoner, Z. W. et al. Systems immunology analysis of human immune organoids identifies host-specific correlates of protection to different influenza vaccines. Cell Stem Cell 32, 529–546.e6 (2025).   
43. Yang, R. et al. High ${ \sf T } _ { \sf H } 2$ cytokine levels and upper airway inflammation in human inherited T-bet deficiency. J. Exp. Med. 218, e20202726 (2021).   
44. Yang, R. et al. Human T-bet governs the generation of a distinct subset of CD11chighCD21low B cells. Sci Immunol 7, eabq3277 (2022).   
45. Uciechowski, P. et al. $\intercal _ { \mathsf { H } } \intercal$ and $\intercal _ { \mathsf { H } ^ { 2 } }$ cell polarization increases with aging and is modulated by zinc supplementation. Exp. Gerontol. 43, 493–498 (2008).   
46. Callender, L. A. et al. GATA3 induces mitochondrial biogenesis in primary human CD4+ T cells during DNA damage. Nat. Commun. 12, 3379 (2021).   
47. Al-Aghbar, M. A., Khan, T., Guarch, M. E., Palmer, D. C. & van Panhuys, N. Initial TCR signal strength imprints GATA3 and Tbet expression driving T-helper cell fate decisions. Preprint at bioRxiv https://doi.org/10.1101/2024.07.18.604067 (2024).   
48. Lyons, J. J. & Milner, J. D. Primary atopic disorders. J. Exp. Med. 215, 1009–1022 (2018).   
49. Erb, K. J. et al. Constitutive expression of interleukin (IL)-4 in vivo causes autoimmune-type disorders in mice. J. Exp. Med. 185, 329–339 (1997).

Publisher’s note Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional affiliations.

![](images/9626cf7de41945bc424febf39c83a62c3c8282d660fa6b3c3821a38efa2ef9ab.jpg)

Open Access This article is licensed under a Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International License, which permits any non-commercial use, sharing, distribution and reproduction in any medium or

format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if you modified the licensed material. You do not have permission under this licence to share adapted material derived from this article or parts of it. The images or other third party material in this article are included in the article’s Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http:// creativecommons.org/licenses/by-nc-nd/4.0/.

$\circledcirc$ The Author(s) 2025

# Methods

# The Sound Life study cohort

Healthy 25- to 35-year-old and 55- to 65-year-old adult donors were prospectively recruited from the greater Seattle, Washington, USA, area as part of the Sound Life Project, a protocol (IRB19-045) approved by the Institutional Review Board (IRB) of the Benaroya Research Institute. All adult participants provided informed consent before participation. Donors were excluded from enrolment if they had a history of chronic disease, autoimmune disease, severe allergy or chronic infection. All blood samples were collected, processed to PBMCs through a Ficoll-based approach and frozen within 4 h of blood draw. Plasma samples were processed, aliquoted and frozen within 4 h of blood draw. Basic demographics are provided in Supplementary Table 1. Extensive clinical data were collected on donors at each blood draw and is available for detailed exploration at https://apps.allenimmunology.org/ aifi/insights/dynamics-imm-health-age/vis/clinical/. Donors received the following inactivated, quadrivalent influenza vaccinations based on the corresponding flu season; FLUARIX Quadrivalent in 2019-2020 and 2021–2022 and Fluzone in 2020–2021.

# Follow-up cohort

Under a protocol approved by the Stanford University IRB, 234 paired PBMCs and serum samples were retrospectively selected from a cohort of healthy adults, ages 40 years and older, recruited from the greater Palo Alto, California, USA area2 . All participants provided informed consent before participation and these subsequent studies were approved by the Allen Institute IRB. Basic demographics for the selected follow-up cohort are provided in Supplementary Table 1.

# Olink Explore

The Olink Explore 1536 platform was used for the Sound Life cohort plasma samples to measure relative expression of 1,472 protein analytes. The Olink Explore 3072 platform was used to measure expression of 2,943 protein samples in serum samples of the follow-up cohort. Samples were randomized across plates to achieve a balanced distribution of age and sex. Bridging controls were used in each run for cross-batch normalization.

# scRNA-seq via 10x Genomics

scRNA-seq was performed on thawed PBMCs as previously described50. Chromium 3′ v.3 chemistry was used for scRNA-seq of the Sound Life cohort. In brief, thawed PBMCs were stained for oligonucleotide-tagged antibodies (HTO) and overloaded on Chip G wells (10x Genomics, 20000177) at 64,000 cells. cDNA amplification was done with HTO additive primer spiked in the master mix. HTO and GEX products were then separated using SPRI-Select (Beckman Coulter, B23319) bead-based cleanup before carrying forward into separate library indexing reactions. Chromium Fixed RNA profiling was used for scRNA-seq of the follow-up cohort with bridging controls included for cross-batch normalization downstream. In brief, up to two million cells per sample were processed (10x Genomics, 1000414) and probes were hybridized (10x Genomics, 1000476) per the manufacturer’s instructions. Samples were pooled and loaded onto two wells of Chip Q (10x Genomics, 2000518) for gel beadsin-emulsion generation, and subsequent library generation. Libraries were sequenced using a NovaSeq X 25B 300 cycle flow cell or NovaSeq S4 200 cycle flow cell, depending on total read requirements at either Clinical Research Sequencing Platform at the Broad Institute (https:// broadclinicallabs.org/) or Northwest Genomic Center at the University of Washington (https://nwgc.gs.washington.edu/). Samples were then computationally resolved and quality-checked using in-house pipelines.

# Human CMV serology

Viral serology testing for human CMV was performed at the University of Washington’s Clinical Virology Laboratory in the Department of

Laboratory Medicine (https://depts.washington.edu/uwviro/). Plasma or serum samples $( 2 0 0 \mu \mathrm { l } )$ were run through the FDA-approved LIAI-SON CMV IgG Assay to qualitatively detect CMV IgG class antibodies. Results were reported for each sample as ‘positive’ or ‘negative’ along with a CMV antibody screen index value ranging from ${ < } 0 . 2 0$ to ${ \bf \mathrm { > } } 1 0 . 0 0$ .

# Adaptive NK cell flow cytometry

Between 1 and 2 million PBMCs seeded in 96-well U-bottom plates were stained for viability, Fc blocked, and then stained with a surface marker antibody cocktail (Supplementary Table 4) using BD Brilliant Staining Buffer (BD Biosciences, 563794) for 30 min at $4 ^ { \circ } \mathbb { C }$ . The samples were then washed, fixed for 60 min at room temperature, Fc blocked and permeabilized for 10 min at room temperature. Cells were then incubated with an intranuclear antibody staining cocktail using the eBioscience Foxp3/Transcription Factor Staining Buffer Set (Thermofisher, 00-5523-00) for 60 min at $4 ^ { \circ } \mathrm { C }$ , washed, fixed, washed again, resuspended and acquired on a BD Symphony (5L) flow cytometer. Data were collected by using BD FACSChorus (v.2).

# HAI influenza-specific antibody serology

The Meso Scale Discovery (MSD) 96-well HAI 9-plex Assay measures neutralizing antibodies in human plasma that block the binding of labelled red blood cell vesicles to trimeric Influenza HA antigens, specific for the following lineages: A/Brisbane, A/Cambodia, A/Guangdong, A/HongKong, A/Kansas, A/Shanghai, A/Wisconsin, B/Phuket and B/Washington. In brief, MSD 96-Well 10-Spot multi-array plates coated with 9 trimeric flu HA antigens were blocked and then pretreated human plasma samples (to remove sialic acid residues) diluted 5,000-fold along with HA reference standards were added to the plate. Plates were shaken for 2 h at $1 5 ^ { \circ } \mathrm { C }$ to $2 5 ^ { \circ } \mathrm { C }$ , ECL SULFO-TAG labelled red blood cell vesicles were added, shaken again for 2 h, washed, MSD GOLD Read Buffer B was added, and then plates were read on an MSD SECTOR S600 ECL plate reader. Test samples were reported as per cent inhibition, relative to a no-plasma diluent only control. Positive samples show high per cent inhibition whereas negative or low samples show low per cent inhibition.

# B cell flow cytometry

PBMCs were rapidly thawed, seeded at 2 million cells per well in a 96-well plate, and incubated with Human TruStain FcX and Purified mouse IgG (BioRad, PMP01X) for 10 min at room temperature. Cells were incubated with Fixable Viability Stain 510 (BD Biosciences, 564406) for 30 min at $4 ^ { \circ } \mathrm { C }$ , washed, and stained with an antibody cocktail for 30 min at room temperature (Supplementary Table 4). After another wash, the cells were resuspended and acquired on an Aurora 5 L flow cytometer (Cytek Biosciences). Data are collected by using Cytek SpectroFlo software (v.2.0.2).

# Total influenza-specific antibody serology

The MSD Prototype Influenza 7-plex Serology Assay protocol measures IgG antibodies in human plasma specific for Influenza vaccine HA antigens: A/Brisbane, A/Hong Kong, A/Michigan, A/Victoria, B/Colorado, B/Phuket and B/Washington. In brief, MSD 96-Well 10-Spot multi-array plates coated with seven flu HA antigens were blocked, human plasma samples were diluted 10,000-fold, and added along with HA reference standards and controls to the plate. Plates were shaken for 2 h at $1 5 ^ { \circ } \mathrm { C }$ to $2 5 ^ { \circ } \mathrm { C }$ , washed, anti-human IgG antibodies labelled with electrochemiluminescent (ECL) SULFO-TAG added, shaken again for 1 h, washed, MSD GOLD Read Buffer B added, and read on an MSD SECTOR S600 ECL plate reader. Test samples were quantified in absorbance units per ml (AU ml−1), referenced against specific HA reference standards.

# MSD influenza 7-plex IgG subtype serology assay

This assay protocol is for measuring IgG1, IgG2, IgG3 and IgG4 subtype antibodies in human plasma specific for Influenza vaccine HA antigens:

# Article

A/Brisbane, A/Hong Kong, A/Michigan, A/Victoria, B/Colorado, B/Phuket and B/Washington. In brief, MSD 96-Well 10-Spot multi-array plates coated with 7 flu HA antigens were blocked, then human plasma samples diluted 10,000-fold, HA reference standards, and controls were added to the plate. Plates were shaken for 2 h at $1 5 ^ { \circ } \mathrm { C }$ to $2 5 ^ { \circ } \mathrm { C }$ , washed, then unconjugated mouse anti-human IgG1, IgG2, IgG3, or IgG4 monoclonal antibodies (Southern Biotech) added, shaken again for 1 h, washed, goat anti-mouse IgG labelled with ECL SULFO-TAG added, shaken again for 1 h, washed, MSD GOLD Read Buffer B added, and read on an MSD SECTOR S600 ECL plate reader. Test samples were quantified in AU $\mathrm { \ m l ^ { - 1 } }$ , referenced against specific HA reference standards.

# Cytokine production by T cells

Cell supernatants from stimulated and unstimulated cells were analysed for cytokine production using the MSD platform. Seven cytokines (IL-1B, IL-4, IL-6, IL-8, IL-10, TNF and IFNy) were measured using a chemiluminescence-based assay from MSD (N05049A-1) according to manufacturer’s instructions. Serial fourfold dilutions of supernatants, 1:8 and 1:32 for 4 h and 24 h samples, respectively, were prepared in Diluent 2 for conformity with the limits of detection. Analyses were done using the Discovery Workbench 4.0 software and R studio v.4.4.2.

# $\mathbf { T _ { H } }$ cytokine and CD40 ligand flow cytometry

Cryopreserved PBMCs were rapidly thawed, and T cells were enriched using EasySep Human T Cell Isolation Kit (17951; Stemcell Technologies) and plated at 500,000 cells in medium alone or 250,000 cells with Dynabead Human T-Activator CD3/CD28 Beads (11131D; Thermo Fisher) for 4 h or 24 h. Golgi plug was added 4 h prior to collection. Cells were then stained with a surface marker panel, fixed, washed, permeabilized and then stained with intracellular antibodies. Samples were collected on a Cytek 5L Aurora and analysis was performed using FlowJo v.10.10 software.

# AIFI Immune Health Atlas

To build our scRNA-seq PBMCs dataset for the AIFI Immune Health Atlas, we utilized data and analysis environments within the Human Immune System Explorer (HISE) system (https://allenimmunology. org/) to trace data processing, analytical code and analysis environments from the original, raw FASTQ data to our final, assembled reference atlas51. A graph representation of the analysis trace for this project is available at https://apps.allenimmunology.org/aifi/resources/ imm-health-atlas/reproducibility/. Additional details are available in our analysis notebooks on Github at https://github.com/aifimmunology/aifi-healthy-pbmc-reference and at our website at https://apps. allenimmunology.org/aifi/resources/imm-health-atlas/.

# Data selection from HISE storage

To assemble the input data for our reference dataset, we selected samples from all donors in our longitudinal cohort (Sound Life cohort; young adult, age 25–35 years and older adult, age 55–65 years) and 16 samples from a previously described healthy paediatric cohort collected at the University of Pennsylvania (age 11–13 years)32. In total, 108 samples were selected for use in our reference (paediatric, $n = 1 6$ ; young adult, $n = 4 7$ ; older adult, $n = 4 5$ ), consisting of 2,093,078 cells before additional quality control (QC) filtering.

# Pipeline processing

After sequencing, gene expression and Hash Tag oligonucleotide libraries from pooled samples in our pipeline batches were demultiplexed and assembled as individual files for each biological sample as previously described52.

# Cell labelling

To guide cell-type identification, we labelled cells from each sample using CellTypist (v.1.6.1)53, using the following reference models:

Immune_All_High (32 cell types), Immune_All_Low (98 cell types), and Healthy_COVID19_PBMC (51 cell types) by following the approach described in the CellTypist reference documentation at https://celltypist.org. We also labelled our cells using Seurat $( \mathsf { v } . 5 . 0 . 1 ) ^ { 5 4 }$ (https:// zenodo.org/doi/10.5281/zenodo.7779016), first transforming to reference dataset using SCTransform followed by FindTransferAnchors and MapQuery to assign cell types.

# Doublet detection and QC filtering

After assembly of all cells across 108 samples, we removed possible doublets (based on scrublet and high gene detection, $> 5 , 0 0 0$ genes), low-quality cells (based on low gene detection, $\scriptstyle < 2 0 0$ genes), and dying or dead cells (based on mitochondrial unique molecular identifier (UMI) content, ${ > } 1 0 \%$ ). Doublet detection was done using the scrublet package (v.0.2.3)55. Mitochondrial content was assessed using the scanpy function calculate_qc_metrics (https://scanpy-tutorials.readthedocs.io/en/ latest/pbmc3k.html). In total, 140,950 cells were removed $( 6 . 7 3 \% )$ , and 1,952,128 cells passed QC filtering $( 9 3 . 2 7 \% )$ ).

# Clustering and cell subsetting

After QC filtering, all remaining cells were clustered using a Scanpy workflow56 to normalize, log transform, perform principal components analysis (PCA), integrate age groups with Harmony57, perform Leiden clustering58, and generate two-dimensional UMAP projections. Clusters were assigned to major cell classes on the basis of marker gene detection, using the scanpy function scanpy.tl.rank_genes_groups. For each cluster, the fraction of cells with detected gene expression for each marker was computed, and clusters meeting a set of cell class-specific criteria were selected for downstream annotation by our domain experts. Clusters from specific cell classes were selected from the full dataset for iterative clustering analysis where necessary to identify cell subpopulations with additional resolution.

# Expert annotation of cell types

Following high-level and iterative clustering, teams of domain experts within the Allen Institute for Immunology examined marker gene expression for clustered datasets and assigned cell-type identities to each cluster, also removing low-quality/doublet clusters, nine low-resolution cell classes (AIFI_L1), 29 mid-level cell classes (AIFI_L2), and 71 high-resolution cell classes (AIFI_L3) were identified, and each cell was labelled accordingly.

# Training cell-type labelling models

In order to utilize our cell-type atlas to label other PBMCs datasets, we used CellTypist $( \mathsf { v } . 1 . 6 . 2 ) ^ { 5 3 }$ to generate cell-type labelling models. We used a slightly modified CellTypist v.1.6.2 (allowing multinomial method: LogisticRegression(), alongside One-vs-Rest (OvR)), available at, labels. We utilized OvR regression for AIFI_L1 and AIFI_L2 labels, and Multinomial regression for AIFI_L3.

# Sound Life scRNA-seq dataset assembly

To build our longitudinally sampled PBMC scRNA-seq dataset, we utilized data and analysis environments within the HISE system to trace data processing, analytical code, and analysis environments from raw FASTQ data to a labelled, high-quality final dataset51. A graph representation of the analysis trace for this project is available at https:// apps.allenimmunology.org/aifi/insights/dynamics-imm-health-age/ reproducibility/. Additional details are available in our analysis notebooks on Github https://github.com/aifimmunology/sound-lifescrna-analysis/ and at our website https://apps.allenimmunology.org/ aifi/insights/dynamics-imm-health-age/.

# Data selection

Input data were assembled as described above for the PBMC Atlas dataset. In total, 868 samples were selected for use in our dataset

(young adult, $n = 4 9$ donors; $n = 4 1 8$ samples; older adult, $n = 4 7$ donors, $n = 4 5 0$ samples), consisting of 15,781,886 cells before additional QC filtering.

# Pipeline processing

After sequencing, pipeline processing was done as described above for the PBMC Atlas dataset.

# Labelling and doublet detection

To add cell-type labels, we utilized CellTypist (v.1.6.1) and the Cell-Typist models we generated using our Immune Health Atlas dataset at three levels of cell-type resolution (AIFI_L1; AIFI_L2, and AIFI_L3) per the reference document (https://celltypist.org).

# QC filtering

After assembly of all cells across our samples, we filtered our data against the same set of QC criteria as described above for the PBMC Atlas. In total, 951,864 cells were removed $( 6 . 0 3 \% )$ ) and 14,830,022 cells passed QC filtering $( 9 3 . 9 7 \% )$ ).

# Clustering, subsetting and doublet removal

All remaining cells were clustered within AIFI_L2 labels using the scanpy workflow described above for the PBMC Atlas. Clusters were filtered to remove doublets if multiple different cell-type marker genes were expressed, or if the cluster had low gene detection (low quality). Of note, due to their generally lower gene detection, this threshold was not applied to Erythrocyte or Platelet populations. In total, 800,059 cells $( 5 . 3 9 \% )$ were removed. 14,029,963 cells $( 9 4 . 6 1 \% )$ were retained for final cleanup based on high-resolution AIFI_L3 labels.

# Refinement of cell-type labels

We worked with the high-resolution AIFI_L3 labelling results. For each cell type, we performed the scanpy data processing procedure described above to enable a final review of cell-type labels, and removed any doublet clusters. 234,117 cells were removed, and 13,795,846 were retained for the final reference dataset and downstream analyses.

# Follow-up cohort scRNA-seq reference

Using our Atlas dataset, all cells in the follow-up cohort were automatically annotated with custom label transfer models built using the CellTypist framework. First, the genes in the reference dataset were subsampled to match the 18,000 genes in the 10x FLEX scRNA-seq assay. Then, three models were built for label transferring—one for each cell labelling level. Finally, the follow-up cohort data were labelled. Dataset cleanup, quality checking, clustering, and visualization were carried out using Scanpy. Doublets were detected and removed using Scrublet, and minimal inter-batch effects were adjusted in the PCA space for visualization purposes using Harmony. After QC filtering, labelling and data cleanup, 3,627,005 cells were retained in the final follow-up reference dataset and used for downstream analyses.

# Olink analysis

Olink data normalization was first done using an internal extension control (IgG antibodies conjugated with a matching oligonucleotide pair). Next, they were normalized to the inter-plate pooled serum or plasma controls and finally, they were intensity normalized across all cohort samples. They are reported as $\log _ { 2 } ( \mathsf { N P X } )$ values. Using lme4 package in $\mathsf { R } ^ { 5 9 }$ , the design formula: NPX(bridged) ~ age group ${ \bf \Pi } + { \bf C } { \bf M } { \bf V } + { \bf s } { \bf e } { \bf x }$ , was applied, with comparisons on the age group factor. Proteins with an adjusted P value below 0.05 were considered differentially expressed.

# Milo differential abundance testing

We used milopy with default settings to perform abundance testing. For the scRNA reference, we conducted age (child versus older) and

CMV status (negative versus positive) comparisons. For the flu vaccination comparison (day 0 versus day 7), we only used population from memory B cells populations and plasma cells.

# Cell frequency comparison

To address the constant sum issue in compositional data, we applied a CLR transformation to frequency data from 71 level 3 cell types for each scRNA-seq sample. Of note, for switched versus non-switched CD27− effector B cells, the CLR was based on total memory B cells (level 3). In flow cytometry comparisons, the CLR was based on total T cells $\begin{array} { r l } { \big ( \mathsf { T } _ { \mathtt { F H } } \mathtt { d a t a } \big ) } & { { } } \end{array}$ or 9 B cell types plus 1 non-B cell type (B cell data). For B cell isotype analysis, CLR was performed per cell type across isotypes. Paired data were analysed with the signed-rank Wilcoxon test; unpaired data with the rank-sum Wilcoxon test. For CMV-specific permutation analysis, we performed 100,000 label permutations of CLR-transformed frequencies. Median differences by cell type and CMV group formed a null distribution. Two-sided P values were computed by comparing observed versus permuted absolute differences, with $a + 1$ correction to avoid zero P values.

# DEG analysis

Differential gene expression analysis was performed using the DESeq2 $( \mathbf { v . 1 . 4 2 . 0 } ) ^ { 6 0 }$ package in R (v.4.3.2). For all comparisons, genes were filtered on the basis of a minimum of $10 \%$ non-zero counts in each comparison, to reduce noise, inconsistently expressed genes and technical artefacts in the DEG analysis, while balancing potential trade-offs between sensitivity and specificity61–63. Aggregated counts from single cells were used for the comparisons. The following design formulas and contrasts were used for the analyses:

1. Baseline comparing flu year 1 day 0 samples. Design: aggregated counts ~ age group ${ \bf \Pi } + { \bf C } { \bf M } { \bf V } + { \bf s } { \bf e } { \bf x }$ . Contrast: each factor.   
2. Flu vaccine versus no-vaccine of year 1 and year 2. Design: aggregated counts ~ visit $^ +$ age group + CMV + sex + subject. Contrast: visit factor (day 0 versus day 7).   
3. Flu response comparison between two age groups (aligned day 7 samples from 2020–2021 and 2021–2022 flu seasons). Design: aggregated counts ~ flu year $^ +$ age group + CMV + sex. Contrast: age group factor (young versus older).   
4. CMV comparison. Design: aggregated counts ~ age group $^ +$ CMV + sex. Contrast: CMV factor (positive versus negative).

Genes were considered differentially expressed if their adjusted P value was below 0.05 and their absolute fold change was greater than 0.1.

# IMM-AGE score calculation

To calculate the IMM-AGE score, we first extracted the frequencies of cell types that significantly differed $( P _ { \mathrm { a d j } } < 0 . 0 5 )$ between the young and older groups by comparing scRNA-seq data from year 1, day 0 samples. We then applied dimensionality reduction using DiffusionMap function from the destiny package on the scaled frequency matrix and selected the second diffusion component as our IMM-AGE score.

# Flow cytometry data analysis and visualization

T cell, NK and B cell flow cytometry data analysis consisted of traditional hierarchical gating in FlowJo v.10.10 Software. Gating strategies are provided in Supplementary Figs. 1–4. For deeper B cell and $\mathsf { C D 3 ^ { + } }$ T cell analysis, flow data were transformed (inverse hyperbolic sine with a cofactor of 220) and scaled (99.9th percentile of expression of all cells) in R. Total live B cells were over-clustered into 100 clusters using FlowSOM with all informative surface molecules as input. Clusters were then hierarchically clustered on the basis of expression of B cell surface molecules and isotype and manually assigned to cell subsets, as described previously25. UMAPs of B cell subsets were plotted using all informative markers and excluding isotype.

# Enrichment analysis

Two types of enrichment analysis were conducted. For Gene Set Enrichment Analysis (GSEA), genes were ranked by $- \mathrm { l o g } _ { 1 0 } ( P \mathrm { v a l u e } ) \times$ sign( $\log _ { 2 }$ (fold change)) from DESeq2 results, and enrichment was run using the fgsea R package (v.1.28.0). Pathways with adjusted $P$ values $< 0 . 0 5$ were retained. For sample level enrichment analysis (SLEA), genes above a $10 \%$ expression threshold served as the background. Pathway scores were calculated using the leading-edge genes from the fgsea results. At the pseudobulk level, we calculated the mean gene expression with random genes from the background set for each sample, performing 1,000 iterations. The pathway score was defined as the z-score of this difference.

# Response score and durability score definition

The HAI data were normalized by the minimum value per batch and assay, added 0.00001 to ensure positive and non-zero values, and fitted with a linear model to estimate response/durability scores for each strain by each flu year separately. Residuals from the models were taken as individual response scores. Response score model: Δ(day 7 – day 0) HAI inhibition ~ day 0 inhibition $+ \mathsf { s e x } + \mathsf { C M V }$ . Durability score model: Δ(day 90 – day 7) HAI inhibition ~ day 7 inhibition ${ \bf \Pi } + { \bf s e x } + { \bf C } { \bf M } { \bf V } .$ .

# NMF projection for $\mathbf { T _ { H } }$ state score determination

We used the NMF projection tool (https://github.com/yyoshiaki/ NMFprojection/tree/main) with its precomputed NMF matrix (https:// github.com/yyoshiaki/NMFprojection/blob/main/data/NMF.W.CD4T. csv.gz) to compute the NMF scores on Python (v.3.10.13), using the recommended workflow for subsetted CD4 T cells in each sample. Obtained NMF scores were normalized across each cell type at the sample level. For the top genes defining each NMF factor, we extracted the weight of each gene from the precomputed NMF matrix. Genes with higher weights were considered to be more contributive to each factor. We choose the top 20 genes for $\mathrm { T _ { F H } N M F }$ factor with highest weight.

# Cell–cell interaction prediction analysis

We conducted cell–cell interaction analysis by using CellphoneDB (v.5; https://github.com/ventolab/CellphoneDB) with method: statistical inference of interaction specificity on default setting. For each sample, we calculated interactions for CD4 $\mathsf { T } _ { \mathsf { C M } }$ cells and core memory B cells. We retained the interactions with an adjusted P value below 0.05. For group comparisons, interactions with ${ \tt s 1 5 }$ counts in either age group were excluded.

# TEA-seq analysis

TEA-seq datasets were directly downloaded from GEO (GSE214546). We performed label transfer, doublet detection and QC on the basis of the RNA module. Label transfer was conducted using Celltypist, on the basis of the models generated from our atlas reference. We filtered the cells if predicted labels were not T cells. Doublet detection was done using the scanpy.external.pp.scrublet function on the RNA module only. Predicted doublets were filtered out before any downstream processes. QC was performed by ensuring that pct_counts_mito was below $1 5 \%$ and n_genes_by_counts was either below 2,500 or above 200. Cells from the RNA module were matched to those from the ATAC module using original barcodes and well IDs. Any mismatched cells containing only RNA or only ATAC modules were excluded. We performed scATAC-seq analysis on ArchR (v.1.0.2)64. The following steps were executed using the default ArchR workflow: LSI dimensionality reduction, group coverage, identification of reproducible peaks (MACS3)65, peak matrix construction, motif annotation (cisbp database), background peak construction, deviation matrix and weight imputation (MAGIC)66. The $z$ -scored ChromVar motif matrix was extracted with imputed weights. The motif scores at the sample level were calculated on the basis of the mean score for each cell type within each sample.

# Trajectory analysis

We performed trajectory analysis with Slingshot67. First, we computed UMAP embeddings and Leiden clusters on the basis of the RNA module. Then, using Slingshot settings (approx_point $\scriptstyle = 2 0 0$ and extend ${ \bf \chi } = \mathbf { \chi } _ { \mathsf { n } } ^ { \prime }$ ), we inferred pseudotime and extracted trajectories. To compare motifs between the two age groups along a unified pseudotime axis, we applied loess smoothing to each group’s data, extracted and aligned their curves, and calculated the difference between the smoothed curves. Finally, we generated a plot with shaded regions representing positive and negative differences, highlighting where one group’s motif expression exceeds the other’s.

# Statistical tests

Unless otherwise specified, all Wilcoxon tests were conducted as two-sided test by default and all reported correlations are based on Spearman correlation.

Data visualization. The following tools are provided to facilitate data exploration and discovery.

Human Immune Health Atlas (https://apps.allenimmunology.org/ aifi/resources/imm-health-atlas/): (1) AIFI Immune Health Atlas UMAP Explorer. Explore cell subsets and gene expression in a UMAP viewer to display an overview of the entire dataset (https://apps.allenimmunology.org/aifi/resources/imm-health-atlas/vis/umap). (2) AIFI Immune Health Atlas Gene Expression Reference. A quick reference for gene expression across cell types and age groups (https://apps. allenimmunology.org/aifi/resources/imm-health-atlas/vis/reference/). (3) AIFI Immune Health Atlas Clinical Data Explorer. Flexible visualization of clinical metadata and lab results collected from our Atlas donors (https://apps.allenimmunology.org/aifi/resources/imm-health-atlas/ vis/clinical/).

Dynamics of Human Immune Health and Age Resource: (https:// apps.allenimmunology.org/aifi/insights/dynamics-imm-health-age/): (1) Sound Life Longitudinal Dynamics Explorer. (1) Explore gene expression and cell-type frequency across the longitudinally sampled blood draws within each healthy subject of our longitudinal cohort (https:// apps.allenimmunology.org/aifi/insights/dynamics-imm-health-age/ vis/dynamics/). (2) Sound Life Differential Gene Explorer. Browse results of pairwise DEG tests for age, sex, CMV and influenza vaccination between our cohort samples (https://apps.allenimmunology. org/aifi/insights/dynamics-imm-health-age/vis/deg/). (3) Sound Life Clinical Data Explorer. Flexible visualization of clinical metadata and lab results collected from our cohort’s donors (https://apps.allenimmunology.org/aifi/insights/dynamics-imm-health-age/vis/clinical/). (4) Sound Life Major Immune Cell Subsets UMAP Explorer. Explore CD4 T cell, CD8 T cell, B cell, NK cell, myeloid cell and other subsets and their gene expression separately for each major immune cell compartment at higher resolution in the entire Sound Life scRNA-seq data (https:// apps.allenimmunology.org/aifi/insights/dynamics-imm-health-age/ vis/umap/).

# Reporting summary

Further information on research design is available in the Nature Portfolio Reporting Summary linked to this article.

# Data availability

Processed single-cell RNA-seq data have been deposited in the GEO database (Sound Life cohort: GSE271896; and Follow-up cohort: GSE275067). Raw single-cell RNA-seq fastq files have been deposited in dbGaP (phs003841.v1.p1). All processed data, data objects, and clinical metadata derived from de-identified human donors is available at the Human Immune System Explorer (HISE) website (https://doi.org/10.57785/e9e1-wh09 for AIFI Immune cell Atlas;

https://doi.org/10.57785/bn17-3h16 for Dynamics of Immune Health and Age). This paper also analyses existing, publicly available datasets (TEA-seq dataset: GEO (GSE214546), dbGaP (phs003400.v1); ageing influenza memory B cell dataset: GEO (GSE167823); Terekhova’s ageing dataset: synapse (syn49637038); pre-RA dataset (https:// apps.allenimmunology.org/aifi/insights/ra-progression/downloads/ scrna/, dbGaP, (phs003944.v1.p1, https://doi.org/10.57785/c0pq-s567); Onek1K dataset: https://cellxgene.cziscience.com/collections/ dde06e0f-ab3b-46be-96a2-a8082383c4a1; tissue ageing dataset: https://cellxgene.cziscience.com/collections/cc431242-35ea-41e1-a100- 41e0dec2665b)). Source data are provided with this paper.

# Code availability

All original code has been deposited at GitHub and Zenodo: https:// github.com/aifimmunology/aifi-healthy-pbmc-reference/ (https:// zenodo.org/records/13352146 (ref. 68)) for generation of the Immune Health Atlas, https://github.com/aifimmunology/sound-life-scrnaanalysis/ (https://zenodo.org/records/13352142 (ref. 69)) for labelling and assembly of the Sound Life Cohort data, and https://github.com/ aifimmunology/IHA-Figure (https://zenodo.org/records/17114439 (ref. 70)) for downstream analysis and figure generation. Any additional information required to reanalyse the data reported in this paper is available from the lead contact upon request.

50. Genge, P. C. et al. Optimized workflow for human PBMC multiomic immunosurveillance studies. STAR Protoc. 2, 100900 (2021).   
51. Meijer, P. et al. Provide proactive reproducible analysis transparency with every publication. R. Soc. Open Sci. 12, 241936 (2025).   
52. Swanson, E., Reading, J., Graybuck, L. T. & Skene, P. J. BarWare: efficient software tools for barcoded single-cell genomics. BMC Bioinformatics 23, 106 (2022).   
53. Domínguez Conde, C. et al. Cross-tissue immune cell analysis reveals tissue-specific features in humans. Science 376, eabl5197 (2022).   
54. Hao, Y. et al. Integrated analysis of multimodal single-cell data. Cell 184, 3573–3587.e29 (2021).   
55. Wolock, S. L., Lopez, R. & Klein, A. M. Scrublet: computational identification of cell doublets in single-cell transcriptomic data. Cell Syst. 8, 281–291.e9 (2019).   
56. Wolf, F. A., Angerer, P. & Theis, F. J. SCANPY: large-scale single-cell gene expression data analysis. Genome Biol. 19, 15 (2018).   
57. Korsunsky, I. et al. Fast, sensitive and accurate integration of single-cell data with Harmony. Nat. Methods 16, 1289–1296 (2019).   
58. Traag, V. A., Waltman, L. & van Eck, N. J. From Louvain to Leiden: guaranteeing wellconnected communities. Sci. Rep. 9, 5233 (2019).   
59. Bates, D., Mächler, M., Bolker, B. & Walker, S. Fitting linear mixed-effects models using lme4. J. Stat. Softw. 67, 1–48 (2015).   
60. Love, M. I., Huber, W. & Anders, S. Moderated estimation of fold change and dispersion for RNA-seq data with DESeq2. Genome Biol. 15, 550 (2014).   
61. Heumos, L. et al. Best practices for single-cell analysis across modalities. Nat. Rev. Genet. 24, 550–572 (2023).   
62. Ravichandran, S. et al. Distinct baseline immune characteristics associated with responses to conjugated and unconjugated pneumococcal polysaccharide vaccines in older adults. Nat. Immunol. 25, 316–329 (2024).

63. Zhu, M. et al. Single-cell transcriptomics reveal how root tissues adapt to soil stress. Nature 642, 721–729 (2025).   
64. Granja, J. M. et al. ArchR is a scalable software package for integrative single-cell chromatin accessibility analysis. Nat. Genet. 53, 403–411 (2021).   
65. Zhang, Y. et al. Model-based analysis of ChIP-Seq (MACS). Genome Biol. 9, R137 (2008).   
66. van Dijk, D. et al. Recovering gene interactions from single-cell data using data diffusion. Cell 174, 716–729.e27 (2018).   
67. Street, K. et al. Slingshot: cell lineage and pseudotime inference for single-cell transcriptomics. BMC Genomics 19, 477 (2018).   
68. Graybuck, L. & Gong, Q. aifimmunology/aifi-healthy-pbmc-reference: Zenodo release v1.0.0 (v1.0.0). Zenodo https://doi.org/10.5281/zenodo.13352146 (2024).   
69. Graybuck, L., Gong, Q., Singh, M. & Sharma, M. aifimmunology/sound-life-scrna-analysis: Zenodo release v1.0.0 (v1.0.0). Zenodo https://doi.org/10.5281/zenodo.13352142 (2024).   
70. QG-aifi. aifimmunology/IHA-Figure: v1.6.0 (v1.6.0). Zenodo https://doi.org/10.5281/zenodo. 17114439 (2025).

Acknowledgements We thank the study participants and the clinical research team at Benaroya Research Institute and Stanford University, including H. Maecker and E. Krishnan, for their effort and dedication to cohort collection. We thank the Allen Institute founder, P. G. Allen, for his vision, encouragement and support. We thank H. Gustafson (https://earlyfutures. com/) for her collaboration on the Human Immune Health Atlas colour palette; all members of the Allen Institute for Immunology, in particular the facilities and operations teams who helped maintain the productive research environment; and the Human Immune System Explorer (HISE) software development team for their constant support. Research reported in this publication was supported by the Allen Institute, Benaroya Research Institute and by National Institute on Aging award K01AG068373 (C.E.G.). The content is solely the responsibility of the authors and does not necessarily represent the official views of the National Institutes of Health. Overview figures were created with BioRender.com.

Author contributions Conceptualization: C.E.G., J.H.B., P.J.S., X.L., T.R.T., T.F.B., C.S., J.J.G., E.M.C. and A.K.S. Methodology: C.E.G., J.H.B., P.J.S., X.L., T.R.T., T.F.B., C.S., J.J.G., A.K.S., J.R., A.T.H., P.J.W., E.D.L., E.M.D., K.E.H., L.Y.O., S.R.Z., L.T.G., M. Singh, A.C., E.L.K., M.C.G., M. Sharma and Q.G. Investigation: C.E.G., J.H.B., C.S., A.K.S., M. Smithmyer, U.K., J.G., E.K.K., J.B.J., K.J.L., R.R.M., C.G.P., M.D.A.W., C.L., E.S., B.M., T.J.S., V.P., V.H., C.R.R., K.A., T.T.-A., G.S., J.R., N.M.M., A.T.H., P.J.W., E.D.L., E.M.D., K.E.H., P.C.G., L.Y.O., T.P., S.R.Z., Z.J.T., L.T.G., M. Singh, A.C., E.L.K., M.C.G., M. Sharma and Q.G. Visualization: C.E.G., N.M.M., E.M.D., K.E.H., C.M.L., Z.J.T., L.T.G., M. Singh, A.C., E.L.K., M.C.G., M. Sharma and Q.G. Project administration: C.E.G., J.H.B., P.J.S., C.S., L.A.B. and M.S.K. Supervision: C.E.G., J.H.B., P.J.S., X.L., T.R.T., A.W.G., T.F.B., C.S., M. Sigvardsson, E.M.C., P.M., S.E.H., L.A.V., E.J.W. and J.R. Writing, original draft: C.E.G., J.H.B., C.S., M. Sigvardsson, J.G., J.R., E.M.D., K.E.H., L.T.G., E.L.K., M.C.G., M. Sharma and Q.G. Writing, review and editing: C.E.G., J.H.B., P.J.S., A.W.G., M. Sigvardsson, M.C.G., M. Sharma and Q.G. Funding acquisition: C.E.G., P.J.S., T.R.T., A.W.G. and T.F.B.

Competing interests A.W.G. serves on the scientific advisory boards of ArsenalBio and Foundery Innovations and is a cofounder of TCura. E.S. is currently at University of Washington. C.R.R. is currently at University of Minnesota. M.D.A.W. is currently at Western University. The other authors declare no competing interests.

# Additional information

Supplementary information The online version contains supplementary material available at https://doi.org/10.1038/s41586-025-09686-5.

Correspondence and requests for materials should be addressed to Peter J. Skene or Claire E. Gustafson.

Peer review information Nature thanks Helder Nakaya, Nan-ping Weng and the other, anonymous, reviewer(s) for their contribution to the peer review of this work. Peer review reports are available.

Reprints and permissions information is available at http://www.nature.com/reprints.

![](images/0d9d85fa49cbf11e318deab00eef7e7508bc38848f37136a87252501ba543a96.jpg)

![](images/28fc5dc406faa9aded6cba8b0ece9d9fd9d16a84e35040ae6ff3014e0543fea9.jpg)

![](images/a743c2a6c72afd654f479346505ad9f382b4f181065f8a3772442aa81b8a1ee1.jpg)

![](images/277b62fc3e9cc45bd41d89d9679d6be175db41f85febc09d3cf42b732963e790.jpg)  
Extended Data Fig. 1 | Longitudinal analysis of age-related circulating proteome and transcriptome. a. Normalized protein expression (NPX) of inflammatory markers TNF, IL-6, IL-1b and IL-11 over time in young (teal) and older (bronze) adult plasma. Linear regression line shown with $9 5 \%$ confidence interval in gray. Spearman’s rank correlation coefficients and corresponding two-sided p-values are reported. The distribution by age group is shown on the right of each graph. b. Volcano plot of the age-related expression differences in   
circulating plasma proteome at baseline (Flu Vax Year 2 Day 0). Adjusted p-values were obtained from a linear model with multiple-testing correction, using two-sided tests. c. Spearman correlation between age-related protein expression difference at ‘Flu Vax year 1 day 0 and ‘Flu Vax year 2 day 0’. d. Spearman correlation between the number of age-related DEGs in each immune cell subsets in ‘Flu Vax year 1 day 0 and ‘Flu Vax year 2 day 0’.

![](images/71787a30d322ece60ba1cd2c0640891cfec7b754fedb822be04e5384c53a0d73.jpg)  
a

![](images/9de220fd2d2e4a6e862a96415123674389a2b3cc7bea9409d3665a8dadd1dc7a.jpg)

![](images/ed9eeb7d40b1e54c4d0508408d4aa77c98e7a032cc083e91603ecc059009d453.jpg)  
C

![](images/803232eff6c570b0ebf40748e65c3281c512ebe13fc706069a7226753d27e693.jpg)  
d   
Extended Data Fig. 2 | Generation of a high-resolution scRNA-seq atlas of peripheral immune cells from healthy children and adults. a. Overview of the Human Immune Health Atlas cohort (age range: 11–65 yrs; $\scriptstyle \mathsf { n } = 1 0 8 ^ { \prime }$ ) and final reference dataset. Created in BioRender. Chander, A. (2025) https://BioRender. com/9uwnzhl. b. UMAP of immune cell subsets within the 1.8 M PBMC Human Immune Health Atlas, highlighting major immune cell populations. c. $\mathbf { L o g } _ { 2 }$ fold change of clinical metadata features of age and CMV infection status compared   
using Milo differential abundance testing. Bronze is higher in older adults and teal is higher in young adults. Red is higher in CMV+ people and blue is higher in CMV− people. d. Marker gene expression and cell counts of the 71 immune cell subsets in level 3 of the Atlas. More details about our Human Immune Health Atlas can be found at https://apps.allenimmunology.org/aifi/resources/immhealth-atlas/.

a

$$
\mathrm {R N A} \quad \text {A g e} \quad \mathrm {M e t r i c} _ {i} = \sum_ {j = 1} ^ {n} \frac {E _ {i j} - \mu_ {j}}{\sigma_ {j}}
$$

$$
(\mathrm {U p} \quad \mathrm {o r} \quad \mathrm {D o w n})
$$

Where:

·RNA Age Metrici is the composite score for sample i.   
$\mathsf { E } _ { \mathrm { i j } }$ is the mean pseudo-bulked expression for gene jin sample i   
·n is the total number of genes in the set,with $\mathsf { n } \geq 2 0$   
·μj is the mean expression of gene j across all samples.   
·g is the standard deviation of expression of gene j across all samples.   
·The RNA Age Metric is calculated from genes that are diferently regulated in older adults comparing with young adults.The 'Up' metric is based on up-regulated genes,and the 'Down' metric is based on down-regulated genes.

![](images/a2a7327fffdf9272b38c25d9adad081b1ab60a09be9ccaefadf859494a776ced.jpg)  
  
C

![](images/6065360d6f3106af2ea9e292c15af20e0be9fcc7e7b8d1f66a6755bde39fb880.jpg)

![](images/b269722d09bfa4d58e5d4bde5dadc35a41da32d2e1cd9b7f52bd5ff74a6499fc.jpg)  
d   
Extended Data Fig. 3 | Maintained, age-related transcriptional signatures in healthy immune cell subsets. a. Equation for calculating the composite RNA Age Metric in each immune cell subset with more than 20 DEGs between young and older adults on baseline comparison. b. The RNA Age Metric for upregulated (left) and downregulated (right) genes in 8 subsets comparing young $( \mathsf { n } = 4 7 )$ ) and older adults $\left( \mathsf { n } = 4 5 \right)$ at ‘Flu Vax Year 1 Day 0’. Each dot is from a single donor. P-values were calculated using two-sided Wilcoxon rank-sum test.   
Box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points. c. The RNA Age Metric (upregulated genes) shown across all 8 subsets for each donor at Flu Vax Year 1 Day 0. d. RNA Age Metric (downregulated genes) in all 8 subsets across age in our follow-up cohort. LOESS regression line shown with $9 5 \%$ confidence interval in gray. Spearman’s rank correlation coefficients with two-sided p-values.

![](images/e6a4c0101ae9d6ffcabcf724f0a69a41d9b0013755a786039145913d4e853ee0.jpg)

![](images/7712bc52e3457e0272a291edccdd449cb4c373d654fb904284a7e5d279274122.jpg)

![](images/5d28459d4a180a71aa9a40cdbea19346295f7fc04d39292c8031ea8e5e9b7a33.jpg)

![](images/0f5a4dcef95a5361784087b0128d51faf124f6fcf479540e17ef75884a0a8522.jpg)

![](images/0bb6a213d47d3fcbad29fa21799dcbed2e4f16b95c0582ab9d760748a37382d7.jpg)

![](images/6fb99d0c6bd1c5c93616ea63abe7e2cf7f5da6f2094b8caccc6ccb2f8e8b7a51.jpg)  
Extended Data Fig. 4 | Comparison of RNA Age Metric to IHM and IMM-AGE metrics. a. Comparison of (Immune Health Metric) IHM score determined from whole-blood bulk RNA-seq for our young $\left( \mathsf { n } = 4 6 \right)$ and older adult $\left( \mathsf { n } = 4 5 \right)$ ) cohort from Flu Vax Year 1 Day 0 samples3 . P-value was calculated using two-sided Wilcoxon rank-sum test. b. Spearman correlation between IHM and RNA Age Metric (up) in age-susceptible T cell subsets from Flu Vax Year 1 Day 0 samples. Linear regression line shown with $9 5 \%$ confidence interval in gray. Spearman’s rank correlation coefficients with two-sided p-values. c. Comparison of   
IMM-AGE score determined from cell frequencies from scRNA-seq data for our young $\mathrm { ( n = 4 7 ) }$ ) and older adult $\left( \mathsf { n } = 4 5 \right)$ cohort from Flu Vax Year 1 Day 0 samples6 . P-value was calculated using two-sided Wilcoxon rank-sum test. d. Spearman correlation between IMM-AGE and RNA Age Metric (up) in age-susceptible T cell subsets from Flu Vax Year 1 Day 0 samples. Linear regression line shown with $9 5 \%$ confidence interval in gray. Spearman’s rank correlation coefficients with two-sided p-values. All box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points.

a   

<table><tr><td></td><td>2019-2020</td><td>2020-2021</td><td>2021-2022</td></tr><tr><td>H1N1</td><td>A/Brisbane</td><td>A/Guangdong</td><td>A/Victoria</td></tr><tr><td>H3N2</td><td>A/Kansas</td><td>A/HongKong</td><td>A/Cambodia</td></tr><tr><td>B Vic</td><td>B/Colorado</td><td>B/Washington</td><td>B/Washington</td></tr><tr><td>BYam</td><td>B/Phuket</td><td>B/Phuket</td><td>B/Phuket</td></tr></table>

b   

<table><tr><td rowspan="2"></td><td colspan="4">Responder Group Distribution</td></tr><tr><td colspan="2">2020-2021(BVic)</td><td colspan="2">2021-2022(BVic)</td></tr><tr><td>Higher Responder</td><td>25.6%</td><td>24.4%</td><td>29.2%</td><td>23.8%</td></tr><tr><td>Middle Responder</td><td>55.8%</td><td>44.4%</td><td>54.2%</td><td>45.2%</td></tr><tr><td>Lower Responder</td><td>18.6%</td><td>31.1%</td><td>16.7%</td><td>31.0%</td></tr><tr><td>Total:</td><td>43Young</td><td>45Older</td><td>24Young</td><td>42Older</td></tr></table>

C   

<table><tr><td rowspan="2"></td><td colspan="4">Responder Group Distribution</td></tr><tr><td colspan="2">2020-2021(H1N1)</td><td colspan="2">2021-2022(H3N2)</td></tr><tr><td>Higher Responder</td><td>32.6%</td><td>17.8%</td><td>16.7%</td><td>31.0%</td></tr><tr><td>Middle Responder</td><td>46.5%</td><td>53.3%</td><td>62.5%</td><td>40.5%</td></tr><tr><td>Lower Responder</td><td>20.9%</td><td>28.9%</td><td>20.8%</td><td>28.6%</td></tr><tr><td>Total:</td><td>43</td><td>45</td><td>24</td><td>42</td></tr><tr><td></td><td>Young</td><td>Older</td><td>Young</td><td>Older</td></tr></table>

![](images/8d07be2ddb8b9519a5e414e1cfd6fb253f0f593cd6f0f4d134ce3c1bb0a3743d.jpg)

![](images/e6d2fd517fa9990a6045406d1ff6eb2452e51464ee2fcf8c2f79d10ed6908f23.jpg)

![](images/a2a4687291cb8de279d0536e2bd630958f0de71f626b7741b3e4a510e8dd6686.jpg)

![](images/9b0937d5c3c1383f537e0694fbc82c9b28dea842176fb49842be331b69e9c65b.jpg)

![](images/a9ec6fbc2132f1043750012f697e2474154c218633f6acf6d7c6d2be5939fa6b.jpg)

![](images/d4e99b90a2b5177bae67eaa05e425bf5834f17d78885df21c9c1bf6ec535d120.jpg)

![](images/bd32c35c872233cb6ab947ff971017ad6e78b1240be6cf5b100137e33656f2a4.jpg)

![](images/09e29f6804c0eaaf60f6cc560cfdf5e4bfa2b86746c90e8260f8a42cedf085d2.jpg)

![](images/d4be75acbbf0e3d74fb561459831c395388d40a4fb3284ccf6f6922887a7ac97.jpg)  
h   
Extended Data Fig. 5 | See next page for caption.

Extended Data Fig. 5 | Influenza-specific HAI responses in young and older adults. a Overview of specific influenza A and B strains contained with seasonal influenza vaccines during our study collection period. b-c. Distribution of response groups across age groups of b. BVic, and c. H1N1 and H3N2 strains in two flu seasons, determined by Day 0 to Day 7 comparisons. ‘Higher’ represents the top $2 5 \%$ , ‘Middle’ the middle $50 \%$ , and ‘Lower’ the bottom $2 5 \%$ based on response score cutoffs. d. Mean percent inhibition of flu hemagglutinin (HA) antigen, as determined by the HAI assay, for H1N1, BYam, and BVic during the 2020-2021 season in young adults $( \mathsf { n } = 4 3 )$ ) and older adults $\left( \mathsf { n } = 4 5 \right)$ ) at days 0, 7, and 90, and for H3N1, BYam, and BVic in the same season in young adults $( \mathsf { n } = 2 4 )$ and older adults $\left( \mathsf { n } = 3 2 \right)$ at days 0, 7, and 90. P-values from paired two-sided Wilcoxon signed-rank test if it is within age group and two-sided Wilcoxon rank

sum test for cross-group comparison. e. Distribution of durability groups across age groups of BYam strain in two flu seasons, determined by Day 7 to Day 90 comparisons. f. Percent inhibition of BYam, as determined by HAI, for young and older adults at days 0/7/90, separated by durability group: low sustainers (young: ${ \mathfrak { n } } = 1 1 ;$ ; older: $\mathbf { n } = \mathbf { 1 } \mathbf { 1 } ,$ ), middle sustainers (young: ${ \mathfrak { n } } = 2 2$ ; older: ${ \mathfrak { n } } = 2 2$ ), and high sustainers (young: ${ \bf n } = { \bf 1 0 }$ ; older: ${ \mathfrak { n } } = 1 2$ ). P-values from paired two-sided Wilcoxon signed-rank test. g-h. Distribution of durability groups across age groups of g. BVic, and h. H1N1 and H3N2 strains in two flu seasons, determined by Day 7 to Day 90 comparisons. ‘Higher’ represents the top $2 5 \%$ , ‘Middle’ the middle $5 0 \%$ , and ‘Lower’ the bottom $2 5 \%$ based on durability score cutoffs. All box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points.

![](images/0a2c1aa0347ad6736e59652681e339eca97b3c2abacdbf9f70ce554fa5a23fd6.jpg)  
a

![](images/c3d4f5a79cac9a03d6a4376b4b5e7fafea8e2068b84a3ae0f254c4082e0ea991.jpg)

![](images/acf1491332f0fff9a9e185407ae475527a31d05861fb0590c1cebdf0bd9dc007.jpg)

![](images/4b8ae5c704fd3872ccf2f80cf926cd2e4aa455f6db15b7f0c7e48c06b5a5dc57.jpg)

![](images/6182f81d7d9a354d05ba137df0528d42a7a2619455440d29037708fd5cb3cc45.jpg)

![](images/8edaf8f62e7d8aa69851ad1f0d6053c35880ca27e1bbe8e6abd35354a427d14e.jpg)

![](images/5bfe8603483cef632774becbc865ac7f140037aa499563fbde86a89d3a44a175.jpg)

![](images/a91cc439814bb170f05796b4b92b20215b3d9ae14456a99a7eafa6435b0264fa.jpg)

![](images/39ff7de981fbaa97d9e1bca4b38e50f112dc1dc13b33470a5f40b8ecdd803e1f.jpg)

![](images/3ce27e3094c1d62c94960df2a17c139034b50525291637a327ecbca1c4f707cb.jpg)

![](images/63c6bd5d7db3d5e694603119cc76f6ef135d49435cc270802fae275da7ecb9aa.jpg)

![](images/222101ae302fe3d5c134a9014efcb1a02684d8b3258cfd5af42f481274b1996f.jpg)

![](images/95f056136a743df9eebb2fd1fae76eac7f8248422107644313420da9e9c1cb9d.jpg)

![](images/6bda97cf8fc9355fa18cd8acf658d9e9279b7809e4d6fb43f7334475d2b2d79b.jpg)

![](images/d06c988a5d2e7f7449a164c140ddc84ec3e0d89d33c4b7c4e7152d081e7cc1fd.jpg)

![](images/9baf67291781433eab6d52fedf098a26a26d93fac85acdafacecd25ef2ba2d98.jpg)  
g

![](images/d6ea264d599c62fab3cf7d2ac60c2b3b882d608f498656555fcbdfae64ab5848.jpg)  
h

![](images/a5c29d604fb764fd2c6ff5ffe12e06ce50c56961d5cf3b1da453573cad624ad5.jpg)  
C

![](images/d512a788dbbbb029f401345d7d502b8366dfff9c0e860dcdb15edb0a2583acf2.jpg)  
d

![](images/744d3a42ae852acf4cbb2cd7d099e2f0bf8fcfaab8da15a11eb8ec1d7b7976f7.jpg)  
e   
f

![](images/58a60577099c91bbd5c1524d9e89b1835085e42b21a8a1682bcb1748a22ac514.jpg)  
Extended Data Fig. 6 | See next page for caption.

Extended Data Fig. 6 | Age-associated B cell responses to the influenza vaccine. a. Peripheral memory and antibody-secreting B cell population frequency changes in young (teal) and older adult (bronze) pre- (Day 0) and post-vaccination (Day 7). P-values determined by paired two-sided Wilcoxon signed-rank test. Shown are plasma B (young: ${ \mathfrak { n } } = 2 5$ ; older: ${ \boldsymbol { \mathrm { n } } } = 4 2 { \mathrm { \ } }$ ), CD27+ effector B, CD27− effector B, core memory B, $\mathbf { C D 9 5 ^ { + } }$ memory B and type 2 polarized memory B cells (young: ${ \bf n } = 2 6$ ; older: ${ \boldsymbol { \mathsf { n } } } = 4 2$ each). Box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points. b. Correlation plots of RNA-quantified (y-axis) and flow cytometryquantified (x-axis) level 3 B cell population (individual plots) frequencies of total live PBMC. Data shown for 6 young and 6 older adult subjects in flu year 1 that were represented in both scRNA-seq and cytometry analyses. Two-sided p-values and correlation coefficients from Pearson correlations are displayed.

Linear regression line shown with $9 5 \%$ confidence interval in gray. c-d. Sample level enrichment analysis (SLEA) scores for the top pathways in the Hallmark database at each timepoint for c. plasma cells, and d. core memory B cells in young and older adults. e. Enrichment plot for the top Hallmark pathway in CD27− effector B cells when comparing Day 7 transcriptome between young and older adults after gene set enrichment analysis. f. Sample level enrichment analysis scores for the Hallmark Reactive Oxygen Species Pathway at each timepoint for CD27− effector B cells in young and older adults. g. CLR-transformed frequency comparison of surface IgG+ CD27− effector B cells and h. median surface CD19 protein expression comparison on CD27− effector B cells day 7 post-vaccination in young $\left( \mathsf { n } = 6 \right)$ ) and older adults $\left( \mathsf { n } = 6 \right)$ , as determined by flow cytometry. P-values from one-sided Wilcoxon rank sum test with the alternative hypothesis ‘less’ for both (g) and (h).

![](images/8cd6ade274c078cffb1be5c6dacea88029f6bae8bd7c958976a633e8029531cd.jpg)

![](images/56362c323b286d6a2f26509e4ea8cea84e27af6576c0554f6814c9623a4b8d83.jpg)

![](images/8672eb2e4df1518728e2e9249e5a67e25df78dea76b75e2c4130ce54abdaf62b.jpg)

![](images/1396811a91c28d6cef450bebafb0887bf9dabe4349b26f757faea9054aed9973.jpg)

![](images/68842646e75125162bbebb15550413b2c1692f30cb2d2c9527370ef38c5dd345.jpg)  
Extended Data Fig. 7 | Influenza-specific IgG2 and IgG3 responses in young and older adults. a. Flu-specific IgG2 concentrations against multiple strains at Day 0 and Day 7 post-vaccination in young (teal) and older adults (bronze), with P-values from paired Wilcoxon signed-rank test. Shown are A/Victoria H1N1 (young: ${ \mathsf n } = { \bf 1 } 2$ ; older: ${ \mathfrak { n } } = 1 2 ^ { \cdot }$ ), B/Colorado HA (young: ${ \boldsymbol { \mathsf { n } } } = \mathbf { 1 4 }$ ; older: $\mathsf { n } = \mathsf { 1 } 5 ,$ ), B/Phuket HA (young: ${ \bf n } = { \bf 1 6 }$ ; older: ${ \mathsf { n } } = 1 5$ ), and B/Washington HA (young: ${ \mathsf n } = { \bf 1 0 }$ ; older: ${ \mathsf { n } } = 1 5$ ). P-values determined by paired two-sided Wilcoxon signed-rank test. b. Flu-specific IgG3 concentrations against multiple strains at Day 0 and Day 7 post-vaccination in young (teal) and older adults (bronze), with P-values from paired Wilcoxon signed-rank test. Shown are A/Victoria H1N1 (young: ${ \mathsf { n } } = 1 6$ ; older: ${ \mathsf { n } } = 1 4$ ), B/Colorado HA (young: ${ \mathsf n } = { \mathsf { 1 2 } }$ ; older: ${ \boldsymbol { \mathsf { n } } } = 1 2 { \boldsymbol { \mathsf { \Omega } } }$ ), B/Phuket HA   
(young: ${ \mathsf { n } } = 1 6$ ; older: $\mathsf { n } = \mathsf { 1 6 } ,$ ), and B/Washington HA (young: $\mathbf { n } = \mathbf { 9 }$ ; older: $\mathsf { n } = \mathsf { 1 0 }$ ). P-values determined by paired two-sided Wilcoxon signed-rank test. c. UMAP of Influenza A/Cali HA-specific B cells from young and older adults (GEO GSE167823), labelled with our Human Immune Health Atlas. d. IGHG2 to IGHG3 RNA expression ratio on HA-specific core memory B cells from young $( \boldsymbol { \mathsf { n } } = \boldsymbol { \mathsf { 9 } } )$ ) and older $( \mathsf { n } = 9 )$ adults. P-values were calculated by two-sided Wilcoxon rank-sum test. e. CD40 RNA expression on HA-specific core memory B cells from young $( \boldsymbol { \mathsf { n } } = \boldsymbol { \mathsf { 9 } } )$ ) and older $( \mathsf { n } = 9 )$ ) adults. P-values were calculated by twosided Wilcoxon rank-sum test. All box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points.

![](images/d20b13e54bca9cc60e97450cfe04becdf8e8dc0f8c8823446c74b3255625a7ea.jpg)  
a

![](images/bad7127b39e8b3dd7327d89efc85bb3f253cdd4265f9ca0eb75a6f11a870ebb4.jpg)  
b

![](images/7ebbf5741512b49c7653733c79c0baa5be3dcb4ff5e85eef9c2b3a0dfac9514f.jpg)  
C

![](images/da95c68dead9477600d3c712ddd3b6d88e6da868eabf4378f6357dd4eaa57e4d.jpg)  
d

![](images/2fcd1616b699e0d5b7cad1ab0ee6de5ae2c6f50a1ff6d50e6346026e8f72cad0.jpg)  
e   
f

![](images/13605944a790fef2daf579bde476c13012fdd9a0a4b8081dc719c4ccc42c23b4.jpg)  
Ligand-Receptor Interactions

![](images/eb061f2dd4f365a2bcf7539ee7c5c38a66625621633c33470b3b6ecd5023b283.jpg)

![](images/7842831187b1ced547f77128348a7287f2b4d2129e8b59888ef54b31a8b09280.jpg)  
h

![](images/4c51533b9531707e45079c717ae4d3afb907e91cdb136fd401c1170aea65eab8.jpg)  
Extended Data Fig. 8 | Age-related alterations in memory CD4 T and core memory B cell subsets. a. Frequency of ICOS+ CD38+ Tfh cells determined by flow cytometry, at day 0 and day 7 post-vaccination, comparing young $( \mathsf { n } = 4 4 )$ ) and older adults $( \mathsf { n } = 4 5 )$ . P-values from paired two-sided Wilcoxon signed-rank test for the comparison between Day 0 and 7, and the two-sided Wilcoxon rank-sum test for other comparisons. b. Tfh activity score was determined by NMF projection in CM CD4 T cells in young $\mathrm { ( n = 4 7 ) }$ ) and older adults $\left( \mathsf { n } = 4 5 \right)$ ). P-values from two-sided Wilcoxon rank-sum test. c. Expression of leading-edge genes in Tfh activity score in young and older adults. d. CXCR5 RNA expression in CM CD4 T cells in our follow-up cohort. LOESS regression line shown with $9 5 \%$ confidence interval in gray. Spearman’s rank correlation coefficients with two-sided p-values. e. CXCR5 protein expression (median fluorescence intensity) on CXCR5+ CM CD4 T cell subsets at baseline in young $\left( \mathsf { n } = \mathsf { 1 6 } \right)$ and   
older $\left( \mathsf { n } = \mathsf { 1 6 } \right)$ adults determined by flow cytometry. P-values from two-sided Wilcoxon rank-sum test. f. Receptor-ligand interaction scores between CM CD4 T cells and core memory B cells in young $( \mathsf { n } = 4 0 )$ ) and older $\left( \mathsf { n } = 4 4 \right)$ ) adults from Flu Year 1 Day 0, using scRNA-seq. P-values also shown for Flu Year 2 Day 0. P-values from two-sided Wilcoxon rank-sum test without adjustment for multiple comparisons. g. RNA expression of CD40LG in CM CD4 T cells and CD40 in core memory B cells in our follow-up cohort $( \mathsf { n } = 2 3 4 )$ ). LOESS regression line shown with $9 5 \%$ confidence interval in gray. Spearman’s rank correlation coefficients with two-sided p-values. h. CD40LG protein expression on αCD3/ αCD28-stimulated (24 hours) memory CD4 T cell subsets in young $\left( \mathsf { n } = \mathsf { 1 6 } \right)$ and older $\left( \mathsf { n } = \mathsf { 1 6 } \right)$ adults determined by flow cytometry. P-values from two-sided Wilcoxon rank-sum. All box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points.

![](images/08690e3185b7c86c9ffc819a97909d214af8af17edb603709150d1b68241d5b5.jpg)  
a

![](images/46b018b140362853361f46331d37ce346d416bb212d93a5b8a186ffcd4e279d0.jpg)  
b

![](images/355ca9822e41cddd7752e26ce5e1b0a40ac5ffa6460b6d2758b0885befdbbecb.jpg)  
c   
Trajectory Analysis   
d

![](images/2fe567d9b3fe41319ebbd26a3d821889f07aa22134ab1f5bf0f165731d974aa8.jpg)

![](images/79a54c3f232349c0ba3558a170b46f1cb9b57150525559f932a97b538e39db91.jpg)  
  
TCR Stimulated CD8 Memory T

![](images/91a96ab6bbb5021de97223c2a3459079e8f523ec63e07e5d1afe0996846b96e4.jpg)  
f

![](images/4d777c88e2232f660b75ad543e962d4c09ca063d01e158d9edc89b7476999e5b.jpg)  
Extended Data Fig. 9 | Age-related cellular state skewing in CD8 T cells. a. IL-4 and IL-13 normalized protein expression (NPX) in young $\mathbf { \mu } ( \mathsf { n } = 4 7 )$ ) and older $( \mathsf { n } = 4 5 )$ ) adult plasma. P-values were calculated by two-sided Wilcoxon rank-sum test. b. Normalized protein expression (NPX) of select Th1-, Th2- and Th17-related serum proteins in our follow-up cohort, with donors ordered by age. c. RNA-based trajectory analysis of CD8 T cells from T cell TEA-seq dataset. d. Th1 (TBX21)- and Th2 (GATA3, STAT6, STAT5A, IRF4)-related transcription factor (TF) motif accessibility differences based on Chromvar analysis of scATAC-seq data from TEA-seq across CD8 T cells from children $( \mathsf { n } = 8 )$ ) and older adults $( \mathsf { n } = 8 )$ . Teal indicates lower accessibility in older adults, whereas bronze indicated higher   
accessibility in older adults compared with children. e. Representative IL-4 and IFNγ expression in αCD3/αCD28-stimulated (4 hours) memory CD8 T cells with age determined by intracellular flow cytometry. f. Percentage of IFNγ+ IL- $4 ^ { + } { \bf C D } 8$ memory T cell subsets from young $\left( \mathsf { n } = \mathsf { 1 6 } \right)$ ) and older adults $\left( \mathsf { n } = \mathsf { 1 6 } \right)$ after 4 hrs of αCD3/αCD28 stimulation. P-values were calculated by two-sided Wilcoxon rank-sum test. g. Spearman correlations of frequencies of IFNγ+ IL- $4 ^ { + } \mathbf { C D } 2 7 + \mathbf { C M }$ CD8 T cells post-stimulation with normalized B/Phuket-specific IgG2 and IgG3 levels on day 7 post-vaccination. Spearman’s rank correlation coefficients with two-sided p-values. All box plots show median (centre), 25th-75th percentiles (box), whiskers (1.5 IQR), and all data points.

# Reporting Summary

NaturePortfoliowisstmprovethereproducibityoftheworkthatwepublish.isfmprovdestructureforconstencndtrasparency in reporting.ForfurtherinformationonNaturePortfoliopolicies,seeour EditorialPoliciesandthe EditorialPolicyChecklist

# Statistics

Foraltatisticaaalysfitatefolowingitemsarepresetintgureged,tablelegendaintextoethdsctio

n/a| Confirmed

□区 The exactsample size(n)for each experimentalgroup/condition,given asadiscrete number and unit of measurement   
□区Astatementon whether measurements weretakenfrom distinctsamples orwhetherthesamesamplewas measured repeatedly   
  
□ A description of allcovariates tested   
区Adescription ofanyassumptions orcorrections,such as tests ofnormalityandadjustment formultiplecomparisons   
  
  
区For Bayesian analysis,information on the choice of priors and Markovchain Monte Carlo settings   
区Forhierarchicalandcomplexdesigns,identificationof the appropriatelevelfor tests andfullreportingofoutcomes   
Estimates of efect sizes (e.g. Cohen's d,Pearson's r),indicating how they were calculated

# Software and code

Policy information about availability of computer code

Data collection

Cytek SpectroFlo software (Version 2.0.2), BD FACSChorus (v2)

Data analysis

FlowJov10.10FwO0.map-la.5.7,Cellanger.1.BrCounte0.0apy.9.6R0.2j rstatixv0.7.2Ime4v.1-35.3,DESeq2v1.42.0,ACS3v3.0.1,MAGCv3.0.0,cyanv1.6.2,fgseav.28.0,ngleSampleicht Analysis(https://github.com/aifimmunology/IHA-Figure/blob/master/ Extended_Fige/GsichmAas)o.0s6.es: github.com/aifimmunlog/ulticeltystCtransformatiops:/ituom/afmunolgy/-Figure/blob/masterectio/ helperfunctioH).pot3.4.d.5.atriat4.eoe.HapsU8.4.5 v1.54.1, dplyr v1.1.4, SummarizedExperimentv1.32.0.coin v1.4.3,stats v4.3.2.Slingshot v2.10.0

AlloriginalcodehasbeendepositedatGitHubandZenodo:htps:/github.com/aifimmunology/aifi-healthy-pbmc-reference/ttps:/ zenodo.org/records/33546)forgenerationofthemmueHealthAtlastps:/gitubcom/aifimmunologsound-ifeaalis (https://zedos5)felingdssmblyftoudLifeorttdtts:/itbom Figure(htps:/zenodoorg/records/1711449）fordownstreamanalysisandfiguregeneration.Anyaditionalinformationrequiredto reanalyze the data reported in this paper isavailable from the lead contact upon request.

# Data

Policy information about availability of data

Almanuscriptsmusticludeadataavailabilitystatement.Thisstatementshouldprovidethefollwinginformation,wherealiable:

- Accession codes, unique identifiers,or web links for publicly available datasets   
- A description of any restrictions on data availability   
- For clinical datasets or third party data, please ensure that the statement adheres to our policy

ProceseinglatepoiabsdfrdrEel RNA-sefstiep4oda subectsisavumustEploeHEi5/fouls Dyamcfeis Iflezaae/ isihts/ dde6efb

# Research involving human participants, their data, or biological material

PolicyinformatioaboutstudieswithumanparticipantsorumandataSealsopolicyiformatioaboutsexgenderdentitpresetation and sexual orientation and race, ethnicity and racism.

<table><tr><td>Reporting on sex and gender</td><td>Both males and females were recruited into this study, aiming for equal distribution of the sexes. We considered sex in the study design, determining biological sex based on self-report. Sex was included as a confounding factor in the DEG analysis.</td></tr><tr><td>Reporting on race, ethnicity, or other socially relevant groupings</td><td>We collected race and ethnicity information based on the self-report, but we didn&#x27;t conduct any analysis or control them as confounding factor in our study.</td></tr><tr><td>Population characteristics</td><td>For the sound life cohort, young healthy adults (25-35 yr olds) and older healthy adults (55-65 yr olds) were recruited for the study. For the follow-up cohort, healthy adults (40-89+yr olds) were recruited for the study. Relevant covariates include age, sex and CMV status and are available in Supplemental Table 1.</td></tr><tr><td>Recruitment</td><td>For sound life cohort: Healthy 25-35 year old and 55-65 year old adult subjects were recruited from the greater Seattle area as part of the Sound Life project at Benaroya Research Institute (BRI). Patients were excluded from enrollment if they had a history of chronic disease, autoimmune disease, severe allergy, or chronic infection. Subjects enrolled by BRI were compensated for their time, effort and incidental expenses related to the research visits with $50 per research visit that involved a blood draw. For follow up cohort, adults (40-89+ yr old) were recruited in and around Palo Alto, CA. Volunteers aged 40+ were recruited via ads and flyers. Eligible participants completed a phone screening, then scheduled a visit after fasting for at least 8 hours. Exclusion criteria included recent infections, cancer, and immune-modulating medications. Participants were screened and enrolled based on age-sex balance. The assessments involved a detailed questionnaire, blood draws, and physical activity evaluation. Participants 65 and older underwent additional assessments. For both cohorts, access to specific blood draw sites could lead to selection bias based on geographical location and local demographics.</td></tr><tr><td>Ethics oversight</td><td>All studies were approved by Institutional Review Boards at Benaroya Research Institute (sound life cohort), Stanford University (follow up cohort), and/or Allen Institute (all sample usage). All adult participants gave informed consent prior to participation in these studies.</td></tr></table>

# Field-specific reporting

Pleaseselectheobelowthatisthbestfitforyourresearch.Ifouarenotsureradtheappropratesectiosbeformaingyourselection.

Life sciences

Behavioural & social sciences

Ecological,evolutionary & environmental sciences

Fora reference copy of the document with allsections,see nature.com/documents/nr-reporting-summary-flat.pdf

# Life sciences study design

<table><tr><td>Sample size</td><td>For the sound life cohort, we selected a sample size of 96 donors based on inclusion/exclusion criteria of healthy across all time points in the longitudinal study as well as sample availability. For the follow-up cohort, sample size was selected based on sample availability when balancing for age and sex across racial/ethnic groups present in the cohort.</td></tr><tr><td>Data exclusions</td><td>For the sound life cohort, we excluded three donors from our deep immune-profiling studies due to pre-malignacy in B cells identified during longitudinal monitoring over the course of the study, as the focus of this study was the non-diseased, healthy immune system</td></tr></table>

Replication

Alexperimentshvebenbiologicalyrepliatedinatleastthreedonrsandresultsweresucesfullyreproduced.Allsequencingwas performed using a common PBMC batch control for technical replication confirmation and normalization.

Randomization

Forourdepimmuneprofilingstudies,allsampleswereanalyzed,noandomizationwasrequired.Sampleswererandomizedacro experimentalbatcheswithcommonbatchcontrolsforhigherdataqualitypurposes.Forfluandfunctionalstudies,donortimepointsamples were grouped together.No other randomization was performed.

Blinding

Experimentsandanalyseswerenotperformedblindedasthesameinvestigator(s)oversawthesampleproceingdatagenerationanddata analyses.

# Reporting for specific materials, systems and methods

Materials & experimental systems   

<table><tr><td>n/a</td><td>Involved in the study</td></tr><tr><td>□</td><td>Antibodies</td></tr><tr><td>×</td><td>Eukaryotic cell lines</td></tr><tr><td>×</td><td>Palaeontology and archaeology</td></tr><tr><td>×</td><td>Animals and other organisms</td></tr><tr><td>×</td><td>Clinical data</td></tr><tr><td>×</td><td>Dual use research of concern</td></tr><tr><td>×</td><td>Plants</td></tr></table>

Methods   
Antibodies   

<table><tr><td>n/a</td><td>Involved in the study</td></tr><tr><td>×</td><td>□ ChIP-seq</td></tr><tr><td>□</td><td>× Flow cytometry</td></tr><tr><td>×</td><td>□ MRI-based neuroimaging</td></tr></table>

Antibodies used

Antibody information including titers are included in Supplemental Table 4.

<table><tr><td>TotalSeq-A0251 anti-human Hashtag 1 AntibodyBioLegendCat # 394601, RRID: AB_2750015</td></tr><tr><td>TotalSeq-A0252 anti-human Hashtag 2 AntibodyBioLegendCat # 394603, RRID: AB_2750016</td></tr><tr><td>TotalSeq-A0253 anti-human Hashtag 3 AntibodyBioLegendCat # 394605, RRID: AB_2750017</td></tr><tr><td>TotalSeq-A0254 anti-human Hashtag 4 AntibodyBioLegendCat # 394607, RRID: AB_2750018</td></tr><tr><td>TotalSeq-A0255 anti-human Hashtag 5 AntibodyBioLegendCat # 394609, RRID: AB_2750019</td></tr><tr><td>TotalSeq-A0256 anti-human Hashtag 6 AntibodyBioLegendCat # 394611, RRID: AB_2750020</td></tr><tr><td>TotalSeq-A0257 anti-human Hashtag 7 AntibodyBioLegendCat # 394613, RRID: AB_2750021</td></tr><tr><td>TotalSeq-A0258 anti-human Hashtag 8 AntibodyBioLegendCat # 394615, RRID: AB_2750022</td></tr><tr><td>TotalSeq-A0259 anti-human Hashtag 9 AntibodyBioLegendCat # 394617, RRID: AB_2750023</td></tr><tr><td>TotalSeq-A0260 anti-human Hashtag 10 AntibodyBioLegendCat # 394619, RRID: AB_2750024</td></tr><tr><td>TotalSeq-A0262 anti-human Hashtag 12 AntibodyBioLegendCat # 394623, RRID: AB_2750025</td></tr><tr><td>TotalSeq-A0263 anti-human Hashtag 13 AntibodyBioLegendCat # 394625, RRID: AB_2750026</td></tr><tr><td>TotalSeq-A0264 anti-human Hashtag 14 AntibodyBioLegendCat # 394627, RRID: AB_2750027</td></tr><tr><td>TotalSeq-A0265 anti-human Hashtag 15 AntibodyBioLegendCat # 394629, RRID: AB_2750028</td></tr><tr><td>Mouse anti-human CD3/BUV395 (UCHT1)BD BiosciencesCat # 563546, RRID: AB_2744387</td></tr><tr><td>Mouse anti-human CD45/BUV496 (HI30)BD BiosciencesCat # 750179, RRID: AB_2868405</td></tr><tr><td>Mouse anti-human CD56/BUV563 (NCAM16.2)BD BiosciencesCat # 612928, RRID: AB_2870213</td></tr><tr><td>Mouse anti-human CD19/BUV615 (HIB19)BD BiosciencesCat # 751273, RRID: AB_2875287</td></tr><tr><td>Mouse anti-human CD27/BUV661 (L128)BD BiosciencesCat # 750167, RRID: AB_2874372</td></tr><tr><td>Mouse anti-human CD8/BUV737 (RPA-T8)BD BiosciencesCat # 749367, RRID: AB_2868408</td></tr><tr><td>Mouse anti-human CD39/BUV805 (Tu66)BD BiosciencesCat # 748472, RRID: AB_2872887</td></tr><tr><td>Mouse anti-human CD103/BV421 (Ber-ACT8)BioLegendCat # 350214, RRID: AB_2563514</td></tr><tr><td>Mouse anti-human abTCR/BV480 (IP26)BD BiosciencesCat # 746544, RRID: AB_2743835</td></tr><tr><td>Mouse anti-human CD223/BV605 (11C3C64)BioLegendCat # 369324, RRID: AB_2721541</td></tr><tr><td>Mouse anti-human CD95/BV650 (DX2)BioLegendCat # 305642, RRID: AB_2632622</td></tr><tr><td>Mouse anti-human CD127/BV711 (A019D5)BioLegendCat # 351328, RRID: AB_2562908</td></tr><tr><td>Mouse anti-human CD278/BV750 (DX29)BD BiosciencesCat # 746858, RRID: AB_2871662</td></tr><tr><td>Mouse anti-human CD45RA/BV786 (HI100)BioLegendCat # 304140, RRID: AB_2563816</td></tr><tr><td>Mouse anti-human CD185/BB515 (RF8B2)BD BiosciencesCat # 564624, RRID: AB_2738871</td></tr><tr><td>Mouse anti-human CD14/BB660 (MΦP9)BD BiosciencesCat # 624295 (custom), RRID: N/A</td></tr><tr><td>Mouse anti-human CD4/BB700 (SK3)BD BiosciencesCat # 566392, RRID: AB_2744421</td></tr><tr><td>Mouse anti-human HLA-DR/BB790 (G46-6)BD BiosciencesCat # 624296 (custom), RRID: N/A</td></tr><tr><td>Mouse anti-human CD279/PE (EH12.2H7)BioLegendCat # 329906, RRID: AB_940483</td></tr><tr><td>Mouse anti-human TIGIT/PE-Dazzle594 (A15153G)BioLegendCat # 372716, RRID: AB_2632931</td></tr><tr><td>Mouse anti-human CD38/PE-Cy5 (HIT2)BD BiosciencesCat # 555461, RRID: AB_395854</td></tr><tr><td>Mouse anti-human CD197/PE-Cy7 (G043H7)BioLegendCat # 353226, RRID: AB_11126145</td></tr><tr><td>Mouse anti-human CD69/APC (FN50)BioLegendCat # 310910, RRID: AB_314845</td></tr><tr><td>Mouse anti-human CD25/APC-R700 (2A3)BD BiosciencesCat # 565106, RRID: AB_2744339</td></tr></table>

<table><tr><td>Validation</td><td>All antibodies were purchased from established vendors with strict quality control assurances and validation statements can be found on the manufacturers&#x27; websites using the catalogue number or in the Antibody Registry database (https://antibodyregistry.org).</td></tr></table>

Plants   

<table><tr><td>Seed stocks</td><td>Report on the source of all seed stocks or other plant material used. If applicable, state the seed stock centre and catalogue number. If plant specimens were collected from the field, describe the collection location, date and sampling procedures.</td></tr><tr><td>Novel plant genotypes</td><td rowspan="2">Describe the methods by which all novel plant genotypes were produced. This includes those generated by transgenic approaches, gene editing, chemical/radiation-based mutagenesis and hybridization. For transgenic lines, describe the transformation method, the number of independent lines analyzed and the generation upon which experiments were performed. For gene-edited lines, describe the editor used, the endogenous sequence targeted for editing, the targeting guide RNA sequence (if applicable) and how the editor was applied. Describe any authentication procedures for each seed stock used or novel genotype generated. Describe any experiments used to assess the effect of a mutation and, where applicable, how potential secondary effects (e.g. second site T-DNA insertions, mosiacism, off-target gene editing) were examined.</td></tr><tr><td>Authentication</td></tr></table>

# Plots

Confirm that:

The axis labels state the marker and fluorochrome used (e.g. CD4-FITC).   
Theaxisscalesarecearlvisible.cudenumbrsongaxesonlyforbottmleftplotofgropa'groupisananalysisofenticalrkers.   
All plots are contour plots with outliers or pseudocolor plots.   
A numerical value for number of cells or percentage (with statistics)is provided.

# Methodology

<table><tr><td>Sample preparation</td><td>All blood samples were collected, processed to PBMCs using a Ficoll-based approach and frozen in FBS with 10% DMSO within 4 hours of blood draw. Cryopreserved PBMCs were rapidly thawed, washed, and counted to assess viability and recovery. For T cell stimulations, T cells were then enriched from PBMC using StemCell EasySep Human T Cell Isolation Kit</td></tr><tr><td>Instrument</td><td>Cytek Aurora (5 laser)</td></tr><tr><td>Software</td><td>FlowJo v10.10, BD FACSChorus (v2), Cytek SpectroFlo software (Version 2.0.2)</td></tr><tr><td>Cell population abundance</td><td>To address the constant sum issue in compositional data, we applied a centered log ratio (CLR) transformation to frequency data. CLR was based on total T cells (Tfh data, cytokine stims) or 9 B cell types plus 1 non-B cell type (B cell data). For B cell isotype analysis, CLR was performed per cell type across isotypes.</td></tr><tr><td>Gating strategy</td><td>B cell analyses were done by unsupervised clustering. Adaptive NK cells were defined at single/CD3-CD14-CD15-CD19-CD56+ +CD16-CD57+NKG2C+ cells. Memory T cell subsets were defined using CD45RA, CCR7 and CD27 expression. Gating strategies are provided in Supplementary Information.</td></tr></table>

Tickthis boxto confirm thatafigure exemplifying the gating strategyis provided in theSupplementary Information.