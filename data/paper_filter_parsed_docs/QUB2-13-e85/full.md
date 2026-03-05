# scSCC: A swapped contrastive learning‐based clustering method for single‐cell gene expression data

Xiang Wang1 | Sansheng Yang2 | Hongwei Li1

1 School of Mathematics and Physics, China University of Geosciences, Wuhan, China   
2 Wuhan Maritime Communication Research Institute, Wuhan, China

# Correspondence

Hongwei Li,

Email: hwli@cug.edu.cn

# Funding information

National Natural Science Foundation of China,

Grant/Award Numbers: 42374174, 42274172

# Abstract

Cell clustering plays a pivotal role in deciphering the intricacies of cell types, facilitating subsequent cell annotation endeavors within scRNA‐seq data analysis. In this paper, we propose a novel swapped contrastive clustering algorithm for scRNA‐seq data called scSCC. scSCC combines two contrastive learning modules, namely the instance contrastive learning module and the swapped prediction module, to extract clustering‐friendly cell representations. Through the combination of swapped prediction module and instance contrastive learning module, scSCC can retrieve disentangled cell representations and amplify the clustering signals in the latent space, leading to satisfactory clustering performance. Different from existing contrastive‐learning‐based scRNA‐seq data clustering algorithms, the swapped prediction module of scSCC injects clustering signals to the latent space through some clustering prototypes. The swapped prediction module encourages cells of the same cluster to gravitate toward the common clustering prototype and naturally stay away from other prototypes in the latent space, hence cell representations obtained by scSCC are more clustering‐friendly compared to other algorithms. Experimental results on real scRNA‐seq datasets show that scSCC achieves improved clustering performance compared with the benchmark methods. The ablation study on two contrastive modules exhibits the promotion by the combination of instance learning module and swapped prediction module. The source codes are available at the GitHub website (EnchantedJoy/scSCC).

# K E Y W O R D S

single‐cell RNA‐seq, clustering, contrastive learning, swapped prediction

# 1 INTRODUCTION

The rapid development of single‐cell RNA sequencing (scRNA‐seq) technology allows researchers to analyze gene expression at the resolution of individual cells, providing unprecedented opportunities for studying the regulatory relationships between genes, the heterogeneity among different cells, and the mechanisms of cell

interactions [1–3]. In recent years, with the decrease in sequencing costs and the introduction of new protocols, many scRNA‐seq datasets have been established, which also provide huge opportunities and challenges for scRNA‐seq data analysis. Unsupervised clustering is one of the most essential approaches to identify cell populations, which plays a vital role in subsequent analysis, such as cell type annotation and marker gene

This is an open access article under the terms of the Creative Commons Attribution License, which permits use, distribution and reproduction in any medium, provided the original work is properly cited.

$\circledcirc$ 2025 The Author(s). Quantitative Biology published by John Wiley & Sons Australia, Ltd on behalf of Higher Education Press.

identification. However, due to the phenomenon known as “the curse of dimensionality” [4], some classical clustering algorithms are challenging to implement on scRNA‐seq data. Effective clustering algorithms are in desperate demand.

scRNA‐seq data is characterized by high dimensionality, high sparsity, and strong noise. In response to these characteristics, new clustering algorithms have been proposed in recent years. These clustering algorithms typically follow a two‐stage process. They first apply dimensionality reduction algorithms, such as principal component analysis (PCA) [5], to reduce the dimensionality and deal with “the curse of dimensionality”. Then, a clustering algorithm, such as K‐means algorithm [6] or Louvain algorithm [7], will be adopted to separate cells to different clusters. For instance, Seurat [8] first finds numerous mutual nearest neighbor (MNN) pairs based on the distance metric between cells, and then applies the Louvain algorithm to cluster cells. CIDR [9] first imputes the gene expression matrix, and then utilizes the hierarchical clustering algorithm [10] to cluster the data processed by PCA. SIMLR [11] first utilizes some kernel functions to construct a robust similarity matrix between cells, and then uses the spectral clustering algorithm [12] to obtain clustering assignments based on the similarity matrix.

With the development of deep learning, autoencoder‐based models are widely applied to perform the dimensionality reduction process and some distribution‐based decoders are designed to fit the distribution of scRNA‐seq data. For instance, deep count autoencoder (DCA) [13] utilizes the zero‐inflated negative binomial (ZINB) distribution to model scRNA‐ seq data, which helps the network to learn cell representations. scziDesk [14] adopts a pre‐training phase based on DCA, and then combines soft K‐means [15] algorithm and deep embedding clustering (DEC) [16] network to cluster cell representations. scAce [17] utilizes a ZINB variational autoencoder to obtain cell representations and adopts a cluster merging strategy to promote the clustering results. Meanwhile, with the development of graph neural network (GNN) [18, 19], GNN‐based algorithms are gradually applied to scRNA‐ seq data. For example, graph‐sc [20] constructs a bipartite graph based on gene expression matrix to consider interactions between cells and genes, and then utilizes graph autoencoder model to learn cell representations.

As both autoencoder‐based models and graph‐ based models are highly dependent on the hypothesis of data distribution, this hypothesis can also limit the effectiveness of the model to some extent. In light of this, some contrastive‐learning‐based algorithms have

been proposed. Contrastive learning is known as a new instance‐based paradigm for unsupervised learning, and some contrastive‐learning‐based methods have been successfully applied in the field of computer vision, such as SimCLR [21], MoCo [22], and SwAV [23]. These algorithms can perform image clustering very well without the predefined hypothesis of data distribution, greatly narrowing the gap between unsupervised learning and supervised learning. Contrastive learning methods first obtain two different augmented forms of the same data through a series of pretext tasks which are reflected in computer vision field as cropping, flipping, blurring, etc. The pretext tasks generate two different visions of the same data point and increase the differences between different samples, hence we can perform contrastive learning between different visions and different samples. After projecting the augmented data onto the hypersphere space, the two matched augmented data of the same data point (e.g., positive samples) are pulled closer, while different pairs of augmented data (negative samples) are pushed apart under the contrastive constraint. In this contrastive manner, data points can be separated from each other in the latent space, leading to more representative embeddings of samples.

Recently, there have been some attempts to apply contrastive learning to scRNA‐seq data. For example, CLEAR [24] removes the batch effect by performing contrastive learning on cells of different batches based on MoCo network, which utilizes an offline queue to stack negative samples and slightly update parameters of the encoder in a momentum updating manner. contrastive‐ sc [25] introduces random mask and noise addition to construct pretext tasks, and then obtains cell representations by optimizing InfoNCE [26] loss based on SimCLR architecture. scNAME [27] utilizes the offline memory bank to stack negative samples and combines contrastive learning and soft K‐means to refine cell representations. The reconstructions of gene expression matrix and the mask matrix are then merged into scNAME, and DEC clustering module is finally used to fine‐tuning the cell representations. scGPCL [28] uses a graph neural network to learn cell representations and combines a contrastive learning module to enhance cell representations. However, these contrastive clustering methods only consider the instance learning, without explicitly characterizing the clustering structure in the latent space during the contrastive training phase, hence the cell representations learned by these contrastive networks may not be suitable for clustering. Some contrastive learning‐based methods attempt to extract clustering information from the learned cell representations. For example, ScCCL [29] utilizes a classifier to obtain fake labels and performs

contrastive learning on these fake labels to refine cell representations implicitly, leading to the enhancement of clustering signals within cell representations.

Inspired by these preceding endeavors in clustering analysis, we propose a novel swapped contrastive clustering method for scRNA‐seq data named scSCC to extract cell representations in a contrastive manner and utilize the swapped prediction module to amplify the clustering signals during the contrastive training phase. scSCC first obtains positive and negative sample pairs through data augmentation module, and then scSCC projects the augmented data onto a low‐ dimensional hypersphere space to obtain cell representations, which are then refined through the combination of instance contrastive learning module and swapped prediction module. Different from existing single‐cell algorithms based on contrastive learning, scSCC focuses more on the extraction of the clustering structure of the low‐dimensional representations of cells. According to the swapped prediction module, cells of the same category get close to each other in a low‐dimensional space since they tend to be distributed around the same prototype, and at the same time they naturally generate boundaries from cells of different categories. Notably, distinct from ScCCL, our proposed scSCC explicitly enhances the clustering structure of cell representations with the help of the swapped prediction module. Therefore, the clustering signals are amplified in the low‐dimensional space and cell representations obtained by scSCC are naturally more clustering‐friendly. The cluster labels are finally acquired by applying K‐means to the ultimate cell representations. Compared with existing customized scRNA‐ seq data clustering methods on several datasets, scSCC achieves excellent clustering performance on these selected datasets. Besides, according to the 2D t‐distributed stochastic neighbor embedding (t‐SNE) [30] visualization plots of cell representations, scSCC generates distinct margins between different categories, which further verifies the superior clustering structure of the embedding space.

# 2 | RESULTS

This section presents the performance of scSCC on the benchmark datasets. We first introduce an overview of the proposed scSCC method, followed by the descriptions of comparison methods. Then, we demonstrate the clustering performance of scSCC and present visualizations of the well‐structured cell representations learned by scSCC. Additionally, an ablation study is conducted to demonstrate the individual impact of each module, and subsequently, the influence of the augmentation module is finally illustrated.

# 2.1 | The overview of scSCC

scSCC is a new extension of contrastive learning on scRNA‐seq data, and it is a contrastive clustering method for scRNA‐seq data based on swapped prediction. Since scSCC is used to deal with scRNA‐seq data clustering task, we first give a description of scRNA‐seq clustering problem here:

For a given preprocessed gene expression matrix $\pmb { \mathrm { X } } = ( \pmb { x } _ { 1 } , \pmb { x } _ { 2 } , \cdots , \pmb { x } _ { m } ) ^ { \top }$ ; $\pmb { x } _ { i } \in \mathbb { R } ^ { n } , i = 1 , 2 , \cdots , m$ ; where $m$ is the number of cells, $n$ is the number of selected highly variable genes, $\pmb { x } _ { j }$ is the expression vector of cell i. We need to first find an embedding map $\pmb { f } : \mathbb { R } ^ { n }  \mathbb { R } ^ { d } , d \ll n .$ ; where $d$ is the dimension of cell representations in the latent space. Then, as for the cell representations $Z = \{ \pmb { z } _ { i } | \pmb { z } _ { i } = \pmb { f } ( \pmb { x } _ { i } ) , i = 1 , 2 , \cdots , m \} , \pmb { z } _ { i }$ is the representation of cell i, we need to obtain a separation as follows:

$$
\begin{array}{l} T = \left\{C _ {j} | j = 1, 2, \dots , K \right\}, \\ s. t. Z = C _ {1} \cup C _ {2} \cup \dots \cup C _ {K}, C _ {i} \cap C _ {j} = \emptyset , i \neq j, \\ \end{array}
$$

where $C _ { j }$ represents cluster $j ,$ , the separation T is the ultimate clustering result.

scSCC’s primary objective is to extract well‐ structured cell representations by employing a neural network architecture based on contrastive learning. The framework comprises three crucial modules: the data augmentation module, the instance contrastive learning module, and the swapped prediction module, as depicted in Figure 1. We here introduce these three modules as follows:

� Data augmentation module. To perform contrastive learning, a data augmentation module is utilized to generate two different visions of the given scRNA‐seq data. The input of this module is the preprocessed expression matrix ${ \pmb X } = ( { \pmb x } _ { 1 } , { \pmb x } _ { 2 } , \cdots _ $ ; $\pmb { x } _ { m } ) ^ { \top } \in \mathbb { R } ^ { m \times n }$ : Through this augmentation module, we obtain two augmented visions $\tilde { \mathbf { x } } ^ { ( k ) } = \left( \tilde { \mathbf { x } } _ { 1 } ^ { ( k ) } , \tilde { \mathbf { x } } _ { 2 } ^ { ( k ) } \right.$ $, \cdots , \tilde { \pmb { x } } _ { m } ^ { ( k ) } \bigg ) ^ { \top } \in \mathbb { R } ^ { m \times n }$ of the given expression matrix $\pmb { \times }$ , where $k = 1 , 2$ denotes different vision of expression matrix.   
� Instance contrastive module. The instance contrastive learning module compresses cell expression features into a latent space to extract disentangled cell representations. This module consists of two parts: a feature extractor and a projection head. The feature extractor takes the augmented data $\tilde { \mathbf { x } } ^ { ( k ) }$ as input and outputs good cell representation matrix $\widetilde { \pmb { z } } ^ { ( k ) } = \left( \widetilde { \pmb { z } } _ { 1 } ^ { ( k ) } , \widetilde { \pmb { z } } _ { 2 } ^ { ( k ) } , \cdots , \widetilde { \pmb { z } } _ { m } ^ { ( k ) } \right) ^ { \top }$

![](images/6c64258e32af9d5b14a62e9102ec22fb7ef43f82be759fe1d3c60a08fae3cf61.jpg)  
A

![](images/2426050180fab0c04eb94a6d78d7897b1dcbb4f9ef8ea68ee8318d6d9e1f283d.jpg)  
B   
F I G U R E 1 The flowchart of scSCC. (A) The network architecture of scSCC. For the preprocessed gene expression matrix, scSCC first obtains augmented visions of cells via the augmentation module, and then extracts cell representations through the combination of the instance contrastive learning module and the swapped prediction module. (B) The clustering phase. For the gene expression matrix, scSCC finally extracts cell representations by the encoder and utilizes the K‐means algorithm to perform the clustering phase.

$\in \mathbb { R } ^ { m \times d } ( d \ll n )$ ; where $k \ = \ 1 { , } 2$ denotes different vision of augmentation and $d$ denotes the dimension of the representation space. The representation matrix $\tilde { \underline { { z } } } ^ { ( k ) }$ is then projected to a deep feature space via the projection head, and we obtain the deep feature matrix $\begin{array} { r } { \tilde { \mathbf { H } } ^ { ( k ) } = \left( \tilde { \mathbf { \ * } } _ { 1 } ^ { ( k ) } , \tilde { \mathbf { \ * } } _ { 2 } ^ { ( k ) } , \cdots , \tilde { \mathbf { \ * } } _ { n _ { m } } ^ { ( k ) } \right) ^ { \intercal } } \end{array}$ $\in \mathbb { R } ^ { m \times t }$ ; where t denotes the dimension of the deep feature space. InfoNCE loss between $\tilde { \mathsf { H } } ^ { ( 1 ) }$ and H � ð2Þ is calculated to supervise the network training.

� Swapped prediction module. scSCC utilizes a swapped prediction module to amplify clustering signals in the latent space. Given the deep feature matrix $\widetilde { \mathsf { H } } ^ { ( k ) }$ $\sim ( k )$ , this module outputs the cell type assignment matrix $\widetilde { \boldsymbol { \mathsf { P } } } ^ { ( k ) } = \left( \widetilde { \pmb { p } } _ { 1 } ^ { ( k ) } , \widetilde { \pmb { p } } _ { 2 } ^ { ( k ) } , \cdots , \widetilde { \pmb { p } } _ { m } ^ { ( k ) } \right) ^ { \mathsf { T } } \in \mathbb { R } ^ { m \times K }$ T 2 Rm�K; where K denotes the preset number of clustering prototypes. To perform swapped prediction, this module generates an optimal matching probability $\widetilde { \textbf { \textsf { Q } } } ^ { ( k ) } = \left( \widetilde { \pmb { q } } _ { 1 } ^ { ( k ) } , \widetilde { \pmb { q } } _ { 2 } ^ { ( k ) } , \cdots , \widetilde { \pmb { q } } _ { m } ^ { ( k ) } \right) ^ { \intercal } \in \mathbb { R } ^ { m \times K }$ for P�ðkÞ . The cross � ðkÞ �ðkÞ entropy between Q and P is calculated to update

the clustering prototypes and promote the clustering results.

scSCC takes the preprocessed expression matrix as input, and then generates augmented data through the data augmentation module. Subsequently, scSCC extracts clustering‐aware cell representations under the synergistic combination of instance contrastive learning module and swapped prediction module. Finally, a K‐means algorithm is performed to the cell representations to obtain the ultimate cell type assignments.

# 2.2 | scSCC performs accurate clustering on scRNA‐seq data

In order to evaluate the clustering performance of scSCC, we compare the clustering results over 10 public datasets from different species and different organs (See more details in Section 4.6). These 10 datasets are respectively referred to as Muraro [31], Adam [32], Young [33], Baron [34], Macosko [35], Tosches [36], Bach [37], Trachea [38], Lung [38] and Spleen [38] (Table 1). To demonstrate the satisfactory clustering performance of scSCC, we compare scSCC

T A B L E 1 Details of datasets.   

<table><tr><td>Dataset</td><td>Platform</td><td>Size (cells × genes)</td><td>Cell types</td></tr><tr><td>Muraro</td><td>CEL-seq2</td><td>2122 × 19,046</td><td>9</td></tr><tr><td>Adam</td><td>Drop-seq</td><td>3660 × 23,797</td><td>8</td></tr><tr><td>Young</td><td>10× Genomics</td><td>5685 × 33,658</td><td>11</td></tr><tr><td>Baron</td><td>inDrop</td><td>8569 × 20,125</td><td>14</td></tr><tr><td>Macosko</td><td>Drop-seq</td><td>14,653 × 11,422</td><td>39</td></tr><tr><td>Tosches</td><td>Drop-seq</td><td>18,664 × 23,500</td><td>15</td></tr><tr><td>Bach</td><td>10× Genomics</td><td>23,184 × 19,965</td><td>8</td></tr><tr><td>Trachea</td><td>Smart-seq2</td><td>1350 × 23,341</td><td>4</td></tr><tr><td>Lung</td><td>Smart-seq2</td><td>1676 × 23,341</td><td>11</td></tr><tr><td>Spleen</td><td>10× Genomics</td><td>9552 × 23,341</td><td>5</td></tr></table>

with seven clustering algorithms developed for scRNA‐ seq data based on the citation number and the network architecture, including Seurat [8], CIDR [9], SIMLR [21], scziDesk [14], graph‐sc [20], contrastive‐sc [25] and scNAME [27] (See more details in Section 4.6). To obtain a robust result, we set 10 random seeds and adopt the median value of 10 seeds as the ultimate result for each deep learning‐based benchmark method. For all the benchmark methods, we adopt the proposed default parameter settings of specific benchmark method for a fair comparison. We utilize adjusted Rand index (ARI) [39] and normalized mutual information (NMI) [40] to benchmark the clustering performance, which are widely used for evaluation [14, 17, 27, 41]. Meanwhile, we employ silhouette score (SC) [42] and Davies‐Bouldin index (DBi) [43] to provide a more comprehensive assessment of the clustering results.

We first compare the performance of eight methods on each specific dataset, and the ARI and NMI scores are shown in Figure 2A (Tables S1 and S2). The first two rows represent the ARI scores across 10 benchmark datasets, and the following two rows represent the NMI scores across 10 benchmark datasets. We can see that scSCC outperforms other methods on seven datasets with highest ARI scores and ranks second on Bach and Muraro datasets without significant differences from the first place. Meanwhile, scSCC also outperforms other methods on 7 of these 10 datasets and still ranks top 3 on the remaining 3 datasets according to the NMI scores. Notably, we can see that on some datasets, such as Baron and Trachea datasets, scSCC can achieve more satisfactory performance and outperform other benchmark methods with significant improvements. Additionally, the SC scores for scSCC are the highest and the DBi scores for scSCC are the lowest on 9 datasets (Figure S1), demonstrating the superior clustering performance of scSCC.

For purpose of comparing the comprehensive performance, we evaluate the performance of each benchmark method across 10 datasets and present the boxplots of ARI scores in Figure 2B and NMI scores in Figure 2C. According to the boxplots, we can intuitively see that the box of scSCC is the narrowest but has the highest median score, which shows that scSCC achieves best performance across all datasets based on both ARI and NMI scores. Hence, we can see that the cell representations extracted by scSCC are more clustering‐ friendly. In addition, the boxplots simultaneously illustrate the robustness of scSCC, as scSCC exhibited the minimum variance across 10 benchmark datasets.

Moreover, according to the selection of benchmark datasets, we can see the number of cell types differs from 4 to 39. However, scSCC can accurately cluster these datasets with various numbers of cell types and carry out a robust performance, implicating its potential for extensive applications. Furthermore, to rigorously evaluate the clustering performance of scSCC, we conducted comparisons with two more recent clustering algorithms (scAce [17] and scGPCL [28]). The results (Figure S2, Tables S3 and S4), based on ARI and NMI metrics, consistently demonstrated that scSCC exhibited the best performance on the benchmark datasets.

To demonstrate the capacity of scSCC, we measured the running time of scSCC and other four deep learning‐based methods under the condition of sufficient computing power (Figure S3). scSCC ranked third in terms of running time, being slightly slower than contrastive‐sc and graph‐sc, but faster than scNAME and scziDesk. As for the GPU memory usage, scSCC maintained stable memory consumption across each dataset since we trained scSCC using a mini‐batch training approach.

# 2.3 | scSCC extracts clustering‐friendly cell representations

In order to intuitively compare the clustering performance and analyze the cell representations extracted by scSCC, we select five datasets and visualize the embedding spaces of scSCC and other four deep learning‐based benchmark methods by projecting the cell representations into two dimensions using t‐SNE [30]. Visualization results are shown in Figure 3, and the full visualization results of scSCC on all 10 datasets are shown in the Supplementary Figure S4 and S5 in Supporting Information S1. Each row in Figure 3 exhibits the t‐SNE visualization results of different benchmark methods on the same dataset. In each subplot, each point refers to a cell and cells are colored by cell types according to the ground‐truth labels.

As shown in Figure 3, scSCC can obtain cell representations with distinct boundaries between different

![](images/7b4f2b280d8e65f6e1647284005139ce6be27ad2f3432c6bedde233a422c2746.jpg)

![](images/05547344e7984d400d356ed17f3e491b611511ed658a3a9b0d1179afb6a027da.jpg)

![](images/43f05c322320d97fb9b7388c16623570d7cb982642b4cd4942e40f34c7b2dd96.jpg)  
F I G U R E 2 Comparison results of ARI and NMI. (A) Bar charts of ARI and NMI scores of the eight algorithms on 10 datasets. The first two rows are ARI scores and the last two rows are NMI scores. (B) Boxplot of ARI scores of the eight algorithms over 10 datasets. (C) Boxplot of NMI scores of the eight algorithms over 10 datasets. In the boxplot, the center line, box limits and whiskers denote the median, upper and lower quartiles, and $1 . 5 \times$ interquartile range, respectively.

clusters, which further clarifies cell representations extracted by scSCC are clustering‐friendly. Moreover, clustering results of the cell representations extracted by scSCC are more consistent with the cell types, while

other benchmark methods usually mix different cell types in the embedding space.

Notably, for the Trachea dataset, only scSCC obtains four pure clusters and forms clear margins

![](images/f0cdc50714f1742bcae48a6ff6283bab3ba51386291d15f03ee11a91eaa7f566.jpg)  
F I G U R E 3 t‐SNE visualization of cell representations. t‐SNE visualization of scziDesk, graph‐sc, scNAME, contrastive‐sc and scSCC on five datasets. Each point denotes a cell and different colors represent different true labels. “scSCC Pred” refers to results visualized with predicted labels.

between different clusters. For all other four methods, cells of the same cell type are separated apart. For the Baron dataset, only scSCC separates cells of different types apart, while other methods just mix cells with different cell types, hence cell representations extracted by scSCC are equipped with better clustering structure and are more clustering‐friendly.

Furthermore, to demonstrate the enhancement of clustering signals in the embedding space, we employ the K‐means algorithm on the input of scSCC for each dataset. The results indicated that cell representations extracted by scSCC lead to an enhancement of clustering performance, achieving higher ARI and NMI scores across 9 datasets (Figure S6 and S7).

# 2.4 | Swapped prediction module enhances the performance of scSCC

As we mentioned that the combination of the instance contrastive learning module and the swapped prediction module is one of our innovations. In order to further

evaluate the effectiveness of the swapped prediction module, we conduct an ablation study to demonstrate the effectiveness of combining the swapped prediction module and the instance contrastive learning module.

In this study, we initiate the process by excluding the instance contrastive module from the scSCC framework, resulting in the creation of a modified scSCC version which we refer to as “scSCC w/o ins”. This ablated version is used to verify the effectiveness of the combination of two contrastive modules. Subsequently, we proceed to eliminate the swapped prediction module from scSCC, leading to the development of the second ablated version. This ablated version is used to exhibit the promotion brought by the swapped prediction module. Since the second ablated version of scSCC is somewhat similar to contrastive‐sc, we directly use contrastive‐sc to replace the second ablated version. All the three versions are compared on the 10 benchmark datasets and the ARI scores and NMI scores are compared in Figure 4.

We observed that upon removing each contrastive module, respectively, the scores exhibited varying

![](images/b11ffc2e444cb04d35559f81112619a1f973ba97f4c051c77e74cae954083e60.jpg)

![](images/f26d06eb7d3c574a2d5758da5451dfd80eecfa9b76185711263ecb8894a54102.jpg)  
F I G U R E 4 Ablation results of ARI and NMI. Shapes of datasets grow from left to right. Here “scSCC w/o ins” denotes the ablated version without instance module and “contrastive‐sc” represents the ablated version without swapped prediction module.

degrees of decline on most of these datasets, which validates the superiority of combining these two modules. Moreover, comparing the t‐SNE visualizations of contrastive‐sc and scSCC (shown in Figure 3), we can clearly see that scSCC presents a better clustering structure, which exhibits that the swapped prediction module can amplify clustering signals and scSCC can extract clustering‐friendly cell representations.

The effectiveness of the swapped prediction module can be intuitively explained as follows: cells of the same cell type tend to be distributed around the same prototype under the guidance of the swapped prediction module, while cells with different labels will simultaneously be distributed around distinct prototypes. This process ultimately leads to an enhancement to the instance contrastive learning module and the generation of more clustering‐friendly cell representations.

# 2.5 | Influence of data augmentation module

We here explore the influence of the data augmentation module, as the data augmentation step plays an important role in contrastive learning‐based neural networks [21, 23, 25, 27].

In the workflow of scSCC, scSCC utilizes random mask and random noise to generate the data augmentation module. We change the noise weight $\alpha$ from 0.01 to 1 (Figure S8), and the results indicate that a slight noise ratio can achieve higher ARI and NMI scores. Since the masking probability is high and the noise proportion is very slight, we here pay more attention to the influence of the masking probability $p _ { m }$ and display the performance of scSCC under different settings of $p _ { m }$ .

We make $p _ { m }$ gradually increase from 0.1 to 0.9 in intervals of 0.1. The line plots of ARI and NMI are shown in Figure 5. We can see that $p _ { m }$ has a very large impact on the clustering performance and a higher masking probability setting usually obtains a better clustering result. This is corresponding to the characteristics of scRNA‐seq data since scRNA‐seq data is characterized by high sparsity and strong noise. High masking probability seems to only keep the essential information in the gene expression matrix and introduces more differences between different cells, which assists the encoder to separate cells from each other in the contrastive training phase.

To further explore the effectiveness of the masking strategy, we calculate the cell similarity under different masking probabilities using the preprocessed expression vectors and PCA expression vectors, respectively (Figure S9). We observed that a high masking probability can decrease the similarity of the input of scSCC but the similarity still remains in the PCA space. Moreover, a high masking probability can make the similarity between cells of the same type more consistent, which further prevents cells of the same type from being divided into different subclusters and protects the embedding space (Figures S10 and S11). We attribute this to the capability of the data augmentation module to force the encoder to preserve more essential information of gene levels, hence the cell representations learned by scSCC are more consistent with cell types.

# 3 DISCUSSION AND CONCLUSION

Cell clustering is a fundamental challenge to scRNA‐ seq data analysis and is crucial for downstream tasks such as cell annotation and marker gene identification.

![](images/f0fe178727e341c80b344db5ec817390f4c93a937e541feefe39fc76b012ae7e.jpg)

![](images/117be7538bd3cbe2310557212ae77226310f2219c79f32f18db2c313c7452dff.jpg)  
F I G U R E 5 Influence of masking probability $p _ { m }$ . We show the influence of the masking probability $p _ { m }$ and $p _ { m }$ grows from 0.1 to 0.9 in steps of 0.1. The results of different datasets are decorated with distinct colors and markers.

In this paper, we propose a novel swapped prediction‐ based clustering algorithm for scRNA‐seq data called scSCC. Compared with existing deep learning‐based clustering algorithms for scRNA‐seq data, scSCC learns cell embeddings in an instance‐based contrastive manner and does not depend on the predefined distribution of scRNA‐seq data. While compared with other contrastive clustering algorithms for scRNA‐seq data, scSCC facilitates clustering structure of the embedding space via the combination of swapped prediction and instance contrastive learning, hence cell representations extracted by scSCC can be more clustering‐friendly.

We show scSCC achieves satisfactory performance compared with other seven customized scRNA‐seq data clustering algorithms over 10 public datasets. The visualization results exhibit the clustering‐friendly structure of cell representations extracted by scSCC, which is reflected by the distinct boundaries between categories in the 2D t‐SNE visualization space. As a contrastive learning‐based algorithm, we also discussed the influence of the augmentation module on the clustering performance and a high masking probability seems to generate more discriminative negative samples according to the results.

In a general sense, scSCC is a novel dimensionality reduction method via a swapped prediction strategy, which has never been used in scRNA‐seq data analysis to the best of our knowledge. Notably, since scSCC is a pure instance‐driven clustering method, it may be extended to multi‐omics data with the help of a more suitable augmentation module and this will be our further work.

As more and more scRNA‐seq data becomes available, we believe that scSCC will serve as a valuable tool in executing the pivotal clustering step in scRNA‐seq data analysis.

# 4 MATERIALS AND METHODS

This section describes the algorithmic principles of scSCC, including data preprocessing and model architecture, providing a theoretical foundation for the scSCC method. Moreover, the details of the benchmark methods, benchmark datasets, and the evaluation metrics are also illustrated in this section.

# 4.1 | Data preprocessing

scSCC follows the regular preprocessing steps for scRNA‐seq data and these are implemented in python package Scanpy [44]. For the given raw expression matrix, the genes expressed in less than two cells and the cells with no gene expression are both discarded. We denote the filtered matrix as $\pmb { \forall } = \left( y _ { i j } \right) \in \mathbb { R } ^ { m \times n _ { 0 } } , m , n _ { 0 }$ represent cell number and gene number, respectively. Next, this expression matrix Y is normalized by the library size factor $\pmb { \mathscr { s } } \in \mathbb { R } ^ { m }$ which represents the total expression number of each cell, and the natural logarithm is used to improve the robustness of network training. Hence we get the preprocessed expression matrix $\widehat { \mathbf { x } } = ( \widehat { x } _ { i j } ) \in \mathbb { R } ^ { m \times n _ { 0 } }$ ;

$$
\left\{ \begin{array}{l} \widehat {x} _ {i j} = \log \left(\frac {\mathbf {s} _ {m i d}}{\mathbf {s} _ {j}} \cdot \mathbf {y} _ {i j} + 1\right), \\ \mathbf {s} = \left(\mathbf {s} _ {1}, \mathbf {s} _ {2}, \dots , \mathbf {s} _ {m}\right) ^ {\top} \in \mathbb {R} ^ {m}, \\ \mathbf {s} _ {i} = \sum_ {j = 1} ^ {n _ {0}} \mathbf {y} _ {i j}, \mathbf {s} _ {m i d} = \operatorname {m e d i a n} (\mathbf {s}), \end{array} \right. \tag {1}
$$

where $s _ { m i d }$ denotes the median of s.

We then select top n highly variable genes according to their dispersion rankings as proposed in scziDesk [14] and then apply z‐score normalization to each gene, such that the expression level of every gene has zero mean and unit variance across cells. We denote the ultimate preprocessed expression matrix as ${ \pmb x } = ( x _ { i j } ) \in$ $\mathbb { R } ^ { m \times n }$ ; $n$ denotes the number of highly variable genes and is defaulted to be 2,000 in scSCC.

# 4.2 | Data augmentation

Data augmentation is also known as pretext task in contrastive learning. As we mentioned before, the data augmentation module is used to introduce differences between positive samples and negative samples. Considering the high sparsity and high noise in scRNA‐ seq data, we adopt a random masking strategy to mask the noise information and generate more discriminative negative samples to help the network extract disentangled representations. Meanwhile, to enhance the robustness of network training, we add slight Gaussian noise to the masking expression vector and then feed the augmented data to the neural network. The combination of these two strategies generates our data augmentation module. Specifically, for the given gene expression vector $\pmb { \chi } _ { j }$ of cell $i ,$ , we randomly mask $\pmb { \chi } _ { j }$ twice and add Gaussian noise to obtain the augmented pair $\left\{ \widetilde { \pmb x } _ { i } ^ { ( 1 ) } , \widetilde { \pmb x } _ { i } ^ { ( 2 ) } \right\}$ ; that is:

$$
\left\{ \begin{array}{l} \tilde {\mathbf {x}} _ {i} ^ {(1)} = \mathbf {m} _ {1} \odot \mathbf {x} _ {i} + \alpha \cdot \varepsilon_ {1}, \\ \tilde {\mathbf {x}} _ {i} ^ {(2)} = \mathbf {m} _ {2} \odot \mathbf {x} _ {i} + \alpha \cdot \varepsilon_ {2}, \end{array} \right. \tag {2}
$$

where $\pmb { m } _ { k } = \left( m _ { 1 } ^ { k } , m _ { 2 } ^ { k } , \cdots , m _ { n } ^ { k } \right) ^ { \top } \in \{ 0 , 1 \} ^ { n }$ is the mask vector, and $m _ { i } ^ { k } \sim { \mathcal { B } } ( 1 - p _ { m } )$ . Here we use $B ( 1 - p _ { m } )$ to denote Bernoulli distribution with probability $1 - p _ { m }$ . $\pmb { \varepsilon } _ { k } = \left( \varepsilon _ { 1 } ^ { k } , \varepsilon _ { 2 } ^ { k } , \cdots , \varepsilon _ { n } ^ { k } \right) ^ { \mathsf { T } } \in \mathbb { R } ^ { n }$ is the Gaussian noise vector, and each $\varepsilon _ { i } ^ { k } \sim \mathcal { N } ( 0 , 1 )$ , and $\odot$ refers to Hadamard product. $\alpha$ is a hyperparameter to control the proportion of noise.

For $N$ samples $\{ { \pmb x } _ { i } \} _ { i = 1 } ^ { N }$ in the same minibatch, we can obtain $N$ pairs of augmented data $\left\{ \widetilde { \pmb x } _ { i } ^ { ( 1 ) } , \widetilde { \pmb x } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N }$ i¼1 via this data augmentation layer,

$$
\tilde {\mathbf {x}} _ {i} ^ {(k)} = \mathcal {C} (\mathbf {x} _ {i}), k = 1, 2, i = 1, 2, \dots , N, \tag {3}
$$

where $\mathcal { C } ( \cdot )$ denotes this data augmentation layer. $\widetilde { \pmb { x } } _ { i } ^ { \top }$ ${ \underset { \cdots } { \sim } } ( 1 )$ and $\tilde { \mathbf { x } } _ { i } ^ { ( 2 ) }$ are regarded as positive pair samples for a fixed cell $i ,$ , and the remaining $2 N - 2$ samples are regarded as negative samples of $\tilde { \pmb { x } } _ { i } ^ { ( 1 ) }$ and $\tilde { \pmb { x } } _ { i } ^ { ( 2 ) }$ .

# 4.3 | Instance contrastive learning

Since the cell expression features in the raw space are filled with noise, we first utilize the instance contrastive learning module to extract disentangled cell representations in the latent space. The representation extractor is an encoder consisting of three layers of fully connected neural networks with ReLU activation unit. We use $\boldsymbol { E }$ to denote the encoder and use $f _ { \theta _ { 1 } } ( \cdot )$ to denote the nonlinear map fitted by E. Similar to SimCLR [21], we concatenate a projection head $P$ after $\boldsymbol { E }$ to reduce the information loss in the representation space during the training phase. The projection head $P$ consists of two layers of fully connected neural networks with ReLU activation unit and we use $g _ { \theta _ { 2 } } ( \cdot )$ to denote the nonlinear map fitted by $P$ . Here $\theta _ { 1 }$ and $\theta _ { 2 }$ represent network parameters of $\boldsymbol { E }$ and $P$ respectively. For the given $N$ pairs of augmented cell expression vectors �ð1Þ �ð2Þ� �N $\left\{ \widetilde { \pmb x } _ { i } ^ { ( 1 ) } , \widetilde { \pmb x } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N }$ , we feed these data to $\boldsymbol { E }$ and $P$ to extract cell representations,

$$
\boldsymbol {z} _ {i} ^ {(k)} = \boldsymbol {f} _ {\theta_ {1}} \left(\widetilde {\boldsymbol {x}} _ {i} ^ {(k)}\right), \boldsymbol {h} _ {i} ^ {(k)} = \boldsymbol {g} _ {\theta_ {2}} \left(\boldsymbol {z} _ {i} ^ {(k)}\right), i = 1, 2, \dots , N, \tag {4}
$$

$$
k = 1, 2,
$$

where $\pmb { z } _ { i } ^ { ( k ) } \in \mathbb { R } ^ { d }$ denotes the cell representation of cell i under the augmentation vision $k$ , and $d$ is the dimension of latent representation space. $\pmb { h } _ { i } ^ { ( k ) } \in \mathbb { R } ^ { t }$ denotes the deep feature of cell i under the augmented vision $k$ , and $t$ is the dimension of the deep feature space. We perform contrastive learning on $\left\{ \tilde { \pmb { h } } _ { i } ^ { ( 1 ) } , \tilde { \pmb { h } } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N }$ �ð1Þ �ð2Þ� �N to pro-1 tect the structure of the representation space.

We apply InfoNCE [26] loss to accomplish the network training phase,

$$
\mathcal {L} _ {i n s} = \frac {1}{2 N} \sum_ {i = 1} ^ {N} \left(I _ {i} ^ {(1)} + I _ {i} ^ {(2)}\right), \tag {5}
$$

$$
I _ {i} ^ {(a)} = - \log \frac {\exp \left(\rho \left(\boldsymbol {h} _ {i} ^ {(1)} , \boldsymbol {h} _ {i} ^ {(2)}\right) / \tau_ {i}\right)}{\sum_ {j = 1} ^ {N} \sum_ {k = 1} ^ {2} \left[ \exp \left(\rho \left(\boldsymbol {h} _ {i} ^ {(a)} , \boldsymbol {h} _ {j} ^ {(k)}\right) / \tau_ {i}\right) \right]}, a = 1, 2, \tag {6}
$$

$$
\rho \left(\boldsymbol {h} _ {i} ^ {(1)}, \boldsymbol {h} _ {i} ^ {(2)}\right) = \frac {\left(\boldsymbol {h} _ {i} ^ {(1)}\right) ^ {\top} \left(\boldsymbol {h} _ {i} ^ {(2)}\right)}{\left\| \boldsymbol {h} _ {i} ^ {(1)} \right\| \cdot \left\| \boldsymbol {h} _ {i} ^ {(2)} \right\|}, \tag {7}
$$

where $\tau _ { I }$ is the temperature parameter used to smooth the similarity between samples. $\rho ( \cdot , \cdot )$ is a distance metric

and we use cosine similarity here. The network parameters $\theta _ { 1 } , \theta _ { 2 }$ are then optimized via back propagation.

# 4.4 | Swapped prediction

As previously mentioned, the instance contrastive learning module can make cell representations be distributed uniformly in the latent space. However, the cell representations extracted by this module are not equipped with clustering structure. To enhance the clustering signals within the latent space, we introduce the swapped prediction module. By integrating this module with the instance contrastive learning module, we can develop clustering‐friendly cell representations that are well‐suited for clustering.

The swapped prediction module predicts the soft assignments of cells with the K clustering prototypes to inject clustering signals into the latent space. This module enforces the constraint that two different visions of the same cell should be equipped with the same probabilistic assignments, which is also consistent with our intuition. In this swapped prediction manner, cells with similar representations will get close to the same clustering prototype and far away from other prototypes; hence, cell representations will be more clustering‐friendly.

Same as instance contrastive learning, the swapped

prediction step is also conducted on �ð1Þ �ð2Þ� �N $\left\{ \stackrel { \sim } { \pmb { h } } _ { i } ^ { ( 1 ) } , \stackrel { \sim } { \pmb { h } } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N }$ . In 1 order to obtain cell type assignments, we initialize $\kappa$ clustering prototypes:

$$
\mathbf {C} = \left(\boldsymbol {c} _ {1}, \boldsymbol {c} _ {2}, \dots , \boldsymbol {c} _ {K}\right) ^ {\top}, \boldsymbol {c} _ {j} \in \mathbb {R} ^ {t}, j = 1, 2, \dots , K, \tag {8}
$$

where $\pmb { c } _ { j }$ is the $j .$ ‐th clustering prototype, characterized as a vector of network parameters. t is the dimension of the projected feature space.

We can then obtain cell type assignment $\pmb { p } _ { i } ^ { ( k ) }$ calculated by prototypes C and the deep feature $\pmb { h } _ { i } ^ { ( k ) }$ . For the paired positive samples, the assignments are:

$$
\boldsymbol {p} _ {i} ^ {(1)} = \operatorname {s o f t m a x} \left(\frac {\boldsymbol {C} \cdot g _ {\theta_ {2}} \left(f _ {\theta_ {1}} \left(\tilde {\boldsymbol {x}} _ {i} ^ {(1)}\right)\right)}{\tau_ {s}}\right), \tag {9}
$$

$$
\boldsymbol {p} _ {i} ^ {(2)} = \operatorname {s o f t m a x} \left(\frac {\boldsymbol {C} \cdot g _ {\theta_ {2}} \left(f _ {\theta_ {1}} \left(\tilde {\boldsymbol {x}} _ {i} ^ {(2)}\right)\right)}{\tau_ {s}}\right), \tag {10}
$$

where $\tau _ { s }$ is the temperature parameter used to smooth the soft labels. The softmax function is used to output label probabilities.

Notably, in order to prevent model collapse during the training phase, we do not use label pairs $\left\{ \widetilde { \pmb { p } } _ { i } ^ { ( 1 ) } , \widetilde { \pmb { p } } _ { i } ^ { ( 2 ) } \right\} _ { i = } ^ { N }$ �ð1Þ �ð2Þ� �N to conduct swapped prediction. Instead, we utilize the Sinkhorn–Knopp algorithm [45] to process the label pairs $\left\{ \widetilde { \pmb { p } } _ { i } ^ { ( 1 ) } , \widetilde { \pmb { p } } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N }$ �ð1Þ �ð2Þ� �N and obtain the optimal i¼1 matching probabilities denoted as $\left\{ \widetilde { \pmb q } _ { i } ^ { ( 1 ) } , \widetilde { \pmb q } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N } .$ i=1 These optimal matching probabilities are then integrated into the training process [23] in a swapped pre-$\left\{ \widetilde { \pmb { p } } _ { i } ^ { ( 1 ) } , \widetilde { \pmb { p } } _ { i } ^ { ( 2 ) } \right\} _ { i = 1 } ^ { N }$ �ð1Þ �ð2Þ� �N diction manner with . Hence, we obtain i=1 the swapped prediction loss:

$$
\mathcal {L} _ {s w} = - \sum_ {i = 1} ^ {N} \sum_ {j = 1} ^ {K} \left(q _ {i j} ^ {(1)} \log p _ {i j} ^ {(2)} + q _ {i j} ^ {(2)} \log p _ {i j} ^ {(1)}\right). \tag {11}
$$

The network parameters $\theta _ { 1 } , \theta _ { 2 }$ and C are then updated through back propagation.

# 4.5 | scSCC

We finally elaborate the entire workflow of scSCC. For the given preprocessed expression matrix X,

$$
\mathbf {X} = \left(\mathbf {x} _ {1}, \mathbf {x} _ {2}, \dots , \mathbf {x} _ {m}\right) ^ {\top}, \mathbf {x} _ {i} \in \mathbb {R} ^ {n}, i = 1, 2, \dots , m. \tag {12}
$$

We then feed X to the neural network to obtain cell representations and deep features, and the whole forward propagation process is summarized as follows:

$$
\left\{ \begin{array}{l} \tilde {\mathbf {X}} ^ {(k)} = \mathcal {C} ^ {(k)} (\mathbf {X}), \\ \mathbf {Z} ^ {(k)} = f _ {\theta_ {1}} \left(\tilde {\mathbf {X}} ^ {(k)}\right), \\ \mathbf {H} ^ {(k)} = g _ {\theta_ {2}} \left(\mathbf {Z} ^ {(k)}\right), \\ \mathbf {P} ^ {(k)} = \operatorname {s o f t m a x} \left(\mathbf {H} ^ {(k)} \mathbf {C} ^ {\top} / \tau_ {s}\right), \\ \mathbf {Q} ^ {(k)} = \operatorname {S i n k h o r n} \left(\mathbf {H} ^ {(k)} \mathbf {C} ^ {\top}\right), \end{array} \right. \tag {13}
$$

where $k = 1 , 2$ denotes different vision of augmented data and Sinkhorn $( \cdot )$ denotes the Sinkhorn algorithm.

We can then obtain the swapped prediction loss $\mathcal { L } _ { s w }$ and the InfoNCE loss $\mathcal { L } _ { i n s }$ through swapped prediction module and instance contrastive learning module, respectively. By combining the two aforementioned losses, we arrive at the overall network loss,

$$
\mathcal {L} = \mathcal {L} _ {s w} + \kappa \mathcal {L} _ {i n s}, \tag {14}
$$

where $\kappa$ is a hyperparameter to make a trade‐off between $\mathcal { L } _ { s w }$ and $\mathcal { L } _ { i n s }$ . We set $\kappa = 0 . 0 1$ by default and change $\kappa = 1$ when the number of cells exceeds 10,000, and the discussion of $\kappa$ is shown in Tables S5 and S6. The temperature parameters of $\mathcal { L } _ { s w }$ and $\mathcal { L } _ { i n s }$ are discussed in Figure S12, and we set $\tau _ { i } = \tau _ { s } = 0 . 1$ as default based on the overall performance across 10 datasets. The default setting of the noise ratio was $\alpha = 0 . 1$ . As discussed in Figure S8, we recommend to select $\alpha$ in ½0:01; 0:1�. The network parameters $\theta _ { 1 } , \theta _ { 2 }$ and C are ultimately updated via back propagation, and the whole algorithm is illustrated in Algorithm 1.

During the training phase, we first apply Equation (14) to conduct a pretraining phase, and then utilize the swapped prediction loss $\mathcal { L } _ { s w }$ to refine the representations and the prototypes, which can be intuitively understood as we first extract disentangled representations with clustering information amplified and then refine the clustering structure to help the prototypes to distinguish hard negative samples. In order to fully leverage the labels S predicted by prototypes, we employ the K‐means algorithm to obtain pseudo labels S and combine S and S to make an early stopping for the neural network. When the ARI value between S and S is larger than the preset threshold tol, the training phase meets the early stopping condition. After the network has been trained, we employ the K‐ means algorithm to the cell representations $\pmb { Z } \in \mathbb { R } ^ { m \times d }$ obtained by the neural network and consequently obtain the cell type assignment array $\pmb { S } \in \{ 1 , 2 , \cdots , K \} ^ { m }$ .

# Algorithm 1. The algorithm of scSCC

Input: Raw expression matrix $\mathbf { x } _ { \mathit { x a w } }$ ; number of cell types K; temperature parameters $\tau _ { s }$ ; $\tau _ { \dot { \perp } }$ ; mask probability $p _ { m }$ ; noise weight $\alpha$ ; weight of InfoNCE loss κ; batch size N; pretraining epochs $n _ { p x e }$ ; fine-tuning epochs $n _ { e }$ ; initialized parameters $\theta _ { 1 }$ ; $\theta _ { 2 }$ ; initialized prototypes C; threshold tol.

Output: cell embedding matrix Z; cell type assignment $S$ .

1: preprocess $\mathbf{X}_{\text{raw}}$ to $\mathbf{X}_i$ and initialize $\mathrm{ARI}_{\text{max}} = -1$ 2: for epoch $= 1$ to $n_{e}$ do  
3: for $\mathbf{x}_i \in$ batch do  
4: $\tilde{\mathbf{x}}_i^{(1)} = \mathbf{m}_1 \odot \mathbf{x}_i + \alpha \cdot \boldsymbol{\varepsilon}_1$ 5: $\tilde{\mathbf{x}}_i^{(2)} = \mathbf{m}_2 \odot \mathbf{x}_i + \alpha \cdot \boldsymbol{\varepsilon}_2$ 6: calculate embeddings and cell type assignments by  
7: $\mathbf{z}_i^{(1)} = f_{\theta_1}(\tilde{\mathbf{x}}_i^{(1)}), \mathbf{z}_i^{(2)} = f_{\theta_1}(\tilde{\mathbf{x}}_i^{(2)})$ 8: $\mathbf{h}_i^{(1)} = g_{\theta_2}(\mathbf{z}_i^{(1)}), \mathbf{h}_i^{(2)} = g_{\theta_2}(\mathbf{z}_i^{(2)})$

9: $\pmb{q}_i^{(1)} = \mathrm{sinkhorn}\big(\pmb {C}\cdot \pmb{h}_i^{(1)}\big),$ $\pmb{p}_{i}^{(1)} = \mathrm{softmax}\Big(\pmb {C}\cdot \pmb{h}_{i}^{(1)} / \tau_{s}\Big)$ 10: $q_{i}^{(2)} = \mathrm{sinkhorn}\big(\mathbf{C}\cdot \mathbf{h}_{i}^{(2)}\big),$ $\pmb{p}_{i}^{(2)} = \mathrm{softmax}\Big(\pmb {C}\cdot \pmb{h}_{i}^{(2)} / \tau_{s}\Big)$ 11: calculate $\mathcal{L}_{sw}$ by (11)   
12: if epoch $>n_{pre}$ then   
13: $\mathcal{L}_{ins} = 0$ 14: else   
15: calculate $\mathcal{L}_{ins}$ by (5)   
16: end if   
17: calculate total loss by (14) and update parameters $\theta_{1},\theta_{2}$ and C   
18: if epoch $>n_{pre}$ then   
19: calculate cell type assignments S and S by K-means and prototypes respectively   
20: calculate ARIcur between S and S   
21: update ARImax $= \max (\mathrm{ARI}_{\mathrm{max}},\mathrm{ARI}_{\mathrm{cur}})$ and check early stopping condition   
22: end if   
23: end for   
24: end for   
25: obtain ultimate cell embedding matrix Z

# 4.6 | Benchmark datasets and methods

We use 10 publicly available datasets with annotated cell type labels to test performance of scSCC and specific information is shown in Table 1. These 10 datasets include three human datasets, six mouse datasets, and one turtle dataset. For convenience, we utilize author’s name to refer to the specific dataset, and then these datasets are referred to as Muraro [31], Adam [32], Young [33], Baron [34], Macosko [35], Tosches [36], Bach [37], Trachea [38], Lung [38] and Spleen [38]. Here we use organ names to refer to the last three datasets since they were developed by the same author. These datasets come from different platforms and cell numbers vary from 1,350 to 27,499, and hence can provide a comprehensive reflection of the performance of scSCC. Notably, as for Macosko dataset, we use the expression data filtered by scDCC [46] to conduct the experiment. The annotation methods and the accessions of these datasets are described in Table S7.

We compare scSCC with seven clustering algorithms developed for scRNA‐seq data based on the citation number and the network architecture, including Seurat [8], CIDR [9], SIMLR [21], scziDesk [14], graph‐sc [20], contrastive‐sc [25], and scNAME [27]. Seurat, CIDR, and SIMLR are traditional methods, and here traditional methods refer to methods without neural networks. scziDesk is a ZINB autoencoder‐based clustering

method and graph‐sc is a GNN‐based method; here, we utilize these two methods to provide a comprehensive comparison with our contrastive‐learning‐based method scSCC since they were implemented by different neural network architectures. In addition, we also compare scSCC with two other contrastive‐learning‐based clustering methods contrastive‐sc and scNAME to exhibit the satisfactory clustering performance of scSCC. Specifically, contrastive‐sc is a contrastive learning method motivated by SimCLR [21] and scNAME is a combination method of contrastive learning and ZINB autoencoder. All these benchmark methods are available in their original papers.

# 4.7 | Evaluation metrics

We select ARI [39], NMI [40], SC [42], and DBi [43] to measure the clustering results. ARI and NMI are calculated using the predicted labels and the ground‐ truth labels, as formulated in Equations (15) and (16).

ARI

$$
= \frac {\binom {n} {2} (a + d) - [ (a + b) (a + c) + (c + d) (b + d) ]}{\binom {n} {2} ^ {2} - [ (a + b) (a + c) + (c + d) (b + d) ]}, \tag {15}
$$

$$
N M I = \frac {- 2 \sum_ {p = 1} ^ {C _ {U}} \sum_ {q = 1} ^ {C _ {V}} \left| U _ {p} \cap V _ {q} \right| \log \frac {n \left| U _ {p} \cap V _ {q} \right|}{\left| U _ {p} \right| \cdot \left| V _ {q} \right|}}{\sum_ {p = 1} ^ {C _ {U}} \left| U _ {p} \right| \log \frac {\left| U _ {p} \right|}{n} + \sum_ {q = 1} ^ {C _ {V}} \left| V _ {q} \right| \log \frac {\left| V _ {q} \right|}{n}}, \tag {16}
$$

where a is the number of sample pairs assigned to the same category in $U$ and V, b is the number of sample pairs assigned to the same category in $U$ but differ in $V ,$ , c is the number of sample pairs assigned to the same category in V but differ in U, d is the number of sample pairs assigned to different categories in $V$ and U, $U _ { p }$ consists of samples assigned to category $p$ in U, Vq consists of samples assigned to category $q$ in V, $\left| U _ { p } \right|$ denotes the cardinality of $U _ { p }$ , and $n$ is total number of samples.

Both metrics are widely used to evaluate category consistency between two assignment vectors $U$ and V. ARI values in $[ - 1 , 1 ]$ , and higher score implies better clustering result. NMI values in ½0; 1�, and score closer to one means a better result.

SC and DBi are calculated by cell representations and the predicted labels. For the cell representations Z and a separation $\{ C _ { 1 } , C _ { 2 } , \cdots , C _ { K } \}$ with $\kappa$ clusters, the SC and DBi are calculated by Equations (17) and (18), respectively.

$$
\mathbf {S C} = \frac {1}{m} \sum_ {I = 1} ^ {K} \sum_ {\boldsymbol {x} _ {i} \in C _ {I}} \frac {\min  _ {J \neq I | \overline {{C _ {J}} |}} \frac {1}{\sum_ {\boldsymbol {x} _ {j} \in C _ {J}}} d (\boldsymbol {x} _ {i} , \boldsymbol {x} _ {j}) - \frac {1}{| C _ {I} | - 1} \sum_ {\boldsymbol {x} _ {j} \in C _ {I}} d (\boldsymbol {x} _ {i} , \boldsymbol {x} _ {j})}{\max  \left(\frac {1}{| C _ {I} | - 1} \sum_ {\boldsymbol {x} _ {j} \in C _ {I}} d (\boldsymbol {x} _ {i} , \boldsymbol {x} _ {j}) , \min  _ {J \neq I | \overline {{C _ {J}} |}} \frac {1}{\sum_ {\boldsymbol {x} _ {j} \in C _ {J}}} d (\boldsymbol {x} _ {i} , \boldsymbol {x} _ {j})\right)}, \tag {17}
$$

$$
D B i = \frac {1}{K} \sum_ {I = 1} ^ {K} \max  _ {J \neq I} \left(\frac {\frac {1}{\left| C _ {I} \right|} \sum_ {\boldsymbol {x} _ {i} \in C _ {I}} d (\boldsymbol {x} _ {i} , \boldsymbol {c} _ {I}) + \frac {1}{\left| C _ {J} \right|} \sum_ {\boldsymbol {x} _ {i} \in C _ {J}} d (\boldsymbol {x} _ {i} , \boldsymbol {c} _ {J})}{d (\boldsymbol {c} _ {I} , \boldsymbol {c} _ {J})}\right), \tag {18}
$$

where $| C _ { I } |$ represents the cell number of cluster $C _ { I }$ , $\pmb { c } _ { I } = \frac { 1 } { | C _ { I } | } \sum _ { \pmb { x } _ { i } \in C _ { I } } \pmb { x } _ { i }$ is the centroid of cluster $C _ { I }$ , and $d ( \cdot , \cdot )$ denotes the Euclidean distance function.

Both SC and DBi are used to evaluate clustering performance. SC ranges in $[ - 1 , 1 ]$ , where a value closer to one indicates more comprehensive clustering performance. DBi ranges in $[ 0 , + \infty )$ , where a value closer to zero indicates more satisfactory clustering performance.

# AUTHOR CONTRIBUTIONS

Xiang Wang: Data curation; methodology; formal analysis; visualization; writing‐original draft preparation. Sansheng Yang: Data curation; validation; visualization. Hongwei Li: Conceptualization; funding acquisition; supervision; writing‐review and editing.

# ACKNOWLEDGMENTS

This work was supported in part by the National Natural Science Foundation of China under Grant Numbers 42374174 and 42274172.

# CONFLICT OF INTEREST STATEMENT

The authors Xiang Wang, Sansheng Yang, and Hongwei Li declare that they have no conflicts of interest.

# ETHICS STATEMENT

This article does not contain any studies with human or animal materials performed by any of the authors.

# DATA AVAILABILITY STATEMENT

The source codes are available at the GitHub website (EnchantedJoy/scSCC).

# REFERENCES

[1] Haas BJ, Zody MC. Advancing RNA‐seq analysis. Nat Biotechnol. 2010;28(5):421–3.   
[2] Saliba AE, Westermann AJ, Gorski SA, Vogel J. Single‐cell RNA‐seq: advances and future challenges. Nucleic Acids Res. 2014;42(14):8845–60.   
[3] Conesa A, Madrigal P, Tarazona S, Gomez‐Cabrero D, Cervera A, McPherson A, et al. A survey of best practices for RNA‐seq data analysis. Genome Biol. 2016;17(1):1–19.   
[4] Bellman R. Dynamic programming. Science. 1966;153(3731): 34–7.   
[5] Pearson KLIII. On lines and planes of closest fit to systems of points in space. London, Edinburgh Dublin Phil Mag J Sci. 1901; 2(11):559–72.

[6] Lloyd S. Least squares quantization in PCM. IEEE Trans Inf Theor. 1982;28(2):129–37.   
[7] Blondel VD, Guillaume JL, Lambiotte R, Lefebvre E. Fast unfolding of communities in large networks. J Stat Mech Theor Exp. 2008;2008(10):P10008.   
[8] Stuart T, Butler A, Hoffman P, Hafemeister C, Papalexi E, Mauck WM, III, et al. Comprehensive integration of single‐cell data. Cell. 2019;177(7):1888–902.   
[9] Lin P, Troup M, Ho JW. CIDR: ultrafast and accurate clustering through imputation for single‐cell RNA‐seq data. Genome Biol. 2017;18(1):1–11.   
[10] Johnson SC. Hierarchical clustering schemes. Psychometrika. 1967;32(3):241–54.   
[11] Wang B, Zhu J, Pierson E, Ramazzotti D, Batzoglou S. Visualization and analysis of single‐cell RNA‐seq data by kernel‐ based similarity learning. Nat Methods. 2017;14(4):414–6.   
[12] Von Luxburg U. A tutorial on spectral clustering. Stat Comput. 2007;17(4):395–416.   
[13] Eraslan G, Simon LM, Mircea M, Mueller NS, Theis FJ. Single‐ cell RNA‐seq denoising using a deep count autoencoder. Nat Commun. 2019;10(1):1–14.   
[14] Chen L, Wang W, Zhai Y, Deng M. Deep soft K‐means clustering with self‐training for single‐cell RNA sequence data. NAR Genomics and Bioinformatics. 2020;2(2):lqaa039.   
[15] Bezdek JC, Ehrlich R, Full W. FCM: the fuzzy c‐means clustering algorithm. Comput Geosci. 1984;10(2‐3):191–203.   
[16] Xie J, Girshick R, Farhadi A. Unsupervised deep embedding for clustering analysis. In: International conference on machine learning. New York: PMLR; 2016. p. 478–87.   
[17] He X, Qian K, Wang Z, Zeng S, Li H, Li WV. scAce: an adaptive embedding and clustering method for single‐cell gene expression data. Bioinformatics. 2023;39(9):btad546.   
[18] Zhou J, Cui G, Hu S, Zhang Z, Yang C, Liu Z, et al. Graph neural networks: a review of methods and applications. AI Open. 2020;1(1):57–81.   
[19] Wu Z, Pan S, Chen F, Long G, Zhang C, Yu PS. A comprehensive survey on graph neural networks. IEEE Transact Neural Networks Learn Syst. 2020;32(1):4–24.   
[20] Ciortan M, Defrance M. GNN‐based embedding for clustering scRNA‐seq data. Bioinformatics. 2022;38(4):1037–44.   
[21] Chen T, Kornblith S, Norouzi M, Hinton G. A simple framework for contrastive learning of visual representations. In: International conference on machine learning. New York: PMLR; 2020. p. 1597–607.   
[22] He K, Fan H, Wu Y, et al. Momentum contrast for unsupervised visual representation learning. In: Proceedings of the IEEE/ CVF conference on computer vision and pattern recognition. Piscataway: IEEE; 2020. p. 9729–38.   
[23] Caron M, Misra I, Mairal J, et al. Unsupervised learning of visual features by contrasting cluster assignments. Adv Neural Inf Process Syst. 2020;33(1):9912–24.   
[24] Han W, Cheng Y, Chen J, Zhong H, Hu Z, Chen S, et al. Self‐ supervised contrastive learning for integrative single cell RNA‐ seq data analysis. Briefings Bioinf. 2022;23(5):bbac377.   
[25] Ciortan M, Defrance M. Contrastive self‐supervised clustering of scRNA‐seq data. BMC Bioinf. 2021;22(1):280.   
[26] Oord A, Li Y, Vinyals O. Representation learning with contrastive predictive coding. 2018. Preprint at arXiv:180703748.   
[27] Wan H, Chen L, Deng M. scNAME: neighborhood contrastive clustering with ancillary mask estimation for scRNA‐seq data. Bioinformatics. 2022;38(6):1575–83.   
[28] Lee J, Kim S, Hyun D, Lee N, Kim Y, Park C. Deep single‐cell RNA‐seq data clustering with graph prototypical contrastive learning. Bioinformatics. 2023;39(6):btad342.   
[29] Du L, Han R, Liu B, Wang Y, Li J. ScCCL: single‐cell data clustering based on self‐supervised contrastive learning. IEEE ACM Trans Comput Biol Bioinf. 2023;20(3):2233–41.   
[30] Van der Maaten L, Hinton G. Visualizing data using t‐SNE. J Mach Learn Res. 2008;9(11):2579–605.

[31] Muraro MJ, Dharmadhikari G, Grü nD, Groen N, Dielen T, Jansen E, et al. A single‐cell transcriptome atlas of the human pancreas. Cell Systems. 2016;3(4):385–94.   
[32] Adam M, Potter AS, Potter SS. Psychrophilic proteases dramatically reduce single‐cell RNA‐seq artifacts: a molecular atlas of kidney development. Development. 2017;144(19): 3625–32.   
[33] Young MD, Mitchell TJ, Vieira Braga FA, Tran MGB, Stewart BJ, Ferdinand JR, et al. Single‐cell transcriptomes from human kidneys reveal the cellular identity of renal tumors. Science. 2018; 361(6402):594–9.   
[34] Baron M, Veres A, Wolock SL, Faust A, Gaujoux R, Vetere A, et al. A single‐cell transcriptomic map of the human and mouse pancreas reveals inter‐ and intra‐cell population structure. Cell Systems. 2016;3(4):346–60.   
[35] Macosko EZ, Basu A, Satija R, Nemesh J, Shekhar K, Goldman M, et al. Highly parallel genome‐wide expression profiling of individual cells using nanoliter droplets. Cell. 2015;161(5): 1202–14.   
[36] Tosches MA, Yamawaki TM, Naumann RK, Jacobi AA, Tushev G, Laurent G. Evolution of pallium, hippocampus, and cortical cell types revealed by single‐cell transcriptomics in reptiles. Science. 2018;360(6391):881–8.   
[37] Bach K, Pensa S, Grzelak M, Hadfield J, Adams DJ, Marioni JC, et al. Differentiation dynamics of mammary epithelial cells revealed by single‐cell RNA sequencing. Nat Commun. 2017; 8(1):1–11.   
[38] Organ collection and processing, Library preparation and sequencing, Computational data analysis, Schaum N, Karkanias J, Neff NF, et al. Single‐cell transcriptomics of 20 mouse organs creates a Tabula Muris. Nature. 2018;562(1):367–72.   
[39] Hubert L, Arabie P. Comparing partitions. J Classif. 1985;2(1): 193–218.   
[40] Strehl A, Ghosh J. Cluster ensembles—a knowledge reuse framework for combining multiple partitions. J Mach Learn Res. 2002;3:583–617.   
[41] Li T, Qian K, Wang X, Li WV, Li H. scBiG for representation learning of single‐cell gene expression data based on bipartite graph embedding. NAR Genomics and Bioinformatics. 2024; 6(1):280.   
[42] Rousseeuw PJ. Silhouettes: a graphical aid to the interpretation and validation of cluster analysis. J Comput Appl Math. 1987; 20:53–65.   
[43] Davies DL, Bouldin DW. A cluster separation measure. IEEE Trans Pattern Anal Mach Intell. 1979;1(2):224–7.   
[44] Wolf FA, Angerer P, Theis FJ. SCANPY: large‐scale single‐cell gene expression data analysis. Genome Biol. 2018;19:1–5.   
[45] Knight PA. The Sinkhorn–Knopp algorithm: convergence and applications. SIAM J Matrix Anal Appl. 2008;30(1):261–75.   
[46] Tian T, Zhang J, Lin X, Wei Z, Hakonarson H. Model‐based deep embedding for constrained clustering analysis of single cell RNA‐seq data. Nat Commun. 2021;12(1):1873.

# SUPPORTING INFORMATION

Additional supporting information can be found online in the Supporting Information section at the end of this article.

How to cite this article: Wang X, Yang S, Li H. scSCC: A swapped contrastive learning‐based clustering method for single‐cell gene expression data. Quantitative Biology. 2025;e85. https://doi. org/10.1002/qub2.85