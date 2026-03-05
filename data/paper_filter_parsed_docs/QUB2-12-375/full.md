# Single‐cell gene regulatory network analysis for mixed cell populations

Junjie Tang1 | Changhu Wang1 | Feiyi Xiao1 | Ruibin Xi1,2

1 School of Mathematical Sciences and Center of Statistical Science, Peking University, Beijing, China   
2 Academy for Advanced Interdisciplinary Studies, Peking University, Beijing, China

# Correspondence

Ruibin Xi.

Email: ruibinxi@math.pku.edu.cn

# Funding information

National Key Research and Development Program of China, Grant/Award Numbers: 2020YFE0204200, 2020YFE0204000;

National Natural Science Foundation of China, Grant/Award Numbers: 11971039, 12371286; Foundation of Shuanghu Laboratory, Grant/Award Number: SH‐2024JK01

# Abstract

Gene regulatory network (GRN) refers to the complex network formed by regulatory interactions between genes in living cells. In this paper, we consider inferring GRNs in single cells based on single‐cell RNA sequencing (scRNA‐seq) data. In scRNA‐seq, single cells are often profiled from mixed populations, and their cell identities are unknown. A common practice for single‐cell GRN analysis is to first cluster the cells and infer GRNs for every cluster separately. However, this two‐step procedure ignores uncertainty in the clustering step and thus could lead to inaccurate estimation of the networks. Here, we consider the mixture Poisson log‐ normal model (MPLN) for network inference of count data from mixed populations. The precision matrices of the MPLN are the GRNs of different cell types. To avoid the intractable optimization of the MPLN’s log‐likelihood, we develop an algorithm called variational mixture Poisson log‐normal (VMPLN) to jointly estimate the GRNs of different cell types based on the variational inference method. We compare VMPLN with state‐of‐the‐art single‐cell regulatory network inference methods. Comprehensive simulation shows that VMPLN achieves better performance, especially in scenarios where different cell types have a high mixing degree. Benchmarking on real scRNA‐seq data also demonstrates that VMPLN can provide more accurate network estimation in most cases. Finally, we apply VMPLN to a large scRNA‐seq dataset from patients infected with severe acute respiratory syndrome coronavirus 2 (SARS‐CoV‐2) and find that VMPLN identifies critical differences in regulatory networks in immune cells between patients with moderate and severe symptoms. The source codes are available on the GitHub website (github.com/XiDsLab/SCVMPLN).

# K E Y W O R D S

gene regulatory network, graphical model, precision matrix, variational inference, single‐cell RNA sequencing

Junjie Tang and Changhu Wang contributed equally to this work.

This is an open access article under the terms of the Creative Commons Attribution License, which permits use, distribution and reproduction in any medium, provided the original work is properly cited.

$\circledcirc$ 2024 The Author(s). Quantitative Biology published by John Wiley & Sons Australia, Ltd on behalf of Higher Education Press.

# 1 INTRODUCTION

Gene regulatory network (GRN), which represents the regulatory relationships between genes, is important for understanding the complex biological system [1]. GRNs can be inferred based on gene expression data such as RNA sequencing (RNA‐seq) data. Bulk expression data are most commonly used for GRN inference, and numerous methods have been developed (see Refs [2, 3] and references therein). However, bulk data are profiled from pooled cell populations and thus can only provide average expressions of many cells. The recent development of single‐cell RNA‐sequencing (scRNA‐seq) technologies can measure gene expression at the single‐cell level [4, 5], thus offering an unprecedented opportunity for single‐cell GRN inference.

To account for the unique features of scRNA‐seq data, several GRN inference methods based on scRNA‐seq data have been developed [6–8]. These methods often make the implicit assumption that all cells share the same GRN. However, single cells in scRNA‐seq data usually belong to multiple cell types, and each cell type has its own specific GRN and expression pattern. The cell identities are unknown and have to be determined using scRNA‐seq data. To infer GRNs of different cell types, one has to first assign single cells to different cell types (e.g., by clustering) and then estimate the GRNs using available methods. This two‐step procedure can provide accurate GRN estimation if different cell types are well separated. If, instead, different cell types have a higher mixing degree, a large proportion of cells cannot be confidently assigned to a cell type, and the ambiguity of the cell type assignment could seriously influence the

performance of GRN inference (see Figure 1A,B for an inspiring simulation example).

Here, we consider developing a GRN inference method based on scRNA‐seq data with mixed cell populations using mixture models. One major advantage of mixture models is that cell types need not be predetermined before GRN inference. Instead, mixture models can allow joint analyses of clustering and GRN inference and thus could give better GRN estimation when different cell types are poorly separated. Since scRNA‐seq data are count data, often rather small count data with many zeros (i.e., the high dropout problem), graphical models for count data would be more suitable than the widely used Gaussian graphical model (GGM) [9, 10] or its mixture version. Available graphical models for count data include generalized linear models [11], Poisson graphical models (PGMs) [12, 13], and Poisson log‐normal (PLN) models [14–17]. Compared with PGMs, the PLN models can model the over‐dispersion commonly observed in scRNA‐seq data [18]. Therefore, we propose to use the mixture PLN (MPLN) model for GRN inference in single cells.

A non‐negative integer random vector $\mathsf { \pmb { Y } } = ( \mathsf { \pmb { Y } } _ { 1 } , \ldots ,$ $Y _ { p } ) ^ { \intercal } \in \mathbb { R } ^ { p }$ follows a PLN distribution, if conditional on a latent random vector $\mathbf { X } = \left( X _ { 1 } , . . . , X _ { p } \right) ^ { \mathsf { T } } \in \mathbb { R } ^ { p }$ with $\mathsf { X } \sim N ( \mu ,$ Σ), each element of Y independently follows the univariate Poisson distribution, that is, $Y _ { j } \sim \mathsf { P o i s s o n } ( \mathsf { e x p } ( X _ { j } ) )$ $( j = 1 , \ldots , p )$ . Similar to the GGM, the network of the PLN model is the precision matrix $\Theta = \Sigma ^ { - 1 }$ of the latent variable X. The MPLN model is a mixture of different PLN models. The precision matrix of each component of the MPLN model represents the network of a cell type. Directly maximizing the lasso‐penalized log‐likelihood of the MPLN is computationally intractable. We adopt the

![](images/8163607d1764f54c6f12c8307e8379776fb8d7299759436adc89db650949818d.jpg)

![](images/7943d08423700f5c566ed5cdc03f8816691f71d237afa468f91a23e31bb72fcf.jpg)

![](images/4d9e654ef5a13a700137a616e73ec6d60f3877177019d4f185be9e3dcd8c6efa.jpg)  
F I G U R E 1 An example of data from a two‐dimensional mixture Gaussian distribution. We sample 2000 observations from the Gaussian mixture model $0 . 5 N ( \mu = ( 0 , 0 ) , \Sigma = { \Theta _ { 1 } } ^ { - 1 } ) \ + 0 . 5 N \big ( \mu = ( 1 . 7 , 1 . 7 ) , \Sigma = { \Theta _ { 2 } } ^ { - 1 } \big )$ . The diagonal elements of precision matrices $\theta _ { 1 }$ and $\theta _ { 2 }$ are 1, and the non‐diagonal elements of $\boldsymbol { \theta } _ { \mathcal { 1 } }$ and $\theta _ { 2 }$ are 0 and $- 0 . 3$ , respectively. (A) The scatter plot of the 2000 samples with true labels (red: population 1, blue: population 2). Using the true label, as expected, samples in population 1 demonstrate a partial correlation very close to 0, and samples in population 2 have a large nonzero partial correlation (0.30). (B) The samples are first clustered using the K‐means algorithm. Partial correlations are calculated for each cluster and are far away from the true partial correlations, which would lead to incorrect network estimates. (C) Parameters are estimated by maximizing the likelihood of the mixture Gaussian distribution. The estimates of the partial correlations are now close to the true values.

variational inference approach [19, 20] and develop an algorithm called variational mixture Poisson log‐normal (VMPLN) for simultaneous analyses of clustering and network inference. We compare VMPLN with popular graphical methods and state‐of‐the‐art single‐cell regulatory network inference methods. Comprehensive simulation shows that VMPLN achieves better performance, especially in scenarios where different cell types have a high mixing degree. Benchmarking on real scRNA‐seq data also demonstrates that VMPLN can provide more accurate network estimation in most cases. Finally, we apply VMPLN to a large scRNA‐seq dataset from patients infected with severe acute respiratory syndrome coronavirus 2 (SARS‐CoV‐2) and find that VMPLN identifies critical differences in regulatory networks in immune cells between patients with moderate and severe symptoms.

# 2 | RESULTS

# 2.1 | The framework of VMPLN

To infer the GRN of mixed populations in scRNA‐seq data, we model scRNA‐seq count expression data from mixed populations using the mixture Poisson log‐ normal (MPLN) model (See Section 2.1.1) and propose an efficient algorithm based on the variational inference called VMPLN to estimate the GRNs of different cell populations (See Section 2.1.2).

# 2.1.1 | The MPLN of scRNA‐seq data from mixed populations

Suppose that a scRNA‐seq dataset consists of $n$ cells and $p$ genes. Let $\pmb { \gamma } _ { i } = \left( \forall _ { i 1 } , . . . , \forall _ { i p } \right) ^ { \top }$ be the observed expression vector of the ith cell, where $\mathsf { Y } _ { i j } \mathsf { s }$ are all non‐ negative integers. Single cells in scRNA‐seq data belong to G different cell types, and each cell type has its own unique mean gene expression and regulatory network. The cell identities are unknown and have to be determined based on the observed data Y. The observed expression $\mathsf { Y } _ { i j }$ is a noisy measurement of the true expression $\mathsf { e x p } ( X _ { i j } )$ of the $j$ th cell at the $j$ th gene. Conditional on $X _ { i j } ,$ we assume that $\mathsf { Y } _ { i j }$ follows a Poisson distribution with a mean $\lambda _ { i j } = I _ { i } \in \times \mathsf { p } ( X _ { i j } )$ , where $I _ { j }$ is the library size of the $j$ th cell and can be readily estimated using available methods [21, 22]. Denote ${ \pmb x } _ { i } =$ $( X _ { i 1 } , . . . , X _ { i p } ) ^ { \intercal }$ be the logarithm of the true expression vector of the $i$ th cell. We assume that the logarithm of true expressions of single cells in the $g$ th cell type are normally distributed with a mean $\mu _ { g }$ and a covariance ${ \Theta _ { g } } ^ { - 1 }$ . Thus, given the underlying cell type $Z _ { i } = g \left( g = 1 \right.$ , $\ldots , G )$ of the $i$ th cell, the conditional distribution of $\pmb { \mathsf { X } } _ { I }$ is

$\mathsf { N } ( \mu _ { g } , \Theta _ { g } ^ { - 1 } )$ . The precision matrices $\Theta _ { g }$ represent the population‐specific GRN. We further assume that $Z _ { j }$ follows a multinomial distribution Multinomial $( 1 , \pi )$ where $\pi { = } ( \pi _ { 1 } , \ldots , \pi _ { G } )$ is the proportion parameter representing the composition of cell types. In summary, we have the following MPLN model for scRNA‐seq data from mixed populations:

$$
\begin{array}{l} \mathbf {Y} _ {i} \mid \mathbf {X} _ {i} \sim \prod_ {j = 1} ^ {p} \text {P o i s s o n} \left[ I _ {i} \exp \left(X _ {i j}\right) \right], \\ \mathbf {X} _ {j} \mid Z _ {i} = g \sim \mathrm {N} \left(\mu_ {g}, \Theta_ {g} ^ {- 1}\right), \Theta_ {g} > 0, \tag {1} \\ Z _ {i} \sim \text {M u l t i n o m i a l} (1, \pi), \\ \end{array}
$$

where $\Theta _ { g } \succ 0$ means that $\Theta _ { g }$ is positive definite.

Let $\theta = \left( \pi , \mu = \left\{ \mu _ { g } \right\} _ { g = 1 } ^ { G } , \Theta = \left\{ \Theta _ { g } \right\} _ { g = 1 } ^ { G } \right)$ is denoted as unknown model parameters of the model (1).

Let $\begin{array} { r l } { p ( \pmb { \Upsilon } _ { i } \mid \pmb { \Upsilon } _ { i } ) = \prod _ { j = 1 } ^ { p } } & { { } \Big \{ \left[ I _ { \mathfrak { i } } \ominus \boldsymbol { \Upsilon } ( X _ { i j } ) \right] ^ { Y _ { i j } } \ominus \boldsymbol { \Upsilon } \mathsf { e x p } \left[ - I _ { \mathfrak { i } } \ominus \boldsymbol { \Upsilon } ( X _ { i j } ) \right] } \end{array}$

$\left( Y _ { i j } ! \right) ^ { - 1 } \Biggr \}$ be the conditional probability mass function of $\pmb { \ Y } _ { j }$ given $\mathbf { \boldsymbol { \mathsf { X } } } _ { j } .$ Suppose that $p ( \mathbf { \boldsymbol { x } } ; \mu _ { g } , \Theta _ { g } )$ is the density function of the normal distribution with mean $\mu _ { g }$ and covariance ${ \Theta _ { g } } ^ { - 1 }$ . The conditional density function $p$ $( { \pmb X } _ { i } | Z _ { i } ; \quad \mu , \quad \Theta )$ of $\pmb { \mathsf { X } } _ { j }$ given $Z _ { j }$ is $p ( \mathbf { X } _ { i } \mid Z _ { \mathrm { i } } ; \mu$ , $\begin{array} { r } { \Theta ) = \prod _ { g = 1 } ^ { G } p \Big ( \pmb { \mathrm { X } } _ { i } | Z _ { \mathrm { i } } = g ; \mu _ { g } , \Theta _ { g } \Big ) ^ { I ( Z _ { \mathrm { i } } = g ) } } \end{array}$ . Denote $p ( Z _ { \mathrm { i } } ; \pi ) =$ $\textstyle \prod _ { g = 1 } ^ { G } \pi _ { g } ^ { I ( Z _ { \mathrm { i } } = g ) }$ as the probability mass function of the multinomial distribution. The log‐likelihood of the MPLN model (1) is as follows.

$$
\ell_ {n} (\theta) = \sum_ {i = 1} ^ {n} \log \left\{p \left(\mathbf {Y} _ {i}; \theta\right) \right\}, \tag {2}
$$

where $p ( \mathsf { Y } _ { i } ; \theta ) = \iint p ( \mathsf { Y } _ { i } | \mathsf { X } _ { i } ) p ( \mathsf { X } _ { i } | Z _ { i } ; \mu , \Theta ) p ( Z _ { i } ; \pi ) d \mathsf { X } _ { i } d Z _ { i }$ is the marginal probability mass function of $\boldsymbol { \mathsf { Y } } _ { j }$ . Let $\Theta _ { g , I m }$ be the $( I , m )$ th element of $\Theta _ { g }$ . The networks are sparse and can be estimated by minimizing the lasso‐penalized negative log‐likelihood:

$$
- \frac {1}{n} \ell_ {n} (\theta) + \lambda_ {n} \sum_ {g = 1} ^ {G} \| \Theta_ {g} \| _ {1, \text {o f f}}, \tag {3}
$$

where $\lambda _ { n } > 0$ is a tuning parameter to control the sparsity of networks and $\begin{array} { r } { \left. \Theta _ { g } \right. _ { 1 , \mathsf { o f f } } = \sum _ { I \neq m } \mathopen { } \mathclose \bgroup \left| \Theta _ { g , I m } \aftergroup \egroup \right| } \end{array}$ is the off‐diagonal $I _ { 1 }$ ‐norm of $\Theta _ { g }$ .

# 2.1.2 | Variational inference for the MPLN

The log‐likelihood Eq. (2) of the MPLN model involves an intractable integration and thus, directly minimizing

Eq. (3) is computationally very difficult. We therefore adopt the variational inference approach to estimate the networks [19, 20]. Specifically, we approximate the log‐ likelihood Eq. (2) by the evidence low bound (ELBO) $\begin{array} { r l r } { \ell _ { E } ( \theta , \eta ) = } & { { } } & { \mathsf { E } _ { q ( \mathbf { X } , \mathbf { Z } ; \eta ) } \{ \log p ( \mathbf { X } , \mathbf { Z } , \mathbf { Y } ; \theta ) - \log q ( \mathbf { X } , \mathbf { Z } ; \eta ) \} } \end{array}$ , and estimate the model parameters $\theta$ by minimizing $\begin{array} { r } { - \ell _ { E } ( \theta , \eta ) \ + \lambda _ { n } \sum _ { g = 1 } ^ { G } \left. \Theta _ { g } \right. _ { 1 , \mathrm { o f f } } , } \end{array}$ where $p ( \mathbf { \boldsymbol { X } } , \mathbf { \boldsymbol { Z } } , \mathbf { \boldsymbol { Y } } ; \mathbf { \boldsymbol { \theta } } )$ is the complete likelihood of the MPLN model and $q ( \mathbf { X } , \mathbf { Z } ; \eta )$ is the variational distribution for latent variables $\pmb { \times }$ and Z with variational parameters $\eta$ .

For computational considerations, we consider the following variational distribution family. Specifically, conditional on $Z _ { i } ~ = ~ g _ { }$ , this variational distribution family assumes that $X _ { i j } ( j = 1 , . . . , p )$ are independent normal variables with a mean $M _ { g , i j }$ and a variance $S _ { g , i j } .$ . The distribution of $Z _ { j }$ is a multinomial distribution with proportion parameters $\pmb { \mathsf { P } } _ { i } = ( P _ { i 1 } , \hdots , P _ { i G } ) ^ { \mathsf { T } }$ . Denote n p n pThe variational parameters are n $\begin{array} { r } { \pmb { \mathsf { M } } _ { g } = \left( M _ { g , i j } \right) _ { n \times p } , } \end{array}$ $\begin{array} { r } { \pmb { \mathsf { S } } _ { g } = \left( S _ { g , i j } \right) _ { n \times p } , } \end{array}$ $\eta = \left\{ \eta _ { g } \right\} _ { g = 1 } ^ { G } = \left\{ \mathsf { M } _ { g } , \mathsf { S } _ { g } , \right.$ and $\mathsf { \pmb { P } } = ( \mathsf { \pmb { P } } _ { 1 } , . . . , \mathsf { \pmb { P } } _ { n } ) ^ { \top }$ . $\left\{ P _ { i G } \right\} _ { i = 1 } ^ { n } \sum _ { g = 1 } ^ { G }$ with η ∈ H ¼  ηj Sg,ij > 0, PiG ≥ 0, PGg¼1 $P _ { i G } = 1 \bigg \}$ . Thus, the variational distribution family that we consider is:

$$
\begin{array}{l} \mathcal {L} = \left\{q (\mathbf {X}, \mathbf {Z}; \eta) \middle | q (\mathbf {X}, \mathbf {Z}; \eta) = \prod_ {i = 1} ^ {n} \left\{q \left(\mathbf {Z} _ {i}; \mathbf {P} _ {i}\right) \right. \right. \\ \left. \times \prod_ {j = 1} ^ {p} \prod_ {g = 1} ^ {G} q \left(X _ {i j} \mid Z _ {i} = g; M _ {g, i j}, S _ {g, i j}\right) \right\}, \eta \in \mathcal {H} \Biggr \}, \\ \end{array}
$$

where $q ( \mathbb { Z } _ { i } ; \mathbb { P } _ { i } )$ is the density function of Multinomial (1, $\mathsf { P } _ { j } )$ and $q ( X _ { i j } | Z _ { i } = g ; M _ { g , i j } , S _ { g , i j } )$ is the density function of $N ( M _ { g , i j } , S _ { g , i j } )$ .

Given the two matrices A and B, A⊙B is denoted as the Hadamard product, $\pmb { \mathsf { A } } _ { i }$ ⋅ and $\pmb { \mathsf { A } } _ { \cdot j }$ as the $i$ th row, and the $j$ th column as the vectors of A, respectively. Given a vector c, define $D ( \mathbf { c } )$ as the diagonal matrix whose diagonal elements are c. Denote $\theta _ { g } = ( \pi _ { g } , \mu _ { g } ,$ $\Theta _ { g } )$ as the unknown model parameters of the $g$ th population, and

$$
\mathbf {I} = (I _ {1}, \dots , I _ {n}) ^ {\top},
$$

$$
\begin{array}{l} \Sigma_ {g, i} = \left(\mathbf {M} _ {g, i \cdot} - \mu_ {g}\right) \left(\mathbf {M} _ {g, i \cdot} - \mu_ {g}\right) ^ {\intercal} + D \left(\mathbf {S} _ {g, i \cdot}\right), \\ F _ {1} \left(I _ {i}, M _ {g, i j}, S _ {g, i j}\right) = \exp \left(M _ {g, i j} + \frac {1}{2} S _ {g, i j} + \log I _ {i}\right), \\ F _ {2} \left(\Theta_ {g}, \mathbf {M} _ {g, i \cdot}, \mathbf {S} _ {g, i \cdot}, \mu_ {g}\right) = \frac {1}{2} \left\{\log \det  \Theta_ {g} - \operatorname {t r} \left(\Theta_ {g} \Sigma_ {g, i}\right) \right\}. \\ \end{array}
$$

With the variational distribution family $\mathcal { L }$ , the ELBO can be written as $\begin{array} { r } { \ell _ { E } ( \theta , \eta ) = \sum _ { g = 1 } ^ { G } \ell _ { E } ^ { ( g ) } \left( \theta _ { g } , \eta _ { g } \right) } \end{array}$ with

$$
\begin{array}{l} \ell_ {E} ^ {(g)} (\theta_ {g}, \eta_ {g}) = \mathbf {P} _ {\cdot g} ^ {\top} (\Lambda_ {g} ^ {(1)} - \Lambda_ {g} ^ {(2)} + \Lambda_ {g} ^ {(3)}) \mathbf {1} _ {p} + \mathbf {P} _ {\cdot g} ^ {\top} (\Lambda_ {g} ^ {(4)} \\ \left. + \Lambda_ {g} ^ {(5)}\right) + K _ {g} (\mathbf {Y}), \\ \end{array}
$$

where

$$
\begin{array}{l} K _ {g} (\mathbf {Y}) = \sum_ {i, j} P _ {i g} \left\{- \log \left(Y _ {i j}!\right) + Y _ {i j} \log I _ {i} \right\}, \\ \Lambda_ {g} ^ {(1)} = \mathbf {Y} \odot \mathbf {M} _ {g}, \\ \end{array}
$$

$$
\Lambda_ {g} ^ {(2)} = \left(\Lambda_ {g, i j} ^ {(2)}\right) _ {n \times p} = \left(F _ {1} \left(I _ {i}, M _ {g, i j}, S _ {g, i j}\right)\right) _ {n \times p},
$$

$$
\Lambda_ {g} ^ {(3)} = \frac {1}{2} \log \mathbf {S} _ {g},
$$

$$
\Lambda_ {g} ^ {(4)} = \log (\pi_ {g}) \mathbf {1} _ {n} - \log (\mathbf {P} _ {\cdot g}),
$$

$$
\Lambda_ {g} ^ {(5)} = \left(\Lambda_ {g, i} ^ {(5)}\right) _ {n} = \left(F _ {2} \left(\Theta_ {g}, \mathbf {M} _ {g, i}, \mathbf {S} _ {g, i}, \mu_ {g}\right)\right) _ {n}.
$$

In real applications, we may have prior knowledge that some node pairs cannot have direct interactions. In this case, we can directly set the corresponding edges to zero. Denote $E _ { p }$ as the set of edges that are priorly known to be zero. Generally, we consider the following optimization problem.

$$
\underset {\theta , \eta} {\min } \left\{- \ell_ {E} (\boldsymbol {\theta}, \boldsymbol {\eta}) + \lambda_ {n} \sum_ {g = 1} ^ {G} \left\| \Theta_ {g} \right\| _ {1, \text {o f f}} \right\} \tag {4}
$$

with $\Theta _ { g } > 0 , \Theta _ { g , I m } = 0$ for $( I , m ) \in E _ { p } , \eta \in \mathcal { H } .$

We develop a block‐wise descent algorithm called VMPLN to optimize Eq. (4). The details of the optimization process of the VMPLN algorithm are shown in the Section 4.2. Gtively updates P, π, $\left\{ { \pmb { \mathsf { M } } } _ { g } \right\} _ { g = 1 } ^ { G }$ $\textstyle { \bigl \{ \bullet _ { g } \bigr \} _ { g = 1 } ^ { G } }$ VMPand $\left\{ \Theta _ { g } \right\} _ { g = 1 } ^ { G }$ until the changes in the loss function and parameters between two successive update steps are small. Other than � Mg �Gg¼1, $\left\{ { \pmb { \mathsf { M } } } _ { g } \right\} _ { g = 1 } ^ { G }$ all other parameters can be optimized directly using either explicit updating formulas or available well‐performing optimization methods (Newton–Raphson algorithm and Glasso algorithm [9, 10]). The variational parameters $\left\{ { \pmb { \mathsf { M } } } _ { g } \right\} _ { g = 1 } ^ { G }$ are much more difficult to optimize (see formula (7) in the Section 4.2). Directly applying the Raphson algorithm to optimize $\left\{ { \pmb { \mathsf { M } } } _ { g } \right\} _ { g = 1 } ^ { G }$ ional Newton–would involve calculating matrix inversions for nG different $p \ \times \ p$

matrices, making it computationally very expensive. To address this issue, we developed an efficient algorithm based on the alternating direction method of multipliers (ADMM) algorithm, which only needs to calculate matrix inversions for G different $p \ \times \ p$ matrices during optimization, making it computationally much more efficient.

We select the tuning parameter $\lambda _ { n } > 0$ for each $\Theta _ { g }$ independently by minimizing the integrated complete likelihood criterion (ICL) [23]

$$
- 2 \ell_ {E} ^ {(g)} (\hat {\eta}, \hat {\theta}) + \log \left(\mathbf {1} _ {n} ^ {\top} \hat {\mathbf {P}} _ {\cdot g}\right) s (\hat {\Theta} _ {g}), \tag {5}
$$

where $s ( \hat { \Theta } _ { g } )$ denotes the number of nonzero elements in $\hat { \Theta } _ { g }$ . We can also select the tuning parameter $\lambda _ { n }$ such that the estimated network has the desired density.

# 2.2 | VMPLN accurately recovered the network relationship for different populations in simulations

In this section, we perform simulation to evaluate the performance of VMPLN and compare with available graphical methods and single‐cell GRN estimation methods, including Glasso [10], LPGM [13], VPLN [15], PPCOR [24], GENIE3 [25] and PIDC [8]. For VMPLN, we use the clustering results given by the K‐means algorithm as the initial value and infer the networks jointly for all populations. For the other algorithms, we cluster the samples using the K‐means algorithm and infer a network for each cluster separately.

# 2.2.1 | Simulation setups

We first generate simulation data based on the MPLN model (See Section 2.1.1). The number of populations is set as $\mathtt { G } = 3$ and the proportion parameter $\pi$ is set as $( { \frac { 1 } { 3 } } , { \frac { 1 } { 3 } } , { \frac { 1 } { 3 } } )$ . The number of observations is $n = 3 0 0 0$ . We consider 48 different simulation scenarios, which are 3 population‐mixing levels (low, middle, and high) $\times ~ 2$ dropout levels (i.e., the percent of zeros in data, low and high) $\times 2$ dimension setups $( p = 1 0 0 , 3 0 0 ) \times 4$ graph structures. In each scenario, we generate 50 datasets, and the details of the data generation process are shown in the Supporting Information S1: Section S1.1. The four graph structures include:

1. Random graph: Pairs of nodes are connected with probability 0.1. Nonzero edges are randomly set as 0.3 or $- 0 . 3$ .   
2. Hub graph: $20 \%$ of nodes are set as hub nodes. A hub node is connected to another node with probability 0.1. Non‐hub nodes are not connected to each other. Nonzero edges are randomly set as 0.3 or   0.3.

3. Blocked random graph: The nodes are divided into 5 blocks of equal size. Pairs of nodes within the same block are connected with probability 0.1. Nodes in different blocks are not connected. Nonzero edges are randomly set as 0.3 or   0.3.   
4. Scale‐free graph: The Barabasi–Albert model [26] is used to generate a scale‐free graph with power 1. Nonzero edges are randomly set as 0.3 or   0.3.

To test VMPLN’s performance under the misspecified model setting, we also generate simulation data using a mixture multinomial log‐normal distribution. In this model, the conditional Poisson layer of the MPLN is replaced with a conditional multinomial distribution, which is as follows.

$$
\mathbf {Y} _ {i} \mid \mathbf {X} _ {i} \sim \text {M u l t i n o m i a l} \left(\left\lfloor \sum_ {j = 1} ^ {p} \lambda_ {i j} \right\rfloor , \frac {\lambda_ {i}}{\sum_ {j = 1} ^ {p} \lambda_ {i j}}\right), \tag {6}
$$

where $\lambda _ { i j } = I _ { i } { \tt e x p } ( X _ { i , j } )$ , $\lambda _ { i } = ( \lambda _ { i 1 } , . . . , \lambda _ { i p } )$ , and $\lfloor \sum _ { j = 1 } ^ { p } \lambda _ { i j } \rfloor$ represents the maximum integer that does not exceed $\textstyle \sum _ { j = 1 } ^ { p } \lambda _ { i j }$ . The simulation data are similarly generated.

# 2.2.2 | Performance comparison

The available methods often report network estimates with very different densities. Dense network predictions usually have a high sensitivity and a low specificity, but sparse network predictions have a low sensitivity and a high specificity. To make dense and sparse network predictions comparable, we adopt two criteria used in a previous benchmark work on network inference to evaluate the accuracy [27], called the pAUPRC ratio and the early precision ratio to evaluate the algorithms (See Section 4.3).

We first compare the algorithms using their default parameters or default ways of selecting tuning parameters (see Supporting Information S1: Section S1.2 for details). Figure 2 shows the boxplots of pAUPRC ratios for different algorithms under different scenarios. Overall, VMPLN is the best‐performing algorithm in terms of the pAUPRC ratio. The advantage of VMPLN is more pronounced when the populations have a higher mixing level, suggesting that, compared with the two‐step procedure, the joint analysis of network inference and clustering can help to improve the network inference. The results for the early precision ratios are similar and shown in Figure S1a.

Tuning parameter selection methods can have a large impact on the network estimates. To eliminate this influence, we tune the parameters such that the estimated networks from different algorithms have $20 \%$ nonzero edges (twice the density of the true network) (see Supporting Information S1: Section S1.2 for details), and compare their pAUPRC ratios (Figure 3) and

![](images/7e911b23ba1dba6cef135b0eb2c0916f2cf9e413e52fe6f1d04cacde9339f6a0.jpg)  
Random graph

![](images/920df33bac2247cc367e25ee39f7b52bab27be2649cbb85b319f97d8a25b4f45.jpg)  
Hub graph

![](images/1deb8d32b3d2821765df3aad80e6b2e9721a2cf9ec5df7c1e0ecf376084a1342.jpg)  
Blocked random graph

![](images/284628f35ce6f2d16a1e5bbe03306d14dab12b0e814329f7cc46f1c80e4e07ef.jpg)  
Scale-free graph   
F I G U R E 2 The pAUPRC ratios for four graphs. The parameters are set to their default values or tuned using their default methods.

early precision ratios (Figure S1b). Similarly, VMPLN has the best performance in most scenarios, especially in cases with high mixing levels. For example, in the simulation of the hub graph with $p \ = \ 1 0 0$ and low dropout, VMPLN has mean pAUPRC ratios of 8.63 and 8.72 in the high and low mixing scenarios, respectively, which are about $2 1 \%$ and $5 \%$ larger than the pAUPRC ratios (7.12 and 8.26) of VPLN under the same scenarios. All algorithms tend to have decreased performances in higher dimensions or with high dropout rates and VMPLN consistently has better performances in these more difficult settings.

The simulation results for the data generated from the misspecified model (i.e., the compositional model (6)) are shown in Figure S1C–F. Similarly, VMPLN also performs better in most simulation settings. We further assessed the memory and time efficiency across various methods. Tables S1 and S2 illustrate that VMPLN’s memory usage is moderate relative to competitors. Despite VMPLN incurring substantial time costs (Tables S3 and S4), its performance is justified. Unlike other methods that independently train the

model parameters for pre‐clustering cell types and have fewer parameters, VMPLN iteratively updates parameters across all cell types. Notably, the efficient ADMM algorithm developed for the variational parameter Mg Gg¼1 $\left\{ { \pmb { \mathsf { M } } } _ { g } \right\} _ { g = 1 } ^ { G }$ optimization (see Section 4.2) enables VMPLN to maintain time costs comparable to VPLN, which has a much lower computational complexity. Additionally, VMPLN supports CPU parallel computation to boost training efficiency.

# 2.3 VMPLN accurately recovered the regulation relationship in scRNA‐seq benchmark data

In this section, we evaluate VMPLN and compare it with other state‐of‐the‐art GRN inference algorithms using two real scRNA‐seq datasets. One dataset is the scRNA‐seq of human peripheral blood mononuclear cells (PBMC) profiled by Ref. [28] (Kang dataset, 7217 cells from 10 cell types), and another dataset is the

![](images/850431587e78730b6adf44e0f181b8a9dbdacf87aaf27360e10254056cd198ad.jpg)  
Random graph

![](images/3b086ffe04bf253eb4073f5b52fbcea6b22037d52f98b3f1c5621a65a8a1db13.jpg)  
Hub graph

![](images/77de10b938972390cd24892496ad534db73dbcf6acc9130d06f727d91a9d5144.jpg)  
Blocked random graph

![](images/f85fde00b7ad066a1f310ae1e059e03bcbca50123d3697a834c9f1eea00e2346.jpg)  
Scale-free graph   
F I G U R E 3 The pAUPRC ratios for four graphs. The edge score cutoffs or the tuning parameters are selected such that the network density is $20 \%$ .

scRNA‐seq data of human PBMC cells profiled by Ref. [29] (Zheng dataset, 7242 cells from 6 cell types). The number of cells in each cell type in the two datasets is listed in Table S5. Figure S2 shows that there is a relatively high mixing degree between different cell types in these two benchmarking datasets. Both datasets consist of two batches. We use one of the two batches and the public GRN databases to construct silver standards (see Supporting Information S1: Sections S2.2–S2.3 for details), and test different algorithms using another batch. Regulatory relationships are inferred for the top 300, 400, and 500 highly variable genes selected by Seurat [30] and evaluated by comparing them with the silver standards. For algorithms other than VMPLN, the cell types are first identified using the K‐means algorithm, and gene regulatory relationships among highly variable genes are inferred for each cell type. We compare the algorithms at the same network density $( 5 \% )$ in terms of the pAUPRC ratio, the early precision ratio, and the stability. The pAUPRC ratios and early precision ratios are calculated by comparing them with the silver standard. The stability is defined as the median of pairwise Jaccard indexes

between the networks estimated from 100 randomly down‐sampled $( 9 0 \% )$ datasets.

Figure 4 shows the heatmap of the pAUPRC ratio, the early precision ratio, and the stability of the nine methods (seven methods evaluated in the simulation and two additional single‐cell GRN inference methods: CSN [31] and SINCERITIES [32]) for these two benchmarking datasets using TFs and 500 most highly variable genes. The algorithms are ordered by the average ranking of both pAUPRC ratios and early precision ratios across all cell types. In Kang dataset, VMPLN has the highest pAUPRC ratio, or highest early precision ratio, in 5/10 cell types, while the second‐best method, VPLN, has the highest pAUPRC ratio in 3/10 cell types and the highest early precision ratio in 4/10 cell types. In Zheng dataset, VMPLN has the highest pAUPRC ratio in 2/6 cell types and the highest early precision ratio in 3/6 cell types, while the second‐best method, VPLN, does not hold the highest ratio across all cell types. In addition, VMPLN is the only method that consistently outperforms the random predictor across all cell types. The stability of VMPLN is also reasonable and roughly similar to GENIE3. Note that

![](images/82878d030f5db3216ee749e5b1b44e4736cf505399a1d47a044ede5febbf5e97.jpg)  
F I G U R E 4 The performance of the network inference algorithms in two evaluation scRNA‐seq datasets using TFs and 500 most highly variable genes. The colors represent the scaled values of these metrics within each cell type, and the actual values are marked in the boxes. Black color in the boxes: the random predictor performs better. scRNA‐seq, single‐cell RNA sequencing.

GENIE3 is a tree‐ensemble‐based method that uses data perturbation for network estimation and thus should have good stability. Figure S3 showed the performance in two datasets using 300 and 400 most highly variable genes. VMPLN consistently outperforms other algorithms with higher average ranks of both pAUPRC ratios and early precision ratios across cell types, demonstrating robust stability.

# 2.4 | VMPLN can be applied to identify the biological processes in COVID‐19 scRNA data

We apply VMPLN to a SARS‐CoV‐2 dataset consisting of 29,980 bronchoalveolar lavage fluid macrophage cells from 8 patients, including 2 patients with moderate

SARS‐CoV‐2 infection and 6 patients with severe infection. Liao et al. clustered the macrophages into four clusters [33], including two classic M1‐like macrophage groups (Group 1 and Group 2), the alternative M2‐like macrophages (Group 3), and the alveolar macrophages (Group 4). The four macrophages clusters seem to have a high mixing degree (Figure S4). The GRNs of the top 1000 highly variable genes for these four macrophage groups are inferred using VMPLN (Figure 5A and Figure S5). We focus on the alveolar macrophages (Group 4), since unlike other macrophage groups, the proportion of the alveolar macrophages (Group 4) tends to be smaller in patients with severe infection [33].

Various transcription factors exhibit a large weighted degree (weighted by absolute partial correlations) difference between the GRNs in the moderate

![](images/bbd0c9d45119f70ef8a214898b5c92f869e129684e86782219953b83b53e656d.jpg)  
  
B

![](images/34977de274e004168d2ebe8b1ea919635f5ba2118daff44a3c046c741220d198.jpg)

![](images/a50ca1502f885a02df266fa8fbb72b73bc48dc594e6a409910389eba2be37b0b.jpg)  
C   
E

![](images/5227c3ec383371e1d65d635734512ff1a80242d32b428e8cbb04b1428c40a603.jpg)

![](images/71a64cbd2aa6af8c57b11efb364ac201b25cd4cceea05cdf98632da0067ce0cb.jpg)  
D   
F I G U R E 5 The GRN analysis of the COVID‐19 data. (A) The inferred gene regulatory networks of Group 4 macrophages in severe and moderate patients. The size of the node represents the weighted node degree. (B) Gene ontology enrichment analysis of transcription factors' target genes. Transcription factors are selected as those with a large weighted degree difference $_ { ( > 0 . 2 ) }$ between severe and moderate patients. Activation and inhibition mean that the regulatory relationships are positive and negative, respectively. Left panel: $p$ ‐values of gene ontology terms. Right panel: differences in the number of genes in the gene ontology terms between severe and moderate patients. (C) The genes regulated by NR4A1. (D) The expression of the genes regulated by NR4A1 only in severe patients. “*”, $p$ value $< 0 . 0 5$ . “****”, $p$ value $< 1 0 ^ { - 1 0 }$ . (E) Differential gene expression analysis between cells with and without SARS‐CoV‐2 infection in macrophage single‐cell data from Ref. [34]. MoAM2, monocyte‐derived alveolar macrophage 2. TRAM, tissue‐resident alveolar macrophage 2. One‐sided Wilcoxon rank‐ sum test is used. SARS‐CoV‐2, syndrome coronavirus 2. GRN, gene regulatory network.

and severe patients (Figure S6). Gene ontology enrichment analysis of their target genes (Figure 5B) shows that, as expected, many target genes are involved in immune responses such as leukocyte migration and regulation of T cell activation. Interestingly, we observe that several gene ontology terms are only enriched in severe patients, such as response to unfolded protein (UPR) and response to endoplasmic reticulum (ER) stress, mainly due to the activation of target genes of NR4A1 (Figure 5B). Moreover, the expression of genes regulated by NR4A1 only in severe patients are significantly upregulated in severe patients compared with moderate patients (Figure 5D). Similar analyses of the other macrophage groups also show that UPR is more enriched in severe patients than in moderate patients (Figure S7).

The UPR and ER stress processes are frequently activated in cells infected by viruses [35] including coronavirus [36], indicating that alveolar macrophages might be infected by SARS‐CoV‐2. In fact, a recent study showed that macrophages can be infected by SARS‐CoV‐2, and the infected macrophages activate T cells to promote alveolitis in patients with severe COVID‐19 [34]. These studies imply that the UPR and ER stress‐related genes might be activated in SARS‐ CoV‐2‐infected macrophages through modulation of TFs such as NR4A1. Macrophage single‐cell data in Ref. [34] has SARS‐CoV‐2 infection information for each single cell and thus allows expression comparison between cells with or without SARS‐CoV‐2 infection. We take the UPR and ER stress‐related genes that are regulated by NR4A1 only in severe patients (Figure 5C) and compare their expressions between cells with and without SARS‐CoV‐2 infection in macrophage single‐ cell data from Ref. [34]. We find that most of these genes are indeed significantly differentially expressed (Figure 5E). In light of these findings, we reason that NR4A1 might play an important role in regulating cellular responses to the SARS‐CoV‐2 infection. A number of NR4A1’s target genes, including IRF1 and HSP90, have recently been discovered to be potential therapeutic targets for COVID‐19 [37, 38]. NR4A1 and its target genes that we identified here may also serve as potential therapeutic targets.

# 3 | DISCUSSION

In this paper, we develop a regulatory network inference method called VMPLN for scRNA‐seq data. Instead of using the two‐step procedure for network inference, VMPLN performs clustering and network inference simultaneously and is thus especially suitable for scRNA‐seq with mixed cell types. Most of the scRNA‐seq data contains multiple cell types. We expect that VMPLN will have many applications in single‐cell studies.

A potential limitation of VMPLN is that it assumes that the regulatory relationships are linear. If the regulatory relationships are far from being linear, VMPLN will not perform well. Methods such as GENIE3 can allow the regulatory relationships to be nonlinear, but they require pre‐clustering before network inference. One important research direction is to develop network methods that can account for nonlinear regulatory relationships as well as mixed cell populations. In addition, VMPLN is developed for scRNA‐seq data. Other data and information can only be incorporated by setting the prior edges. Currently, single‐cell multi‐ omics technologies have been developed [39]. Developing network inference methods that can integrate multi‐omics data can help to improve sensitivity and reduce false discoveries. Another limitation of VMPLN is determining the optimal number of cell types, which presents a significant challenge in analyzing scRNA‐ seq data [40]. We could use pre‐clustering and biological priors to guide the selection of cell type numbers, or alternatively, we could further enhance the mixture‐PLN model by incorporating Dirichlet process mixtures [41] or other criteria that enable the joint inference of the cell type number.

# 4 MATERIALS AND METHODS

# 4.1 | Datasets

To train and evaluate our model, we collected three benchmark single‐cell RNA‐seq datasets, including Kang dataset [28], Zheng dataset [29], and Liao dataset [33]. The Kang dataset was derived from Ref. [28], which is the scRNA‐seq data of human PBMC, and contains 7217 cells from 10 cell types. The Zheng dataset was derived from Ref. [29], which is the scRNA‐ seq data of PBMC and contains 7424 cells from 6 cell types. The Liao dataset was derived from Ref. [33], which is the scRNA‐seq data of 29,980 bronchoalveolar lavage fluid macrophage cells from eight patients, including two patients with moderate SARS‐CoV‐2 infection and six patients with severe infection. More details about the collected datasets can be found in Supporting Information S1. To support the identified biological processes in the SARS‐CoV‐2 study, we also collect a single‐cell RNA‐seq dataset, which has SARS‐ CoV‐2 infection information for each single cell [34]. All data used are available and can be accessed at zenodo website (records/7069698).

# 4.2 | The optimization process of the VMPLN algorithm

We develop a block‐wise descent algorithm called VMPLN to optimize (4). Let

$$
L _ {1} \left(\mathbf {M} _ {g, i}, \boldsymbol {\Theta} _ {g}, \mu_ {g}\right) = \frac {\left(\mathbf {M} _ {g , i} - \boldsymbol {\mu} _ {g}\right) ^ {\top} \boldsymbol {\Theta} _ {g} \left(\mathbf {M} _ {g , i} - \boldsymbol {\mu} _ {g}\right)}{2},
$$

$$
L _ {2} \left(M _ {g, i j}, I _ {i}, S _ {g, i j}\right) = - \Lambda_ {g, i j} ^ {(1)} + F _ {1} \left(I _ {i}, M _ {g, i j}, S _ {g, i j} ^ {(k + 1)}\right),
$$

where ð1Þ $\Lambda _ { g , i j } ^ { ( 1 ) } = \mathsf { Y } _ { i j } \times M _ { g , i j } , \ F _ { 1 } ( I _ { i } , M _ { g , i j } , \mathsf { S } _ { g , i j } ^ { ( k + 1 ) } ) = \mathsf { e x p } ( M _ { g , i j }$

$$
+ \frac {1}{2} S _ {g, i j} + \log I _ {i}).
$$

$\left\{ { \pmb { \mathsf { M } } } _ { g } \right\} _ { g = 1 } ^ { G }$ Given the initial values, we iteratively update P, , � Sg �Gg¼1, μ, and $\left\{ \Theta _ { g } \right\} _ { g = 1 } ^ { G }$ and terminate the $\pi _ { : }$ , iteration if changes between two successive update steps are small. The VMPLN algorithm is summarized in Algorithm 1. The parameters P, $\pi _ { \mathrm { : } }$ , and $\mu$ all have explicit updating formulas and can be efficiently calculated. For the parameter S, given all other parameters, the loss function can be decomposed into a sum of npG functions, each of which only involves one $S _ { g , j j }$ and can be efficiently solved by the Newton–Raphson algorithm. For the network parameters $\Theta _ { g }$ $( g = 1 , \ldots , G )$ , given all other parameters, the corresponding sub‐optimization problem is equivalent to solving G independent Glasso problems [9, 10].

For the parameters M, the sub‐optimization problem corresponding to ${ \pmb M } _ { g }$ $( g = 1 , \ldots , G )$ is

$$
\begin{array}{l} \underset {\left\{\mathbf {M} _ {g} \right\} _ {g = 1} ^ {G}} {\operatorname {a r g m i n}} \left\{\sum_ {g = 1} ^ {G} \sum_ {i = 1} ^ {n} P _ {i g} \left\{L _ {1} \left(\mathbf {M} _ {g, i}, \hat {\boldsymbol {\Theta}} _ {g} ^ {(k)}, \hat {\boldsymbol {\mu}} _ {g} ^ {(k)}\right) \right. \right. \\ \left. \left. + \sum_ {j = 1} ^ {p} L _ {2} \left(M _ {g, i j}, I _ {i}, \hat {S} _ {g, i j} ^ {(k)}\right) \right\} \right\}, \tag {7} \\ \end{array}
$$

which is equivalent to nG independent optimization problems $( ^ { \star } )$ in Algorithm 1. We develop an efficient algorithm based on the ADMM algorithm [42] to optimize $( ^ { \star } )$ in Algorithm 1. Specifically, we introduce an auxiliary matrix ${ \pmb { \mathsf { N } } } _ { g }$ for $\pmb { { \mathsf { M } } } _ { g }$ , and denote:

$$
\begin{array}{l} L _ {M} \left(\mathbf {M} _ {g, i \cdot}, \mathbf {N} _ {g, i \cdot}\right) = L _ {1} \left(\mathbf {N} _ {g, i \cdot}, \hat {\Theta} _ {g} ^ {(k)}, \hat {\mu} _ {g} ^ {(k)}\right) \\ + \sum_ {j = 1} ^ {p} L _ {2} \left(M _ {g, i j}, I _ {i}, \hat {S} _ {g, i j} ^ {(k)}\right). \\ \end{array}
$$

Solving $( ^ { \star } )$ in Algorithm 1 is equivalent to solving the following problem

$$
\underset {\mathbf {M} _ {g, i \cdot}, \mathbf {N} _ {g, i \cdot}} {\operatorname {a r g m i n}} \left\{L _ {M} \left(\mathbf {M} _ {g, i \cdot}, \mathbf {N} _ {g, i \cdot}\right) \right\} \text {w i t h} \mathbf {M} _ {g, i \cdot} = \mathbf {N} _ {g, i \cdot}. \tag {8}
$$

The augmented Lagrangian of the optimization problem (8) is as follows

$$
\begin{array}{l} L _ {M} \left(\mathbf {M} _ {g, i}, \mathbf {N} _ {g, i}\right) + \sum_ {j = 1} ^ {p} \alpha_ {j} \left(M _ {g, i j} - N _ {g, i j}\right) \\ + \frac {\rho}{2} \sum_ {j = 1} ^ {p} \alpha_ {j} \left(M _ {g, i j} - N _ {g, i j}\right) ^ {2}, \\ \end{array}
$$

where $\alpha = ( \alpha _ { 1 } , . . . , \alpha _ { p } )$ is the Lagrangian multiplier, and $\rho$ is the step size. Given initial values, we iteratively update $\boldsymbol { \mathsf { M } } _ { g , i \cdot }$ , $\mathsf { N } _ { g , i }$ , and $\alpha$ (Algorithm 2). The optimization problem for $\boldsymbol { \mathsf { M } } _ { g , i \cdot }$ can be decomposed into $p$ independent one‐dimensional optimization problems, which can be easily optimized by the one‐ dimensional Newton–Raphson algorithm (Step 1 in Algorithm 2). The optimization problem for $\mathsf { N } _ { g , i }$ has an explicit solution and involves inverting the matrix $\rho \mathbf { I } + \hat { \boldsymbol { \Theta } } _ { g } ^ { ( k ) }$ (Step 2 in Algorithm 2). We only need to invert the matrix $\rho \mathbf { I } + \hat { \Theta } _ { g } ^ { ( k ) }$ þ Θ^ðkÞ once. In total, the M‐step of Algorithm 1 involves nG optimization problems $( ^ { \star } )$ in Algorithm 1, but we only need to calculate $p \ \times \ p$ matrix inversions G times in the nG runs of Algorithm 2.

To initialize the parameters in Algorithm 1, we perform dimension reduction using principal component analysis on the normalized data $\begin{array} { r } { \widetilde { \mathbf { Y } } = \mathsf { l o g } \frac { \mathbf { Y } + 1 } { \mathrm { ~ \widetilde { \mathsf { I } } ~ } \mathbf { 1 } _ { p } ^ { \mathsf { T } } } } \end{array}$ with

$\hat { I } _ { i } = \sum _ { j = 1 } ^ { p } \frac { Y _ { i j } } { 1 0 ^ { 4 } } \ ( i = 1 , 2 , . . . , n )$ 104 Yij . Then, we use K‐means [43]

to cluster single cells in the low‐dimensional space. We conduct three random starts to optimize clustering assignment and ensure convergence. Let $\tilde { Z } _ { i } \in \{ 1 , 2 , \ldots ,$ , $\boldsymbol { G } \boldsymbol  \}$ be the clustering label of the ith cell. The parameters are initialized as:

$$
\hat {P} _ {i g} ^ {(0)} = I \Big (\tilde {Z} _ {i} = g \Big), \hat {M} _ {g, i j} ^ {(0)} = \tilde {Y} _ {i j}, \hat {S} _ {g, i j} ^ {(0)} = 1 0 ^ {- 5},
$$

$$
\hat {\pi} _ {g} ^ {(0)} = \frac {1}{n} \sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(0)}, \hat {\mu} _ {g j} ^ {(0)} = \left(\sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(0)}\right) ^ {- 1} \sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(0)} \hat {M} _ {g, i j} ^ {(0)},
$$

$$
\text {w i t h} g = 1, \dots , G; i = 1, \dots , n; j = 1, \dots , p.
$$

The precision matrix $\hat { \Theta } _ { g } ^ { ( 0 ) }$ Θ^ð0g of the gth cell type is initialized by the Glasso algorithm with its penalty parameter as ${ { 1 0 } ^ { - 6 } }$ and its covariance matrix $\hat { \Sigma } _ { g } ^ { ( 0 ) }$ , which is as follows.

$$
\hat {\Sigma} _ {g} ^ {(0)} = \frac {\sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(0)} \left\{\hat {\mathbf {M}} _ {g , i .} ^ {(0)} \hat {\mathbf {M}} _ {g , i .} ^ {(0) ^ {\top}} + D \left(\hat {\mathbf {S}} _ {g , i .} ^ {(0)}\right) \right\}}{\sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(0)}}.
$$

# Algorithm 1. Framework of VMPLN.

1:Input:Count data $\mathbf { Y }$ ,thepre-estimated library size l,the number of populations $G$ $\mathcal { N } = \{ 1 , \dots , n \} , \mathcal { G } =$ $\{ 1 , \ldots , G \} , \mathcal { S } = \{ 1 , \ldots , p \}$ ,the tuning parameter $\lambda _ { n }$ ,theoptional prior set of zero edges $E _ { p }$ ,themaximum iteration number $K > 0$ and the convergence thresholds $\epsilon _ { L } , \epsilon _ { s }$   
2:Output: $\hat { \pi } , \hat { \mu } , \{ \boldsymbol { \Theta } _ { g } \} _ { g = 1 } ^ { G } , \{ \boldsymbol { \mathrm { M } } _ { g } \} _ { g = 1 } ^ { G } , \{ \tilde { \mathbf { S } } _ { g } \} _ { g = 1 } ^ { G } , \tilde { \mathbf { P } }$   
3:Initialization step.Let $\delta _ { L } = 1 0 ^ { 6 } , \delta _ { s } = p ( p + 1 ) / 2 , k = 0$ and initialize $\theta , \eta$ $\theta ^ { ( 0 ) } , \eta ^ { ( 0 ) }$   
4:while $\delta _ { L } > \epsilon _ { L }$ $k \leq \kappa$ do

end

P-step.For each $( i , g ) \in \mathcal { N } \times \mathcal { G }$ ,compute

$$
U _ {i g} ^ {(k)} = F _ {2} \left(\hat {\boldsymbol {\Theta}} _ {g} ^ {(k)}, \hat {\mathbf {M}} _ {g, i} ^ {(k)}, \hat {\mathbf {S}} _ {g, i} ^ {(k)}, \hat {\boldsymbol {\mu}} _ {g} ^ {(k)}\right)
$$

andupdate

$$
\hat {P} _ {i g} ^ {(k + 1)} = \hat {\pi} _ {g} ^ {(k)} \exp \left(U _ {i g} ^ {(k)}\right) / \sum_ {l = 1} ^ {G} \left\{\hat {\pi} _ {l} ^ {(k)} \exp \left(U _ {i l} ^ {(k)}\right) \right\}.
$$

π-step.For each $g \in \mathcal { G }$ ,update

$$
\hat {\pi} _ {g} ^ {(k + 1)} = n ^ {- 1} \sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(k + 1)}.
$$

M-step.For each $( i , g ) \in \mathcal { N } \times \mathcal { G }$ ,update

$$
\hat {\mathbf {M}} _ {g, i \cdot} ^ {(k + 1)} = \underset {\mathbf {M} _ {g, i \cdot}} {\arg \min } \left\{L _ {1} \left(\mathbf {M} _ {g, i \cdot}, \hat {\boldsymbol {\Theta}} _ {g} ^ {(k)}, \hat {\boldsymbol {\mu}} _ {g} ^ {(k)}\right) + \sum_ {j = 1} ^ {p} L _ {2} \left(M _ {g, i j}, l _ {i}, \hat {S} _ {g, i j} ^ {(k)}\right) \right\}.
$$

S-step.For each $( i , g , j ) \in \mathcal { N } \times \mathcal { G } \times \mathcal { P }$ ,update

$$
\hat {S} _ {g, i j} ^ {(k + 1)} = \underset {S _ {g, i j} > 0} {\arg \min } \left\{F _ {1} \left(l _ {i}, \hat {M} _ {g, i j} ^ {(k + 1)}, S _ {g, i j}\right) + \frac {\hat {\Theta} _ {g , j j} ^ {(k)} S _ {g , i j}}{2} - \frac {\log S _ {g , i j}}{2} \right\}.
$$

$\underline { { \boldsymbol { \mu } } }$ -step.Foreach $( g , j ) \in \mathcal { G } \times \mathcal { P }$ ,update

$$
\hat {\mu} _ {g j} ^ {(k + 1)} = \frac {\sum_ {i = 1} ^ {n} \left(\hat {P} _ {i g} ^ {(k + 1)} \hat {M} _ {g , i j} ^ {(k + 1)}\right)}{\sum_ {i = 1} ^ {n} \hat {P} _ {i g} ^ {(k + 1)}}.
$$

$\underline { { \boldsymbol { \Theta } } } _ { g }$ -step.For each $g \in \mathcal { G }$ ,compute

$$
\tilde {\mathbf {M}} _ {g, i \cdot} ^ {(k + 1)} = \hat {\mathbf {M}} _ {g, i \cdot} ^ {(k + 1)} - \hat {\mu} _ {g} ^ {(k + 1)}, \quad \hat {\boldsymbol {\Sigma}} _ {g} ^ {(k + 1)} = \frac {\sum_ {i = 1} ^ {n} \hat {\mathbf {P}} _ {i g} ^ {(k + 1)} \left\{\tilde {\mathbf {M}} _ {g , i \cdot} ^ {(k + 1)} \tilde {\mathbf {M}} _ {g , i \cdot} ^ {(k + 1) T} + D \left(\hat {\mathbf {S}} _ {g , i \cdot} ^ {(k + 1)}\right) \right\}}{\sum_ {i = 1} ^ {n} \hat {\mathbf {P}} _ {i g} ^ {(k + 1)}}
$$

and update

$$
\hat {\Theta} _ {g} ^ {(k + 1)} = \underset {\Theta_ {g}} {\arg \min } \left\{- \frac {\log \det  \Theta_ {g}}{2} + \frac {\operatorname {t r} \left(\Theta_ {g} \hat {\Sigma} _ {g} ^ {(k + 1)}\right)}{2} + \frac {\lambda_ {n}}{\mathbf {1} _ {n} ^ {T} \hat {\mathbf {P}} _ {g} ^ {(k + 1)}} \| \Theta_ {g} \| _ {1, \text {o f f}} \right\}
$$

$\Theta _ { g } \succ 0$ $( l , m ) \in E _ { p }$

Evaluation step. Update

$$
\delta_ {s} = \max  _ {g \in \mathcal {G}} \left\{\frac {\sum_ {l <   m} \left| \operatorname {s i g n} \left(\hat {\Theta} _ {g , l m} ^ {(k + 1)}\right) - \operatorname {s i g n} \left(\hat {\Theta} _ {g , l m} ^ {(k)}\right) \right|}{\binom {p} {2}} \right\},
$$

$$
\delta_ {L} = \delta \left(\ell_ {\mathrm {E}} \left(\hat {\boldsymbol {\eta}} ^ {(k + 1)}, \hat {\boldsymbol {\theta}} ^ {(k + 1)}\right), \ell_ {\mathrm {E}} \left(\hat {\boldsymbol {\eta}} ^ {(k)}, \hat {\boldsymbol {\theta}} ^ {(k)}\right)\right), \delta (a, b) = | a - b | / b, k = k + 1.
$$

# Algorithm 2. ADMM algorithm for updating $M _ { g , i }$

1: Input:Count data $\mathbf { Y }$ ,the pre-estimated library sizel,the current estimation of parameters $\hat { \mathbf { S } } _ { g , i \cdot } , \hat { \Theta } _ { g } , \hat { \mu } _ { g }$ maximum iteration number $T > 0$ and theconvergence threshold $\epsilon M$   
2:Output: $\mathrm { M } _ { g , i \cdot }$   
3:Initialization step.Let $t = 0 , \delta _ { M } = 1 0 ^ { 6 }$ $\hat { \mathbf { M } } _ { g , i \cdot } ^ { ( 0 ) } = \hat { \mathbf { N } } _ { g , i \cdot } ^ { ( 0 ) } = \hat { \mathbf { M } } _ { g , i \cdot }$ $\hat { \mathbf { \alpha } } ^ { ( 0 ) } = \mathbf { 0 }$   
4:while $t \leq T$ and $\delta _ { M } > \epsilon _ { M }$ do

end

Step 1.For each $j \in \{ 1 , \dotsc , p \}$ ,update

$$
\hat {M} _ {g, i j} ^ {(t + 1)} = \underset {M _ {g, i j}} {\arg \min } \left\{L _ {2} \left(M _ {g, i j}, l _ {i}, \hat {S} _ {g, i j}\right) + \hat {\alpha} _ {j} ^ {(t)} \left(M _ {g, i j} - \hat {N} _ {g, i j} ^ {(t)}\right) + \frac {\rho}{2} \left(M _ {g, i j} - \hat {N} _ {g, i j} ^ {(t)}\right) ^ {2} \right\}.
$$

Step2.Update

Step3.Update

$$
\hat {\mathrm {N}} _ {g, i \cdot} ^ {(t + 1)} = \left(\rho \mathbf {I} + \hat {\Theta} _ {g}\right) ^ {- 1} \left(\rho \hat {\mathbf {M}} _ {g, i \cdot} ^ {(t + 1)} - \hat {\alpha} ^ {(t)} + \hat {\Theta} _ {g} \hat {\mu} _ {g}\right).
$$

$$
\hat {\alpha} ^ {(t + 1)} = \hat {\alpha} ^ {(t)} + \rho \left(\hat {\mathrm {M}} _ {g, i \cdot} ^ {(t + 1)} - \hat {\mathrm {N}} _ {g, i \cdot} ^ {(t + 1)}\right).
$$

Evaluation step. Update

$$
\delta_ {M} = \delta \left(L _ {M} \left(\hat {\mathbf {M}} _ {g, i.} ^ {(t + 1)}, \hat {\mathbf {N}} _ {g, i.} ^ {(t + 1)}\right), L _ {M} \left(\hat {\mathbf {M}} _ {g, i.} ^ {(t)}, \hat {\mathbf {N}} _ {g, i.} ^ {(t)}\right)\right), \delta (a, b) = | a - b | / b, t = t + 1.
$$

# 4.3 | The pAUPRC ratio and early precision ratio

Briefly, given a network estimation by an algorithm, we calculate its area under the partial precision‐recall curve (called pAUPRC) by applying varying thresholds to the edge scores given by the algorithm (see Supporting Information S1: Section S1.2 for details). The pAUPRC ratio is defined as the ratio between the pAUPRC and the expected pAUPRC of the random network prediction of the same density. The early precision is defined as the precision of the top min $\{ \boldsymbol { K } , \boldsymbol { s } \}$ edges in the inferred network, where K is the number of edges in the true network and s is the number of edges in the inferred network. The early precision ratio is defined as the ratio between the early precision of the algorithm and the early precision of the random network prediction at the same density.

# AUTHOR CONTRIBUTIONS

Junjie Tang: Conceptualization; formal analysis; methodology; software; validation; visualization; writing – original draft. Changhu Wang: Formal analysis; methodology; software. Feiyi Xiao: Conceptualization; methodology. Ruibin Xi: Conceptualization; funding acquisition; methodology; project administration; supervision; writing – original draft; writing – review & editing.

# ACKNOWLEDGMENTS

This work was supported by the National Key R&D Program of China (2020YFE0204200, 2020YFE0 204000), the National Natural Science Foundation of

China (12371286 and 11971039), and the Foundation of Shuanghu Laboratory (SH‐2024JK01).

# CONFLICT OF INTEREST STATEMENT

The authors Junjie Tang, Changhu Wang, Feiyi Xiao, and Ruibin Xi declare that they have no conflicts of interest.

# ETHICS STATEMENT

This article does not contain any studies with human or animal subjects performed by any of the authors.

# DATA AVAILABILITY STATEMENT

VMPLN is implemented in R (github.com/XiDsLab/ SCVMPLN). All data used and corresponding source codes are available and can be accessed at zenodo website (records/7069698).

# REFERENCES

[1] Arendt D, Musser JM, Baker CV, Bergman A, Cepko C, Erwin DH, et al. The origin and evolution of cell types. Nat Rev Genet. 2016;17(12):744–57.   
[2] Marbach D, Costello JC, Küffner R, Vega NM, Prill RJ, Camacho DM, et al. Wisdom of crowds for robust gene network inference. Nat Methods. 2012;9(8):796–804.   
[3] Feng L, Zhang X, Liu B. High‐dimensional proportionality test of two covariance matrices and its application to gene expression data. Stat Theory Relat Fields. 2022;6(2):161–74.   
[4] Gohil SH, Iorgulescu JB, Braun DA, Keskin DB, Livak KJ. Applying high‐dimensional single‐cell technologies to the analysis of cancer immunotherapy. Nat Rev Clin Oncol. 2021;18(4):244–56.   
[5] Nam AS, Chaligne R, Landau DA. Integrating genetic and non‐ genetic determinants of cancer evolution by single‐cell multi‐ omics. Nat Rev Genet. 2021;22(1):3–18.

[6] Aibar S, González‐Blas CB, Moerman T, Huynh‐Thu VA, Imrichova H, Hulselmans G, et al. SCENIC: single‐cell regulatory network inference and clustering. Nat Methods. 2017;14(11): 1083–6.   
[7] Specht AT, Li J. LEAP: constructing gene co‐expression networks for single‐cell RNA‐sequencing data using pseudotime ordering. Bioinformatics. 2017;33(5):764–6.   
[8] Chan T, Stumpf M, Babtie A. Gene regulatory network inference from single‐cell data using multivariate information measures. Cell Syst. 2017;5(3):251–67.e3.   
[9] Meinshausen N, Bühlmann P. High‐dimensional graphs and variable selection with the lasso. Ann Stat. 2006;34(3).   
[10] Friedman J, Hastie T, Tibshirani R. Sparse inverse covariance estimation with the graphical lasso. Biostatistics. 2008; 9(3):432–41.   
[11] Zhang Y, Zhou H, Zhou J, Sun W. Regression models for multivariate count data. J Comput Graph Stat. 2017; 26(1):1–13.   
[12] Yang E, Allen G, Liu Z, Ravikumar P. Graphical models via generalized linear models. Adv Neural Inf Process Syst. 2012;25.   
[13] Allen GI, Liu Z. A local Poisson graphical model for inferring networks from sequencing data. IEEE Trans NanoBioscience. 2013;12(3):189–98.   
[14] Wu H, Deng X, Ramakrishnan N. Sparse estimation of multivariate Poisson log‐normal models from count data. Stat Anal Data Min. 2018;11(2):66–77.   
[15] Chiquet J, Robin S, Mariadassou M. Variational inference for sparse network reconstruction from count data. International conference on machine learning. PMLR; 2019.   
[16] Silva A, Rothstein SJ, McNicholas PD, Subedi S. A multivariate Poisson‐log normal mixture model for clustering transcriptome sequencing data. BMC Bioinf. 2019;20(1):1–11.   
[17] Choi Y, Coram M, Peng J, Tang H. A Poisson log‐normal model for constructing gene covariation network using RNA‐seq data. J Comput Biol. 2017;24(7):721–31.   
[18] Ziegenhain C, Vieth B, Parekh S, Reinius B, Guillaumet‐Adkins A, Smets M, et al. Comparative analysis of single‐cell RNA sequencing methods. Mol Cell. 2017;65(4):631–43.e4.   
[19] Jordan MI, Ghahramani Z, Jaakkola TS, Saul LK. An introduction to variational methods for graphical models. Mach Learn. 1999;37(2):183–233.   
[20] Wainwright MJ, Jordan MI. Graphical models, exponential families, and variational inference. Foundations and Trends® in Machine Learning. 2008;1:1–305.   
[21] Hafemeister C, Satija R. Normalization and variance stabilization of single‐cell RNA‐seq data using regularized negative binomial regression. Genome Biol. 2019;20(1):296.   
[22] Lun AT L, Bach K, Marioni JC. Pooling across cells to normalize single‐cell RNA sequencing data with many zero counts. Genome Biol. 2016;17:1–14.   
[23] Biernacki C, Celeux G, Govaert G. Assessing a mixture model for clustering with the integrated completed likelihood. IEEE Trans Pattern Anal Mach Intell. 2000;22(7):719–25.   
[24] Kim S. ppcor: an R package for a fast calculationto semi‐partial correlation coefficients. Commun Stat Appl Methods. 2015;22(6):665–74.   
[25] Huynh‐Thu VA, Irrthum A, Wehenkel L, Geurts P. Inferring regulatory networks from expression data using tree‐based methods. PLoS One. 2010;5(9):e12776.   
[26] Barabási AL, Albert R. Emergence of scaling in random networks. Science. 1999;286(5439):509–12.   
[27] Pratapa A, Jalihal AP, Law JN, Bharadwaj A, Murali T. Benchmarking algorithms for gene regulatory network inference from single‐cell transcriptomic data. Nat Methods. 2020;17(2):147–54.   
[28] Kang HM, Subramaniam M, Targ S, Nguyen M, Maliskova L, McCarthy E, et al. Multiplexed droplet single‐cell RNA‐

sequencing using natural genetic variation. Nat Biotechnol. 2018;36(1):89–94.   
[29] Zheng GX, Terry JM, Belgrader P, Ryvkin P, Bent ZW, Wilson R, et al. Massively parallel digital transcriptional profiling of single cells. Nat Commun. 2017;8(1):14049.   
[30] Stuart T, Butler A, Hoffman P, Hafemeister C, Papalexi E, Mauck WM, et al. Comprehensive integration of single‐cell data. Cell. 2019;177(7):1888–902.e21.   
[31] Dai H, Li L, Zeng T, Chen L. Cell‐specific network constructed by single‐cell RNA sequencing data. Nucleicacids research. 2019;47(11):e62.   
[32] Papili Gao N, Ud‐Dean SM, Gandrillon O, Gunawan R. SIN-CERITIES: inferring gene regulatory networks from time‐ stamped single cell transcriptional expression profiles. Bioinformatics. 2018;34(2):258–66.   
[33] Liao M, Liu Y, Yuan J, Wen Y, Xu G, Zhao J, et al. Single‐cell landscape of bronchoalveolar immune cells in patients with COVID‐19. Nat Med. 2020;26(6):842–4.   
[34] Grant RA, Morales‐Nebreda L, Markov NS, Swaminathan S, Querrey M, Guzman ER, et al. Circuits between infected macrophages and T cells in SARS‐CoV‐2 pneumonia. Nature. 2021;590(7847):635–41.   
[35] Janssens S, Pulendran B, Lambrecht BN. Emerging functions of the unfolded protein response in immunity. Nat Immunol. 2014;15(10):910–9.   
[36] Chan CP, Siu KL, Chin KT, Yuen KY, Zheng B, Jin DY. Modulation of the unfolded protein response by the severe acute respiratory syndrome coronavirus spike protein. J Virol. 2006;80(18):9279–87.   
[37] Echavarría‐Consuegra L, Cook GM, Busnadiego I, Lefèvre C, Keep S, Brown K, et al. Manipulation of the unfolded protein response: a pharmacological strategy against coronavirus infection. PLoS Pathog. 2021;17(6):e1009644.   
[38] Shaban MS, Müller C, Mayr‐Buro C, Weiser H, Meier‐Soelch J, Albert BV, et al. Multi‐level inhibition of coronavirus replication by chemical ER stress. Nat Commun. 2021;12(1):5536.   
[39] Chappell L, Russell AJ, Voet T. Single‐cell (multi) omics technologies. Annu Rev Genom Hum Genet. 2018;19(1):15–41.   
[40] Kiselev VY, Andrews TS, Hemberg M. Challenges in unsupervised clustering of single‐cell RNA‐seq data. Nat Rev Genet. 2019;20(5):273–82.   
[41] Fan W, Bouguila N. Variational learning for Dirichlet process mixtures of Dirichlet distributions and applications. Multimed Tool Appl. 2014;70(3):1685–702.   
[42] Boyd S, Parikh N, Chu E, Peleato B, Eckstein J. Distributed optimization and statistical learning via the alternating direction method of multipliers. Foundations and Trends® in Machine learning. 2011;3:1–122.   
[43] Hartigan JA, Wong MA. Algorithm AS 136: a k‐means clustering algorithm. J R Stat Soc Ser C. 1979;28(1):100–8.

# SUPPORTING INFORMATION

Additional supporting information can be found online in the Supporting Information section at the end of this article.

How to cite this article: Tang J, Wang C, Xiao F, Xi R. Single‐cell gene regulatory network analysis for mixed cell populations. Quantitative Biology. 2024;12(4):375–88. https://doi.org/10.1002/ qub2.64