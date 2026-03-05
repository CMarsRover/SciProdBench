# CellUntangler: Separating distinct biological signals in single-cell data with deep generative models

![](images/13fb726f1f843df413efc36c6fc96583a8a31481f67fb245f002e511cfede85c.jpg)  
Graphical abstract

# Authors

Sarah Chen, Aviv Regev, Anne Condon, Jiarui Ding

# Correspondence

jiarui.ding@ubc.ca

# In brief

Chen et al. present CellUntangler, a deeplearning model that utilizes a flexible latent space composed of multiple subspaces, allowing for the capture and filtering of biological signals in single-cell RNA sequencing data. CellUntangler demonstrates broad extensibility across a wide range of signals.

# Highlights

• CellUntangler disentangles multiple biological signals in scRNA-seq data   
• Applicable to diverse signals such as the cell cycle and spatial zonation   
• Captures cell-cycle dynamics in datasets with cycling-only and mixed cells   
• Identifies marker genes associated with signals of interest

# Technology

# CellUntangler: Separating distinct biological signals in single-cell data with deep generative models

Sarah Chen,1 Aviv Regev,2,3 Anne Condon,1 and Jiarui Ding1,4, *

1Department of Computer Science, University of British Columbia, Vancouver, BC V6T 1Z4, Canada

2Broad Institute of MIT and Harvard, Cambridge, MA, USA

3Present address: Genentech, South San Francisco, CA, USA

4Lead contact

*Correspondence: jiarui.ding@ubc.ca

https://doi.org/10.1016/j.xgen.2025.101073

# SUMMARY

Single-cell RNA sequencing has provided new insights into both intracellular and intercellular processes. However, multiple processes, such as cell-type programs, differentiation, and the cell cycle, often occur simultaneously within one cell. Existing methods typically target a single process and impose restrictive assumptions, risking the loss of valuable biological information. We introduce CellUntangler, a deep generative model that embeds cells into a latent space composed of multiple subspaces, each tailored with an appropriate geometry to capture a distinct signal. Applied to datasets of cycling-only and mixed cycling/noncycling cells, CellUntangler disentangles the cell cycle from other processes such as cell type. The framework generalizes to disentangle additional signals, including spatial, tissue dissociation, interferon response, and cell-type identity. By providing flexible embeddings to capture various signals, CellUntangler enables selective enhancement or filtering of signals at the gene-expression level, offering a powerful tool for disentangling complex biological processes in single-cell data.

# INTRODUCTION

Single-cell RNA sequencing (scRNA-seq) measurements of gene-expression levels in individual cells have facilitated the identification of new cell types, the discovery of gene regulatory networks, and an enhanced understanding of spatial and temporal processes within and across cells.1 Multiple processes are simultaneously active within each cell, including the cell cycle, cell differentiation, the cell’s type, and environmental responses. Each of these processes relies on different gene activities, and the cells may relate to each other differently depending on the context (e.g., as separable clusters for cell types, continuous trajectories and bifurcations for differentiation, or a circle for the cell cycle).

This poses two analysis challenges. First, one or more prominent processes (e.g., cell cycle or cell type) may confound or obscure others during analysis, whereas an ideal analysis would uncover each of the processes and the cell relations in its own context. Second, identifying and filtering out stronger signals (e.g., the cell cycle) to reveal any other residual ones is often a bespoke procedure that does not generalize well. Poor filtering of the effects from confounding factors can negatively impact downstream analysis of scRNA-seq data, but removal of a signal can also lead to the loss of biological information. For example, consider the cell cycle. Removing cell-cycle effects can uncover hidden signals, enabling the identification of distinct cell subpopulations.2 Without proper removal, variability in gene expression

among cells of the same type may be attributed to the cell cycle, causing cells to cluster by their cell-cycle stage rather than their true biological identity.3 In addition to being a confounder of biological signals, the cell cycle is itself a critical biological process and can differ between cell populations at different differentiation states.4 Multiple methods have been developed for cell-cycle inference and filtering. Some methods focus solely on removing the effect (e.g., ccRemover3 ) as a preprocessing step for downstream analyses, whereas others (e.g., tricycle, DeepCycle,6 reCAT,7 and SC1CC8 ) infer cell-cycle pseudotime but do not remove its effects. Methods that perform both inference and filtering often rely on assumptions that may limit their applicability. For instance, Cyclum9 embeds all cells onto a one-dimensional circle, which can incorrectly position noncycling cells along the circle manifold. Moreover, while many existing methods are tailored exclusively to the cell cycle (or cyclic processes), other biological processes of interest remain largely unaddressed. For example, Cyclum is applicable only to cyclic processes; scPrisma10 can work for different signals and utilizes different topologies, but struggles with datasets that include non-cycling cells; and SiFT11 requires multiple steps, including calculating the similarity between cells, and does not produce an embedding of cells for each signal of interest. All methods described usually require separate enhancing and filtering steps, followed by dimensionality reduction. Batch-effect removal would be another step as well.

![](images/ddecd5ef8f056ee7e172454ffc66b525c50ea354e22bb87bc2c3a22471b192bd.jpg)

Figure 1. Method overview   
![](images/bff75da227825029de612c44b17fbb8764102c93cd6d4d40f98b96cbe3fc2b48.jpg)  
(A) CellUntangler takes as input scRNA-seq measurements and one or more batch effects and embeds cells into decomposed latent subspaces with geometries tailored to separate distinct biological signals into individual representations. The CellUntangler model with two latent subspaces: one to capture the cell cycle, $\pmb { z } ^ { 1 }$ , and the other to capture non-cell-cycle-specific signals, $z ^ { 2 }$ . The parameters of $q ( \mathbf { z } | \mathbf { x } ; \boldsymbol { \Phi } )$ ) and $p ( \mathbf { x } | \mathbf { z } , \mathbf { y } ; \mathbf { \theta } )$ are represented by $\Phi$ and θ, respectively.   
(B) A manually created illustration of how CellUntangler might disentangle two biological signals. The cell cycle (cell-cycle stage indicated by color) obscures the control and disease signal (indicated by shape). CellUntangler disentangles these signals by embedding the cell-cycle signal in z1 , revealing the control and disease signal in ${ \pmb z } ^ { 2 }$ . ${ \pmb z } ^ { 2 }$ is projected to 2D using UMAP for visualization.

low-dimensional latent spaces. Unlike previous approaches, which typically use one latent space, resulting in a single representation per cell, CellUntangler’s latent space is composed of multiple subspaces, each capturing a distinct signal, allowing CellUntangler to simulta-

Here, we develop CellUntangler, a deep-learning model trained end-to-end to output separate latent representations for different biological processes while simultaneously addressing batch effects, eliminating the need for multiple, separate steps. CellUntangler leverages variational autoencoders (VAEs),12–14 which have been shown to perform effectively in scRNA-seq analysis.15–19 We demonstrate CellUntangler’s effectiveness by applying it in several contexts. With a cycling cell line dataset and a mouse embryonic stem cell dataset, CellUntangler produced a latent representation that accurately captured the cellcycle signal and removed its confounding effects in a second latent representation. With a dataset of cycling and non-cycling immune cells, non-cycling cells clustered together in the latent subspace designed for the cell-cycle signal, and the cell type identities of cycling cells were discernible in the latent subspace encoding cell-cycle-independent information. With mouse pancreatic cells, CellUntangler separately captured cell-cycle and differentiation trajectory signals in two non-Euclidean subspaces. In mouse liver hepatocytes, it successfully captured and separated the spatial zonation signal from temporal signals. Finally, CellUntangler disentangled the interferon (IFN)-response signal, tissue-dissociation signal, and cell-type identity from other signals, as demonstrated in analyses of approximately 1 million cells from high-grade serous ovarian cancer patients, mast cells from healthy and eosinophilic esophagitis patients, and human peripheral blood mononuclear cells treated with interferon beta (IFN-β).

# DESIGN

CellUntangler (Figure 1A) is a deep-learning model that leverages VAEs to embed high-dimensional scRNA-seq profiles into

neously capture and filter multiple biological signals. Such decomposed subspaces have been used to encode drug treatments and have proved effective in predicting gene-expression profiles under unseen drug combinations.20

CellUntangler takes as input an scRNA-seq dataset $\pmb { \mathcal { D } } = ( \pmb { x } _ { i } , \pmb { y } _ { i } ) _ { i = 1 } ^ { N }$ with N cells, where $\pmb { \times } _ { j }$ is the unique molecular identifier (UMI) count vector of $G$ genes in cel $j$ , and ${ \bf y } _ { i }$ is a categorical vector indicating the batch or batches in which $\pmb { \times } _ { j }$ is measured. We model $\pmb { \times } _ { j }$ as being governed by a latent low-dimensional vector $\mathbf { z } _ { j }$ composed of $k$ distinct components, $\begin{array} { r l } { \pmb { \mathrm { z } } _ { i } } & { { } = } & { \left( \pmb { \mathrm { z } } _ { i } ^ { 1 } , \pmb { \mathrm { z } } _ { i } ^ { 2 } , \dots \right. } \end{array}$ ; $\pmb { z } _ { i } ^ { k } ) \in \mathbb { R } ^ { d }$ . The final component, $\pmb { z } _ { i } ^ { k }$ , is used to capture additional signals not accounted for by the first k-1 latent components. For example, two components may be used: $\pmb { z } _ { i } ^ { 1 }$ to capture the desired signal (e.g., cell cycle) and $\pmb { z } _ { i } ^ { 2 }$ to capture signal-independent processes. Importantly, the geometry of each component can be Euclidean or non-Euclidean21,22 and users can select the geometry that best aligns with the nature of the signal of interest. It has previously been shown that non-Euclidean latent spaces can be beneficial for scRNA-seq data analysis.23,24

To disentangle the cell cycle or other desired signals into individual components $\pmb { z } _ { i } ^ { j }$ , CellUntangler also requires a set of marker genes for the target signal. Based on the marker genes for each component, CellUntangler decomposes $\mathbf { x } _ { j }$ into $k$ UMI count vectors, $\begin{array} { r l } { \pmb { \mathrm { x } } _ { i } = } & { { } \left( \pmb { \mathrm { x } } _ { i } ^ { 1 } , \pmb { \mathrm { x } } _ { i } ^ { 2 } , . . . , \pmb { \mathrm { x } } _ { i } ^ { k } \right) \in \ \mathbb { R } ^ { G } } \end{array}$ , and uses a neural network decoder to model each UMI count vector $\pmb { x } _ { i } ^ { j }$ given $\mathbf { z } _ { j }$ . When reconstructing $\pmb { x } _ { i } ^ { j }$ using $\mathbf { z } _ { j }$ , the gradient for $\pmb { z } _ { j } ^ { I }$ where $I { \ne } j$ may be stopped (Figure S1). By default, the gradient is not stopped for $\pmb { z } ^ { j }$ . The batch vector $\mathbf { y } _ { j }$ is also passed to the decoder to correct for batch effects. The CellUntangler decoder allows us to obtain data enhanced or filtered for a specific signal at the gene-expression level, which is useful for downstream analyses.

![](images/cdd090dbca53a6f9dced5ee107b0fdf2199d0752a4ee0a30aaed9a5e407400dc.jpg)  
A   
B

![](images/ef2ba98b3a5915211039200717c830a7569bebcc570ac082db8c21ec28e54399.jpg)

![](images/41c0a89e0fdc97a09ca4d169ecc138d8e72f8209c962a554099e5a958f09b19c.jpg)  
C

![](images/b9a79bac251db30219aee4bcb3336c240e45229df62a5f8db1d42ad71dddce6d.jpg)

![](images/b6b1b93ddefdbcbb735f4089e28528e47dc850b768c7b14da2cc00ac1cb09086.jpg)

![](images/714c12181bcd5a734ab4ed6e1d3906463b81485eedd205a35ea196b736c7a757.jpg)

![](images/ed706bff1c18472042322d4e47cbdb45a805bb7e4471ac6b2fad9ba9e36ec6ed.jpg)

![](images/4ef4cb87f3f9f1024e549536b22c1a906e4476f64ffb3788110fe8a4581a1477.jpg)

![](images/a264450aa88d9642907a4faab044380d0b6270d85165ff1ccdd3c21c453ce014.jpg)

![](images/437476f79c6287ce92331c729e11f51f29f6f0236eed02cb6cea740ffbed8aea.jpg)

![](images/acd8fef30cb9d4a29cfb06d5b87cacc26bae6d728b961a374947c9f4b1e42d65.jpg)

![](images/dd5b2ba9b4d93ee31a4a447767e1c99a413f5fa490ba66708beec5ba66a366a0.jpg)

![](images/22e6ecac94a5e9ebfcdd1d5254ed29eb812474c15401f7a6801d317221db9c9e.jpg)

![](images/590e16e3ab34481e606b3b51b25e43988e034cb688a181b18ce0a0e25590335c.jpg)

![](images/437603ce62cca490dc994636dfef7c8274b43bbb6148950ff1f814ff9926899e.jpg)

![](images/554df0487e80721506234f7090b86fbd025c06c3ae1aae3ab232313acf451f37.jpg)  
E

![](images/19a38a2a2a6dd899e94f8d99147a94cae1cc87c8d18d8dcdcb1ddc8dbd3ba1ae.jpg)  
F

![](images/510cb59565ba55d39635d35288a68a8bd94fa2429cad7f77d4c4a2599efdd57f.jpg)

G   
Figure 2. CellUntangler allows us to separate the cell-cycle signal from the WT and knockout, Ago2KO, signal present in the HeLa dataset   
![](images/2388d4707776d9bf3e23db46ebe715384dfcb7a4eb1db6184c44e0775a1e7199.jpg)  
(A) The first component of CellUntangler, ${ \pmb z } ^ { 1 }$ , captures the cell cycle.   
(B) The second component, ${ \pmb z } ^ { 2 }$ , projected to 2D using UMAP, filters out the cell cycle and separates WT cells and knockout cells.   
(C) When using the standard preprocessing pipeline, cells separate by cell-cycle stage. WT and knockout cells are mixed together.

(legend continued on next page)

To estimate the posterior distributions for each component $\pmb { z } _ { i } ^ { j }$ , which are intractable to compute directly, we turn to variational inference and use a neural network encoder to output the parameters of the posterior distributions. We provide full details in the STAR Methods section.

# RESULTS

# CellUntangler captures and removes the cell cycle to reveal hidden biological signals

We initially focused on separating the cell cycle from other processes, as cycling cell profiles are expected to exhibit a circular structure (when considering cell-cycle genes) due to the cyclical increase and decrease of gene expression during cell-cycle progression.25–27 We modeled the latent distribution of the cell cycle in a hyperbolic space of dimension two, using the rotated hyperbolic wrapped normal distribution $( { \mathsf { R o W N } } ) ^ { 2 8 }$ in the Lorentz model of the hyperbolic space. A hyperbolic space of dimension two provides a convenient embedding into the Poincare´ disk when the Lorentz coordinates are projected to Poincare´ coordinates, and the RoWN models local variation in the radial direction. We relied on a curated set of cell-cycle marker genes (Table S1). For cell-cycle-independent processes, either the Euclidean or the hyperbolic space may be more suitable, depending on the nature of the signal. Importantly, using separate latent subspaces allows us to capture and remove the cell-cycle signal from other signals (Figure 1B).

We initially applied CellUntangler to scRNA-seq of wild-type (WT) and Ago2 knockout (KO) cells,29 showing that it effectively captured signals in two spaces: one $( \pmb { z } ^ { 1 } )$ reflecting the cell cycle (and mixing the genotypes) (Figure 2A) and the other $( \pmb { z } ^ { 2 } )$ reflecting the genotype (and removing the cell cycle) (Figure 2B). The cell-cycle representation was in the hyperbolic space with the RoWN, $\pmb { z } ^ { 1 } \in \mathbb { H } ^ { 2 }$ , and the cell-cycle-independent one was in Euclidean space, $\pmb { z } ^ { 2 } \in \mathbb { R } ^ { 1 0 }$ . In z1 (Figure 2A), cells also followed the correct progression of the cell-cycle stages: $\mathsf { G } 1 . \mathsf { S } \to \mathsf { S } \to \mathsf { G } 2$ $ \mathsf { G 2 . M }  \mathsf { M . G 1 }$ and back to G1.S. Conversely, a standard scRNA-seq processing and visualization pipeline30–35 entangled the two signals (Figure 2C), with the cell cycle dominating over the genotype.

We validated the cell-cycle signal by examining the expression of individual genes in cells ordered along a pseudotime, obtained by projecting ${ \pmb z } ^ { 1 }$ from Lorentz to Poincare´ coordinates, then measuring the angle of the projected Poincare´ coordinates for each cell relative to the origin of the Poincare´ disk, (0, 0) (Figure 2A; STAR Methods ) (Figure 2D, left; Figure S2A, left). Cell-cycle-related genes exhibited expected expression peaks. For example, CCNE2 peaked shortly after the G1.S transition; RRM2 peaked during S phase, followed by CDK1

peaking at the G2.M transition; and CDC20 peaked at M phase (Figure 2D, left).

By passing ${ \pmb z } ^ { 1 }$ to CellUntangler’s decoder, we enhanced the cell-cycle signal present in the data at the gene-expression level, yielding smoother gene-expression trends with reduced noise (Figure 2D, middle). This enhancement was consistent across other putative cell-cycle marker genes used by Schwabe et al.29 to capture the cell-cycle signal present in the same dataset (Figure S2A, middle), even though these genes were not included as marker genes for our model.

Similarly, passing ${ \pmb z } ^ { 2 }$ to CellUntangler’s decoder filtered out the cell-cycle signal at the gene-expression level. Expression of cellcycle-related genes was flattened (Figure 2D, right; Figure S2A, right). Performing principal-component analysis (PCA) on the enhanced and filtered data further confirmed the effectiveness of CellUntangler: the cell-cycle signal was either enhanced or filtered out as intended (Figures 2E and S2B), and vice versa for the genotype.

We compared CellUntangler to other recent or widely used methods for cell-cycle reconstruction and removal (Table S2). The quality of our cell-cycle reconstruction compared favorably to other methods (Figure 2F; STAR Methods), even on this small dataset of only 1,477 cells. To assess the effectiveness of cellcycle removal, we used $k$ -nearest neighbor (k-NN) classification accuracy (Figure 2G) to distinguish between knockout and WT cells, using 10-fold cross-validation. CellUntangler was among the top-performing methods for smaller values of k. Although Revelio performed better, it relies on a larger number of marker genes and requires prior knowledge of the association between genes and specific cell-cycle phases (STAR Methods). When using the same cell-cycle genes as Revelio, CellUntangler tended to perform similarly to or better than Revelio (Figure S2C).

We further compared the performance of CellUntangler when using the Euclidean space for the cell-cycle component instead of the hyperbolic space with the RoWN. We used the Euclidean space with a dimension of two, $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ , and the Euclidean space with a dimension of 10, $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 1 0 }$ . When using the hyperbolic space, cells were placed near the edge of the Poincare´ disk. However, for the Euclidean space, due to the Kullback-Leibler (KL)-divergence term, cells were placed closer to the origin, making the gap in the circle of cycling cells harder to observe (Figures S2D and S2E). The cell-cycle correlations were highest when using the hyperbolic space with the RoWN (Figure S2F). Regarding the classification accuracy of WT and knockout cells, CellUntangler with the hyperbolic space for the cell-cycle component outperformed using a Euclidean space of dimension 10 and had a similar performance to using a Euclidean space of dimension two (Figure S2G).

We evaluated additional metrics36 for cell-cycle effect removal and the ability to reveal cell identity (knockout or WT) (Table S3) and found that CellUntangler performed well across these metrics, achieving the best scores based on adjusted Rand index, normalized mutual information, and cell-type integration local inverse Simpson’s index.

# CellUntangler captures and removes the cell cycle in mouse embryonic stem cells

We applied CellUntangler to a mouse embryonic stem cells dataset (using all available genes), originally presented by Riba et al.6 to study the cell cycle in this context. We used the hyperbolic space with the RoWN, $\pmb { z } ^ { 1 } \in \mathbb { H } ^ { 2 }$ , to capture the cell cycle and the Euclidean space, $ { \mathbf { z } } ^ { 2 } \in \mathbb { E } ^ { 1 0 }$ , to capture non-cell-cycle-specific signals. The results from CellUntangler agreed with the expression phase from the original study, as the ${ \pmb z } ^ { 1 }$ vectors corresponding to the cells formed a circle, where the initial expression phase, $\theta = 0 . 0$ , progressed to the final expression phase, $\theta =$ 1.0 (Figure S3A). Additionally, the cell-cycle effects were nondiscernible in ${ \pmb z } ^ { 2 }$ (Figure S3B).

We validated the results by examining the expression of cellcycle genes in cells ordered by pseudotime (Figure S3C, left), calculated by measuring the angular position of cells relative to the origin in ${ \pmb z } ^ { 1 }$ (Figure S3A; G1 at $\theta = 0 . 0$ to M at $\theta = 1 . 0$ , STAR Methods). Expression patterns follow expected trends for Ccne2 (peaks at G1.S transition), Rrm2 (peaks at S phase), Cdk1 (peaks at G2.M transition), and Cdc20 (peaks at M phase). CellUntangler’s data reconstructions based on $\pmb { z } ^ { 1 }$ showed reduced expression noise in cell-cycle genes, while the reconstruction from $\scriptstyle { \pmb { z } } ^ { 2 }$ exhibited flattened expression in these genes (Figure S3C, middle and right). The cell-cycle signal was enhanced in the PCA representation of the data reconstruction obtained with $\pmb { z } ^ { 1 }$ and effectively filtered on the data reconstruction with ${ \pmb z } ^ { 2 }$ (Figures S3D and S3E).

We additionally used the Euclidean space with a dimension of two (Figure S3F) and the Euclidean space with a dimension of 10 (Figure S3G) to capture the cell-cycle signal. Again, cells were placed close to the origin in the Euclidean spaces. The cell-cycle pseudotime obtained with CellUntangler had a higher correlation with the expression-phase output from the original study than other methods (Table S4).

# CellUntangler provides insight into the cell-cycle populations containing both cycling and non-cycling cells

Single-cell RNA sequencing datasets typically contain both cycling and non-cycling cells. Although the cycling cells may belong to different types or subsets, they will often all group together in analysis due to the prominent signal from one program (cell cycle) dominating others (cell-type programs), making it difficult to determine their cell-type identities. Conversely, non-cycling cells can make capturing the cell cycle more challenging, as methods may try to assign a phase to each cell assuming it is cycling, or rely on a topological prior, causing them to fail as they attempt to place all cells on a circular manifold. Datasets may also contain technical and biological batch effects, further complicating the analysis.

To assess the ability of CellUntangler to tackle such challenges, we first analyzed a myeloid cell atlas collected across multiple tis-

sues, donors (of both biological sexes), ages, and lab techniques and previously annotated as classical and nonclassical monocytes, conventional type-one dendritic cells (DC1s), conventional type-two dendritic cells (DC2s), migratory dendritic cells (migDCs), mononuclear phagocyte/T cell (MNP/T) doublets, and cycling cells (without a specific cell-type assignment).37 As above, we used a hyperbolic space with the RoWN; $\pmb { z } ^ { 1 } \in \mathbb { H } ^ { 2 }$ to capture the cell cycle; and a Euclidean space, $\pmb { z } ^ { 2 } \in \mathbb { R } ^ { 1 0 }$ , to capture the non-cell-cycle-specific information.

In the cycling component $( \pmb { z } ^ { 1 } )$ , the cycling cells were initially placed along the edge of the Poincare´ disk, while the other cells were distributed throughout the interior of the disk (Figure 3A). Following recentering the origin of the disk, we obtained the expected circular arrangement of cycling cells ordered along the disk circumference in the expected sequential order (Figure 3B, top), surrounding non-cycling cells (Figure 3B; STAR Methods). In both the original and recentered disks, non-cycling cells were clearly mixed with respect to cell type (Figure 3A, bottom; Figure 3B, bottom), confirming that $\pmb { z } ^ { 1 }$ selectively captured cellcycle information.

Conversely, in the second component $( \pmb { z } ^ { 2 } )$ , all cells, including cycling cells, were separated by cell type (Figure 3C). Notably, cycling cells of all phases were integrated with other cell types (Figures S4A and S4B), especially monocytes and DC2s. The small patch of cycling cells likely represents macrophages (discussed below). To validate that the second component, $\scriptstyle { \pmb { z } } ^ { 2 }$ , successfully captured cell-type information, we performed $k$ -NN classification on the manually curated cell types (Figure 3D), achieving a high accuracy of 0.94 for different ks, even though, as expected, these myeloid cells do not form very discrete clusters. (Cycling cells were excluded from the $k$ -NN experiments.)

Moreover, the second component mitigated the technical batch effects well, such as different sequencing techniques, while preserving biological variation, such as organ (Figure 3E). When we used the Euclidean space with a dimension of two to capture the cell-cycle signal, $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ , cycling and non-cycling cells were only separated from each other (Figure S4C), but the cycling cells did not form a circle. Results were similar when using the Euclidean space with a dimension of 10 to capture the cell-cycle signal (Figure S4D). Other methods struggled with this use case as well. For example, scPrisma incorrectly placed non-cycling cells on the circular manifold when attempting to enhance the cell-cycle signal (Figure 3F); the standard Scanpy pipeline, even after regressing out the cell-cycle signal, placed cycling cells into distinct clusters (albeit in proximity to specific cell types) (Figure S4E), and strong batch effects remained (Figure S4F).

We used the k-NN classifier to determine the identity of the cycling cells (STAR Methods) and confirmed those predictions by examining known marker-gene expression (Figures 3G and S4G). Cycling cells predicted to be classical monocytes expressed CD14, predicted DC1s expressed XCR1 and CLEC9A, and predicted DC2s expressed CD1C and CLEC10A. We hypothesized that many cycling cells predicted as MNP/T doublets or uncertain (when classifiers with different values of $k$ did not predict the same cell type) were macrophages, because the original dataset contained macrophages, which we filtered out prior to running CellUntangler. The macrophages in the

![](images/4a0871ef5b1c32ccfe15f6659b0e458d33ec4d689b3c75a92b1ae58240134de0.jpg)  
A   
Cycling Component

![](images/3de28d7352ddf7a739419e1b0dc78865311c33eefce31f9ff32a84a8852783ef.jpg)  
Manually Curated Celltype

![](images/593560ce51fed362017e89a8754310cc267ef3b0106accb8764aa675db8a972e.jpg)  
B   
Cycling Component, Recentered

![](images/4c50791a5b148c1bf9792e76b816caa76d5c82c5920e3411a7fea64234c32f1c.jpg)  
Manually Curated Celltype

![](images/1dbb76d244ae7fcdc8ff4b4cfb8d2ae88634229e087051808890b97d4fe19a2e.jpg)  
C   
Non-Cycling Component

![](images/3cfff74bb7a7694db25200af6d9ad057c92c7adcc61adc59fe9c5f7e0a2cb84a.jpg)  
Manually Curated Celltype

![](images/92a169db8f0c4184866ecd48c0251bc00ed463ec486fcd57c0baf19b878fb844.jpg)  
D   
E

![](images/f13bddcb7ea968ee469bcf61bf15ccd69961cce3ac3da6c2089f884d26a3671e.jpg)

![](images/4e167b6780fc928aa92f26f80c5ba46f406ef9b8f7dba9835205c1e8e50b2587.jpg)

![](images/d853b0fbc7cd4142e1070ba5713ea6b37b6a7a6fe75a5a068c3754ce856e0eff.jpg)

![](images/b19b3092e53ccab707d3b0b0ccab95d50d3e40124ebacbe2087e57db59475f67.jpg)  
G

![](images/205d1e061321e4e678ddf5126ade29440c670abbcf8617b189e5a9acd8fc1a3d.jpg)

![](images/26dc117c85ef753e0b6247c6c619e10ab088ebea1fb1f1f1924d45f207f83fe9.jpg)  
I   
Figure 3. CellUntangler outputs embeddings that separately capture the cell cycle and cell type

Embeddings capturing cell-type information no longer contain the effects of the cell cycle.   
(A and B) (A) The embeddings of the first component, ${ \pmb z } ^ { 1 }$ , before recentering, and (B) after recentering the origin to (− 0.55, 0.0).   
(C) The embeddings of the second component, $z ^ { 2 }$ , after projecting to 2D using UMAP.   
(D) The k-NN accuracies on the manually curated cell type using ${ \pmb z } ^ { 2 }$ , excluding cycling cells. Boxplots depict the medians and the interquartile ranges (IQRs). The whiskers are the lowest datum still within 1.5 IQR of the lower quartile and the highest datum still within 1.5 IQR of the upper quartile.   
(E) The embeddings of the second component, $z ^ { 2 }$ , colored by the batches present in the dataset.   
(F) UMAP of the cells after enhancing the data for the cell-cycle signal using a cyclic topological prior with scPrisma.   
(G) Marker gene expression for predicted cell type of the cycling cells.   
(H and I) (H) The embeddings of the first component, ${ \pmb z } ^ { 1 }$ , and (I) the second component, $z ^ { 2 }$ , when the dataset is composed of only non-cycling cells.

original dataset included alveolar and intermediate macrophages (from the lung), intestinal macrophages (jejunum), and erythrophagocytic macrophages (spleen, liver, mesenteric

lymph nodes) (Figure S4H).37 These cells did not express the expected T cell marker genes for MNP/T doublets. Most of these predicted MNP/T doublets were found in the lung and

expressed markers of alveolar macrophages, including GPNMB and TREM2 (Figure S4I). These cycling cells may have been classified as MNP/T doublets because some of the MNP/T doublets may contain macrophages, and the MNP/T doublets also expressed GPNMB and TREM2 (Figure S4A). When examining the distribution of uncertain cells by organ (Figure S4J), we observed that cycling cells present in the jejunum expressed intestinal macrophage markers CD209 and IGF1. Similarly, cycling cells present in the lung expressed GPNMB and TREM2, markers of alveolar macrophages.

Datasets may consist entirely of non-cycling cells. To evaluate this scenario, we ran CellUntangler on the myeloid cell dataset after excluding all cells annotated as cycling, using the same model settings. In ${ \pmb z } ^ { 1 }$ , the cells no longer formed a circle, as the non-cycling cells were placed in the origin (Figure 3H), whereas cell-type information was still well captured in ${ \pmb z } ^ { 2 }$ (Figure 3I).

We also ran CellUntangler on a retina cell dataset consisting of 121,309 cells.38 The dataset contains various cell types, primarily immune cells and macroglia, including both cycling and noncycling microglia, as well as a very rare cycling astrocyte subset that was only identified through sub-clustering of the astrocytes in the original study.38 We used CellUntangler to capture the cell cycle in the hyperbolic space with the rotated wrapped normal distribution, $\pmb { z } ^ { 1 } \in \mathbb { H } ^ { 2 }$ , and the Euclidean space to capture noncell-cycle-specific signals, $\pmb { z } ^ { 2 } \in \mathbb { E } ^ { 1 0 }$ . In the cell-cycle component, cycling microglia were placed along the edge of the Poincare´ disk (Figure S5A). Importantly, the rare cycling astrocytes also lay along the edge of the Poincare´ disk. After recentering the origin, the cycling microglia formed a circle surrounding the non-cycling cells (Figure S5B). In the non-cell-cycle component, cells separated by cell type (Figure S5C). As expected, both cycling microglia and cycling astrocytes expressed canonical cell-cycle genes (Figures S5D and S5E). After removing the cell-cycle effects, the cycling microglia were integrated with the non-cycling microglia (Figures S5F and S5G).

# CellUntangler captures differentiation trajectories

Thus far, we have used the Euclidean space to capture the noncycling component. However, some programs, such as those that govern cell differentiation trajectories, may be better represented in the hyperbolic space.23,24 To demonstrate the versatility of CellUntangler, we tested it on a dataset of mouse pancreatic cells,39 which included both cycling and non-cycling cells, undergoing differentiation. This dataset exhibited two distinct signals: a cell-cycle signal from the cycling cells and a strong differentiation trajectory signal for endocrine cells (alpha, beta, delta, and epsilon cells).

To capture these signals, we employed CellUntangler with two hyperbolic spaces: one for the cell cycle $( \pm \pm \infty ) ( \pm 2 )$ , with the RoWN) and another for differentiation trajectories $( \pm \in \mathbb { H } ^ { 2 } )$ ). As expected, the first component $( \pmb { z } ^ { 1 } )$ successfully captured the cell-cycle signal (Figure 4A). After recentering, the cycling cells were arranged in a circular pattern around the non-cycling cells (Figure 4B; STAR Methods). Importantly, the second component $( \pmb { z } ^ { 2 } )$ effectively captured the differentiation trajectory. In the pancreas, ductal cells gradually induce Ngn3 first to become Ngn3-low cells, followed by Ngn3-high cells, and, finally, the Ngn3-high cells express the transcription factor Fev (pre-endo-

crine cells) and differentiate into alpha, beta, delta, or epsilon cells (Figure 4C).

Further analysis of the pre-endocrine cells39 determined which cell type the cells were committed to. As expected, the $F e v ^ { + }$ alpha cells were placed before the alpha cells and, similarly, for the beta and delta cells. However, in the uniform manifold approximation and projection (UMAP) embeddings from studying pancreas cell development,40 the differentiation signal is entangled with the cell-cycle signal, and, notably, the finegrained developmental trajectories are more clearly delineated in CellUntangler’s ${ \pmb z } ^ { 2 }$ embeddings compared to the UMAP embeddings (Figure 4D). For example, the $F e v ^ { + }$ delta cells were placed before the mature delta cells in the hyperbolic embeddings but separated by the $F e v ^ { + }$ beta cells in the UMAP embeddings (Figures 4C and 4D). Importantly, the epsilon cells were split into two groups: $A c s I { 1 } ^ { + }$ epsilon cells41 and Acsl1- epsilon cells (Figure 4E). The $A c s I { 1 } ^ { + }$ epsilon cells were placed following the $F e v ^ { + }$ epsilon cells and the Acsl1- epsilon cells were placed following the $F e v ^ { + }$ Pyy cells. Previous studies39,40,42 also place the $F e v ^ { + }$ epsilon and $F e v ^ { + }$ Pyy cells before the epsilon cells, but the pattern is much clearer in CellUntangler’s embeddings.

# CellUntangler captures and filters spatial zonation signals

While the cell cycle is an illustrative and common form of a predominant signal, CellUntangler can generalize to other cases where we wish to capture, distinguish, or remove different processes in single cells.

To demonstrate this broader applicability, we applied CellUntangler to a dataset of hepatocytes profiled from the mouse liver.43 Hepatocytes in the liver have both zonation programs, reflecting their spatial location (and distinct functional requirements) in the liver lobules,44 and circadian programs, reflecting timing in the light-dark cycle. In this dataset, cells from across the lobules were sampled at four evenly spaced time points throughout the day. Using the standard preprocessing pipeline, the spatial and temporal signals are entangled (Figure 5A). CellUntangler can capture and filter the spatial signal so that it is separated from the temporal signal.

We used the Euclidean space to capture zonation in the first component, $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ , relying on 50 spatial marker genes43 (Table S1) and the second component, $\mathbf { z } ^ { 2 } \in \mathbb { E } ^ { 1 0 }$ , for the nonzonal (circadian) signal. When viewing ${ \pmb z } ^ { 1 }$ individually by the different zonation layers, the organization followed the expected progression from layer 1 to layer 8 (Figure 5B) based on the second dimension coordinate (the y coordinates). Layer 1 cells were placed near the bottom of the plot, layer 2 cells were placed slightly above, and so on, all the way to layer 8 cells. By adding the median position of each layer in the y axis of ${ \pmb z } ^ { 1 }$ , we could clearly see the monotonic increase in the y coordinates from layer 1 all the way to layer 8. Furthermore, the zonated genes Cyp2f2 and Cyp2e1 were expressed in opposite regions, since layers 1–8 were organized along the central-portal axis and Cyp2f2 was portally expressed while Cyp2e1 was centrally expressed (Figure 5C). The spatial and temporal signals were separated, since the cells from different times (zeitgeber time, 0, 6, 12, 18 h) were mixed in $\pmb { z } ^ { 1 }$ (Figure 5D), whereas, in $\scriptstyle { \pmb { z } } ^ { 2 }$ , the cells separated by time point only and not by layer (Figure 5E).

![](images/720455cff9af776ac77a07409e651727ca97481525983ae87d35f679b5f2d43e.jpg)  
A   
Cycling Component

![](images/55f03c659f90be6f2df619b06430dff89a044de1b0ccaf1a9453a1e45069d825.jpg)  
B   
Cycling Component, Recentered

![](images/606843a94a223cbf88321d661934674ab13dac4c3a112d0a9e7f5fa7219e1ec1.jpg)  
C   
Non-Cycling Component

![](images/2c1ecf394d4e6b9a78896b686dad21a278b39d0302b89f2144f62c4fe7386553.jpg)

![](images/a9f3b12a93c476ef29b535b4c91fc5cb5ef20efcf6cb36b1c926efc290b1fe25.jpg)

![](images/eb2db594c3048fa5df8a1dc8becc9f36138ac799ec7e3fb8a58f353cd39f2d98.jpg)

![](images/da1118459099e287e4afc89c3b75d56a339acdcd21d8c9477b74147d8e61d422.jpg)

![](images/edb8447e552c47c3dfc87a88d37271a09780ced9ba966b955af446ef6dc05985.jpg)

![](images/1e056cec84896f33aef0c432e96314d142b68c35c3995a3f016884fe9540a1a2.jpg)

![](images/90ffe8cbdb07ecf31046821ebbc120366be0e866adb360b9067a1a2d73576840.jpg)  
D

![](images/473c5ec7bed8407599f24c6b2e8c248554a3ceb6c46fc61c9d4353c5f8f551bb.jpg)

![](images/9b7eb1c3f197a141ad8bdfaea40becd136451db0c366d84d954f040b6705d754.jpg)  
E   
Figure 4. CellUntangler separates the cell cycle into one component and the differentiation trajectory into the other component

(A and B) (A) The embeddings of the first component, ${ \pmb z } ^ { 1 }$ , before recentering and (B) after recentering the origin to be (0.4, 0.1).

(C) The differentiation trajectory is captured in the second component, $z ^ { 2 }$   
(D) A previously published UMAP of the same cells input to CellUntangler from the mouse pancreas dataset.   
(E) Cells are colored by Acsl1 gene expression (size-factor normalized and log1p transformed). The Acsl1+ epsilon cells and Acsl1- epsilon cells are circled in red (above and below).   
In (C) and (D), the transition from Fev+ delta to mature delta cells is circled in black.

We examined the expression of spatiotemporal informative data with the zonation signal filtered (passing $\scriptstyle { \pmb { z } } ^ { 2 }$ to the decoder). genes (Elovl3 and Pck1) in the preprocessed data, the data For Elovl3, differential expression across zonation layers enhanced for zonation (passing ${ \pmb z } ^ { 1 }$ to the decoder), and the (Figure 5F, left) was retained for the zonation-enhanced data

![](images/c5ccc4960be417e601d1093f362424f23bdbcda190ce25fa40529dcd245f301c.jpg)  
A   
Preprocessed Data

![](images/b3509130ad0027c38d7b5eba001370169fef119d6ae5ec99f91e36ad03a2f06c.jpg)

![](images/c5540ae4a86c5355e6428ce4844ffc33985bfbb28fad6ef71d9f378a7c61c63c.jpg)  
B

![](images/549d3bef949b56d43cfba6af4ed5a71fab24ef6fbffb34984b911b7f18f0ce7e.jpg)  
C

![](images/2eb15da856267d872ff4342c619ddddddcc8d78fef9f38df0afb707567b51acc.jpg)  
D

![](images/85188b7012acbcbf9a3f48de603cb6adfc68401c691223cbaba9a1ac13ae3cc2.jpg)  
E

![](images/df9f97a9b84be4eec05270b55fa3b345fa1bf54d640766cc2cc461a33c6fb61b.jpg)  
F

![](images/7ea017fd03ac328a8b35ee86c28b6cd42e7364de7a7fec0913f15b3d8b0e160c.jpg)

![](images/23856cf85237318d5b0d5ca3ede0271be9fb2bc2f5f86a64698b5f4401358e0c.jpg)  
G

Figure 5. Spatial and temporal signals are captured and separated with CellUntangler   
![](images/7739b43a3b749f6170ea01cfdcb2a5cb1f533d33885f99f0f27217500145f6a0.jpg)  
(A) When using the standard preprocessing pipeline, the spatial and temporal signals are entangled.   
(B) The embeddings of the first component, $\pmb { z } ^ { 1 }$ , plotted by individual layer. The median coordinates of each layer are circled in black and labeled.

(legend continued on next page)

and flattened for the zonation-filtered data. Across circadianrhythm time points (Figure 5G, right), Elovl3 expression was flattened for the zonation-enhanced data and retained for the zonation-filtered data. Gene expression varied similarly for Pck1 across zonation layers (Figure 5G, left) and circadian-rhythm time points (Figure 5G, right).

We next analyzed another scRNA-seq dataset of liver hepatocytes from mice in fed, fasted, and starvation states.45 Again, we used the Euclidean space to capture zonation in the first component, $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ , relying on 50 spatial marker genes43 (Table S1) and the second component, $\pmb { z } ^ { 2 } \in \mathbb { E } ^ { 1 0 }$ , for the nonzonal (time after feeding) signal. The y axis of the 2D Euclidean latent space $( \pmb { z } _ { 2 } ^ { 1 }$ , where the subscript 2 represents the second dimensional coordinate) effectively captured the spatial zonation signal (Figures 6A and 6B), with central hepatocytes (expressing marker gene Cyp2e1) located at the top and portal hepatocytes (expressing marker gene Cyp2f2) at the bottom. Latent dimensions 5 $( \pmb { z } _ { 5 } ^ { 2 } )$ and 6 $( \pmb { z } _ { 6 } ^ { 2 } )$ captured the time after feeding (Figure 6C), while the spatial zonation information was removed from ${ \pmb z } ^ { 2 }$ , as shown by the lack of Cyp2e1 expression variation in the $\scriptstyle { \pmb { z } } ^ { 2 }$ UMAP (Figure 6D). Importantly, by disentangling the spatial-zonation signal, we were able to identify a small IFN-response hepatocyte subset that had been missed in the original study (Figure 6E).

The second coordinate of the first component, $\pmb { z } _ { 2 } ^ { 1 }$ , captured not only the portal-central axis but also more detailed spatial zonation information with the liver lobule. For example, we can see a gradient in Slc1a2 expression at the very top, followed by the expression of Cyp2a5, and then that of the portal gene Aldh1b1 at the bottom (Figure 6F). This pattern was consistent for the hepatocytes from different time points. Only at the starvation stage, nearly no hepatocytes expressed Slc1a2. The results align with previous findings that, under starvation, central hepatocytes take on gene-expression characteristics of portal hepatocytes.45 Thus, $\pmb { z } _ { 2 } ^ { 1 }$ captured fine-grained spatial-zonation information and can be considered as the liver lobule’s ‘‘pseudospace.’

CellUntangler can be used for counterfactual reasoning by setting $\pmb { z } _ { 2 } ^ { 1 }$ of cells to represent central (e.g., $\pmb { z } _ { 2 } ^ { 1 } ~ = ~ 2 . 6 )$ or portal (e.g., $\mathbf { z } _ { 2 } ^ { 1 } ~ = ~ - 2 . 6 )$ regions and using the CellUntangler decoders to estimate the expression of genes. For each gene, we calculated the ratio of its expression in the central region to the total expression in both central and portal regions. This ratio was used to classify genes as central or portal markers (Figure 6G). For the 50 known marker genes used for CellUntangler analysis, the calculated ratios perfectly classified these 50 genes as central or portal markers, consistent with the ground-truth classification from a mixed-effects model43 (x axis: the $\mu$ parameter from the model, where negative values indicate central markers and positive values indicate portal markers; Figure 6G). Using these ratios, we identified 44 central genes (ratio $< 0 . 2$ ) and 25 portal genes (ratio $> 0 . 8$ ) and used these genes to calculate genesignature scores for each cell. These gene-signature scores showed gradients along the $\pmb { z } _ { 2 } ^ { 1 }$ axis (Figure 6H). Based on the

CellUntangler-decoded expression, we identified genes that were upregulated in the starvation state (Figure 6I). The top two genes, Cyp4a10 and Cyp4a14, are known to play central roles in the $\omega$ -oxidation of fatty acids and have previously been shown to be upregulated in fasting.46

# CellUntangler effectively captures and removes diverse biological signals and scales to large datasets

We next used CellUntangler to analyze mast cells in the context of eosinophilic esophagitis (EoE), a chronic inflammatory disease of the esophagus.47 Mast cells are enriched in the esophageal mucosa of patients with active EoE compared to healthy individuals. However, as tissue-resident cells, mast cells also exhibit a strong tissue-dissociation signal, complicating the analysis of their function. Here, we used CellUntangler to capture and remove the tissue-dissociation signal using a set of 34 tissuedissociation signature genes48 (Table S1). We used $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ to capture the tissue-dissociation signal and $\pmb { z } ^ { 2 } \in \mathbb { E } ^ { 1 0 }$ to capture other signals such as disease. As expected, we observed that ${ \pmb z } ^ { 1 }$ was correlated with the tissue-dissociation signature score4 9 (calculated by Scanpy) (Figure S6A). In $\scriptstyle { \pmb { z } } ^ { 2 }$ , cells were clearly grouped by disease status but not by the tissue-dissociation signal (Figure S6B). In contrast, using the standard pipeline, with batch correction on version $1 0 \times$ Chemistry) using Harmony,50 we did not observe this pattern because of the strong tissue-dissociation signal in the dataset (Figure S6C). We next wanted to detect the upregulated genes in mast cells from active EoE patients compared to those from healthy individuals.

Using $\scriptstyle { \pmb { z } } ^ { 2 }$ and CellUntangler’s decoder, we obtained the top 20 genes upregulated in active cells compared to healthy cells (Figure S6D; STAR Methods). These top upregulated genes include ITGA2B. ITGA2B is a well-known marker of megakaryocytes/platelets. It has also been shown to be expressed in bone marrow-derived mast cells and modulates chronic inflammation.51 We used the top 20 genes obtained with CellUntangler to compute ‘‘mast cell activation’’ signature scores49 in individual cells. We found that mast cells from active EoE patients upregulated this gene signature compared to those from healthy or remission patients (Figure S6E). Similarly, ITGA2B expression was higher in active EoE patients compared to healthy or remission patients (Figure S6F).

Furthermore, we examined a dataset of peripheral blood mononuclear cells (PBMCs) stimulated with IFN- $\beta$ .52 By filtering out the cell-type signal from the PBMCs, we can focus on studying the differences between control and stimulated cells across cell types. We used cell-type marker genes31,53 (Table S1) to separate the cell-type and stimulation signals into different components, $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 1 0 }$ and $\pmb { z } ^ { 2 } \in \mathbb { E } ^ { 5 }$ , respectively. We visualized $\pmb { z } ^ { 1 }$ (Figure S7A) and ${ \pmb z } ^ { 2 }$ (Figure S7B) to confirm that the cell-type and stimulation signals were separately captured. The $k$ -NN accuracies on cell type using ${ \pmb z } ^ { 1 }$ were ${ > } 0 . 8 5$ across ks (Figure S7C). IFN- $\beta$ stimulation activates the JAK-STAT signaling pathway in cells. However, this can be obscured by other factors (e.g., cell

![](images/e1489ab892c2db503567d7de7b5c0cbaa080c0a6f67f02634a053ba17056f2a5.jpg)  
A

![](images/12ae037fbb91cb97722e1ac625898856e40134599bfc5d1655c4733252b3e42b.jpg)  
B

![](images/514091a41d303bee7c672af18794335293006ff90afd9b91d1c430003ed429e3.jpg)  
C

![](images/a42ed31902a2ebd5f68631811b18114fee6480f095f98ebdc2989bdacf0a992a.jpg)  
D

![](images/e6b0fb8ba55b6b88ebe34ebebcd3eac9753392871a42a9d1c72bdb76c5588984.jpg)  
E

![](images/e7211331b5ebea75096179a34c963261f1d6f3298a4a8c92cd982bcb422df203.jpg)

![](images/780cc54eb326e64240227bf4965b288798a64ba53517b265b93e7985219c321c.jpg)  
4h

![](images/822d96997a13f741c1771b11acb6a24ec2eef21ede4a3703db2eb27116b22462.jpg)  
8h

![](images/be47754777a69601a7e987a4f1df29811b1f6e176cfb4b037d7b049f542a7fa2.jpg)  
16h

![](images/b48b56c70a2448ca206fd6bf6076f92bce6d5e772619ae5360ca385fc4e3daf7.jpg)  
24h

![](images/8033a39afc2149a42607556d2e211526d4031e77579604dc55089be4df0e7c31.jpg)

![](images/f3a2e87955a3b53169903c4c7291487a7afec0cc690ae852479e5064ea57e8d6.jpg)

![](images/a0ff71f334db5f84d8842ecffe1af882ab18b011ebd4cc3a247cb771bfa8933a.jpg)

![](images/b73091978fc025acf3ac320977695a4a5ebe76723861c346914124197a0d58b3.jpg)

![](images/3e6bb973dc814ebe0524f3ec9c1d64f71faec6d1660d80d2eaccbdfc8a391faf.jpg)

![](images/431cf8466d1d3bf51771a08ca26f4d87381886089c8483aae194f436ed8e8e40.jpg)

![](images/ae4c06e138ae257deb142f5f554a06586d9f58182968d158f61114c773aac089.jpg)

![](images/afcb5309285a4413083ab084b6b3d056f5257373b5ee9375ab4183fdf23c3dbc.jpg)

![](images/e2cd2a8cb2a0851ca9482a26112aaf65ff4f2ac378c04de3822a4db7d06a6595.jpg)

![](images/7c0cf1190a44572c24bb9474c72040bc8bc3c3e57e99a190c2004db9d0922ba8.jpg)

![](images/8e0d35617e9724f72b76658f91e86f332ce4a9fe8ea51c6007f7df4e3a274699.jpg)

![](images/98ed67ee606294c9c1a6a2a625bdf51683430c27f8c5ac3f13dc2d50d0c62d26.jpg)

![](images/b63d71d0588e7c5cbeaa8025c5d1096d5b0ea0728907baefc35edd38c734d6ba.jpg)

![](images/f43ada3dfa114ae8ef76c6b2ad73da696f506f07824e0020d125506a70c0bf6b.jpg)  
Portal scores (from 25 genes)

![](images/3f2868c4db69dcafdc80bf4a548ab99941f9d68647d815c5ebef303f89116f8b.jpg)  
I

Central   
Figure 6. CellUntangler analysis of hepatocytes from mice in fed, fasted, and starvation states   
![](images/3aae3dda23fa919926bc85d4517117342c6d52aae7fb9e2549af501e6e93cf33.jpg)  
(A and B) (A) We use ${ \pmb z } ^ { 1 }$ to capture hepatocyte spatial-zonation information (from portal to central regions) and ${ \pmb z } ^ { 2 }$ to capture other signals, such as time after feeding. The second coordinate $( \pmb { z } _ { 2 } ^ { 1 } )$ of ${ \pmb z } ^ { 1 }$ captures the spatial zonation, as shown by the expression of central marker gene Cyp2e1 and (B) the portal marker gene Cyp2f2.   
(C) The fifth and sixth coordinates of ${ \pmb z } ^ { 2 }$ capture the temporal information.   
(D) The second component ${ \pmb z } ^ { 2 }$ UMAP is colored by Cyp2e1 expression.

types), resulting in control and stimulated cells having similar JAK-STAT scores (mean of − 0.111 in the unstimulated cells and 0.0972 in the stimulated cells), although statistically significantly different (Mann-Whitney U test $p$ value [two-sided]: 4.619e− 252) (Figure S7D). We used CellUntangler to obtain a gene reconstruction with the cell-type signal filtered out by passing $\scriptstyle { \pmb { z } } ^ { 2 }$ to CellUntangler’s decoder. Using this reconstruction, the stimulated cells had a JAK-STAT score54 more noticeably higher than the control cells (Figure S7E) (mean of − 0.587 in the unstimulated cells and 0.516 in the stimulated cells; Mann-Whitney U test $p$ value [two-sided]: 0.0).

We then examined the genes upregulated due to IFN- $\beta$ stimulation using $\scriptstyle { \pmb { z } } ^ { 2 }$ (STAR Methods). One-hundred control cells and 100 stimulated cells were grouped into 100 pairs, and we subtracted the reconstructed control expression from the reconstructed stimulated expression for each pair. We obtained the top 50 genes with the largest positive difference for each pair and counted the frequency of these genes. As expected, genes such as ISG20 and IFIT1 were present in the top 50 genes with the highest frequency (Figure 6F).

Finally, to assess the efficiency and scalability of CellUntangler, we used a large high-grade serous ovarian cancer dataset55 with 927,205 cells and 3,038 genes. We subsampled an increasing number of cells (i.e., 5,000, 10,000, 20,000, 40,000, 80,000, 160,000, 500,000, 750,000, 927,205). For subsamples with fewer than 100,000 cells, we ran CellUntangler for 500 epochs. As datasets with a large number of cells may require fewer epochs, for subsamples with more than 100,000 cells, we ran CellUntangler for 50 epochs. We measured the runtime of CellUntangler on a central processing unit (CPU) (Figure 7A) and an A100 graphics processing unit (GPU) (Figure 7B). The average runtime, over three runs, was 264.16 min on CPU and 94.84 min on the GPU (STAR Methods).

We found that CellUntangler achieved strong performance even after only 50 epochs on the full dataset (Figures 7C and 7D). For the experiments, we used CellUntangler to capture and remove the IFN-response signal in the ovarian cancer tumor microenvironment with a set of 65 upregulated genes in human PBMCs after IFN- $\beta$ stimulation52 (Table S1). We used the Euclidean space of dimension two to capture the IFN- $\beta$ response signal, $\pmb { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ , and the Euclidean space of dimension 10 to capture the cell type, $ { \mathbf { z } } ^ { 2 } \in \mathbb { E } ^ { 1 0 }$ . As expected, the first component, ${ \pmb z } ^ { 1 }$ , captured the IFN-response signal (Figure 7C), while the second component, ${ \pmb z } ^ { 2 }$ , captured the cell type (Figure 7D). Visualization of ${ \pmb z } ^ { 1 }$ by individual cell type further revealed that different cell types within the tumor microenvironment exhibited IFN- $\beta$ responses (Figure 7E). These results suggest that a broader range of cell types, beyond the lympho-

cytes originally reported,55 respond to IFN stimulation in this context.

# DISCUSSION

We introduced CellUntangler, a deep generative model designed to capture and separate biological signals in cells by embedding them into a decomposed latent space, where each subspace can be Euclidean, hyperspherical, or hyperbolic. CellUntangler allows us to obtain separate embeddings for each signal, and we demonstrated its effectiveness on datasets consisting of the cell-cycle signal along with genetic or cell-type differences or differentiation trajectories, zonation and circadian signals, cell dissociation effects and disease states, or IFN response and cell types.

CellUntangler works well on datasets composed of only cycling cells. On the HeLa cell dataset,29 it successfully separated cells by cell-cycle stage and by genotype, and, when comparing $k$ -NN accuracies, it showed favorable performance for smaller values of $k$ and comparable results for larger values. Although Revelio29 performed similarly well, it required more cycling genes and prior knowledge of the cell-cycle stage for each marker gene. CellUntangler only requires knowledge of the marker genes for the signal. scPrisma,10 which does not require any prior knowledge of marker genes, demands more hyperparameter tuning for the test dataset. On the dataset of mouse embryonic stem cells,6 the cells proceeded in the order of pseudotime, while no such ordering was observed in the second latent subspace. Visualizing the data in the Poincare´ disk also provides a convenient measure of pseudotime, based on the angle from the origin. We found that our pseudotime estimation correlated well with the ground truth, demonstrating the effectiveness of the hyperbolic space with the RoWN28 in capturing the cell-cycle signal. A key strength of CellUntangler is its ability to handle both cycling and non-cycling cells within the same dataset. Other methods may struggle in this regard, as they typically assume all cells follow the cell-cycle trajectory.9,10 CellUntangler, however, distinguishes cycling cells from non-cycling cells by positioning cycling cells along the edge of the Poincare´ disk.22 In addition, CellUntangler performs well in specifically capturing signals of interest, enabling the identification of rare cycling astrocytes alongside other cycling microglia in mouse retinal cells.38 In the mouse liver hepatocyte datasets, CellUntangler accurately recovered the spatial zonation signal in $\pmb { z } ^ { 1 }$ , which can be considered as pseudospace and can be useful for studying development and tissue biology.34 In the high-grade serous ovarian cancer dataset,55 CellUntangler revealed that a broad range of cell

![](images/d87360a235e307cbfbd49e02f0a6fa9443f76770bd2ad64d379017b0d516552c.jpg)

![](images/1ca9ba9d660ea714e636e46be28a12d2808d796c958b792c3e938f64869a9d51.jpg)

![](images/567e4bac8cfd07d0240da2f37cf20f9a6e01dff490ca45abc947fd0216c9c2f1.jpg)

![](images/92bc2429b5cf3715a63e211cfa59a0f736a20fd9e351457c37cdd93942ade6ed.jpg)

![](images/88d6f31bb7530b32347e025db34d08269352de7cca48d2fb804903b54f29c911.jpg)  
Figure 7. CellUntangler identifies broad cell types of the high-grade serous ovarian cancer tumor microenvironment that respond to IFN and are scalable to large numbers of cells

(A and B) (A) The average runtime over three runs of CellUntangler on CPU and (B) an A100 GPU. Datasets with less than 100,000 cells were run for 500 epochs, and datasets with more than 100,000 cells were run for 50 epochs.   
(C and D) (C) The embeddings of the first component, ${ \pmb z } ^ { 1 }$ , and (D) the embeddings of the second component, $z ^ { 2 }$ , projected to 2D using UMAP.   
(E) The embeddings of the first component, ${ \pmb z } ^ { 1 }$ , plotted individually by cell type.

types of the tumor microenvironment respond to IFN beyond just lymphocytes reported in the original study.55

Importantly, CellUntangler captures multiple signals in simultaneous representations that capture and filter out the desired signals, reducing the number of steps required, and the second component can retain relevant cell information while filtering out the prominent effects of another process, such as the cell cycle, zonation,43,45 or cell dissociation signal.47 In the immune cell dataset,37 cell-type information is preserved, allowing for accurate identification of the cell types of cycling cells, which can help interpret scRNA-seq datasets. We can readily use CellUntangler to identify the origin of heterogeneous cell populations, e.g., migratory dendritic cells, thereby facilitating biological discovery. In the pancreatic cell dataset,39 it captures a differentiation trajectory. In the immune cell dataset, it also addresses batch effects, ensuring that irrelevant information is not captured in the latent spaces, eliminating the need for a separate step to remove such noise.

Crucially, CellUntangler can distinguish, capture, and filter signals other than the cell cycle, such as zonation and circadian rhythms in the mouse liver cell dataset,43,45 and only knowledge of some marker genes for the primary signal is required. Additionally, CellUntangler can be extended to use more complex latent spaces with multiple subspaces. For example, the cell cycle could be represented by embedding cells along a cylinder, the product space of a circle and a line. Analyses with markers for organ-specific features and multiple subspaces could also be used to tackle variation from the organ in the immune cells dataset. As a deep generative model, CellUntangler is scalable to process large datasets. We anticipate that CellUntangler will be a powerful tool for extracting and filtering various signals for downstream analysis, and its flexibility in latent space will enable us to gain deep insights into single-cell data.

# Limitations of the study

Compared to unsupervised methods, CellUntangler requires a set of marker genes for each signal as input. The marker gene sets used in this study are provided in Table S1. However, marker genes for certain signals of interest may not be readily available. In such cases, users can identify a small set of highly specific marker genes through differential-expression analysis or a literature search, potentially augmented with larger language models. In the future, we plan to compile and release more marker gene sets for broader use. In this study, we focused on scRNA-seq data analysis; applications of CellUntangler to other single-cell data modalities, such as scATAC-seq, spatial transcriptomics data, or multi-omics data,31,56,57 has not been explored and represent promising directions for future research.

# RESOURCE AVAILABILITY

# Lead contact

Further information and requests for resources should be directed to and will be fulfilled by the lead contact, Jiarui Ding (jiarui.ding@ubc.ca).

# Materials availability

This study did not generate new unique reagents.

# Data and code availability

• All data used in this study is publicly available. The datasets used are available through their sources in the key resources table.   
• All original code has been deposited in GitHub (https://github.com/ Ding-Group/CellUntangler) and achieved in Zenodo (https://doi.org/10. 5281/zenodo.17375139).   
• Any additional information required to reanalyze the data reported in this paper is available from the lead contact upon request.

# ACKNOWLEDGMENTS

This work was supported by a Discovery grant from the Natural Sciences and Engineering Research Council of Canada (NSERC) and a department startup fund from the University of British Columbia (to J.D.) as well as the Klarman Cell Observatory (A.R.). J.D. is a Canada Research Chair and is supported by the Canadian Institutes of Health Research through the Canada Research Chair Program. The computational resource is partially supported by the Canada Foundation for Innovation and John. R. Evans Leader Fund (to J.D.). This research was supported in part through the computational resources and services provided by Advanced Research Computing at the University of British Columbia.

# AUTHOR CONTRIBUTIONS

J.D. and A.R. conceived the study and developed the prototype model. J.D. and S.C. developed the model. S.C. conducted experimental analyses and interpreted the results with supervision from J.D. and A.C. S.C., J.D., A.R., and A.C. wrote the manuscript.

# DECLARATION OF INTERESTS

A.R. is an employee of Genentech, a member of the Roche Group, and has equity in Roche. A.R. is a co-founder and equity holder of Celsius Therapeutics, an equity holder in Immunitas, and until 31 July 2020 was on the scientific advisory board of Thermo Fisher Scientific, Syros Pharmaceuticals, Neogene Therapeutics, and Asimov.

# STAR★METHODS

Detailed methods are provided in the online version of this paper and include the following:

# • KEY RESOURCES TABLE

# METHOD DETAILS

○ The CellUntangler model   
○ The rotated hyperbolic wrapped normal distribution   
$\circ$ Recentering the origin   
○ The general CellUntangler model   
○ Model structure   
○ Cell-cycle genes and other marker genes   
○ Cell-cycle pseudotime   
○ Cell-cycle reconstruction   
○ Cell identity of cycling cells   
○ Batch effect removal   
○ Discovering upregulated genes   
○ Parameter setting for other methods   
○ Datasets

# SUPPLEMENTAL INFORMATION

Supplemental information can be found online at https://doi.org/10.1016/j. xgen.2025.101073.

Received: January 23, 2025

Revised: August 12, 2025

Accepted: October 28, 2025

Published: December 1, 2025

# REFERENCES

1. Stegle, O., Teichmann, S.A., and Marioni, J.C. (2015). Computational and analytical challenges in single-cell transcriptomics. Nat. Rev. Genet. 16, 133–145. https://doi.org/10.1038/nrg3833.   
2. Buettner, F., Natarajan, K.N., Casale, F.P., Proserpio, V., Scialdone, A., Theis, F.J., Teichmann, S.A., Marioni, J.C., and Stegle, O. (2015). Computational analysis of cell-to-cell heterogeneity in single-cell RNA-sequencing data reveals hidden subpopulations of cells. Nat. Biotechnol. 33, 155–160. https://doi.org/10.1038/nbt.3102.   
3. Barron, M., and Li, J. (2016). Identifying and removing the cell-cycle effect from single-cell RNA-Sequencing data. Sci. Rep. 6, 33892. https://doi.org/ 10.1038/srep33892.   
4. Kowalczyk, M.S., Tirosh, I., Heckl, D., Rao, T.N., Dixit, A., Haas, B.J., Schneider, R.K., Wagers, A.J., Ebert, B.L., and Regev, A. (2015). Singlecell RNA-seq reveals changes in cell cycle and differentiation programs upon aging of hematopoietic stem cells. Genome Res. 25, 1860–1872. https://doi.org/10.1101/gr.192237.115.   
5. Zheng, S.C., Stein-O’Brien, G., Augustin, J.J., Slosberg, J., Carosso, G.A., Winer, B., Shin, G., Bjornsson, H.T., Goff, L.A., and Hansen, K.D. (2022). Universal prediction of cell-cycle position using transfer learning. Genome Biol. 23, 41. https://doi.org/10.1186/s13059-021-02581-y.   
6. Riba, A., Oravecz, A., Durik, M., Jime´ nez, S., Alunni, V., Cerciat, M., Jung, M., Keime, C., Keyes, W.M., and Molina, N. (2022). Cell cycle gene regulation dynamics revealed by RNA velocity and deep-learning. Nat. Commun. 13, 2865. https://doi.org/10.1038/s41467-022-30545-8.   
7. Liu, Z., Lou, H., Xie, K., Wang, H., Chen, N., Aparicio, O.M., Zhang, M.Q., Jiang, R., and Chen, T. (2017). Reconstructing cell cycle pseudo time-series via single-cell transcriptome data. Nat. Commun. 8, 22. https://doi. org/10.1038/s41467-017-00039-z.   
8. Moussa, M., and Mandoiu, � I.I. (2021). Computational Cell Cycle Analysis of Single Cell RNA-seq Data. In Computational Advances in Bio and Medical Sciences (Springer International Publishing), pp. 71–87. https://doi.org/ 10.1007/978-3-030-79290-9_7.   
9. Liang, S., Wang, F., Han, J., and Chen, K. (2020). Latent periodic process inference from single-cell RNA-seq data. Nat. Commun. 11, 1441. https:// doi.org/10.1038/s41467-020-15295-9.   
10. Karin, J., Bornfeld, Y., and Nitzan, M. (2023). scPrisma infers, filters and enhances topological signals in single-cell data using spectral template matching. Nat. Biotechnol. 41, 1645–1654. https://doi.org/10.1038/s415 87-023-01663-5.   
11. Piran, Z., and Nitzan, M. (2024). SiFT: uncovering hidden biological processes by probabilistic filtering of single-cell data. Nat. Commun. 15, 760. https://doi.org/10.1038/s41467-024-44757-7.   
12. Kingma, D.P., and Welling, M. (2014). Auto-encoding variational Bayes. In International Conference on Learning Representations. https://arxiv.org/ abs/1312.6114.   
13. Rezende, D.J., Mohamed, S., and Wierstra, D. (2014). Stochastic backpropagation and approximate inference in deep generative models. In In: Xing E.P., Jebara T., editors. Proceedings of the 31st International Conference on Machine Learning. PMLR, pp. 1278–1286.   
14. Kingma, D.P., Rezende, D.J., Mohamed, S., and Welling, M. (2014). Semisupervised learning with deep generative model. In In: Ghahramani Z., Welling M., Cortes C., Lawrence N., Weinberger K.Q., editors. Advances in Neural Information Processing Systems (Curran Associates, Inc.), pp. 3581–3589.   
15. Ding, J., Condon, A., and Shah, S.P. (2018). Interpretable dimensionality reduction of single cell transcriptome data with deep generative models. Nat. Commun. 9, 2002. https://doi.org/10.1038/s41467-018-04368-5.   
16. Lopez, R., Regier, J., Cole, M.B., Jordan, M.I., and Yosef, N. (2018). Deep generative modeling for single-cell transcriptomics. Nat. Methods 15, 1053–1058. https://doi.org/10.1038/s41592-018-0229-2.

17. Wang, D., and Gu, J. (2018). VASC: dimension reduction and visualization of single-cell RNA-seq data by deep variational autoencoder. Genom. Proteom. Bioinform. 16, 320–331. https://doi.org/10.1016/j.gpb.2018.08.003.   
18. Lotfollahi, M., Wolf, F.A., and Theis, F.J. (2019). scGen predicts single-cell perturbation responses. Nat. Methods 16, 715–721. https://doi.org/10. 1016/j.gpb.2018.08.003.   
19. Grønbech, C.H., Vording, M.F., Timshel, P.N., Sønderby, C.K., Pers, T.H., and Winther, O. (2020). scVAE: variational auto-encoders for single-cell gene expression data. Bioinformatics 36, 4415–4422. https://doi.org/10. 1093/bioinformatics/btaa293.   
20. Wang, Z., Yeo, G.H., Sherwood, R., and Gifford, D. (2019). Disentangled representations of cellular identity. In Research in Computational Molecular Biology, L.J. Cowen, ed. (Springer International Publishing), pp. 256–271. https://doi.org/10.1007/978-3-030-17083-7_16.   
21. Davidson, T.R., Falorsi, L., De Cao, N., Kipf, T., and Tomczak, J.M. (2018). Hyperspherical variational auto-encoders. In Proceedings of the 34th Conference on Uncertainty in Artificial Intelligence, A. Globerson and R. Silva, eds. (AUAI Press Corvallis). https://auai.org/uai2018/proceedings/ papers/309.pdf.   
22. Nagano, Y., Yamaguchi, S., Fujita, Y., and Koyama, M. (2019). A wrapped normal distribution on hyperbolic space for gradient-based learning. In Proceedings of the 36th International Conference on Machine Learning. PMLR, K. Chaudhuri and R. Salakhutdinov, eds., pp. 4693– 4702. https://proceedings.mlr.press/v97/nagano19a/nagano19a.pdf.   
23. Ding, J., and Regev, A. (2021). Deep generative model embedding of single-cell RNA-Seq profiles on hyperspheres and hyperbolic spaces. Nat. Commun. 12, 2554. https://doi.org/10.1038/s41467-021-22851-4.   
24. Klimovskaia, A., Lopez-Paz, D., Bottou, L., and Nickel, M. (2020). Poincare´ maps for analyzing complex hierarchies in single-cell data. Nat. Commun. 11, 2966. https://doi.org/10.1038/s41467-020-16822-4.   
25. Whitfield, M.L., Sherlock, G., Saldanha, A.J., Murray, J.I., Ball, C.A., Alexander, K.E., Matese, J.C., Perou, C.M., Hurt, M.M., Brown, P.O., and Botstein, D. (2002). Identification of genes periodically expressed in the human cell cycle and their expression in tumors. Mol. Biol. Cell 13, 1977– 2000. https://doi.org/10.1091/mbc.02-02-0030.   
26. Fernandez, M.A., Rueda, C., and Peddada, S.D. (2012). Identification of a core set of signature cell cycle genes whose relative order of time to peak expression is conserved across species. Nucleic Acids Res. 40, 2823– 2832. https://doi.org/10.1093/nar/gkr1077.   
27. Hodis, E., Torlai Triglia, E., Kwon, J.Y.H., Biancalani, T., Zakka, L.R., Parkar, S., Hu¨ tter, J.-C., Buffoni, L., Delorey, T.M., Phillips, D., et al. (2022). Stepwise-edited, human melanoma models reveal mutations’ effect on tumor and microenvironment. Science 376, eabi8175. https://doi.org/10. 1126/science.abi8175.   
28. Cho, S., Lee, J., Park, J., and Kim, D. (2022). A rotated hyperbolic wrapped normal distribution for hierarchical representation learning. In Advances in Neural Information Processing Systems. Curran Associates, Inc., A.H. Oh, A. Agarwal, D. Belgrave, and K. Cho, eds., pp. 17831–17843. https:// proceedings.neurips.cc/paper_files/paper/2022/file/71ad539a57b1fd49b 19e5c80070cb8b9-Paper-Conference.pdf.   
29. Schwabe, D., Formichetti, S., Junker, J.P., Falcke, M., and Rajewsky, N. (2020). The transcriptome dynamics of single cells during the cell cycle. Mol. Syst. Biol. 16, e9946. https://doi.org/10.15252/msb.20209946.   
30. Hao, Y., Stuart, T., Kowalski, M.H., Choudhary, S., Hoffman, P., Hartman, A., Srivastava, A., Molla, G., Madad, S., Fernandez-Granda, C., and Satija, R. (2024). Dictionary learning for integrative, multimodal and scalable single-cell analysis. Nat. Biotechnol. 42, 293–304. https://doi.org/10.1038/ s41587-023-01767-y.   
31. Hao, Y., Hao, S., Andersen-Nissen, E., Mauck, W.M., 3rd, Zheng, S., Butler, A., Lee, M.J., Wilk, A.J., Darby, C., Zager, M., et al. (2021). Integrated analysis of multimodal single-cell data. Cell 184, 3573–3587.e29. https:// doi.org/10.1016/j.cell.2021.04.048.

32. Stuart, T., Butler, A., Hoffman, P., Hafemeister, C., Papalexi, E., Mauck, W.M., 3rd, Hao, Y., Stoeckius, M., Smibert, P., and Satija, R. (2019). Comprehensive integration of single-cell data. Cell 177, 1888–1902.e21. https://doi.org/10.1016/j.cell.2019.05.031.   
33. Butler, A., Hoffman, P., Smibert, P., Papalexi, E., and Satija, R. (2018). Integrating single-cell transcriptomic data across different conditions, technologies, and species. Nat. Biotechnol. 36, 411–420. https://doi.org/10. 1038/nbt.4096.   
34. Satija, R., Farrell, J.A., Gennert, D., Schier, A.F., and Regev, A. (2015). Spatial reconstruction of single-cell gene expression data. Nat. Biotechnol. 33, 495–502. https://doi.org/10.1038/nbt.3192.   
35. Wolf, F.A., Angerer, P., and Theis, F.J. (2018). SCANPY: large-scale singlecell gene expression data analysis. Genome Biol. 19, 15. https://doi.org/ 10.1186/s13059-017-1382-0.   
36. Luecken, M.D., Bu¨ ttner, M., Chaichoompu, K., Danese, A., Interlandi, M., Mu¨ ller, M.F., Strobl, D.C., Zappia, L., Dugas, M., Colome´ -Tatche´ , M., and Theis, F.J. (2022). Benchmarking atlas-level data integration in single-cell genomics. Nat. Methods 19, 41–50. https://doi.org/10.1038/s41592-021- 01336-8.   
37. Domı´nguez Conde, C., Xu, C., Jarvis, L.B., Rainbow, D.B., Wells, S.B., Gomes, T., Howlett, S.K., Suchanek, O., Polanski, K., King, H.W., et al. (2022). Cross-tissue immune cell analysis reveals tissue-specific features in humans. Science 376, eabl5197. https://doi.org/10.1126/science.abl 5197.   
38. Benhar, I., Ding, J., Yan, W., Whitney, I.E., Jacobi, A., Sud, M., Burgin, G., Shekhar, K., Tran, N.M., Wang, C., et al. (2023). Temporal single-cell atlas of non-neuronal retinal cells reveals dynamic, coordinated multicellular responses to central nervous system injury. Nat. Immunol. 24, 700–713. https://doi.org/10.1038/s41590-023-01437-w.   
39. Bastidas-Ponce, A., Tritschler, S., Dony, L., Scheibner, K., Tarquis-Medina, M., Salinno, C., Schirge, S., Burtscher, I., Bo¨ ttcher, A., Theis, F.J., et al. (2019). Comprehensive single cell mRNA profiling reveals a detailed roadmap for pancreatic endocrinogenesis. Development 146, dev173849. https://doi.org/10.1242/dev.173849.   
40. Bergen, V., Lange, M., Peidli, S., Wolf, F.A., and Theis, F.J. (2020). Generalizing RNA velocity to transient cell states through dynamical modeling. Nat. Biotechnol. 38, 1408–1414. https://doi.org/10.1038/s41587-020- 0591-3.   
41. Baron, M., Veres, A., Wolock, S.L., Faust, A.L., Gaujoux, R., Vetere, A., Ryu, J.H., Wagner, B.K., Shen-Orr, S.S., Klein, A.M., et al. (2016). A single-cell transcriptomic map of the human and mouse pancreas reveals inter- and intra-cell population structure. Cell Syst. 3, 346–360.e4. https:// doi.org/10.1016/j.cels.2016.08.011.   
42. Lange, M., Bergen, V., Klein, M., Setty, M., Reuter, B., Bakhti, M., Lickert, H., Ansari, M., Schniering, J., Schiller, H.B., et al. (2022). CellRank for directed single-cell fate mapping. Nat. Methods 19, 159–170. https:// doi.org/10.1038/s41592-021-01346-6.   
43. Droin, C., Kholtei, J.E., Bahar Halpern, K., Hurni, C., Rozenberg, M., Muvkadi, S., Itzkovitz, S., and Naef, F. (2021). Space-time logic of liver gene expression at sub-lobular scale. Nat. Metab. 3, 43–58. https://doi.org/ 10.1038/s42255-020-00323-1.   
44. Ben-Moshe, S., and Itzkovitz, S. (2019). Spatial heterogeneity in the mammalian liver. Nat. Rev. Gastroenterol. Hepatol. 16, 395–410. https:// doi.org/10.1038/s41575-019-0134-x.   
45. Okada, J., Landgraf, A., Xiaoli, A.M., Liu, L., Horton, M., Schuster, V.L., Yang, F., Sidoli, S., Qiu, Y., Kurland, I.J., et al. (2025). Spatial hepatocyte plasticity of gluconeogenesis during the metabolic transitions between fed, fasted and starvation states. Nat. Metab. 7, 1073–1091. https://doi. org/10.1038/s42255-025-01269-y.   
46. Patsouris, D., Reddy, J.K., Mu¨ ller, M., and Kersten, S. (2006). Peroxisome proliferator-activated receptorα mediates the effects of high-fat diet on hepatic gene expression. Endocrinology 147, 1508–1516. https://doi.org/10. 1210/en.2005-1132.

47. Ding, J., Garber, J.J., Uchida, A., Lefkovith, A., Carter, G.T., Vimalathas, P., Canha, L., Dougan, M., Staller, K., Yarze, J., et al. (2024). An esophagus cell atlas reveals dynamic rewiring during active eosinophilic esophagitis and remission. Nat. Commun. 15, 3344. https://doi.org/10.1038/s41467- 024-47647-0.   
48. van den Brink, S.C., Sage, F., Ve´ rtesy, A´ ., Spanjaard, B., Peterson-Maduro, J., Baron, C.S., Robin, C., and van Oudenaarden, A. (2017). Single-cell sequencing reveals dissociation-induced gene expression in tissue subpopulations. Nat. Methods 14, 935–936. https://doi.org/10.1038/ nmeth.4437.   
49. Tirosh, I., Izar, B., Prakadan, S.M., Wadsworth, M.H., 2nd, Treacy, D., Trombetta, J.J., Rotem, A., Rodman, C., Lian, C., Murphy, G., et al. (2016). Dissecting the multicellular ecosystem of metastatic melanoma by single-cell RNA-seq. Science 352, 189–196. https://doi.org/10.1126/ science.aad0501.   
50. Korsunsky, I., Millard, N., Fan, J., Slowikowski, K., Zhang, F., Wei, K., Baglaenko, Y., Brenner, M., Loh, P.R., and Raychaudhuri, S. (2019). Fast, sensitive and accurate integration of single-cell data with Harmony. Nat. Methods 16, 1289–1296. https://doi.org/10.1038/s41592-019- 0619-0.   
51. Oki, T., Eto, K., Izawa, K., Yamanishi, Y., Inagaki, N., Frampton, J., Kitamura, T., and Kitaura, J. (2009). Evidence that integrin αIIbβ3-dependent interaction of mast cells with fibrinogen exacerbates chronic inflammation. J. Biol. Chem. 284, 31463–31472. https://doi.org/10.1074/jbc.M109.03 0213.   
52. Kang, H.M., Subramaniam, M., Targ, S., Nguyen, M., Maliskova, L., Mc-Carthy, E., Wan, E., Wong, S., Byrnes, L., Lanata, C.M., et al. (2018). Multiplexed droplet single-cell RNA-sequencing using natural genetic variation. Nat. Biotechnol. 36, 89–94. https://doi.org/10.1038/nbt.4042.   
53. Hu, C., Li, T., Xu, Y., Zhang, X., Li, F., Bai, J., Chen, J., Jiang, W., Yang, K., Ou, Q., et al. (2023). CellMarker 2.0: an updated database of manually curated cell markers in human/mouse and web tools based on scRNAseq data. Nucleic Acids Res. 51, D870–D876. https://doi.org/10.1093/ nar/gkac947.   
54. Hu, X., Li, J., Fu, M., Zhao, X., and Wang, W. (2021). The JAK/STAT signaling pathway: from bench to clinic. Signal Transduct. Target. Ther. 6, 402. https://doi.org/10.1038/s41392-021-00791-1.   
55. Va´ zquez-Garcı´a, I., Uhlitz, F., Ceglia, N., Lim, J.L.P., Wu, M., Mohibullah, N., Niyazov, J., Ruiz, A.E.B., Boehm, K.M., Bojilova, V., et al. (2022). Ovarian cancer mutational processes drive site-specific immune evasion. Nature 612, 778–786. https://doi.org/10.1038/s41586-022-05496-1.   
56. Cao, Z.-J., and Gao, G. (2022). Multi-omics single-cell data integration and regulatory inference with graph-linked embedding. Nat. Biotechnol. 40, 1458–1466. https://doi.org/10.1038/s41587-022-01284-4.   
57. Yang, X., Mann, K.K., Wu, H., and Ding, J. (2024). scCross: a deep generative model for unifying single-cell multi-omics with seamless integration, cross-modal generation, and in silico exploration. Genome Biol. 25, 198. https://doi.org/10.1186/s13059-024-03338-z.   
58. Skopek, O., Ganea, O.-E., and Be´ cigneul, G. (2020). Mixed-curvature variational autoencoders. In International Conference on Learning Representations. https://openreview.net/pdf?id=S1g6xeSKDS.   
59. Gavish, A., Tyler, M., Greenwald, A.C., Hoefflin, R., Simkin, D., Tschernichovsky, R., Galili Darnell, N., Somech, E., Barbolin, C., Antman, T., et al. (2023). Hallmarks of transcriptional intratumour heterogeneity across a thousand tumours. Nature 618, 598–606. https://doi.org/10.1038/s415 86-023-06130-4.   
60. Vieth, B., Ziegenhain, C., Parekh, S., Enard, W., and Hellmann, I. (2017). powsimR: power analysis for bulk and single cell RNA-seq experiments. Bioinformatics 33, 3486–3488. https://doi.org/10.1093/bioinformatics/ btx435.   
61. Svensson, V. (2020). Droplet scRNA-seq is not zero-inflated. Nat. Biotechnol. 38, 147–150. https://doi.org/10.1038/s41587-019-0379-5.

62. Hafemeister, C., and Satija, R. (2019). Normalization and variance stabilization of single-cell RNA-seq data using regularized negative binomial regression. Genome Biol. 20, 296. https://doi.org/10.1186/s13059-019- 1874-1.   
63. Hendrycks, D., and Gimpel, K. (2016). Bridging nonlinearities and stochastic regularizers with Gaussian Error Linear Units. Preprint at arXiv. https:// doi.org/10.48550/arXiv.1606.08415.   
64. Glorot, X., and Bengio, Y. (2010). Understanding the difficulty of training deep feedforward neural networks. In Proceedings of the 13th International Conference on Artificial Intelligence and Statistics (PMLR), pp. 249–256. http://proceedings.mlr.press/v9/glorot10a/glorot10a.pdf.

65. Loshchilov, I., and Hutter, F. (2019). Decoupled weight decay regularization. In International Conference on Learning Representations. https:// openreview.net/pdf/5963886abef941684ffc0cf670297e47fb1e5155.pdf.   
66. Baldarelli, R.M., Smith, C.L., Ringwald, M., Richardson, J.E., and Bult, C.J.; Mouse Genome Informatics Group (2024). Mouse Genome Informatics: an integrated knowledgebase system for the laboratory mouse. Genetics 227, iyae031. https://doi.org/10.1093/genetics/iyae031.   
67. Macosko, E.Z., Basu, A., Satija, R., Nemesh, J., Shekhar, K., Goldman, M., Tirosh, I., Bialas, A.R., Kamitaki, N., Martersteck, E.M., et al. (2015). Highly parallel genome-wide expression profiling of individual cells using nanoliter droplets. Cell 161, 1202–1214. https://doi.org/10.1016/j.cell. 2015.05.002.

# STAR★METHODS

# KEY RESOURCES TABLE

<table><tr><td>REAGENT or RESOURCE</td><td>SOURCE</td><td>IDENTIFIER</td></tr><tr><td colspan="3">Deposited data</td></tr><tr><td>HeLa</td><td>Schwabe, D. et al.29</td><td>GEO: GSE142277</td></tr><tr><td>Mouse Embryonic Stem Cells</td><td>Riba, A. et al.6</td><td>GEO: GSE167609</td></tr><tr><td>Immune Cells</td><td>Conde, C. et al.37</td><td>https://www.tissueimmunecellatlas.org/</td></tr><tr><td>Mouse Retina Cells</td><td>Benhar, I. et al.38</td><td>GEO: GSE199317</td></tr><tr><td>Mouse Pancreas Cells</td><td>Bastidas-Ponce, A. et al.39</td><td>GEO: GSE132188</td></tr><tr><td>Mouse Liver Cells</td><td>Droin, C. et al.43</td><td>GEO: GSE145197</td></tr><tr><td>Mouse hepatocytes after feeding</td><td>Okada, J. et al.45</td><td>GEO: GSE263418</td></tr><tr><td>Mast Cells</td><td>Ding, J. et al.47</td><td>https://singlecell.broadinstitute.org/single_cell/study/SCP1242/</td></tr><tr><td>Peripheral Blood Mononuclear Cells</td><td>Kang, H. et al.52</td><td>GEO: GSE96853</td></tr><tr><td>Ovarian Cancer Cells</td><td>Vázquez-Garcia, I. et al.55</td><td>syn25569736</td></tr><tr><td colspan="3">Software and algorithms</td></tr><tr><td>CellUntangler</td><td>This paper</td><td>https://github.com/Ding-Group/CellUntangler</td></tr><tr><td>Scanpy</td><td>Wolf, F. et al.35</td><td>https://github.com/scverse/scanpy</td></tr><tr><td>Tricycle</td><td>Zheng, S. et al.5</td><td>https://github.com/hansenlab/tricycle</td></tr><tr><td>scPrisma</td><td>Karin, J. et al.10</td><td>https://github.com/nitzanlab/scPrisma/</td></tr><tr><td>Revelio</td><td>Schwabe, D. et al.29</td><td>https://github.com/danielschw188/Revelio</td></tr><tr><td>Seurat</td><td>Hao, Y. et al.30</td><td>https://satijalab.org/seurat/</td></tr><tr><td>SiFT</td><td>Piran, Z. et al.11</td><td>https://github.com/nitzanlab/sift-sc</td></tr><tr><td>Scib</td><td>Luecken, M. et al.36</td><td>https://github.com/theislab/scib</td></tr></table>

# METHOD DETAILS

# The CellUntangler model

CellUntangler isolates and reveals biological processes that might obscure one another. It takes as input a gene expression count matrix and a set of marker genes for a known signal. It separates the known signal from other signals present in the dataset, by embedding each cell into a latent space consisting of several subspaces, with each subspace having the appropriate geometry to capture the signal of interest.

A scRNA-seq dataset $D = \{ ( \mathbf { x _ { i } } , \mathbf { y _ { i } } ) \} _ { i = 1 } ^ { N }$ , where $N$ is the number of cells, $\mathbf { x } _ { i } \in \mathbb { R } ^ { G }$ is a Unique Molecular Identifier (UMI) count vector, $G$ is the number of genes, and ${ \bf y } _ { j }$ is a categorical vector of the batch or batches associated with $\mathbf { x } _ { j }$ , is provided as input to CellUntangler. $\pmb { \times } _ { j }$ is log-transformed prior to input into the model. Single-cell data intrinsically has low-dimensionality,23 so we assume that the distribution of $\pmb { \times } _ { j }$ is governed by a lower-dimensional vector $\mathbf { z } _ { j }$ . Accordingly, the joint distribution can be factorized as follows

$$
p \left(\mathbf {x} _ {i}, \mathbf {y} _ {j}, \mathbf {z} _ {i} \mid \boldsymbol {\theta} _ {i}\right) = p \left(\mathbf {y} _ {i} \mid \boldsymbol {\theta} _ {i}\right) \cdot p \left(\mathbf {z} _ {i} \mid \boldsymbol {\theta} _ {i}\right) \cdot p \left(\mathbf {x} _ {i} \mid \mathbf {y} _ {j}, \mathbf {z} _ {i}, \boldsymbol {\theta} _ {i}\right).
$$

Here, $p ( \mathbf { y } _ { i } | \mathbf { \theta } _ { i } )$ is the categorical distribution, and $p ( \mathbf { z } _ { i } | \mathbf { \theta } _ { i } )$ is the prior distribution for $\mathbf { z } _ { j }$ i. The parameter set $\mathbf { \theta } _ { j }$ represents the parameters of each distribution. Since the distributions are different, $\mathbf { \theta } _ { j }$ will differ for each distribution. For example, if $p ( \mathbf { z } _ { i } | \mathbf { \theta } _ { i } )$ follows a multivariate normal distribution, $\mathbf { \theta } _ { j }$ would be $\mu _ { j }$ and $\Sigma _ { j }$ . To capture the complex nonlinear relationship between $\mathbf { z } _ { j }$ and $\mathbf { x } _ { j } .$ , CellUntangler uses neural networks to parametrize the distribution $p ( \mathbf { x } _ { i } | \mathbf { y } _ { i } , \mathbf { z } _ { i } , \mathbf { \boldsymbol { \theta } } _ { i } )$ . The use of a neural network for $p ( \mathbf { x } _ { i } | \mathbf { y } _ { i } , \mathbf { z } _ { i } , \mathbf { \boldsymbol { \theta } } _ { i } )$ ) makes the computation of the posterior $p ( \mathbf { z } _ { i } | \mathbf { x } _ { i } , \mathbf { \boldsymbol { \theta } } _ { i } )$ intractable, so variational inference is used with the variational distribution $q ( \mathbf { z } _ { i } | \mathbf { x } _ { i } , \Phi _ { i } )$ , an approximation of the true posterior where the variational parameters $\Phi _ { j }$ are output by a neural network.

CellUntangler consists of two neural networks: the inference network (encoder) and the model network (decoder), forming a variational autoencoder (VAE) architecture. In a conventional VAE,12 the latent space is typically a single space with a constant curvature, such as the Euclidean, hyperspherical,21 or hyperbolic latent spaces.22 Different dimensions of the latent space are treated equally, and they jointly learn representations of the input data, without explicitly encoding distinct signals into different dimensions of the latent space. In contrast, CellUntangler allows for a product of spaces, where each subspace can have a distinct curvature, either Euclidean, hyperspherical, or hyperbolic with varying dimensionality for $k$ subspaces, as in the mixed-curvature variational autoencoder (MVAE)58 framework. This design enables CellUntangler to potentially capture and disentangle distinct signals. To help capture biological processes of interest, e.g., cell-cycle, stress, and cell-type information, we decompose the latent vector

$\pmb { z } _ { i } = \left( \pmb { z } _ { i } ^ { 1 } , \pmb { z } _ { i } ^ { 2 } , . . . , \pmb { z } _ { i } ^ { k } \right)$ , the concatenation of vectors $\pmb { z } _ { i } ^ { 1 }$ , $\pmb { z } _ { i } ^ { 2 }$ , and $\pmb { z } _ { i } ^ { k }$ , such that each compartment ⃒ ) $\pmb { z } _ { i } ^ { j }$ presents a biological process, e.g., cell cycle. The posterior can now be written as $p ( \mathbf { z } _ { i } | \mathbf { x } _ { i } , \mathbf { \boldsymbol { \mathbf { \theta } } _ { i } } ) \ = \ p \big ( \mathbf { z } _ { i } ^ { 1 } , \mathbf { z } _ { i } ^ { 2 } . . . , \mathbf { z } _ { i } ^ { k } \big | \mathbf { x } _ { i } , \mathbf { \boldsymbol { \mathbf { \theta } } _ { i } } \big )$ . The choice of geometry for each latent subspace is tailored to the specific signal being modeled. For example, a hyperbolic space might be selected to capture differentiation trajectories, which often exhibit tree-like structures.

To disentangle the confounding signal from other signals in the dataset, known marker genes for that signal are required as input. For many biological processes of interest, this prior knowledge (e.g., stress, interferon response)38,59 is available or can be a set of marker genes that can be defined by differential expression analysis. For instance, cell-cycle marker genes can be obtained from databases, by literature curation (manually or with a large language model), or as genes upregulated in cycling vs. non-cycling cells (data-driven). For simplicity of discussion, $\mathbf { z } _ { j }$ is decomposed into two latent components. However, the $\mathbf { z } _ { j }$ in CellUntangler can be decomposed into multiple components (see the ‘‘the general CellUntangler model’’ subsection).

To use $\pmb { z } _ { i } ^ { 1 }$ to capture the known signal (e.g., cell cycle) and $\pmb { z } _ { i } ^ { 2 }$ to capture the other signals (e.g., cell type) that may be confounded by the known signal, $\pmb { \times } _ { j }$ is decomposed into two UMI count vectors, one for the marker genes, ⃒ ⃒ $\pmb { x } _ { i } ^ { 1 }$ , and one for the non-marker genes, ⃒ $\mathbf { x } _ { i } ^ { 2 }$ . From $\pmb { x } _ { i } ^ { 1 }$ and $\pmb { x } _ { i } ^ { 2 }$ , the encoder outputs the parameters of ⃒ $q \bigl ( \mathbf { z } _ { i } ^ { 1 } \left| \mathbf { x } _ { i } ^ { 1 } , \mathbf { x } _ { i } ^ { 2 } , \Phi _ { i } \right. \bigr )$ and $q \bigl ( \mathbf { z } _ { i } ^ { 2 } \bigl | \mathbf { x } _ { i } ^ { 1 } , \mathbf { x } _ { i } ^ { 2 } , \mathbf { \Phi } _ { \mathbf { \Phi } _ { i } } \bigr )$ . When computing $q \big ( \mathbf { z } _ { i } ^ { 1 } \big | \mathbf { x } _ { i } ^ { 1 } , \mathbf { x } _ { i } ^ { 2 } , \Phi _ { i } \big ) , $ $\pmb { x } _ { i } ^ { 2 }$ is masked (set to zero), while when computing $q \bigl ( \mathbf { z } _ { i } ^ { 2 } \bigl | \mathbf { x } _ { i } ^ { 1 } , \mathbf { x } _ { i } ^ { 2 } , \boldsymbol { \Phi } _ { i } \bigr ) , \dot { \mathbf { x } }$ $\pmb { x } _ { i } ^ { 1 }$ is masked.

The UMI count of gene $j$ in cell i, xij, is assumed to follow a negative-binomial distribution, based on previous work.60–62 When decomposing ${ \pmb z } _ { i } = \left( \pmb { z } _ { i } ^ { 1 } , \pmb { z } _ { i } ^ { 2 } \right)$ and assuming that there are $m$ marker genes associated with the signal encoded in $\pmb { z } _ { i } ^ { 1 }$ ,

$$
p \left(\mathbf {x} _ {i} ^ {1}, \mathbf {x} _ {i} ^ {2} \mid \mathbf {y} _ {i}, \mathbf {z} _ {i} ^ {1}, \mathbf {z} _ {i} ^ {2}, \boldsymbol {\theta} _ {i}\right) = \prod_ {j = 1} ^ {m} N B \left(x _ {i j} ^ {1} \mid \mu_ {\mathbf {y} _ {i}, \mathbf {z} _ {i} ^ {1}}, \sigma_ {\mathbf {y} _ {i}, \mathbf {z} _ {i} ^ {1}}\right) \prod_ {j = m + 1} ^ {G} N B \left(x _ {i j} ^ {2} \mid \mu_ {\mathbf {y} _ {i}, \mathbf {z} _ {i} ^ {1}, \mathbf {z} _ {i} ^ {2}}, \sigma_ {\mathbf {y} _ {i}, \mathbf {z} _ {i} ^ {1}, \mathbf {z} _ {i} ^ {2}}\right).
$$

Only $\pmb { z } _ { i } ^ { 1 }$ is used to reconstruct $\pmb { x } _ { i } ^ { 1 }$ , while both $\pmb { z } _ { i } ^ { 1 }$ and $\pmb { z } _ { i } ^ { 2 }$ are used to reconstruct $\pmb { x } _ { i } ^ { 2 }$ , as $\pmb { z } _ { i } ^ { 1 }$ may be informative of $\pmb { x } _ { i } ^ { 2 }$ .

Independence between the latent representations would allow better separation of biological signals into $\pmb { z } _ { i } ^ { 1 }$ and $\pmb { z } _ { i } ^ { 2 }$ . However, backpropagation may cause information from $\mathbf { x } _ { i } ^ { 2 }$ to be captured in $\pmb { z } _ { i } ^ { 1 }$ , as $\pmb { z } _ { i } ^ { 1 }$ and $\pmb { z } _ { i } ^ { 2 }$ are not conditionally independent given $\mathbf { x } _ { i } ^ { 2 }$ . As the same gene may have activities related to more than one process, this matters particularly when using a larger set of marker genes, since some may be less specific to the desired signal. To obtain more independent representations, when the decoder is trained, $\mathbf { x } _ { i } ^ { 2 }$ is reconstructed in two ways. The first uses $\pmb { z } _ { i } ^ { 1 }$ and $\pmb { z } _ { i } ^ { 2 }$ to reconstruct $\mathbf { x } _ { i } ^ { 2 }$ (Figure S1A). The second stops the gradient for $\pmb { z } _ { i } ^ { 1 }$ so that it is fixed before reconstructing $\mathbf { x } _ { i } ^ { 2 }$ (Figure S1B). The number of epochs for training with stop gradient for $\pmb { z } _ { i } ^ { 1 }$ in reconstructing $\mathbf { x } _ { i } ^ { 2 }$ is a hyperparameter in the model (see the ‘‘model structure’’ subsection).

To find the parameters for the inference neural network and model network that maximize the objective function, the evidence lower bounds (ELBO) is used,

$$
\mathcal {L} \left(\boldsymbol {\theta} _ {i}, \boldsymbol {\phi} _ {i}\right) = - \mathbb {K} \mathbb {L} \left(q \left(\boldsymbol {z} _ {i} \mid \boldsymbol {x} _ {i}, \boldsymbol {\phi} _ {i}\right) \| p \left(\boldsymbol {z} _ {i} \mid \boldsymbol {\theta} _ {i}\right)\right) + \mathbb {E} _ {q \left(\boldsymbol {z} _ {i} \mid \boldsymbol {x} _ {i}, \boldsymbol {\phi} _ {i}\right)} \left[ \log p \left(\boldsymbol {x} _ {i} \mid \boldsymbol {y} _ {i}, \boldsymbol {\mathbf {z}} _ {i}, \boldsymbol {\theta} _ {i}\right) \right].
$$

The ELBO requires sampling from the variational distribution and evaluating the density of samples from distributions of the Euclidean, hyperspherical, and hyperbolic spaces. The Euclidean space is defined as $\mathbb { E } ^ { d } = \mathbb { R } ^ { d }$ for $K = 0$ where $d$ is the dimension and $\kappa$ is the curvature. The hyperspherical space has constant positive curvature and is defined as

$$
\mathbb {S} _ {K} ^ {d} = \left\{\mathbf {x} \in \mathbb {R} ^ {d + 1}: \langle \mathbf {x}, \mathbf {x} \rangle_ {2} = \frac {1}{K} \right\}
$$

for $K > 0$ , where $\begin{array} { r } { \langle { \bf x } , { \bf y } \rangle _ { 2 } = \sum _ { i = 0 } ^ { d } x _ { i } y _ { i } } \end{array}$ is the standard inner product. The hyperbolic space has constant negative curvature and is defined as

$$
\mathbb {H} _ {K} ^ {d} = \left\{\mathbf {x} \in \mathbb {R} ^ {d + 1}: \langle \mathbf {x}, \mathbf {x} \rangle_ {\mathcal {L}} = \frac {1}{K} \right\}
$$

for $K < 0$ where $\begin{array} { r } { \langle { \bf x } , { \bf y } \rangle _ { \mathcal { L } } = - x _ { 0 } y _ { 0 } + \sum _ { i = 1 } ^ { d } x _ { i } y _ { i } } \end{array}$ is the Lorentz inner product, and the first elements $x _ { 0 } > 0$ and $y _ { 0 } > 0$

For each of the three constant curvature spaces, a tangent vector space is defined at every point of the space, so we use wrapping to obtain the wrapped normal distribution22 for the prior distribution $p ( \mathbf { z } _ { i } | \mathbf { \theta } _ { j } )$ and the variational distribution $q ( \mathbf { z } _ { i } | \mathbf { x } _ { i } , \Phi _ { i } )$ ). To sample from the wrapped normal distribution with mean $\mu$ and covariance matrix $\pmb { \Sigma }$ , denoted by $\mathcal { W N } ( { \boldsymbol { \mu } } , { \boldsymbol { \Sigma } } )$ , the origin $\mu _ { 0 }$ for each space is defined

as: For the Euclidean space, ${ \pmb { \mu } } _ { 0 } = \pmb { 0 } \in \mathbb { R } ^ { d }$ . For the hyperspherical and hyperbolic space, $\begin{array} { r l r } { \pmb { \mu _ { 0 } } } & { { } = } & { \left( \frac { 1 } { \sqrt { | K | } } , 0 , . . . , 0 \right) \in \ \mathbb { R } ^ { d + 1 } } \end{array}$ . Next, v~ ∼

$\mathcal { N } ( \boldsymbol { \mathsf { 0 } } , \boldsymbol { \Sigma } )$ where $\tilde { \textbf { \textsf { v } } } \in \mathbb { R } ^ { d }$ is sampled, and, for the hyperspherical and hyperbolic space, concatenated so that the first element is $0 , \pmb { \ v } =$ [0 $\tilde { \pmb { v } } ] \in \mathbb { R } ^ { d + 1 }$ . From the definition of the origin for each space, $\langle { \pmb \mu } _ { 0 } , { \pmb v } \rangle _ { 2 } = 0$ and $\langle { \pmb { \mu } } _ { 0 } , { \pmb { \nu } } \rangle _ { \mathcal { L } } = 0$ , therefore $\pmb { \mathsf { v } } \in \mathcal { T } _ { \pmb { \mu _ { 0 } } } \mathcal { M } _ { K }$ where $\tau _ { \mathfrak {upmu } _ { 0 } } \mathcal { M } _ { K }$ is the tangent space at $\mu _ { 0 }$ of the manifold with curvature $\kappa$ . Parallel transport is used to transport $\pmb { v }$ to the tangent space at μ: ${ \textbf { u } } =$ $\mathsf { P T } _ { \mathsf { \pmb { \mu } } _ { 0 } \to \mathsf { \pmb { \mu } } } ( \pmb { \nu } ) \in \tau _ { \mu } \mathcal { M } _ { K }$ . Finally, the exponential map is used to map u from the tangent space to the manifold: $\mathbf { z } ~ = ~ \mathsf { e x p } _ { \mu } ^ { K } ( \mathbf { u } ) \in \mathcal { M } _ { K }$ .

To calculate the probability density of the samples, the reverse procedure is used. Given a sample z, the logarithmic map is used to map the vector from the manifold to the tangent space at $\mu \colon \mathbf { u } = \mathsf { l o g } _ { \mu } ^ { K } ( \mathbf { z } ) \in \mathcal { T } _ { \mu } \mathcal { M } _ { K }$ . Parallel transport is used to transport u from the

tangent space at ( ) $\mu$ to the tangent space at $\mu _ { 0 } \colon \nu = \mathsf { P T } _ { \mu  \mu _ { 0 } } ^ { K } ( \mu ) \in \mathcal { T } _ { \mu _ { 0 } } \mathcal { M } _ { K } .$ . The density is computed as log $\mathcal { W N } ( \mathbf { z } | \mathbf { \boldsymbol { \mu } } , \Sigma ) ~ = ~ \mathsf { l o g } ~ \mathcal { N } ( \mathbf { \boldsymbol { v } } ; \mathbf { \boldsymbol { \mu } } _ { 0 }$ $\begin{array} { r } { \Sigma ) \mathrm { ~ - ~ } \mathsf { l o g d e t } { \biggl ( \frac { \delta f } { \delta \mathbf { v } } \biggr ) } } \end{array}$ , where $\boldsymbol { \mathsf { \Sigma } } \boldsymbol { f } \ : = \ : \mathsf { e x p } _ { \mu } ^ { K _ { \mathrm { e } } } \mathsf { o P T } _ { \mu _ { 0 }  \mu } ^ { K }$ . The KL divergence can be estimated using Monte Carlo integration.

# The rotated hyperbolic wrapped normal distribution

When using the hyperbolic space to capture the cell-cycle signal, the rotated hyperbolic wrapped normal distribution (RoWN) is used as the variational distribution for the latent cell-cycle signal of each cell. To sample from $\mathcal { W N } ( { \boldsymbol { \mu } } , { \boldsymbol { \Sigma } } )$ , sampling must first be done from $\mathcal { N } ( \pmb { 0 } , \pmb { \Sigma } )$ , typically with a diagonal covariance matrix $\pmb { \Sigma } = \mathsf { d i a g } ( \pmb { \sigma } )$ . As the covariance matrix is diagonal, the covariance structure will have principal axes parallel to the standard bases. The principal axes will also go through the origin since sampling is from a normal distribution with a mean of 0. As a result, the principal axes can be viewed as straight lines that pass through the origin, $I _ { \mathsf { s } } ( t ) = t \mathsf { s } \in$ $\mathbb { R } ^ { d }$ , where s $\in \mathbb { R } ^ { d }$ is a directional vector. Straight lines that pass through the origin become geodesics in the hyperbolic space (using the exponential map) and remain geodesics when projected to a Poincare´ ball.28 Thus, the principal axes for the diagonal covariance matrix, for the normal distribution with a mean of 0, in the Euclidean space become geodesics in the hyperbolic space. The vector s will become a tangent vector of the geodesic resulting from projecting the principal axis to the Poincare´ ball on the projected poin $\mu$ . As s is parallel to the standard bases and a tangent vector of the projected principal axes, the projected principal axes in the hyperbolic space are also locally parallel to the standard bases. The principal axes determine the covariance structure, so local variation can only be modeled parallel to the standard bases, instead of pointing in the radial direction. This is problematic because cycling cells should form a circle of approximately equal distance to the origin in Poincare´ disk, such that their angular distance reflects their cell-cycle phase, and two cells of the same cell-cycle phase should have approximately similar angles. Variations in the radial direction of the Poincare´ disk should model cell-cycle-independent factors, such as noise. In contrast, the hyperbolic space with the RoWN rotates the principal axes of the covariance matrix so that local variation can be modeled in the radial direction.

Given $\mu \in \mathbb { H } ^ { d } \mathsf { s o } \mu \in \mathbb { R } ^ { d + 1 }$ , two vectors are obtained: $\pm \mathbf { \delta } \mathbf { x } = \mathbf { \delta } [ \pm 1 , . . . , 0 ] \in \mathbb { R } ^ { d }$ , where $\pm$ is determined by the sign of the first element of $\mu$ and $\begin{array} { r l } { \pmb { y } = } & { { } \frac { \left[ \mu _ { 2 } , \mu _ { 3 } , \hdots , \mu _ { d + 1 } \right] } { \left\| \left[ \mu _ { 2 } , \mu _ { 3 } , \hdots , \mu _ { d + 1 } \right] \right\| } \in \mathbb { R } ^ { d } } \end{array}$ , where $\mu _ { j }$ is the ith element of $\mu$ . Given the two row vectors, x and y, the rotation matrix is computed as:

$$
\mathbf {R} = \mathbf {I} + \left(\mathbf {y} ^ {\mathrm {T}} \mathbf {x} - \mathbf {x} ^ {\mathrm {T}} \mathbf {y}\right) + \frac {\left(\mathbf {y} ^ {\mathrm {T}} \mathbf {x} - \mathbf {x} ^ {\mathrm {T}} \mathbf {y}\right) ^ {2}}{\left(1 + \langle \mathbf {x} , \mathbf {y} \rangle_ {2}\right)}.
$$

$\langle \mathbf { x } , \mathbf { y } \rangle _ { 2 }$ is the standard inner product. Next, Σ is rotated to obtain $\widehat { \pmb { \Sigma } } = { \pmb { \mathsf { R } } } { \pmb { \Sigma } } { \pmb { \mathsf { R } } } ^ { \mathsf { T } }$ . The same steps as before are followed but with sampling from $\mathcal { W } \mathcal { N } ( \mathfrak { p } , \widehat { \Sigma } )$ instead of $\mathcal { W } \mathcal { N } ( \boldsymbol { \mu } , \pmb { \Sigma } )$ , allowing sampling to remain efficient and probability density evaluation to remain tractable.

# Recentering the origin

The origin is recentered by the Mobius addition, which for two vectors $\mathbf { x } , \mathbf { y } \in \mathbb { H } _ { K } ^ { d }$ with curvature $\kappa$ is defined as:

$$
\mathbf {x} \oplus_ {K} \mathbf {y} = \frac {\left(1 - 2 K \langle \mathbf {x} , \mathbf {y} \rangle_ {2} - K \| \mathbf {y} \| _ {2} ^ {2}\right) \mathbf {x} + \left(1 + K \| \mathbf {x} \| _ {2} ^ {2} \mathbf {y}\right)}{1 - 2 K \langle \mathbf {x} , \mathbf {y} \rangle_ {2} + K ^ {2} \| \mathbf {x} \| _ {2} ^ {2} \| \mathbf {y} \| _ {2} ^ {2}}.
$$

When embedding datasets containing cycling and non-cycling cells, cycling cells are embedded along the edge of Poincare´ disk, while non-cycling cells are placed through the rest of the disk. After locating cycling cells along the edge of the disk, the leftmost cycling cell is estimated to have coordinates $[ x _ { I } , y _ { I } ] ^ { \mathsf { T } }$ , and the rightmost cycling cell to have coordinates $[ x _ { r } , y _ { r } ] ^ { \mathsf { T } }$ . The estimated topmost cycling cell has coordinates $[ x _ { t } , y _ { t } ] ^ { \mathsf { T } }$ , and the bottom-most cycling cell has coordinates $\left[ x _ { b } , y _ { b } \right] ^ { \mathsf { T } }$ . The center of cycling cells can then be estimated as $\begin{array} { r l } { p _ { c } \ = \ } & { { } \Bigg [ X _ { I } + \frac { ( x _ { r } - x _ { I } ) } { 2 } , y _ { b } + \frac { ( y _ { t } - y _ { b } ) } { 2 } \Bigg ] ^ { \intercal } } \end{array}$ xl + ( xl ) ; yb + (yt − yb ) T . We recommend choosing the new origin, $o _ { n } ,$ , as the point diagonally across from $p _ { c }$ near the edge of the Poincare´ disk, so that when a line is drawn from $p _ { c }$ to $o _ { n }$ , approximately half of the cycling cells line above and below the line. The line should be approximately perpendicular to the curve of the cycling cells.

# The general CellUntangler model

We explain the general CellUntangler model. Assuming we divide the latent space into $k$ subspaces, $\begin{array} { r l r } { \mathbf { z } _ { i } } & { = } & { \left( \pmb { \mathrm { z } } _ { i } ^ { 1 } , \pmb { \mathrm { z } } _ { i } ^ { 2 } , . . . , \pmb { \mathrm { z } } _ { i } ^ { k } \right) \in \mathbb { R } ^ { d } . } \end{array}$ . We also decompose $\pmb { \times } _ { j }$ into $k$ components, $\pmb { \ x } _ { i } = \left( \pmb { \ x } _ { i } ^ { 1 } , \pmb { x } _ { i } ^ { 2 } , . . . , \pmb { x } _ { i } ^ { k } \right) \in \mathbb { R } ^ { G }$ , where $G$ is the number of genes. Each component $\pmb { x } _ { i } ^ { j }$ is passed to an encoder to output the parameters for $p \left( \mathbf { z } _ { i } ^ { j } \middle | \mathbf { x } _ { i } ^ { j } , \mathbf { \boldsymbol { \theta } } \right)$ . The decomposition of $\pmb { \times } _ { j }$ will be based on which signal we want $\pmb { z } _ { i } ^ { j }$ to capture. The final component, $\pmb { z } _ { i } ^ { k }$ , is an exception and always captures signals not accounted for by the first k-1 latent components. For example, assuming we have three components and we want both $\pmb { z } _ { i } ^ { 1 }$ and $\pmb { z } _ { i } ^ { 2 }$ to capture the cell-cycle signal then both $\pmb { x } _ { i } ^ { 1 }$ and $\mathbf { x } _ { i } ^ { 2 }$ would be the UMI counts of the cell-cycle marker genes. Non-cell-cycle-specific signals would be captured in $\pmb { z } _ { i } ^ { 3 }$ . Alternatively, if we wanted $\pmb { z } _ { i } ^ { 1 }$ to capture the cell cycle and $\pmb { z } _ { i } ^ { 2 }$ to capture cell type, $\pmb { x } _ { i } ^ { 1 }$ would be the UMI counts for cell-cycle marker genes and $\mathbf { x } _ { i } ^ { 2 }$ would be the UMI counts for cell-type marker genes. Again, $\pmb { z } _ { i } ^ { 3 }$ would capture any remaining signals so $\pmb { x } _ { i } ^ { 3 }$ would be the UMI counts for the remaining genes which are neither cell-cycle marker genes nor cell-type marker genes. When decomposing $\pmb { \times } _ { j }$ i, for any two components, $\pmb { x } _ { i } ^ { j }$

and $\pmb { x } _ { i } ^ { I }$ , the marker genes must be either the same or disjoint. In our example of capturing the cell cycle, cell type, and remaining signals, the cell-cycle marker genes would have to be disjoint from the cell-type marker genes and the remaining genes.

When using the decoder to model $\pmb { x } ^ { j }$ , we leverage the latent components specifically designed to capture the intended signal. For $\mathbf { x } _ { i } ^ { k }$ , however, all latent components are utilized. For example, assuming that both $\pmb { z } _ { i } ^ { 1 }$ and $\pmb { z } _ { i } ^ { 2 }$ are used to capture the cell cycle and $\pmb { z } _ { i } ^ { 3 }$ captures the non-cell-cycle signals, we would model ( ⃒ ) $\pmb { x } _ { i } ^ { 1 }$ as $p ( \mathbf { x } _ { i } ^ { 1 } \mid \mathbf { z } _ { i } ^ { 1 } , \mathbf { z } _ { i } ^ { 2 } , \mathbf { \boldsymbol { \theta } } )$ . As $\pmb { x } _ { i } ^ { 1 }$ would be the same as $\pmb { x } _ { i } ^ { 2 }$ , we do not mode $\pmb { x } _ { i } ^ { 2 }$ . $\pmb { x } _ { i } ^ { 3 }$ would be modeled as $p ( \mathbf { x } _ { i } ^ { 3 } \vert \mathbf { z } _ { i } ^ { 1 } , \mathbf { z } _ { i } ^ { 2 } , \mathbf { z } _ { i } ^ { 3 } , \mathbf { \boldsymbol { \theta } } )$ . In our example of cell cycle, cell type, and remaining signals, we would mode $\pmb { x } _ { i } ^ { 1 }$ , $\mathbf { x } _ { i } ^ { 2 }$ , and $\pmb { x } _ { i } ^ { 3 }$ as $p ( \mathbf { x } _ { i } ^ { 1 } \left| \mathbf { z } _ { i } ^ { 1 } , \mathbf { \boldsymbol { \theta } } \right)$ , p  x 2i ⃒ z 2i ; θ  , and $\dot { p ( \mathbf { x } _ { i } ^ { 3 } \vert \mathbf { z } _ { i } ^ { 1 } , \mathbf { z } _ { i } ^ { 2 } , \mathbf { z } _ { i } ^ { 3 } , \mathbf { \boldsymbol { \theta } ) } }$ .

# Model structure

Due to the sparsity of single-cell data, the softmax activation function is used on the outputs of the decoder to output a vector of positive numbers that sum to one and encourage sparse outputs. The softmax outputs are multiplied by the sum of UMI counts for each cell to obtain the final means of the negative binomial distributions for that cell. The Gaussian Error Linear Unit (GELU)63 is used as the activation function for the hidden layers.

The encoder consists of three layers (128-64-32) and the decoder consists of two layers (64–128). The weights of the layer that outputs the parameters of the cell-cycle component are set with Xavier normal initialization,64 while the remaining weights are set with the default initialization. A curvature of − 2 is used for the cell-cycle component. The dimensionality of the cell-cycle component is set to two to facilitate visualization and to embed the cycling cells in a circular structure. The model is trained for 500 epochs using mini-batches of size 128 with the AdamW65 optimization algorithm, a learning rate of 0.001 and a weight decay of 0.01.

The number of epochs during which the gradient is stopped for $\pmb { z } _ { i } ^ { 1 }$ in the reconstruction of $\mathbf { x } _ { i } ^ { 2 }$ is a hyperparameter. For the mouse pancreas dataset, it was stopped for all 500 epochs due to the presence of a strong differentiation signal, which could be partially captured by the cell-cycle marker genes. For all other datasets, the gradient for $\pmb { z } _ { i } ^ { 1 }$ was not stopped at any point. By default, CellUntangler does not use stop-gradient for two reasons. First, for our case with only 229 cell-cycle genes, many genes that can also contribute are not in our 229-marker gene list, e.g., Revelio uses a set of 800 cell-cycle marker genes. This could potentially lead to inferior performance, especially in cases without enough marker genes to capture the signal of interest, because the noncell-cycle marker genes are not informative for capturing the cell-cycle signal by using stop-gradient in our setting. Second, as the number of cell-cycle marker genes is relatively small, it is efficient to learn ${ \pmb z } ^ { 1 }$ and thus after a number of epochs, ${ \pmb z } ^ { 1 }$ changes very little (essentially becomes ‘constant’) compared to ${ \pmb z } ^ { 2 }$ . However, because of the strong cell differentiation signal in the mouse pancreas dataset, the cell-cycle marker genes also partially capture the cell differentiation signal. Without using stop-gradient for ${ \pmb z } ^ { 1 }$ , it could potentially lead to $\scriptstyle { \pmb { z } } ^ { 2 }$ not adequately capturing the cell differentiation signal (as it is partially captured by $\pmb { z } ^ { 1 }$ ). By using stop-gradient for $\pmb { z } ^ { 1 }$ , we ensure that ${ \pmb z } ^ { 1 }$ primarily captures the cell-cycle signal (which is still dominant in the cell-cycle marker genes), and that ${ \pmb z } ^ { 2 }$ captures the cell differentiation signal.

CPU experiments were run on a server with 64 GB RAM, eight available AMD EPYC 7B12 CPUs (2.25 GHz and 512 KB L2 cache). GPU experiments were run on an Nvidia A100 GPU with 80 GB RAM.

# Cell-cycle genes and other marker genes

An input list of 229 human cell-cycle genes was derived from a single-cell esophageal mucosal cell atlas47 as follows. For 10 of 11 cycling cell subsets, including cycling fibroblasts, endothelial cells, pericytes, mast cells, macrophages, dendritic cells, B cells, $\mathtt { C D 4 } ^ { + }$ T cells, ${ \tt C D 8 ^ { + } }$ , and NK cells, differential expression analysis was performed to find genes differentially expressed between cycling cells and their non-cycling counterparts in the same cell type, e.g., cycling B cells compared to non-cycling B cells. Cycling signature genes were defined as genes that were upregulated (Bonferroni adjusted $p$ values $- 0 . 0 1$ , log2 fold-change ${ > } 0 . 5$ , expressed in at most $1 5 \%$ of the non-cycling cell subsets) in at least five of the cycling subsets, to a total of 194 genes. These 194 cycling signature genes were combined with 97 cell-cycle marker genes from an earlier study49 (62 overlapping genes), resulting in a final list of 229 cell-cycle signature genes. For differential expression analysis, we used the Mann-Whitney $U$ test from Seurat.30

For mouse datasets, orthologs of the human cell-cycle genes were identified. Orthologs were obtained from the Mouse Genome Informatics (MGI) Resource.66 Of the 229 cell-cycle signature genes, 16 were not present in the table used. Orthologs were found for 15 of the absent genes by using the search bar of the Mouse Genome Informatics (MGI) Resource. No orthologs were found for FAM111B. This resulted in a total of 256 mouse cell-cycle signature genes as some human genes had more than one mouse ortholog.

Similarly, we used a set of 65 marker genes to capture the interferon response signature in analyzing the high-grade serous ovarian cancer dataset.55 These 65 genes were derived from differential expression analysis of a scRNA-seq dataset comparing control human PBMCs and PBMCs after interferon beta stimulation.52 For the 13 PBMC cell types identified by Seurat,30 we performed differential expression analysis (Mann-Whitney $U$ test) between stimulated cells and control cells. Interferon response signature genes were defined as those upregulated in stimulated cells compared to control cells (Bonferroni adjusted $p$ values $- 0 . 0 1$ , log2 foldchange ${ > } 0 . 5$ , and expressed in at most $30 \%$ of control cell subsets) in at least nine cell types.

When selecting highly variable genes in preprocessing, any cell-cycle genes (or other gene signature marker genes used for capturing the signal of interest) that are initially filtered out are added back.

# Cell-cycle pseudotime

A cell’s pseudotime ranges from $[ 0 ^ { \circ } , 3 6 0 ^ { \circ } ]$ or $[ 0 , 2 \pi ]$ . Pseudotime was obtained by first projecting $\pmb { z } _ { i } ^ { 1 } \in \mathbb { H } _ { K } ^ { 2 }$ from Lorentz to Poincare´ coordinates using the equation ${ \frac { \left[ z _ { i 1 } ^ { 1 } , z _ { i 2 } ^ { 1 } \right] ^ { \mathsf { T } } } { 1 + { \sqrt { | K | } } z _ { i 0 } ^ { 1 } } } .$ . The pseudotime was measured as the angle of the projected Poincare´ coordinates for each cell, relative to the edge from origin of the Poincare´ disk, (0,0), to point (1,0).

# Cell-cycle reconstruction

To assess the quality of the cell-cycle reconstruction, Pearson’s correlation coefficient of the pseudotime obtained from CellUntangler and the ground truth pseudotime was calculated. For the HeLa cell dataset, cell-cycle time was used as the ground-truth pseudotime. As the ground truth pseudotime and computed pseudotime may not be aligned, a rotation was applied, and, if necessary, the direction of the estimated pseudotime was flipped. The pseudotime with the highest Pearson correlation coefficient with the ground truth pseudotime was used to measure CellUntangler’s performance and for comparison of different methods. As the cell-cycle angle was available for the HeLa cell dataset, the correlation between the sin of the ground truth angle and the sin of the measured pseudotime was also calculated. This additional correlation was used because cell-cycle pseudotime is circular, meaning that values near 0 and $2 \pi$ should be considered similar. Using the Pearson correlation coefficient directly on these values could result in a lower correlation. The use of the sin function helps to address this issue by mapping 0 and $2 \pi$ to the same value, thereby improving correlation measurement.

# Cell identity of cycling cells

After separating the non-cycling cells from the cycling cells based on the manually curated cell type,37 k-NN was used to determine the identity of the cycling cells. The identity of a cell was labeled as uncertain if any one of the classifiers for different values of k did not predict the same cell type. We used values of 5, 11, 17, 23, 29, 35, 41, 47, 53, 59, 65, 71, and 73 for $k$ .

# Batch effect removal

To address batch effects in the datasets, CellUntangler takes as input, the batch or batches. We did not use any batches for the HeLa dataset, mouse embryonic stem cells dataset, and mouse pancreas dataset. For the immune cells dataset, we used chemistry (Chemistry) and donor (Donor) as the batches. For the mouse retinal dataset, we used time as the batch. We used replicate (rep) as the batch for the mouse liver dataset. For the liver hepatocytes from mice after feeding, we used time as the batch only to $\pmb { z } ^ { 1 }$ , but not to $\scriptstyle { \pmb { z } } ^ { 2 }$ . For the eosinophilic esophagitis dataset, we used 10x Genomics chemistry version (v2, v3, or dual-index v3) as the batch. To aid in better integration of stimulated and control cells for the peripheral blood mononuclear cells dataset, we used the stimulation status (stim) as the batch effect for only the cell-type embeddings, ${ \pmb z } ^ { 1 }$ . Donor ID (donor_id) and tissue were used as the batches for the ovarian cancer dataset.

# Discovering upregulated genes

To find upregulated genes in the peripheral blood mononuclear cells stimulated with interferon beta, we first performed PCA on the non-cell-type embeddings, $\scriptstyle { \pmb { z } } ^ { 2 }$ , then selected one hundred stimulated cells and one hundred control cells based on PC1 and PC2. PC1 and PC2 captured the variation between control and stimulated cells. We reconstructed $\scriptstyle { \pmb { z } } ^ { 2 }$ for each of these cells using four PCs and passed the reconstructed ${ \pmb z } ^ { 2 }$ to CellUntangler’s decoder to obtain the reconstructed gene expression. ${ \pmb z } ^ { 1 }$ was set to 0. The one hundred stimulated cells and one hundred control cells were grouped into one hundred pairs, and we subtracted the reconstructed control expression from reconstructed stimulated expression for each pair. We ranked the genes by the largest positive difference for each pair and picked the top 50 genes. Cell-type marker genes in our list were filtered prior to picking the top 50 genes for each pair. We then counted the frequency of the genes in the top 50 genes for each pair.

Similarly, for the mast cells, we first did a PCA analysis of the non-tissue dissociation embeddings, $\scriptstyle { \pmb { z } } ^ { 2 }$ , and found that PC1, PC3, and PC4 captured the disease signal. We thus picked one hundred points from the ‘healthy’ region based on PC1-4 (we set PC2 to 0) and one hundred points from the ‘Active’ region based on PC1-4 (we set PC2 to 0). We grouped these two hundred points into one hundred pairs composed of one healthy cell and one active cell and then used the CellUntangler decoder to decode the reconstructed latent coordinates for each pair, and calculated their difference. When decoding, $\pmb { z } ^ { 1 }$ was set to coordinates with a low tissue dissociation score, (0.005, − 2.5). We obtained the top 50 genes with the largest positive difference (active - healthy) for each pair and counted the frequency of these genes.

# Parameter setting for other methods

When using the Scanpy preprocessing pipeline, counts were normalized to 10,000 and then log1p-transformed. To obtain the cellcycle stages for cells of a dataset, Revelio29 was run with the 800 genes included in the Revelio package, categorized into five groups: G1, G1.S, G2, G2.M, M.G1. Seurat30–33 for cell-cycle analysis only requires S and G2.M phase genes, and Seurat was run using all S and G2.M genes present in the cell-cycle gene list we used for CellUntangler. Genes were assigned S or G2.M based on the gene list from Revelio. SiFT was run by first normalizing the counts to 10,000 and then log1p-transforming the normalized counts with the 229 gene list defined above and a k-NN kernel based on the SiFT tutorial. scPrisma was run using the default parameters in their de novo

reconstruction tutorial for cyclic signals. Classical monocytes were filtered out due to memory constraints in running scPrisma. Default parameter settings were used for Harmony.

# Datasets

The HeLa dataset consists of 1,477 human cells profiled by Drop-seq67 and 4,545 genes were used based on the Revelio pipeline.29

The mouse embryonic stem cells dataset consists of 5,637 cells and 11,625 genes profiled by 10x Chromium. The cells were filtered for quality by Riba et al.6 Genes were those present in both the raw and author-processed data.6

Human myeloid cells37 were profiled using a Chromium chip from 10x Genomics, the Single Cell 5′ Reagent (v1 and v2), and the ${ \mathfrak { z } } ^ { \prime }$ Reagent (v3) Kit from twelve different donors. The dataset consists of 51,552 cells, and 29,376 cells of them were included in the analysis, selected as dendritic cells, monocytes, cycling cells, and MNP/T doublets. Highly variable genes were selected with Scanpy and any cycling genes not included in the highly variable gene list were added, resulting in 1,903 genes.

Mouse retinal cells38 were profiled using the $1 0 \times$ Chromium platform. The dataset consists of 121,309 cells. We used highly variable genes selected with Scanpy and added any cycling genes not included, resulting in 2,684 genes.

Mouse pancreatic stem cells were profiled using the $1 0 \times$ Chromium platform. The original dataset consists of 36,361 cells across four different embryonic stages, and the 3,559 cells from the $\mathsf { E 1 5 . 5 }$ embryos selected in Zheng et al.5 were used, with the highly variable genes in the original study,39 along with any cell-cycle genes not included for a total of 4,123 genes.

The mouse liver dataset was profiled using the $1 0 \times$ Chromium platform. 18,378 cells were used and 5,058 genes consisting of those remaining after filtering based on the consistency of the replicates,43 along with any other zonation genes.

The liver hepatocytes45 from mice in fed, fasted, and starvation states were profiled using the 10x Chromium platform (v3 chemistry). The cells were from five time points: 0, 4, 8, 16, and $^ { 2 4 \mathrm { ~ h ~ } }$ after feeding. After filtering non-hepatocytes (macrophages, endothelial cells) and low-quality cells (e.g., those with a low number of detected genes), we retained 18,715 hepatocytes and 3,167 highly variable genes (including the 50 spatial zonation marker genes).

Cells from the esophageal mucosa4 were profiled using the $1 0 \times$ Chromium platform (v2 and v3 chemistry), yielding a total of 421,312 individual cells. We restricted our analysis to mast cells, resulting in 27,248 cells. All 33,694 genes from the dataset were included in the analysis.

Peripheral blood mononuclear cells were divided into a control group and a stimulated group, with the stimulated group cells treated with interferon beta.52 The $1 0 \times$ Chromium platform was used for single-cell library preparation. The dataset consists of 13,999 cells and 14,053 genes, all of which were included in analysis.

The ovarian cancer dataset55 was profiled using the 10x Chromium platform (v3 chemistry). All 927,205 high-quality cells from the study were used for analysis. Genes that were not filtered out in the original study were used, as well as any interferon beta marker genes, resulting in 3,038 genes.

Cell Genomics, Volume 6

# Supplemental information

CellUntangler: Separating distinct

biological signals in single-cell data

with deep generative models

Sarah Chen, Aviv Regev, Anne Condon, and Jiarui Ding

# Supplementary Information

# Supplemental Figures

![](images/efd85f64f4280407988614f743edaeb314d63a9156a6b1bbac1530b9fe90e52d.jpg)

![](images/4e77381ac01704090a5adcb98a8db7d404b8aa7af009f58eb33fe6de7d534d5c.jpg)  
Figure S1: Probabilistic graphical models for CellUntangler, related to Figure 1. The probabilistic graphical model for CellUntangler when the latent representation is decomposed into $\mathbf { z } ^ { 1 }$ and $\mathbf { z } ^ { 2 }$ , (A) when stop gradient is not used, and (B) when stop gradient is used.

![](images/f989ce20ee5a1adf1453ad0308687200225aa8cc55fb3159e378aaf8359739a7.jpg)  
A

![](images/c635e4e0a164c1accc28554b4b1c6b55829b7c132d7ff782ae2e4c3a6a4ed217.jpg)

![](images/9092bcdb90050bbc854a41fa215361c9ed87f8d92057f124616f2ea41619a2c9.jpg)

![](images/82ba39da18ef26e9b41bd49436b3bad9c82aa670a4a59a0a3ab4ac3af0ee05ea.jpg)

![](images/b9773a004c4d4fd13ad110a045563806f0e6a7cb6d772781806abf92c55e7c2b.jpg)

![](images/38e623e17b46aa94188473159fcc46125d5ba9395193ea62bbfde99e5d11b5bc.jpg)

![](images/eeafe8ef32766e2d0c0f4a528849777b02b170b8c4eb1f7178d4e57870df6d6b.jpg)

![](images/46d3859990c67a2ae50b0fb7b4bef398c87c4d61fdbaa3d61859332b99b488a9.jpg)

![](images/3a5615d41fa2170b1f3e35e73e865750511ab12376cba706cb787884274fff62.jpg)

![](images/5e78e137c89d84ed6eb8704b31b32491c2abc2cee2322649ea74dd9ff5ec5792.jpg)  
B

![](images/2401700352bf40e6b7559fdc37a65e80606eda0b1974153e8223783112c0373a.jpg)

![](images/40e3374813fa7e1c38f4cc91271d4a3d75d6a133946a54690e72f9918f326a98.jpg)  
C   
D

![](images/3c554c9869522c36408ce4853a2bb3f52941006ae3a054429416cd8889fef148.jpg)  
E

![](images/3799a7e1daa239f4ccaae3d3987f0b003aa3f3d63467b81d284996e8705c66d7.jpg)  
F

![](images/685c539752fd621f122ccc49092855ba189bb942565d743f3f1cc9269cccd73f.jpg)

![](images/1ab6ad15ce104f83da5464080f6358610e0eed38c465a7c041ec3fcb823eeb90.jpg)

![](images/53811928291ae417b11ba2989d8379fba149a5edf833df3df33d3fbfd3891fcb.jpg)

![](images/58a36b9a19d9567348d745da3dd3afd50a34ad133dceda82a132442cb1fc72cd.jpg)  
G

Figure S2: CellUntangler captures and removes the cell cycle from HeLa cells, related to Figure 2. (A) Gene expression of CCNE1 (G1.S), ORC1 (G1.S), and CCNF (G2) as a function of pseudotime obtained with the embeddings from CellUntangler using the original preprocessed data (size-factor normalized and log1p-transformed, left) and the reconstructed gene expression output from CellUntangler after decoding $\mathbf { z } ^ { 1 }$ and $\mathbf { z } ^ { 2 }$ (right). Cell cycle stages (G1.S, G2) are in parentheses. (B) PCA representation of the reconstructed data obtained by running $\mathbf { z } ^ { 2 }$ through CellUntangler’s decoder. (C) Accuracy of $k$ -nearest neighbors on wild type and knockout cells using $\mathbf { z } ^ { 2 }$ from CellUntangler and PCA embeddings from Revelio, when using the Revelio genes for CellUntangler and Revelio. Boxplots depict the medians and the interquartile ranges (IQR). The whiskers are the lowest datum still within 1.5IQR of the lower quartile and the highest datum still within 1.5IQR of the upper quartile. Individual points below and above the whiskers indicate outliers. (D) The first component of CellUntangler when $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ and (E) when $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 1 0 }$ . (F) Comparison of cell cycle reconstruction when using the hyperbolic space with the RoWN or the Euclidean space to capture the cell cycle. (G) Accuracy of $k$ -nearest neighbors on wild type and knockout cells using $\mathbf { z } ^ { 2 }$ from CellUntangler and either the hyperbolic space with the RoWN or the Euclidean space to capture the cell cycle. Boxplots depict the medians and the interquartile ranges (IQRs). The whiskers are the lowest datum still within 1.5 IQR of the lower quartile and the highest datum still within 1.5 IQR of the upper quartile. Individual points below and above the whiskers indicate outliers.

![](images/9ab52119d2c2c2569921c21453fe20b226eb89b6b885974fe1972bf202561c00.jpg)  
A

![](images/9eea7b9c18876815d946db4d1990c02554369211612ee8a3529dd1da59e24a11.jpg)  
B

![](images/9ac87446271938018dbc7e8d8b001559d30d9839c9837d62d5c68b4103ddfdc2.jpg)  
C

![](images/a722c1cba187c6319f4f054b7a21e5d62170dabe91ec3dbf6aabea5ddd2b09ca.jpg)

![](images/e8452837a058bdc8436a2070b3a71891374f6e761b53579b9ffbce8f93f79916.jpg)

![](images/5ffcc9a8b00630e0d3cde9cc7fc74026cb677aaaeff5eaf0813d221d8865b436.jpg)

![](images/d28d350d7d5a89efdce2a0b3fa1f5478348c775e09307d1f4cb5aa7fb8a65a86.jpg)

![](images/99aec976d7c39bbccd45ee2b1817690d7edb39951c4e78822c0550b72d088184.jpg)

![](images/0faa05f0badb36431d4dbe38516d205b9d58368af71d680ec1cca8f8a7f6b8ee.jpg)

![](images/d0b028675f4a612efc64794460f7e9dcc7255a56f5f0a34e456f78941137093f.jpg)

![](images/3e983a9948c1d08e756904473fa62108fb3ccc107bce7887e21ed310a22bd4c0.jpg)

![](images/c33be47237ed93a40d764e6cc37576e45b86158a7e7b96e0db811496c89bd529.jpg)

![](images/421a2ff32eb6d8deb0eed94a290c9249c768c08cf749153b5b30406f1edd762c.jpg)

![](images/8bc42b333f688b3094e0fdb17eabed01e65b0a6d087910291c7872a4183fbf73.jpg)

![](images/e49eaf258cf20fdfc2f76473a13cd98cc7df3adb10a032a77a8afd15e7d73b3d.jpg)  
D

![](images/7c5fb213dab83c65269a7d5c8e5e216b1546c9289d633ff0f4f7d1e69a2ef1c5.jpg)

![](images/2b11c785fd919dc97fa8e3e74d1b7a074caa5207555b79856993659fda9056fe.jpg)

![](images/f316496fc84b9b53308adb0a2e1e3008ee523910f835fc52c04865a7250839c7.jpg)

Figure S3: Analysis of the embeddings from CellUntangler on the mESCs demonstrates the capturing and removal of the cell cycle signal, related to Figure 2. (A) Visualization of the embeddings for the first component, $\mathbf { z } ^ { 1 }$ , where cells were colored by the transcriptional phase output from the original study, and (B) embeddings for the second component $\mathbf { z } ^ { 2 }$ . (C) Marker gene expression across cells when ordered by pseudotime obtained using $\mathbf { z } ^ { 1 }$ and colored using the transcriptional phase from DeepCycle of the original preprocessed data (size-factor normalized and log1p-transformed, left), and the reconstructed gene expression output from CellUntangler after decoding $\mathbf { z } ^ { 1 }$ (middle) and $\mathbf { z } ^ { 2 }$ (right). From top to bottom, Ccne2 (G1.S), Rrm2 (S), Cdk1 (G2), and Cdc20 (M). Cell cycle stages (G1.S, S, G2, M) are in parentheses. (D, E) PCA representations of the data reconstructions obtained from $\mathbf { z } ^ { 1 }$ (A) and $\mathbf { z } ^ { 2 }$ (B), respectively. (F) The first component of CellUntangler when $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ and (G) when $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 1 0 }$ .

![](images/00f48e01655bb16f439f6424e07ce77ba00e843e5149cfccf2580dfbbdbe8393.jpg)  
A

![](images/fc95bd55793c03ec9b44563b3274ed90c67df2aa095c3ef423039a3817d57617.jpg)  
B

![](images/d845dcf22b598416732219b53b95be42c88eca6f1d9e9ce4b43aee3e6c5b93e2.jpg)  
  
Cycling Component, $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$

![](images/b661f6e3b4b7e94ff210a643196a35eca0032c773d71fafaab82b309db1bcc3b.jpg)

![](images/1831ed27f858b888b0f29d27a3ac1f889b62fc870ccf8321e973a837ac9f8efc.jpg)  
D

![](images/c4fdda72ead54d84e6bbaf63f80fc024680c1943160f96f8a2d90080436680db.jpg)  
nt, ??1 ∈ ??10

![](images/996095ad70cfbd780a2f185aead72d0226c918384a8ad02a1a3c74a02299eb19.jpg)  
E

![](images/25fa75d5d93a7701c9a981c0e7e34f10053cc625adde8292cb836390bdd32dd4.jpg)

![](images/f5ffd7e3fb3080907482c91e2704f3fae91584e1f3ce9f6607afe5c149526be5.jpg)  
F

![](images/81b724d37ee70eae7c30f4694455159c88a54e2e6a2aeac779f6963db29d3f0f.jpg)

![](images/ea5d783776f7acaf9e7f3b13685f7ee38f8bf3de28f5e8898b44dd8846a260b9.jpg)

![](images/fcc3a9bae7b4b238629096e7a5abac98b51041f61c5448b20ec6a0f61834d72f.jpg)

![](images/146f1f5be2a894ab972e34c212c170e19f2634d1d9d06dc57dd052d1983f5384.jpg)  
G   
Manually Curated Cell Type of Non-Cycling Cells and Predicted Cell Type of Cycling Cells

![](images/c4c5b40043766f25723f232b8269c85e137d054528527310a92d406c1455c4bf.jpg)  
  
I

![](images/7746205d16ac3fa08cdf8158b5a9726f2ded0ff808d68501c0576196d12e679e.jpg)  
INP/T Doublet Cells by   
J

![](images/620a3fe253e59d51c5f87205bdd4fa958d9252a18d560b63f8db12564bddd6e8.jpg)  
Predicted Uncertain Cells by Organ

Figure S4: Applying CellUntangler and Scanpy on the immune cells dataset to remove the effects of the cell cycle, related to Figure 3. (A) The second component, $\mathbf { z } ^ { 2 }$ , of CellUntangler projected to 2D using UMAP when only cycling cells are colored by cell cycle phase while non-cycling cells are in gray. (B) The same UMAP as (A) but only the cycling cells. (C) The first component of CellUntangler when $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 2 }$ and (D) when $\mathbf { z } ^ { 1 } \in \mathbb { E } ^ { 1 0 }$ , colored by cell cycle phase (left) and manually curated cell type (right). (E) UMAP visualizations colored by cell cycle phase (left) and manually curated cell type (right) after regressing out the cell cycle using Scanpy and performing PCA. (F) UMAP visualizations colored by different batches present in the dataset, after regressing out the cell cycle using Scanpy and performing PCA. (G) Marker gene expression across cell type of the non-cycling cells and across predicted cell type of the cycling cells. The cell type was considered uncertain if one or more of the $k$ -NN classifiers predicted a different cell type from the rest. (H) Marker gene expression of the macrophages present in the original dataset of immune cells. (I) Marker gene expression of cycling cells predicted to be MNP/T doublets and (J) cycling cells whose identity was uncertain. The organs are bone marrow (BMA), ileum (ILE), the lamina propria of the jejunum (JEJLP), lung-draining lymph nodes (LLN), lung (LG), mesenteric lymph nodes (MLN), liver (LIV), and spleen (SPL). The number of cells from each organ is indicated in the parentheses for (J) and (I).

![](images/a83f05a67f975dfe9f01a2684f2922fad6526816cd4034117f825e2995096f05.jpg)  
A

![](images/033a71fe43f5e79bc395e37074fc3e4b24e0ed36612c49ec2bb31badb3ce2523.jpg)  
B

![](images/19139fce39127668f8773bad880c5b61e00b06e3ab5a9c22d76620e82b451f37.jpg)  
C

![](images/8a902a0ca31b18166b239617a2f441e0ed5e6eabd47d486811f05092dc50299b.jpg)

![](images/8330cbc2f1580c9b26ac066924843ec58ad0905a7ab5bb18d991717806760116.jpg)

![](images/ee814dc113214e18baa74f1828de6facdec4f9e32bf6f1c6f381682a2f61b5e4.jpg)  
  
  
  
  
  
  
  
Microqlia (cycling)   
•Microglia (low UMI)   
Mon/DC   
  
  
  
Muller glia/Astrocyte (doublet   
Muller glia/Neuron (doublet)

![](images/67000145e490af97e5a6fd3f30d776ebbc0d8bbbd68648554e84109a51d5d269.jpg)

![](images/ee1190f314deb35c7cf5cab3d3a10f06ebfc5474784fc23437ec7cab069238e4.jpg)

![](images/dafc7d347ee36f40411118c298e3381046817de994f89c13298f3261a780e1e3.jpg)

![](images/ab8eb57abe97406230cc288b21fa9e68aee7bc6339f3acb9070b21396b3e26eb.jpg)

![](images/42e20a9c0371cd1126962a24754218452e97642d6a5fc9273cf4cfa11f7c1b8d.jpg)  
E

![](images/bffd54a37dfc6f2fc7ae975b15e83a5c2d992c9511960558da1fab7975ada3cf.jpg)

![](images/d37770d04e80ed393d804b0257f8b54937a8609fbf3cd1da80cc6c5690387530.jpg)

![](images/5cf2709d24dcaa2caf3745b65451783ff49f7bab39b0df9eb930fa14f590b7fe.jpg)

![](images/83d274552b7afc71cc057af49502c8a3dd8f72335369ba73c5cafd18e4835751.jpg)  
F

![](images/de764d8058220b071f0121883fdd4cce4d03ed065005e2788fcd5c59e20237c9.jpg)  
G   
Microglia   
Microglia (cycling)   
. Microglia (low UMI)

Figure S5: Capturing and removing the cell cycle signal in the mouse retinal dataset, related to Figure 3. (A) The embeddings, $\mathbf { z } ^ { 1 }$ , before recentering and (B) after recentering the origin to (-0.5, 0.1). (C) The embeddings of the second component, $\mathbf { z } ^ { 2 }$ , after projecting to 2D using UMAP. (D) The embeddings of the first component, $\mathbf { z } ^ { 1 }$ , for all cells and (E) only astrocytes colored by Pclaf (G1.S), Tyms (S), Cdk1 (G2), and Mki67 (M) gene expression. Cell cycle stages are in parentheses. (F) The projected UMAP with only the microglia colored by cell cycle phase and (G) cell state.

![](images/f57c8b03b44cbfe513616bce757860cb5a2c45ecfa7bd5999a0f8b53441ff9f2.jpg)  
  
Tissue Dissociation Component

![](images/c5a6900ea3e8a789674650e9149d4a9c6724038db54e099775a7a34ea2cd30cd.jpg)  
Disease

![](images/ff3888fda51c0aa4da0da3990fc6954d8616c064b5fe37ef0ed0fdebe4ada17e.jpg)  
B   
Non-Tissue Dissociation Component

![](images/60e2348893fec442b3e4c35694dede97f8bc3f2c46be70497698cb8f3f1b8f59.jpg)  
Disease

![](images/eaab2935aa8094d855e6ebcaaa0be48c4b0f7d12987508f2ad8cbd7939b5066e.jpg)  
C   
Tissue Dissociation Score

![](images/618413f31d1b970c37e75b57f29b2a21cbb6fa93c3e1d14cac4af499332673b9.jpg)  
Preprocessed Data

![](images/46ce0ea3cdf710ad5f8db70fafcbdc63d2aa022bdc091fed3456997e5f26ec68.jpg)  
D   
E

![](images/c86e31f66c37367763c931c19ffce3f32b62faf2960c49d74cb46450a513a883.jpg)

![](images/42284afc128fa6c38fb3bb0af209c32b187870b91447e53eebba224887883d65.jpg)  
F

Figure S6: CellUntangler filters the tissue dissociation signal from mast cells, related to Figure 7. (A) The embeddings of the first component, $\mathbf { z } ^ { 1 }$ , and (B) the embeddings of the second component, $\mathbf { z } ^ { 2 }$ , after projecting to 2D using UMAP. (C) The standard preprocessing pipeline outputs, projected to 2D using UMAP. Batch correction on 10x Genomics chemistry version is performed using Harmony. (D) The top 20 genes found that were upregulated in active EoE patients compared to healthy individuals. (E) The signature scores computed using the 20 genes from (D) and the original preprocessed data (size-factor normalized and log1p-transformed). (F) Expression of ITGA2B in the original preprocessed data (size-factor normalized and log1p-transformed). Statistical tests were performed using a two-sided Mann-Whitney $U$ test between disease statuses (Active and Healthy as well as Active and Remission). Horizontal lines indicate the medians.

![](images/b1ae2a5315f9a0edd12bb1ef4745b1f634f8d9572076fb4d7266e7ca164b2530.jpg)  
A

![](images/d4673edb1001da438e4db0eb91b24b2549060ec0c6a7d1d2ed2cf127d57bf939.jpg)  
B

![](images/da7b9fd73d5e5c14a2f2bcb29b02f33ede3c034d1f480385e72ee212aba49202.jpg)

![](images/da1de95f3e74f4319f0e2ead0e6d2a6112fbce953cf0fcb72a26a7ba286688e3.jpg)

![](images/02a11aed11599e2d527c0cda6d7dd260060f1cebf6c0d3d4237ff5c202381ca5.jpg)  
C

![](images/95eb06e7a346ee2352a9b523d1e20f3afcb7e3d7a61ab1b492799b5ab859025a.jpg)  
D

![](images/3eab99195eafeb58fc7aa03a25cabe05ee2dfc117acdfd553ebc5b1f8b44a4cc.jpg)  
E

![](images/adc4d149f40e3a2b6e0346fcc65a6fb06aba297fb588f40f2aec60f90410a6af.jpg)  
F   
Figure S7: CellUntangler filters cell type to isolate control and stimulation signals, related to Figure 7. (A) The embeddings of the first component, $\mathbf { z } ^ { 1 }$ , and (B) the embeddings of the second component, $\mathbf { z } ^ { 2 }$ , both projected to 2D using UMAP. (C) The $k$ -NN accuracies on cell type using $\mathbf { z } ^ { 1 }$ and 10-fold cross-validation. (D) The JAK-STAT scores using the original pre-processed data (size-factor normalized and log1p-transformed), and (E) the JAK-STAT scores using the reconstructed gene expression from CellUntangler after decoding $\mathbf { z } ^ { 2 }$ . Statistical tests were performed with a two-sided Mann-Whitney $U$ test between the control (CTRL) and stimulated (STIM) cells. (F) The top 50 upregulated genes in stimulated cells relative to control cells found using the reconstructed gene expression output from CellUntangler after decoding $\mathbf { z } ^ { 2 }$ .

# Supplemental Tables

Table S2: Scope of application for CellUntangler and other methods, related to Figure 2. We compared the cell cycle pseudotime and cell cycle filtering of CellUntangler with representative and well-maintained models (tricycle, scPrisma, Revelio, Seurat, and SiFT). DeepCycle was not used in our experiments due to the requirement of spliced and unspliced counts. aAlthough Seurat does not provide a continuous cell cycle pseudotime or ordering, it does provide gene signature scores and assign discrete cell cycle phases. scPrisma does not perform well in cases where only a subset of cells are cycling (Figure ??F).   

<table><tr><td></td><td>CellUntangler</td><td>tricycle</td><td>scPrisma</td><td>Revelio</td><td>Seurat</td><td>SiFT</td><td>DeepCycle</td><td>reCAT</td><td>Cyclum</td><td>ccRemover</td><td>SC1CC</td></tr><tr><td>Cell cycle pseudotime or ordering</td><td>Yes</td><td>Yes</td><td>Yes</td><td>Yes</td><td>Noa</td><td>No</td><td>Yes</td><td>Yes</td><td>Yes</td><td>No</td><td>Yes</td></tr><tr><td>Filter cell cycle</td><td>Yes</td><td>No</td><td>Yes</td><td>Yes</td><td>Yes</td><td>Yes</td><td>No</td><td>No</td><td>Yes</td><td>Yes</td><td>No</td></tr><tr><td>Applicable to non-cyclic signals</td><td>Yes</td><td>No</td><td>Yes</td><td>No</td><td>Yes</td><td>Yes</td><td>No</td><td>No</td><td>No</td><td>No</td><td>No</td></tr></table>

Table S3: Benchmarking of cell cycle signal removal and revealing of cell identity as a knockout (Ago2KO) cell or wild type (WT) cell on the HeLa data, related to Figure 2. iLISI is reported with respect to cell cycle phase where values closer to 1 indicate better cell cycle removal. Both Leiden and Louvain clustering were used. The number in brackets indicates the number of neighbors used. For the rest of the metrics, the default values were used. The average over ten runs for each of these metrics is reported for CellUntangler. Baseline 1 removes the cell cycle genes in our list and Baseline 2 removes the Revelio genes. iLISI: integration local inverse Simpson’s index; ARI: adjusted Rand index; NMI: normalized mutual information; cLISI: normalized cell-type local inverse Simpson’s index. The higher the better for these metrics.   

<table><tr><td rowspan="2"></td><td colspan="3">CellUntangler</td><td rowspan="2">Revelio</td><td rowspan="2">scPrisma</td><td rowspan="2">SiFT</td><td rowspan="2">Seurat</td><td rowspan="2">Baseline 1</td><td rowspan="2">Baseline 2</td></tr><tr><td>z1 ∈ H2</td><td>z1 ∈ E2</td><td>z1 ∈ E10</td></tr><tr><td>iLISI</td><td>0.592</td><td>0.611</td><td>0.618</td><td>0.654</td><td>0.551</td><td>0.646</td><td>0.649</td><td>0.442</td><td>0.457</td></tr><tr><td>ARI Leiden (15)</td><td>0.472</td><td>0.446</td><td>0.399</td><td>0.515</td><td>0.280</td><td>0.167</td><td>0.347</td><td>0.148</td><td>0.152</td></tr><tr><td>NMI Leiden (15)</td><td>0.406</td><td>0.387</td><td>0.346</td><td>0.400</td><td>0.262</td><td>0.231</td><td>0.334</td><td>0.196</td><td>0.206</td></tr><tr><td>ARI Louvain (15)</td><td>0.468</td><td>0.435</td><td>0.348</td><td>0.299</td><td>0.228</td><td>0.142</td><td>0.308</td><td>0.166</td><td>0.167</td></tr><tr><td>NMI Louvain (15)</td><td>0.395</td><td>0.364</td><td>0.303</td><td>0.310</td><td>0.217</td><td>0.181</td><td>0.339</td><td>0.162</td><td>0.237</td></tr><tr><td>ARI Leiden (50)</td><td>0.562</td><td>0.548</td><td>0.495</td><td>0.313</td><td>0.272</td><td>0.193</td><td>0.281</td><td>0.117</td><td>0.166</td></tr><tr><td>NMI Leiden (50)</td><td>0.467</td><td>0.462</td><td>0.412</td><td>0.275</td><td>0.267</td><td>0.227</td><td>0.320</td><td>0.147</td><td>0.223</td></tr><tr><td>ARI Louvain (50)</td><td>0.489</td><td>0.529</td><td>0.505</td><td>0.231</td><td>0.271</td><td>0.171</td><td>0.259</td><td>0.080</td><td>0.147</td></tr><tr><td>NMI Louvain (50)</td><td>0.420</td><td>0.442</td><td>0.424</td><td>0.275</td><td>0.267</td><td>0.206</td><td>0.319</td><td>0.060</td><td>0.159</td></tr><tr><td>cLISI</td><td>0.834</td><td>0.813</td><td>0.812</td><td>0.404</td><td>0.321</td><td>0.270</td><td>0.355</td><td>0.370</td><td>0.452</td></tr></table>

Table S4: Comparison of cell cycle reconstruction for the mESCs data, related to Figure S2. The transcriptional phase output by DeepCycle1, as analyzed by the original authors of this dataset, is used as the ground truth. The average correlation over ten runs is reported for CellUntangler.   

<table><tr><td rowspan="2"></td><td colspan="3">CellUntangler</td><td rowspan="2">tricycle</td><td rowspan="2">scPrisma</td><td rowspan="2">Revelio</td></tr><tr><td>z1 ∈ H2</td><td>z1 ∈ E2</td><td>z1 ∈ E10</td></tr><tr><td>Cell cycle correlation</td><td>0.805</td><td>0.833</td><td>0.807</td><td>0.516</td><td>0.590</td><td>0.584</td></tr></table>

# References

1. Riba, A., Oravecz, A., Durik, M., Jiménez, S., Alunni, V., Cerciat, M., Jung, M., Keime, C., Keyes, W. M., and Molina, N. (2022). Cell cycle gene regulation dynamics revealed by RNA velocity and deep-learning. Nature Communications 13, 2865. 10.1038/s41467-022-30545-8.