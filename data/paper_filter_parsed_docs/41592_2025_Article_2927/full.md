# Systematic scRNA-seq screens profile neural organoid response to morphogens

Received: 7 March 2024

Accepted: 22 October 2025

Published online: 15 December 2025

![](images/47a854d3a39da74bacdbd2e99a4be35af7b5151c904d8510ddc7affc4789cf2e.jpg)

Check for updates

Fátima Sanchís-Calleja1,5, Nadezhda Azbukina1,5, Akanksha Jain  1 , Zhisong He  1 , Ryoko Okamoto1 , Charlotte Rusimbi  2 , Pedro Rifes2 , Gaurav Singh Rathore  2 , Malgorzata Santel  1 , Jasper Janssens1 , Makiko Seimiya1 , Benedikt Eisinger1 , Jonas Simon Fleck1 , Agnete Kirkeby  2 , J. Gray Camp $\textcircled { 1 2 } 3 . 4 . 6 \textcircled { \times }$ & Barbara Treutlein  1,6

Morphogens direct neuroepithelial fates toward discrete regional identities in vivo. Neural organoids provide models for studying neural regionalization through morphogen exposure; however, we lack a comprehensive survey of how the developing human neuroepithelium responds to morphogen cues. Here we produce a detailed survey of morphogen-induced efects on the regional specifcation of human neural organoids using multiplexed single-cell transcriptomic screens. We fnd that the timing, concentration and combination of morphogens strongly infuence organoid cell-type and regional composition, and that cell line and neural induction method impact the response to a given morphogen condition. We apply concentration gradients in microfuidic chips or increasing static concentrations in multi-well plates and observe diferent patterning dynamics in each scenario. Altogether, we provide a detailed resource on neural lineage specifcation that, in combination with deep learning models, can enable the prediction of diferentiation outcomes in human stem-cell-based systems.

The elaborate architecture and functionality of the human central nervous system (CNS) arises from tightly coordinated patterning events initiated in early stages of development. After gastrulation, ectodermal cells giving rise to non-neural tissues maintain their identity via paracrine bone morphogenetic protein 4 (BMP4) signaling. The neural plate emerges from the ectoderm through BMP inhibition and fibroblast growth factor (FGF) activation signals, ultimately giving rise to the CNS. Meanwhile, at the edge of the neural plate, ectodermal cells with intermediate BMP and high FGF and WNT signaling activity form the neural crest, precursor of the peripheral nervous system. While these lineages are established, a unique set of morphogen concentration gradients interact in space and time to guide neural tube regionalization along the anteroposterior (AP) and dorsoventral (DV) axes1–3 .

Current knowledge of CNS regionalization mostly originates from studies using non-human animal models with divergent cytoarchitecture, cell behavior and gene expression patterns compared to humans4–7 . However, the advent of stem cell-based neural differentiation methods has enabled the study of human-specific neurodevelopment in vitro4,5,8–12. While monolayer neural cultures present basic rosette-like arrangements, neural organoids provide a three-dimensional environment where cells self-organize cytoarchitectural and morphogenetic features with similarities to the primary human tissue, such as cortical layering and folding as well as interneuron migration13,14. Hence, human pluripotent stem (hPS) cell-derived neural organoids provide the unique opportunity to systematically explore the effect of morphogens on neuroepithelial development and brain regional patterning.

1 Department of Biosystems Science and Engineering, ETH Zürich, Basel, Switzerland. 2 Novo Nordisk Foundation Center for Stem Cell Medicine (reNEW), University of Copenhagen, Copenhagen, Denmark. 3 Institute of Human Biology, Roche Pharma Research and Early Development, Roche Innovation Center Basel, Basel, Switzerland. 4 Biozentrum, University of Basel, Basel, Switzerland. 5 These authors contributed equally: Fátima Sanchís-Calleja, Nadezhda Azbukina. 6 These authors jointly supervised this work: J. Gray Camp, Barbara Treutlein.  e-mail: jarrettgrayson.camp@unibas.ch; barbara.treutlein@bsse.ethz.ch

Numerous approaches have been developed to generate reproducibly patterned neural organoids, such as organoids with intrinsic inducible organizers15, self-folding systems with DV patterning16, and a wide range of protocols for the generation of regionalized neural organoids of forebrain, midbrain, hindbrain or retinal-like tissue fates17–22. Although these advances have increased our understanding of neural tissue regionalization and consolidated neural organoids as a leading model system for neurodevelopmental studies13,23, it is still challenging to integrate the findings obtained in each study and evaluate their relevance for human-specific biology. Different guided organoid protocols aimed toward the same brain region can produce different outcomes24, as they use different culture settings that might affect tissue architecture, regional patterning, cell-type diversity and maturation rates.

The development of new protocols is still inefficient: the assessment of different culture conditions typically relies on bulk measurements of a few marker genes with low organoid throughput, and their validation is often performed after several months in culture, when they are predominantly composed of mature neurons. Besides slowing down progress in the field, this approach has neglected the study of early neuroepithelial patterning, which is key for the successful generation of regionally patterned and functionally mature neural organoids.

To unify our understanding of early neural regionalization, we implement a systematic approach to assess morphogen effects on developing human neural organoids. We supply patterning molecules at multiple time points, concentrations and combinations, and use highly multiplexed single-cell RNA-sequencing (scRNA-seq) with sample barcoding25,26 to assess neural progenitor regionalization after 3 weeks in culture. Analysis of this time point captured a high diversity of developmental stages, ranging from pluripotent stem cells and neuroectodermal states to neural progenitors and neurons. We show that the delivery of sonic hedgehog (SHH), WNT, FGF8, retinoic acid (RA), BMP4 and BMP7 pathway modulators in short pulses over different time windows induces substantial changes in organoid composition. Increasing concentration steps in enlarged treatment windows modulate the proportion of each regional identity within the same tissue. Guided by this analysis, we use combinations of morphogens to steer axial and regional fates in a more precise manner. Our experiments reveal substantial variability across hPS cell lines and neural induction methods. Finally, we show that an SHH morphogen gradient and discontinuous SHH morphogen steps similarly recapitulate DV patterning of the human forebrain. Altogether, our work provides an in-depth survey of morphogen-induced patterning of human neural organoids and serves as a reference to accelerate development of optimized organoid models.

# Results

# A single-cell screening of morphogen patterning conditions in human neural organoids

We established an experimental workflow to systematically test the timing, concentration and combinations of patterning molecules using cell hashing-based multiplexed scRNA-seq. Neural organoids were generated in 96-well plates, where pluripotent stem cells (WTC, H9 and HES3 lines; the latter modified to report the expression of the regional marker NKX2-1) were aggregated into embryoid bodies and cultured in minimal neural induction media (MNIM) to induce neuroectodermal fates (Fig. 1a). Developing organoids were then subjected to a panel of morphogen treatments with varying timing, concentration and combination of the molecules CHIR99021 (CHIR, WNT pathway activator), XAV939 (WNT pathway inhibitor), rh-SHH/CS24II (SHH) and purmorphamine, FGF-8B (FGF8), RA, rhBMP-4 (BMP4), rhBMP-7 (BMP7) and cyclopamine (Extended Data Fig. 1a–d and Supplementary Figs. 1 and 2). In each batch, one condition did not receive any morphogen pathway modulator, but was exposed to the same base media and, therefore, served as control. On day 21, multiple neural organoids of

each condition (Supplementary Fig. 1) were pooled and dissociated into single-cell suspensions, followed by cell hashing with barcoded antibodies25 and processing for single-cell transcriptome sequencing (3′ mRNA, 10x Genomics; Fig. 1b). Altogether, 100,538 single cells from 97 morphogen treatment conditions were analyzed, including untreated organoids (one control condition per 96-well plate or organoid batch).

We integrated the data using reference similarity spectrum (RSS)27 comparison to an early developing human brain cell atlas ref. 28 and embedded the dataset with uniform manifold approximation and projection (UMAP)29 (Fig. 1c–e). Analysis of cluster marker gene expression (Extended Data Fig. 2a–c and Supplementary Table 1) revealed cell identities including diverse CNS progenitors and neurons of telencephalon, diencephalon, retina, hypothalamus, hindbrain and spinal cord domains, as well as neural crest, non-neural ectoderm, mesoderm, endoderm and extraembryonic tissue (Fig. 1e). Further subclustering of CNS neurons revealed different regional identities consistent with the identities observed in CNS progenitors (Fig. 1d). We found that organoid cells from all hPS cell lines predominantly localized to neural clusters in the absence of any morphogen treatment (Fig. 1f), whereas treated organoids generated distinct clusters that resembled neural regions absent in control organoids, such as hindbrain and hypothalamus, as well as other non-neural tissues (Fig. 1g–i).

The single-cell transcriptomic readout allowed quantification of organoid cell-type composition for each morphogen treatment (Fig. 1j). We measured the heterogeneity of each patterning condition using the Shannon diversity index, where lower scores indicate lower cell-type diversity. While few conditions showed relatively homogeneous cell-type compositions (high cyclopamine or late supply of low FGF8), most conditions displayed an array of cellular identities spanning differentiation states between progenitors and neurons patterned to different brain regions (Fig. 1j and Supplementary Table 2). Interestingly, higher morphogen concentrations did not generally promote more homogeneous cell-type composition in the organoids, but instead generated new cell types that incrementally replaced the initial identities across the concentration conditions. Altogether, we provide a single-cell transcriptomic reference of human neural organoid patterning to explore principles of cell fate acquisition in response to extrinsic morphogen exposure.

# Effect of morphogen timing and concentration on regional cell identities in developing neural organoids

To identify effects of each morphogen at the cell-type level, we calculated cluster enrichment/depletion scores for each treatment (Fig. 2a–c, Extended Data Figs. 3a–k and 4a,b and Supplementary Table 3). Most morphogen pathway manipulations resulted in enrichment or depletion of one or more clusters. We observed the most significant changes in cell-type composition in the morphogen concentration experiments, where organoids were exposed to morphogens for a longer time (Fig. 2b). However, a single pulse of certain treatments also showed remarkable effects, such as RA promoting non-neural ectoderm at early time points but retinal and hindbrain progenitors when supplied at later time points (Fig. 2a,c). Interestingly, late and long exposure (days 9–20) of a low concentration $( \mathbf { c } _ { 2 - 3 } )$ of RA promoted the emergence of retinal progenitors, whereas higher concentration of RA progressively enriched for hindbrain and posterior floor plate progenitors (Fig. 2c). In situ hybridization chain reaction (HCR) stainings confirmed the presence of more retinal progenitors $( S F R P 2 ^ { + } )$ at lower RA concentrations and more ventralized and posterior fates (FOXA2+ ) at higher RA concentrations (Fig. 2d and Extended Data Fig. 3l,m).

Inhibition of the WNT pathway (XAV939) at early and intermediate time points (days 0–3, 10–13 and 14–17) led to a significant enrichment in telencephalic progenitors (Fig. 2a and Extended Data Fig. 3a). Activation of the WNT pathway via exposure to CHIR caused strong dorsalization and posteriorization, as shown by the production of neural crest fates and peripheral nervous system neurons

![](images/5c9369d4db7b8262eaa2e3b2998dc113eced4fb7037b07553968831590062b54.jpg)

![](images/eb80b536e6821479ba9dd290457de3a92b244d556577a2668c229665633c573a.jpg)

![](images/762a2b7d2eb73c7b62507795892f2478eb05cefd1b5501a6fa6418899a4aa31b.jpg)  
h

![](images/e52bdb0cf1d52e1ff7665c98daf092c9bfd6ee7984e1eb8f659ea06293c5a587.jpg)  
i

![](images/b4329695cd308539db88eb797a80c7983c38b10f1e01227fea8e02bb00b5aeb7.jpg)  
  
Fig. 1 | A single-cell transcriptomic atlas of human neural organoid patterning. a, Experimental timeline showing morphogen treatment modalities in this study, an overview of the organoid culture protocol used and representative bright-field images at different developmental stages (WTC cell line). Scale bars, $5 0 0 \mu \mathrm { m }$ . A full overview of all experiments performed can be found in Extended Data Fig. 1 and Supplementary Fig. 1. Ndiff $+ / -$ − VA, neural differentiation media with or without vitamin A. b, Overview of the experimental approach to obtain multiplexed scRNA-seq readouts from treated organoids. c, RSS-based UMAP projection of all cells in the dataset, including three hPS cell lines (HES3, H9 and WTC) in different proportions, colored by cluster identity. iPS Brew, StemMACS iPS Brew XF. d, RSS-based UMAP projection of subclustered CNS neurons, showing different regional identities in the same colors as their corresponding progenitors shown in c. P., progenitors. e, Whole-dataset RSS-UMAP projection colored by germ layer, showing off-target cells mostly generated by morphogen treatments. PS cells, pluripotent stem cells; ExE endoderm, extraembryonic endoderm. f, RSS-UMAP projection highlighting untreated (control) cells from each cell line of origin. Cells from morphogen treatment conditions are shown in gray. g, Same projection highlighting cells treated with a single morphogen and control cells. Cells from combined morphogen treatments are colored in gray in the background. h, Voxel maps showing the normalized expression of regional marker genes in the

![](images/d168c87dd3c40b687777f3de1ef0b0fb1ee330208ee91789797ab9540bac0698.jpg)

![](images/5355ddfacccd14514b4977490d9293c4a5f8ea7d408748c301c95226e7fd1467.jpg)

![](images/31410465cfe794c8ff985a77aa7f4b7f04665adf172008d102a8bc7ae784822b.jpg)  
developing human brain dataset published in Braun et al.28. i, Feature plots for representative marker genes (POU5F1, stem cells; TFAP2A, non-neural ectoderm or hindbrain; SOX2, neural stem cells; STMN2, neurons; FOXG1, telencephalon; NKX2-1, ventral telencephalon; VSX2, retina; HOXB2, hindbrain; FOXA2, floor plate). j, Bar plots showing the cell-type composition of each condition for HES3-derived organoids exposed to a single time point, concentration steps and an example subset of combinatorial morphogen treatments. Concentrations are indicated by ${ \bf c } _ { 1 } { - \bf c } _ { 5 }$ and treatment windows by $\mathfrak { t } _ { 0 - 2 1 } ,$ indicating the start and end of morphogen exposure in days. Lines with dots represent timing experiments (single morphogen pulse); the dot represents the time frame when the treatment took place (up is early, down is late). Concentration experiments are represented by progressively taller bars. The shading of the dots and bars in timing and concentration experiments represents the concentration used (darker shading means higher concentration). ‘X’ indicates untreated (control) organoids. Correspondences between controls and experimental conditions are indicated by the tree below the bar plots. On the right, combinatorial experiments (‘Interactions’) are labeled with the AP morphogen (vertical) and the DV morphogen (horizontal); for simplicity, only concentrations are indicated (refer to Supplementary Fig. 1 for timing information) and FGF8 combinations are not shown. PNS, peripheral neural system.

(Fig. 2b and Extended Data Fig. 3b). At the highest concentrations, CHIR additionally guided cells toward non-neural identities such as mesenchyme (Fig. 2b).

BMP4 and BMP7 often display interchangeable roles in neural patterning30; therefore, we tested them in equimolar steps to dissect their roles. Both factors prevented neural specification when supplied in early time windows, consistent with their role in vivo30 (Fig. 2a and Extended Data Fig. 3e,h). When provided on days 0–3, BMP4 led to organoid disintegration, while BMP7 induced a nearly $90 \%$ enrichment in mesenchymal cells (Extended Data Fig. 3h). After day 3, BMP4 induced non-neural ectoderm (NNE) formation and progressively guided toward retina cell fates at later time points (Fig. 2a and Extended Data Fig. 3e). Instead, BMP7 guided cells toward pluripotency, even when added at later time points (Extended Data Fig. 3h). When supplying BMP4 over an extended period of time (days 12–20), increase in concentration led to an increase in the percentage of retinal progenitors, while still producing NNE cells (Fig. 2b and Extended Data Fig. 3f). BMP7 also showed a dose-dependent induction of retinal progenitor fate, although less efficiently than BMP4 (Fig. 2b and Extended Data Fig. 3i). Overall, treatment with both BMP4 and BMP7 generated the same cell types as control organoids, but BMP4 significantly altered their proportions (Fig. 2b and Extended Data Fig. 4h). We calculated differential expression between control, BMP4 and BMP7 conditions (Extended Data Fig. 4i) and found very similar expression patterns in control and BMP7-treated organoids, whereas BMP4-treated cells activated MSX2 and TBX genes, implicated in neural crest development and dorsal neural tube formation31,32. BMP4 also activated the expression of FOXE3 and SAMD11, which are essential for optic cup morphogenesis 33,34 consistent with the promotion of retinal fates.

SHH and FGF8 both induced telencephalic fates when supplied in short pulses at specific time points (Extended Data Figs. 3c,g and 4a,b). FGF8 maintained this activity over a longer time window, while the SHH patterning window was more restricted to earlier time points. Exposing organoids to FGF8 for a longer duration led to depletion of telencephalic fates at later time points (days 12–20), in contrast to enrichment in early time points (days 3–14; Extended Data Figs. 3j,k and Fig. 4a). Late single-pulse SHH exposure favored the production of retinal progenitors together with a slight enrichment in telencephalic identities (Extended Data Fig. 4b). Sustained and progressively higher SHH concentrations induced a transition from telencephalic to hypothalamic progenitors (Extended Data Figs. 3d and 4b,c), consistent with the spatial concentration gradient of SHH in vivo35–37.

We next compared FGF8 and SHH influence on DV and AP patterning within the telencephalon. We calculated DV and AP scores for each cell using marker genes varying along these axes identified from the primary human brain (Extended Data Fig. 4d,e). We observed that SHH had stronger ventralizing and anteriorizing effects than FGF8, generating hypothalamic floor plate cells at the highest concentrations, while

also generating more highly anteriorized telencephalic progenitor cells (Extended Data Fig. 4d–f). This finding is surprising since it has been shown in the mouse that FGF8 is secreted from the anterior neural ridge to promote anteriorization of the developing telencephalon, potentially suggesting a differential role of FGF8 in mouse and human brain patterning38. Interestingly, SHH exposure induced FGF8 expression, but FGF8 treatment did not induce SHH nor FGF8 expression (Extended Data Fig. 4g).

# Morphogen conditions differentially activate transcription factor regulons in developing neural organoids

We next explored how morphogens impact gene regulatory networks underlying human neural organoid development (Fig. 2e and Supplementary Table 4). Using the screening data for the HES3 embryonic stem (ES) cell line, we linked each morphogen treatment to regulons39—a transcription factor and a set of predicted downstream target genes—and assessed regulon specificity by comparing regulon activity across cell types. Notably, some regulons were associated with two or more morphogens, apparent as interconnected nodes in the network graph, such as regulons linked to both SHH and RA (for example, GATA3, GLI1).

We next examined the dependency of regulon activity on morphogen timing and concentration, finding both positive and negative correlations (Fig. 2f–h and Extended Data Fig. 5). While SHH-linked and RA-linked regulons showed wide dependency on both timing and concentration (Fig. 2f and Extended Data Fig. 5a), FGF8-linked regulons showed strong dependence only on concentration (Fig. 2g), and BMP4-linked and BMP7-linked regulons were more dependent on timing than concentration (Extended Data Fig. 5b,c). Regulon associations for BMP7 were weak, not surpassing thresholds (weights above 200).

Notably, this analysis shows that tuning morphogen timing, morphogen concentration or both factors can activate different developmental programs in a targeted manner. For example, SHH-induced activation of the NKX2-1 regulon (key for the formation of the medial ganglionic eminence or MGE) occurred homogeneously across treatment windows but required higher SHH concentrations, while SHH-induced activation of the TCF7L2 regulon (essential for thalamic development) occurred only at later time points and even higher concentrations (Fig. 2f,h). Interestingly, retinal regulons VSX2 and VAX2 were active independent of FGF8 and BMP4 treatment time point and concentration, respectively (Fig. 2g,h and Extended Data Fig. 5b). RA induced FOXA2 regulon activity at early treatment windows with little dependency on RA concentration. Instead, HOX genes were induced by RA in a concentration-dependent manner. HOXB8 and HOXA2 regulons were activated at similar RA concentrations, while HOXB7 was activated with earlier RA exposures (Extended Data Fig. 5a).

Inhibition of the WNT pathway using XAV939 mildly modulated regulon activity in a time-dependent manner, as shown by FOXG1

Fig. 2 | Morphogen timing and concentration determine regional cell identities in developing neural organoids. All results in this figure refer to the hES cell line HES3. a,b, Heat maps showing enrichment/depletion scores for timing (a) and concentration (b) experiments in HES3-derived organoids. The shading of dots and bars on top of the heat map indicates the used dose, and the dots along a line represent the time point of patterning molecule addition. c, Effects of different RA treatment windows (left) and concentration steps (right) on the abundance of retinal and hindbrain progenitors, non-neural ectoderm and posterior floor plate in 21-day-old neural organoids. P values were derived using two-sided Fisher’s exact test with Bonferroni correction. ***P value $< 0 . 0 0 1$ , ** 0.001 < P value $< 0 . 0 1$ . Exact P values can be found in Supplementary Table 3. d, HCR in situ hybridization for SFRP2 (retinal marker gene) and FOXA2 comparing RA treatment conditions c1 and $\mathbf { c } _ { 5 } .$ DAPI, 4′,6-diamidino-2-phenylindole. e, Inferred regulon network for all tested patterning molecules. Each black node represents a morphogen that is connected to a number of associated regulons

(showing correlating activity to morphogen treatment). The size of each regulon node indicates the relative size of the regulon, and the color refers to the cluster where that regulon registers maximum activity (excluding non-neural and undifferentiated clusters). f, Scatterplot of SHH-associated regulon correlation to timing and concentration, showing wide dependency on both variables. g, Scatterplot of FGF8-associated regulon correlation to timing and concentration, showing high dependency on concentration and low dependency on timing. For f and g, οnly regulons with weights above 200 are shown in the plot. h, Summary scatterplot showing how modulating the timing and concentration of each morphogen can be used to activate regulons associated with different cell types. Each panel shows the top regulons associated with each morphogen and how their activity correlates with changes in morphogen timing and concentration. Each regulon is one dot in the plot. Dot size indicates regulon weight and color indicates the cluster that the regulon is most enriched in (that is, the main cell type possibly controlled by that regulon).

![](images/42c8ec05f181a95d1ef6562753c8e2570890ee66139f5de5d7c641a54ac6dcb8.jpg)

![](images/6abdf2080176ad723ff15c7cbc703fc455ea30d653a7c7b56de75358889157e8.jpg)

![](images/64b98cd489bdc9f4040eaecca716ca357ef44e7e70a817e96dfd6fc5a6b7ffbe.jpg)  
c

![](images/4644480f4d39e0b47d94ddfa611245254825c8a0f123b652388a893722d4efd0.jpg)

![](images/175a8539d3d47054a5a54269e64222e28c20371992f811fea3aecd371dbc92ed.jpg)  
d

![](images/791f6ed55206bbd90bf64060c3dc7a58cb155b1eab06b928667b0434cfb0f6df.jpg)

![](images/545fd20626f36b6e122bf1da67142ec4e2dd588edaf43e4a39170db08bd8bc79.jpg)

![](images/49c7b69853f0ca0e2e8017eee74efba4f15f72684f5f98bbb992500c709d96b8.jpg)

![](images/9ca7e0c9223b669f25566994722429788ceeaa7d97ba6433b7ce75ef67f8807d.jpg)

![](images/5ed1cc0c3c13d04caa9069e8b6082fe7b3e9440c83394cffccea17ed29646a69.jpg)  
a

![](images/2f6465473bf3b975be008640b62f820bb1a0267dc30b3dd23a7c88a617c0a8b4.jpg)  
b

![](images/6c23e0d1af71d5bd85c222185051153899d0140bdab771e5ce505fd73954afa5.jpg)

![](images/0036d1e87e9a0dab3621be5e767af0e1d9468b81b4bc0e178bfebf63108beca0.jpg)

![](images/fb66465fe454e105d5281a79b49a31bc44d1d00bd35fcc269ed2c520cf934582.jpg)

![](images/a23cdb4657e54cf4fb94c82bfb6b9453baf5fb04d1a8147d4c2be577de4f6cee.jpg)

![](images/ed6441c37d8768bf3f43c907c7da0cee7c663ee7b7bcf9f48a5657110d21461c.jpg)

![](images/3b71ca5aa782c4406a93bb9462584579b193e9512772a106a335367a4439e22d.jpg)  
Fig. 3 | Morphogen combinations regulate neural cell fates. All results in this figure refer to the hES cell line HES3. a, Pie charts showing cell-type composition of each condition of the morphogen treatment panel in HES3-derived organoids. $\mathbf { c } _ { 5 }$ and c1 refer to the highest and lowest concentration, respectively, used for the corresponding morphogens, consistent with previous experiments. Each condition has a coordinate indicated in the lower-right corner. b, Pie charts of cell-type composition for treatment conditions A1–C1 and A4–C4 supplemented with FGF8 (indicated as ‘+F’ in the coordinate name). Cell-type names and color correspondence for a and b are indicated at the bottom and right of the panels. dienc. prog., diencephalic progenitors. c, Quantification of MMD distance between each morphogen treatment and its equivalent with FGF8 in addition. The colors of each dot represent the morphogens and concentrations that make up the treatment, and stay consistent through с–e and g. d, Quantification of MMD distances between each morphogen treatment   
and their respective combination. Smaller MMD distances between two conditions imply more similarity. e, Non-negative least squares (NNLS) residuals are used to measure deviation from a hypothetical additive effect of the two composing morphogens. Quantification of NNLS residuals is used to measure deviation from a hypothetical additive effect of the two composing morphogens. Higher values indicate non-linearity, non-additive effects between two morphogens. f, Dot plot summarizing the most substantial variations in cell-type proportions for treatment with different doses of XAV939 and SHH, both alone and in combination, versus their control condition (no morphogens). g, Bar plots showing regulon activation relative to control in selected conditions where interactive effects were detected. Dashed lines represent the expected regulon activity in case of additive effects. The colors of circles in the baseline represent the morphogen condition according to the colors shown at the bottom of c.

and POU3F3 correlating with early exposure and EMX2, ARX and BARHL1 regulons correlating with late exposure times, respectively (Extended Data Fig. 5d). In contrast, WNT pathway activation using CHIR showed a clear dependency on morphogen concentration. Most CHIR-associated regulons were related to neurogenesis and showed negative correlation to CHIR concentration, indicating a possible suppression of neural fates. Consistently, regulons positively correlated with CHIR concentration were associated with alternative non-neural programs like neural crest differentiation (for example, SOX10; Extended Data Fig. 5e).

These analyses demonstrate that modulating morphogen timing and concentration can selectively modulate distinct subsets of morphogen-associated regulons that drive emergence of distinct cell fates.

# A combinatorial patterning screening reveals morphogen interactions

To probe relevant morphogen combinations, we selected timing and concentration conditions and designed a combination scheme to reach most domains of the CNS (Fig. 3a). XAV939, RA and CHIR were used to pattern along the AP axis, whereas cyclopamine and SHH were applied to modulate along the DV axis. We designed additional conditions including FGF8 together with other morphogens that may generate anterior neural ridge or midbrain–hindbrain boundary domains (Fig. 3b). In addition, we performed this experiment with two different hPS cell lines: HES3 (human embryonic stem (hES) cell, XX karyotype) and WTC (human induced pluripotent stem (hiPS) cell, XY karyotype). We note that these experiments are performed in MNIM without dual SMAD inhibition.

Different morphogen combinations displayed varying degrees of consistency across the two cell lines. Treatments including CHIR consistently induced non-neural fates. RA consistently induced the posterior floor plate in both cell lines, although WTC also produced hindbrain and retinal progenitors in low SHH signaling conditions (Fig. 3a and Extended Data Fig. 6a). XAV939 anteriorized WTC organoids, as shown by abundant telencephalic progenitors (Extended Data Fig. 6a). However, HES3 organoids responded to XAV939 treatments by increasing non-neural ectoderm and neural crest-derived fates (Fig. 3a). The addition of FGF8 to XAV939-treated organoids enriched for neural and undifferentiated states in HES3 (Fig. 3b), but no significant changes occurred in WTC organoids (Extended Data Fig. 6b). Meanwhile, treatment of HES3 organoids with FGF8 and RA notably increased the fraction of retinal progenitors (Fig. 3b). In WTC organoids, retinal progenitors were already abundant with RA treatment alone, and the addition of FGF8 turned them into hindbrain progenitors (Extended Data Fig. 6b).

To better understand the contribution of each morphogen to cell-type compositions in each cell line, we summarized each sample based on treatment and cell line (Methods; pseudo-bulk analysis of conditions) and projected them in a three-dimensional principal component analysis (PCA) space. We then measured maximum mean discrepancy (MMD) values between conditions with FGF8 and their equivalents without FGF8, as a measure of FGF8’s effects on the preexisting conditions (Fig. 3c and Extended Data Fig. 6c). We found that FGF8 induced the largest effects on cell-type composition when applied over the XAV939 $\mathbf { c } _ { 5 }$ condition in the hES cell line HES3 (Fig. 3c), depleting the non-neural ectoderm and neural crest-related fates in favor of neural identities like neuroectoderm, neuroepithelium and telencephalic progenitors (Fig. 3a, panel B1, versus Fig. 3b, panel $\mathsf { B } 1 + \mathsf { F } )$ ). While XAV939 treatments seemed more sensitive to FGF8 treatment in HES3 (Fig. 3c), RA treatments were most influenced by the addition of FGF8 in the iPS cell line WTC (Extended Data Fig. 6c).

We also compared all combinations of two morphogens to each of the corresponding single morphogen treatments and calculated MMD distances between them (Fig. 3d and Extended Data Fig. 6d). A small distance between a single morphogen treatment and its combination with another morphogen indicates a strong influence of that morphogen on the combination phenotype. In HES3, we observed similar MMD distances between all single morphogens and their pair-wise combinations (Fig. 3d), indicating an overall comparable contribution of both morphogens regardless of which morphogen was added first to the media. In WTC organoids, the timing of morphogen addition did not strongly affect the resulting cell-type composition either, but MMD distances were quite variable. The effects of SHH activation were stronger than WNT inhibition (XAV939), but weaker than WNT activation (CHIR), while RA was the dominating morphogen when combined with SHH modulation (Extended Data Fig. 6d). The different cell-type composition outcomes we observed across cell lines were not due to differences in underlying regulon activation under basal culture conditions (Extended Data Fig. 6h).

To unveil possible morphogen interactions, we then measured how much a certain morphogen combination would diverge from the expected additive effects of the two separated morphogens, using non-negative least square residuals as a metric of non-linearity.

In HES3, WNT inhibition and SHH activation also displayed interactive effects (Fig. 3e–g). XAV939 treatment (WNT inhibition) alone promoted diencephalic, neural crest and non-neuroectodermal fates in a dose-dependent manner, while SHH treatment alone induced progressive ventralization of anterior forebrain tissue, as previously described40. A combination of XAV939 and SHH showed synergistic effects leading to a higher proportion of non-neural ectodermal cells (Fig. 3f).

In WTC, we found that the balance between hindbrain progenitors and posterior floor plate is regulated by RA, FGF8 and SHH

(Extended Data Fig. 6e–g). Organoids treated with RA alone generated a majority of posterior floor plate progenitors $( 5 3 \% )$ and a smaller proportion of hindbrain progenitors $( 1 9 . 5 \% )$ . Higher SHH concentrations combined with RA increased the proportion of posterior floor plate progenitors $69 \%$ with ${ \mathrm { S H H C } } _ { 1 } ,$ $8 7 . 8 \%$ with ${ \sf S H H c } _ { 5 } )$ and depleted hindbrain progenitors. Including FGF8 shifted the balance of regional fates back toward hindbrain progenitors (Extended Data Fig. 6f), a finding that is consistent with the role of FGF8 at the midbrain– hindbrain boundary41.

# hPS cell lines and neural induction method impact patterning outcome

hPS cell lines present distinct genetic and epigenetic properties that affect their differentiation potential and lead to biases in neural organoid regional development4,42. Multiple methods exist to induce neural development from multipotent embryoid bodies, including dual SMAD inhibition43 and MNIM9 . Our patterning condition screen revealed variable organoid composition across hPS cell lines in the absence of morphogens (Extended Data Fig. 7a–f) and between neural induction methods, in this case only in the presence of patterning molecules (data not shown). We analyzed multiple culture variables and noted that, in MNIM without morphogens, the date of aggregation was the main factor correlating with changes in organoid composition (Extended Data Fig. 7b–f). When treated with increasing BMP4, BMP7 and FGF8 concentrations, each morphogen displayed variable consistency across hPS cell lines (Extended Data Fig. 7g–j).

To systematically assess the impact of these variables on patterning outcomes, we designed a patterning reproducibility screen (Fig. 4a–g and Extended Data Figs. 8 and 9) where 12 morphogen treatments were replicated using four hPS cell lines: H9 (hES cell, XX), H1 (hES cell, XY), WIBJ2 (hiPS cell, XX) and WTC (hiPS cell, XY). Each treatment was tested using two neural induction approaches and two technical batches (192 samples, 209,902 cells; Methods).

Data were integrated using ${ \mathsf { R S S } } ^ { 2 7 }$ -based comparison to an early developing human brain cell atlas28 and embedded with UMAP29 (Fig. 4b,c,e–g and Extended Data Fig. 8a,b). Cluster marker gene expression (Extended Data Fig. ${ \mathsf { 8 c } } { \mathsf { - e } }$ and Supplementary Table 5) revealed cell identities corresponding to diverse CNS progenitors and neurons of the telencephalon, diencephalon, retina, hypothalamus, hindbrain and spinal cord domains, as well as midbrain progenitors and subpopulations of hypothalamic, cortical and spinal cord-derived neurons, which were predominantly generated under dual SMAD background conditions (Fig. 4b,c). We observed a higher ratio of neurons in dual SMAD conditions (Extended Data Fig. 9c), suggesting that dual SMAD inhibition promotes stronger neural fate acquisition and maturation. To validate cell-type annotation and assess which primary cell types or states were generated, we mapped organoid data to the single-cell transcriptomic atlas of the developing human brain28 (Extended Data Fig. 8f–h) and integrated human organoid atlas24 (Extended Data Fig. 9e,f). We analyzed normalized presence scores in both control and morphogen-treated conditions, revealing expansion of diverse reference cells generated after morphogen administration (including increased proportions of hypothalamus, midbrain, medulla, pons and cortex identities). We note that brain regions such as the cerebellum and the dorsal midbrain were still underrepresented in these conditions (Extended Data Fig. 8g,h), indicating more specialized protocols, using sequential and/or combinatorial patterning approaches are needed44,45.

We observed a remarkable degree of reproducibility between experimental batches for most conditions (Fig. 4d and Extended Data Fig. 9a), but the different Neural Induction Media (NIM) clearly generated different cell populations (Fig. 4e). Some cell types were predominantly produced by particular hPS cell lines (Fig. 4f). In the absence of morphogens, MNIM treatment led to more similar outcomes across lines in comparison to dual SMAD inhibition

![](images/de68b154fd9c68c18045c85d149ebfcab21fd2aeda9770009fd13695136a22b9.jpg)  
a

![](images/3bf6f64678c5c6616d1904e7984d54e7a4bfef21213e4c20569b613329b0fc6a.jpg)  
1 Telencephalic progenitors   
Retinal progenitors2   
Cortical hem/diencephalon3   
4Hypothalamicproger   
Hypothalamic proge5Midbrainprogenitors  
  
  
7 Hindbrain progenitors

8 Spinal cord progenitors

9 PNS neurons

10 Neuroectoderm/-epithelium

11 CNS neurons

12 Non-neurectodermal tissues

13 Neural crest

![](images/132aae70fe3e1192fe7502a8972ce683cf34f9ab6e7ee35cedc105038542fc9f.jpg)  
c

![](images/25e617471a48638f47b8c92219cec11ab2138e0d4c8044e4aaa50b06cb5d0fa4.jpg)

![](images/0f58e8365c1a5f066e99bf3396580c747f6739bb9a5267a54a7e05fe9c4bb14f.jpg)

![](images/736b66a17c8c44d18593bc128d289156698613c103183d8c53f9b879e0423a22.jpg)

![](images/18748b63872ead56ec95b93f92b42752fea7e914101c9cc4dc90cadbcdd84dd7.jpg)  
f

![](images/ab33b53071b7353a1141061f189082063d90d6753a7b1138f75fdced40dff41f.jpg)  
g

![](images/d94cf1df27a9b7995f9bf73af8b25659cb669a529077b9409a322c371df7003f.jpg)

![](images/ef9735a266a29d87fc150f71fe12fe352e97e162960e034c9fb85c2a6dd6f408.jpg)

![](images/5394176f895c8ee562df9d54e836349b62d0f252b3c83d0890b7b70322b8df4d.jpg)

![](images/018387ef54d192f5dbaecf2fe97c3c0ea73414afa34d97bcbb590ab38349a067.jpg)

![](images/f7f985dd2a67ad8a5fa69783f718b1592df2182258cb2a00857db52da7b9c874.jpg)  
k

![](images/c7b37003e06a6f200bd7acd9e44303dcd65aa0756fb1bc43debeb5a47dcf509a.jpg)

![](images/0b6c0a3a6eeb44af56eaa3021796d6aa9cd1ca51968cfef2176025344bf83fac.jpg)

l   
Fig. 4 | Morphogen patterning outcome is influenced by PS cell line and NIM.   
![](images/9d66da30671bb98515f0437ac452a52bd168d38b8824d3dfda119828d53a9155.jpg)  
a, Experimental timeline showing morphogen treatment modalities in this study, an overview of the organoid culture protocol used and technical parameters that were tested. b, RSS-based UMAP projection of all cells in the dataset, including four cell lines (H1, H9, WIBJ2 and WTC), colored by cluster identity. c, RSS-based UMAP projection of subclustered CNS neurons, showing different regional identities. d, Stacked bar plots, showing the cell-type composition of each condition for H9-derived organoids, split by experimental batches. Concentrations are indicated by ${ \bf c } _ { 1 } – { \bf c } _ { 5 } .$ Cell-type color codes are identical to b. e, RSS-based UMAP projection of all cells in the dataset, colored by neural induction method. f, RSS-based UMAP projection of all cells in the dataset, colored by cell line. g, RSS-UMAP projection highlighting untreated (control) cells from each cell line of origin, split by neural induction method. Cells from morphogen treatment conditions are shown behind in gray. h, Box plots showing the distribution of KLD scores between experimental batches. Each dot represents a distance between experimental batches for each tested morphogen treatment and the indicated cell line. $n = 2 4$ for each category. KLD,   
Kullback–Leibler divergence. i, Box plots showing pair-wise distances between pairs of conditions derived from different hPS cell lines exposed to the same morphogen treatment and neural induction method. Each dot represents a distance between two cell lines when receiving the same morphogen treatment and undergoing the same neural induction method. $n = 3 2 6$ for each category. j, Box plots showing distribution of KLD scores between cell lines under the same treatment conditions. Each dot represents a distance between a pair of cell lines receiving the indicated morphogen treatment. $n = 2 8$ for each category. For the box plots in h–j, the center line indicates the median, the box limits show the lower and upper quartiles, and the whiskers extend to 1.5 times the interquartile range from the quartiles. k, UMAP projection of summarized experiments, with each sample colored by treatment condition (left), cell line of origin (center) and neural induction method (right). Each dot represents one pool of three organoids from the same line that were exposed to a certain morphogen treatment in each experiment/batch. Bold strokes around dots highlight the control samples. l, Scatterplot showing aggregated location of control and treatment conditions along the DV (vertical) and AP (horizontal) axes.

(Fig. 4g). We next performed a quantitative analysis of organoid reproducibility using three different distance metrics (Kullback– Leibler divergence, MMD and E-distance). While joint analysis of both induction methods revealed similar reproducibility scores across all cell lines (Fig. 4h and Extended Data Fig. 8i), we could confirm a tendency for increased variability across all conditions in organoids exposed to dual SMAD inhibition (Fig. 4i and Extended Data Fig. 8j). We noted a few outlier conditions in MNIM, corresponding to CHIR conditions that generated off-target cell states (Fig. 4i,j, Extended Data Fig. 9b and Supplementary Table 6). Overall, higher morphogen concentration conditions exhibited reduced variability across cell lines (Fig. 4j). When summarizing heterogeneity across condition, cell line and replicate experiments, we observed a pronounced segregation of morphogen conditions, neural induction methods and hPS cell lines (Fig. 4k). Analysis of variability across screens (by comparing common conditions in the common hPS cell lines H9 and WTC) confirmed overall correlation of organoid composition (Extended Data Fig. 9d).

To compare the effects of morphogens on DV and AP axes across cell lines, we calculated DV and AP scores for neural progenitors in each condition using a regularized linear model, trained on the radial glia of the human developing brain cell atlas28 (Methods). Subsequently, for each treatment condition and cell line, the average coordinates in AP–DV axes were calculated and visualized as a scatterplot (Fig. 4l). We observed that high concentration of SHH and RA produced similar effects across cell lines under both MNIM and dual SMAD inhibition conditions. In contrast, early CHIR timing consistently shifted all cell lines in ventral and posterior directions under dual SMAD inhibition, whereas cell lines showed inconsistent effects under MNIM. Conditions with weak patterning effects—including FGF8 at both concentrations and SHH and CHIR at low concentrations—failed to demonstrate consistent shifts in AP–DV axis coordinates across cell lines. We observed substantial differences in patterning outcome between MNIM and dual SMAD inhibition: Generally, dual SMAD inhibition conditions produced more dorsal neural progenitors than MNIM. Additionally, while MNIM control conditions consistently generated anterior neural progenitors, dual SMAD inhibition control conditions showed marked line-to-line variability: H9-derived progenitors were found dorsally and anteriorly, H1-derived and WIBJ2-derived progenitors were found ventrally and anteriorly, and WTC-derived progenitors were found posteriorly. This observation indicates that dual SMAD inhibition promotes stringent neural fate acquisition but makes the resulting patterning outcome more susceptible to hPS cell line variability than MNIM.

# Assessing reproducibility across cell lines and NIM at the regulon level

Our early sampling time point (21 days) allowed us to study the activation of individual regulons responsible for early nervous system regionalization at the single-cell level. We first inferred a global regulatory network for each neural induction method (Methods). We then examined the dependency of regulon activity on morphogen concentration across cell lines separately for MNIM and dual SMAD inhibition-based neural induction methods (Fig. 5a). For each morphogen–transcription factor pair, we assessed the consistency of the correlation between regulon activity and morphogen concentration across hPS cell lines (Methods). Among the regulons that exhibited consistent activity across cell lines were well-known patterning regulators such as HOXB3, a cervical HOX gene activated by RA, and HOXC6, a thoracic HOX gene activated by CHIR. Notably, the activity of the GLI3 regulon was consistently reduced across all cell lines in response to SHH, consistent with previous studies about the role of GLI3 in DV human brain patterning46 Interestingly, FOXG1, RFX2 and POU3F2 were among the most variable regulons in response to CHIR, SHH and RA, respectively, both across hPS cell lines and neural induction methods (Fig. 5b).

Overall, morphogen effects on different cell lines always followed the same directionality within the same neural induction method. However, we did observe some regulons with opposite responses in MNIM versus dual SMAD inhibition. This was most obvious under CHIR treatment, where HOX regulons were activated in dual SMAD conditions but downregulated in MNIM (Fig. 5c).

RA and FGF8 showed the highest consistency across neural induction methods. FGF8-associated regulons, mostly related to retinal and telencephalic development, showed mild dependency on FGF8 concentration across lines and induction methods. Under RA treatment, HOX regulons were the most consistently activated across induction methods and hPS cell lines. We observed a set of regulons that was consistently downregulated by RA in MNIM conditions but remained largely unaffected in dual SMAD inhibition media. These regulons were mostly associated with neuronal and neural crest fates. A set of retinal development regulons (POU5F1, YBX1, HMGA1) could only be modulated by RA in dual SMAD conditions. Notably, FOXG1 and POU3F2 displayed divergent behaviors in response to RA in the two different media. RA treatment induced consistent effects across hPS cell lines; only H9 in MNIM showed many divergent regulons (Fig. 5c).

In SHH treatments, PAX6 and GLI3 downregulation was consistent across hPS cell lines and neural induction methods. However, some regulons showed drastic differences in behavior. For example, HOXB3 was strongly downregulated in dual SMAD conditions but not affected in MNIM. Conversely, SOX6 was only downregulated in MNIM conditions. Overall, many key patterning regulons associated with SHH treatments (OTP, ARX, FOXP2 or TCF7L2) showed widely variable responses across lines and neural induction methods (Fig. 5c).

When comparing hiPS and hES cell-derived organoids, we did not detect any notable difference, as well as when comparing across karyotypes (XX versus XY).

The collective evidence presented here demonstrates that the regulon activity changes in response to patterning molecules have consistent directionality across cell lines, but are highly dependent on the neural induction approach.

# Morphogen gradation influences DV forebrain proportion

Morphogen gradients form boundaries and organizing centers, which in turn influence region proportion during brain development3 . We used two approaches to test if graded change in morphogen exposure can control the proportion of dorsal and ventral telencephalon cells within complex human neural tissues (Fig. 6a,b and Extended Data Fig. 10). In the first approach, we use a two-input microfluidic tree gradient generator, which has previously been used for AP neural tube specification (Microfluidic STem cell Regionalization or MiSTR)47, to introduce a DV gradient. Here, a three-dimensional sheet of developing neural tissue received a gradient of SHH agonist and WNT antagonist molecules (Fig. 6b). In a second approach, we exposed neural organoids to discrete concentrations of the same agonists representing different locations of the gradient, including a control condition not exposed to patterning molecules (Fig. 6b and Supplementary Table 7). Both culture settings used dual SMAD inhibition for neural induction. After 21 days in culture, we collected MiSTR tissue and neural organoids to perform scRNA-seq, using cell hashing to track the MiSTR segment and organoid condition (Fig. 6b). In both datasets, we observed marked differences in the expression of DV patterning genes across segments (Extended Data Fig. 10a,b and Supplementary Table 8). Datasets were merged and integrated using Harmony, RPCA, CCA and CSS, with all integrations yielding a strong overlap between the two approaches (Extended Data Fig. 10c). We note an exceptional $F O X A 2 +$ floor plate cluster, which was enriched in organoids treated with high doses of SHH (Fig. 6c–e and Extended Data Fig. 10c).

Similar cluster compositions were observed using both approaches, although with different proportions, and organoids contained more ventral regions than the tissue patterned with a

![](images/fa5fe5df0741963b56adb3d286f3482b320a8440d85ec2ec40d136da7205a008.jpg)

![](images/038ed624c1bae34225b3e449c8828a861960211b0ee3fa418369778d3678e27a.jpg)

![](images/76d5ac7c8f32d8b4bc712e8f6b7fe89473320eb9c520b185e11b8c83dd11d061.jpg)  
b

![](images/0d535dff9fab039f029c7d7bb5dbb0d779eb96946796858efd0798b23c04971b.jpg)  
  
Fig. 5 | Variable and consistent regulons across hPS cell lines and NIM. a, Inferred regulon network for tested patterning molecules for MNIM (left) and dual SMAD inhibition (right) neural induction approaches. Each black node represents a morphogen that is connected to a number of associated regulons (showing correlating activity to morphogen treatment). Color of edges represents correlation of regulon activity with morphogen concentration for the H9 cell line. b, Examples of regulon activity in each cell line and morphogen condition for regulons, consistent and inconsistent across cell lines. Beige wells   
indicate that regulon activity was not inferred for the stated condition. This is because some conditions are represented mostly by non-neural ectodermderived tissues, which were excluded for regulon analysis. c, Heat map representing the correlation of regulon activity with morphogen concentrations for each cell line for regulons in MNIM and dual SMAD inhibition media. The color panel on the bottom refers to the cell type where that regulon registers maximum activity (excluding non-neural and undifferentiated clusters). Gray wells indicate that regulon was not inferred for the stated neural induction approach.

microfluidic gradient (Fig. 6f). Low SHH regions in the MiSTR tissue produced cortical/lateral ganglionic eminence (Ctx/LGE) progenitors and neurons, whereas the lowest concentration of SHH in the organoids induced more ventral fates, including MGE progenitors and MGE-derived interneurons (FOXG1+, NKX2-1+). While increasing SHH concentrations induced mainly MGE fates in the MiSTR, high SHH induced a combination of hypothalamic fates (FOXG1−, NKX2-1+) and diencephalic floor plate fates (FOXA2+) in the organoids (Fig. 6g,h).

Forebrain axial scoring and ranking (FBaxis_rank) revealed a continuity of the axial domains generated in each of the settings, with MiSTR tissue cells dominated by telencephalic DV fates and organoid cells dominated by diencephalic ventral fates (Fig. 6i and Extended Data Fig. 10d). Immunostaining and HCR in situ hybridization confirmed these findings: while organoids displayed NKX2-1 expression in all conditions, including control (Fig. 6j,k), MiSTR tissue showed restricted NKX2-1 expression in the segments with higher SHH exposure (Fig. 6l; sections C–E).

We speculated that these differences could be due to differences in morphogen availability in a flowing microfluidic polydimethylsiloxane (PDMS) chamber versus a plate setting with intermittent media change. To test this hypothesis and find out whether ventralization

was generally stronger in organoids, we sampled MiSTR tissue and neural organoids on day 9 of the protocol and integrated the data again using multiple methods (Extended Data Fig. 10g,h). This earlier time point showed the emergence of equivalent regional cell types (Extended Data Fig. 10g). However, while MiSTR segment identities ranged from cortical-PSB-LGE progenitors to hypothalamic progenitors, organoids receiving intermediate amounts of SHH directly jumped to hypothalamic-like signatures (Extended Data Fig. 10i–k). When we scored the positioning of each system in the DV forebrain axis, we confirmed that the MiSTR setup produced much more medial identities with gradual step changes, whereas organoids displayed drastically dorsal or ventral identities depending on whether they surpassed specific SHH concentrations (Extended Data Fig. 10l–n). This rules out the possibility that SHH concentrations are generally lower in the MiSTR setup due to PDMS absorbance.

To investigate these differences in patterning dynamics between the two systems, we performed live fluorescence imaging of NKX2- 1:GFP organoids and MiSTR tissue growing in high SHH conditions. Interestingly, NKX2-1-driven fluorescence48 emerged at very localized areas in organoids under ‘D’ conditions, despite nonlocalized exposure to SHH; and these foci gradually spread (Fig. 6m).

![](images/f18fd18ce91dfb3d9dc456ce8709516d036efeb7bf946b2bac6fb02e8dadc652.jpg)  
a

![](images/e284f8fb6acd011f2d5f5c31a8a8c5bf6456ee3914197d59e149f07828c93de2.jpg)  
b

![](images/a2535b5008e517287de87738081b67bfae06cb8d7fe30567d271815afabd5fd3.jpg)

![](images/6b3b1e10bc550823525bfd1928897d50e1662708e95128b72e3b39c3522cade0.jpg)

![](images/ad809303f847358db953ead718815388644bfeda51460bcb43e861a5e2599913.jpg)

![](images/73968109e0bfdbf34d64cf4ac2d7de0d9c6854ba249ba6f74b2add936cfd820a.jpg)

![](images/a423831ae3c9612a7c4c23e1d0b356120656cd2318e922751becf5a86e886e93.jpg)  
f

![](images/a47b60b61d0135bf16543f9fc016a41c5028fab8e922030bba822f9a972393e9.jpg)  
g

![](images/a77d6d808bfdeac03619300a2a74be5578aef75df4bd203f75b2ae494cfd3fb4.jpg)  
h

![](images/0401ca3be6dd7508d7f24f374ece30b7594c652cfd08afbebbe68dce777dea88.jpg)

![](images/87b423ea0b70bace663876dd257fb6cfd0b9b427a2233e722caaebe5d9c53249.jpg)  
j

![](images/2b87ac3441d20f24658edff91fbb2e1f24bbcd63c27f6bc54ff737a65689ff61.jpg)  
k

![](images/bb9bc5ad2104eb8a32454b34ac32625c2b14cf789c5410d1d5917b9dc1f23f6d.jpg)  
l

![](images/b6de64695f667719947eca25d69d63abf8d461827c0248362d3e02f5d24c90b2.jpg)  
m   
Fig. 6 | Morphogen gradients and discontinuous morphogen steps similarly recapitulate DV patterning of the human forebrain. a, Overview of DV patterning of the developing forebrain and the corresponding regions and marker genes expressed in each of them. Different AP sections of a 5–6-week-old human embryo and their patterning profiles are depicted in a’ (telencephalic, FOXG1+, anterior) and a’’ (hypothalamic, $N K X 2 . 1 +$ , posterior). PCW, post-conception week. b, Simplified schematic of the microfluidic gradient tree (MiSTR) and the 96-well setup (organoids) used for treating developing neural tissue with increasing concentrations of SHH. Bottom, culture protocol for both experimental setups. iB, iPS Brew; SB, SB431542; Nog, Noggin; DIV, days in vitro. c–e, UMAP projection of Harmony-integrated scRNA-seq data from MiSTR and organoid experiments (both using the hES cell line H9), colored by cluster (c), experimental setup (d) and section of origin (e). PSB, pallial–subpallial boundary; LGE, lateral ganglionic eminence; MGE, medial ganglionic eminence; PoA, preoptic area. f, Cell-type composition of all aggregated segments from each experimental setup. g,h, Cell-type composition of each segment from MiSTR tissues (g) and separately patterned organoids (h). i, Forebrain axis score ranking of cells from each experimental setup, representing shifts from anterodorsal identities   
(higher ranks) toward posterior–ventral identities (lower ranks). For each of them: left, ridge plot showing distribution of cells along FBaxis_rank values; middle, jitter plot showing the distribution of each progenitor type along the FBaxis ranking (most dorsal cells at the top, most ventral cells at the bottom); right, same jitter plot showing separately each MiSTR segment and organoid condition. j,k, HCR stainings of organoids patterned with increasing concentrations of SHH, purmorphamine (PM) and XAV939. Endogenous NKX2.1-GFP protein is shown in green, while FOXA2 (j) and FOXG1 (k) mRNA levels are shown in magenta. Images are representative of four organoids from each condition cultured simultaneously. l, Example immunohistochemistry staining of MiSTR neural tissue exposed to a continuous morphogen gradient. Orientation of the tissue is shown with a–e, indicating each subsection. Scale bar, $2 5 0 \mu \mathrm { m }$ . Four MiSTR tissues from similar culture conditions (slight variations in SHH and PM concentrations) were stained and showed similar compartmentalization of NKX2-1 expression. m, Still images from long-term light-sheet imaging of organoids containing the NKX2.1:GFP reporter showing focal induction and spreading of ventral domains. Images are representative of five organoids cultured simultaneously using the concentration of SHH, PM and XAV9393 corresponding to condition D.

Meanwhile, rectangular monolayer cultures resembling segment D of the MiSTR setup showed homogeneous, low expression levels of NKX2.1-GFP on day 5 that progressively increased in a simultaneous manner across the tissue (Extended Data Fig. 10f). Altogether, these data suggest a feed-forward mechanism that reinforces neural organoid response to SHH signaling, possibly facilitated by a higher number of neighboring cells in comparison to pseudo-monolayer (2.5D) cultures.

# Discussion

We provide a systematic evaluation of timing-dependent and concentration-dependent effects of morphogen signaling on developing human neural organoids. Our screen delimits competence windows for SHH, FGF8, RA, BMP4/BMP7 and WNT pathway modulators, demonstrating that cell fate decisions can be controlled through morphogen timing and dosage. For example, SHH and RA enriched different regional fates at low-versus-high concentrations compared to untreated organoids. We identified new morphogen synergies beyond those known to cooperatively pattern the neural tube. RA stimulated posterior floor plate formation with $\mathsf { S H H } ^ { 4 9 - 5 3 }$ or hindbrain progenitors with FGF8, consistent with established roles in hindbrain specification2,3 . Further, we found that WNT inhibition (XAV939) combined with SHH activation increases non-neural ectoderm, an effect also seen for early activation of WNT (CHIR). Interestingly, this effect was observable only without dual SMAD inhibition, highlighting how neural induction methods influence morphogen responses.

Our systematic analysis addresses hPS cell line and protocol variability at the cell-type and regulon level. Unlike previous studies that sample later developmental time points and focus on neuronal populations54–56, we harvested organoids at an early time point (day 21) to capture neuroepithelial populations through patterned progenitors. This approach enabled measurement of patterning regulon activity during regionalization events, providing a unique developmental snapshot complementing existing resources. Our data also open up numerous possibilities for computational modeling and prediction of patterning outcomes57. While we found no generalizable rules for hPS cell line variability, our data identify specific regulons and cell types requiring optimization for reproducible patterning. The inconsistency likely reflects genetic or epigenetic differences affecting baseline expression and signaling pathway susceptibility42,58–60. Neural induction methods substantially impact regionalization outcomes: dual SMAD inhibition produces predominantly CNS fates with higher variability, while MNIM generates diverse neuroectodermal and non-neuroectodermal tissues with greater reproducibility. Our systematic analysis of batch-to-batch variability yielded consistent results with experimental batches separated by only 2 weeks. This aligns with findings from our patterning condition screen, where longer time intervals between experiments correlated with increased variability. We hypothesize that reagent degradation and changing hPS cell states contribute to this time-dependent variability.

Our MiSTR-versus-organoid comparison highlights the importance of tissue architecture in morphogen responses. The MiSTR model’s elongated neural tube-like structure produces milder ventralization likely through lateral inhibitory mechanisms, while organoids enable study of self-organizing interactions where locally secreted morphogens may amplify patterning signals. Both systems generated composite tissues with multiple regional identities corresponding to spatially adjacent brain regions, suggesting intrinsic self-organizing responses create relevant boundaries even under uniform conditions. Higher morphogen concentrations increased organoid homogeneity, although regions responding to lower concentrations remain difficult to reproduce. The prevalence of multiregional organoids indicates that gradient formation likely establishes regional domains, as confirmed by our microfluidic gradient experiments showing compositional shifts along concentration axes.

Several important limitations should be considered when interpreting these findings. Line-to-line differences and batch variation contribute substantially to organoid outcome variability, highlighting the need for standardized experimental documentation to enable proper cross-study comparisons. Our use of multiple molecules targeting individual pathways (for example, SHH/purmorphamine, BMP4/ BMP7) may confound pathway-specific interpretations but provides valuable information for assessing relative molecule potency and protocol optimization. Organoid seeding cell number and size at treatment initiation impact patterning by influencing morphogen accessibility, cell density and signaling gradient establishment, variables that should be systematically tested in future studies. Our analysis focuses on cell composition and gene expression rather than morphology and spatial arrangement. However, the location of a cell within a three-dimensional structure may impact its patterning outcome due to concentration gradients and mechanical constraints. This spatial factor possibly contributed to the regional heterogeneity observed within organoids treated with the same patterning molecules. Finally, media change timing may disrupt endogenous patterning gradients, and our day-21 time point, although representing a compromise for capturing patterning events with robust cell identification, may miss critical earlier specification or later refinement processes that longitudinal analysis could reveal.

Despite these limitations, this work, together with recent work on later stages of neural organoids45,55, provides an integrated resource for morphogen-induced neural regionalization in vitro, demonstrating that systematic screens with single-cell readouts offer powerful approaches for protocol optimization and understanding the effect of morphogen pathway modulations on brain organoid patterning. Future studies incorporating later time points, additional signaling pathways and more sophisticated culture systems and readout modalities (for example, epigenomics) will further advance our ability to model human brain development in vitro.

# Online content

Any methods, additional references, Nature Portfolio reporting summaries, source data, extended data, supplementary information, acknowledgements, peer review information; details of author contributions and competing interests; and statements of data and code availability are available at https://doi.org/10.1038/s41592-025-02927-5.

# References

1. Sagner, A. & Briscoe, J. Morphogen interpretation: concentration, time, competence, and signaling dynamics. Wiley Interdiscip. Rev. Dev. Biol. 6, e271 (2017).   
2. Puelles, E., Puelles, L. & Echevarria, D. in The Mouse Nervous System (eds Watson, C.) 2–18 (Academic Press, 2012).   
3. Kiecker, C. & Lumsden, A. The role of organizers in patterning the nervous system. Annu. Rev. Neurosci. 35, 347–367 (2012).   
4. Kanton, S. et al. Organoid single-cell genomic atlas uncovers human-specific features of brain development. Nature 574, 418–422 (2019).   
5. Pollen, A. A. et al. Establishing cerebral organoids as models of human-specific brain evolution. Cell 176, 743–756.e17 (2019).   
6. Nakajima, R. & Hagihara, H. Similarities of developmental gene expression changes in the brain between human and experimental animals: rhesus monkey, mouse, Zebrafish, and Drosophila. Mol. Brain 14, 135 (2021).   
7. Marshall, J. J. & Mason, J. O. Mouse vs man: organoid models of brain development & disease. Brain Res. 1724, 146427 (2019).   
8. Mariani, J. et al. Modeling human cortical development in vitro using induced pluripotent stem cells. Proc. Natl Acad. Sci. USA 109, 12770–12775 (2012).   
9. Lancaster, M. A. et al. Cerebral organoids model human brain development and microcephaly. Nature 501, 373–379 (2013).

10. Kadoshima, T. et al. Self-organization of axial polarity, inside-out layer pattern, and species-specific progenitor dynamics in human ES cell–derived neocortex. Proc. Natl Acad. Sci. USA 110, 20284–20289 (2013).   
11. Paşca, A. M. et al. Functional cortical neurons and astrocytes from human pluripotent stem cells in 3D culture. Nat. Methods 12, 671–678 (2015).   
12. Camp, J. G. et al. Human cerebral organoids recapitulate gene expression programs of fetal neocortex development. Proc. Natl Acad. Sci. USA 112, 15672–15677 (2015).   
13. Benito-Kwiecinski, S. & Lancaster, M. A. Brain organoids: human neurodevelopment in a dish. Cold Spring Harb. Perspect. Biol. 12, a035709 (2020).   
14. Zhang, Z., O’Laughlin, R., Song, H. & Ming, G.-L. Patterning of brain organoids derived from human pluripotent stem cells. Curr. Opin. Neurobiol. 74, 102536 (2022).   
15. Cederquist, G. Y. et al. Specification of positional identity in forebrain organoids. Nat. Biotechnol. 37, 436–444 (2019).   
16. Karzbrun, E. et al. Human neural tube morphogenesis in vitro by geometric constraints. Nature 599, 268–272 (2021).   
17. Jo, J. et al. Midbrain-like organoids from human pluripotent stem cells contain functional dopaminergic and neuromelanin-producing neurons. Cell Stem Cell 19, 248–257 (2016).   
18. Muguruma, K., Nishiyama, A., Kawakami, H., Hashimoto, K. & Sasai, Y. Self-organization of polarized cerebellar tissue in 3D culture of human pluripotent stem cells. Cell Rep. 10, 537–550 (2015).   
19. Qian, X. et al. Brain-region-specific organoids using mini-bioreactors for modeling ZIKV exposure. Cell 165, 1238–1254 (2016).   
20. Regent, F. et al. A simple and eficient method for generating human retinal organoids. Mol. Vis. 26, 97–105 (2020).   
21. Tieng, V. et al. Engineering of midbrain organoids containing longlived dopaminergic neurons. Stem Cells Dev.23, 1535–1547 (2014).   
22. Valiulahi, P. et al. Generation of caudal-type serotonin neurons and hindbrain-fate organoids from hPSCs. Stem Cell Rep. 16, 1938–1952 (2021).   
23. Qian, X., Song, H. & Ming, G.-L. Brain organoids: advances, applications and challenges. Development 146, dev166074 (2019).   
24. He, Z. et al. An integrated transcriptomic cell atlas of human neural organoids. Nature 635, 690–698 (2024).   
25. Stoeckius, M. et al. Simultaneous epitope and transcriptome measurement in single cells. Nat. Methods 14, 865–868 (2017).   
26. Rosenberg, A. B. et al. Single-cell profiling of the developing mouse brain and spinal cord with split-pool barcoding. Science 360, 176–182 (2018).   
27. He, Z., Brazovskaja, A., Ebert, S., Camp, J. G. & Treutlein, B. CSS: cluster similarity spectrum integration of single-cell genomics data. Genome Biol. 21, 224 (2020).   
28. Braun, E. et al. Comprehensive cell atlas of the first-trimester developing human brain. Science 382, eadf1226 (2023).   
29. McInnes, L., Healy, J., Saul, N. & Großberger, L. UMAP: uniform manifold approximation and projection. J. Open Source Softw. 3, 861 (2018).   
30. Muñoz-Sanjuán, I. & Brivanlou, A. H. Neural induction, the default model and embryonic stem cells. Nat. Rev. Neurosci. 3, 271–280 (2002).   
31. Ishii, M. et al. Combined deficiencies of Msx1 and Msx2 cause impaired patterning and survival of the cranial neural crest. Development 132, 4937–4950 (2005).   
32. Moraes, F., Nóvoa, A., Jerome-Majewska, L. A., Papaioannou, V. E. & Mallo, M. Tbx1 is required for proper neural crest migration and to stabilize spatial patterns during middle and inner ear development. Mech. Dev. 122, 199–212 (2005).

33. Blixt, A., Landgren, H., Johansson, B. R. & Carlsson, P. Foxe3 is required for morphogenesis and diferentiation of the anterior segment of the eye and is sensitive to Pax6 gene dosage. Dev. Biol. 302, 218–229 (2007).   
34. Kubo, S. et al. Functional analysis of Samd11, a retinal photoreceptor PRC1 component, in establishing rod photoreceptor identity. Sci. Rep. 11, 4180 (2021).   
35. Blaess, S., Szabó, N., Haddad-Tóvolli, R., Zhou, X. & Álvarez-Bolado, G. Sonic hedgehog signaling in the development of the mouse hypothalamus. Front. Neuroanat. 8, 156 (2014).   
36. Alvarez-Bolado, G., Paul, F. A. & Blaess, S. Sonic hedgehog lineage in the mouse hypothalamus: from progenitor domains to hypothalamic regions. Neural Dev. 7, 4 (2012).   
37. Chen, B. & Kwan, K. Y. Patterning and Cell Type Specification in the Developing CNS and PNS: Comprehensive Developmental Neuroscience (Academic Press, 2020).   
38. Toyoda, R. et al. FGF8 acts as a classic difusible morphogen to pattern the neocortex. Development 137, 3439–3448 (2010).   
39. Aibar, S. et al. SCENIC: single-cell regulatory network inference and clustering. Nat. Methods 14, 1083–1086 (2017).   
40. Brady, M. V. & Vaccarino, F. M. Role of SHH in patterning human pluripotent cells towards ventral forebrain fates. Cells 10, 914 (2021).   
41. Gibbs, H. C., Chang-Gonzalez, A., Hwang, W., Yeh, A. T. & Lekven, A. C. Midbrain-hindbrain boundary morphogenesis: at the intersection of Wnt and Fgf signaling. Front. Neuroanat. 11, 64 (2017).   
42. Strano, A., Tuck, E., Stubbs, V. E. & Livesey, F. J. Variable outcomes in neural diferentiation of human PSCs arise from intrinsic diferences in developmental signaling pathways. Cell Rep. 31, 107732 (2020).   
43. Chambers, S. M. et al. Highly eficient neural conversion of human ES and iPS cells by dual inhibition of SMAD signaling. Nat. Biotechnol. 27, 275–280 (2009).   
44. Azbukina, N. et al. Multi-omic human neural organoid cell atlas of the posterior brain. Preprint at bioRxiv https://doi.org/ 10.1101/2025.03.20.644368 (2025).   
45. Amin, N. D. et al. Generating human neural diversity with a multiplexed morphogen screen in organoids. Cell Stem Cell 31, 1831–1846 (2024).   
46. Fleck, J. S. et al. Inferring and perturbing cell fate regulomes in human brain organoids. Nature 621, 365–372 (2023).   
47. Rifes, P. et al. Modeling neural tube development by diferentiation of human embryonic stem cells in a microfluidic WNT gradient. Nat. Biotechnol. 38, 1265–1273 (2020).   
48. Jain, A. et al. Morphodynamics of human early brain organoid development. Nature 644, 1010–1019 (2025).   
49. Yang, M. et al. A novel protocol to derive cervical motor neurons from induced pluripotent stem cells for amyotrophic lateral sclerosis. Stem Cell Rep. 18, 1870–1883 (2023).   
50. Du, Z.-W. et al. Generation and expansion of highly pure motor neuron progenitors from human pluripotent stem cells. Nat. Commun. 6, 6626 (2015).   
51. Butts, J. C. et al. Diferentiation of V2a interneurons from human pluripotent stem cells. Proc. Natl Acad. Sci. USA 114, 4969–4974 (2017).   
52. Ogura, T., Sakaguchi, H., Miyamoto, S. & Takahashi, J. Three-dimensional induction of dorsal, intermediate and ventral spinal cord tissues from human pluripotent stem cells. Development 145, dev162214 (2018).   
53. Faye, P.-A. et al. Optimized protocol to generate spinal motor neuron cells from induced pluripotent stem cells from Charcot Marie tooth patients. Brain Sci. 10, 407 (2020).   
54. Scuderi, S. et al. Specification of human brain regions with orthogonal gradients of WNT and SHH in organoids reveals patterning variations across cell lines. Cell Stem Cell https://doi.org/10.1016/j.stem.2025.04.006 (2025).

55. Tresenrider, A. et al. Single-cell sequencing of individual retinal organoids reveals determinants of cell-fate heterogeneity. Cell Rep. Methods 3, 100548 (2023).   
56. Naas, J. et al. Quantitative profiling of human brain organoid cell diversity across four protocols and multiple cell lines. Cell Rep. 44, 116168 (2025).   
57. Klein, D. et al. CellFlow enables generative single-cell phenotype modeling with flow matching. Preprint at bioRxiv https://doi.org/10.1101/2025.04.11.648220 (2025).   
58. Puigdevall, P., Jerber, J., Danecek, P., Castellano, S. & Kilpinen, H. Somatic mutations alter the diferentiation outcomes of iPSC-derived neurons. Cell Genom. 3, 100280 (2023).   
59. Merkle, F. T. et al. Whole-genome analysis of human embryonic stem cells enables rational line selection based on genetic variation. Cell Stem Cell 29, 472–486 (2022).   
60. Jerber, J. et al. Population-scale single-cell RNA-seq profiling across dopaminergic neuron diferentiation. Nat. Genet. 53, 304–312 (2021).

Publisher’s note Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional afiliations.

Open Access This article is licensed under a Creative Commons Attribution 4.0 International License, which permits use, sharing, adaptation, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if changes were made. The images or other third party material in this article are included in the article’s Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creativecommons. org/licenses/by/4.0/.

$\circledcirc$ The Author(s) 2025

# Methods

# Ethics statement

Stem cell experiments with WTC, WIBJ2 hiPS cells, H9, H1 and HES3 (NKX2.1GFP/w) hES cells were approved by the Bundesamt für Gesundheit (Swiss Health Federal Office) with disposition number 606.0000-1/31/19.018224; and by the Ethikkommission Nordwest- und Zentralschweiz (Ethics Commission for Northern and Central Switzerland).

# iPS cell and ES cell culture

NKX2.1GFP/w (HES3) hES cells were obtained from A.K.’s research group at the University of Copenhagen, after the arrangement of a material transfer agreement with E. Stanley and A. G. Elefanty (Murdoch Children’s Research Institute, Melbourne). H1 and H9 (WA09) hES cells were obtained from WiCell; WTC hiPS cells from the Allen Institute for Cell Science; and WIBJ2 cells from the HipSci resource. Stem cells were grown at $3 7 ^ { \circ } \mathrm { C }$ and $5 \% { \bf C O } _ { 2 }$ in feeder-free conditions, on six-well tissue culture plates coated with hES cell-Qualified Matrigel (Corning). They were fed every other day with mTesR Plus (StemCell Technologies) or StemMACS iPS Brew XF (Miltenyi) and passaged when reaching around $80 \%$ confluence with EDTA for gentle dissociation. All lines were tested regularly for copy number changes using the Agilent ISCA 8x60K v2 array and no abnormalities were detected. Additionally, a karyotyping control was performed and showed normal XX (NKX2.1GFP/w and H9) and XY (WTC) karyotypes. These analyses were performed by the Cell Guidance Systems Genetics Service. Regular PCR-based mycoplasma testing (Biological Industries) was performed to discard potential Mycoplasma infections.

# Neural organoid generation and incubation with patterning molecules

Stem cells were washed with PBS once and trypsinized using TrypLE Express Enzyme (Thermo Fisher Scientific) to obtain single-cell suspensions and 500 cells were plated in each well of ultralow-attachment 96-well plates (day −1). A 1–5-min centrifugation of the well plate was performed at $2 0 0 g$ and cells in suspension were cultured for one day in mTesR Plus (StemCell Technologies) to allow for aggregation and embryoid body formation. On day 0, embryoid bodies were transitioned to MNIM (containing DMEM/F12, $1 \%$ N2 supplement (vol/vol), $1 \%$ GlutaMAX supplement (vol/vol), $1 \%$ MEM-NEAA (vol/vol) and 1 µg $\mathrm { \ m l ^ { - 1 } }$ heparin). MNIM was maintained for 14 days and then switched to NDiff+VA (neural differentiation media with vitamin A), with the exception of the RA/XAV939/SHH/FGF8 timing experiments, which used NDiff−VA instead until day 21. The specific morphogen treatment windows and concentrations used per condition are specified in Supplementary Fig. 1 and are designed based on known published protocols (Supplementary Table 9).

In the MNIM versus dual SMAD inhibition experiments, control dual SMAD organoids were cultured in neural patterning media (see MiSTR and MiSTR-like organoid culture sections below) and exposed to $1 0 \mu \mathrm { M }$ SB (SB432542, Miltenyi) and $1 0 0 \mathrm { \ n g \mathrm { m l ^ { - 1 } } }$ Noggin (rh-Noggin, Miltenyi) from day 0 to 9. MNIM organoids were cultured in the NIM described above. For organoid patterning, we used $4 . 5 \mu \mathrm { M }$ XAV939 (Miltenyi) from day 0 to 9 and 180 ng ml−1 SHH (rh-SHH/C24II, Miltenyi) together with 270 nM purmorphamine (Miltenyi) from day 3 to 14.

# MiSTR cultures

MiSTR culture was performed as previously published47 with some modifications to patterning in the DV axis. One day before the assembly of the MiSTR device and start of differentiation (day −1), H9 cells were detached from the well using EDTA to obtain single-cell suspensions, which were adjusted to a concentration of $1 . 2 5 \times 1 0 ^ { 6 }$ cells per ml in iPS Brew $+ 1 0 \mu \mathrm { M }$ ROCK inhibitor (Y-27632, VWR). Then, $8 0 0 \mu \mathrm { l }$ of cell suspension (approximately 1 million cells) were plated on top of a pure GFR-Matrigel (Corning) bed polymerized within a PDMS chamber in

the bottom part of the MiSTR device. Cells were incubated for a day $( 3 7 ^ { \circ } \mathbf { C } , 5 \% \mathbf { C } \mathbf { O } _ { 2 } )$ ) to allow them to proliferate and form a uniform sheet. On the next day, dead cells and debris were removed from the chamber by washing twice with a 1:20 dilution of KOSR (Knock-Out Serum Replacement, LifeTech) in DMEM/F12 (LifeTech). After aspirating bubbles and pre-perfusing the microfluidic tree with the same solution, the top part of the MiSTR device (containing the PDMS microfluidic tree) was fit over the bed of ES cells. Lastly, the polycarbonate lid was placed on top and the whole setup was pushed into the POM cassette for stabilization.

Once the ‘sandwich’ was assembled, two high-precision GasTight syringes (Hamilton) with different media were attached to the tubing coming out of either side of the MiSTR device:

• The left-side syringe contained default neural patterning media: $50 \%$ DMEM/F12 (LifeTech), $50 \%$ NeuroMedium (Miltenyi), a 1:200 dilution of Glutamax (LifeTech), a 1:250 dilution of penicillin–streptomycin (LifeTech), NB-21 (NeuroBrew-21 without vitamin A, Miltenyi) and a 1:200 dilution of N2 supplement (LifeTech). These media were complemented with $1 0 \mu \mathrm { M }$ SB (SB432542, Miltenyi) and $1 0 0 \mathrm { \ n g \mathrm { m l ^ { - 1 } } }$ Noggin (rh-Noggin, Miltenyi) for neural induction from day 0 to day 9.   
• The right-side syringe contained the same neural patterning media as above, also complemented with SB and Noggin for neural induction on days 0–9, and the following patterning molecules: from day 0 to $9 , 5 \mu \mathrm { M }$ of XAV939 (Miltenyi); from day 3 to 14, $2 0 0 \mathrm { \ n g \mathrm { m l ^ { - 1 } } }$ of SHH (rh-SHH/C24II, Miltenyi) and $0 . 3 \mu \mathrm { M }$ of purmorphamine (Miltenyi).

After bringing the MiSTR device into the incubator and assembling the syringes on high-precision neMESYS pumps, the flow was initiated and kept at a constant rate of $1 6 0 \mu \mathrm { l } \mathsf { h } ^ { - 1 }$ . Meanwhile, the outlet tubing would collect waste media into a small glass bottle placed on an upper shelf of the same incubator. The syringe media were changed or replenished every 2 or 3 days and the differentiation was maintained in the microfluidic tree for 14 days. Then the MiSTR device was disassembled, and the neural sheet was recovered and completely embedded in GFR-Matrigel by adding $2 0 0 \mu \mathrm { l }$ on top of it. After polymerization of the fresh Matrigel, the tissue was transported into a Petri dish with Ndiff+VA media (see composition above, under ‘Neural organoid generation and incubation with patterning molecules’). Cultures were kept in the incubator under mild rocking conditions to ensure good perfusion and media were changed every 3–4 days until day 21. On day 21 of MiSTR culture, the neural sheet was retrieved and cut in five equal parts from left to right, following the longitudinal axis of the gradient in the chamber. A custom-made mold was used to standardize the sizes of each piece. From left to right (basic neural patterning media on the left to neural patterning media with patterning factors on the right), the sections were called A, B, C, D and E. Each section from A to E is represented by two independent MiSTR experiments, which were pooled for dissociation. Before and after each experiment, the different parts of the MiSTR device were sterilized appropriately by either ethanol baths or autoclaving, according to their material.

# MiSTR-like organoid cultures

On day −1, embryoid body aggregation of H9 and HES3 (NKX2.1GFP/w) hES cells was performed as described in the previous section, using iPS Brew and ROCK inhibitor at a 1:200 dilution. For neural induction, neural patterning media were used together with SB and Noggin-mediated dual SMAD inhibition from day 0 to day 14. After this, the media were changed to neural differentiation media with vitamin A (composition previously described) until day 21. Overall, organoids were grown in identical media conditions as the MiSTR cultures, but in 96-well plates for the entire time course. Each of the organoid conditions was treated with the average morphogen concentration to which the corresponding MiSTR segment was exposed (Supplementary Table 7).

# Live imaging of developing MiSTR-like organoids and two-dimensional neural sheets

For the light-sheet imaging experiments, MiSTR-like organoids from conditions ‘control’ $( n = 4 )$ and $\mathrm { ^ { \prime } D } ^ { \prime } ( n = 4 )$ were aggregated on day −1 and transferred to an imaging cuvette one day later (day 0 of the culture protocol). Matrigel diluted to a 1:50 ratio was used to fix the organoids in their position in the microchambers within the cuvette. The LS1 live light-sheet microscope (Viventis) was used to image each organoid every hour with a $\times 2 5$ objective demagnified to $\times 1 8 . 5$ , across 200 optical slices separated by a 2- $\mu \mathrm { m }$ step size. In total, MiSTR-like organoids were imaged for 21 days48

For the imaging of two-dimensional cultures of MiSTR-like neural progenitors, a custom-made chamber was made with the same dimensions as the MiSTR chamber. This chamber was used to contain 1 million H9 and HES3 (NKX2.1GFP/w) hES cells, which were seeded on day −1 on a bed of pure Matrigel. From day 0 until day 14, they were exposed to neural patterning media and the morphogen cocktail corresponding to ‘control’ and condition ‘D’ (as described in the previous section). Imaging of the resulting neural sheets was performed using a Nikon Ti2 microscope with a spinning disk module. Tile scans of the entire tissue were taken every day until NKX2.1-GFP activation, at a $\times 4$ magnification in three different z-step locations. Media were exchanged every day, and the cultures were maintained until day 21.

# In situ HCR

Tissue collection and fixation: on day 21 of culture, neural organoids were collected from the 96-well plates and pooled by condition in 2-ml microcentrifuge tubes. After removing leftover media, 2 ml of cold $4 \%$ paraformaldehyde (PFA; Thermo Scientific, 28908) in RNase-free PBS (Invitrogen, AM9625) was added and samples were fixed for 2 h or overnight at $4 ^ { \circ } \mathrm { C }$ . All subsequent incubation steps were done with mild rocking using a nutator at $4 ^ { \circ } \mathrm { C }$ unless otherwise stated to preserve the quality of endogenous mRNAs. After fixation, PFA was removed and samples were washed three times with PBST (RNase-free PBS and Tween20, Sigma-Aldrich) with incubation times of 15 min. After the last wash, half of the PBST was removed, and the same amount of methanol (MeOH) was added to make it a 50:50 PBST–MeOH mixture (vol/vol). Samples were incubated for 10–15 min and the PBST–MeOH solution was exchanged for $100 \%$ MeOH, then incubated for 15 min and replaced by new, pure MeOH for overnight storage at $- 2 0 { } ^ { \circ } \mathrm { C }$ .

On the day of the experiment, samples were rehydrated with a series of graded PBST/MeOH washes ( $2 5 \%$ PBST/ $7 5 \%$ MeOH, $50 \%$ PBST $1 5 0 \%$ MeOH, $7 5 \%$ PBST $12 5 \%$ MeOH, $100 \%$ PBST twice) for 5 min each at $4 ^ { \circ } \mathrm { C }$ . Then PBST was removed, and samples were treated with 0.5 ml of 10 µg ml−1 proteinase K (AM2546, Thermo Fisher) in PBST for 3 min at room temperature. This concentration and time were previously optimized for good permeabilization without disruption of neural organoid tissue. Next, organoids were washed twice for 2 min with $1 . 5 \mathsf { m l }$ of PBST, then postfixed with $0 . 5 \mathsf { m l }$ of $4 \%$ PFA (20 min at room temperature) and washed again three times for 5 min with $1 . 5 \mathsf { m l }$ of PBST.

Detection stage: Before hybridization, organoids were treated with $2 0 0 \mu \mathrm { l }$ of probe hybridization buffer for 30 min at $3 7 ^ { \circ } \mathrm { C }$ inside a Thermomixer covered by the ThermoTop (Eppendorf) to avoid evaporation of the buffer. The probe hybridization buffer was then removed and $2 0 0 \mu \mathrm { l }$ of probe solution was added to the organoids, which were incubated overnight at $3 7 ^ { \circ } \mathrm { C }$ as previously mentioned. The probe solution contained $1 0 0 \mu \mathrm { l }$ of probe hybridization buffer and $0 . 5 \mu \up$ of each hybridization probe (targeting each gene, $1 \mu \mathrm { M }$ stock), up to a total of five probes. On the next day, excess probes were removed by washing four times for 15 min with preheated probe wash buffer $30 \%$ formamide, 5× SSC, 9 mM citric acid pH 6, $0 . 1 \%$ Tween20, $5 0 \mu \mathrm { g } \mathsf { m } ^ { - 1 }$ heparin, dilution in ultrapure water) at $3 7 ^ { \circ } \mathrm { C }$ . Finally, organoids were washed twice for 5 min with 2 ml of SSCT $0 . 1 \%$ Tween20 in $5 { \times } \mathsf { S S C }$ $5 \times$ buffer, Sigma) at room temperature.

Amplification stage: organoids were incubated with 1 ml of amplification buffer for 10 min at room temperature. Meanwhile, hairpin mixtures were prepared with $1 0 0 \mu \mathrm { l }$ of amplification buffer and $2 \mu \mu$ of each pair of snap-cooled hairpin probes (amplification probes, $3 \mu \mathrm { M }$ stock). Each hybridization probe pair had two corresponding amplification probes that would bind two hybridization probe pairs. Due to their cross-reactivity (the chain reaction could be prematurely triggered if they were in contact), these hairpin amplification probes were snap-cooled separately by heating them to $9 5 ^ { \circ } \mathrm { C }$ for 90 s and cooling them down to room temperature in a dark drawer for 30 min. Once the pre-amplification time was over, the solution was removed and $1 0 0 \mu \mathrm { l }$ of the hairpin mixture was added to the organoids, which were then incubated overnight (12–16 h) in the dark at room temperature. On the next day, excess hairpins were removed with several washing steps using 2 ml of $5 \times$ SSCT at room temperature: first, two 5-min washes, followed by two 30-min washes, and finally one 5-min wash. Samples were then mounted on $\mu$ -Slide 18-well chambers (81811-IBI, ibidi) and immobilized with $1 \%$ low-gelling-temperature agar (Merck/ Sigma). When the agar solidified, $1 8 \%$ Optiprep (D1556-250ML, Sigma) in RNase-free PBS was added as a mounting medium and organoids were imaged in the following week.

HCR probes were designed and synthesized by Molecular Instruments and their sequence is confidential (Supplementary Table 10).

# Imaging in situ HCR-stained organoids

Neural organoids were imaged using a Zeiss LSM 980 system in lambda scanning mode followed by spectral unmixing and processed with Fiji. Acquisition mode parameters were: pinhole size, $2 0 \mu \mathrm { m }$ (increased light collection in case of very low signal); scan speed, 6; bidirectional scanning, $2 \times$ averaging per frame; averaging method, sum intensity, 8 bits per pixel. A water-immersion, $\times 1 0$ objective was used to take $z$ -scans spanning each entire organoid, with a $z$ -step size of $1 0 \mu \mathrm { m }$ . Tile scans were taken when organoid size exceeded the size of the field of view, and they were later stitched using the ZEN Blue software (v3.5.093.00008). Laser levels for each probe and fluorophore were adjusted to obtain the maximal dynamic range across all organoids, avoiding signal saturation.

# Organoid dissociation

On day 21 of organoid culture, all the organoids from the same conditions were collected from their individual wells and pooled for dissociation together. In the morphogen screen experiments including multiple hPS cell lines (‘AT3’, ‘OG1’, ‘OG2’, ‘SMG4’ and ‘SMOG1’), cells from organoids from different lines were pooled and their identities were later assigned by comparison to a single-nucleotide polymorphism reference. A–E segments of 21-day-old MiSTR tissue were processed in the same way as organoids.

The Miltenyi neural tissue dissociation kit was consistently used in all experiments. First, tissue from each dissociation pool (hereafter referred to as ‘sample’) was transferred to a 5-ml microcentrifuge tube, where it would be washed twice with 1 ml of HBSS without $\mathbf { C _ { 2 } } ^ { 2 + }$ and $\mathsf { M } \mathsf { g } ^ { 2 + }$ (HBSS w/o, Thermo Scientific). After removing the supernatant, 1 ml of enzyme mix 1 (Enzyme P/Papain $^ +$ Buffer X from Miltenyi Neural dissociation kit) was added to each sample and incubated at $3 7 ^ { \circ } \mathrm { C }$ in the water bath or inside the incubator for 15 min. In the case of the MiSTR tissue dissociations, the gentleMACS Octo Dissociator (Miltenyi) was used inside the incubator for a milder and more progressive homogenization of the tissue into single cells.

After the first incubation step, $1 5 \mu \up$ of enzyme mix 2 (Enzyme A/DNase + Buffer Y from Miltenyi Neural Dissociation kit) were added and the sample was mixed carefully with a wide-bore pipette, then triturated ${ 5 ^ { - } } 1 0 \times$ with a p1000 pipette and triturated again ${ 5 \mathrm { - } 1 0 \times }$ with a p200 before another 15 min of incubation at $3 7 ^ { \circ } \mathbf { C } .$ . Samples were then further triturated with a p200 and incubated for another 10 min at $3 7 ^ { \circ } \mathrm { C }$ . If there were still clumps, samples were triturated

once more with a p200. At this stage, the quality of the dissociation was monitored by observing $1 \mu \mathrm { l }$ of cell suspension under the microscope at a magnification of $\times 1 0$ . If there were still clumps, further 5-min incubation and trituration steps would be performed. If the suspension was homogeneous, we would proceed to a filtering step.

For cell suspension filtrations, $2 0 \mu \mathrm { m }$ PluriSelect cell strainers were used. These were placed on top of a new 5-ml tube and pre-wet with 500 ml of HBSS w/o before passing the cell suspension through it and washing any trapped cells with 1 ml of HBSS w/o and 1 ml of $0 . 5 \%$ BSA (Miltenyi). From these filtered cell suspensions, $2 0 \mu \mathrm { l }$ was taken from each of them to count cells and check their viability. In the meantime, samples were centrifuged once for 5 min at $3 0 0 g$ using a swing centrifuge to minimize cell loss by concentrating the pellet at the bottom of the tube. After this step, the supernatant was removed, and cells were resuspended in staining buffer $0 . 5 \%$ BSA in $\mathsf { P B S } ^ { - / - }$ ) at a concentration of 7,777 cells per µl.

# Cell hashing (CITE-seq)

Once all samples were ready at the desired concentration, $4 5 \mu \mathrm { l }$ of cell suspension was transferred to a new $1 . 5 { \cdot } \mathsf { m l }$ microcentrifuge tube (approximately 350,000 cells) and $5 \mu \up$ of Human TruStain FcXTM Fc Blocking reagent (BioLegend) was added to block unspecific binding of the hashing antibodies. After mixing, the suspension was incubated for 10 min at 4 ${ } ^ { \circ } \mathbf { C } .$ . Right after blocking, $2 \mu \mathrm { l } ( 1 \mu \mathrm { g } )$ of the corresponding hashing antibody (TotalSeq-A, BioLegend; Supplementary Table 11) were added to the blocked samples, mixed with a pipette and left to incubate for 30 min at $4 ^ { \circ } \mathbf { C }$ . Every 10 min the tubes were mildly shaken to avoid precipitation of cells at the bottom of the tube. When the incubation time was finished, 1 ml of staining buffer was added to dilute each sample and tubes were spun down in a swing centrifuge for 5 min at $3 0 0 g$ and $4 ^ { \circ } \mathbb { C }$ . The supernatant was then removed, and an extra washing step was performed, during which $2 0 \mu \mathrm { l }$ of cell suspension was taken out for cell counting and viability checking. After the last washing step, cell pellets were resuspended in staining buffer at a concentration of 1,000 cells per µl. Once all samples were adjusted in concentration, 6–12 samples were pooled at a 1:1 ratio, usually by mixing $1 0 \mu \mathrm { l }$ of each of them. The suspension was kept on ice during 10x preparations and $2 0 { - } 2 5 \mu \mathrm { l }$ of the hashed pool (20–25,000 cells) was loaded in one lane of the Chromium chip (10x Genomics).

# Single-cell transcriptome (cDNA) library generation

We used the Chromium Next GEM Single Cell 3′ v3/3.1 kit (10x Genomics) to generate single-cell transcriptome libraries from hashed samples. The procedure followed the steps listed in the corresponding 10x protocol (CG000183 Rev A for v3, CG000204 Rev D for v3.1).

Briefly, the Chromium chip and Controller were used to encapsulate single cells in GEMs (nanoliter-scale Gel beads in EMulsion) together with a master mix for reverse transcription of its messenger RNAs and a gel bead functionalized with polydT sequences that capture the cell’s mRNA. In addition, these gel beads also contain a unique molecular identifier (UMI) that individually tags all original RNA molecules and a 10x barcode that labels all cDNAs belonging to the same cell. A TruSeq read 1 adaptor sequence is also included to facilitate transcriptome sequencing in Illumina platforms. Once cells were encapsulated in GEMs, a reverse-transcription step was run to convert polyadenylated mRNAs into full-length cDNA sequences with a UMI and cellular barcode. cDNA products were then purified with magnetic beads (Dynabeads MyOne SILANE, manufactured by Thermo Fisher but included in 10x Genomics kits) and further amplified in an extra PCR step using a partial TruSeq read 1 and partial template-switching oligonucleotide as primers. Another purification step based on construct size was performed with SPRIselect reagent (Beckman Coulter) before quantification and quality control with a Bioanalyzer High Sensitivity chip (2100 Bioanalyzer, Agilent).

One-quarter of the cDNA from each 10x sample was carried over for gene expression library construction. In short, cDNA was fragmented to eliminate the template-switching oligonucleotide incorporated in the previous step and ends were repaired and A-tailed. Reaction products were purified with SPRIselect reagent and TruSeq read 2 adaptors were ligated, one of them being a partial read to provide an overhang for the following PCR. Another cleanup step with SPRIselect was performed before the Sample Index PCR when P5 and P7 sequences (for Illumina sequencing) and sample indices (to allow for multiplexing in the sequencer) were included in the construct. The final product was purified with SPRIselect magnetic beads, and a concentration and quality check were performed by running a Bioanalyzer High Sensitivity chip before sequencing.

# Single-cell hashtag (HTO) library generation

The first steps of HTO library preparation were done synchronously with the cDNA library until the cDNA amplification step of the 10x library workflow. From that point onward, a modified version of the BioLegend protocol was used. The barcoded antibodies are coupled to oligo sequences called hashtags (HTOs), which contain a polyadenylated sequence at their $3 ^ { \prime }$ end that enables hybridization with the poly(dT) capture sequences in GEM beads. In parallel to endogenous mRNAs, HTO sequences were reverse-transcribed, and the resulting cDNA was amplified using as PCR oligonucleotides the partial TruSeq read 1 adaptor (provided in the 10x kit) and an additive primer (a partial TruSeq read 2, sequence provided by BioLegend and synthesized by Integrated DNA Technologies). The additive primer annealed on the $3 ^ { \prime }$ end of the construct and enabled its exponential amplification.

During the post-cDNA amplification cleanup step, hashtag-derived fragments (HTOs) were separated from mRNA-derived fragments (cDNA) based on their size (<180 base pairs) and processed separately to construct a hashtag-specific library. The HTO fraction was subjected to a Sample Index PCR where the P5 adaptor was added through the SI-PCR primer mix (10x kit) together with the P7 adaptor and an index sequence (both contained in a TruSeq D70x_s oligonucleotide, sequence synthesized by Integrated DNA Technologies) to allow for simultaneous sequencing with other libraries. For each sample, reactions contained $5 \mu \up$ of HTO fraction, $2 . 5 \mu \mathrm { l }$ of SI-PCR primer $\operatorname { \mathrm { 1 0 } } \mu \mathsf { M }$ stock), $2 . 5 \mu \mathrm { l }$ of TruSeq D70x_s primer $\mathrm { 1 0 \mu M }$ stock), $5 0 \mu \mathrm { l }$ of Kapa Hifi Hotstart Ready Mix (Roche) and $4 0 \mu \mathrm { l }$ of nuclease-free water (Invitrogen). After the Sample Index PCR, a final SPRIselect-based cleanup was performed before resuspension in nuclease-free water and library quality control and quantification.

# Automatic organoid dissociation, single-cell fixation, scRNA-seq library preparation and sequencing for patterning reproducibility experiment

After day 21 in culture, three organoids per condition per cell line were dissociated individually using the CyBio FeliX liquid handler robot with a thermoshaker. For dissociation, we used a papain-based dissociation kit as for the patterning conditions screen. Each organoid was dissociated using $4 1 0 \mu \mathrm { l }$ of enzyme mix 1 and $6 \mu \mu \mu$ of enzyme mix 2. Then, single-cell suspensions from the same condition were pooled (H1 and H9; WTC and WIBJ2). Each individual single-cell suspension has been followed by fixation and permeabilization procedures, which were performed according to the manufacturer’s specification (Parse-Biosciences, cell fixation kit v3, CF100). Then, collected samples were processed for highly multiplexed scRNA-seq using a split-pool combinatorial barcoding kit (ParseBiosciences, WT Mega kit v3, MG100).

# Sequencing and genomic data preprocessing

The pooled libraries were appropriately diluted and sequenced at the Genomics Facility Basel (GFB). Sequencing data were demultiplexed by the GFB, using bcl2fastq version 2.20.422 with the following parameters: --ignore-missing-bcls --ignore-missing-controls

--ignore-missing-positions --ignore-missing-filter --no- bgzfcompression --barcode-mismatches 1. 10x libraries were sequenced in SP/S1/S2 flow cells with Illumina NovaSeq technology, using a paired-end 28/10/10/90 or 28/8/0/91 configuration (Read1/IDX i7/ IDX i5/Read2). After sample demultiplexing, Cell Ranger v3.1.0 was used with GRCh38-3.0.0 as a reference to derive gene-cell count matrices from the sequencing read (fastq) files of the gene expression library. To obtain hashtag-cell count matrices, CITE-seq-Count (v1.4.3)25 was run on the hashtag library sequencing read files with the following parameters: --cbf 1, --cbl 16, --umif 17, --umil 28, and a variable number of targeted cells depending on the loaded cells per experiment (ranging from 12,000 to 16,000 cells).

Parse libraries were sequenced in S2 flow cells with Illumina NovaSeq technology, using a paired-end 64/8/8/58 configuration. We used Parse Biosciences Software (v1.3.1) to demultiplex barcodes, map to hg38 human transcriptome and generate count matrix.

# Demultiplexing of hashing antibody labels

The hashtag-cell count matrices obtained from CITE-seq-Count were preprocessed with a custom-made script, which involved transposition and column/row name adaptation. Once adapted, they were subsetted for the cell barcodes present in both the hashtag and gene expression library and added as an ‘HTO’ assay to normalized Seurat objects. They were then normalized using the NormalizeData function using the centered log-ratio transformation method. After normalization, HTODemux was run on the ‘HTO’ assay with a positive.quantile of 0.99–0.999 (adapted depending on the sample) to obtain a hashtag labeling classification of each cell. The quality of this classification was assessed by visualizing hashtag assignments on t-SNE and RidgePlots.

# Demultiplexing of cell line identities

In the morphogen screen experiments where multiple hPS cell lines were pooled (‘AT3’, ‘OG1’, ‘OG2’, ‘SMG4’ and ‘SMOG1’), hPS cell identities were demultiplexed using demuxlet61 and the parameters --alpha 0 --alpha 0.5. For patterning reproducibility experiment cell identities were demultiplexed using cellsnp-lite62 followed by vireo62,63. Unclear cell identities were further deciphered using average expression of Y-chromosome genes.

# Single-cell gene expression data analysis

Gene count matrices from each experiment were preprocessed and analyzed using Seurat $( \mathsf { v } 4 . 3 . 0 ) ^ { 6 4 }$ . A quality-control step was consistently applied by filtering out cells with gene counts lower than 1,000 and mitochondrial gene contents of $10 \%$ or higher. The count matrices were then normalized and scaled, either using the functions NormalizeData (logarithmic normalization) and ScaleData in the MiSTR experiments or using SCTransform in the patterning screenings. In all cases, cell cycle scoring was performed to remove the effects of cell cycle variables in the data during the scaling step. In addition, a custom-made function was applied to ignore mitochondrial and ribosomal genes in downstream analysis.

Variable feature selection was performed with the ‘mean.var.plot’ method or within SCTransform, and the obtained variable genes were used as input for PCA calculation. The principal components (PCs) with correlation levels to cell cycle scores higher than 0.3 were excluded from downstream analysis. Cell cycle scoring was performed using the CellCycleScoring() function of Seurat package. A variable number of the other PCs—determined by ElbowPlot visualization of their contribution to dataset variance—were used for further dimensionality reduction with t-SNE or UMAP embeddings and for neighbor finding and clustering. The clustering resolution and UMAP parameters were adapted for each dataset to retrieve the most meaningful biological information. In some intermediate steps, a list of relevant patterning genes was provided as input to PC calculation to enhance the visualization of

differences in patterning, which would otherwise be masked by other sources of variation such as cell cycle, differentiation stage or metabolic states across organoid cells. Feature, dot plot, heat map and violin plotting were performed with the packages ggplot2 $( \mathbf { v } 3 . 4 . 1 ) ^ { 6 5 }$ , Seurat64 and SCpubr (v1.1.2)66. Differential gene expression testing was performed with Seurat’s function FindMarkers and the wilcoxauc function from the presto package67.

Once each experiment was analyzed separately, the single-cell gene/hashtag data were merged with Seurat or integrated using Harmony 8, CCA/RPCA69 or CSS/RSS27. In RSS integration, a pseudo-cell aggregated version was used as a reference. The LabelTransfer function from Seurat was used to project the gene expression data to the developing mouse70 and human brain28 single-cell transcriptome datasets, and the VoxHunt package (v.1.0.1)71 was used for spatial projections to the developing mouse brain, using the Allen Brain Atlas ISH reference.

For reproducibility experiment analysis, we used the Scanpy Python package (v1.10.3). Cells were filtered out on the basis of UMI counts (>750, <20,000) and the fraction of mitochondrial genes (<10). Then transcript counts were normalized to the total number of counts for that cell, multiplied by a scaling factor of 10,000 and subsequently natural log transformed. Then, highly variable genes were estimated and total UMI counts and the fraction of mitochondrial genes were regressed out. RSS embedding was generated as described before. For generating UMAP embeddings and clustering, only RSS embeddings with correlation levels to cell cycle scores less than 0.5 were considered. Clusters were annotated into cell classes and brain regions based on canonical marker expression. Neuron clusters were further annotated based on neurotransmitter transporter expression.

# Forebrain axis scoring

To calculate a forebrain axis score per cell, forebrain progenitors (telencephalic and hypothalamic progenitors) were subsetted from the main Seurat object, as this score would only be representative of the DV axis at this AP axis position. The corresponding expression matrix was extracted for these cells and the union of reference genes involved in DV patterning (known from the literature72–74) with the variable features from this dataset. This expression matrix was transposed and converted into a Seurat object to observe genes as the variable of interest. ScaleData, RunPCA and FindNeighbors were run to find gene modules with correlated expression patterns. Next, we took the nearest-neighbor graph embeddings and converted them into a symmetric matrix of neighboring (covarying) genes, which was converted into a summary data frame of correlating genes. The dorsalizing genes were separated from the ventralizing ones, and their nearest-neighbor genes were assigned to the same gene module to then calculate a dorsal and ventral score using Seurat’s function AddModuleScore. DV_score and FBaxis_score were calculated as the difference between the dorsal and ventral scores, and FBaxis_rank as the cellular rankings stemming from the FBaxis_score.

# Pseudo-bulk analysis of conditions

To summarize gene expression for each condition taking cell line and experimental information into account, the Seurat functions ‘AverageExpression’ and ‘AggregateExpression’ and the custom function ‘summarize_data_to_groups’ were used. Taking the Condition_ident_line column of the metadata as a grouping variable, the average normalized data matrix, the aggregated count data matrix and the summarized metadata table were given as input to create a new Seurat object (with the ‘CreateSeuratObject’ function). After this, the same downstream processing as earlier was followed, with SCTransform normalization and scaling, cell cycle score regression, PCA calculation with variable features from the SCT assay and UMAP dimensionality reduction.

# Morphogen–regulon network computation for the patterning condition screen

First, our goal was to retrieve regulons for the patterning condition screen data, specifically for the HES3 cells. To calculate regulons, we used SCENIC39 using the pySCENIC implementation75 (v0.12.1). We ran the full SCENIC algorithm with default parameters using the clustered v10 motif database on the 38,504 cells from the patterning condition screen data39. This led to the detection of 413 regulons (average size, 141 genes). Afterward, we calculated regulon activity scores for every cell using AUCell.

Regulon activity was used as input for the GRNBoost2 algorithm (arboreto package 0.1.6) to identify regulons predictive of morphogen concentration, thereby inferring links between regulons and morphogens. To assess time effects and morphogen interactions, we explicitly included these terms as pseudo-morphogens (39 in total). After inference, we demultiplexed the variables back into single morphogens, annotating edges to indicate whether the detected morphogen–regulon link was influenced by interactions or time-dependent effects. When a morphogen–regulon link was detected multiple times, we retained only the strongest connection based on weight (w).

We also calculated correlations between morphogens and regulon activity scores (area under the curve or AUC). Pearson correlations were calculated for timing and concentration experiments separately. Finally, only morphogen–regulon links with a weight $> 2 0 0$ were kept, and non-neural as well as undifferentiated cluster-associated regulons were removed from the network. To improve readability, the number of regulons per morphogen displayed in the regulon network (Fig. 2) was limited to 55. The layout was computed using layout_as_backbone $( \mathsf { k e e p } = 0 . 3 )$ ) and plotted using igraph v.1.4.0 and tidygraph v1.2.3.

# Morphogen–regulon network computation for the patterning reproducibility screen

For the patterning reproducibility screen (201,104 cells clustered into 26 clusters) on four different cell lines (H1, WTC, H9, WIBJ2), we ran pySCENIC with the same parameters as the original run. First, we ran pySCENIC 100 times on each cell line separately. For this we subsampled the ‘adata’ object, retaining a maximum of 500 cells per cluster, removing any cells belonging to non-neurectodermal tissues. In addition, because we were interested in cell line differences, we performed 100 SCENIC runs sampling a maximum of 600 cells for every cluster (equally distributed across cell lines). In total, we then summarized these 500 SCENIC runs, generating consensus regulons, summarizing every detected interaction between transcription factor and target genes. This led to 136 consensus regulons (average size of 88 genes). We then scored every cell for all consensus regulons using AUCell.

The regulon activity matrix was then used as input for the GRN-Boostv2 algorithm to link morphogens with regulons (as described above). The algorithm was run for every cell line separately. Finally, for every detected link, we calculated the Pearson correlation with morphogen concentration, including interactions. For the correlation calculations, we filtered the data, to only retain conditions detected in all cell lines. Furthermore, we subsampled the data, keeping 500 cells per condition for each cell line (22 conditions). Then we normalized the morphogen concentrations (log and min–max). Finally, we calculated correlations (Pearson) separately for conditions with NIM and neural patterning media (SciPy, 1.12.0). We used the Ramsey RESET test to identify morphogen–regulon links that are non-linear using the statsmodels module in Python (v.0.14.1).

# Analysis of morphogen interactions

To quantify differences between single morphogen conditions and morphogen combinations, the MMD distance was calculated between each pair of conditions using pertpy v.0.9.4. MMD was calculated in 20-dimensional PCA space, derived from RSS embeddings.

To quantify non-additivity of morphogen interactions, we developed the following approach. In the 20-dimensional PCA space

mentioned above, centroids for each condition were calculated. Then, for each condition (single and combination), the location of the control centroid was deducted to position control as 0. Then, for each triple of single morphogen and combination, the non-negative linear model was fitted, representing morphogen combination as a linear combination of single morphogen treatments and for each case the residual of linear model fit was calculated. These residuals serve as a measure of non-additivity of morphogen interaction (the higher the residual is, the higher the non-additivity). Residuals were computed using the NNLS function of SciPy.optimize v.1.14.1.

# Quantification of variability

To quantify variability between batches and conditions, we utilized several metrics. We calculated Kullback–Leibler divergence (so-called relative entropy) using the entropy function of SciPy v.1.14.1 comparing distributions of cell-type proportion among conditions; MMD and E-distance to measure distances between distributions of cells between conditions in 20-dimensional PCA space, derived from RSS embeddings, using pertpy v.0.9.4. For all of them, lower value represents higher similarity between compared samples, meaning a higher degree of reproducibility. To estimate variability between batches, we calculated the three metrics mentioned above for each cell line and condition, comparing different batches of the same condition and cell line. To compare variability across conditions, we calculated distances between all unique pairs of samples, which received the same treatment (considering all four tested cell lines). Each condition was characterized by the set of 28 unique calculated distances, whose distributions were visualized using box plots.

# Mapping to primary data and human neural organoid atlas

To map single-cell organoid data to the primary human developing brain atlas, we utilized the approach described previously24. Briefly, scArches was used to map scRNA-seq data to the scANVI model of the human developing brain atlas. We trained the model for 100 epochs with default parameters. After mapping we calculated maximum presence scores of each condition for primary cells.

To map single-cell organoid data to the human neural organoid atlas, we utilized the hnoca-tools package24. scArches was used to map scRNA-seq data to the scPoli model of the human developing brain atlas. We trained the model for 100 epochs with default parameters. After mapping we calculated maximum presence scores of each condition for organoid atlas cells.

# Estimation of AP and DV scores

To train the models to estimate AP and DV scores, the radial glia subset of a recently published first-trimester developing human brain transcriptomic atlas28 was used, which was reprocessed as described previously24.

For building models, a radial glial cell subset was used. For the AP axis scoring model, the dissection tissues of the primary radial glial cells were firstly summarized to telencephalon, diencephalon, mesencephalon and rhombencephalon. Cells whose dissection tissue labeling was too broad (for example, head and brain) were assigned to ‘None’. To correct for the potential labeling error due to mis-dissection, a label smoothening procedure was applied by calculating the numbers of neighboring cells dissected from each of the four summarized regions. A weighted proportion (weighted by Jaccard index for neighborhood similarity) was calculated and the cell was reassigned to the region with the highest score. Based on the calibrated regional label, a value of 1, 2, 3 or 4 was assigned to each cell—1 for telencephalon, 2 for diencephalon, 3 for mesencephalon and 4 for rhombencephalon. In total, 5,000 radial glial cells with each of the four values were then subset to train an elastic net model (with glmnet package, default parameters) with the scANVI latent representation as the input.

For the DV axis scoring model, the intuitive dorsal and ventral scores were firstly calculated as the module activity scores of the dorsal organizer markers (PAX6, GLI3, BARHL1, GAS1, EMX1, WNT2B) and ventral organizer markers (NKX2-1, NKX2-2, SIX6, SIX3, SHH, RAX, DLK1, FOXA2, SPON1, SULF1) using the AddModuleScores function in Seurat. Both marker sets were derived from the mouse developing brain atlas70. The marker-based DV scores were calculated as the difference between the two modules scores (DV). A random subset of $80 \%$ of the radial glial cells with absolute values of the marker-based DV scores ${ > } 5$ was selected to train an elastic net model (with glmnet package, binomial family) to classify dorsal and ventral cells with the scANVI latent representation as the input.

To apply the two scoring models to the organoid data, scArches76 was first used to project the organoid data to the scANVI model of the primary atlas to obtain the projected latent representation as described in the previous section. Next, the projected representation was used as the input to the trained AP and DV axis scoring model for prediction (type $=$ ‘link’).

# Statistics and reproducibility

For all datasets, single-cell transcriptome measurements were taken once for each organoid or MiSTR culture after 21 days in culture. For differential composition testing in Fig. 2 and Extended Data Figs. 1 and 2, we applied the R function fisher.test (Fisher’s exact test for count data) to compare the number of cells per cluster in each morphogen condition against the control condition. Tests were separately performed for each cell line because each line presented different cell-type biases. No covariates were tested. P values were adjusted for multiple testing using the Bonferroni method. For conditions with adjusted $P$ value lower than 0.01, an enrichment score was calculated using the $\mathbf { l o g } _ { 2 }$ of the odds ratio; for all the other conditions, the enrichment score was set to 0 (no enrichment nor depletion of a particular cluster). For visualization purposes, an arbitrary value of $\pm 5$ was set as the maximum and minimum enrichment score to display, with all values above and below represented as 5 in the final heat map. Supplementary Table 3 shows the final data frame compiling all Fisher’s test results, P values, sample sizes and enrichment scores for all clusters, morphogen treatments and cell lines. The script ‘Morphogen_Screen_Enrichment.R’ contains the code used to generate Supplementary Table 3, and is available on GitHub (https://github.com/quadbio/organoid_patterning_screen/). Since HES3-derived organoids were exposed to all the morphogen treatments in the screen, all figures in the paper refer to their enrichment scores, where gradual variations can be better observed.

# Reporting summary

Further information on research design is available in the Nature Portfolio Reporting Summary linked to this article.

# Data availability

Raw and processed sequencing data are available at ArrayExpress. The accession codes for the individual experiments are E-MTAB-15622 for the morphogen reproducibility screen and E-MTAB-15667 for the morphogen patterning screen. Processed data and the VCF files for demultiplexing are available on Zenodo via https://doi.org/10.5281/ zenodo.17225179 (ref. 77).

# Code availability

Scripts reproducing the main analyses in this study are available on GitHub (https://github.com/quadbio/organoid_patterning_screen/).

# References

61. Kang, H. M. et al. Multiplexed droplet single-cell RNA-sequencing using natural genetic variation. Nat. Biotechnol. 36, 89–94 (2018).   
62. Huang, X. & Huang, Y. Cellsnp-lite: an eficient tool for genotyping single cells. Bioinformatics 37, 4569–4571 (2021).

63. Huang, Y., McCarthy, D. J. & Stegle, O. Vireo: Bayesian demultiplexing of pooled single-cell RNA-seq data without genotype reference. Genome Biol. 20, 273 (2019).   
64. Hao, Y. et al. Integrated analysis of multimodal single-cell data. Cell 184, 3573–3587.e29 (2021).   
65. Wickham, H. ggplot2: Elegant Graphics for Data Analysis (Springer, 2016).   
66. Blanco-Carmona, E. Generating publication ready visualizations for single cell transcriptomics using SCpubr. Preprint at bioRxiv https://doi.org/10.1101/2022.02.28.482303 (2022).   
67. Korsunsky, I., Nathan, A., Millard, N. & Raychaudhuri, S. Presto scales Wilcoxon and auROC analyses to millions of observations. Preprint at bioRxiv https://doi.org/10.1101/653253 (2019).   
68. Korsunsky, I. et al. Fast, sensitive and accurate integration of single-cell data with Harmony. Nat. Methods 16, 1289–1296 (2019).   
69. Butler, A., Hofman, P., Smibert, P., Papalexi, E. & Satija, R. Integrating single-cell transcriptomic data across diferent conditions, technologies, and species. Nat. Biotechnol. 36, 411–420 (2018).   
70. La Manno, G. et al. Molecular architecture of the developing mouse brain. Nature 596, 92–96 (2021).   
71. Fleck, J. S. et al. Resolving organoid brain region identities by mapping single-cell genomic data to reference atlases. Cell Stem Cell 28, 1177–1180 (2021).   
72. Moreau, M. X., Saillour, Y., Cwetsch, A. W., Pierani, A. & Causeret, F. Single-cell transcriptomics of the early developing mouse cerebral cortex disentangle the spatial and temporal components of neuronal fate acquisition. Development 148, dev197962 (2021).   
73. Onorati, M. et al. Molecular and functional definition of the developing human striatum. Nat. Neurosci. 17, 1804–1815 (2014).   
74. Kim, D. W. et al. Author Correction: The cellular and molecular landscape of hypothalamic patterning and diferentiation from embryonic to late postnatal development. Nat. Commun. 13, 332 (2022).   
75. Van de Sande, B. et al. A scalable SCENIC workflow for single-cell gene regulatory network analysis. Nat. Protoc. 15, 2247–2276 (2020).   
76. Lotfollahi, M. et al. Mapping single-cell data to reference atlases by transfer learning. Nat. Biotechnol. 40, 121–130 (2022).   
77. Sanchís Calleja, F., Azbukina, N., He, Z., Camp, J., & Treutlein, B. Systematic scRNAseq screens profile neural organoid response to morphogens. Zenodohttps://doi.org/10.5281/zenodo.17225179 (2025).

# Acknowledgements

We thank the B.T., J.G.C. and A.K. laboratories for insightful discussions and feedback. We also thank E. Duperrex for helping to establish in situ HCR for this project. We thank the GFB and Single Cell Facility for technical support in scRNA-seq and imaging experiments. We also thank E. Stanley and A. G. Elefanty (MCRI and Monash University) and the laboratory of A.K. for kindly sharing the HES3, NKX2.1GFP/w cell line. We thank B. Kashanian for help with taking bright-field images of organoids. We thank S. Seidel for discussions on regulon-based analysis, D. Bobrovskiy for discussion on distribution comparison and P. L. Murphy for help with manuscript formatting. Work in the laboratory of B.T. is supported by the European Research Council (Organomics-758877, Braintime-874606); the Chan Zuckerberg Initiative DAF, an advised fund of the Silicon Valley Community Foundation (grant no. CZF2019-002440); the Swiss National Science Foundation (project grant-310030_192604); and the National Centre of Competence in Research Molecular Systems Engineering. J.G.C. was supported by the European Research Council (Anthropoid-803441) and the Swiss National Science Foundation (project grant 310030_84795) and A.K. by the Novo Nordisk Foundation (NNF18OC0030286 and NNF21CC0073729).

# Author contributions

F.S.-C. designed and performed the morphogen patterning screen and MiSTR-related experiments, analyzed and interpreted the results, and

wrote the manuscript. N.A. designed and performed reproducibility experiments, analyzed and interpreted the results, and wrote the manuscript. A.J. executed and analyzed long-term light-sheet imaging experiments and contributed to HCR establishment and experimental design. Z.H. performed and supervised computational analyses. R.O. performed hPS cell, organoid culture and cell hashing experiments. C.R., P.R. and G.S.R. performed MiSTR experiments. M. Santel performed organoid culture and cell hashing for the MiSTR-versus-organoid experiments, as well as sample fixation in the reproducibility screen. J.J. performed SCENIC analysis and J.S.F. performed organoid cell-type projection to the developing human brain reference. M. Seimiya performed HCR stainings and sample fixation for the reproducibility screen. B.E. supported organoid culture for the reproducibility screen. A.K. designed and supervised MiSTR experiments and provided feedback on the entire project. J.G.C. and B.T. supervised the project, designed the experiments, interpreted the results and wrote the manuscript.

# Funding

Open access funding provided by Swiss Federal Institute of Technology Zurich.

# Competing interests

The authors declare no competing interests.

# Additional information

Extended data is available for this paper at https://doi.org/10.1038/s41592-025-02927-5.

Supplementary information The online version contains supplementary material available at https://doi.org/10.1038/s41592-025-02927-5.

Correspondence and requests for materials should be addressed to J. Gray Camp or Barbara Treutlein.

Peer review information Nature Methods thanks Karl Koehler and the other, anonymous, reviewer(s) for their contribution to the peer review of this work. Primary Handling Editor: Madhura Mukhopadhyay, in collaboration with the Nature Methods team.

Reprints and permissions information is available at www.nature.com/reprints.

![](images/4d58764ec32d0d9f619fee0e50d5b0df65e86d0716e608233fb813873ee05cd8.jpg)  
a   
CNS patterning   
Morphogen gradients   
Regional patterning

![](images/9ba802830894597c39755ea3115b5b8dd83b4c6c53e1369be05739b801e1cce2.jpg)

![](images/af814feb0789795e02b1b0f3785453f377e2ef6dab692f9bcf70bd2052d15f09.jpg)

![](images/1122f0a71a51768a8fc822a52489686d8859249b2f60d60d06039d7d3dc23ca6.jpg)  
Patterning conditions   
Timing

![](images/4003c7ebd650172c4af99f331aebc0ea1d101047980aa16a3aa21e463e10bd0d.jpg)  
Patterning reproducibility   
Cell line

![](images/bd054ca88f9ef5bec63e45c226d5986f0cc25045e111207983a60717828fe3fb.jpg)

![](images/0e474352d08279ec6989fe1346d3aa02ffccaac46bb55c82a4c51794e96b31d7.jpg)

![](images/47eb1e84ac148a7c1ab71768b50964102515af54a42a9a83efae43c7f028683f.jpg)

![](images/332b28da44a86bc1f63b4ccc62205115ab0da3e0d1f285f01412d4f01e5504d7.jpg)

![](images/1cf010928818db0995450892e0904981788f3950472b418893602d9eab922666.jpg)  
Analyses

![](images/6d8453720ef33e17ae51a972a21b4d5fcb4d450e055a785145ed715c99e1f4f3.jpg)  
Non-linear interactions

![](images/54bc2c8a5dc86fc5a4dc4b2180d5a4a16a342e29b92fa54323ae1adcb463ddca.jpg)  
Primary atlas comparison

![](images/4133e6f9ed355dd5c3354201c39282409119e4423a4fec43bb466471304acae7.jpg)  
Regulon activity

![](images/1908676ada1e985a570c4066751a87b4a79d39ae5286f3e4edd79a4cff61dc90.jpg)

![](images/aac4b00fa5c9982def3e5c9e215eec64e5bac77f407562577312e7c0cbc59754.jpg)

![](images/ff0b506803b631e425cdf512d2b1aa28e319edc22ea84e66c2f7f8d342c7d884.jpg)  
Enrichment/Depletion

![](images/a7d7e563960210fe63a1c7855d6c7dc454740f53b789a4ce49d2ade799a35465.jpg)  
C

![](images/9f3e84b3bff259004d00a0175fb9328354d497e97e9f75e25bd56367a3cb2511.jpg)  
Extended Data Fig. 1 | Overview of conditions and results of patterning   
condition screening. a, Overview of the experimental setup and downstream   
analyses. b-d, Barplots (left) show total number of cells sequenced and   
percentage of cells in each cluster per condition in the morphogen exposure

![](images/41be4af16fa95082738ae179c2edb0cf44a6b0749e792c1f8b3ec330afc38dd2.jpg)  
1Pluripotent Stem Cells   
2Neuroectoderm   
3Neuroepithelium   
■Telencephalic Progenitors   
5DiencephalicProgenitors   
Retinal Progenitors   
7Hypothalamic Progenitors   
8Hindbrain Proge   
Spinal Cord Progenitors   
10Posterior Floor Plate   
1 Neural Crest   
12PNS Progenitors   
13PNS Neurons   
14CNSNeuror   
15Non-Neural Ectoderm   
16Mesenchymal Cells   
17Endoderm-derivedTissue   
18Extraembryonic Tissue

![](images/f6df69c99b83a1e77c277ce473d26c337b5fdabd91795677088927b05fd15899.jpg)  
timing (b), concentration (c), and combination (d) experiments. Heatmap shows enrichment (orange) and depletion (purple) of each cluster across conditions (right) in comparison to corresponding control, untreated organoids from the same experiment. All results correspond to the cell line HES3.   
Morphogen treatment

![](images/97928f1b0c428e205c5786ec0f1682895ef65d433647fefb659f4925c8b2b803.jpg)

![](images/7bba4d0b7a5ecda26ba138dd753204c42e80f75f0db59695fba6b6e428807b1e.jpg)  
Enrichment score

![](images/3d6cb76d1bf1f66a1a144dce45a1426a752f8667f90f7ac4edf47c7217bfb036.jpg)  
a

![](images/3be304a74b30742f54118b8430e951c07e6c3fdf85e77e05917dddd6ffc227bb.jpg)  
h

![](images/470ed37271794547ba442fc93bcd006c3fa3299726ad6892e382815301707434.jpg)  
C   
Extended Data Fig. 2 | Annotation of single-cell dataset resulting from the patterning condition screening. Dotplots showing cluster marker expression for the entire morphogen screen dataset (including 3 cell lines H9, HES3 and WTC), showing cell class markers (a) and brain region markers (b). PSC.,   
pluripotent stem cells; N.ect, Neuroectoderm; N.epith., Neuroepithelium; Dienc., Diencephalon; PNS, peripheral neural system; CNS, central neural system. c, Dotplot, showing marker expression for CNS neurons. GE, ganglionic eminence.

![](images/f9ad282676ce7018f1c2066bd71f5e6c0a1d7378ea8a55f91b81661476502866.jpg)

![](images/30e89b67be8b3dbd4d14c35114817eb555cf2e597c7413c8112bf7a7139860a7.jpg)

![](images/3c4b9b3494281059492041dc711fa251c2b29e5a839dffab975fc05f8ab1f6be.jpg)

![](images/7edce811d31edaee226e26443f1c17d6e73e73e44d56840458e9c4971fdc6ec9.jpg)

![](images/b168bd8d3972c16f2b145f85968eccd7a20877dbc50191dd3aa90cdc22ab8a18.jpg)

![](images/d0888214ae37c7eb89057aee43aeed84c1a3660817c556986bc46ef3b0188723.jpg)

![](images/37608c160271db543c1bc5bd9fd033973b334a8c06820f3fdb8ae1ef57cab715.jpg)

![](images/9a601bf9601bbc88885b8f6137f5a5105d15ee4eed58fde734f1d88f0159876a.jpg)

![](images/a4c2919a384c5bf792d318481dfc82b85d49652f698164cd7b1da77a1dfe9d93.jpg)

![](images/bfaebc33bb8509038d577ddd1bbd96aa7a96d96cb7cb1073ea3d1a2675febe01.jpg)

![](images/9b4777edae384d389bb5e6f7d657fb3160128396b01299fc331dcc35b0fcdbca.jpg)

![](images/d201df0c91a478ed916a88fd381fead62405d1e4a33ed0f755effbd2dc80d32f.jpg)

![](images/4de441f25453ec31c55a14a797c25b4d4a28eb169f9424218b95ab3c72c0e12d.jpg)  
Extended Data Fig. 3 | See next page for caption.

Extended Data Fig. 3 | Regulation of neural and non-neural cell fates by morphogen timing and morphogen concentrations. a-k, Most significantly enriched or depleted clusters for each morphogen after single time point pulses (Timing) or prolonged exposure to concentration steps (Concentrations) in HES3-derived organoids. P-values were derived using two-sided Fisher’s exact test with Bonferroni correction. *** p-value $< 0 . 0 0 1$ , $^ { \ast \ast } 0 . 0 0 1 \cdot \mathsf { p }$ -value $< 0 . 0 1 , \ ^ { * } 0 . 0 1$ < p-value $< 0 . 0 5 .$ . Exact p-values can be found in Supplementary Table 3. l,

HCR in situ hybridization for FOXA2 and RARA comparing RA treatment conditions c1 and c5 (left) and HCR in situ hybridization for PTCH1 and NKX2-1 comparing SHH treatment conditions c1 and c5 (right) for WTC cell line. m, HCR in situ hybridization for HOXB2 comparing RA treatment conditions c1 and c5 for HES3 cell line. In panels l and m, images are representative of 3 organoids per condition.

![](images/ee03d2eeec4d7b3a7a041bc635f7385dd1c2e2f36ffb5ec9c9fc18ac933b363b.jpg)

![](images/4b6e8cdf7d6d0e123bc0d546c92bf759c38141e5cc4b88a5dd2940ddbb2ce861.jpg)

![](images/dc6caf2ef19077a91f4fc71dce576b8f648b5732c67445b9ab2d27f7216cf9a0.jpg)

![](images/bc10df9bb881a06df31f3449f1c9a3ef8e80df07ff4626f966c713b441d5466f.jpg)

![](images/ffc839316e68b73769c82b3e7573e0a25f648341cb81fd3473552983c0201891.jpg)

![](images/140e8dece07e2d3f16ad02df53fe015c8dd5a0537e6ab887e503ac6d6a8a506e.jpg)

![](images/2dac8c78bf142fdd3ad18216baf4c59ee43c215eb2dc2519884b13f50697bdaa.jpg)

![](images/c55767948c5116513128ae233918eb183b5915a262c0dedc5a7295f962e8e716.jpg)

![](images/e0508080a5bf37cb821c8190302fb96da31a0bd5eb1e8e30b8f594ee58c32d8d.jpg)

# Extended Data Fig. 4 | Comparing the effects of FGF8 versus SHH and BMP4

versus BMP7 treatment. Results shown correspond to the lines HES3 (single-cell RNA-seq analysis) and WTC (HCR image). a, Effects of different FGF8 treatment windows (left) and concentration steps (right) at early (day 3-14) and late (day 12-20) time windows on the abundance of telencephalic progenitor populations at 21 days. Bottom left: Spatial representation of the clusters enriched by FGF8 and SHH in a schematic representation of a ~ 4 GW human embryo. b, Effects of different SHH treatment windows (left) and concentration steps (right) on the abundance of retinal, telencephalic and hypothalamic progenitor populations in 21-day-old neural organoids. P-values were derived using two-sided Fisher’s exact test with Bonferroni correction. For panels a and b, *** p-value $< 0 . 0 0 1$ , $^ { \ast \ast } 0 . 0 0 1 \cdot \mathsf { p }$ -value $< 0 . 0 1$ , ${ \bf \dot { \bar { \rho } } } _ { } 0 . 0 1 { \bf < } { \bf p }$ -value $< 0 . 0 5 ,$ . Exact p-values can be found in Supplementary Table 3. c, HCR in situ hybridization for PTCH1 (hypothalamic marker gene and target gene of SHH signaling) comparing SHH treatment conditions c1 and c5. Cell line $=$ WTC. Images are representative of 3 organoids per condition. d, Dorso-ventral score values of forebrain single cells for different concentration steps of SHH and FGF8 (both given on days 3-14) with their corresponding controls showing higher ventralization in SHH-treated organoids, which reach the hypothalamic compartment. Horizontal bars depict the median dorso-ventral score across all cells categorized as telencephalic and hypothalamic progenitors for each condition. ${ \mathsf n } = { \mathsf { 1 2 } }$ for Ctrl (SHH experiment), $\mathsf { n } = 4 2 4$ for SHH c1, $\boldsymbol { \mathrm { n } } = 2 7 1$ for SHH c2, $\mathbf { n } = 3 7 9$ for SHH c3, $\mathtt { n } = 3 8 0$ for SHH c4,

$\mathsf { n } = 3 6 1$ for SHH c5, ${ \mathsf n } = { \mathsf { 1 7 } }$ for Ctrl (FGF-8 experiment), $\boldsymbol { \mathrm { n } } = 4 4 6$ for FGF-8 c1, ${ \bf n } = 2 3 9$ for FGF-8 c2, ${ \mathfrak { n } } = 5 2 6$ for FGF-8 c3, $\scriptstyle \mathtt { n } = 4 0 7$ for FGF-8 c4 and $\boldsymbol { \mathrm { n } } = 4 7 2$ for FGF-8 c5. e, Anteroposterior scores for telencephalic progenitors treated with SHH or FGF8 concentration steps on days 3-14. Vertical bars depict the median dorso-ventral score across all cells categorized as telencephalic progenitors for each condition. ${ \mathfrak { n } } = 1 2$ for Ctrl (SHH experiment), $\mathsf { n } = 1 1 6 5$ for SHH c1, $\boldsymbol { \mathsf { n } } = 2 6 9$ for SHH c2, ${ \boldsymbol { \mathsf { n } } } = 2 7 4$ for SHH c3, $\mathtt { n } = 3 0 4$ for SHH c4, $\mathtt { n } = 3 5 6$ for SHH c5, ${ \mathsf n } = { \mathsf { 1 7 } }$ for Ctrl (FGF-8 experiment), ${ \boldsymbol { \mathsf { n } } } = 4 3 9$ for FGF-8 c1, ${ \bf n } = 2 3 8$ for FGF-8 c2 ${ \bf n } = 5 2 3$ for FGF-8 c3, $\scriptstyle \mathtt { n } = 4 0 6$ for FGF-8 c4, and $\mathsf { n } = 4 7 0$ for FGF-8 c5. f, Volcano Plot showing the differentially expressed genes between the telencephalic progenitors of FGF-8 and SHH conditions, promoting the greatest increase in telencephalic progenitors (c3 on days 3-14 for FGF-8, and c2 on days 3-14 for SHH). Differentially expressed genes were obtained by applying the Wilcoxon rank sum test for differential expression analysis. P-values were then subjected to Bonferroni correction for multiple testing. g, Endogenous FGF8 expression in telencephalic progenitors in response to SHH or FGF8 concentration steps applied at the same time window. SHH expression is not shown, as it consistently yielded zero values. h, UMAP representation of cell fateshifts under BMP4 and BMP7 treatment in comparison to control. Only cells from the BMP concentration steps experiment are shown and are coloured by cluster. Legend with relevant clusters is shown below. i, Heatmap showing differentially expressed genes in ectodermal cells from control, BMP4 or BMP7 conditions.

![](images/e61ca8f86049c8903f1b30a5e5c5c393dfb5d7a9240ae52220d9f33848869123.jpg)

![](images/b8d398b93523f441e23b0f6f3a96cabf545ada6ad3f42faf9fe04f434fce37b9.jpg)

![](images/1edf3807d56dc059e29f86dcf22ab767d9817264c6da4cefe101bc1eba3c7081.jpg)

![](images/23099b12519980860f9e42eb8026bdf10d35559176a474e0188f5f654b810436.jpg)

![](images/b7431f2dd2abf98ee5ccaaa726f6705f8b2df0944a6f2c5817fb5ab9230979d2.jpg)  
Extended Data Fig. 5 | Correlations between regulon activity and morphogen timing and concentration. All results correspond to the hESC line HES3. (a-c) Scatterplot showing the relationship between correlation to timing (x-axis) and concentration (y-axis) of morphogen-associated regulons, with selected regulons labeled. a,b, Scatterplots of RA- and BMP4-associated regulon correlation to timing and concentration. c Scatterplot of the top 20 weighted BMP7-associated regulons correlation to timing and concentration, showing   
roughly equal dependency on concentration and timing. d, Lollipop plot showing the correlation of regulon activity (weights>200) to XAV939 treatment timing. e, Lollipop plot showing the correlation of regulon activity (weights>200) to CHIR concentrations. In d and e, the size of the lollipop circle represents the weight of the corresponding association to the morphogen, and the color represents the cluster where the regulon is most enriched. The top regulons with associations to timing surpassing weights of 200 are shown.

![](images/0cbaef4761dfd17ea0e5ec4d353ab59607c6d8d6601ee4cbeb4528ffbd81a59a.jpg)

![](images/caf47ef61bae32486d3b09e29f8a81f188f5a5a335ba820d7067a44827102ce8.jpg)  
Pluripotent Stem Cells 2Neuroectoderm   
3Neuroepithelium   
4Telencephalic Progenitors   
5Cortical Hem/Dienc.Prog.   
Retinal Progenitors   
7Hypothalamic Progenitors   
8Hindbrain Progenitors Spi   
9SpinalCord Progenit   
10Posterior Floor Plate   
12PNS Progenitors   
13PNS Neurons   
14 CNS Neurons   
15 Non-Neural Ectoderm   
16Mesenchymal Cells   
17 Endoderm-derived   
18Extraembryonic Tissue

![](images/a0a70d3a9d380e5b747e03f5dff57517b07cee9fe7ceda913185ff67f6769100.jpg)

![](images/b115a658a5bc2a555e088e9a3a9d909757ac2b7d4cccf35b7c0ce0ed0884fb83.jpg)

![](images/6a3f5ef79c66336cb43f6f57e60f7a82ca5d18f2a9f8a0505eced8cc63cf207d.jpg)

![](images/0d66ae39941e91391008a9260f634ada157e5db9626213d37500431aa092b89e.jpg)

![](images/82bdcb507cacc2a87d6e6080084a2b338cb0e4a3d7b9af3267008670c6cd329e.jpg)

![](images/f277ffbbea4e3de14823e53c4af14038c6e4a3443d45ba5973793fb568198b3b.jpg)

![](images/cef43d35998a8269e51df82f63bc2133658f4c955fec3905497926818b8b2259.jpg)

![](images/a16eb0107057465ba74cf568453ff10ad503e76608b461dbe32fca669f0b8d8d.jpg)

![](images/3e9c2b56248e06a40e08a0f1120ac2ac33a92caad7868408972ee43ac0fd7ae7.jpg)

![](images/01cf80c5b497d8bb584cb56de188587be475627cd43a573e1c9632360bd90fc0.jpg)

![](images/a0d9f2564c6b316a3ffe3a5263865a4f501703d4e939967b08c9f76c105e2ad4.jpg)

![](images/a6c2437963f3fc23130cec005ec4ea18cd7bf0d558d6c0d69756995815dd06ee.jpg)

![](images/8f3f6cd364119c4b21fb5a31ae823db9b77243239f414acacaa230ddb03023a8.jpg)  
Extended Data Fig. 6 | Morphogen combinations regulate neural cell fates (WTC). All plots in this figure are related to WTC. a, Pie charts indicating cell types distributions of each coordinate of the morphogen treatment panel. Pie charts with gray background correspond to single morphogen treatment. B3 serves as a control, without any morphogens added, and is calculated as the average of all control conditions for each organoid batch. b, Pie charts indicating cell types distributions of each coordinate of the morphogen treatment panel with addition of FGF8 on top of the corresponding morphogens. c, Top, example projection of MMD distances between conditions with and without FGF8 in a common PCA space. The colors of each dot represent the morphogens and concentrations that compose the treatment. MMD, Maximum Mean Discrepancy. Bottom, quantification of MMD distance between each morphogen treatment and its equivalent with FGF8 on top. d, Top, example projection of MMD distances between treatments using two separate morphogens and their respective combination in a common PCA space. Bottom, quantification of MMD distances between each morphogen treatment and their respective combination.   
Smaller MMD distances between two conditions imply more similarity. e, Top, example projection of single morphogen treatments, the expected result of their additive combination and the observed result of their combination in a common PCA space. Non-Negative Least Squares (NNLS) Residuals indicate whether the combination of morphogens deviates from the additive model of single morphogen-treated conditions. Bottom, quantification of NNLS Residuals for each combination of morphogens. f, Enrichment of hindbrain vs. posterior floor plate in different conditions under RA, SHH and FGF8 treatment. The basal levels of posterior floor plate and hindbrain progenitors under treatment with only RA are shown with a discontinued line in purple or pink, respectively. g, Bar plots showing regulon activation relative to control in RA- and SHH-high conditions where interactive effects were detected. Dotted lines represent the expected regulon activity in case of additive effects. The colors of circles in the baseline represent the morphogen condition and follow the same code as panels c-e. h, Comparison of baseline activation of each interactive regulon in control organoids (without morphogens) across hPSC lines.

![](images/05cadddc29e6bb88346bc560cf7b4fe72b581a233abbb450bb48d906437f9ee6.jpg)  
a

![](images/155cf21de5791825e042f277ae9bd1109ffb8d27a2648875d34536cc57b27ceb.jpg)  
b

![](images/07248958b53291b1df802abaa9d75b45f8d6bc71d7b5f6edc6f5969467bdc1c4.jpg)  
C   
WTC

![](images/9583be5f81ae74971fb6e9a9afa90c938d3ae29e668106756a72e81a8cb12ddb.jpg)  
d

![](images/572b3c433206d98e37dd20237782428a1a3d20f4b58048814ad34fd8b428c508.jpg)

1 Pluripotent Stem Cells   
2Neuroectoderm   
3Neuroepithelium

4 Telencephalic Progenitors   
5Diencephalic-Cortical Hem Progs.   
GRetinal Progenitors

7 Hypothalamic Progenitors   
8Hindbrain Progenitors   
Spinal Cord Progenitors

四 FOXA2+ cells  
1 Neural Crest   
12 PNS Progenitors

PNS Neurons   
14 CNS Neurons   
TNon-Neural Ectoderm

Mesenchymal Cells 17 Endoderm-derived Tissue 18Extraembryonic Tissue

![](images/8d830dc970780de8b7dbbd363f8d21d837201f26064acc9136987ae67dc57e0c.jpg)  
f   
Media change regime

![](images/217b89d80b927b5e43d983cb0aeea592a15b0ff9702c22368c91a628d8db4aa9.jpg)  
Date of aggregation

![](images/c9f35d98b3c3ca8de1a430df2452fcda3c10e339b2762694f50fe364124ec091.jpg)  
g

![](images/353cd2bb729adfc60dcedadda485e63d280d579d3551c50bf51da93ac79b0f22.jpg)  
h

![](images/6c650ed99613afb4e47a96ed4e87ac7cea5053981533c049d4137f938091fe10.jpg)  
Last passage number

![](images/a56f61153654ec9c18e21c7a6b25b61a9bdf689fd09bfadc3e3f3a9a64805795.jpg)  
Days hPSCs in culture

![](images/d9144a191d04a1f941caeaac7ca49615311f7179ff500e11a411dff03f3d7d08.jpg)  
BMP4

![](images/c407cc2bf7985a62463bde25525fb8cf9f6f6b0708093d49012c40d8efce688b.jpg)  
BMP7

![](images/5633c48edc8a807b7dad8960d100c604446686555a5fc767c7c6d998da4b9c6b.jpg)  
FGF-8

![](images/e4c85042ffd62b03c9ec755ab29940e7513b628ea5c3df0917ca736f1274f95a.jpg)  
hPSC plating dilution

![](images/4d5a8e0a243b7fce752e12639101e5dc1497de5be6ee0c27ee1dec404580092b.jpg)  
Split or thawn

![](images/fce226682ad699d160a89a8093c775f059e61844669b62d59c7db8fcbee567af.jpg)  
j

![](images/9298d621ce3754160ca08021cd7b8aee93bb105a70298183d5696a31dcfb7555.jpg)

![](images/9c3681a1843cbce0026513b87945af70754bef068a7b3c0daa674d64b22881fe.jpg)  
Extended Data Fig. 7 | See next page for caption.

Extended Data Fig. 7 | Comparison of patterning variability in the presence and absence of morphogen treatment. a, PCA projection of summarized control samples colored by cell line of origin. Each dot represents one pool of 4-16 organoids from the same line that were exposed to a certain morphogen treatment in each experiment/batch. b-d, Bar plots showing last passage number, days in culture, total passage number (top) and stacked barplot showing proportion of cell types (bottom) for each experiment for HES3 (b), WTC (c), H9 (d). The bottom line indicates the month when each experiment was conducted. T1-3, Timing experiments 1-3; C1-4, Concentration experiments 1-4; O1-2, Combination experiments 1-2; C/O, Concentration and combination (mixed) experiment; GT, Gradient Timing experiment (data not shown); e, Schematic indicating the medium change regime for each experiment. Black cells indicate a medium change event. f, PCA projection of summarized control samples colored

by medium change regime (as indicated in e), date of aggregation, last passage number, days in culture, plating dilution, split or thawn hSC source. Each dot represents one pool of 4-16 organoids from the same line that were exposed to a certain morphogen treatment in each experiment/batch. g, UMAP projection of summarized experiments, with each sample colored by cell line of origin. h shows the same projection but only control samples are highlighted for each cell line. i, UMAP projection split by morphogen identity for BMP4, BMP7 and FGF8 concentration experiments, colored by cell line of origin. j, Cell type composition of neural organoids exposed to increasing concentration steps of BMP4, BMP7 and FGF8 (late exposure, from day 12 to 21). Top, WTC organoids, middle, HES3 organoids, bottom, H9 organoids. Cell type colour legend is identical to b-d.

![](images/c5da3d951e047897d016176fda4e0859546671fe24b047ca4f2cbeb8363b334f.jpg)

![](images/01e09d67ee5c0424de02cb05cfbe2101f7064e82494404a85f11d5e14166e31f.jpg)

![](images/8979fb3dad0a510e06b39f35788edb8bfeb16af76c4a009e9ff9ff68f01506fa.jpg)

![](images/62118d93d5024c164a52dd128c09ada8b1a42014e6685ee6d7b2e648c4b3362e.jpg)

![](images/92f914a1e3f4dc1bad6b2935a2f634ceb2baacf9db7f78bd99c0afb28eb3590e.jpg)

![](images/2f8c126a92e2b173ab7b0aac7badd64b23beffed54a527a401b712cccb16d5c2.jpg)

![](images/706cc80f38de34a9fd38a5a1b453bc4642999dc0ae72fdc936eda5ba4c4ca5bc.jpg)

![](images/28cf20a9242b0c3653c6f8e314989df626ff30fb7a59e8c14f15a21b4b7726dd.jpg)

![](images/418164880af04c8ecf08a1c4a0eaeae794599e7ee90bccfe1b4a7b577953ad70.jpg)

![](images/e78fc2a21cfcae224b75f273007626bad21fe37b1ebd79a42d451e209eba6d55.jpg)

![](images/77e851179bac4e0308dfbef0254fb565f2db29d5f10da69f53fb689c215f6763.jpg)

![](images/737253bcaa56732aa97792ac32ee6772bee6ae22d57b37d8eeaddb54a6063460.jpg)

![](images/fb3df2f9fb324658a61334cc0f9f19b6435da6f74b34b83229bf7633607f793c.jpg)

![](images/9c8cfce3369286daf4800d06841b5c5cf12911a51ef0be7d0bdde73af2179461.jpg)

![](images/5a513edf1bab3e7ea87fc25e22e13752cb0dc9165d045a58ed76845ed0f3b84e.jpg)

![](images/2843e3c709eac291e457644fd3cbd0a714ae5bc69ee12e057e18d8bb87eba32b.jpg)

![](images/eb136303893da2e5b63a37d4601d6d62336a5ce384212714320106b034afe15c.jpg)

![](images/754b7042d0019b5dad49ee853fc176fa9f5ee05503f8b898a3e9ae278bcfe4a0.jpg)

![](images/6ad875d6805d1ee7c47db7fb020101d08f930bb3b2a8826897e63fb0fc8bf80e.jpg)  
Extended Data Fig. 8 | See next page for caption.

# Extended Data Fig. 8 | Annotation of regionalized patterning reproducibility screen single-cell dataset and projection to primary reference data.

a-b, RSS-UMAP projection of data, colored by treated morphogen (a) or experimental batch (b). c-d, Dotplots showing cluster marker expression for the entire patterning reproducibility screen dataset, showing cell class markers (c) and brain region markers (d). N.ectoderm, Neuroectoderm; N.epith., Neuroepithelium; C.H.,Cortical Hem; PNS, peripheral neural system; CNS, Central Nervous System; N.C, neural crest; C.P., choroid plexus; P., progenitors; N. neurons; Non-n. ectod, non-neural ectoderm. e, Dotplots showing cluster marker expression for the CNS neurons subset. GLUT., glutamatergic; GABA, GABAergic; GLY, glycinergic; MGE, Medial ganglionic eminence; CHOL, cholinergic; PNS, peripheral neural system; N. neurons. f, UMAP of the human primary reference atlas radial glia subset28, colored by dissected regions. g, UMAP of the primary reference, colored by the max presence scores across all control and treatment conditions in patterning reproducibility and patterning condition screen. h, RSS-UMAP projection of patterning reproducibility screen

and patterning condition screen, coloured by transferred cell class (left) and dissected brain region (right) of human primary reference atlas. i, Boxplots showing pair-wise MMD (left) and E-distance (right) between pairs of conditions derived from different hPSC lines exposed to the same morphogen treatment and neural induction method. Each dot represents a distance between two cell lines when receiving the same morphogen treatment and undergoing the same neural induction method. ${ \mathfrak { n } } = 2 4$ for each category. j, Boxplots showing pair-wise distances between pairs of conditions derived from different hPSC lines exposed to the same morphogen treatment and neural induction method. Each dot represents a distance between two cell lines when receiving the same morphogen treatment and undergoing the same neural induction method ${ \mathfrak { n } } = 3 2 6$ for each category. MMD, maximum mean discrepancy; E-distance, energy distance. For panels i–j, boxplots are shown with the median indicated, where the boxes show the quartiles of the measurement and the whiskers, the 1.5 IQRs of the lower and upper quartile.

![](images/12ae0c2e10fdb57df48c05469fa7589f8aaa952f36022349606da949a0d4a183.jpg)

![](images/23a238b2c577a6f83d03349013d18f8428ae158e398aa812315f6996690d27d8.jpg)

![](images/a488db733b163aad4773b47eb091fae085c1b9a2c2ecaa5f09af69f1f53da3bc.jpg)

![](images/9cfd7ac4664974db28c66086327809970cbf3341e6bf851dd7a5f6322c9aab76.jpg)

![](images/0d8afa32497d33aa7d3af6c921793b9b759d789ae7038254ac1b9a19a1be0a02.jpg)

![](images/4166693142cdd6dcb95e9ff3a366e1054fd575c6cdeec48479d39217be92f479.jpg)  
Extended Data Fig. 9 | See next page for caption.

Extended Data Fig. 9 | Comparison of patterning variability in the presence and absence of morphogen treatment. a, Stacked barplots, showing the cell type composition of each condition for H1 (left), WTC (middle) and WIBJ2 (right)-derived organoids, split by experimental batches. Concentrations are indicated by c1-5, treatment time windows are indicated by t1-t5. Cell types colour codes are identical to panel b. b, Barplots (left) show total number of cells sequenced and percentage of cells in each cluster per condition in the morphogen reproducibility experiments. Heatmap shows enrichment (orange) and depletion (purple) of each cluster across conditions (right). All results are presented split by cell line. c, Boxplots showing distribution of percentage of progenitors, neurons and off-target cell types, split by neural induction approach, with the median indicated, where the boxes show the quartiles of the measurement and the whiskers, the 1.5 IQRs of the lower and upper quartile. NPC, neural progenitor cells; off, off-target cell types. Statistically significant compositional differences were estimated using a linear model, implemented in the speckle package, followed by 2-sided t-test. P-values were FDR adjusted using

Benjamini-Hochberg procedure. Exact adjusted P-values are 0.28 NPC, 9.4*10-11 for Neurons and $3 . 3 ^ { * } 1 0 ^ { - 5 }$ for off-target. $\boldsymbol { \mathrm { n } } = 4 8$ for each category, samples being each organoid. d, Scatterplot showing enrichment of cell types over control for patterning reproducibility (y-axis) and patterning condition screen (x-axis) for WTC (left) and H9 (right) cell lines. Shape of the dot indicates the morphogen treatment condition, color indicates thecell type. Datapoints aligning with the diagonal represent treatments that are highly reproducible in the two screening setups. e, UMAP of the integrated human neural organoid cell atlas (HNOCA), colored by cell class (left) and brain region (right) as provided in the original publication. PSC, pluripotent stem cell; N.epith, neuroepithelium; NPC, neural progenitor cell; IP, intermediate progenitor; OPC, oligodendrocyte progenitor cell; CP, choroid plexus; EC, endothelial cell; NC, neural crest; MC, mesenchyme. f, UMAP of the integrated human neural organoid cell atlas, colored by the max presence scores across all control and treatment conditions in patterning reproducibility and patterning condition screen.

![](images/ddff70b277f1dc13093d3432515f993b710c27dc06a929e6848138f0626472a7.jpg)

![](images/0b2da128c8a193d22c3842af42430dfa0d088eb32d770a02171096ae473f742a.jpg)

![](images/830859daaa22f00cde80e1b019a00313ef028c04d446c33cb041b22fe920c66b.jpg)

![](images/84da23f9954af299a0e8e32efac3159cfafa7cedbaa22abc4043d4caecda7019.jpg)

![](images/a619c8b7eb2d076c8369a3e21a2f0e15c7f0356cc58310a8a6c59181ebf4278c.jpg)

![](images/c1f94e4b0224e6ee8b925276c419a18537a46db7aca1eaa5740d01ab22788df6.jpg)

![](images/58adc620157b2158ae5fd1d5bca1d7119601a53c351c9ee4d785e31cf32e6e91.jpg)

![](images/7a0ac6e7a59e1aa2e2c258460b189dca95c59e5262ab6dec919434a52e978c95.jpg)  
Extended Data Fig. 10 | See next page for caption.

Extended Data Fig. 10 | Characterization and data integration of MiSTR and MiSTR-like organoid cultures. All experiments were performed with the hESC line H9. a, b, Expression patterns of key forebrain patterning genes across sections A-E in MiSTR tissue (a) and MiSTR-like organoids (b), showing a tendency towards higher ventralization in organoids, sampled at day 21. For panel a, $\mathtt { n } = 3 6 8$ for A, $\mathsf { n } = \mathsf { 1 9 0 2 }$ for B, $\mathsf { n } = 4 0 4$ for $\mathbf { C } , \mathbf { n } = 2 1 5 2$ for D, $\mathtt { n } = 1 5 6 2$ for E. For panel b, $\mathtt { n } = 9 6 7$ for Control, $\boldsymbol { \mathrm { n } } = 4 8 3$ for A, ${ \bf n } = 9 5 5$ for B, $\boldsymbol { \mathsf { n } } = 6 6 9$ for ${ \mathsf { C } } , { \mathsf { n } } = 1 1 4 4$ for D, $\mathsf { n } = 9 9 7 $ for E. For panels a-b, boxplots are shown with the median indicated, where boxes show the quartiles of the measurement and whiskers show the 1.5 IQRs of the lower and upper quartile. c, UMAP resulting from different methods showing the robustness of the integration, colored by sample source (top) and segment (bottom), sampled at day 21. d, Distribution of MiSTR (brown) and MiSTR-like organoid cells (orange) across the binned DV ranks, showing coverage of the same dorso-ventral domains at different frequencies, sampled at day 21. e, Dotplots showing cluster marker expression for the dataset at day 21. Annotations are kept consistent with Fig. 6c: 1-Cycling Telencephalic Progenitors, 2-Cortical-PSB-LGE Progenitors, 3-LGE-derived Interneurons, 4-MGE Progenitors, 5-MGE-derived Interneurons, 6-PoA / Hypothalamic Progenitors, 7-Hypothalamic Neurons, 8-Floor Plate, 9-Unknown. PSB, Pallial-Subpallial Boundary; LGE, Lateral Ganglionic Eminence; MGE, Medial Ganglionic Eminence; PoA, Preoptic Area. f, Fluorescence image showing NKX2.1-GFP expression in control MiSTR tissue cultured in the absence of PDMS microfluidic tree. This culture was performed under patterning conditions for segment D, and the image (representative of 3 cultures under D conditions) was taken on differentiation day 12. Induction patterns were similar across

other 2D MiSTR cultures under different morphogen conditions. g, UMAP projection of Harmony-integrated single-cell RNA-seq data from MiSTR and organoid experiments, day 9, colored by cell type. h, UMAP resulting from different methods showing the robustness of the integration, colored by sample source (top) and segment (bottom). i,j, Cell type composition of each segment from MiSTR tissues (not h, but i) and separately patterned organoids (not i, but j), sampled at day 9. k, Dotplots showing cluster marker expression for the dataset at day 9. PSB, Pallial-Subpallial Boundary; LGE, Lateral Ganglionic Eminence; Prog., progenitors. l, Forebrain axis score ranking of cells from each experimental setup, representing shifts from anterodorsal identities (higher ranks) towards posterior-ventral identities (lower ranks). For each of them: left, ridge plot showing distribution of cells along FBaxis_rank values; middle, jitter plot showing the distribution of each progenitor type along the FBaxis ranking (most dorsal cells at the top, most ventral cells at the bottom); right, same jitter plot showing separately each MiSTR segment and organoid condition, sampled at day 9. m, Distribution of MiSTR (brown) and MiSTR-like organoid cells (orange) across the binned DV ranks, showing coverage of the same dorsoventral domains at different frequencies, sampled at day 9. n, Boxplots showing distribution of percentage of progenitors, neurons and off-target cell types, split by tissue source at day 9 (left) and day 21 (right), with the median indicated, where the boxes show the quartiles of the measurement and the whiskers, the 1.5 IQRs of the lower and upper quartile. $\boldsymbol { \mathsf { n } } = 5$ for MiSTR and $\boldsymbol { \mathsf { n } } = \boldsymbol { \mathsf { 6 } }$ for organoids category for each timepoint and cell class. NPC, neural progenitor cells; off, off-target cell types.

# Reporting Summary

NaturePortfolioishestomproethereproducibitoftheworkthatwepublishhisformprovidesstructureforconsistecandtransparency inreporting.Forfurtherinformationon NaturePortfoliopolicies,seeourEditorialPoliciesandtheEditorialPolicyChecklist.

# Statistics

Foraltatisticalalysecofiatthefolowingitemsepresentintiurelegend,tblelegend,aintextoretostio

n/a|Confirmed

□区Theexact sample size (n)foreach experimental group/condition,givenas adiscrete numberand unit of measurement   
□区Astatement on whether measurements weretaken from distinctsamples orwhetherthe samesample was measuredrepeatedly   
  
□区A description of all covariates tested   
区Adescription ofany asumptions orcorrections,such as tests of normalityand adjustment formultiplecomparisons   
  
$P$ value noted   
区For Bayesian analysis, information on the choice of priors and Markov chain Monte Carlo settings   
区Forherarchicalandcomplexdesigns,identicationoftheappropriatelevelfortestsandfullreportingofutcomes   
区 Estimates of effect sizes (e.g.Cohen's d,Pearson's r),indicating how they were calculated

# Software and code

Policy information about availability of computer code

Data collection

Forthecollctiofligt-sheetliveimagingdatatheViventisivesoftware(ViventisMicrosopy)wasused.Frtimecousegingof MiSTR-ikeneuralprogenitors,aNikonTiwithspiningdiskmoduleandNSElementssoftwarewasused.HCRimagingdatawascolected with a Zeiss LSM980 microscope using the ZEN Blue software (v3.5.093.00008).

Data analysis

ScriptsreproducingthemainanalysesinthisstudyareavailableinGitub(htps:/gitubcom/quadbiorganoid_paterning_sre).ge analysis was performed using Fiji (lmage J2, version 2.14.O/1.54f)

eve

# Data

Policy information about availability of data

Allmanuscriptsmustincludeadataavailabitystatement.Thisstatementshouldprovidethefollwinginformationherealicable:

- Accession codes, unique identifiers,or web links for publicly available datasets   
- A description of any restrictions on data availability   
-For clinical datasets or third party data,please ensure that the statement adheres to our policy

Rawandproclea

# Human research participants

Policy information about studies involving human research participants and Sex and Gender in Research.

<table><tr><td>Reporting on sex and gender</td><td>This study includes data from five different hPSC lines, two of them with XX karyotype (HES3, H9, WJB2) and two of them with XY karyotype (WTC, H1). The sex of the PSC donor was not considered for study design nor data analysis.</td></tr><tr><td>Population characteristics</td><td>Population characteristics of the PSC donors were not taken into account in this study.</td></tr><tr><td>Recruitment</td><td>No human participants were recruited for this study.</td></tr><tr><td>Ethics oversight</td><td>Stem cell experiments with WTC, Wjb2 hiPSCs, H9, H1 and HES3 (NKX2.1GFP/w) hESCs were approved by the Bundesamt für Gesundheit (Swiss Health Federal Office) with disposition number 606.0000-1/31 / 19.018224; and by the Ethikkommission Nordwest- und Zentralschweiz (Ethics Commission for Northern and Central Switzerland).</td></tr></table>

# Field-specific reporting

Pleaseselecttheonebelowthatisthebestfitfoyourresearch.Ifyouarenotsurereadtheappropratesectionsbeforemaingyourelection.

区Life sciences

Behavioural & social sciences

Ecological,evolutionary& environmental sciences

Fora reference copy of the document with allsections,see nature.com/documents/nr-reporting-summary-flat.pdf

# Life sciences study design

<table><tr><td>Sample size</td><td>No predetermined sample size calculation was performed. For comparison between morphogen conditions, n was determined as the number of cells from each condition passing QC controls. Minimum 3 organoids per condition per cell line were used.</td></tr><tr><td>Data exclusions</td><td>Cells not passing a QC control of &lt;10% mitochondrial genes and &gt;1000 genes detected were filtered out of the datasets.</td></tr><tr><td>Replication</td><td>Since organoid batches are subset to substantial variability in regional identities, cell type composition of each morphogen treatment was compared to that of a control condition that was not subject to any treatment, as a normalization method for batch effects. We replicated some of the morphogen treatment conditions, compared cell type enrichments versus control and generally found the same trends in cell-type enrichment. Whenever the trends were not consistent across replicates, we disregarded the effects of that particular morphogen treatment. While only HES3-derived organoids were exposed to all the morphogen treatments, we also evaluated the reproducibility of some treatments in organoids generated from other stem cell lines and report varying results in main Figure 4 and Extended Data Figure 7 and 9. We hypothesize that this variability stems from biological phenomena and highlight the need for further investigation in future studies.</td></tr><tr><td>Randomization</td><td>Experiments were not randomized. The allocation of developing organoids to experimental groups (morphogen conditions) was determined by their position in a 96-well plate. Usually, all organoids in the same column were allocated to the same morphogen treatment. To minimize positional effects, we avoided using the corners or edges of the plate (usually subject to culture artifacts) and included multiple control groups (one in each plate) within the same experiment.</td></tr><tr><td>Blinding</td><td>Investigators were not blinded to group allocation during data collection nor analysis. Since investigators were treating organoids with morphogens, it is impossible to perform the experiments with blinding. For scRNA-seq experiments organoids were randomly picked without any prescreening.</td></tr></table>

# Reporting for specific materials, systems and methods

# Materials & experimental systems

n/aInvolved in the study

□Antibodies   
Eukaryticellihes   
Palaeontologyandarchaeology   
□ Animals and other organisms   
Clinical data   
区Dual use research of concern

# Methods

n/aInvolved in the study

chIP-seq   
Flow cytometry   
MRl-based neuroimaging

# Antibodies

Antibodies used

See Extended Data Table 2 and Methods "Cellhashing (CITE-seq)"

Validation

Each lot of this antibodyis quality controltested by Biolegend through immunofluorescent staining with flow cytometric analysis and the oligomer sequence is confirmed by sequencing.

# Eukaryotic cell lines

Policy information about cellines and Sex and Gender in Research

<table><tr><td>Cell line source(s)</td><td>WTC, WIBJ2, H1 and H9 cells were obtained from the Allen Institute for Brain Science, HipSci resource and WiCell repositories, while HES3 cells were shared by the Kirkeby lab upon MTA agreement with Prof. Ed Stanley and Prof. Andrew G. Elefanty (Murdoch Children&#x27;s Research Institute, Melbourne). For details see Methods &quot;Ethics statement &quot; and &quot;iPSC and ESC culture&quot;</td></tr><tr><td>Authentication</td><td>For a subset of experiments (morphogen screen batches named &quot;AT3&quot;, &quot;OG1&quot;, &quot;OG2&quot;, &quot;SMG4&quot;, &quot;SMOG1&quot;) cells were authenticated based on the comparison of single-cell RNAseq reads to reference single-nucleotide polymorphisms from each PSC line. For patterning reproducibility experiment authentication procedure see Methods &quot;Demultiplexing of cell line identities&quot;.</td></tr><tr><td>Mycoplasma contamination</td><td>Regular PCR-based mycoplasma testing (Biological Industries) was performed to discard potential Mycoplasma infections.</td></tr><tr><td>Commonly misidentified lines (See ICLAC register)</td><td>None.</td></tr></table>