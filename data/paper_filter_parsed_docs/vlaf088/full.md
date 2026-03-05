# A method to unravel complexity in human peripheral blood B-cell subsets through multiomic cellular indexing of transcriptomes and epitopes by sequencing (CITE-seq) analyses

Nathan J. Meinhardt1,2 , Anthony J. Veltri1,4 , Cody J. Gurski1 , Sophia M. Valenti3 , and Bonnie N. Dittel1,2,�

1 Versiti Blood Research Institute, Milwaukee, WI, United States   
2 Department of Microbiology and Immunology, Medical College of Wisconsin, Milwaukee, WI, United States   
3 Medical College of Wisconsin Medical School, Milwaukee, WI, United States   
4 Present address: Bioinformatics Resource Center, Biotechnology Center, University of Wisconsin–Madison, Madison, WI, United States   
�Corresponding author: Versiti Blood Research Institute, P.O. Box 2178, Milwaukee, WI 53201-2178, United States. Email: bdittel@versiti.org

# Abstract

Classifying heterogeneous human B cells into discrete subsets based on surface phenotype alone remains a major challenge. We discovered a mouse splenic $1 9 \mathsf { \bar { M } } ^ { + } \mathsf { l g } \mathsf { D } ^ { \mathsf { l o w / - } }$ B-cell subset $( \mathsf { B D } _ { \mathsf { L } } )$ that induces proliferation of $\mathsf { C D 4 ^ { + } F o x p 3 ^ { + } }$ T regulatory cells, making them a therapeutic target for autoimmunity. Because they are rare and lack sufficient cell surface markers, a multiomics strategy is required to identify and track them in humans. The lack of correlation between mRNA expression levels and cell surface expression is a drawback to a transcriptome-only single-cell RNA sequencing (scRNA-seq) approach because “novel” cell populations identified by surface protein transcripts may prove impossible to validate. To that end, a method was developed using human peripheral blood (PB) $1 9 \mathsf { M } ^ { + } \mathsf { I } 9 \mathsf { D } ^ { \mathsf { I o w } / - }$ B cells as a surrogate. A flow cytometry gating scheme (CD27 vs IgD and CD24 vs CD38) capturing all major human PB B-cell subsets was utilized. $\mathsf { C D 1 9 ^ { + } l g M ^ { + } l g D ^ { \mathsf { I o w / - } } P B \mathsf { E } }$ cells were tagged with the 4 markers using cellular indexing of transcriptomes and epitopes by sequencing. Biaxial plots similar to flow cytometry were used to identify naïve, immature, and memory B cells, and then confirmed with scRNA-seq. These studies using a multiomic workflow allowed the identification of $1 9 \mathsf { M } ^ { + } \mathsf { I } 9 \mathsf { D } ^ { \mathsf { l o w } / - }$ B-cell subsets by cell surface expression that could subsequently be analyzed for unique transcriptional profiles.

Keywords: B cells, CITE-seq, flow cytometry, human, scRNA-seq

# Introduction

B cells are recognized within the adaptive immune system for their ability to continuously generate bone marrow–derived naïve B-cell subsets while maintaining a reservoir of antigenspecific memory cells that are poised for differentiation into antibody-secreting cells. We recently identified a novel mouse splenic B-cell subset that phenotypes within the follicular Bcell pathway with an $\mathrm { I g \dot { M } ^ { + } I g D ^ { l o w / - } }$ cell surface expression being its defining phenotype, ergo being named Bcell IgD low $\mathrm { ( B D _ { L } ) }$ ).1 $\mathrm { B D } _ { \mathrm { L } }$ are of interest because they interact with $\mathrm { C D } 4 ^ { + } \mathrm { F o x p } 3 ^ { + }$ T regulatory cells (Tregs) in a glucocorticoidinduced tumor necrosis factor receptor- ligand–dependent manner, inducing proliferation of Tregs, thereby maintaining their homeostatic levels.1,2 Tregs are essential for maintaining tolerance against self-antigen and restraining autoimmune responses.3,4 Indeed, increasing the number of endogenous Tregs is considered a therapeutic strategy for the treatment of autoimmunity.5 Our goal is to leverage $\mathrm { B D } _ { \mathrm { L } }$ in a therapeutic strategy to increase and subsequently sustain Treg numbers. However, to achieve that goal, we must first identify human splenic $\mathrm { B D } _ { \mathrm { L } }$ . Humans are much more antigen experienced than laboratory mice, leading to complex memory and plasma cell populations consisting of numerous subsets that can vary greatly between individuals. This complexity makes finding human $\mathrm { B D } _ { \mathrm { L } }$ extremely challenging given that numerous human Bcell subsets can contain $\mathrm { I g \mathrm { \overline { { M } } ^ { + } I g D ^ { l o w / - } F } }$ cells.

Here, we developed a method to analyze the complexity and identify of human $\mathrm { I g  M ^ { + } I g D ^ { l o w / - } }$ peripheral blood (PB) B cells using a combination of flow cytometry, single-cell RNA sequencing (scRNA-seq), and cellular indexing of transcriptomes and epitopes by sequencing (CITE-seq). scRNA-seq has become the gold standard for analyzing transcriptional heterogeneity at single-cell resolution. This technology has been used to profile B cells in several different tissues including bone marrow, PB, and gut-associated lymphoid tissue.6–10 The power of scRNA-seq analysis lies in its ability to identify discrete cell clusters based on transcriptional signatures generated by measuring the number of copies of unique mRNA per cell.11 While the total number of captured single cells as well as the number of reads sequenced per cell can be increased to optimize resolution, the main limitation of single-modality scRNA-seq is its inability to quantify protein expression. It is increasingly understood that mRNA levels within a cell do not correlate well with cell surface protein expression.12–15 This represents a major drawback to using a transcriptome-only scRNA-seq approach because any “novel” cell populations discovered based on the upregulation of surface protein transcripts may prove impossible to validate. scRNA-seq studies are routinely combined with an approach that can quantitatively and qualitatively evaluate protein expression such as conventional or spectral flow

cytometry or time-of-flight (CyTOF) mass cytometry. While all 3 methods allow for identifying or gating cell subsets of interest, only conventional and spectral flow cytometry can be used to interrogate cell transcriptomes by fluorescence activated cell sorting (FACS) purification followed by scRNAseq analysis. Flow cytometry and CyTOF have an upper limit for the number of cell surface proteins that can be examined, and subsets within sorted cells cannot be backgated on the cell surface proteins used for purification. To address those limitations, CITE-seq was developed as a multimodal phenotyping method that is compatible with current highthroughput single-cell sequencing platforms.16 This method uses oligonucleotides known as antibody-derived tags (ADTs) to combine protein and transcriptome measurements into an integrated readout with single-cell resolution. CITEseq provides more accurate and robust cell subset identification due to less signal dropout of ADTs when compared to mRNA levels alone.12,16,17 Additionally, the number of validated individual cell surface markers that can be targeted by an ADT in a single panel is currently well over 250.18 This number exceeds the current maximum number of markers used in a spectral flow cytometry panel because there is no signal collision that requires compensation.16,19

Here, we describe a reliable CITE-seq workflow allowing for the visualization and manual selection of cell populations through recreation of biaxial flow cytometry plots using ADT combined with scRNA-seq. This exciting approach allows multiple discrete populations with validated cell surface protein expression to be transcriptionally analyzed in a single experiment, bypassing the need for individual cell sorting prior to single-cell capture. Our results demonstrate the resolution of this CITE-seq strategy by identifying all major populations of human $\mathrm { I g } \mathrm { M } ^ { + } \mathrm { \bar { I } g } \mathrm { D } ^ { \mathrm { l o w } / - }$ PB Bcell subsets as well as 3 temporally distinct naïve Bcell subsets. While this method was designed to facilitate the identification of human splenic $\mathrm { B D } _ { \mathrm { L } }$ it can be adapted for the identification of any rare cell subsets that can be identified with CITE-seq reagents.

# Materials and methods

# PB mononuclear cell isolation

De-identified donor samples were obtained via leukocyte reduction system cones (Versiti Blood Center of Wisconsin, Milwaukee, WI, USA) and processed immediately upon delivery. Peripheral blood mononuclear cells (PBMCs) were isolated by Ficoll-Hypaque density gradient centrifugation at ${ 1 , 0 0 0 g }$ for 30 min. PBMCs were washed twice with RPMI at ${ 1 , 0 0 0 g }$ for 5 min. Viability was assessed using trypan blue exclusion and live cells were counted by hemocytometer. Aliquots of PBMCs ( $1 \times 1 0 ^ { 6 }$ cells/mL) were cryopreserved.

# Flow cytometry and FACS Bcell purification

Frozen human PBMC samples from 3 individual donors were thawed in a water bath at $3 7 ^ { \circ } \mathrm { C } .$ , then transferred dropwise into $\mathrm { R P M I } + 1 5 \%$ FBS. Cells were then washed twice in FACS buffer $( \mathrm { P B S } + 2 \%$ FBS) prior to staining. Single-cell suspensions of PBMCs $( 2 \times 1 0 ^ { 6 } )$ were stained with antihuman CD19-PerCP/Cy5.5, IgD-BV421, CD27-PE-CF594, CD24-PE-Cy7, and CD38-FITC (BioLegend, San Diego, CA, USA). After washing, cells were washed with $1 \%$ paraformaldehyde and analyzed on a FACSCelesta flow cytometer (BD Biosciences, San Diego, CA, USA) and data were analyzed using FlowJo v10 software (Tree Star, Ashland, OR, USA).

For FACS purification, human PBMCs were stained with anti-human CD19-PE/Dazzle 594 and IgD-BV421 from BioLegend, and IgM Fab Fragment-AF647 (Jackson ImmunoResearch Laboratories, West Grove, PA, USA) and sorted on a FACSAria (BD Biosciences). For single-cell analysis, B cells were gated and sorted as $\mathrm { C D 1 9 ^ { + } I g \bar { M } ^ { + } I g D ^ { l o w / - } }$ (0 to $1 2 \%$ surface IgD expression) or $\mathrm { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { h i } \left( > 7 0 \% \right. }$ $\mathrm { > } 7 0 \%$ surface IgD expression). A minimum of $2 \times 1 0 ^ { 5 }$ cells were purified for each donor.

# Antibody-oligonucleotide conjugate surface labeling, single-cell capture, and library preparation

To combine multiple sorted donor populations in the same run, individual sorted samples of cells $( 2 \times \bar { 1 0 ^ { 5 } } )$ were labeled individually with oligonucleotide-coupled cell hashing antibodies (antibody-oligonucleotide conjugate [AbSeq]), using the BD Sample Tag single-cell multiplexing kit (BD Biosciences) for 25 min on ice, followed by 3 total washes, each with a corresponding centrifugation at ${ 1 , 0 0 0 g }$ for $5 \mathrm { { m i n } }$ . The 3 samples were then pooled and labeled with anti-human AbSeq (BD) cell surface reagents CD21, CD27, CD38, and CD24 for 30 min at $4 ^ { \circ } \mathrm { C } .$ , followed by 3 total washes and centrifugations at ${ 1 , 0 0 0 g }$ for $5 \mathrm { { m i n } }$ . Cells were resuspended in sample buffer (BD Rhapsody Cartridge reagent kit), and between $3 \times 1 0 ^ { 4 }$ and $4 \times 1 0 ^ { 4 }$ cells were captured with the BD Rhapsody single-cell system following manufacturer instructions.20 mRNA gene expression libraries (Whole Transcriptome Analysis [WTA]), antibody tag libraries (AbSeq), and multiplexing libraries (Sample Tag) were generated following manufacturer instructions (BD Biosciences). All libraries were quality checked by Qubit and Bioanalyzer (Agilent Technologies, Santa Clara, CA, USA), pooled, and sequenced by Novogene (Novogene Corporation, Sacramento, CA, USA) using Illumina NovaSeq S2.

# Analysis of AbSeq data

FASTQ files were aligned to GENCODE GRCh38 using the Rhapsody analysis pipeline v1.0 (BD Biosciences) on Seven Bridges (https://www.sevenbridges.com) per manufacturer recommendations. The generated unique molecular identifier (UMI) count matrices were imported into R (v.4.2.1) and processed with the R package Seurat (v4.3).21 Each layer was normalized independently using Seurat defaults to adjust for sequencing depth variance across all cells. Data normalization was performed as follows: RNA UMI counts were normalized using sctransform22 and antibody UMI counts were centered using log ratio (CLR) normalization to account for nonspecific binding signal. Integration across patient samples was performed using Seurat Reciprocal Principal Component Analysis integration and data from both modalities were combined using weighted nearest neighbor (WNN).23 These corrected counts were used for subsequent clustering analyses.

ADT data were further analyzed using biaxial plots created in the interactive tool Bokeh (https://bokeh.pydata.org), which allowed for both the visualization and manual selection of individual cells. To best recapitulate flow cytometry plots, feature plots were generated with the CLR-normalized values of one ADT visualized on the x-axis while a second ADT was presented on the y-axis. Following visualization of the cells across both ADT axes, gates were manually drawn to select cells. The selected cell barcodes were then added to Seurat object metadata for subsequent clustering analyses.

# Trajectory analysis

Selected subpopulations of cells were analyzed using Palantir (v1.3.0),24 an algorithm that models trajectories of differentiating cells by measuring cell plasticity along the trajectory. Palantir generates a pseudotime ordering of cells and assigns a probability for each cell state to differentiate into a terminal cell state. Here, we performed trajectory analysis of manually selected naïve B cells to organize them along the developmental cell state. The root of the trajectory was defined as the state with the highest naïve Bcell signature based on differentially expressed gene (DEG) annotation and the terminal endpoints were determined by unsupervised analysis. Gene expression for plotting along trajectories was imputed and smoothed using the algorithm MAGIC25 prior to visualization.

# Results

# All major populations of human PB B cells were identified by both the IgD versus CD27 and CD21 versus CD27 classification schemes

One of the signatures of the human PB Bcell compartment is that it is composed of heterogeneous subsets, making comprehensive analyses challenging. Many studies focused on human PB B cells have used limited or inconsistent phenotypic markers that differ based on the study, making it difficult to draw comparisons between individual publications.26 The absence of an established classification scheme for human PB B cells has led to difficulty in assigning functional significance to individual markers, mainly due to the inclusion of multiple Bcell subsets within larger populations using limited cellsurface markers. To overcome these challenges, our first objective was to characterize major Bcell subsets in human PB using a standardized flow cytometry approach. We chose the classification scheme by Sanz and colleagues26 that successfully identified all major populations of human PB B cells using 6 cell surface markers: CD19, IgD, CD27, CD38, CD24, and CD21. While CD20 is helpful in identifying antibodysecreting cells, these populations can also be identified via CD27 and CD38 expression $\mathrm { ( C D 2 7 ^ { h i } C D 3 8 ^ { h i } }$ ).27–31 Here, we have applied this scheme to analyze B cells from healthy human PB donors. $\mathrm { C D 1 9 ^ { + } B }$ cells were gated on IgD and CD27, which segregated them into 4 quadrants: Q1, IgM-only memory, class-switched (CS) memory, and plasmablasts; Q2, nonclass-switched (NCS) memory; Q3, naïve and transitional B cells; and Q4, double negative (DN) B cells (Fig. 1A).26 Subsequent analysis of Q3 with CD38 and CD24 allowed for the separation of $\mathrm { C D } 2 4 ^ { \mathrm { h i } } \mathrm { C D } 3 8 ^ { + }$ transitional B cells from naïve B cells (Fig. 1B).32 These markers also revealed the presence of $\mathrm { C D } 2 7 ^ { - } \mathrm { C D } 3 8 ^ { - } \mathrm { C D } 2 4 ^ { + }$ NCS memory B cells and small populations of activated B cells and plasmablasts (Fig. 1B). These data reflect the consensus that CD27 is not expressed by all human memory B cells.33–35

The IgD versus CD27 classification scheme identified major B-cell populations in PB with a small set of markers. However, because IgM and IgD will be required to identify $\mathrm { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { l o w / - } }$ splenic $\mathrm { B D } _ { \mathrm { L } }$ for FACS purification in future studies, we needed to develop an alternative Bcell phenotyping panel that lacked IgD. To accomplish this, CD21 was utilized due to its ability to differentiate between resting and activated B cells within all major Bcell populations26 and was previously used to analyze human PBMCs.36–38 To validate this strategy, a different donor was utilized in which CD21 was substituted for IgD and when plotted with CD27,

similar cell populations were obtained in all 4 quadrants resolving PB B cells into activated memory (Q1), resting memory (Q2), naïve and transitional (Q3), and DN (Q4) B cells (Fig. 1C vs Fig. 1A).39 Furthermore, when applying CD24 and CD38 to Q3, as for Fig. 1B, this resulted in a similar resolution of transitional B cells from naïve cells (Fig. 1D). The validation of the CD21 versus CD27 classification scheme (Fig. 1C, D) provided confidence that CD21 can be substituted for IgD in a CITE-seq panel without sacrificing the ability to resolve naïve and transitional B-cell subsets. The substitution of CD21 for IgD removed the ability to resolve CS versus NCS memory B cells. However, this caveat can be overcome through identification of specific immunoglobulin (Ig) isotype expression in the transcriptome in downstream analysis strategies.

# Single-cell capture of FACS-purified $\mathsf { C D 1 9 ^ { + } l g M ^ { + } l g D ^ { \mathsf { l o w / - } } }$ human PB B cells stained with ADTs

Published studies from our lab have demonstrated that a functional $\mathrm { I g  M ^ { + } I g D ^ { l o w / - } }$ phenotype exists in humans with the ability to induce Treg proliferation in vitro like mouse $\mathrm { B D } _ { \mathrm { L } }$ .1 Due to pathogen and vaccine exposure, humans have more complex mature B-cell subsets than mice, many of which exhibit a $\mathrm { I g D ^ { l o w / - } }$ phenotype (Table 1).1,26 To gain further insight into this heterogeneous B-cell compartment, we leveraged our flow cytometry gating scheme to design an ADT panel specific for CD27, CD21, CD24, and CD38 with the potential to recapitulate flow cytometry findings (Fig. 1C, D) at the single-cell level using CITE-seq.

A total of 3 unidentified human PB donors were used, where $1 \times 1 0 ^ { 5 }$ $1 \times 1 0 ^ { 5 } \mathrm { \ C D 1 9 ^ { + } I g M ^ { + } I g D ^ { l o w / - } }$ PB B cells were FACS purified from each donor (Fig. 2A). To minimize nonspecific B-cell activation during the FACS purification process, we chose an IgM Fab fragment antibody specific to the $\operatorname { F c } _ { 5 \mu }$ portion of the human IgM heavy chain. As a control, $\mathrm { C D 1 \dot { 9 } ^ { + } I g M ^ { + } I g D ^ { h i } }$ B cells were also FACS purified from donor 3. The purified B cells were stained with the 4 panel ADTs (AbSeq) in addition to a barcoded sample multiplexing oligo (Sample Tag) unique to each donor sample. Cell capture was performed using a BD Rhapsody single-cell analysis system. The protocol resulted in the generation of 3 individual libraries: (1) WTA library containing all of the captured cDNA, (2) AbSeq library comprising the total reads for the surface protein targets (ADTs), and (3) sample multiplexing library (SMK) to identify each of the individual samples in the downstream analysis. Following highthroughput sequencing, all libraries were mapped to the reference human genome hg38 using a BD pipeline operating on Seven Bridges.

Unsupervised clustering on the mRNA expression data (WTA) from all single cells was performed and the clusters were subsequently visualized in 2 dimensions using uniform manifold approximation and projection (UMAP) (Fig. 2B).11 Due to the input samples being FACS-purified $\mathrm { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { \mathrm { l o w / - } } \mathrm { I } }$ B cells, we expected all clusters to be B cells. However, contamination was evident including substantial populations of myeloid cells, natural killer (NK) cells, and plasma cells, in addition to B cells (Fig. 2B). When the cells were separated by individual donor using Sample Tag, nearly all the contaminating cells originated from donor 2 (Fig. 2C). As expected from previous RNA-seq analysis,1 the $\mathrm { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { h i } }$ donor 3 sample formed a cluster distinct from $\mathrm { I g D ^ { l o w / - } }$ cells (Fig. 2C). Contaminating clusters and

![](images/8badd4020242d82395d6eb6d60f15fcaf1dbdee764dd54cc57910daa76361fdd.jpg)

![](images/755d861c11cb7dcc4b53fb3aa628118d27e613e99397a2803bd76fedf52a6b52.jpg)

![](images/2d8ab5940be1863cc72b2161f114182bdf3c3a2eb44cf77e16ed40c497c69bda.jpg)

![](images/abc0564a89e90092bf5ca1af0edd44f4758d9959485c01e9b74287debf7ce176.jpg)  
Figure 1. Cell surface phenotyping of all major human PB Bcell populations by flow cytometry. PBMCs were isolated and stained with anti-human CD19, CD27, IgD, CD38, and CD24 (A, B) or anti-human CD19, CD27, CD21, CD38, and CD24 (C, D). (A) ${ \mathsf { C D } } 1 9 ^ { + }$ B cells were gated and analyzed by flow cytometry for IgD and CD27 identifying $\mathsf { C D 2 7 ^ { + } l g D ^ { - } }$ IgM-only memory and CS memory (Q1), NCS memory (Q2), naïve and transitional (Q3), and DN (Q4) B cells. (B) Quadrant 3 from (A) was subsequently analyzed for CD38 and CD24 differentiating CD24þCD38− NCS memory, $\mathsf { C D 3 8 ^ { - } C D 2 4 ^ { - } }$ activated, $\mathrm { C D 3 8 ^ { | o w / - } C D 2 4 ^ { | o w / - } }$ naïve, $\mathsf { C D 3 8 ^ { + } C D 2 4 ^ { - } }$ plasmablasts, and $\mathsf { C D 3 8 ^ { + } C D 2 4 ^ { + } }$ transitional B cells. (C) Using a second donor, $\mathsf { C D 1 9 ^ { + } B }$ B cells were analyzed for CD21 and CD27 identifying $\mathsf { C D 2 7 ^ { + } C D 2 1 ^ { - } }$ activated memory (Q1), resting memory (Q2), naïve and transitional (Q3), and DN (Q4) B cells. (D) Quadrant 3 from panel C was subsequently analyzed for CD38 and CD24 identifying the same subsets as for (B).

Table 1. Subsets of $\mathsf { C D 1 9 ^ { + } l g M ^ { + } l g D ^ { \vert \mathrm { o w / - } } }$ human B cells.   

<table><tr><td>B-cell population</td><td>Surface markers</td></tr><tr><td>Early plasmablasts</td><td>IgD-CD27low/+CD38++CD24-</td></tr><tr><td>Plasmablasts/plasma cells</td><td>IgD-CD27++CD38+++CD24-</td></tr><tr><td>Marginal zone</td><td>IgDlowIgM+CD27hi</td></tr><tr><td>Class-switched memory</td><td>IgD-CD27+CD38+/lowCD24+</td></tr><tr><td>Non-class-switched memory</td><td>IgDlowCD27+CD38+/lowCD24+</td></tr><tr><td>Atypical/tissue-based memory</td><td>IgD-CD27-CD38lowCD24low</td></tr><tr><td>Double negative 1</td><td>IgD-CD27-CD38+CD24+</td></tr><tr><td>Double negative 2</td><td>IgD-CD27-CD38 CD24-</td></tr><tr><td>Transitional</td><td>IgDlow/-CD24hiCD38hi</td></tr><tr><td>Human BDL</td><td>IgDlow/-CD24low</td></tr></table>

$\mathrm { I g D } ^ { \mathrm { h i } }$ B cells (Fig. 2C) were removed and a new UMAP was generated (Fig. 2D). When individual donors were overlaid prior to integration, donors 1 and 2 were similar, while the third contained several unique clusters (Fig. 2E). To address this batch effect, the data were integrated in Seurat to obtain a normalized population of $\mathrm { I g D } ^ { \mathrm { l o w } / - }$ B cells that was similar among all 3 donors21 (Fig. 2F).

Integrating transcriptomic and proteomic single-cell data using WNN analysis

To better understand the heterogeneity of human $\mathrm { P B } \mathrm { I g } \mathrm { D } ^ { \mathrm { l o w / - } }$ B cells, a multimodal approach was utilized that combined a

![](images/b8b26c0a55a709507b03445c9d703ba3159041a6df1cdbab2f710f67e3501daa.jpg)

![](images/32509abc59ad82e46c24f40067b7334fd014b1877bb25961bd1ea3d6b5aa2d22.jpg)

![](images/12930e8e24c738b1313978bacb8e28930bcb2cc3f9d90de2365f71a8d76a54d9.jpg)

![](images/73c39ed588c476bc618cf129c0515219a38312cce2f38206c5d8ad30318252f8.jpg)

![](images/2ab2cee9c9ea4dc88be1bae6f2916e938d0e3d8d3eca6a03fdf75e02d3ed2389.jpg)

![](images/6860ea96c5ebad8316dc6bdb77aae056a901314a9d09c91b74d8dadc44869359.jpg)  
Figure 2. Single-cell capture of ADT-stained $\mathsf { C D 1 9 ^ { + } l g M ^ { + } l g D ^ { \vert \mathrm { o w } / - } }$ human PB B cells are similar across 3 individual donors. (A) $\mathsf { C D 1 9 ^ { + } l g M ^ { + } l g D ^ { \vert \mathrm { o w / - } } }$ human PB B cells were FACS purified from 3 individual donors and donor 3 was used to isolate $\mathsf { C D 1 9 ^ { + } l g M ^ { + } l g D ^ { h i } \mid }$ B cells $( 2 \times 1 0 ^ { 5 }$ cells). (B) Unsupervised clustering analysis (UMAP) performed on total pooled FACS-purified B cells revealed 4 clusters: 0, myeloid cells; 1, NK cells; 2, plasma cells; and 3, conventional B cells. (C) Total single cells were identified by individual donor using Sample Tag: donor 1, 3181; donor 2, 1332; donor 3, 4263. (D and E) Contaminating cell clusters 1, 2, and 3 were removed (D) and then $| \mathsf { g D } ^ { \mathsf { h i } }$ B cells generating a new UMAP of $1 \mathsf { g } \mathsf { D } ^ { \mathsf { l o w } / - }$ single cells (E). (F) Batch correction was performed on the UMAP from (E) to normalize individual donor differences.

traditional scRNA-seq workflow with data from ADTs to detect surface protein expression at the single-cell level. Advances in multimodal bioinformatic methods have allowed for the analysis and integration of multiple modalities, even when the information in each dataset is vastly different. For the integration of WTA and AbSeq data, we used WNN

analysis, which provides an unsupervised framework to determine the relative contribution of each data modality in each cell.23 A UMAP based on the WNN analysis from the data in Fig. 2E was generated that identified 4 discrete clusters (Fig. 3A). Next, the expression of each of the 4 individual ADTs were overlaid onto the UMAP (Fig. 3B). Based on high

![](images/b64a366f45e161f5ad2d0f03a0f6994ace970961b89fa489a32660e0d325015b.jpg)

![](images/524dbbb9c3d4acee2ae4eb704df4e236666ff33465ca9dfc2aa0bf47dc4e2e69.jpg)

![](images/6647e2b9dc89d80e10c803d1822bca8b360106c5675410911be9fae583f5af76.jpg)

![](images/141a14982cbe22c37bd13cd78645f0dda4329d85b3be7f89cfe8c3b2d76e2192.jpg)

![](images/bf30c47f5f139d949f531209cf71be2bff9e33fc92900548121b5e2a26105ddb.jpg)

![](images/acc538e9ba230dc598a5832a735f667cdc9a679f968f2da4a11e3ee978defbe8.jpg)

![](images/c1524769748658e1649b21bb386d1dc8affff390184699a19aa62f4e8ab3ee85.jpg)  
Figure 3. Integration of transcriptomic and proteomic single-cell data. (A) WTA and AbSeq libraries from $\mathsf { l g D } ^ { \mathsf { l o w } / - }$ B cells in Fig. 2E were combined using WNN analysis and a new UMAP was generated, which identified 4 discrete clusters. (B) The CD27, CD21, CD24, and CD38 ADT markers were overlaid separately onto the UMAP generated in (A). (C) IGHM and IGHD expression were plotted on UMAP from (A) to confirm the FACS purification strategy used to isolate the starting cell populations.

CD27 expression, clusters 0 and 2 were identified as memory B cells. Subsequent analysis of differential CD21 expression identified CD21low/int cluster 0 as activated and $\mathrm { C D } 2 1 ^ { \mathrm { i n t } }$ cluster 2 as resting (Fig. 3A, B).26 Cluster 1 was identified as resting naïve B cells based on $\mathrm { C D 2 1 ^ { + } C D 2 7 ^ { - } C D 2 4 ^ { - } C D 3 8 ^ { - / \mathrm { i n t } } }$ cell surface protein expression (Fig. 3A, B).26,32,37 Cluster 3 was identified as transitional B cells based on high expression of both CD24 and CD38 (Fig. 3A, B).26,32 We also confirmed that our sorting strategy for $\mathrm { \bar { C D } 1 9 ^ { + } I g M ^ { + } I g D ^ { l o w / - } }$ B cells was effective by identifying IgM transcript expression across nearly all cells (Fig. 3C), while IgD expression was divided into both $\mathrm { I g D } ^ { \mathrm { l o w } }$ and $\mathrm { J g D ^ { - } }$ cells (Fig. 3C). The data indicate consistency with cell surface IgD expression and transcription.

Because B cells that had recently undergone isotype class switching could still be expressing transcripts and protein for IgM and/or IgD, expression of non-IgM/G Ig transcripts on the single-cell level was determined with $4 8 \%$ of the B cells expressing another Ig transcript in addition to IgM/IgD (Fig. 4A). For clarity, this is depicted as true $( \mathrm { I g } \mathrm { M } \pm \mathrm { I g } \mathrm { D } )$ or false (other Ig) events (Fig. 4B). True single cells that expressed only IgM and/or IgD for all 3 donors were retained for subsequent analysis, and all B cells expressing other Ig transcripts were removed. The contribution of these cells from each donor were overlaid, demonstrating minimal batch effects (Fig. 4C).

# Use of ADT to manually gate B-cell populations based on cell surface protein expression

Many studies using CITE-seq have only utilized individual ADT reads overlaid onto a UMAP as in Fig. 3B. 13,17,37,40 While this approach is useful in showing which cells express the protein of interest, it is much more biologically relevant to visualize ADT data in biaxial plots like readouts generated for flow cytometry analysis. This allows for the recapitulation of Bcell phenotyping strategies validated via flow cytometry (Fig. 1A) and interrogation of these populations transcriptionally at the single-cell level. The data visualization library Bokeh was used to create high-performance, interactive biaxial plots that analyze 2 individual ADTs in a single readout.41 Here, the ADT reads were transformed into CLR values visualized on each axis in the same way that mean fluorescence intensity values are interpreted during flow cytometry analysis.1 6

Donor 1 was first analyzed with CD21 and CD27 ADTs with the $\mathrm { C D } 2 1 ^ { + } \mathrm { C D } 2 7 ^ { - }$ population representing naïve and transitional B cells (Fig. 5A). This subset was manually selected using the interactive Bokeh tool41 and subsequently analyzed for CD38 and CD24 ADTs to identify naïve $\mathrm { C D } 2 4 ^ { \mathrm { i n t } } \mathrm { C D } 3 8 ^ { \mathrm { i n t } }$ B cells (Fig. 5B) and transitional $\mathrm { C D } 2 4 ^ { \mathrm { h i } } \mathrm { C D } 3 8 ^ { \mathrm { h i } }$ B cells (Fig. 5C), as done in Fig. 1C. To demonstrate variability in human B cell subset proportions, the same analysis was performed for donors 2 and 3 (Fig. S1 and S2, respectively) Additionally, we also manually selected $\mathrm { C D } 2 7 ^ { + }$ memory B cells based on CD27 ADT reads (Fig. 5A), and all 3 manually gated populations were then overlaid on the original UMAP showing 3 distinct subsets (Fig. 5D). Protein expression libraries generated with ADTs can display large dynamic range, where cells with high levels of expression of the protein target can have thousands of copies per cell.13 Using this workflow, we took advantage of the high dynamic range of protein expression to generate ADT plots

![](images/d0148f9ac9681dab90b39cbe2a3f938d42b9aa07a32acb6e4f757b607f22d883.jpg)

![](images/7a1885a3bfb07b8f854d3ca0525a9b20439ac262c7256c8670703acb8b692306.jpg)

![](images/ae30c286b56f7df1b4c63bde780e0b2e9410e0eaec088471c8dcf36707b364a2.jpg)  
Figure 4. Removal of class-switched B cells from downstream analysis. (A) Naïve and transitional B cells were isolated based on the following Ig transcript expression patterns overlaid on the UMAP from Fig. 3A: IgM/ IgD and another Ig; IgM and/or IgD only; no Ig; or other Ig only. (B) The B cells expressing an Ig other than IgM and/or IgD (false) were differentiated from the $\mathsf { I q M } \pm \mathsf { I g D }$ (true) B cells with only the latter moved forward for downstream analysis. (C) Individual donor true $1 9 \mathsf { M } ^ { + } \mathsf { l g D } ^ { \mathsf { l o w / - } }$ B cells were overlaid on the UMAP from Fig. 3A demonstrating minimal batch effect across all 3 donor samples.

(Fig. 5A–C) that recreated the phenotypic relationships validated previously by flow cytometry (Fig. 1D).

# Trajectory analysis of naïve $\mathsf { l g } \mathsf { M } ^ { + } \mathsf { l g } \mathsf { D } ^ { \mathsf { l o w } / - } \mathsf { B }$ cells revealed 3 distinct populations

Following the identification of naïve B cells validated by cell surface protein expression (Fig. 5A, B), we proceeded to analyze these single cells at the transcriptional level. Naïve B cells manually gated by ADTs in Fig. 5B were moved forward to generate a new UMAP based on transcriptome alone, which identified 3 individual clusters (Fig. 6A). Subsequent DEG analysis (Fig. 6B) allowed us to designate cluster 0 as canonical naïve B cells, cluster 1 as activated unswitched B cells based on high expression of CD69 as well as multiple cellactivation markers, and cluster 2 as immature B cells based on high BACH242,43 $B A C H 2 ^ { 4 2 , 4 3 }$ and AFF3.

To gain further insight into the differentiation kinetics between these 3 subsets, we performed trajectory analysis using Palantir.24 By first selecting the expression profile of one immature B cell (Fig. 6A, B; cluster 2) as the starting point, Palantir ordered all cells along a pseudotime trajectory and

![](images/dded5b1531c6d4c63a5885ddd576a7a66b03752343d46c62e3cc78b56579e3d1.jpg)  
Figure 5. Manual gating of Bcell populations using CD21, CD27, CD38, and CD24 ADTs. (A) Donor 1 was analyzed with CD27 and CD21 ADTs with the $\mathsf { C D } 2 1 ^ { + } \mathsf { C D } 2 7 ^ { - }$ population representing naïve and transitional B cells (manually gated in purple) and $\mathsf { C D 2 7 ^ { - } C D 2 1 ^ { + } }$ population representing memory B cells (manually gated in green). (B and C) Naïve and transitional B cells from (A) were analyzed with CD24 and CD38 ADTs with CD24lowCD38low cells identified as a pure naïve Bcell population (B, manually gated in red) while CD24hiCD38hi cells were identified as transitional B cells (C, manually gated in blue). (D) All 3 manually gated populations were then overlaid on the original UMAP identifying 3 distinct subsets based on cell surface protein expression. NA, not annotated; N & T, naïve and transitional.

calculated endpoints as the most terminally differentiated states (Fig. 6C). In addition to conventional pseudotime analysis (Fig. 6D), Palantir calculated differentiation potential (DP), a metric that assigns a quantitative value for cell plasticity. Visualization of the DP data (Fig. 6E) shows that a subset of highly plastic immature B cells exists between the 2 possible terminal cell states that were detected. Since this algorithm maps probable trajectories of cells within a population and not the individual path of a single cell, this suggests a probable trajectory where highly plastic immature B cells further mature into naïve B cells (Fig. 6F) or can receive an activation signal (Fig. 6G).

Last, DEG analysis was utilized to identify the terminal endpoints identified in Fig. 6C as discrete Bcell subsets relating them to clusters identified in Fig. 6A and B. By overlaying MAGIC imputed individual gene expression onto the UMAP from Fig. 6A, it clearly showed that immature B cells had high transcript expression levels of the transcription factors BACH2 and AFF3. Naïve B cells were differentiated by high CD74 (class II invariant chain) and MS4A1 (CD20), while activated B cells expressed high levels of CD69 and CXCR4 (Fig. 7A).37 These signatures were confirmed through unique gene expression trends calculated from the trajectory data, with BACH2 and AFF3 decreasing as immature B cells differentiate into naïve B cells or become activated, CD74 and MS4A1 decreasing following activation, and CD69 and CXCR4 increasing following activation (Fig. 7B). Of note, both the naïve and activated subsets showed similar trends

across many of the DEGs analyzed up to the point at which the canonical naïve B cells reached stability.

Collectively, through a multimodal analysis strategy, we have generated a method in which we systematically identified and eliminated subsets of B cells within the $\mathrm { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { l o w / - } }$ phenotype to narrow our search focal point for human $\mathrm { B D } _ { \mathrm { L } }$ using the 4 additional cell surface markers CD21, CD27, CD24, and CD38. This method as designed can be used by others to identify and further define other rare populations of immune cell subsets if cell surface ADTs are available, and input cells can be purified using other markers.

# Discussion

In these studies, we demonstrated a successful workflow that utilizes flow cytometry to first identify an immune cell subset of interest using cell surface protein expression. Because we are interested in identifying human splenic $\mathrm { B D } _ { \mathrm { L } }$ , we chose its defining markers $\mathrm { C D 1 } \dot { 9 ^ { + } } \mathrm { I g \bf M ^ { + } I g D ^ { \mathrm { l o w } \hat { / } - } }$ as the starting phenotype and included CD21, CD27, CD24, and CD38 to identify naïve, activated, and memory B cells as well as plasmablasts/ plasma cells. Once the conventional flow cytometry plots were established, $\mathrm { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { l o w / - } }$ PB B cells were FACS purified and labeled with CD21, CD27, CD24, and CD38 ADTs. Surface marker expression was subsequently used to manually gate the same Bcell subsets identified by conventional flow cytometry. Concentrating on naïve B cells, we found that this subset also contained immature B cells and

![](images/05c11b623acc406df69ca992d8983094bafe64a8f9c5645beee0b671a584f429.jpg)  
A

![](images/0e207e0fc1b02270dcc3d2efa9cf90983a095005eac3c9e96ee5decfd88ba03c.jpg)  
B

![](images/786c9e52ee4b93b3e3a34e8d95defe36aef10eb182aed6775089ff1eab0e907f.jpg)  
C

![](images/7072fbc707944e47b3b24678faa0c5e172ebfb1a1febf607ff298a06e397996f.jpg)  
D   
Pseudotime

![](images/79bcd81466a5e8cd72dc38ca1eb2b86ad08d49d07af1d158fb0335c0abe3054b.jpg)  
E

![](images/f25be826786bc40429fef725517ac99feaffe7039d0e1228c327c2d91629ecee.jpg)  
F   
Resting

![](images/ce9a08a93e1dbc061d21833f76051f943b82119fff1164573df35cd27d4b0aac.jpg)  
G   
Figure 6. Trajectory analysis of naïve $1 9 \mathsf { M } ^ { + } \mathsf { l g } \mathsf { D } ^ { \mathsf { l o w } / - } \mathsf { B }$ cells revealed 3 distinct populations. (A) Naïve B cells manually gated by ADT in Fig. 5B were moved forward to generate a new UMAP based on transcriptome alone. (B) Subsequent DEG analysis characterized cluster 0 as canonical naïve B cells, cluster 1 as activated NCS B cells, and cluster 2 as immature B cells. (C) An immature B cell was selected as the starting point and Palantir (Python) ordered all cells along a pseudotime trajectory and calculated 2 potential endpoints as the most terminally differentiated states. (D and E) Palantir was used to generate a traditional pseudotime trajectory analysis plot (like Monocle3) (D) and to calculate differentiation potential, a metric that assigns a quantitative value for cell plasticity (E). (F and G) Visualizations of the probability that a cell is in the terminal state identified by each of the endpoints from (C) are shown for resting (F) and activated (G) B-cell subsets.

activated B cells. Although immature B cells can be differentiated from naïve B cells by flow cytometry using differential cell surface expression of IgM, IgD, CD19, and CD20, this would not guarantee a pure population of cells. Here, our CITE-seq approach readily identified the transcription factors Bach2 and AFF3 as markers of immature B cells. Activated B cells upregulate CD69 and CXCR4, but one drawback is that antibodies do not exist for robust CXCR4 staining. Thus, recreating flow cytometry plots using CITE-seq allowed for the downstream identification and transcriptional analysis on the single-cell level, providing a level of resolution not possible by scRNA-seq alone. We are now poised to use the above workflow to search for and identify human splenic $\mathrm { B D } _ { \mathrm { L } }$ .

Human B cell populations remain a challenge to phenotype based on the complexity of underlying genetic variation that exists between individuals, in addition to increased antigen experience versus low foreign antigen exposure encountered by laboratory mice in controlled environments. Initially, human Bcell phenotyping strategies relied on single-modality scRNA-seq experiments where unique cellular clusters were identified based on transcriptome alone. These clusters were then analyzed for differentially expressed surface protein transcript targets that could be validated by flow cytometry analysis. This strategy, however, is costly both in time and financial resources and illustrates one of the greatest challenges of using scRNA-seq as a stand-alone technique without

multiomic integration: Obtaining a readout in which the clusters generated by dimensionality reduction analysis such as UMAP may represent “cellular ghosts” that are not biologically relevant and cannot be validated discretely at the protein level. In these cases, the single-cell analysis fails to yield a verifiable set of cell-surface protein markers that can identify a novel cell cluster.

The workflow we outlined takes advantage of the high dynamic range of cellular protein expression. CITE-seq technology can capture potentially thousands of copies of an individual protein per cell, in contrast to traditional singlemodality scRNA-seq in which ${ < } 1 0$ copies of a transcript may be present, making resolution of lowly-expressed surface protein transcripts difficult to detect. Additionally, the readout of individual protein signals is more robust via the detection of ADTs versus mRNA transcripts alone due to significantly enhanced signal dropout rates.16,44 The latest studies using CITE-seq have integrated the proteomic and transcriptional data using WNN to create a multiomic UMAP prior to overlaying either individual ADT data or gene expression data onto the generated clusters as we show in Fig. 3. 23 When using these strategies alone, however, it can be difficult to assign a definitive surface protein phenotype to a particular cell subset when analyzing multiple individual ADT reads overlaid onto a cluster of interest. Instead, we leveraged highresolution proteomic data to successfully recreate biaxial

![](images/f222436bd089c323ee2bb279db0a667f8b5a1519d02adbcc44cf3c755c1402e4.jpg)

![](images/ceff6d4c5d619b7104c3c71274e448f71ca7acfe70e7be6ebd7a74b06e9fd06d.jpg)

![](images/0c7996df7cc92669a42be7c33165de616144756c000f0f228e4954579a003047.jpg)

![](images/b58bb51e19ac76847375113412f0518d075e0262c18a6670438696d391d8e7c3.jpg)

![](images/076d65d6553862e7ff9d4413ad0388260d2086ef05b76e8ff7b898111bffee4b.jpg)

![](images/0fee6269564749de4d86ddb3abe15cb1ebd21234d40359c02350d462d23c60cc.jpg)

![](images/9574584ea6c289c1e0699089859da1cd276c8978d4ccefe8b9a9b855c42059f2.jpg)

![](images/ef127a48b427cb16b3441e1a432238ebbc9b44c64b06d64c8bdb16bdb47bb3fa.jpg)

![](images/2d6a3a759ee5b9ea0d1e9d4ea5df7659eef1ee3a53f9b6290946a364c5a917ea.jpg)

![](images/fabf12a35bdc8249e9eb50f8e598dbceeaf3dad843bdfc1430705724b40682fe.jpg)

![](images/6af45c55bb0efb9482ca0458612422518ebbea9139fde8ceb1a89eaf24a3df77.jpg)

![](images/67b24b48c676bc8b0adcea5b43964852388600c90ee377641371ee6d3f7f7d23.jpg)  
Pseudotime   
Figure 7. Transcriptional analysis characterized immature, canonical naïve, and activated NCS B-cell subsets within the naïve Bcell gate. Analysis was performed by overlaying MAGIC imputed gene expression onto the UMAP from Fig. 6A. (A) BACH2 and AFF3 increased expression was used to denote immature B cells, CD74 and MS4A1 increased expression to denote naïve B cells, and CD69 and CXCR4 increased expression to denote activated NCS B cells. (B) MAGIC imputed gene expression line plots generated from trajectory analysis data were used to show pseudotime (x-axis) and relative gene expression change (y-axis) for each branch of the differentiation trajectory.

plots (Fig. 5), which allowed us to manually select single-cell subsets by employing B-cell phenotyping strategies previously validated using flow cytometry.26 Overall, this study has validated a multiomic CITE-seq workflow that effectively characterizes complex human B-cell populations by starting the analysis with validated surface protein phenotypes before investigating the cells at the transcriptional level.

Interestingly, we also showed that there is a detectable temporal overlap between Ig isoform transcripts after a B cell commits to class-switch recombination (Fig. 4A). It is recognized that removal of the poly(A) tail is the first step in most mRNA degradation pathways.45 For this reason, nearly all mRNA molecules are polyadenylated during processing in the nucleus to enhance their stability and translation efficiency. Additionally, Ig mRNAs can be targeted by noncanonical poly(A) polymerases in the cytoplasm, thereby increasing their stability and accounting in part for this observed temporal overlap between the various Ig isoform

transcripts.46 These findings suggest that human Bcell clusters identified by their isotype class based solely on Ig transcript numbers may comprise multiple subsets of CS B cells. This heterogeneity may be resolved by including ADT markers specific to each of the Ig classes to further discriminate between naïve and more terminally differentiated B cells. While the resolution of ADT signals was sufficient to visualize the protein markers of interest, this study limited the number of reads for each ADT to 5,000 per cell. It has been established, however, that it is possible to allocate additional sequencing resources to the ADT libraries to further increase resolution, and future studies will look to leverage this opportunity.13 Additionally, all donor samples used in these studies were de-identified with no corresponding demographic information. While the lack of these data can preclude certain analyses, our study illustrated the power of a multiomics approach to gain insights into highly variable human Bcell subsets. Interestingly, once non–Bcell subsets (Fig. 2A) and false

$\mathrm { I g  M ^ { + } I g D ^ { l o w / - } }$ (Fig. 4A, B) individual cells were removed, all 3 PB B-cell donors had similar UMAP overlays (Fig. 4C). These analyses provide strong support for our approach in identifying the same Bcell subsets across human donors.

Characterizing complex cell populations with multimodal next-generation sequencing approaches is quickly becoming the new standard. Currently, the total number of ADTs used in a single experiment has surpassed 200,18 while the total number of captured single cells is up to 500,000 using the BD Rhapsody HTX. With these current capabilities, CITE-seq exceeds flow cytometry in the sheer number of individual protein targets that can be interrogated in a single experiment. In exchanging the readout for a protein target from a fluorophore whose emission needs to be detected to an oligo that is captured by a bead, CITE-seq eliminates the flow cytometry limitations of signal collision and compensation.16 Moreover, this technique bridges the disconnect that exists between mRNA transcript numbers and protein expression to provide high-quality transcriptional analysis of surface protein–validated single cells. One of the limiting factors with all high-throughput sequencing experiments remains the downstream sequencing cost. As these costs become more reasonable, we envision that large-scale multiomics experiments, both in numbers of single cells captured and ADT markers used, will become the gold standard for phenotyping complex immune cell populations.

Here, we developed a method to identify uniform populations of human PB $\mathrm { \bar { C D 1 9 ^ { + } I g M ^ { + } I g D ^ { \mathrm { l o w / - } } } }$ B cells from multiple donors to facilitate identification of splenic human $\mathrm { B D } _ { \mathrm { L } }$ with the same features in future studies. This was accomplished using flow cytometry to select cell surface markers (Fig. 1A) that were subsequently used in CITE-seq to identify the same subsets (Figs. 2–4) that were gated like the flow cytometry plots (Fig. 5) to identify 3 final clusters using transcriptomics (Figs. 6 and 7). One of the final clusters was identified as naïve, where $\mathrm { B D } _ { \mathrm { L } }$ are thought to reside.1 While we are now poised to use this method to identify and track human splenic $\mathrm { B D } _ { \mathrm { L } }$ , the strategy can be used to identify rare populations of cells within other complex populations.

# Acknowledgments

The authors would like to thank Versiti Blood Research Institute Shared Resources (RRID: 491 SCR_025503) for their services, instrumentation, and specialist support. Special thanks go to Benedetta Bonacci, M.S., for flow cytometry support; Trudy Holyst for scRNA-seq technical support; Nicholas DePatie, Melissa Pourpak, and Ashley Walton (Becton, Dickinson and Company) for scRNA-seq and CITEseq technical support; and Shikan Zheng for bioinformatics support.

# Author contributions

Nathan J. Meinhardt (Conceptualization [Supporting], Data curation [Lead], Formal analysis [Lead], Investigation [Lead], Methodology [Equal], Validation [Lead], Visualization [Supporting], Writing—original draft [Equal], Writing—review $\&$ editing [Equal]), Anthony J. Veltri (Data curation [Supporting], Formal analysis [Equal], Methodology [Supporting], Software [Lead], Validation [Supporting], Writing—original draft [Supporting], Writing—review & editing [Supporting]), Cody J. Gurski (Data curation

[Supporting], Formal analysis [Supporting], Investigation [Supporting], Methodology [Supporting], Writing—original draft [Supporting]), Sophia M. Valenti (Data curation [Supporting], Investigation [Supporting]), and Bonnie N. Dittel (Conceptualization [Lead], Formal analysis [Supporting], Funding acquisition [Lead], Investigation [Supporting], Methodology [Supporting], Project administration [Lead], Resources [Lead], Supervision [Lead], Validation [Lead], Visualization [Lead], Writing—original draft [Supporting], Writing—review & editing [Lead])

# Supplementary material

Supplementary material is availale at ImmunoHorizons online.

# Funding

B.N.D. was supported by National Institutes of Health grants R01AI166578 and R21AI145323 and the National Multiple Sclerosis grant RG-1901-33315.

# Conflicts of interest

None declared.

# Data availability

The data discussed in this publication have been deposited in the National Center for Biotechnology Information’s Gene Expression Omnibus (GEO) and are accessible through GEO Series accession number GSE283984 (https://www.ncbi.nlm.nih. gov/geo/query/acc.cgi? acc=GSE283984), which will be released on December 31, 2026. Prior to the release date, datasets used and/or analyzed during the current study are available from the corresponding author on reasonable request.

# References

1. Ray A et al. Mature IgD(low/-) B cells maintain tolerance by promoting regulatory T cell homeostasis. Nat Commun. 2019; 10:190.   
2. Ray A, Basu S, Williams CB, Salzman NH, Dittel BN. A novel IL-10-independent regulatory role for B cells in suppressing autoimmunity by maintenance of regulatory T cells via GITR ligand. J Immunol. 2012;188:3188–3198.   
3. Kim JM, Rasmussen JP, Rudensky AY. Regulatory T cells prevent catastrophic autoimmunity throughout the lifespan of mice. Nat Immunol. 2007;8:191–197.   
4. Itoh M et al. Thymus and autoimmunity: production of $\mathrm { C D } 2 5 { + } \mathrm { C D } 4 +$ naturally anergic and suppressive T cells as a key function of the thymus in maintaining immunologic self-tolerance. J Immunol. 1999;162:5317–5326.   
5. Raffin C, Vo LT, Bluestone JA. T(reg) cell-based therapies: challenges and perspectives. Nat Rev Immunol. 2020;20:158–172.   
6. Baccin C et al. Combined single-cell and spatial transcriptomics reveal the molecular, cellular and spatial bone marrow niche organization. Nat Cell Biol. 2020;22:38–48.   
07. Ranzoni AM et al. Integrative single-cell RNA-seq and ATAC-seq analysis of human developmental hematopoiesis. Cell Stem Cell. 2021;28:472–487.e477.   
8. Brioschi S et al. Heterogeneity of meningeal B cells reveals a lymphopoietic niche at the CNS borders. Science. 2021;373.   
9. Farmer JR et al. Induction of metabolic quiescence defines the transitional to follicular B cell switch. Sci Signal. 2019;12.   
10. Tull TJ et al. Human marginal zone B cell development from early T2 progenitors. J Exp Med. 2021;218:e20202001.

11. Becht E et al. Dimensionality reduction for visualizing single-cell data using UMAP. Nat Biotechnol. 2018. https://doi.org/10.1038/ nbt.4314   
12. Nettersheim FS et al. Titration of 124 antibodies using CITE-seq on human PBMCs. Sci Rep. 2022;12:20817.   
13. Trzupek D et al. Discovery of CD80 and CD86 as recent activation markers on regulatory T cells by protein-RNA single-cell analysis. Genome Med. 2020;12:55.   
14. Schwanhausser B et al. Global quantification of mammalian gene expression control. Nature. 2011;473:337–342.   
15. Liu Y, Beyer A, Aebersold R. On the dependency of cellular protein levels on mRNA abundance. Cell. 2016;165:535–550.   
16. Stoeckius M et al. Simultaneous epitope and transcriptome measurement in single cells. Nat Methods. 2017;14:865–868.   
17. Triana S et al. Single-cell proteo-genomic reference maps of the hematopoietic system enable the purification and massive profiling of precisely defined cell states. Nat Immunol. 2021;22:1577–1589.   
18. Liu Y et al. High-plex protein and whole transcriptome comapping at cellular resolution with spatial CITE-seq. Nat Biotechnol. 2023;41:1405–1409.   
19. Glass DR et al. An integrated multi-omic single-cell atlas of human B cell identity. Immunity. 2020;53:217–232 e215.   
20. Erickson JR et al. AbSeq protocol using the nano-well cartridgebased Rhapsody platform to generate protein and transcript expression data on the single-cell level. STAR Protoc. 2020;1:100092.   
21. Stuart T 3rd, et al. Comprehensive integration of single-cell data. Cell. 2019;177:1888–1902.e1821.   
22. Hafemeister C, Satija R. Normalization and variance stabilization of single-cell RNA-seq data using regularized negative binomial regression. Genome Biol. 2019;20:296.   
23. Hao Y 3rd, et al. Integrated analysis of multimodal single-cell data. Cell. 2021;184:3573–3587.e3529.   
24. Setty M et al. Characterization of cell fate probabilities in singlecell data with Palantir. Nat Biotechnol. 2019;37:451–460.   
25. van Dijk D et al. Recovering gene interactions from single-cell data using data diffusion. Cell. 2018;174:716–729 e727.   
26. Sanz I et al. Challenges and opportunities for consistent classification of human B cell and plasma cell populations. Front Immunol. 2019;10:2458.   
27. Medina F, Segundo C, Campos-Caro A, Gonz�alez-Garc�ıa I, Brieva JA. The heterogeneity shown by human plasma cells from tonsil, blood, and bone marrow reveals graded stages of increasing maturity, but local profiles of adhesion molecule expression. Blood. 2002;99:2154–2161.   
28. Terstappen LW, Johnsen S, Segers-Nolten IM, Loken MR. Identification and characterization of plasma cells in normal human bone marrow by high-resolution flow cytometry. Blood. 1990;76:1739–1747.   
29. Gonzalez-Garcia I, Ocana E, Jimenez-Gomez G, Campos-Caro A, Brieva JA. Immunization-induced perturbation of human blood plasma cell pool: progressive maturation, IL-6 responsiveness, and

high PRDI-BF1/BLIMP1 expression are critical distinctions between antigen-specific and nonspecific plasma cells. J Immunol. 2006;176:4042–4050.   
30. Arce S et al. CD38 low IgG-secreting cells are precursors of various CD38 high-expressing plasma cell populations. J Leukoc Biol. 2004;75:1022–1028.   
31. Yu C et al. Identification of human plasma cells with a lamprey monoclonal antibody. JCI Insight. 2016;1:e84738.   
32. Woodruff MC Jr., et al. Extrafollicular B cell responses correlate with neutralizing antibodies and morbidity in COVID-19. Nat Immunol. 2020;21:1506–1516.   
33. Sanz I, Wei C, Lee FE, Anolik J. Phenotypic and functional heterogeneity of human memory B cells. Semin Immunol. 2008;20:67–82.   
34. Fecteau JF, Cote G, Neron S. A new memory CD27-IgGþ B cell population in peripheral blood expressing VH genes with low frequency of somatic mutation. J Immunol. 2006;177:3728–3736.   
35. Velounias RL, Tull TJ. Human B-cell subset identification and changes in inflammatory diseases. Clin Exp Immunol. 2022; 210:201–216.   
36. Carsetti R et al. Comprehensive phenotyping of human peripheral blood B lymphocytes in healthy conditions. Cytometry A. 2022; 101:131–139.   
37. Holla P et al. Shared transcriptional profiles of atypical B cells suggest common drivers of expansion and function in malaria, HIV, and autoimmunity. Sci Adv. 2021;7:eabg8384.   
38. Wilfong EM, Vowell KN, Crofford LJ, Kendall PL. Multiparameter analysis of human B lymphocytes identifies heterogeneous CD19 $( + )$ CD21(lo) subsets. Cytometry A. 2023; 103:283–294.   
39. Thorarinsdottir K et al. CD21(-/low) B cells in human blood are memory cells. Clin Exp Immunol. 2016;185:252–262.   
40. Sutton HJ et al. Atypical B cells are part of an alternative lineage of B cells that participates in responses to vaccination and infection in humans. Cell Rep. 2021;34:108684.   
41. Bokeh Core Team. Bokeh: Python library for interactive visualization. 2014. bokeh.org.   
42. Muto A et al. Bach2 represses plasma cell gene regulatory network in B cells to promote antibody class switch. EMBO J. 2010; 29:4048–4061.   
43. Kometani K et al. Repression of the transcription factor Bach2 contributes to predisposition of IgG1 memory B cells toward plasma cell differentiation. Immunity. 2013;39:136–147.   
44. Lin X, Tian T, Wei Z, Hakonarson H. Clustering of single-cell multi-omics data with a multimodal deep learning method. Nat Commun. 2022;13:7705.   
45. Houseley J, Tollervey D. The many pathways of RNA degradation. Cell. 2009;136:763–776.   
46. Bilska A et al. Immunoglobulin expression and the humoral immune response is regulated by the non-canonical poly(A) polymerase TENT5C. Nat Commun. 2020;11:2032.