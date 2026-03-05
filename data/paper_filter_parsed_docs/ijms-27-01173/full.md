Article

# scIRT: Imputation and Dimensionality Reduction for Single-Cell RNA-Seq Data by Combining NMF with SMOTE

Yunwen Mou $\textcircled{1}$ , Shuchao Li and Guoli Ji *

Department of Automation, Xiamen University, Xiamen 361005, China; monyunweng@stu.xmu.edu.cn (Y.M.); sclee@stu.xmu.edu.cn (S.L.)

* Correspondence: glji@xmu.edu.cn

# Abstract

The establishment and development of single-cell RNA-sequencing (scRNA-seq) technology has accelerated the analysis of cell genome characteristics down to the single-cell level. Despite the rapid development of scRNA-seq technology, we cannot obtain a complete gene expression matrix in the biological experiments, and the scRNA-seq data obtained from experiments also have a high dropout rate. Unfortunately, gene expression analysis and clustering tools require a complete matrix of gene expression values for classification or clustering calculations. Most imputation methods focus on the impact of the imputed high-dimensional expression matrix on clustering and cannot obtain the low-dimensional representation matrix, which may have an even better guiding effect on clustering. To this end, we designed an iterative imputation pipeline called scIRT to estimate dropout events for scRNA-seq and achieve dimensionality reduction simultaneously by combining the synthetic minority over-sampling technique (SMOTE) and non-negative matrix factorization (NMF). The adaptation of SMOTE effectively imputes missing data, while NMF performs dimensionality reduction and feature extraction on high-dimensional data. Using several scRNA-seq datasets, we demonstrated that this new approach achieved better and more robust performance than the existing approaches. We also compared the different effects of the imputed matrix and the low-dimensional representation matrix on clustering. ScIRT is a tool that can be used to preprocess scRNA-seq data. It can effectively recover missing data from scRNA-seq to facilitate downstream analyses such as cell type clustering and visualization.

Keywords: single-cell RNA-seq data; dropout; NMF; SMOTE; clustering

![](images/90000f9941be657690d7fefdc49f05b81351635afb1c6fcbab4c6e14c6a7c057.jpg)

Check for updates

Academic Editor: Apostolos Zaravinos

Received: 31 October 2025

Revised: 10 January 2026

Accepted: 12 January 2026

Published: 23 January 2026

Copyright: $\textcircled { \scriptsize { \mathrm { ~ C ~ } } 2 0 2 6 }$ by the authors.

Licensee MDPI, Basel, Switzerland.

This article is an open access article

distributed under the terms and

conditions of the Creative Commons

Attribution (CC BY) license.

# 1. Introduction

Single-cell RNA sequencing (scRNA-seq) is rapidly becoming an efficient and robust tool for analyzing the genome-scale transcription from a single cell and capturing cell-to-cell variability within the cell transcriptome [1]. With the continuous advancement of the latest technology, a large number of different scRNA-seq datasets are being generated, which can be used to hierarchically cluster cells [2], determine cell types and states [3], reconstruct the developmental trajectory of cells [4], and identify the key genes involved in the cell life cycle [5]. A large amount of scRNA-seq data makes it possible to analyze the diverse and heterogeneous structure of cells. However, due to the low efficiency of mRNA capture, scRNA-seq technology suffers from biological noise during the transcription process [6]. Although great progress has been made in the field of single-cell sequencing analysis, we still face many challenges in this field, one of which is the so-called ‘dropout’ event. The

‘dropout’ phenomenon refers to the extremely high variability of the single-cell expression profile of the gene in the process of transcription and the loss of a large proportion of the data in the expression matrix (typically $8 0 \%$ and the limit reaches $9 5 \%$ ), which hinders the reliability of gene expression, especially for the low or moderate expression in different cells, resulting in an extremely sparse gene-cell expression matrix and hindering downstream biological analysis [7]. Therefore, there is an urgent need to develop new approaches to modify the expression level of genes in scRNA-seq data.

To estimate the missing values in the scRNA-seq data, a large number of approaches have been proposed. MAGIC [8] is the first approach to impute missing data from scRNAseq at the single-cell level. It is a Markov affinity method based on the thermal diffusion view that estimates unobserved expression events by pooling data for each gene in similar cells. ScImpute [9] estimates the dropout event of each gene in the sample through a mixed model. More advanced than MAGIC, scImpute can identify the authenticity of missing values by distinguishing which zeros are missing values and which zeros are true values. Unlike MAGIC and scImpute, SAVER [10] uses the Bayesian method to recover the true expression level of the gene in the same cell, using the binomial distribution to replace the original gene expression. The advantage of SAVER over MAGIC and scImpute is that it provides a measure of uncertainty for the recovery of missing values in scRNAseq data. Both MAGIC and SAVER changed the global gene expression level, including genes that are not affected by the dropout event, so global adjustment can introduce new errors into the data. There are several approaches to reducing errors by clustering similar cells. For example, drImpute [11] uses different cell clustering results to perform multiple imputations, and then averages the results of multiple imputations to achieve the best result. However, the above methods only perform imputation on scRNA-seq data and cannot conduct dimensionality reduction analysis on the imputed scRNA-seq data simultaneously.

In recent years, with the widespread application of artificial intelligence, machine learning technology has also made great progress. In particular, machine learning techniques have been widely used in biological research. As a common method for data analysis and preprocessing in the field of machine learning, matrix factorization is mainly used for dimensionality reduction, feature extraction and fusion of multidimensional datasets. The most prominent approaches include principal component analysis (PCA) [12], singular value decomposition (SVD) [13], and independent component analysis (ICA) [14], which have been successfully applied in a variety of fields such as transcriptomics [15], proteomics [16], and metabolomics [17,18]. The non-negative matrix factorization (NMF) algorithm [19] is a matrix factorization method with the constraint that all elements in the matrix are non-negative. On the one hand, many large-scale data analysis methods in scientific research need to be effectively processed in the form of a matrix, and the NMF idea provides a new way to process large-scale data. On the other hand, compared with some traditional algorithms, the NMF algorithm has many advantages such as ease of implementation, interpretability of decomposition forms and decomposition results, and less storage space. As NMF is an excellent matrix factorization approach, there are some approaches that use it as a base method to construct imputation schemes for missing values. For example, netNMF-sc [20] uses network regularized non-negative matrix factorization to decompose the expression matrix into two low-dimensional matrices, the cell matrix and the gene matrix. Network regularization allows the two genes connected in the network to have similar expression in the low-dimensional gene matrix, leading to the recovery of missing data in the expression matrix. The CMF [21] method is based on the theory of NMF, and also takes into account cell and gene similarities for the recovery of missing values. Except for a few methods, although NMF-based imputation methods can obtain the

low-dimensional representation of samples, they often pay more attention to the clustering analysis results of the imputed high-dimensional data.

In this study, we present scIRT, a strategy for estimating gene expression loss in scRNA-seq data. Our approach is similar to the image reconstruction method in computer vision, which is mainly based on NMF, starting from the raw single-line image, stepwise detailed imputation and finally obtaining a complete image (Figure 1a). Similarly, we have adapted and applied the original image reconstruction algorithm to gene expression data, completing a stepwise imputation of missing values to obtain complete scRNA-seq data (Figure 1b). Our method is based on the original framework of scHinter [22], which is mainly based on the principle of synthetic minority over-sampling technique (SMOTE) [23], and new constraints are added to each layer of the framework to achieve better convergence results. The advantage of scHinter is that it uses a comprehensive integrated distance measure of multiple distance measures, uses SMOTE for random multi-imputation, and performs random multi-imputation in a multi-layer framework to increase the stability and reliability of the imputation. The distinctive feature of our method is that we have added feature extraction and dimensionality reduction based on scHinter, combining SMOTE and NMF to perform missing data imputation jointly. We have demonstrated the ability of scIRT to recover biological signals on a wide range of scRNA-seq datasets with different sample sizes. The comparative results demonstrate the efficacy of scIRT in the recovery of missing values in datasets. Furthermore, the use of scIRT has been demonstrated to enhance the precision of cell type classification in biological sample data. As a standardized pre-processing instrument, the scIRT provides a flexible and robust approach and can be integrated into a pipeline of other analysis tools for downstream discussion and analysis of scRNA-seq data.

![](images/ce105a4f6fc7d4edef0b5dc66a277aaf5285641126d6e35d056bb5ed5132d946.jpg)  
Figure 1. (a) An image reconstruction algorithm restores the original information of the image by iteratively adjusting the image matrix. The details in the image are gradually restored, and eventually a complete, detail-rich image is formed. (b) A similar strategy can also be used to impute the scRNAseq expression matrix. ScIRT can reconstruct the scRNA-seq gene expression matrix with missing expression values.

# 2. Results

# 2.1. Overview of scIRT

The scIRT framework comprises two modules (Figure 2): a data imputation module based on the SMOTE principle, and a matrix decomposition and multi-iterative reconstruction module based on NMF. The scIRT framework stands out due to its high level of integration and convenience, with each module operating independently and interconnected. The input matrix is the gene expression matrix, with the rows representing

genes and the columns representing cell samples. The output matrices are the imputed high-dimensional expression matrix and low-dimensional representation matrix of samples for downstream analyses such as cell sample clustering.

![](images/9a77a7fbaaf71df8a715ca124228d19244348915ebaae7ccfed7152733113b8a.jpg)  
Figure 2. Overview of the workflow for single-cell RNA-seq imputation and cell clustering. These steps include: (1) data imputation based on SMOTE, (2) matrix decomposition based on NMF, (3) using the scIRT tool to output high-dimensional expression matrix and low-dimensional representation matrix for cell clustering analysis as well as other downstream analyses.

The random imputation module employs the SMOTE oversampling method, utilizing the probability density function to assign weights to each layer of cells based on distance. Furthermore, random imputation is performed within a hierarchical framework, whereby cells are progressively assigned greater weights for imputation in a multi-layer manner.

Following imputation, the relevant constraints are added to each layer. These are added by means of matrix decomposition and reconstruction based on NMF, with the aim of making the imputation results of each layer converge. Then, iterative calculations are performed layer by layer. In the current domain, a convergent optimal imputation result is obtained. The estimated expression matrix of scIRT can be used as input to many other scRNA-seq tools for downstream analysis, such as visualization and cell type clustering.

# 2.2. Use scIRT for Dropout Imputation

A ScIRT is a hierarchical framework based on SMOTE random imputation and NMF matrix decomposition. It performs multi-level imputation iterations through stepwise weighting and uses a given cell to impute more similar cells. The Patel-gl dataset [24] is used as an example to illustrate the hierarchical dynamic imputation process. We used the t-SNE visualization technique [25] to show the difference in the number of cells in the gene expression matrix.

In Figure 3, the initial analysis of the raw data indicated that the cell types were not distinguishable. However, as the number of iterations increased, the different cell types became more clearly defined. Following each random iteration, the differences within the classes became less pronounced, while the separation between the classes increased. After six rounds of imputation, the cells of different types were clearly distinguishable.

![](images/510f4df9b0e712b111643aea92cab06f905335264a0f6cd3555b0e65eaf4da0e.jpg)  
Figure 3. Imputation of data using the hierarchical dynamic scIRT approach. The number of layers is set to 6 according to the average number of cells in the datasets. T-SNE visualization of the original gene-cell expression matrix, and the difference between the cell populations after each round of imputation.

In the 3D mode, an increase in the number of iterations leads to an increase in the detection of different cell types (Figure 4). In the spatial domain, it is evident that after each random iteration, the intra-class difference decreases and the inter-class difference increases. Following a six-layer imputation calculation, cells of different types are distinctly separated. The dynamic representation of the data in the spatial domain facilitates a more detailed observation of the data aggregation method of each layer.

![](images/565c8de4af10d6095139d3db388fde63b677ba99f35007db4d1d52ecd543b9c7.jpg)  
Figure 4. Layered dynamic representation of the imputed data from the scIRT approach using a 3-dimensional model.

As shown in Figures 3 and 4, we use the true labels to classify and label cells, and we can clearly see the dynamic effects of hierarchical clustering of cells in different modes.

# 2.3. ScIRT Optimizes Cell Clustering in High-Dimensional Space

Data from Patel-gl was used to validate the imputation performance of each tool, which contains 430 cells of 5 types with a relatively uniform distribution of cell types. We used t-SNE’s dimensionality reduction visualization to analyze the estimated matrix after each tool imputed the data to reflect the differences between cell populations. In a two-dimensional scatter plot, scIRT can better separate different cell types, and the different types are more discrete (Figure 5). It can be seen more intuitively that each tool can gradually group the original scattered points into the form of clusters and clusters, which is more convenient for analysis and use. In comparison with other independent tools, scIRT has been demonstrated to exhibit superior separation effects for diverse cell types in dimensionality reduction visualization images. In summary, the application of scIRT to transform raw data into a more hierarchical format serves to enhance its suitability as a source of input for subsequent analysis.

![](images/7557feaf2f14a42fba08292cf825c584b73507295cecbd618d1a7240e326a4d8.jpg)

![](images/54dba61fe1b036c8384c78ac3d052a11c168ec80e7ee26ae45e342c30ab3516c.jpg)  
tsne1

![](images/889d4dae981c6c1f5e901b39410b322d504153347fcf65dd99cf02b44d8ba833.jpg)  
scHinter   
tsne1

CMF   
tsne1   
![](images/8f53165dfa4e966206e93d19a459efc2fcf93e1c3fcc541abf6be79fb0b9711f.jpg)  
MGH26   
MGH28   
MGH29   
MGH30   
MGH31

![](images/18a5015e93cf179e5786492ab4da995a67c2bc522746fd4fa7888cd9ae1b85a7.jpg)  
tsne1

![](images/ee25c108c95ddc253869b29355057d89a30d31140a8fcb9593af8cc949131fa2.jpg)  
NMF   
tsne1

![](images/23d1107327ab12bc66b01c36a87aa8929f148134306d4998d5f669b0bf28d69c.jpg)  
scIRT   
tsne1   
Figure 5. The t-SNE projection of every cell in reduced-dimensional space for the imputed scRNA-seq data by each approach.

The next stage in evaluating the imputation tools is to compare the clustering metrics of the various tools for data with different missing rates. For this purpose, we still used the Patel-gl dataset. In addition, to improve the validity of the experiments, we added the Xue-em dataset [26] for evaluation. First, we performed an artificial transformation of the Patel-gl dataset. We first counted the total number of elements in the Patel-gl and Xue-em matrices, and then randomly selected a certain percentage of elements and set the corresponding data to zeroes, so that the missing rate in the Patel-gl dataset (Figure 6A) and the Xue-em dataset (Figure 6B) ranged from $5 \%$ to $8 5 \%$ (Figure 6). We marked the different tools with six colours and used the Adjusted Rand Index (ARI) metric [27] to measure their performance.

![](images/0eabf05223f25ac563746589a661c7563109cf7eb94c17e5105f57bd7fe8786b.jpg)

![](images/8c0a0939220db9e72e69103953e95d013d069a47db99f1b303fe4817528e5713.jpg)  
Figure 6. Comparison between scIRT and other imputation tools on simulated scRNA-seq datasets. (A) Comparison of ARI metrics between tools on simulated data with different dropout rates produced using the (A) Patel-gl dataset and (B) Xue-em dataset as a blueprint.

For the Patel-gl dataset, Figure 6A shows that scIRT declines more gently when the deletion rate is between $1 5 \%$ and $4 5 \%$ , and declines a little faster in the interval from $5 5 \%$ to $8 5 \%$ . scHinter shows a gradual downward trend without a flat part. MAGIC also shows a downward trend in general, but an upward trend is observed in some parts of it. The overall performance of NMF, CMF, netNMF-sc is relatively smooth, with no major fluctuations. For the Xue-em dataset, Figure 6B shows that scIRT also performs better in the ARI metrics. Overall, it seems that scIRT outperforms the comparison methods in the ARI metrics for all missing rates. The results conclusively demonstrate that scIRT outperforms other estimation and imputation tools.

# 2.4. Analysis of Co-Expression Structures of Genes

In analyzing co-expression structures within cells, we statistically measured the similarity of the overall structures of two gene expression matrices before and after imputation processing. In this section, we introduced the corr2 two-dimensional correlation coefficient to assess the similarity between two matrices. The corr2 coefficient is a statistical measure of the structural similarity between two two-dimensional matrices. The coefficient ranges from $^ { - 1 }$ to 1, with values closer to 1 indicating a higher degree of similarity. Essentially, we calculated the Pearson correlation coefficient between the flattened raw and imputed gene expression matrices.

We performed high-variability gene selection on the Xue-em and Leng-h1h [28] datasets to retain the top 2000 ranked genes. We treated the expression data of these selected genes as the raw data. First, we performed clustering calculations on the original Xue-em dataset data, yielding an ARI metric value of 0.3526 and a Silhouette Coefficient (SC) metric [29] value of 0.5588. Clustering using the scIRT-imputed data yielded an ARI metric of 0.6229 and an SC metric of 0.7885. The corr2 metric indicated a similarity of over 0.95 between the matrices before and after imputation. Given this level of similarity, the ARI metric improved by 0.2703, while the SC metric improved by 0.2297. We then

performed clustering on the original Leng-h1h dataset, yielding an ARI score of 0.2188 and an SC score of 0.3751. Clustering using the scIRT-imputed data yielded an ARI metric value of 0.4178 and an SC metric value of 0.6344. The corr2 metric indicated a similarity exceeding 0.92 between the pre- and post-imputation matrices. At this level of similarity, the ARI metric improved by 0.1990, while the SC metric increased by 0.2593.

We performed clustering calculations using imputation on the Xue-em dataset and compared the results with those obtained using other imputation tools. The corr2 metrics for NMF, scHinter and scIRT all exceeded 0.95 when measuring the similarity of the two matrices before and after imputation. The ARI metrics obtained by the three imputation tools were 0.3881, 0.3795 and 0.6229, respectively, while the SC metrics were 0.7850, 0.7552 and 0.7885. ScIRT continued to outperform the other two tools. We then performed clustering calculations using imputation on the Leng-h1h dataset. The corr2 metrics for NMF and MAGIC both exceeded 0.95, while those for scHinter and scIRT both exceeded 0.90. The ARI metrics obtained by the four imputation tools were 0.2648, 0.2753, 0.3791 and 0.4178, respectively, with scIRT consistently outperforming the other three tools. Regarding SC metrics, scIRT’s performance was marginally lower than that of scHinter and MAGIC, but still surpassed that of NMF.

The above analysis demonstrates that although the gene expression data after imputation exhibits certain structural differences from the raw cellular information, the use of scIRT to fill this data enhances the clustering efficacy between cells. Our SMOTE-based method do not distort the underlying gene co-expression structure.

# 2.5. ScIRT Improves Cell Clustering Results in Low-Dimensional Space

# 2.5.1. Impact of Sample Size on Clustering Results

We investigated the effect of sample size on clustering results. We started with a simple random sampling with put-back on the sample size of the dataset. The number of samples to be taken depends on the sample size of the original dataset, which is 400, 300, 200, 100 and 50. Overall, Figure 7A–D shows the performance of the Davies-Bouldin Index (DBI) metrics [30] calculated based on the high-dimensional and low-dimensional matrices for Li-ct dataset [31] and Darmanis-br dataset [32] using different imputation tools. It can be seen from the graphs that the scIRT’s DBI metrics curve is at its optimum. Figure 7E–H represent the performance of the SC metrics calculated based on the highdimensional and low-dimensional matrices for Li-ct dataset and Darmanis-br dataset for different imputation tools at different sample sizes, from which we can still see that the metric curve of scIRT is at its best.

These eight charts clearly demonstrate that the DBI and SC metrics are more effective at the 50-sample level than at the 400-sample level. As a whole, the first row of four graphs, with different interpolating tools, shows increasing excellence in the DBI metric as the sample size continues to decrease, and the second row of four graphs, with different interpolating tools, shows increasing excellence in the SC metric as the sample size continues to decrease. For the DBI metric, the curves of different tools generally show a decreasing trend as the sample size decreases, with the curves of NMF and scIRT showing an especially obvious monotonous decrease. For the SC metric, the curves of the different tools show an upward trend as the sample size decreases, while the upward fluctuation of the scIRT curve is more moderate. Figure 7 also demonstrates that the metrics calculated based on the low-dimensional representation matrix of scIRT outperform those calculated based on the high-dimensional matrix on two public datasets. This trend is even more pronounced in the DBI metric. This further suggests that low-dimensional data is more likely to produce favorable clustering outcomes.

![](images/1a3783b27540b102db99672e139945390822368d2556211c372bde9a8a7c53a5.jpg)  
A   
Cell number

![](images/c08896f14988468d72a9192d684f12dc49a3d459f11bc64e0f8149f3f881818f.jpg)  
(high-dimensional)   
E   
(high-dimensional)

![](images/0a85ae9259f0f8ad87e2eaaef66b439885cc9ba412ec6b16b8b8e26680c291cf.jpg)  
B   
Cell number

![](images/a3509ed72addedcdb6ac2058c4d146009276f9e4b085dc3072974747085a8f86.jpg)  
(low-dimensional)   
F   
(low-dimensional)

![](images/864808fa7525eb95d3699ddf7254ed79b29f7fa9a60d75b431c6a378d8ee272f.jpg)  
C   
Cell number

![](images/4e7b99150a01e8e09abcadba7856195cf268728d5ae48c0a581a4015862f0f97.jpg)  
(high-dimensional)   
G   
(high-dimensional)

![](images/412ae7645648bf3d301ce1b13ef361b84e7fea4ed0d1b6224207e79f5ba46b66.jpg)  
D   
Cell number

![](images/c625b82a428eb12b0fd13d91dd458edb1c37edaaf68bc030816bafd2f17cbfba.jpg)  
(low-dimensional)

![](images/bae7c7c698a181b51b9802ffa7c578f124d96cda19c966af6ea57c4043edc9ba.jpg)  
H   
(low-dimensional)   
Figure 7. Validating the effect of sample size on clustering results on two publicly available datasets. Performance of the imputation tool on DBI metrics for samples of different sizes in the (A,B) Li-ct dataset and (C,D) Darmanis-br dataset based on the high-dimensional and low-dimensional matrices. Performance of the imputation tool on SC metrics for samples of different sizes in the (E,F) Li-ct dataset and (G,H) Darmanis-br dataset based on the high-dimensional and low-dimensional matrices.

# 2.5.2. Comparison of Cell Clustering Before and After Dimensionality Reduction

Next, we continued to use other two datasets, Patel-gl and Xue-em, to compare cell clustering metrics before and after dimensionality reduction. The Patel-gl dataset contains 5948 genes. The Xue-em dataset contains 14,766 genes. For computational convenience and efficiency, we screened the 14,766 genes in the Xue-em dataset and selected the top 2000 genes with the highest variability. The optimal number of clusters k was selected as 5 and 7, which aligns with the number of categories in the Patel-gl and Xue-em datasets, respectively.

ScIRT performed cluster analysis using the low-dimensional representation matrix of the Xue-em dataset and obtained an ARI value close to 0.9, which is 0.27 higher than the ARI value of the high-dimensional expression matrix. Similarly, the NMF method clusters the high-dimensional expression matrix and the low-dimensional representation matrix, yielding ARI values of 0.39 and 0.83, respectively, with a difference of 0.44. The CMF method shows a downward trend in the ARI metric values before and after dimension reduction. However, the netNMF-sc method shows a non-significant increase in the ARI metric values before and after dimension reduction (Figure 8A,B). Compared with high-dimensional expression data, scIRT obtains more highly clustered clusters by using low-dimensional representation data from the Patel-gl dataset, which is also very evident in the graph for the CMF tool (Figure 8C,D).

From the comparison of the two matrices before and after the dimensionality reduction, the clustering metrics computed using the matrices and the performance on the dimensionality reduction scatterplot show that the low-dimensional representation matrix outperforms the clustering effect of the high-dimensional expression matrix to a certain extent. Both matrices can be used to some extent for upstream and downstream analyses in biological studies, with the high-dimensional expression matrix providing complete

information on scRNA after imputation and the low-dimensional representation matrix providing better results for clustering analysis.

![](images/3ce8c4b0b66954449609d36aad81c7ef3f074901d54e8917ab483a134e04d85e.jpg)

![](images/a7c15a594151d96eb397c11dc3df05453ff1c2af38ecaa9648af29918af9ac8d.jpg)

![](images/bb630d98ba0949359a4a01d2a0a844e9c3aa907a49103813835cb98aaa8086c1.jpg)

![](images/1b28d9709cfaf9280b5e864239cbcfae7870b036e4e73a4deacdfd3b0e07ea7a.jpg)

![](images/695cfb76f1931f7f1fda6c7dcd61b9ba9decc816c6ea00e8bfb6a777bcaf9127.jpg)

![](images/494bb0ce042507e1369256ec0976d0c9f0506abcb0eae471ba992fa2166ba390.jpg)

![](images/1cbe81d58c411830809996b0808677dbaaf40a0a254db91d3294d5a2ced5d08a.jpg)

Figure 8. Performance testing of scIRT on two published scRNA-seq datasets. The external clustering metrics, ARI and NMI, were used on the Xue-em dataset to test cell separation and aggregation for (A) high-dimensional expression and (B) low-dimensional representation. The t-SNE approach projection of cells in reduced-dimensional space on the Patel-gl dataset for (C) high-dimensional and (D) low-dimensional representation.   
![](images/a5f70d1ace9ac51c57cace2e11e47720cf5669af2a38a2e6246ea80b48171ad3.jpg)  
MGH29 MGH30 MGH31

NetNMF-sc mainly uses a priori information in the form of co-expression or physical interaction networks. However, this may ignore the valid information in the samples and fail to extract a large amount of information, resulting in poor indicator performance. CMF exploits both cell and gene similarities, and such an approach also has some limitations. In contrast, the hierarchical framework embedded in scHinter overcomes the limitations

of netNMF-sc and CMF, by allowing multi-layer random imputation, which improves the reliability of obtaining cell similarity. Based on the scHinter framework, scIRT adds new constraints to each layer to achieve better convergence at each layer.

As demonstrated by the analysis of the aforementioned metrics, the scIRT method exhibits superior and more robust performance in a variety of metrics when compared to alternative methods. This analysis is sufficient to demonstrate that the scIRT method possesses a strong ability to recover real gene expression signals. This ability is sufficient to maximize the resolution of different cell types, thereby facilitating and enhancing the efficiency and convenience of downstream bioanalysis.

Next, we added the Leng-h1h dataset [28] to the previous experiment, and a total of three datasets are compared (Tables 1 and 2). The Leng-h1h dataset contains a total of 19,084 genes. In terms of the number of genes, it is 13,136 genes and 4318 genes more than Patel-gl and Xue-em, respectively, which increases the richness of the test data variety to some extent. We proceeded to analyse the top 2000 highly variable genes selected from the Leng-h1h dataset. In terms of ARI metrics, especially on the Patel-gl and Leng-h1h datasets, scIRT performs the best, all ahead of the other competing methods, but on the Xue-em dataset, scIRT slightly lags behind CMF in terms of ARI and Normalized Mutual Information (NMI) metrics [33] of the complete matrices, but outperforms the other two comparative methods.

Table 1. Imputation performance results for NMF, CMF, netNMF-sc and scIRT based on Xue-em, Patel-gl, and Leng-h1h datasets (ARI, NMI).   

<table><tr><td rowspan="2">Data</td><td rowspan="2">Method</td><td colspan="2">Xue-em</td><td colspan="2">Patel-gl</td><td colspan="2">Leng-h1h</td></tr><tr><td>ARI</td><td>NMI</td><td>ARI</td><td>NMI</td><td>ARI</td><td>NMI</td></tr><tr><td rowspan="4">High-dimensional matrix</td><td>NMF</td><td>0.3881</td><td>0.7259</td><td>0.0190</td><td>0.1087</td><td>0.2648</td><td>0.2792</td></tr><tr><td>CMF</td><td>0.6364</td><td>0.8259</td><td>0.0105</td><td>0.0696</td><td>0.3275</td><td>0.3634</td></tr><tr><td>netNMF-sc</td><td>0.1920</td><td>0.5455</td><td>0.1555</td><td>0.1941</td><td>0.0235</td><td>0.0288</td></tr><tr><td>scIRT</td><td>0.6229</td><td>0.8248</td><td>0.4820</td><td>0.6725</td><td>0.4178</td><td>0.4488</td></tr><tr><td rowspan="4">Low-dimensional matrix</td><td>NMF</td><td>0.8309</td><td>0.8338</td><td>0.0080</td><td>0.0662</td><td>0.3650</td><td>0.3708</td></tr><tr><td>CMF</td><td>0.2109</td><td>0.6259</td><td>0.5516</td><td>0.6937</td><td>0.3824</td><td>0.3995</td></tr><tr><td>netNMF-sc</td><td>0.2630</td><td>0.5622</td><td>0.1149</td><td>0.1882</td><td>0.0201</td><td>0.0306</td></tr><tr><td>scIRT</td><td>0.8942</td><td>0.8881</td><td>0.7636</td><td>0.7527</td><td>0.5791</td><td>0.5415</td></tr></table>

Note: The highest score for the ARI and NMI metric is the best performance, and the best performances are shown in bold.

Table 2. Imputation performance results for NMF, CMF, netNMF-sc and scIRT based on Xue-em, Patel-gl, and Leng-h1h datasets (DBI, SC).   

<table><tr><td rowspan="2">Data</td><td rowspan="2">Method</td><td colspan="2">Xue-em</td><td colspan="2">Patel-gl</td><td colspan="2">Leng-h1h</td></tr><tr><td>DBI</td><td>SC</td><td>DBI</td><td>SC</td><td>DBI</td><td>SC</td></tr><tr><td rowspan="4">High-dimensional matrix</td><td>NMF</td><td>0.5010</td><td>0.7850</td><td>0.5736</td><td>0.9601</td><td>1.3470</td><td>0.2935</td></tr><tr><td>CMF</td><td>1.1125</td><td>0.4250</td><td>1.1067</td><td>0.7266</td><td>1.7318</td><td>0.2097</td></tr><tr><td>netNMF-sc</td><td>0.9551</td><td>0.4543</td><td>1.4327</td><td>0.3359</td><td>0.5768</td><td>0.6799</td></tr><tr><td>scIRT</td><td>0.4902</td><td>0.7885</td><td>0.4919</td><td>0.7690</td><td>0.5300</td><td>0.6344</td></tr><tr><td rowspan="4">Low-dimensional matrix</td><td>NMF</td><td>0.5079</td><td>0.7834</td><td>0.3264</td><td>0.9582</td><td>0.8560</td><td>0.5743</td></tr><tr><td>CMF</td><td>0.4047</td><td>0.7816</td><td>3.6242</td><td>0.0517</td><td>3.5051</td><td>0.0283</td></tr><tr><td>netNMF-sc</td><td>1.0646</td><td>0.3910</td><td>1.4147</td><td>0.3054</td><td>1.6794</td><td>0.3093</td></tr><tr><td>scIRT</td><td>0.4492</td><td>0.8228</td><td>0.7340</td><td>0.6983</td><td>0.5044</td><td>0.7716</td></tr></table>

Note: The minimum score for the DBI metric is the best performance, the maximum score for the SC metrics is the best performance, and the best performances are shown in bold.

In this experiment, we added two clustering internal metrics to verify the effectiveness of scIRT. In this way, we can validate from both internal and external aspects, respectively. The internal metrics do not require the use of cluster labels and assess the quality of the clusters based solely on the characteristics of the data itself. Such metrics usually focus on the compactness within clusters and the separation between clusters. After clustering the high-dimensional expression matrix and low-dimensional representation matrix of the Xue-em dataset, scIRT achieved SC values of 0.7885 and 0.8228, respectively. These performances are superior to those of the comparison methods. ScIRT performs comparably to other methods when using the Leng-h1h dataset. However, when using the Patel-gl dataset, NMF performs better and exhibits the best SC and DBI metrics in the clustering calculation of the low-dimensional representation matrix.

From the above analysis of the metrics, it can be seen that scIRT maintains a higher and more robust performance in the four metrics of ARI, NMI, DBI, and SC compared with other methods. The above analysis is sufficient to prove that scIRT has a strong ability to recover the real gene expression signals. This ability maximizes the resolution of different cell types and makes downstream bioanalysis more convenient and efficient.

From the point of view of the global data of the scIRT approach, out of a total of 12 data pairs, 10 sub-matrices $( 8 3 \% )$ outperform the high-dimensional expression matrix for the metrics, while 2 data pairs $( 1 7 \% )$ ) show a decrease in the performance of the metrics. Overall, scIRT leads the overall comparison metrics by $7 1 \%$ , CMF by about $1 2 . 5 \% _ { }$ , as does NMF, and netNMF-sc by about $4 \%$ .

# 2.6. Performance Evaluation of Runtime and Memory Consumption

We compared the computation times of NMF, CMF, netNMF-sc, scHinter, MAGIC, and scIRT. Here, we selected the top 100, 200, 500, 1000, and 2000 highly variable genes for the Patel-gl dataset (Table 3). At the number of genes greater than or equal to 1000, scIRT is faster than netNMF-sc, and comparable to the time of CMF, scHinter.

Table 3. Time consumption (seconds) of different approaches on Patel-gl dataset.   

<table><tr><td>Tool</td><td>Genes = 100</td><td>Genes = 200</td><td>Genes = 500</td><td>Genes = 1000</td><td>Genes = 2000</td></tr><tr><td>NMF</td><td>0.37</td><td>0.39</td><td>0.40</td><td>0.53</td><td>0.82</td></tr><tr><td>CMF</td><td>6.74</td><td>8.05</td><td>12.61</td><td>24.49</td><td>65.67</td></tr><tr><td>netNMF-sc</td><td>14.66</td><td>20.03</td><td>46.41</td><td>165.13</td><td>464.49</td></tr><tr><td>scHinter</td><td>22.10</td><td>23.42</td><td>22.41</td><td>22.48</td><td>23.02</td></tr><tr><td>MAGIC</td><td>3.93</td><td>4.15</td><td>3.80</td><td>3.83</td><td>4.56</td></tr><tr><td>scIRT</td><td>23.78</td><td>22.42</td><td>24.47</td><td>25.86</td><td>26.17</td></tr></table>

Note: Time run tests were conducted on the same computer [Intel(R) Core (TM) i5-4590 CPU@3.30 GHz, 4 CPU cores].

We further observed the performance of scIRT in terms of memory consumption (Table 4). As in the same experiment, we chose five sets of highly variable genes with numbers of 100, 200, 500, 1000, 2000 to test and calculated the variance of the memory consumption data in five sets of the data, which are 364, 9774, 271, 8060, 2935, and 35, respectively. ScIRT has the smallest variance in comparison with other methods.

We calculated the memory consumption percentage using the memory consumption calculated in the previous experiment, with the total amount of memory (8065 MB). This result demonstrates more clearly that scIRT does not show a significant change in memory consumption when the number of genes increases (Table 5).

Table 4. Memory consumption of different approaches on Patel-gl dataset.   

<table><tr><td>Tool</td><td>Genes = 100</td><td>Genes = 200</td><td>Genes = 500</td><td>Genes = 1000</td><td>Genes = 2000</td></tr><tr><td>NMF</td><td>4785</td><td>4800</td><td>4807</td><td>4830</td><td>4828</td></tr><tr><td>CMF</td><td>4647</td><td>4669</td><td>4685</td><td>4667</td><td>4886</td></tr><tr><td>netNMF-sc</td><td>4793</td><td>4794</td><td>4806</td><td>4826</td><td>4783</td></tr><tr><td>scHinter</td><td>4544</td><td>4710</td><td>4742</td><td>4778</td><td>4706</td></tr><tr><td>MAGIC</td><td>4777</td><td>4836</td><td>4874</td><td>4769</td><td>4887</td></tr><tr><td>scIRT</td><td>4579</td><td>4587</td><td>4582</td><td>4591</td><td>4593</td></tr></table>

Note: The RAM capacity of the computer is 8065 MB, obtained from MATLAB (R2018b)’s ‘feature(’memstats‘)’ command with the ‘Physical Memory (RAM)’value obtained by the parameter ‘total’ in MATLAB (R2018b)’s ‘feature(‘memstats’)’ command. Or the value obtained from the parameter ‘info.total’ in Python (3.7.4)’s ‘info $=$ psutil.virtual_memory()’ command.

Table 5. Percentage of RAM consumption of different approaches on Patel-gl dataset.   

<table><tr><td>Tool</td><td>Genes = 100</td><td>Genes = 200</td><td>Genes = 500</td><td>Genes = 1000</td><td>Genes = 2000</td></tr><tr><td>NMF</td><td>59.33</td><td>59.52</td><td>59.60</td><td>59.89</td><td>59.76</td></tr><tr><td>CMF</td><td>57.61</td><td>57.89</td><td>58.09</td><td>57.87</td><td>60.58</td></tr><tr><td>netNMF-sc</td><td>59.43</td><td>59.44</td><td>59.59</td><td>59.84</td><td>59.31</td></tr><tr><td>scHinter</td><td>56.34</td><td>58.40</td><td>58.80</td><td>59.24</td><td>58.35</td></tr><tr><td>MAGIC</td><td>59.23</td><td>59.96</td><td>60.43</td><td>59.13</td><td>60.59</td></tr><tr><td>scIRT</td><td>56.78</td><td>56.88</td><td>56.81</td><td>56.92</td><td>56.95</td></tr></table>

Note: The memory consumption percentage is obtained by dividing the memory consumption by the total amount of memory.

# 3. Discussion

Due to the extremely high loss rate and sparsity of scRNA-seq data, it is necessary to develop an approach to correct the noise and reduce the loss rate of data prior to downstream analysis of scRNA-seq data. We proposed an integrated framework, scIRT, to impute missing values in scRNA-seq data. ScIRT is a highly compact and flexible framework consisting of two modules, including a data imputation module based on SMOTE and a matrix decomposition module based on NMF. The imputation approach of scIRT is well-suited for random imputation of hierarchical models with limited datasets. We have conducted a comprehensive research evaluation of the performance of scIRT on various scRNA-seq datasets and compared it with MAGIC, scHinter, CMF, netNMF-sc, NMF and raw data. These comparative approaches cover both NMF-based and non-NMFbased methods, which gives a certain degree of comprehensiveness. The results show that scIRT has superior and more robust performance compared to other competing approaches on several metrics.

Currently, due to the limitations of single-cell sequencing technology, dropout events are still the main problem of scRNA-seq data. ScRNA-seq data, which contain a large amount of cellular variability, have severely limited the development of downstream biological analysis. It is very critical to recover these data. MAGIC uses the shared information of similar cells to impute data based on the idea of thermal diffusion. Unlike MAGIC, netNMF-sc mainly uses a priori information from co-expression networks, which may ignore valid information in the samples and fail to extract a large amount of valid information. CMF exploits two different kinds of similarities of cells and genes at the same time, and this method also suffers from the limitation of interfering with each other. Therefore, the imputation performance of these methods did not improve significantly with increasing sample size. scHinter uses an ensemble distance metric for imputation, but has certain limitations in metric weighting. To overcome this limitation, scIRT uses image reconstruction technology to impose certain constraints on the computational results of each layer, which has a convergence effect on the imputation results.

ScIRT employs a hierarchical framework to progressively include more cells to perform imputation, creating a multi-layer random imputation to better separate different types of cells. Moreover, the integrated framework of scIRT enables the extraction of information from data with increasing sample sizes, thereby enhancing the robustness of the imputation results.

It should be emphasized that scIRT is an efficient imputation tool that can analyze missing data more effectively. There are statistical tools for modelling specific dropout cases, such as MAGIC, scHinter, netNMF-sc, CMF, and NMF. However, the imputation performance of these tools is not very efficient for missing data. We have developed scIRT to estimate dropout events and have shown that using the scIRT imputation module can make imputation of missing data more efficient.

In order to enhance the compatibility of scIRT with a range of data in future, it is imperative to address the following issues. Primarily, the current range of data that scIRT is able to utilize is limited, thus necessitating the development of additional modules and more complex models to facilitate its adaptation to a wider variety of data types. To this end, concerted efforts are underway to enhance the adaptability of scIRT to diverse data types. The present version of scIRT is implemented in MATLAB (R2018b), and efforts are being made to extend this data analysis tool to a range of platforms.

In terms of scalability, when handling large-scale datasets, the next phase of our project will enhance scIRT to ensure it continues to operate efficiently when processing large-scale datasets. We will integrate novel frameworks that emerge from the latest advancements in computational biology and single-cell research [34–37] with scIRT to improve its performance. In the future, our research will focus on advanced encoding strategies, the predictive modelling of nucleotide modifications and the analysis of RNAbased regulatory elements [38–41], with the aim of enriching the background research on scIRT.

# 4. Materials and Methods

# 4.1. Public scRNA-Seq Datasets

To study the scIRT approach, we used datasets with different numbers of cells, genes and cell populations. These limited sample datasets can be used to evaluate the performance of different imputation tools (Table 6). The five datasets are as follows: (1) Patel-gl dataset (GEO; GSE57872) [24], (2) Xue-em dataset (GEO; GSE44183) [26], (3) Li-ct dataset (GEO; GSE81861) [31], (4) Darmanis-br dataset (GEO; GSE67835) [32], (5) Length-h1h dataset (GEO; GSE64016) [28].

Table 6. Overview of datasets used in scIRT.   

<table><tr><td>Data No.</td><td>Dataset</td><td>No. of Genes</td><td>No. of Cells</td><td>Species</td><td>Sample</td><td>Reference</td></tr><tr><td>1</td><td>Patel-gl</td><td>5948</td><td>430</td><td>Human</td><td>Glioblastomas</td><td>[24]</td></tr><tr><td>2</td><td>Xue-em</td><td>14,766</td><td>29</td><td>Human</td><td>Embryos</td><td>[26]</td></tr><tr><td>3</td><td>Li-ct</td><td>57,241</td><td>561</td><td>Human</td><td>Colorectal tumors</td><td>[31]</td></tr><tr><td>4</td><td>Darmanis-br</td><td>22,088</td><td>466</td><td>Human</td><td>Brain</td><td>[32]</td></tr><tr><td>5</td><td>Leng-h1h</td><td>19,084</td><td>247</td><td>Human</td><td>H1 hESC</td><td>[28]</td></tr></table>

# 4.2. Aggregate Distance Metrics to Calculate Intercellular Similarity

To calculate similarity between cells, we commonly employ multiple distance metrics. However, selecting the optimal metric proves highly challenging, as different metrics learn similarity through distinct data features, exhibiting significant variation across datasets [42]. ScHinter proposes an ensemble distance metric that integrates multiple distance measures

to obtain a ranking of cellular similarity. ScIRT employs a similar ensemble distance approach to scHinter for calculating cellular similarity.

For the pair of cells i and j, their dissimilarity is calculated based on the nth distance metric DISnij as follows (Equation (1)):

$$
\mathrm {D I S} _ {\mathrm {i j}} ^ {\mathrm {n}} = \text {d i s t a n c e} \left(\mathrm {C E L L} _ {\mathrm {i}}, \mathrm {C E L L} _ {\mathrm {j}}\right) \tag {1}
$$

For each cell in the gene expression matrix, the distance matrix is obtained for the nth distance metric (DISn), where each row represents the distance between that cell and the others in the matrix. The distance value vector for each row (e.g., cell i) is then converted into an ordinal variable (Equation (2)).

$$
R _ {i ^ {*}} ^ {n} = \operatorname {r a n k} \left(D I S _ {i ^ {*}} ^ {n}\right) \tag {2}
$$

In the aforementioned equation, $\mathrm { D I S _ { i ^ { * } } ^ { n } }$ denotes the dissimilarity between cell i and the other cells in the gene expression matrix, calculated using the nth distance metric. Meanwhile, $\mathrm { R } _ { \mathrm { i } ^ { * } } ^ { \mathrm { n } }$ represents the corresponding ordinal value. For a gene expression matrix comprising y cells, the ith element of the ordinal vector is set to 1 since cell i is most similar to itself. In the event that cell j is identified as the next cell most similar to cell i, then the jth element of the ordinal vector is designated as 2, and the process is repeated accordingly. This yields the ordinal matrix $\mathbb { R } ^ { \mathrm { n } }$ , where each row represents the distance between the ordinal variable of a given cell and those of the other cells in the gene expression matrix. Subsequently, the n ordinal matrices are combined into a set matrix using an integrated distance method (Equation (3)).

$$
\mathrm {M} = \sum_ {\mathrm {n}} \left(\mathrm {t} _ {\mathrm {n}} \times \mathrm {R} ^ {\mathrm {n}}\right) \tag {3}
$$

where $\mathbf { t _ { n } }$ denotes the weight assigned to the nth distance metric. The scIRT approach assigns a weight value of 1. Researchers may assign different weight values according to their specific requirements.

# 4.3. Random Cell Imputation Based on SMOTE

The random imputation method employed in this study is derived from SMOTE [23]. When considering a gene expression matrix comprising y cells and s genes, cell i is represented by a vector $\mathrm { a } _ { \mathrm { i } }$ consisting of s elements, signifying that this cell possesses s genes. The similarity between cell i and other cells in the gene expression matrix is computed via integrated distance. To characterize the similarity between cell i and another cell, a random weight coefficient f is assigned to each cell. The imputed value of $\mathbf { a } _ { \mathrm { i } }$ may be updated according to Equation (4).

$$
\mathrm {a} _ {\mathrm {i}} ^ {*} = \mathrm {a} _ {\mathrm {i}} + \sum_ {\mathrm {j} = 1} ^ {\mathrm {y}} \mathrm {f} _ {\mathrm {j}} \left(\mathrm {a} _ {\mathrm {j}} - \mathrm {a} _ {\mathrm {i}}\right) \tag {4}
$$

The weight f represents a trade-off between the intrinsic information of the original cell and the external information from other similar cells, determining the extent to which external information is utilized during the imputation process. Equation (4) can be expressed in an alternative form as follows:

$$
a _ {i} ^ {*} = \left(1 - \sum_ {j = 1} ^ {y} f _ {i j}\right) a _ {i} + \left[ f _ {i 1}, f _ {i 2}, f _ {i 3}, \dots , f _ {i y} \right] \left[ \begin{array}{l} a _ {1} \\ a _ {2} \\ a _ {3} \\ \dots \\ a _ {y} \end{array} \right] \tag {5}
$$

In the aforementioned expression, $\Sigma _ { \mathrm { j = 1 } } ^ { \mathrm { y } } \mathrm { f _ { i j } }$ equals the parameter RE. When $\mathrm { R E } = 0 .$ it signifies that no imputation processing is performed, and all information for cell i is retained. When $\mathrm { R E } = 1 .$ , it signifies that only the minimal information encoded by cell i in $\left( \mathrm { f } _ { \mathrm { i i } } \times \mathrm { a } _ { \mathrm { i } } \right)$ is retained, whilst the majority of cell i’s updated information derives from other cells within the gene expression matrix. In our scIRT research, we set RE to 0.9. Other researchers may adjust this parameter accordingly to suit their specific requirements.

In general, missing information in target cells within the expression matrix may be compensated for by obtaining data from similar or neighboring cells. Typically, the closer a target cell is to another cell, the greater its weight is assigned. However, it is not possible to accurately measure the similarity between two cells through expression alone. In datasets with limited sample sizes, learning from similar or neighboring cells can result in overfitting. In scIRT research, we use a method similar to scHinter to enhance the accuracy of measuring cell similarity by randomly assigning weights to similar cells. This approach simultaneously mitigates overfitting. Under this strategy, the weight fj for a similar cell aj even if it is the closest to the target cell $\mathbf { a } _ { \mathrm { i } }$ is not necessarily the maximum value. Instead, it is randomly selected from the weights assigned to similarly ranked cells.

In this approach, we employed the probability density function of the geometric distribution [22] to compute the numerical value of the weight f (Equation (6)).

$$
P (A = x) = (1 - p) ^ {x - 1} p \tag {6}
$$

In Equation (6), the range of values for x comprises positive integers such as 1, 2, 3, and so forth.

The gene expression matrix comprises y cells, with NUM predicted clusters. The parameters p in the geometric distribution may be determined through the average cell count (expected value) and shrinkage coefficient shrink for each cluster [22].

$$
\mathrm {p} = \frac {\mathrm {N U M}}{\mathrm {s h r i n k} \times \mathrm {y}}; \quad \mathrm {E} (\mathrm {A}) = \frac {1}{\mathrm {p}} \tag {7}
$$

# 4.4. Multi-Layer Random Imputation Approach

Within the multi-layer stochastic imputation framework of scIRT, the first two layers adhere to the scHinter paradigm. Subsequently, a new layer is introduced to perform matrix decomposition on the imputed data. The aim of this process is to produce high-dimensional and low-dimensional expression matrices for clustering purposes.

The first layer of this multi-layer stochastic imputation framework employs a geometric distribution probability density function $( \boldsymbol { \mathrm { p } } ^ { \mathrm { ~ } } = 1 / 2 )$ to assign weights to two cells belonging to the same category as the target cell (Equation (8)). For cells not belonging to the same category as the target cell, weights are sequentially assigned from the lower region of the probability density curve based on their similarity ranking relative to the target cell. This random weight allocation is essentially represented by Equation (4). The second layer uses a probability density function of ${ \mathrm { ~ p ~ } } = 1 / 4 { \mathrm { , ~ } }$ , allocating most of the weights to the four cells that belong to the same category as the target cell. This process is repeated until the layer contains all cells from the target cell’s category (Equation (8)). The top-level stratum retrieves weights from a flat probability density curve $( \mathsf { p } = \mathsf { N U M } / \mathsf { y }$ (Equation (7)). This means that all cells similar to the target cell receive an equal weighting.

$$
\mathrm {A} ^ {*} = \left[ W \left(\mathrm {f} _ {\text {N U M}}\right) \times \dots \times W \left(\mathrm {f} _ {4}\right) \times W \left(\mathrm {f} _ {2}\right) \right] \times \mathrm {A} \tag {8}
$$

In Equation (8), the $\mathrm { { W } ( f _ { n } ) }$ represents the weight matrix for the (log 2n)th layer. NUM denotes the estimated average number of cells within each cluster, determining the upper

limit of layers in the multi-layer framework (log 2(NUM)). Here, we employ a base-2 logarithm to determine the number of layers. ScIRT introduces a new layer beyond the original scHinter framework structure, decomposing the interpolated matrix $\mathsf { A } ^ { * }$ to yield $\mathrm { A _ { h } }$ and Al.

$$
\left[ \mathrm {A} _ {\mathrm {h}}, \mathrm {A} _ {\mathrm {l}} \right] = \mathrm {N M F} \left(\mathrm {A} ^ {*}\right) \tag {9}
$$

In Equation (9), $\mathrm { A _ { h } }$ denotes the high-dimensional representation matrix, while $\mathrm { A _ { l } }$ denotes the low-dimensional representation matrix. Researchers may select between them according to their specific requirements.

# 4.5. Data Model and Iterative Update Rules of NMF

The paper by Lee and Seung provides a reasonable solution for NMF [19]. They decompose the original matrix A into two factors: $Z ~ \in ~ \mathbb { R } ^ { \mathrm { u \times k } }$ and $\mathrm { H } \in \mathrm { R } ^ { \mathrm { k \times v } } .$ , and try to approximate a factorization (Equation (10)):

$$
\mathrm {A} ^ {+} \approx \mathrm {Z} ^ {+} \mathrm {H} ^ {+} \tag {10}
$$

The approximate representation of the three matrices is shown in Equation (11).

$$
\left[ \begin{array}{c c c} a _ {1 1} ^ {+} & \dots & a _ {1 v} ^ {+} \\ \vdots & \ddots & \vdots \\ a _ {u 1} ^ {+} & \dots & a _ {u v} ^ {+} \end{array} \right] = \left[ \begin{array}{c c c} z _ {1 1} ^ {+} & \dots & z _ {1 k} ^ {+} \\ \vdots & \ddots & \vdots \\ z _ {u 1} ^ {+} & \dots & z _ {u k} ^ {+} \end{array} \right] \times \left[ \begin{array}{c c c} h _ {1 1} ^ {+} & \dots & h _ {1 v} ^ {+} \\ \vdots & \ddots & \vdots \\ h _ {k 1} ^ {+} & \dots & h _ {k v} ^ {+} \end{array} \right] \tag {11}
$$

The objective function of the NMF algorithm has two expressions. The first objective function corresponds to the Euclidean distance [43] (Equation (12)):

$$
O _ {1} = \| A - Z H \| ^ {2} = \sum_ {u, v} \left(A _ {u v} - (Z H) _ {u v}\right) ^ {2} \tag {12}
$$

The second objective function corresponds to the K-L divergence [44] (Equation (13)):

$$
\mathrm {O} _ {2} = \mathrm {D} (\mathrm {A} \| \mathrm {Z H}) = \sum_ {\mathrm {u}, \mathrm {v}} \left(\mathrm {A} _ {\mathrm {u v}} - \log \frac {\mathrm {A} _ {\mathrm {u v}}}{(\mathrm {Z H}) _ {\mathrm {u v}}} - \mathrm {A} _ {\mathrm {u v}} + \mathrm {Z H} _ {\mathrm {u v}}\right) \tag {13}
$$

The iterative update rules can be divided into two types according to the different noise distributions. Assume that the noise of the matrix follows a Gaussian distribution [45]. The iterative update rules can be expressed as follows (Equations (14) and (15)):

$$
Z _ {\mathrm {u k}} \leftarrow Z _ {\mathrm {u k}} \frac {\left(\mathrm {A H} ^ {\mathrm {T}}\right) _ {\mathrm {u k}}}{\left(\mathrm {Z H H} ^ {\mathrm {T}}\right) _ {\mathrm {u k}}} \tag {14}
$$

$$
\mathrm {H} _ {\mathrm {k v}} \leftarrow \mathrm {H} _ {\mathrm {k v}} \frac {\left(\mathrm {Z} ^ {\mathrm {T}} \mathrm {A}\right) _ {\mathrm {k v}}}{\left(\mathrm {Z} ^ {\mathrm {T}} \mathrm {Z H}\right) _ {\mathrm {k v}}} \tag {15}
$$

Assume that the noise of matrix the follows the Poisson distribution [46]. The update iteration rules can be expressed as follows (Equations (16) and (17)):

$$
Z _ {\mathrm {u k}} \leftarrow Z _ {\mathrm {u k}} \frac {\sum_ {\mathrm {v}} \left[ \mathrm {H} _ {\mathrm {k u}} \mathrm {A} _ {\mathrm {u v}} / (\mathrm {Z H}) _ {\mathrm {u v}} \right]}{\sum_ {\mathrm {v}} \mathrm {H} _ {\mathrm {k v}}} \tag {16}
$$

$$
\mathrm {H} _ {\mathrm {k v}} \leftarrow \mathrm {H} _ {\mathrm {k v}} \frac {\sum_ {\mathrm {u}} \left[ Z _ {\mathrm {u k}} A _ {\mathrm {u v}} / (\mathrm {Z H}) _ {\mathrm {u v}} \right]}{\sum_ {\mathrm {u}} Z _ {\mathrm {u k}}} \tag {17}
$$

# 4.6. Combined Application of NMF and SMOTE

ScIRT leverages the fundamental framework of scHinter, incorporating NMF matrix factorization in the step c and adding step d below where NMF is utilized once more, yielding the results: high-dimensional expression matrix and low-dimensional representation matrix. As shown in Algorithm 1:

a. The similarity between cells is computed using a voting-based set distance metric, and several commonly utilized distances are integrated into a collective solution.   
b. Random imputation employs the SMOTE oversampling strategy, assigning random weights to cells based on the integrated comprehensive distance.   
c. The hierarchical framework is implemented in a multi-layer approach, progressively incorporating additional cells for random imputation. NMF matrix factorization is employed to analyze the results of random imputation at each layer. Through multiple iterations, the root mean square residuals derived from the actual and predicted values of random imputation results at each layer are minimized. The imputation outcomes are computed sequentially for each layer.   
d. The outcomes are refined by applying NMF matrix factorization once more using the imputation results from the final layer. Through this process, both the highdimensional expression matrix and its corresponding low-dimensional representation matrix are derived through calculation.

Algorithm 1. Application framework of the scIRT algorithm   
Input: gene dataset (data), weight (wt), number of categories (nc).  
Step 1. [total_rank] = distance_consensus (data, wt);  
Step 2. [m, n] = size (data);  
Step 3. mean_number = floor (log2(m/nc));  
Step 4. times = 2^(1: mean_number);  
Step 5. expectation of each cluster (eec) = floor (m/nc × 0.9);  
Step 6. for i ← 1 to length (times).  
    do data_new = SMOTE (data, total_rank, m, eec)  
        [matrix1, matrix2] = NMF (data_new)  
        data_new_NMF = matrix1 × matrix2

end

Step 7. $[ \mathrm { u } , \mathrm { v } ] { = } \mathrm { N M F }$ (data_new_NMF);

Step 8. high-dimensional matrix $\mathbf { \tau } = \mathbf { u } \times \mathbf { v } ,$ low-dimensional matrix ${ \bf \Phi } = { \bf u }$

Output: high-dimensional expression matrix, low-dimensional representation matrix. Note: The first step is the distance_consensus function, which implements step a. In the second step, the size function mainly calculates the size of the matrix. Here, m represents the number of rows and n represents the number of columns. The floor function and log2 function in the third step are used to find the integer in the negative infinity direction and calculate the logarithm with base 2, respectively. The floor function in step five has the same effect as step four. The length function in step six calculates the length of the vector. Step six and implements steps b and c. Step seven implements step d.

# 4.7. Comparative Methodology and Metrics

In this experiment, four categories of clustering metrics are used for evaluation, including DBI [30], SC [29], ARI [27], and NMI [33], which mainly cover the internal and external categories of clustering. The methods selected for our comparison mainly comprise NMF-based methods, as well as other approaches.

Methods based on NMF matrix decomposition: Non-negative matrix factorization (NMF) is an unsupervised learning algorithm that decomposes a matrix into a matrix of non-negative weight coefficients and a basis matrix. It is commonly used in feature learning, image analysis and topic recognition. CMF is a method based on matrix decomposition that takes into account both cell and gene similarities when analyzing data. NetNMF-sc is a method for utilizing gene co-expression information in the imputation and dimensionality reduction of scRNA-seq data.

Other methods: MAGIC is a method for sharing information across similar cells through data diffusion, which is used to remove noise from cellular expression matrices and populate missing transcripts. ScHinter is a method that employs voting-based ensemble distances and performs stochastic imputation using the SMOTE oversampling technique. ScHinter also incorporates a hierarchical frame structure to enhance the accuracy of smallsample imputation.

Author Contributions: Conceptualization, Y.M. and G.J.; methodology, Y.M.; software, Y.M.; validation, Y.M., S.L. and G.J.; formal analysis, Y.M.; investigation, S.L.; resources, G.J.; data curation, Y.M.; writing—original draft preparation, Y.M.; writing—review and editing, Y.M., S.L. and G.J.; visualization, Y.M. and G.J.; supervision, G.J.; project administration, G.J. All authors have read and agreed to the published version of the manuscript.

Funding: This research received no external funding.

Institutional Review Board Statement: Not applicable.

Informed Consent Statement: Not applicable.

Data Availability Statement: The original contributions presented in this study are included in the article. Further inquiries can be directed to the corresponding author.

Conflicts of Interest: The authors declare no conflicts of interest.

# References

1. Ziegenhain, C.; Vieth, B.; Parekh, S.; Reinius, B.; Guillaumet-Adkins, A.; Smets, M.; Leonhardt, H.; Heyn, H.; Hellmann, I.; Enard, W. Comparative analysis of single-cell RNA sequencing methods. Mol. Cell 2017, 65, 631–643. [CrossRef]   
2. Zhang, H.; Lee, C.A.A.; Li, Z.; Garbe, J.R.; Eide, C.R.; Petegrosso, R.; Kuang, R.; Tolar, J. A multitask clustering approach for single-cell RNA-seq analysis in recessive dystrophic epidermolysis bullosa. PLoS Comput. Biol. 2018, 14, e1006053. [CrossRef]   
3. Villani, A.C.; Satija, R.; Reynolds, G.; Sarkizova, S.; Shekhar, K.; Fletcher, J.; Griesbeck, M.; Butler, A.; Zheng, S.; Lazo, S.; et al. Single-cell RNA-seq reveals new types of human blood dendritic cells, monocytes, and progenitors. Science 2017, 356, eaah4573. [CrossRef] [PubMed]   
4. Welch, J.D.; Hartemink, A.J.; Prins, J.F. SLICER: Inferring branched, nonlinear cellular trajectories from single cell RNA-seq data. Genome Biol. 2016, 17, 106. [CrossRef] [PubMed]   
5. Trapnell, C.; Cacchiarelli, D.; Grimsby, J.; Pokharel, P.; Li, S.; Morse, M.; Lennon, N.J.; Livak, K.J.; Mikkelsen, T.S.; Rinn, J.L. The dynamics and regulators of cell fate decisions are revealed by pseudotemporal ordering of single cells. The dynamics and regulators of cell fate decisions are revealed by pseudotemporal ordering of single cells. Nat. Biotechnol. 2014, 32, 381–386. [CrossRef] [PubMed]   
6. Macosko, E.Z.; Basu, A.; Satija, R.; Nemesh, J.; Shekhar, K.; Goldman, M.; Tirosh, I.; Bialas, A.R.; Kamitaki, N.; Martersteck, E.M.; et al. Highly parallel genome-wide expression profiling of individual cells using Nanoliter droplets. Cell 2015, 161, 1202–1214. [CrossRef]   
7. Kharchenko, P.V.; Silberstein, L.; Scadden, D.T. Bayesian approach to single-cell differential expression analysis. Nat. Methods 2014, 11, 740–742. [CrossRef]   
8. Van Dijk, D.; Sharma, R.; Nainys, J.; Yim, K.; Kathail, P.; Carr, A.J.; Burdziak, C.; Moon, K.R.; Chaffer, C.L.; Pattabiraman, D.; et al. Recovering gene interactions from single-cell data using data diffusion. Cell 2018, 174, 716–729. [CrossRef]   
9. Li, W.V.; Li, J.J. An accurate and robust imputation method scImpute for single-cell RNA-seq data. Nat. Commun. 2018, 9, 997. [CrossRef]   
10. Huang, M.; Wang, J.; Torre, E.; Dueck, H.; Shaffer, S.; Bonasio, R.; Murray, J.I.; Raj, A.; Li, M.; Zhang, N.R. SAVER: Gene expression recovery for single-cell RNA sequencing. Nat. Methods 2018, 15, 539–542. [CrossRef]

11. Gong, W.; Kwak, I.-Y.; Pota, P.; Koyano-Nakagawa, N.; Garry, D.J. DrImpute: Imputing dropout events in single cell RNA sequencing data. BMC Bioinform. 2018, 19, 220. [CrossRef]   
12. Abdi, H.; Williams, L.J. Principal component analysis. Wiley Interdiscip. Rev. Comput. Stat. 2010, 2, 433–459. [CrossRef]   
13. Halko, N.; Martinsson, P.G.; Tropp, J.A. Finding structure with randomness: Probabilistic algorithms for constructing approximate matrix decompositions. Soc. Ind. Appl. Math. 2011, 53, 217–288.   
14. Liu, C.; Wechsler, H. Comparative Assessment of Independent Component Analysis (ICA) for Face Recognition. In Proceedings of the Second International Conference on Audio- and Video-based Biometric Person Authentication, AVBPA’99, Washington, DC, USA, 22–24 March 1999.   
15. Wall, M.E.; Dyck, P.A.; Brettin, T.S. SVDMAN—Singular value decomposition analysis of microarray data. Bioinformatics 2001, 17, 566–568. [CrossRef] [PubMed]   
16. Lee, K.R.; Lin, X.; Park, D.C.; Eslava, S. Megavariate data analysis of mass spectrometric proteomics data using latent variable projection method. Proteomics 2003, 3, 1680–1686. [CrossRef]   
17. Jansen, J.J.; Hoefsloot, H.C.; Boelens, H.F.; van der Greef, J.; Smilde, A.K. Analysis of longitudinal metabolomics data. Bioinformatics 2004, 20, 2438–2446. [CrossRef]   
18. Scholz, M.; Gatzek, S.; Sterling, A.; Fiehn, O.; Selbig, J. Metabolite fingerprinting: Detecting biological features by independent component analysis. Bioinformatics 2004, 20, 2447–2454. [CrossRef]   
19. Lee, D.D.; Seung, H.S. Learning the parts of objects by non-negative matrix factorization. Nature 1999, 401, 788–791. [CrossRef]   
20. Elyanow, R.; Dumitrascu, B.; Engelhardt, B.E.; Raphael, B.J. netNMF-sc: Leveraging gene-gene interactions for imputation and dimensionality reduction in single-cell expression analysis. Genome Res. 2020, 30, 195–204.   
21. Xu, J.; Cai, L.; Liao, B.; Zhu, W.; Yang, J. CMF-Impute: An accurate imputation tool for single-cell RNA-seq data. Bioinformatics 2020, 36, 3139–3147. Erratum in Bioinformatics 2020, 36, 5563–5564.   
22. Ye, P.; Ye, W.; Ye, C.; Li, S.; Ye, L.; Ji, G.; Wu, X. scHinter: Imputing dropout events for single-cell RNA-seq data with limited sample size. Bioinformatics 2020, 36, 789–797. [CrossRef]   
23. Chawla, N.V.; Bowyer, K.W.; Hall, L.O.; Kegelmeyer, W.P. SMOTE: Synthetic minority over-sampling technique. J. Artif. Intell. Res. 2002, 16, 321–357. [CrossRef]   
24. Patel, A.P.; Tirosh, I.; Trombetta, J.J.; Shalek, A.K.; Gillespie, S.M.; Wakimoto, H.; Cahill, D.P.; Nahed, B.V.; Curry, W.T.; Martuza, R.L.; et al. Single-cell RNA-seq highlights intratumoral heterogeneity in primary glioblastoma. Science 2014, 344, 1396–1401. [CrossRef]   
25. Laurens, V.D.M.; Hinton, G. Visualizing Data using t-SNE. J. Mach. Learn. Res. 2008, 9, 2579–2605.   
26. Xue, Z.; Huang, K.; Cai, C.; Cai, L.; Jiang, C.-Y.; Feng, Y.; Liu, Z.; Zeng, Q.; Cheng, L.; Sun, Y.E.; et al. Genetic programs in human and mouse early embryos revealed by single-cell RNA sequencing. Nature 2013, 500, 593–597. [CrossRef]   
27. Joydeep, G.; Acharya, A. Cluster ensembles. Wiley Interdiscip. Rev.-Data Min. Knowl. Discov. 2011, 1, 305–315. [CrossRef]   
28. Leng, N.; Chu, L.-F.; Barry, C.; Li, Y.; Choi, J.; Li, X.; Jiang, P.; Stewart, R.M.; Thomson, J.A.; Kendziorski, C. Oscope identifies oscillatory genes in unsynchronized single-cell RNA-seq experiments. Nat. Methods 2015, 12, 947–950. [CrossRef]   
29. Peter, R.J. Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. J. Comput. Appl. Math. 1987, 20, 53–65. [CrossRef]   
30. Davies, D.L.; Bouldin, D.W. A cluster separation measure. IEEE Trans. Pattern Anal. Mach. Intell. 1979, PAMI-1, 224–227. [CrossRef]   
31. Li, H.; Courtois, E.T.; Sengupta, D.; Tan, Y.; Chen, K.H.; Goh, J.J.L.; Kong, S.L.; Chua, C.; Hon, L.K.; Tan, W.S.; et al. Reference component analysis of single-cell transcriptomes elucidates cellular heterogeneity in human colorectal tumors. Nat. Genet. 2017, 49, 708–718. Erratum in Nat. Genet. 2023, 55, 166. [CrossRef]   
32. Darmanis, S.; Sloan, S.A.; Zhang, Y.; Enge, M.; Caneda, C.; Shuer, L.M.; Gephart, M.G.H.; Barres, B.A.; Quake, S.R. A survey of human brain transcriptome diversity at the single cell level. Proc. Natl. Acad. Sci. USA 2015, 112, 7285–7290. [CrossRef]   
33. Hubert, L.; Arabie, P. Comparing Partitions. J. Classif. 1985, 2, 193–218. [CrossRef]   
34. Li, B.; Cai, L.; Liao, B.; Fu, X.; Bing, P.; Yang, J. Prediction of Protein Subcellular Localization Based on Fusion of Multi-view Features. Molecules 2019, 24, 919. [CrossRef]   
35. Li, L.; Sun, Y.; Luo, J.; Liu, M. Circulating immune cells and risk of osteosarcoma: A Mendelian randomization analysis. Front. Immunol. 2024, 15, 1381212. [CrossRef]   
36. Wang, J.; Luo, J.; Rotili, D.; Mai, A.; Steegborn, C.; Xu, S.; Jin, Z.G. SIRT6 Protects Against Lipopolysaccharide-Induced Inflammation in Human Pulmonary Lung Microvascular Endothelial Cells. Inflammation 2024, 47, 323–332. [CrossRef]   
37. He, Y.; Guo, Y.; Liang, X.; Hu, H.; Xiong, X.; Zhou, X. Single-Cell Transcriptome and Microbiome Profiling Uncover Ileal Immune Impairment in Intrauterine Growth-Retarded Piglets. Curr. Pharm. Des. 2025, 32, 20. [CrossRef]   
38. Rehman, M.U.; Abbas, Z.; Ullah, F.; Hussain, I. AttnW2V-Enhancer: Leveraging attention and Word2Vec for enhanced enhancer prediction. Comput. Struct. Biotechnol. J. 2025, 27, 3275–3284. [CrossRef]

39. Abbas, Z.; Rehman, M.U.; Tayara, H.; Lee, S.W.; Chong, K.T. m5C-Seq: Machine learning-enhanced profiling of RNA 5-methylcytosine modifications. Comput. Biol. Med. 2024, 182, 109087. [CrossRef]   
40. Ebenezer, O.; Oyebamiji, A.K.; Olanlokun, J.O.; Tuszynski, J.A.; Wong, G.K.-S. Recent Update on siRNA Therapeutics. Int. J. Mol. Sci. 2025, 26, 3456. [CrossRef]   
41. Jiang, D.; Ao, C.; Li, Y.; Yu, L. Feadm5C: Enhancing prediction of RNA 5-Methylcytosine modification sites with physicochemical molecular graph features. Genomics 2025, 117, 111037. [CrossRef]   
42. Shirkhorshidi, A.S.; Aghabozorgi, S.; Wah, T.Y. A Comparison Study on Similarity and Dissimilarity Measures in Clustering Continuous Data. PLoS ONE 2015, 10, e0144059. [CrossRef] [PubMed]   
43. Wang, L.; Zhang, Y.; Feng, J. On the Euclidean distance of images. IEEE Trans. Pattern Anal. Mach. Intell. 2005, 27, 1334–1339. [CrossRef] [PubMed]   
44. Oh, J.H.; Gao, J.; Rosenblatt, K. Biological Data Outlier Detection Based on Kullback-Leibler Divergence. In Proceedings of the IEEE International Conference on Bioinformatics and Biomedicine, Philadephia, PA, USA, 13–15 November 2008.   
45. Seshadri, V. The Inverse Gaussian Distribution: Statistical Theory and Applications; Springer: New York, NY, USA, 1999.   
46. Lizama, C. The Poisson distribution, abstract fractional difference equations, and stability. Proc. Am. Math. Soc. 2017, 145, 3809–3827. [CrossRef]

Disclaimer/Publisher’s Note: The statements, opinions and data contained in all publications are solely those of the individual author(s) and contributor(s) and not of MDPI and/or the editor(s). MDPI and/or the editor(s) disclaim responsibility for any injury to people or property resulting from any ideas, methods, instructions or products referred to in the content.