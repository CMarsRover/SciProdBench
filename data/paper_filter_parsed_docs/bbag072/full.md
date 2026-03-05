# Imputing missing values in single-cell RNA-sequencing data: a statistical and machine learning-based approach

AFM Shamsuzzaman 1 , Sumanta Ray2, *, Anirban Mukhopadhyay 3,

1Department of Computer Science, Raja Rammohun Roy Mahavidyalaya, Radhanagar, Nangulpara, Hooghly, West Bengal 712406, India 2Data Science, The West Bengal National University of Juridical Sciences, Salt Lake City, Kolkata, West Bengal 700106, India 3Department of Computer Science and Engineering, University of Kalyani, Kalyani, Nadia, West Bengal 741235, India

*Corresponding authors. Sumanta Ray, Data Science, The West Bengal National University of Juridical Sciences, Salt Lake City, Kolkata, West Bengal 700106, India. E-mail: sumantaray@nujs.edu; Anirban Mukhopadhyay, Department of Computer Science and Engineering, University of Kalyani, Kalyani, Nadia, West Bengal 741235, India. E-mail: anirban@klyuniv.ac.in.

# Abstract

Single-cell RNA sequencing (scRNA-seq) offers a powerful tool to capture gene expression patterns within individual cells. However, due to the limited RNA content within cells, dropout events occur, resulting in a substantial number of zero counts in the single-cell expression matrix. To address this issue, we propose a novel method called single-cell dropout detection and imputation (scDDI). This method identifies dropout events using a Poisson–negative binomial mixture model and subsequently imputes the missing values using a decision tree regression model. We evaluate the performance of scDDI on both simulated and real scRNA-seq datasets, demonstrating its superiority over established single-cell imputation techniques. Notably, scDDI significantly improves dropout detection, leading to enhanced performance in various downstream analysis tasks like gene expression recovery, cell clustering, and cell subpopulation identification.

Keywords single-cell RNA-sequencing, dropout, imputation, regression, clustering, downstream analysis

# Introduction

Single-cell RNA sequencing (scRNA-seq) technology enhances traditional gene expression profiling by enabling high-throughput transcriptomic analysis at the single-cell level [1]. However, a significant challenge in scRNA-seq is the sparsity of the gene expression matrix that contains numerous zero or near-zero values. These zeros arise primarily due to the dropout effect [2], where incomplete RNA capture results in undetected gene expression. Since many downstream analyses [3] in scRNA-seq rely on accurate gene expression estimates, imputing missing values is essential. This task is particularly challenging because zero-valued gene expression measurements arise from two distinct sources: (i) biological zeros, representing the genuine absence of gene expression in a cell at the time of sequencing, and (ii) technical zeros, caused by incomplete transcript capture, wherein a gene is expressed but remains undetected. Effective imputation approaches must, therefore, first discriminate between technical dropouts and true biological absence, and subsequently estimate the missing expression levels with high accuracy.

A wide range of computational methods [4, 5] have been developed for imputation, which can be broadly categorized into four main groups [6]: (i) data smoothing methods, (ii) model-based methods,

(iii) low-rank matrix-based methods, and (iv) deep learning-based methods.

Data smoothing methods typically estimate missing gene expression values by leveraging information from similar cells. Examples of such methods include DrImpute [7], kNNImpute [8], MAGIC [9], PRIME [10], and scNPF [11]. DrImpute identifies clusters of similar cells and imputes dropout values by averaging the gene expression levels within these clusters. The Weighted k-Nearest Neighbors Imputation method (kNNImpute) selects genes with expression patterns similar to the gene affected by dropout to estimate the missing values. MAGIC applies the concept of thermal diffusion, imputing dropout values by constructing graphs that capture the relationships among similar cells. PRIME builds cell-type-specific subnetworks to estimate missing expression levels, thereby improving the separation of cell types and enhancing downstream visualization. scNPF integrates prior gene interaction networks with single-cell measurements to combine global topological structure with context-specific variation.

Model-based methods address imputation by explicitly modeling gene expression as a mixture of distributions corresponding to biological expression and dropout events. Notable examples include scImpute [12], SAVER [13], SAVER-X [14], scDoc [15], and BISCUIT [16].

scImpute employs a Gaussian distribution to model true gene expression and a Gamma distribution for dropout events, using the Expectation–Maximization (EM) [17] algorithm to estimate model parameters and impute missing values. SAVER adopts a Poisson–Gamma mixture with a Bayesian prior to borrow strength across genes and estimate true expression values, whereas SAVER-X extends this framework by incorporating information from a pretrained deep autoencoder to facilitate transfer learning across datasets. scDoc similarly employs a probabilistic mixture formulation to correct for dropout noise while preserving biological structure. BISCUIT adopts a hierarchical Bayesian mixture model with cell-specific scaling factors integrated into a hierarchical Dirichlet process [18].

Low-rank matrix-based methods recover gene expression by exploiting linear dependencies among cells and reconstructing the expression matrix from a low-rank approximation. Representative approaches include Adaptively thresholded Low-Rank Approximation (ALRA) [19], McImpute [20], single-cell Robust Matrix Decomposition (scRMD) [21], cell sub-population based bounded low-rank (PBLR) [22], and WEighted Decomposition of Gene Expression (WEDGE) [23]. ALRA applies singular value decomposition to generate a low-rank representation of the observed matrix, replacing entries below a predefined threshold with zeros. McImpute treats dropout recovery as a matrix completion problem using nuclear norm minimization [24] to separate true from technical zeros. scRMD performs robust matrix decomposition to impute missing entries while mitigating noise with minimal parametric assumptions. PBLR accounts for cellular heterogeneity by partitioning cells into subpopulations before applying bounded low-rank recovery within each group. WEDGE employs weighted matrix factorization to better preserve cell–cell and gene–gene correlations in highly sparse datasets.

Deep learning-based methods infer the potential spatial representation of cells using established deep learning techniques and then reconstruct the observed expression matrix from this estimated space. Examples of such methods include deep count autoencoder (DCA) [25], DeepImpute [26], scVI [27], scGNN [28], and scScope [29]. DCA extends the conventional autoencoder by integrating a noise model into its loss function to account for dropouts. DeepImpute is a neural networkbased approach employing dropout layers and tailored loss functions to learn data patterns for accurate imputation. scVI employs stochastic optimization and deep neural networks to model gene expression distributions by aggregating information across similar cells and genes, while explicitly correcting for batch effects and limited sensitivity. scGNN formulates imputation as a graph learning task, propagating information across cellular neighborhoods via graph neural networks [30]. scScope adopts a recurrent denoising framework to reconstruct large-scale single-cell data and improve cell-type resolution.

Despite significant progress, scRNA-seq imputation methods differ in their underlying assumptions and behavior. Smoothing approaches are efficient but prone to oversmoothing; model-based methods rely on restrictive distributional assumptions; low-rank recovery captures global linear structure but not local nonlinear relationships; and deep learning frameworks require large datasets and lack interpretability. These limitations motivate hybrid approaches that integrate dropout modeling with mechanisms that preserve cellular heterogeneity and local transcriptional context.

In this article, we introduce single-cell RNA-seq dropout detection and imputation (scDDI), a hybrid framework built on three core steps: (i) estimating dropout probabilities with a PNB model and computing cell–cell similarity through a dropout-aware weighted

cosine similarity; (ii) identifying the most relevant neighboring cells; and (iii) imputing missing values using a decision tree regressor that captures local expression patterns. What distinguishes scDDI from existing approaches is its combination of dropout-aware similarity learning, in which gene–cell-specific dropout probabilities directly influence neighborhood construction, and a local nonlinear imputation strategy that adapts to the transcriptional context of each cell. Instead of global probabilistic predictions or gene–gene network models, scDDI performs local, dropout-aware imputation using decision tree regression within dynamically selected neighborhoods. This enables flexible, nonlinear recovery with respect to each cell’s local transcriptional context. Together, these components form a coherent and nontrivial framework that handles sparsity more effectively than traditional smoothing, global models, or deeplearning-based imputation methods.

Across seven simulated and seven real scRNA-seq datasets, scDDI shows consistent gains in multiple aspects of performance. It improves expression recovery [Pearson and Spearman correlations, root mean square error (RMSE), and mean absolute error (MAE)], enhances clustering accuracy [adjusted rand index (ARI) [31] and normalized mutual information (NMI) [32]], and achieves strong precision, recall and F1-score in identifying dropout events. Visualizations via UMAP [33] embeddings further confirm that scDDI produces clearer subpopulation structure while preserving biologically meaningful markergene patterns [34]. Even when numerical improvements are moderate, the gains are statistically robust and translate into better separation of cell types and more stable downstream analyses. Overall, the results suggest that scDDI offers a balanced, interpretable, and reliable imputation strategy for diverse scRNA-seq applications.

# Materials and methods

# Formal details and background

The scDDI framework is structured around three key steps.

# Calculation of dropout probabilities

Identifying dropout events accurately is essential for effective imputation in gene expression data. Zeros in the expression matrix can arise from two sources: technical dropouts, where a gene is expressed but not detected due to incomplete RNA capture, and biological zeros, where the gene is genuinely not expressed. Differentiating between these is challenging, especially for values close to zero.

scDDI employs a Poisson–negative binomial (PNB) mixture model to differentiate dropouts from true biological zeros. The Poisson component models dropout events, while the negative binomial (NB) component captures genuine gene expression. The PNB density function is defined as:

$$
f _ {\mathrm {P N B}} \left(y _ {i}; \lambda_ {i}, \mu_ {i}, \phi , \pi_ {i}\right) = \pi_ {i} f _ {\mathrm {P o i s}} \left(y _ {i}; \lambda_ {i}\right) + \left(1 - \pi_ {i}\right) f _ {\mathrm {N B}} \left(y _ {i}; \mu_ {i}, \phi\right), \tag {1}
$$

where $\pi _ { i }$ is the dropout probability for gene $g$ in cell $i , \lambda _ { i }$ is the Poisson mean, and $\mu _ { i }$ and $\phi$ denote the NB mean and dispersion parameters, respectively. To adjust for library size variability affecting dropout rates, scDDI models these parameters using generalized linear models with log-linear links [35].

The dropout probability $d _ { i }$ for each observed count is computed as:

$$
d _ {i} = \frac {\hat {\pi} _ {i} \hat {f} _ {\mathrm {P o i s}} \left(y _ {i} ; \hat {\lambda} _ {i}\right)}{\hat {\pi} _ {i} \hat {f} _ {\mathrm {P o i s}} \left(y _ {i} ; \hat {\lambda} _ {i}\right) + \left(1 - \hat {\pi} _ {i}\right) \hat {f} _ {\mathrm {N B}} \left(y _ {i} ; \hat {\mu} _ {i} , \hat {\phi}\right)}, \tag {2}
$$

where $\hat { \pi } _ { i } , \hat { \lambda } _ { i } , \hat { \mu } _ { i } ,$ and $\hat { \phi }$ are parameters estimated via an EM algorithm [17]. Counts with $d _ { i } ~ > ~ 0 . 5$ are classified as dropouts and subject to imputation.

# Evaluation of cell-to-cell similarities

scDDI employs weighted cosine similarity (WCS) that integrates dropout probabilities into the conventional cosine similarity. Traditional cosine similarity measures the cosine of the angle between two nonzero vectors in an inner product space [36]. Incorporating dropout probabilities refines similarity estimation by accounting for missing values.

The WCS between cells i and $j$ over $p$ genes is defined as:

$$
s _ {i j} = \frac {\sum_ {g = 1} ^ {p} w _ {g} y _ {g i} y _ {g j}}{\sqrt {\sum_ {g = 1} ^ {p} w _ {g} y _ {g i} ^ {2}} \sqrt {\sum_ {g = 1} ^ {p} w _ {g} y _ {g j} ^ {2}}}, \tag {3}
$$

where the weight $w _ { g } = 1$ if both $y _ { g i }$ and $y _ { g j }$ are either true expression or dropout values; otherwise, $w _ { g }$ equals the dropout rate of gene $g$ . This weighting scheme assigns lower weights to “questionable” gene pairs with low dropout rates, increasing similarity scores $s _ { i j }$ , while higher dropout rates yield larger weights, reducing $s _ { i j }$ . This reflects the assumption that dropout events in genes with low dropout frequency exert greater influence on cell-to-cell similarity.

# Imputation using decision tree regression

scDDI employs decision tree regression [37] to impute missing gene expression values affected by dropout. The methodology comprises:

Input features: Cells similar to the target cell are identified via WCS, with pairs exceeding a predefined threshold considered analogous. The regressor input includes WCS scores and observed gene expression values from these similar cells, based on the assumption that closely related cells exhibit correlated expression patterns.   
• Output features: The model predicts imputed expression values for the gene in the target cell, reconstructing gene profiles by leveraging information from analogous cells to mitigate dropoutinduced missingness.   
Hyperparameter settings: The model was implemented with DecisionTreeRegressor from scikit-learn [38]. Key hyperparameters, including maximum tree depth and minimum samples per leaf, were optimized via five-fold cross-validation to balance model complexity and prevent overfitting. In our experiments, the maximum tree depth was set to 15, and the minimum samples per leaf was set to 10, providing robust imputation performance across datasets   
• Model training and validation: The decision tree regressor was trained on observed expressions of similar cells using a training-test split. Hyperparameters were optimized via five-fold cross-validation to prevent overfitting. Imputation accuracy was assessed on the test set using RMSE and Spearman correlation. The finalized model was then applied to impute missing values in the original expression matrix.

# Workflow

The workflow of the proposed scDDI method is illustrated in Fig. 1. Following subsections discussed the important steps:

# Preprocessing of raw datasets

scRNA-seq datasets were obtained from publicly available repositories and represented as a matrix $E _ { g \times c } ,$ , where $g$ denotes the number of genes and $c$ denotes the number of cells. Each element $E _ { i j }$ corresponds to the observed expression count of the ith gene in the jth cell. Quality control was performed by defining a cell as “highquality” if it expressed $> 1 0 0 0$ genes, and a gene as “high-quality” if it exhibited a read count ${ > } 5$ in at least $5 \%$ of the cells in which it was expressed. The resulting filtered matrix $E$ , containing only high-quality genes and cells, was normalized using Linnorm [39], a normalization method based on linear modeling and normality transformation. The normalized matrix $E _ { g \times c } ^ { \prime }$ was subsequently logtransformed using a $\log _ { 2 }$ function with a pseudo-count of 1. To extract informative features for downstream analysis, the top 1000 highly variable genes (HVGs) were identified using Seurat’s HVG selection procedure [40].

# Calculation of dropout probability matrix

We estimated the dropout probability for each cell–gene pair from the normalized gene expression matrix using the PNB mixture model. The resulting dropout probability matrix, $D _ { g \times c }$ , comprises $g$ genes and c cells, where each element $D _ { i j }$ represents the probability that the observed count of gene i in cell $j$ is a dropout. A value of $D _ { i j } > 0 . 5$ was considered indicative of a dropout event to be imputed. (See Fig. 1A for details.)

# Calculation of cell-to-cell similarity matrix

Cell-to-cell similarity is computed via a WCS integrating normalized expression and dropout probabilities, yielding a similarity matrix $S _ { C \times C }$ where each element $S _ { i j }$ denotes similarity between cells $c _ { i }$ and $c _ { j }$ . A dynamic cutoff is applied based on the sim.cut percentile of the similarity distribution (by default, the 75th percentile). Cells with similarity values above this threshold are considered sufficiently similar and are subsequently used for imputation. For each dropout event in gene $g$ of a target cell, missing values are imputed using the expression profiles of the top $k$ most similar cells that exceed the similarity cutoff. The parameter $k$ is defined relative to the smallest expected subpopulation size: larger values of $k$ are recommended when imputing within well-separated clusters, whereas smaller values are preferable when capturing fine-grained heterogeneity or rare subpopulations (Fig. 1A).

# Finding gene expression of the similar cells

From the dropout probability matrix, cells requiring imputation within the gene expression matrix are identified. Specifically, for a given cell $C _ { j }$ , if the dropout probability $D _ { i j }$ for gene i exceeds 0.5, the corresponding expression value $E _ { i j }$ is designated for imputation. Subsequently, similar cells to $C _ { j }$ are determined based on the cell-tocell similarity matrix, and the expression values of gene i in these analogous cells, denoted as $E _ { i 1 } , E _ { i 2 } , \dots$ , are retrieved to inform the imputation process. (See Fig. 1B for details.)

# Imputation using decision tree regression model

Missing gene expression values in cells with identified dropout events are imputed using a decision tree regression approach. For each gene with a dropout event in the target cell, expression values from the most similar cells (e.g. $E _ { i 1 } , E _ { i 2 }$ , etc.) are leveraged based on the premise that closely related cells share correlated gene expression profiles. The observed expression values from these similar cells constitute the training dataset, while the missing values in the target

![](images/8ae6aeaa2ab874ebef3cf48be3c7a335bfea437f6dbbef2c39e7a740adec6d12.jpg)

![](images/292b22a4e73336a20688050f1125fd1fbde6f40fd40df1d63016907ae6e50013.jpg)

![](images/c52ef9b1a8c041bab5350e3d044e3f02634e433dd5dc703f7fbe83ca2afdecf5.jpg)  
Figure 1 Overall workflow of scDDI: (A) Dropout probabilities are estimated using a PNB model from the preprocessed expression matrix. WCS is used to compute the cell-to-cell similarity matrix. (B) After detecting dropout at gene $g _ { i }$ in cell $c _ { j } ,$ similar cells of $c _ { j }$ are identified and the expression values of gene $g _ { i }$ for those cells are collected. (C) A decision tree regressor is used to impute the value of gene $g _ { i }$ in cell $c _ { j }$ based on the expression values of similar cells.

cell form the test dataset. A decision tree regressor is trained on the observed data to model the relationship between gene expression values. Subsequently, this trained model is employed to predict the

missing expression values in the target cell. The predicted values are then integrated into the original gene expression matrix as imputed values (Fig. 1C).

Table 1 Summary of simulated datasets for clustering evaluation   

<table><tr><td>Dataset</td><td>Group proportions</td><td>DE proportions</td><td>No. of genes</td><td>No. of cells</td></tr><tr><td>Dataset 1</td><td>(0.8, 0.1, 0.1)</td><td>(0.6, 0.2, 0.2)</td><td>5000</td><td>500</td></tr><tr><td>Dataset 2</td><td>(0.6, 0.2, 0.1, 0.1)</td><td>(0.5, 0.2, 0.2, 0.1)</td><td>8000</td><td>800</td></tr><tr><td>Dataset 3</td><td>(0.6, 0.2, 0.2)</td><td>(0.6, 0.3, 0.1)</td><td>6000</td><td>400</td></tr><tr><td>Dataset 4</td><td>(0.7, 0.2, 0.1)</td><td>(0.7, 0.2, 0.1)</td><td>10 000</td><td>600</td></tr><tr><td>Dataset 5</td><td>(0.8, 0.1, 0.1)</td><td>(0.5, 0.3, 0.2)</td><td>6000</td><td>2000</td></tr><tr><td>Dataset 6</td><td>(0.5, 0.2, 0.2, 0.1)</td><td>(0.4, 0.2, 0.2, 0.2)</td><td>10 000</td><td>5000</td></tr><tr><td>Dataset 7</td><td>(0.6, 0.2, 0.2)</td><td>(0.6, 0.2, 0.2)</td><td>8000</td><td>2000</td></tr></table>

# Algorithm

The procedural steps of scDDI are summarized in Algorithm 1.

Algorithm 1 Single-Cell Dropout Detection and Imputation (scDDI)

Input: Preprocessed unimputed sparse Data Matrix D

Output: Imputed data matrix $D ^ { \prime }$

1: $\mathbf { D _ { i j } }  p , \ u { \triangleright } \mathbf { D _ { i j } }$ will hold dropout probability $( p )$ of gene $G _ { i }$ in cell $C _ { j }$   
2: $\mathbf { S _ { i j } }  W C S ( C _ { i } , C _ { j } )$ ,  $S _ { i j }$ is the WCS between cell $C _ { i }$ with cell $C _ { j }$   
3: if $D _ { i j } > 0 . 5$ , then there is a dropout at Gene $G _ { i }$ and cell $C _ { j }$ ), find the similar cells of $C _ { j }$ using the similarity matrix whose each element is $[ S ] _ { i j }$ . Consider the expression of gene $g _ { i }$ at cells $C _ { j } \mathrm { s }$ where $c _ { j } \gets$ arg $m a x _ { c _ { j } } ( S _ { i j } )$ . Let this is denoted as $E = e x p r s g _ { i } ( c _ { j } , g _ { i } )$ .   
4: Train a decision tree model DT using expression of $g _ { i }$ at all $C _ { j } \mathrm { s }$ . $D ^ { \prime } [ g _ { i } , c _ { j } ] \gets D T ( E , c _ { j } )$ .   
5: Return imputed matrix $D ^ { \prime }$

# Results and discussions

This section reports the empirical evaluation of scDDI across both simulated and real scRNA-seq datasets, with comparative benchmarking against state-of-the-art imputation approaches. Performance was assessed in terms of expression recovery (Pearson/Spearman correlations, RMSE, and MAE), clustering accuracy (ARI and NMI), and dropout detection (precision, recall, and F1-score). Statistical robustness was established through $9 5 \%$ confidence intervals and Wilcoxon signed-rank tests. In addition, visualization via UMAP embeddings and marker-gene analyses illustrates that scDDI preserves biologically meaningful structure and cellular heterogeneity.

# Clustering performance and expression recovery on simulated data

# Clustering performance evaluation

We evaluated scDDI using seven synthetic scRNA-seq datasets generated with the splatSimulate function from the Splatter R package [41], designed to emulate realistic single-cell profiles with heterogeneous populations, variable gene expression, and dropout noise. Datasets were simulated with the “groups” method, predefined cell proportions, and specified proportions of differentially expressed (DE)genes [42]. Outlier genes were excluded by setting out.prob to zero. The configurations, spanning a range of cell-type complexities and expression dynamics, are summarized in Table 1.

We benchmarked scDDI against nine state-of-the-art imputation methods in addition to the raw data. Louvain clustering [43] was performed using Seurat [40], and clustering quality was assessed via

ARI [31] and NMI [32]. As shown in Tables 2 and 3, scDDI consistently achieved higher ARI and NMI scores than the unimputed baseline and performed competitively with or better than leading benchmarks.

For ARI, scDDI raised Dataset 1 from 0.160 in the raw data to 0.320, achieved the highest score of 0.630 in Dataset 7, and performed strongly across the remaining datasets—ranking close behind DrImpute at 0.500 in Dataset 2 and DeepImpute at 0.576 in Dataset 3. In Dataset 6, DeepImpute and scImpute both reached 0.736, whereas scDDI achieved 0.700. Methods such as MAGIC and scDoc generally underperformed, especially under high dropout.

NMI results showed similar patterns. scDDI improved Dataset 1 from 0.505 to 0.630 and matched the highest score of 0.820 in Dataset 7. DeepImpute performed well in Dataset 3 with 0.799, while DrImpute reached 0.775 in Dataset 2. In contrast, scDoc, ALRA, and MAGIC exhibited consistently weaker NMI recovery. Across datasets, scDDI preserved biologically meaningful structures and sharpened separation between closely related subpopulations, supporting rare-cell detection [44] under dropout noise.

Figure 2 presents UMAP [33] visualizations of Dataset 1 for the raw data and after imputation with scDDI and comparison methods, illustrating that scDDI yields clearer and more coherent clustering boundaries. An analogous UMAP visualization for Dataset 7, demonstrating the effect of scDDI and competing methods on a larger simulated dataset, is presented in Supplementary Fig. S1. Overall, scDDI substantially enhances clustering accuracy and improves the delineation of cell subpopulations [45] in simulated datasets, particularly under moderate to high dropout levels. By maintaining a balance between dropout correction and biological signal preservation, scDDI not only rivals or surpasses DeepImpute and DrImpute but also consistently outperforms ALRA, MAGIC, scDoc, and scVI. These results underscore scDDI’s robustness in recovering fine-grained cellular heterogeneity from noisy single-cell data.

# Expression recovery

To evaluate the robustness and accuracy of our proposed imputation method under varying dropout conditions, we simulated six scRNAseq datasets with the widely used R package Splatter [41], with controlled dropout rates of $3 0 \%$ , $4 0 \%$ , $5 0 \%$ , $6 0 \%$ , $7 0 \%$ , and $8 0 \%$ . The simulation included group structures and DE [42] genes to mimic realistic biological scenarios. Dropout was manually applied to the raw count matrix to precisely control sparsity, while the original, unperturbed count matrix was retained as the ground truth.

Imputation accuracy was quantitatively evaluated using the Pearson correlation coefficient, measuring the degree of linear agreement between imputed and ground truth expression values, and the Spearman rank correlation coefficient, evaluating the monotonic

Table 2 ARI scores for raw and imputed data on simulated datasets   

<table><tr><td>Dataset</td><td>Raw</td><td>scDDI</td><td>scImpute</td><td>DrImpute</td><td>scDoc</td><td>scRMD</td><td>ALRA</td><td>MAGIC</td><td>SAVER</td><td>DeepImpute</td><td>scVI</td></tr><tr><td>Dataset 1</td><td>0.160</td><td>0.320</td><td>0.190</td><td>0.210</td><td>0.130</td><td>0.200</td><td>0.150</td><td>0.100</td><td>0.160</td><td>0.305</td><td>0.14</td></tr><tr><td>Dataset 2</td><td>0.330</td><td>0.360</td><td>0.327</td><td>0.500</td><td>0.240</td><td>0.390</td><td>0.407</td><td>0.155</td><td>0.320</td><td>0.399</td><td>0.246</td></tr><tr><td>Dataset 3</td><td>0.526</td><td>0.540</td><td>0.450</td><td>0.570</td><td>0.370</td><td>0.449</td><td>0.320</td><td>0.180</td><td>0.430</td><td>0.576</td><td>0.23</td></tr><tr><td>Dataset 4</td><td>0.290</td><td>0.330</td><td>0.280</td><td>0.365</td><td>0.260</td><td>0.300</td><td>0.190</td><td>0.140</td><td>0.290</td><td>0.365</td><td>0.193</td></tr><tr><td>Dataset 5</td><td>0.088</td><td>0.110</td><td>0.090</td><td>0.180</td><td>0.110</td><td>0.100</td><td>0.210</td><td>0.070</td><td>0.130</td><td>0.170</td><td>0.07</td></tr><tr><td>Dataset 6</td><td>0.525</td><td>0.700</td><td>0.736</td><td>0.710</td><td>0.199</td><td>0.700</td><td>0.560</td><td>0.130</td><td>0.710</td><td>0.736</td><td>0.367</td></tr><tr><td>Dataset 7</td><td>0.288</td><td>0.630</td><td>0.498</td><td>0.617</td><td>0.270</td><td>0.480</td><td>0.460</td><td>0.120</td><td>0.500</td><td>0.360</td><td>0.193</td></tr></table>

Table 3 NMI scores for raw and imputed data on simulated datasets   

<table><tr><td>Dataset</td><td>Raw</td><td>scDDI</td><td>scImpute</td><td>DrImpute</td><td>scDoc</td><td>scRMD</td><td>ALRA</td><td>MAGIC</td><td>SAVER</td><td>DeepImpute</td><td>scVI</td></tr><tr><td>Dataset 1</td><td>0.505</td><td>0.630</td><td>0.530</td><td>0.540</td><td>0.470</td><td>0.537</td><td>0.486</td><td>0.424</td><td>0.492</td><td>0.625</td><td>0.467</td></tr><tr><td>Dataset 2</td><td>0.690</td><td>0.700</td><td>0.688</td><td>0.775</td><td>0.610</td><td>0.730</td><td>0.735</td><td>0.540</td><td>0.685</td><td>0.720</td><td>0.63</td></tr><tr><td>Dataset 3</td><td>0.750</td><td>0.750</td><td>0.720</td><td>0.798</td><td>0.670</td><td>0.720</td><td>0.620</td><td>0.522</td><td>0.715</td><td>0.799</td><td>0.567</td></tr><tr><td>Dataset 4</td><td>0.614</td><td>0.632</td><td>0.594</td><td>0.660</td><td>0.584</td><td>0.620</td><td>0.520</td><td>0.465</td><td>0.614</td><td>0.668</td><td>0.53</td></tr><tr><td>Dataset 5</td><td>0.400</td><td>0.430</td><td>0.410</td><td>0.500</td><td>0.430</td><td>0.430</td><td>0.510</td><td>0.350</td><td>0.450</td><td>0.498</td><td>0.371</td></tr><tr><td>Dataset 6</td><td>0.750</td><td>0.877</td><td>0.880</td><td>0.880</td><td>0.580</td><td>0.877</td><td>0.780</td><td>0.520</td><td>0.880</td><td>0.670</td><td>0.697</td></tr><tr><td>Dataset 7</td><td>0.562</td><td>0.820</td><td>0.750</td><td>0.820</td><td>0.590</td><td>0.740</td><td>0.690</td><td>0.470</td><td>0.750</td><td>0.650</td><td>0.533</td></tr></table>

![](images/3f46066954febee831fcee1d5a14296e856c70b51d461ee0754850f3ff5b7289.jpg)

![](images/80b84a91e8e4cb49ebc8e32192fac6a7d66653e5cdbb9a43682b601d3cc7ef55.jpg)

![](images/dc3bd42d3f9f1bea67ab77cded8107c84655e7d5dd53e870c6bfc0a32b907fbb.jpg)

![](images/c3c8cea205076cf7373a3423c97e0b1a4f21ed1f08f84efeec00ecedb00953a4.jpg)

![](images/456d8be99367429f2a82e9e54693d9c8ed2892fa16c5db0d213e8c2d177b4d88.jpg)

![](images/3f6adb1271bda4503daa5b7ac435d1ff7f61cb9e3200f136919b124f40a6c1bc.jpg)

![](images/1908dc0f916180a96f2aaa15234789bd7194c3fe542e7307380b18bea37105c8.jpg)

![](images/9d01aa25c9b07ae99a92ccf4d319ba4eddbb83f21a01a0bf4ee15bdcca9a724e.jpg)

![](images/a2c3022af285383edf88fb1bdedc678db7ff86e10f780d988642b2d5e4ebe9f1.jpg)

![](images/07d047e779ba53cb3c1bb5c40b480fca5d0b4856aea697c28b8c491136151337.jpg)

![](images/cd615205a15ca1c6b92b129b5e79fcf26798f333cd4f2698c04971b8db76eb61.jpg)

![](images/27900dc25ab88faa28702e1ad54db4d0cdf7b7de853dbce11ca0fe3f00ebde32.jpg)  
UMAP1   
UMAP1   
UMAP1   
Figure 2 Comparison of clustering results on the imputed Simulated Dataset 1 across eleven methods: the raw data, scDDI, and nine other state-ofthe-art approaches.

consistency of gene expression recovery irrespective of linearity. To assess the comparative performance of the proposed method, Pearson and Spearman correlation coefficients were computed for scDDI and nine state-of-the-art imputation methods—scImpute [12], DrImpute [7], scDoc [15], scRMD [21], ALRA [19], MAGIC [9], SAVER [13], DeepImpute [26], and scVI [27] across all simulated dropout levels. The comparative results are summarized as Pearson and Spearman bar plots in Figs 3 and 4, respectively. The corresponding numerical values for Pearson and Spearman correlations are provided in Supplementary Tables S1 and S2, respectively.

From these figures, it is evident that both Pearson and Spearman correlation coefficients declined across all methods as the dropout rate increased. Nevertheless, the proposed method, scDDI, consistently achieved higher correlations than most competitors. For example, at a dropout rate of $4 0 \%$ , scDDI reached a Pearson correlation of 0.964 and a Spearman correlation of 0.91. Even under severe dropout at $8 0 \%$ , scDDI maintained a Pearson correlation of 0.72 and a Spearman correlation of 0.72, surpassing the majority of alternative approaches.

Overall, two bar plots clearly demonstrate the robustness and reliability of scDDI, particularly under high levels of sparsity. Its

![](images/fb08817f06fe4c76b38da6478427099dcd345e604b01ff37252ef26c3d886c00.jpg)

![](images/b6a89cac157973ece409f288575c5237c33bd4970ae809d2b7b33e70206b9561.jpg)

![](images/d92a8c84a68cf0f36078d4630a5768707e6e382d292b8267253ea4da7915c919.jpg)

![](images/d57bdfcaa11ed98193e29c71fc793eed2828ee4d823cbda3718a215eaf78b2fb.jpg)

![](images/a84f3ec1e20955aaa638b515c0dc7ee78c381bc879ee64e9393cab90952a995d.jpg)

![](images/e112ab96945a6e327641861137178e26045c46fc9df47cbf6f075de46815af8d.jpg)  
Figure 3 Pearson correlation between the real and imputed values of the simulated data under different dropout rates, where higher correlation coefficients indicate better imputation performance.

![](images/23ea5907e910b742c0c66ab1d4bc748b91f9a6a5be1dfd4053fd2a99cb579ead.jpg)

![](images/b475beb6197adc64e1b034b3046e26ab2732c856221c201bc55ad14df4127617.jpg)

![](images/9d44afd4692fd77330f0df85d8638965a6f346b853b45a5adfefec4641ca103d.jpg)

![](images/f3dee8b87573d07c3a18e7510f3a756ed49d3ae6f08206de4689387bd1f1087e.jpg)

![](images/3d6acf50c13dedff80eed0cc153932eee40650565c2e2437c309b3ddd6e0d23a.jpg)

![](images/a336a8ac2a50b0f18c0a9fdeabc8e561fec3ba7d4ebfddc941306df9a73a161b.jpg)  
Figure 4 Spearman rank correlation between the real and imputed values of the simulated data under different dropout rates, where higher correlation coefficients indicate better imputation performance.

consistently strong performance across both correlation measures suggests substantial potential for application in real-world scRNA-seq analyses, where dropout remains a pervasive challenge.

description of these datasets is provided in Supplementary Section S2.2. We retain these data to know the efficacy of our method in both small and large scRNA-seq data.

# Clustering performance and expression recovery on real-life scRNA-seq datasets

# Overview of datasets

We have used seven public benchmark scRNA-seq datasets: Yan [46], Ting [47], Goolam [48], Pollen [49], Darmanis [50], Melanoma [51], and PBMC [52]. Table 4 shows a summary of the used datasets. A detailed

# Clustering performance evaluation

We assessed the impact of scDDI on downstream clustering performance across seven benchmark scRNA-seq datasets spanning diverse tissues and sequencing platforms. The evaluation included scDDI, nine state-of-the-art imputation methods, and the unimputed datasets. Clustering quality was quantified using the ARI and NMI, as summarized in Tables 5 and 6. Figure 5 presents UMAP visualizations of Darmanis

Table 4 A brief summary of the real scRNA sequence dataset   

<table><tr><td>Dataset name</td><td>Description</td><td>Features (genes)</td><td>Instances (cells)</td><td>Class</td></tr><tr><td>Yan [46]</td><td>Human embryo cell</td><td>20 214</td><td>90</td><td>7</td></tr><tr><td>Ting [47]</td><td>Pancreatic tumor cell</td><td>29 018</td><td>187</td><td>7</td></tr><tr><td>Goolam [48]</td><td>Mouse embryo cell</td><td>41 480</td><td>124</td><td>5</td></tr><tr><td>Pollen [49]</td><td>Human tissues</td><td>23 794</td><td>299</td><td>11</td></tr><tr><td>Darmanis [50]</td><td>Human brain cell</td><td>22 088</td><td>466</td><td>9</td></tr><tr><td>Melanoma [51]</td><td>Human tumor cell</td><td>19 783</td><td>68 579</td><td>14</td></tr><tr><td>PBMC [52]</td><td>Blood mononuclear cell</td><td>33 694</td><td>4340</td><td>8</td></tr></table>

Table 5 ARI scores for raw and imputed data on real datasets   

<table><tr><td>Dataset</td><td>Raw</td><td>scDDI</td><td>scImpute</td><td>DrImpute</td><td>scDoc</td><td>scRMD</td><td>ALRA</td><td>MAGIC</td><td>SAVER</td><td>DeepImpute</td><td>scVI</td></tr><tr><td>Darmanis</td><td>0.26</td><td>0.344</td><td>0.265</td><td>0.28</td><td>0.322</td><td>0.266</td><td>0.23</td><td>0.23</td><td>0.29</td><td>0.377</td><td>0.348</td></tr><tr><td>Goolam</td><td>0.398</td><td>0.545</td><td>0.535</td><td>0.44</td><td>0.53</td><td>0.39</td><td>0.39</td><td>0.459</td><td>0.45</td><td>0.447</td><td>0.448</td></tr><tr><td>Pollen</td><td>0.34</td><td>0.699</td><td>0.654</td><td>0.64</td><td>0.605</td><td>0.699</td><td>0.831</td><td>0.817</td><td>0.698</td><td>0.639</td><td>0.642</td></tr><tr><td>Yan</td><td>0.84</td><td>0.842</td><td>0.857</td><td>0.80</td><td>0.85</td><td>0.84</td><td>0.69</td><td>0.69</td><td>0.845</td><td>0.79</td><td>0.622</td></tr><tr><td>Ting</td><td>0.43</td><td>0.51</td><td>0.46</td><td>0.43</td><td>0.43</td><td>0.514</td><td>0.385</td><td>0.32</td><td>0.48</td><td>0.52</td><td>0.304</td></tr><tr><td>Melanoma</td><td>0.31</td><td>0.36</td><td>0.24</td><td>0.40</td><td>0.31</td><td>0.23</td><td>0.348</td><td>0.21</td><td>0.35</td><td>0.16</td><td>0.306</td></tr><tr><td>PBMC</td><td>0.43</td><td>0.54</td><td>0.48</td><td>0.407</td><td>0.43</td><td>0.47</td><td>0.50</td><td>0.19</td><td>0.324</td><td>0.42</td><td>0.436</td></tr></table>

Table 6 NMI scores for raw and imputed data on real datasets   

<table><tr><td>Dataset</td><td>Raw</td><td>scDDI</td><td>scImpute</td><td>DrImpute</td><td>scDoc</td><td>scRMD</td><td>ALRA</td><td>MAGIC</td><td>SAVER</td><td>DeepImpute</td><td>scVI</td></tr><tr><td>Darmanis</td><td>0.49</td><td>0.51</td><td>0.48</td><td>0.487</td><td>0.525</td><td>0.49</td><td>0.495</td><td>0.486</td><td>0.508</td><td>0.545</td><td>0.528</td></tr><tr><td>Goolam</td><td>0.68</td><td>0.79</td><td>0.77</td><td>0.729</td><td>0.77</td><td>0.68</td><td>0.67</td><td>0.733</td><td>0.745</td><td>0.744</td><td>0.731</td></tr><tr><td>Pollen</td><td>0.58</td><td>0.888</td><td>0.845</td><td>0.85</td><td>0.818</td><td>0.881</td><td>0.907</td><td>0.908</td><td>0.88</td><td>0.85</td><td>0.837</td></tr><tr><td>Yan</td><td>0.86</td><td>0.873</td><td>0.888</td><td>0.83</td><td>0.88</td><td>0.87</td><td>0.847</td><td>0.81</td><td>0.86</td><td>0.83</td><td>0.787</td></tr><tr><td>Ting</td><td>0.646</td><td>0.76</td><td>0.65</td><td>0.685</td><td>0.69</td><td>0.718</td><td>0.62</td><td>0.53</td><td>0.69</td><td>0.73</td><td>0.533</td></tr><tr><td>Melanoma</td><td>0.585</td><td>0.611</td><td>0.52</td><td>0.63</td><td>0.51</td><td>0.52</td><td>0.598</td><td>0.55</td><td>0.605</td><td>0.294</td><td>0.557</td></tr><tr><td>PBMC</td><td>0.674</td><td>0.702</td><td>0.67</td><td>0.638</td><td>0.63</td><td>0.68</td><td>0.66</td><td>0.51</td><td>0.605</td><td>0.65</td><td>0.656</td></tr></table>

dataset for the raw data and after imputation with scDDI and state-ofart methods. In addition, the corresponding UMAP visualization for Goolam dataset is provided in Supplementary Fig. S2.

Across most datasets, scDDI substantially improved clustering accuracy compared with the unimputed baseline and frequently outperformed or matched the strongest alternatives. In Goolam, it achieved the highest ARI of 0.545 and NMI of 0.79, while in Ting it reached the highest NMI of 0.76 with a competitive ARI of 0.51, surpassing ALRA, MAGIC, and scImpute.

In Darmanis, DeepImpute obtained the top ARI of 0.377 and NMI of 0.545, with scDDI close behind at 0.344 and 0.51, preserving biological structure. In Pollen, ALRA reached the best ARI of 0.831 and MAGIC the best NMI of 0.908, yet scDDI maintained strong performance with an ARI of 0.699 and NMI of 0.888 across this heterogeneous dataset. In Yan, scDDI delivered an ARI of 0.842 and NMI of 0.873, ranking just below the leaders but still providing meaningful clustering resolution.

Importantly, in PBMC scDDI achieved the highest scores with an ARI of 0.54 and NMI of 0.702, clearly enhancing the resolution of closely related subpopulations. Conventional methods such as scImpute, DrImpute, and scRMD often produced inconsistent results, while deep learning-based approaches like DeepImpute excelled in some datasets but lacked consistent superiority.

Overall, scDDI consistently improved clustering accuracy and strengthened the identification of biologically meaningful cell subpopulations [14] in real datasets, while preserving marker gene expression patterns essential for interpretation. These combined strengths establish scDDI as a robust and generalizable imputation framework for diverse scRNA-seq applications.

# Expression recovery

To evaluate the effectiveness of the imputation methods in recovering masked gene expression values, we calculated the RMSE and MAE across five real scRNA-seq datasets—Darmanis, Goolam, Pollen, Yan, and Ting—each with $5 \%$ of nonzero entries artificially masked. The comparative results are summarized as RMSE and MAE bar plots in Figs 6 and 7, which clearly illustrate method-specific differences in recovery accuracy. The corresponding numerical values for RMSE and MAE are provided in Supplementary Tables S3 and S4, respectively.

Across all datasets, scDDI consistently achieved among the lowest RMSE and MAE values, reflecting superior accuracy in recovering masked expression. On the Masked Goolam dataset, scDDI recorded an RMSE of 1.21 and an MAE of 0.96, outperforming all other methods. In the Masked Yan dataset, it attained the best MAE of 0.80 together with one of the lowest RMSE values of 1.03, demonstrating robustness in compact, low-expression settings. In the Masked Darmanis dataset,

![](images/5b59c68496ef484fc58d3679908fbd10097269e22e8402a62404d6f8efeae7c6.jpg)

![](images/98805a361f1fe8b92aeedac0b6957693828055bd67fd8ae200ec111d80d13746.jpg)

![](images/4a2b998ea965ebe28a222b8bd75da1cf04ea571f59c15ade424abfa82dbe7d28.jpg)

![](images/84d72e02b48acde9022ab7f968a1ded24f065ee4396515505cab96026da50af8.jpg)

![](images/d9edcc5db70e1512ae2bfc4e2013a379c7180dadacbee0809ced8fd5dec8b2f3.jpg)

![](images/cdeadfc94826b85838aa1e2fb8b6aa75c04de7a3c6fd114ac3f8c20a750f4439.jpg)

![](images/6c493df00ed1ae6f91792c01474f85885cfff2aea6eba1266e52213d020fe243.jpg)

![](images/2e8cefc66ffb167a37af26df274ece7a93f6641b2ef4fd9fb73594159f54cabe.jpg)

![](images/d35f194d52baefb5d8b0064a97cc2be9e41e77168cb1355577a82bd62128bcf5.jpg)  
UMAP1

![](images/f18386d491ef7518240507737fd509b7bf1c31e470e1b1d7ce70eae06134e8a0.jpg)  
UMAP1

![](images/b83d1e610a3e87e4bc9c822322f6db1eb7745c42b737c50ef74a6e57de4e46af.jpg)  
UMAP1

![](images/a3eae637a66519c7c2588ebc36bf3376e461fe74acddd9051277d46e3d3a560d.jpg)  
ClusterLabels

![](images/97d1fb16a364d5d85dc0ae2f73813c649dc8b82ae8f5944d9e58145aa6dc160b.jpg)  
Figure 5 Comparison of clustering results on the imputed Darmanis dataset across eleven methods: the raw data, scDDI, and nine other state-of-theart approaches.

![](images/4ac1e8e7c01c20b1d7db81b5dabaee2533d8fcc05bc972e531ba61a2e2bd62a2.jpg)

![](images/41fc1ca8188c028292d869e59c12013d7b78939fe81d6c97aff5fbd11eba0183.jpg)

![](images/d01e25bc004bd9e451b58fae94679afeec7e8a920ac2703f912043f998185b5d.jpg)

![](images/1ac507840c15ad353c53ecd2efc7f762d76f35eb33728440561f7c165d929fd2.jpg)  
Figure 6 Imputation accuracy on six real datasets measured by RMSE between the imputed values and real values, lower RMSE indicate better performance.

scDDI achieved an RMSE of 1.39 and an MAE of 1.30, again improving upon most competitors.

DeepImpute and DrImpute also showed competitive performance in several datasets, particularly Goolam and Yan, yet were frequently surpassed by scDDI. In contrast, methods such as MAGIC, scImpute, and scDoc generally produced higher RMSE and MAE values, suggesting less effective recovery under sparse conditions.

Overall, the bar plots clearly demonstrate that scDDI not only improves clustering and dropout detection, but also excels at expression recovery, consistently delivering accurate reconstruction of masked values across diverse real datasets.

# Ablation study

To investigate the contribution of each component in scDDI, we conducted a comprehensive ablation study across all real datasets used in our evaluation. The proposed scDDI framework integrates three major modules: (i) dropout probability estimation using the PNB model, (ii) WCS for computing inter-cell similarity, and (iii) Decision Tree Regression for final imputation of dropout-prone gene expressions.

To evaluate the contribution of each component of scDDI, we conducted an ablation study in which individual modules were systematically removed or substituted, resulting in eight model variants. These included: (i) PNB–WCS–Regressor (the complete scDDI

![](images/983251dc24c9b4b187efa03fb1045dd52be8729414ca5237238a4b1aabb4bbe5.jpg)

![](images/f399dd73d555abec00f969570e1de4aaa67ce600807e150509fd2619e2cb50ec.jpg)

![](images/697ef284a4e830e6da05e32961d1eb005b150e138fd3f957d90ffbce3543ba6e.jpg)

![](images/8850eb02f136423fe628a8b5e9b0eb2f51a27bafc65709d495abb1e6e3b75989.jpg)

![](images/695967da33e51d805272fee38d4b5aa5fbb2f5a5c84b84f26154324e27b806df.jpg)  
Figure 7 Imputation accuracy on six real datasets measured by MAE between the imputed values and real values, lower MAE indicate better performance.

Table 7 Results of ablation study of scDDI on six real datasets measured by ARI   

<table><tr><td>PNB</td><td>WCS</td><td>Regressor</td><td>Darmanis</td><td>Goolam</td><td>Pollen</td><td>Yan</td><td>Ting</td><td>PBMC</td></tr><tr><td>✓</td><td>✓</td><td>✓</td><td>0.34</td><td>0.545</td><td>0.699</td><td>0.84</td><td>0.51</td><td>0.54</td></tr><tr><td>✓</td><td>✓</td><td>×</td><td>0.33</td><td>0.38</td><td>0.66</td><td>0.81</td><td>0.43</td><td>0.51</td></tr><tr><td>✓</td><td>×</td><td>✓</td><td>0.30</td><td>0.53</td><td>0.66</td><td>0.80</td><td>0.43</td><td>0.52</td></tr><tr><td>✓</td><td>×</td><td>×</td><td>0.28</td><td>0.38</td><td>0.63</td><td>0.80</td><td>0.32</td><td>0.51</td></tr><tr><td>×</td><td>✓</td><td>✓</td><td>0.30</td><td>0.54</td><td>0.30</td><td>0.83</td><td>0.44</td><td>0.50</td></tr><tr><td>×</td><td>✓</td><td>×</td><td>0.28</td><td>0.39</td><td>0.68</td><td>0.79</td><td>0.46</td><td>0.48</td></tr><tr><td>×</td><td>×</td><td>✓</td><td>0.27</td><td>0.53</td><td>0.66</td><td>0.80</td><td>0.43</td><td>0.49</td></tr><tr><td>×</td><td>×</td><td>×</td><td>0.27</td><td>0.40</td><td>0.63</td><td>0.79</td><td>0.36</td><td>0.46</td></tr></table>

Note. $\checkmark$ indicates that the component is included; $\times$ indicates that it is removed or replaced. The full mode $( \checkmark { } \checkmark { } \checkmark { }$ ; i.e. PNB–WCS–Regressor) consistently achieves the highest clustering performance across all datasets.

model), (ii) PNB–WCS–Mean (Decision Tree Regressor replaced by mean imputation), (iii) PNB–Std–Regressor (WCS replaced by standard cosine similarity), (iv) PNB–Std–Mean, (v) Log–WCS–Regressor (PNB replaced by a logistic dropout approximation), (vi) Log–WCS–Mean, (vii) Log–Std–Regressor, and (viii) Log–Std–Mean. Each variant was systematically evaluated using ARI and NMI on six real scRNA-seq datasets—Darmanis, Goolam, Pollen, Yan, Ting, and PBMC—to rigorously quantify the individual contributions of the dropout model, similarity measure, and regression module.

The clustering results, measured by the ARI, are summarized in Table 7. The complete model (PNB–WCS–Tree) consistently achieves the highest ARI in all datasets, confirming that each component contributes significantly to the overall performance of scDDI. Removing any single module led to a decrease in clustering accuracy, with the largest performance drop observed when PNB-based dropout modeling or decision tree regression was omitted. This indicates that accurate dropout probability estimation and nonlinear imputation are critical for capturing cell-specific transcriptional variability. For completeness, the NMI results corresponding to the same ablation settings are provided in Supplementary Table S5, which exhibits trends consistent with the ARI analysis.

Taken together, the ablation analysis indicates that the integrated contribution of probabilistic dropout modeling, weighted similarity computation, and regression-driven imputation constitutes the core

mechanism underlying the robustness and high performance of scDDI.

# Statistical validation of clustering performance

We evaluated post-imputation clustering using the ARI and NMI, two standard measures of concordance between inferred clusters and known cell-type labels. For each method, we reported mean values with $9 5 \%$ confidence intervals [53] to capture robustness across datasets. To test significance, we employed the Wilcoxon signedrank test [54], a nonparametric paired procedure, comparing all methods against scDDI as the reference. This framework ensured that improvements attributed to scDDI were not only consistent but also statistically meaningful.

As shown in Table 8, scDDI achieved the highest mean ARI of 0.549 $\pm ~ 0 . 1 6 4$ , significantly outperforming scImpute, DrImpute, SAVER, scDoc, and scVI. Similarly, in Table 9, scDDI obtained the highest mean NMI of $0 . 7 3 3 \pm 0 . 1 2 7$ , with significant gains over scImpute, DrImpute, scRMD, MAGIC, SAVER, DeepImpute, and scVI.

These results confirm that scDDI consistently delivers more accurate and coherent clustering than competing imputation methods. Results for simulated datasets are provided in the Supplementary Tables S6 and S7.

Table 8 ARI results (Mean 95% CI) and Wilcoxon signed-rank test Pvalues vs. scDDI   

<table><tr><td>Method</td><td>ARI Mean ± CI</td><td>P-value vs. scDDI</td></tr><tr><td>scDDI</td><td>0.549 ± 0.164</td><td>-</td></tr><tr><td>scImpute</td><td>0.499 ± 0.199</td><td>0.0469</td></tr><tr><td>DrImpute</td><td>0.485 ± 0.162</td><td>0.0312</td></tr><tr><td>scDoc</td><td>0.497 ± 0.174</td><td>0.0312</td></tr><tr><td>scRMD</td><td>0.487 ± 0.205</td><td>0.0938</td></tr><tr><td>ALRA</td><td>0.482 ± 0.194</td><td>0.1562</td></tr><tr><td>MAGIC</td><td>0.417 ± 0.231</td><td>0.0781</td></tr><tr><td>SAVER</td><td>0.491 ± 0.192</td><td>0.0469</td></tr><tr><td>DeepImpute</td><td>0.479 ± 0.185</td><td>0.0781</td></tr><tr><td>scVI</td><td>0.444 ± 0.130</td><td>0.0312</td></tr></table>

Table 9 NMI results (Mean 95% CI) and Wilcoxon signed-rank test Pvalues vs. scDDI   

<table><tr><td>Method</td><td>NMI Mean ± CI</td><td>P-value vs. scDDI</td></tr><tr><td>scDDI</td><td>0.733 ± 0.127</td><td>-</td></tr><tr><td>scImpute</td><td>0.689 ± 0.144</td><td>0.0312</td></tr><tr><td>DrImpute</td><td>0.693 ± 0.116</td><td>0.0312</td></tr><tr><td>scDoc</td><td>0.689 ± 0.132</td><td>0.0781</td></tr><tr><td>scRMD</td><td>0.691 ± 0.141</td><td>0.0156</td></tr><tr><td>ALRA</td><td>0.685 ± 0.133</td><td>0.0781</td></tr><tr><td>MAGIC</td><td>0.647 ± 0.156</td><td>0.0312</td></tr><tr><td>SAVER</td><td>0.699 ± 0.128</td><td>0.0156</td></tr><tr><td>DeepImpute</td><td>0.663 ± 0.179</td><td>0.0469</td></tr><tr><td>scVI</td><td>0.661 ± 0.117</td><td>0.0312</td></tr></table>

# Sensitivity analysis for selection of dropout threshold

We evaluated the ability of scDDI to accurately detect dropout events using generated simulated scRNA-seq datasets, where the true dropout positions are known. Dropout prediction in scDDI is based on the estimated dropout probability matrix $d _ { i j }$ , where each entry quantifies the likelihood that the observed zero at gene i in cell $j$ is a dropout. A binary decision was made by applying a threshold τ, such that values with $d _ { i j } \ > \ \tau$ were classified as dropouts. Thresholds were systematically varied from 0.3 to 0.8 in increments of 0.1 to examine the sensitivity of detection performance. For each threshold, predicted dropout events were compared against the ground truth, and we computed three complementary evaluation metrics: precision, recall, and the F1 score. These metrics collectively provide a balanced view of model performance, capturing both accuracy and sensitivity.

The results demonstrate that scDDI consistently achieves high precision, recall, and F1 scores across the full range of thresholds, indicating robustness in dropout detection. The best trade-off between precision and recall was observed around $\tau = 0 . 5$ , where the F1 score reached its maximum. This suggests that a moderate threshold strikes an effective balance between avoiding false positives and recovering true dropouts. Figure 8 summarizes the performance trends, highlighting scDDI’s stable accuracy across varying decision thresholds.

# Validation of imputed data in downstream analysis

To assess the influence of scDDI-imputed data on downstream analyses, we conducted clustering and marker gene identification [34] on the imputed Darmanis dataset. Differential expression analysis was

performed using the Wilcoxon rank-sum test [54], and the top five marker genes for each cluster were identified. We visualized these top DE genes using a matrix plot, where the mean expression of each gene within each cluster is represented as a heatmap. The resulting marker gene patterns are shown in Fig. 9. For example, AGXT2L1 and GJA1 exhibited pronounced overexpression in cluster 4, whereas PDGFRA and LRRK2 showed elevated expression in cluster 9. These results demonstrate that scDDI effectively preserves biologically meaningful signals after imputation. Additionally, violin plots of selected marker genes across Leiden clusters for imputed Pollen dataset is provided in the Supplementary Fig. S4.

# Computational considerations

scDDI consists of a preprocessing step for dropout probability estimation and cell-to-cell similarity calculation, followed by decision tree regressor-based imputation. While the preprocessing step is relatively more demanding, it is performed only once and its outputs can be reused across downstream analyses. The imputation step itself is lightweight, making the framework practical for both medium and large-scale datasets when run on standard desktop systems or highperformance servers.

All experiments were run both on a high-performance server for large datasets and on a system with Ubuntu 22.04.5 LTS, 12th Gen Inte $\textsuperscript { \textregistered }$ Core™ i5-1240P (12 cores, 16 threads), and 16 GB RAM. For larger real datasets such as Melanoma, PBMC, and larger simulated datasets (Dataset 5, Dataset 6, and Dataset 7), which we processed using a dedicated high-performance server to accommodate the computational demands.

# Conclusions

Dropout events represent a substantial challenge in the analysis of scRNA-seq data. Many existing computational methods inadequately address these missing values, potentially introducing bias and compromising downstream analyses. To address this, we developed scDDI, an imputation framework that integrates weighted cell–cell similarity with decision tree regression to accurately detect and impute dropouts, enabling faithful reconstruction of the cell–gene expression matrix. scDDI uses the WCS, incorporating gene-specific weights derived from dropout probabilities to refine similarity estimation. Imputation is then performed using decision tree regression trained on highly similar cells, facilitating the recovery of biologically meaningful expression values.

We performed comprehensive benchmarking on seven real and seven simulated scRNA-seq datasets, systematically comparing scDDI with eight state-of-the-art imputation methods. Our evaluation encompassed diverse performance metrics including expression recovery (Pearson and Spearman correlations, RMSE, andMAE), clustering quality (ARI and NMI), and dropout identification accuracy (precision, recall, and F1-score) across varying dropout thresholds. Statistical rigor was ensured through $9 5 \%$ confidence intervals and Wilcoxon signed-rank teststhat collectively demonstrated the consistent superiority or competitive performance of scDDI across heterogeneous datasets and evaluation criteria.

These findings highlight scDDI’s capacity to reconstruct biologically relevant gene expression patterns while preserving cellular heterogeneity, thereby enhancing the robustness and interpretability of downstream analyses such as clustering and differential expression.

![](images/029d51fefec9fbc7e9b93e5888f3901f749b63c5a188399e768e6723a35038fd.jpg)  
Figure 8 Performance metrics (precision, recall, and F1-score) for dropout identification across varying dropout probability thresholds, where higher values indicate better agreement between predicted and true dropout events.

![](images/72808d07df6bdd74090c981d7a8b1e7a01ba1ee5446d23a1abc98e14782c63c5.jpg)  
Figure 9 Marker gene analysis for the imputed Darmanis dataset showing a heatmap of average expression values of the top five differentially expressed genes and violin plots of their expression profiles across clusters.

Nonetheless, some limitations persist. The performance of scDDI is dependent on parameter settings, including the similarity cutoff and the number of neighboring cells used for imputation, which may require optimization tailored to specific datasets and biological contexts. Future work will focus on adaptive parameter tuning and extending the framework to accommodate emerging singlecell multi-omics data modalities. We also plan to incorporate additional cell-level features (e.g. cell-type annotations, spatial coordinates, or epigenetic profiles) into the similarity calculation when available, to further enhance robustness and biological relevance. In addition, to demonstrate broader applicability beyond clustering, we will systematically evaluate scDDI in other key downstream analyses—specifically trajectory inference and gene regulatory network reconstruction in future work.

In summary, scDDI represents a robust and statistically validated framework for scRNA-seq imputation, offering an effective balance between accuracy, interpretability, and generalizability. By consistently reconstructing biologically meaningful gene expression patterns, scDDI establishes a reliable benchmark for single-cell data recovery and downstream analysis.

# Key Points

• Single-cell RNA sequencing (scRNA-seq) provides a powerful means to analyze gene expression patterns at the single-cell level, yet dropout events lead to substantial zero counts in expression matrices, prompting the need for robust imputation methods.   
• Introducing single-cell dropout detection and imputation (scDDI): A novel approach leveraging Poisson-Negative Binomial mixture models, cell-to-cell similarity calculations, and decision tree regression for accurate detection and imputation of dropout events in scRNA-seq data.   
Evaluation on simulated and real datasets demonstrates the superiority of scDDI over established imputation techniques, significantly enhancing performance in cell clustering, differential expression analysis, and downstream tasks.   
scDDI offers a comprehensive solution by effectively addressing technical and biological dropout events, paving the way for improved scRNA-seq analysis.

# Author contributions

A.F.M.S. conceived and initiated the study. S.R. designed the workflow and provided methodological input. A.F.M.S. implemented the workflow, conducted the analyses, and prepared the initial manuscript draft. S.R. and A.M. supervised the research. All authors contributed to manuscript revision and approved the final version.

# Supplementary material

Supplementary material is available at Briefings in Bioinformatics online.

# Conflicts of interest

None declared.

# Funding

None declared.

# Data availability

All the data and codes (scDDI R package) are available in the github page https://github.com/AFMShamsuzzaman/scDDI. A demo running of scDDI with example input and output data is also provided in the github page https://github.com/AFMShamsuzzaman/Introduction -to-scDDI/.

# References

1. Kiselev VY, Andrews TS, Hemberg M. Challenges in unsupervised clustering of single-cell RNA-seq data. Nat Rev Genet 2019;20:273–82. https://doi.org/10.1038/s41576-018-0088-9   
2. Qiu P. Embracing the dropouts in single-cell RNA-seq analysis. Nat Commun 2020;11:1169. https://doi.org/10.1038/s41467-020-14976-9   
3. Zhang Z, Cui F, Lin C et al. Critical downstream analysis steps for single-cell RNA sequencing data. Brief Bioinform 2021;22:bbab105. https://doi.org/10.1093/bib/bbab105   
4. Memon SMZ, Wamala R, Kabano IH. A comparison of imputation methods for categorical data. Inform Med Unlocked 2023;42:101382. https://doi.org/10.1016/j.imu.2023.101382   
5. Patruno L, Maspero D, Craighero F et al. A review of computational strategies for denoising and imputation of single-cell transcriptomic data. Brief Bioinform 2020;22:bbaa222. https://doi.org/10.1093/bib/ bbaa222   
6. Wang M, Gan J, Han C et al. Imputation methods for scRNA sequencing data. Appl Sci 2022;12:10684. https://doi.org/10.3390/ app122010684   
7. Gong W, Kwak I-Y, Pota P et al. Drimpute: imputing dropout events in single cell RNA sequencing data. BMC Bioinformatics 2018;19:220. https://doi.org/10.1186/s12859-018-2226-y   
8. De Silva H, Perera A. Missing data imputation using evolutionary knearest neighbor algorithm for gene expression data. International Conference on Advances in ICT for Emerging Regions (ICTer) 2016:141– 146.   
9. Dijk D, Sharma R, Nainys J et al. Recovering gene interactions from single-cell data using data diffusion. Cell 2018;174:06. https://doi.org/ 10.2139/ssrn.3155779   
10. Jeong H, Liu Z. Prime: A probabilistic imputation method to reduce dropout effects in single-cell RNA sequencing. Bioinformatics 2020;36:4021–9. https://doi.org/10.1093/bioinformatics/btaa278   
11. Ye W, Ji G, Ye P et al. scNPF: an integrative framework assisted by network propagation and network fusion for preprocessing of single-cell RNA-seq data. BMC Genomics 2019;20:347. https://doi.org/ 10.1186/s12864-019-5747-5   
12. Wei Vivian Li and Jingyi Jessica Li. An accurate and robust imputation method scimpute for single-cell RNA-seq data. Nat Commun 2018;9:997. https://doi.org/10.1038/s41467-018-03405-7   
13. Huang M, Wang J, Torre E et al. Saver: gene expression recovery for single-cell RNA sequencing. Nat Methods 2018;15:539–42. https:// doi.org/10.1038/s41592-018-0033-z   
14. Wang J, Agarwal D, Huang M et al. Data denoising with transfer learning in single-cell transcriptomics. Nat Methods 2019;16:875–8. https://doi.org/10.1038/s41592-019-0537-1   
15. Ran D, Zhang S, Lytal N et al. scDoc: correcting drop-out events in single-cell RNA-seq data. Bioinformatics 2020;36:4233–9. https://doi. org/10.1093/bioinformatics/btaa283

16. Prabhakaran S, Rey M, Zagordi O et al. HIV haplotype inference using a propagating Dirichlet process mixture model. IEEE/ACM Trans Comput Biol Bioinform 2013;11:182–91. https://doi.org/10. 1109/TCBB.2013.145   
17. Dempster AP, Laird NM, Rubin DB. Maximum likelihood from incomplete data via the EM algorithm. J R Stat Soc B Methodol 1977;39:1–22. https://doi.org/10.1111/j.2517-6161.1977.tb01600.x   
18. Teh YW, Jordan MI, Beal MJ et al. Hierarchical Dirichlet processes. J Am Stat Assoc 2006;101:1566–81. https://doi.org/10.1198/ 016214506000000302   
19. Linderman GC, Zhao J, Roulis M et al. Zero-preserving imputation of single-cell RNA-seq data. Nat Commun 2022;13:192. https://doi.org/ 10.1038/s41467-021-27729-z   
20. Mongia A, Sengupta D, Majumdar A. McImpute: matrix completion based imputation for single cell RNA-seq data. Front Genet 2019;10:9.   
21. Chen C, Wu C, Wu L et al. scRMD: imputation for single cell RNA-seq data via robust matrix decomposition. Bioinformatics 2020;36:3156–61. https://doi.org/10.1093/bioinformatics/btaa139   
22. Zhang L, Zhang S. Imputing single-cell RNA-seq data by considering cell heterogeneity and prior expression of dropouts. J Mol Cell Biol 2020;13:29–40. https://doi.org/10.1093/jmcb/mjaa052   
23. Yinlei H, Li B, Zhang W et al. Wedge: imputation of gene expression values from single-cell RNA-seq datasets using biased matrix decomposition. Brief Bioinform 2021;22:bbab085, 04.   
24. Shuhang Gu, Lei Zhang, Wangmeng Zuo et al. Weighted nuclear norm minimization with application to image denoising. In: Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR); 2014 p. 2862–2869.   
25. Eraslan G, Simon L, Mircea M et al. Single-cell RNA-seq denoising using a deep count autoencoder. Nat Commun 2019;10:390. https:// doi.org/10.1038/s41467-018-07931-2   
26. Arisdakessian C, Poirion O, Yunits B et al. DeepImpute: an accurate, fast, and scalable deep neural network method to impute singlecell RNA-seq data. Genome Biol 2019;20:211. https://doi.org/10.1186/ s13059-019-1837-6   
27. Lopez R, Regier J, Cole MB et al. Deep generative modeling for singlecell transcriptomics. Nat Methods 2018;15:1053–8. https://doi.org/10. 1038/s41592-018-0229-2   
28. Wang J, Ma A, Chang Y et al. ScGNN is a novel graph neural network framework for single-cell RNA-seq analyses. Nat Commun 2021;12:1882. https://doi.org/10.1038/s41467-021-22197-x   
29. Deng Y, Bao F, Qionghai Dai W et al. Scalable analysis of celltype composition from single-cell transcriptomics using deep recurrent learning. Nat Methods 2019;16:311–4. https://doi.org/10.1038/ s41592-019-0353-7   
30. Scarselli F, Marco Gori A, Tsoi C et al. The graph neural network model. IEEE Trans Neural Netw 2009;20:61–80. https://doi.org/10. 1109/TNN.2008.2005605   
31. Hubert L, Arabie P. Comparing partitions. J Classif 1985;2:193–218. https://doi.org/10.1007/BF01908075   
32. Strehl A, Ghosh J. Cluster ensembles – a knowledge reuse framework for combining multiple partitions. J Mach Learn Res 2002;3:583–617.   
33. McInnes L, Healy J, Melville J. UMAP: Uniform Manifold Approximation and Projection for Dimension Reduction, arXiv:1802.03426, 2020.   
34. Dumitrascu B, Villar S, Mixon DG et al. Optimal marker gene selection for cell type discrimination in single cell analyses. Nat Commun 2021;12:1186. https://doi.org/10.1038/s41467-021-21453-4   
35. Van den Berge K, Perraudeau F, Soneson C et al. Observation weights unlock bulk RNA-seq tools for zero inflation and single-cell appli-

cations. Genome Biol 2018;19:24. https://doi.org/10.1186/s13059-018 -1406-4   
36. Singhal A, Google I. Modern information retrieval: a brief overview. IEEE data. Eng Bull 2001;24:01.   
37. Kushwah JS, Kumar A, Patel S et al. Comparative study of regressor and classifier with decision tree using modern tools. Mater Today Proc 2022. First International Conference on Design and Materials;56:3571–6. https://doi.org/10.1016/j.matpr.2021.11.635   
38. Pedregosa F, Varoquaux G, Gramfort A et al. Scikit-learn: machine learning in python. J Mach Learn Res 2011;12:2825–30.   
39. Yip SH, Wang P, Kocher J-PA et al. Linnorm: improved statistical analysis for single cell RNA-seq expression data. Nucleic Acids Res 2017;45:e179–9. https://doi.org/10.1093/nar/gkx828   
40. Hao Y, Stuart T, Kowalski MH et al. Dictionary learning for integrative, multimodal and scalable single-cell analysis. Nat Biotechnol 2024;42:293–304. https://doi.org/10.1038/s41587-023 -01767-y   
41. Zappia L, Phipson B, Oshlack A. Splatter: simulation of single-cell RNA sequencing data. Genome Biol 2017;18:1–15.   
42. Chung M, Bruno VM, Rasko DA et al. Best practices on the differential expression analysis of multi-species RNA-seq. Genome Biol 2021;22:121. https://doi.org/10.1186/s13059-021-02337-8   
43. Traag VA, Waltman L, van Eck NJ. From Louvain to Leiden: guaranteeing well-connected communities. Sci Rep 2019;9:5233. https://doi. org/10.1038/s41598-019-41695-z   
44. Torre E, Dueck H, Shaffer S et al. Rare cell detection by single-cell RNA sequencing as guided by single-molecule RNA fish. Cell Systems 2018;6:171–179.e5. https://doi.org/10.1016/j.cels.2018.01.014   
45. Petegrosso R, Li Z, Kuang R. Machine learning and statistical methods for clustering single-cell RNA-sequencing data. Brief Bioinform 2020;21:1209–23. https://doi.org/10.1093/bib/bbz063   
46. Yan L, Yang M, Guo H et al. Single-cell RNA-seq profiling of human preimplantation embryos and embryonic stem cells. Nat Struct Mol Biol 2013;20:1131–9. https://doi.org/10.1038/nsmb.2660   
47. Ting DT, Wittner BS, Ligorio M et al. Single-cell RNA sequencing identifies extracellular matrix gene expression by pancreatic circulating tumor cells. Cell Rep 2014;8:1905–18. https://doi.org/10.1016/j. celrep.2014.08.029   
48. Goolam M, Scialdone A, Graham SJL et al. Heterogeneity in Oct4 and Sox2 targets biases cell fate in 4-cell mouse embryos. Cell 2016;165:61–74. https://doi.org/10.1016/j.cell.2016.01.047   
49. Pollen AA, Nowakowski TJ, Shuga J et al. Low-coverage singlecell mRNA sequencing reveals cellular heterogeneity and activated signaling pathways in developing cerebral cortex. Nat Biotechnol 2014;32:1053–8. https://doi.org/10.1038/nbt.2967   
50. Darmanis S, Sloan SA, Zhang Y et al. A survey of human brain transcriptome diversity at the single cell level. Proc Natl Acad Sci USA 2015;112:7285–90.   
51. Tirosh I, Izar B, Prakadan SM et al. Dissecting the multicellular ecosystem of metastatic melanoma by single-cell RNA-seq. Science 2016;352:189–96. https://doi.org/10.1126/science.aad0501   
52. Zheng GXY, Terry JM, Belgrader P et al. Massively parallel digital transcriptional profiling of single cells. Nat Commun 2017;8:14049.   
53. Mayer DG, Butler DG. Statistical validation. Ecol Model 1993. Theoretical Modelling Aspects;68:21–32. https://doi.org/10.1016/0304 -3800(93)90105-2   
54. Haynes W. Wilcoxon Rank Sum Test. In: Dubitzky W, Wolkenhauer O, Cho KH, Yokota H (eds.), Encyclopedia of Systems Biology. New York, NY: Springer; 2013:2354–2355. https://doi.org/10.1007/978-1 -4419-9863-7_1185.