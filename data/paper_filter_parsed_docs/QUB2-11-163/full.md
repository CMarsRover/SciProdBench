# RESEARCH ARTICLE

# A cell marker-based clustering strategy (cmCluster) for precise cell type identification of scRNA-seq data

Yuwei Huang1,†, Huidan Chang1,†, Xiaoyi Chen2,†, Jiayue Meng1, Mengyao Han1, Tao Huang1,*, Liyun Yuan1,*, Guoqing Zhang1

1 CAS  Key  Laboratory  of  Computational  Biology,  Bio-Med  Big  Data  Center,  Shanghai  Institute  of  Nutrition  and  Health, University of Chinese Academy of Sciences, Chinese Academy of Science, Shanghai 200031, China   
2 Ningbo Institute of Life and Health Industry, University of Chinese Academy of Sciences, Ningbo 315000, China   
* Correspondence: huangtao@sibs.ac.cn; lyyuan@sibs.ac.cn; gqzhang@picb.ac.cn

Received July 19, 2022; Revised October 14, 2022; Accepted November 15, 2022

Background: The precise and efficient analysis of single-cell transcriptome data provides powerful support for studying the diversity of cell functions at the single-cell level. The most important and challenging steps are cell clustering and recognition of cell populations. While the precision of clustering and annotation are considered separately in most current studies, it is worth attempting to develop an extensive and flexible strategy to balance clustering accuracy and biological explanation comprehensively.

Methods: The cell marker-based clustering strategy (cmCluster), which is a modified Louvain clustering method, aims to search the optimal clusters through genetic algorithm (GA) and grid search based on the cell type annotation results.

Results: By applying cmCluster on a set of single-cell transcriptome data, the results showed that it was beneficial for the recognition of cell populations and explanation of biological function even on the occasion of incomplete cell type information or multiple data resources. In addition, cmCluster also produced clear boundaries and appropriate subtypes with potential marker genes. The relevant code is available in GitHub website (huangyuwei301/cmCluster).

Conclusions: We speculate that cmCluster provides researchers effective screening strategies to improve the accuracy of subsequent biological analysis, reduce artificial bias, and facilitate the comparison and analysis of multiple studies.

Keywords: single-cell RNA-seq; clustering; cell markers; novel cell types

Author summary: The  importance  and  challenge  of  clustering  method  for  scRNA-seq  data  is  that  recent  methods introduce difficulty and bias in the identification of cell types and cell function explanation. We proposed a cell markerbased clustering strategy (cmCluster) to determine accurate clusters by introducing a knowledge benchmark during the fine  adjustment  of  clustering.  cmCluster  helped  to  obtain  finer  cell  populations  for  single-cell  transcriptome  data  with both known and unknown cell type labels. And these populations will be suitable to identify cell types or acquire features especially for massive scRNA-seq data with complex or potential novel cell types.

# INTRODUCTION

Single-cell  RNA  sequencing  (scRNA-Seq)  technology not  only  investigates  the  breathtaking  functional

diversity at the single-cell level [1–5] but also provides rich  and  multi-dimension  cell  data  to  explore  the  new types  of  cells  and  their  biological  function  in  certain sample [6–11]. Therefore, as one of the most important

steps in the analysis of scRNA-seq data, clustering is the basis for recognition of cell populations and explanation of biological processes [12–16].

Current  studies  provide  massive  clustering  methods that  produce  initial  clusters  for  further  cell  type identification.  One  of  the  most  widely  used  clustering algorithms  is  the  community-detection-based  Louvain algorithm,  along  with  shared-nearest-neighbor  graphs, including  Distributed  Stochastic  Neighbor  Embedding (t-SNE) [17] and Uniform Manifold Approximation and Projection  (UMAP)  [18–20]  to  provide  data-driven, consistent  and  unbiased  clusters  [12,14]  by  Seurat  [21] or  Scanpy  [22].  Besides,  SC3  (single-cell  consensus clustering)  [23]  and  Wagner  tried  to  find  clustering consensus  from  different  clustering  runs  [24],  which indicate  that  more  precise  clusters  can  be  obtained through  tuning  parameters  [25].  Even  though  multiple methods  provide  clusters  with  similar  mathematical features,  it  is  still  difficult  to  match  the  clusters  to  the biological populations [12,26]. Not just those cells from different conditions are mislabeled as the same cell type, the  rare  cell  types  are  also  hard  to  recognize.  Thus, scReclassify  [27]  proposes  a  semi-supervised  learning framework  to  effectively  correct  the  mislabeled  cells from  the  perspective  of  annotation.  And  RaceID identifies rare cell type through searching outliers while SIMLR  searches  rare  cell  type  by  custom  distance measurement  [28,29].  Furthermore,  Jackson  uses

experiment cell markers for fine adjustment to obtain a more-granular  distinction  of  cell  types  [30].  These results  indicated  that  biological  information  is  helpful for recognition of cell populations during clustering and annotation [31]. However, there is not an extensive and flexible  strategy  to  balance  clustering  accuracy  and biological explanation during these steps.

We  therefore  propose  cell  marker-based  strategy which integrated cell type annotation results during the iterative  clustering  to  search  the  optimal  clustering results  by  shifting  the  component  and  label  of  high variable cells in genetic algorithm (GA) within the range of grid search as describe in Fig. 1. The accuracy of cell type  label  is  used  as  the  benchmark  of  GA  iteration. This strategy is suitable for finding more precise clusters and  more  reliable  sub-clusters  in  both  individual  study and  multiple  parallel  studies  for  massive  scRNA-seq datasets.

# RESULTS

# Parameter contribution of clustering and cell type prediction

Different  combination  of  parameters  led  to  diverse clustering  results.  Here, $f I$ -score  described  the consistency  of  uFcells  between  cell  type  prediction  in individual  and  group  expression  level.  During  the

![](images/c02dd6da0bc78ad0f9d4031e2df30d46722e3e55e41f075f27ce78e68151b08b.jpg)  
Figure 1. The pipeline for cmCluster. Overall  workflow  for  cmCluster  including  (i)  initial  clustering  with  grid  search; (ii)  clustering  consensus  and  Fcells/uFcells  detection  (Fcells  were  represented  by  blue  solid  points  and  uFcells  were  hollow ones);  (iii)  evaluate  clustering  results  with  agreement  score  for  two  groups  of  predicted  cell  types  of  uFcells;  (iv)  tuning consensus group labels and iteration. A little dot represents a single cell, while grey represents no predicted cell types and other colors (purple, green, yellow) represent different cell types. Each cycle represents a given cluster. Here, g, c and t  represent gene, cell and cell type, respectively.

iteration  of  cmCluster  with  different  set  of  parameters, $f I$ -score varied in different clustering results as shown in Fig. 2.

Principal  component  (PC)  was  more  important  in clustering  than  K-nearest neighbors $( K )$ and  Resolution $( R )$ because  the $f I$ -score  of  the  same  PC  were  similar even though $K$ and $R$ showed great difference (Fig. 2D) and  only  the  median  value  of  the $f I$ -score  for  different PC  varied $( \Delta { > } 0 . 0 6 )$ .  In  addition,  the  value  of  PC  with highest  median $f I$ -score  was  exactly  the  information saturation  point  in  elbow  plot  in  Fig. 2E,  which indicated that an appropriate PC benefited clustering.

Furthermore,  cmCluster  was  convenient  to  compare the $f I$ -score  during  iteration  as  shown  in  Fig. 2D.  Here we  took  the  top  five  parameter  combinations  to  select the  most  suitable  combination  of  parameters.  The parameter combination with highest $f I$ -score or average $f I$ -score  was  selected  (Supplementary  Table  S5).  The decline of the $f I$ -score in some iteration was mainly due to the inconsistency of cell populations.

# Improvement on clustering results

The  boundary  and  outlier  of  clusters  selected  by cmCluster  were  calculated  to  evaluate  the  precision  of clustering and the effectiveness of biological annotation as  shown  in  Materials  and  methods.  For  CALLR  and SC3,  clustering  results  were  deficiency  as  a  large amount of cells increased the memory and time sharply.

The clustering results of cmCluster were more precise than  other  methods  in  all  datasets  with  clearer boundaries  and  less  outliers  as  shown  in  Fig. 3A  and Supplementary Fig. S1. The median ratio of outliers for cmCluster was lowest in all datasets among all method (0.05) while SC3 provided massive clusters with highest median  ratio  of  outliers  (0.25)  as  shown  in Supplementary Fig. S1. And the mean purity of clusters for cmCluster was highest among all methods except in datasets GSM2967053 as shown in Supplementary Fig. S2.  In  GSM2967053,  cmCluster  provided  mean  purity that only 0.03 less than SC3 while the number of cells in each  cluster  was  twice  than  that  of  SC3.  Furthermore, the  clusters  that  differed  in  a  comparison  of  cmCluster and other methods were checked carefully.

For  datasets  with  known  cell  types  like  10X  PBMC datasets, Cluster 13 was not precise enough in Louvain, while the cells from the same cluster were split into two blocks  in  cmCluster  as  shown  in  Fig. 3C,  respectively. In addition, the cluster which divided into two blocks in all  of  the  other  methods  in  Fig. 3C  was  merged  into cluster  1  after  optimizing  by  cmCluster.  Similarly, cluster  10  of  datasets  GSM2967053  in  cmCluster  was split in other methods when these cells should merge as endothelial  cells.  Besides,  cluster  14  of  cmCluster  was

confused  with  monocyte  in  other  methods.  Moreover, for  datasets  with  unknown  cell  types  such  as  datasets GSE136103 and SRP135960, similar conclusion can be drawn.  In  conclusion,  not  only  the  precision  of  cluster was increased by cmCluster, but also the compactness of cluster was increased.

# Benefit on cell type identification with standard labels

The  biological  performance  of  optimized  clusters  by cmCluster  were  checked  in  datasets  (10X  PBMC, SRP135960,  GSM2967053  and  GSM2967057).  The ARI  (adjust  rand  index  as  shown  in  Materials  and methods)  for  each  clustering  method  was  calculated between  the  predicted  and  standard  labels  as  shown  in Fig. 3.  The  ARI  of  cmCluster  was  higher  than  other methods  in  both  datasets  and  no  less  than  0.6.  At datasets SRP135960, the ARI of cmCluster was close to that  of  Louvain  method  as  their  parameters  were  very closed (PC, $K ,$ and $R$ were 9, 31, and 0.7 in cmCluster, 8,30  and  0.8  in  Louvain  method,  respectively)  and  all PC values were around the information saturation point as  shown  in  elbow  plot  of  Fig. 2E.  For  datasets GSM2967053  and  GSM2967057,  SC3  reached  high ARI  by  dividing  more  clusters  than  cmCluster  with lower NMI (normalized mutual information as shown in Materials  and  methods)  as  shown  in  Fig. 3O–P.  And ARI of GSM2967057 between all methods were almost equivalent  as  the  cell  populations  were  significantly different  between  each  other  which  made  clusters similar between different methods. These indicated that cell  type  prediction  was  closer  to  true  biological performance after optimization by cmCluster.

Next,  the  precision  of  predicted  cell  types  was checked  carefully.  For  datasets  with  known  cell  types, only  cmCluster  and  grid  search  found  all  of  ten  cell types  while other  methods  failed  to  identify  different T cells in 10X PBMC datasets as shown in Fig. 3A. And cmCluster detected one more $\mathrm { C D } 3 4 ^ { + }$ cell type than grid search.  For  datasets  GSM2967053  in  Fig. 3I–K,  SC3 sacrificed  specificity  to  increase  accuracy  by  giving more  sub  clusters  and  predicted  more  three  cell  types than cmCluster. However, the epithelial cells and B cells of  SC3  were  mislabeled  while  cmCluster  not. Furthermore,  only  T  cells  and  natural  killer  cells  in cmCluster showed a clear gap. These indicated that the clusters optimized by cmCluster were more sensitive to cell  type  prediction.  For  datasets  with  unknown  cell types  such  as  GSE136103,  only  cmCluster  with  grid search  successfully  annotated  cholangiocyte  cells  (Fig. 3D–E).  And  in  datasets  SRP135960  in  Fig. 3F–H,  all methods  found  seven  cell  types  and  75  percent astrocytes  were  annotated  to  neurons.  This  could  be

![](images/0d5312e21fed807a73fc522a8ac9f97209709dcb3a144aaedcdbda4cb74c4b20.jpg)  
F i g u re 2 . D i stri b uti o n of pa ra m ete rs fo r cm C l u ste r ite rati o n . (A)  Boxp l ot  of $^ { f \bar { 1 } }$ -score  g rou ped  by PC .  (B )  Boxplot of  f1 -score  g rou ped  by  K.  (C)  Boxplot of  f1 -score g rou ped by R. ( D ) H eatma p of f1 -score for a l l pa ra mete r com b i nations d u ri ng ite ration of cm Cl uste r. ( E ) E l bow plot of d atasets .

![](images/9f98decb193af492416a7b500968820b81c0c841f6274fe795a8cb56556b5beb.jpg)  
F ig u re 3. Com parison of cl uster and cel l types among cmC l uster and other methods, and the ARI/N M I for pred icted cel l types i n al l datasets . t-S N E plot of the 1 0X  P B M C  d ataset with  pred i cted  l a bels  (A) ,  tru e  l a bels  ( B ) ,  a nd  cl uste ri ng  l a bels  (C) ,  respectively.  t-S N E  plot of the  G S E 1 36 1 03  d ataset with  pred i cted  l a bels  ( D )  a nd cl uste ri ng l a bels ( E ) .  t-S N E plot of the S RP 1 35960 d ataset with pred i cted l a bels ( F ) ,  tru e l a bels (G ) ,  a nd cl uste ri ng l a bels ( H ) ,  respectively.  t-S N E plot of the G S M2967053 d ataset with  pred i cted  l a bels ( I ) ,  tru e l a bels (J ) ,  a nd  cl uste r l a bels ( K) ,  res pectively.  t-S N E  plot of the G S M 2967057  d ataset with  pred i cted  l a bels ( L) ,  tru e l a bels ( M ) ,  a nd cl uste ri ng l a bels ( N ) , respectively.

related to the insufficient of astrocytes cell markers. And we  suggested  users  do  not  to  conduct  cell  type prediction with cell types and their subtypes together.

In  general,  the  clusters  obtained  by  cmCluster performed  better  annotation  results.  Meanwhile,  the integration  of  clustering  and  biological  annotation showed the finest clusters compared with the application of any single factor.

# Effectiveness of cell subtype recognition

Because  the  clusters  were  more  than  cell  types  in studies,  the  subgroups  were  checked  by  detecting differential  expressed  genes  (DEGs)  to  search  for  the most suitable biological characteristics.

For known cell types, there were three main parts (B cells, CD34 cells and Monocyte/Macrophage) that were different  after  using  cmCluster  in  10X  PBMC  datasets, as shown in Fig. 3A–C. The DEGs between subtypes of B cells for cmCluster, grid search and Louvain shown a high  degree  of  consistency  while  SC3  provided  totally different  DEGs  that  were  not  related  to  B  cells  in Fig. 4A. Besides, the four of five genes only detected by cmCluster  such  as  VPREB3, CD1C, GAPDH  and  IGJ were report as gene markers of B cells and the rest one was related to immune function in database CellMarker. The  DEGs  between  subtypes  of  CD34  cells  for cmCluster,  grid  search  and  Louvain  shared  a  common set of DEGs and cmCluster detected four distinct genes as  shown  in  Fig. 4B.  Similarly,  only  the  DEGs  of Monocyte/Macrophage  provided  by  cmCluster  shared most common genes with other methods in Fig. 4C.

For unknown cell types, the DEGs between subtypes of endothelial cells with novel cell type were compared between  the  group  of  cmCluster  and  other  methods  to evaluate  the  effectiveness  of  novel  subtype identification.  Both ACKR1  and  VWA1  gene  were  only defined  as  DEGs  after  cmCluster,  which  indicated  that novel $C D 3 4 ^ { + } P L V A P ^ { + } A C K R I ^ { + }$ and $C D 3 4 ^ { + } P L V A P ^ { + }$ $V W A I ^ { + }$ endothelial  cells  were  detected  by  cmCluster

while  none  of  the  novel  subtypes  appeared  in  other methods  (Fig. 4D).  In  particular,  the  key  gene  ACKR1 showed  significantly  different  expression  in  cmCluster with a log-fold change of 1.82.

In  conclusion,  these  results  indicated  that  cmCluster provided  more  precise  clusters  close  to  biological  cell types.  Furthermore,  the  precise  division  of  existing  cell types would be helpful for detecting novel cell types as the biological function between clusters varies.

# DISCUSSION

Most  existing  clustering  methods  only  cluster  cells based  on  the  mathematical  characteristics  of  single-cell transcriptomes  and  introduce  difficulty  in  the explanation of biological meaning. Therefore, this paper proposed  cmCluster  for  large  single-cell  transcriptome datasets to determine accurate clusters by introducing a knowledge  benchmark  during  the  fine  adjustment  of clustering.

The  usage  of  a  knowledge  benchmark  during clustering  could  improve  the  importance  of  biological features  and  retain  the  overall  similarity  of  the expression  matrix.  The  flexibility  of  method  and  the fineness  of  clustering  make  it  convenient  to  adjust multiple  parameters  at  once.  The  cmCluster  results  for the  tested  datasets  showed  that  the  proper  parameter combination  was  located  near  the  default  value.  We therefore suggest a slide window with a default value as the  center  and  a  window  size  of  seven  for  the determination of the parameter range. Accurate clusters with  biological  interpretability  increase  the  consistency of cell distribution in the same cell types and reduce the disturbance of noise cells to help reveal cell function.

A  benchmark  for  knowledge  of  comprehensive  cell markers  may  have  a  great  impact  on  downstream analysis since cell type identification requires biological knowledge  to  identify  clusters  of  certain  cell  types, especially  for  novel  cells.  cmCluster  performs

![](images/ec0be26b02691dc02037077363c9f62889e912b9bbf530cc7551d92dcee85676.jpg)  
A

![](images/975a07ddcc27e134313eb0e8dc607283f05f9c1cd01db4e8c3d4c332f0715060.jpg)  
B

![](images/98833a05d62e31393a27819b96a961db9aeb946363e5e8212cf2f4985cce4225.jpg)  
C

![](images/18ad5862a3efd9fae586e00670cfa152849da069441a5860e1932d2d267596dd.jpg)  
D   
Figure 4. Subtype detection in 10X PBMC datasets. (A) Overlap of DEGs between subtypes of B cells in cmCluster, grid search, Louvain and SC3 groups, respectively. (B) Overlap of DEGs between subtypes of CD34 cells in cmCluster, grid search, Louvain and SC3 groups, respectively. (C) Overlap and expression level of DEGs between subtypes of Monocyte/Macrophage in cmCluster, grid search, Louvain and SC3 groups, respectively.

annotation  twice  for  each  single  cell  using  the  same marker  genes  to  overcome  such  limitations  and  then compares the cell label and its group label. The common standard  of  cell  type  identification  reduces  the  bias  of gene  markers  by  dividing  similar  cells  into  the  same group, which is more robust for clustering.

Massive  cells  increase  the  consumption  of  both computational memory and the time needed for analysis sharply.  cmCluster  annotated  only  about $10 \%$ of  the cells and took about 1 day for every dataset for the two test datasets including 40,000–70,000 cells. The balance between data size and resources should be considered.

Overall,  cmCluster  is  a  standard  strategy  that  is  easy to operate, and it can be refined to make up for artificial deviations.  It  is  highly  extensible  for  users  to  choose accurate  clusters  and  identify  cell  types  in  massive scRNA-seq  data,  and  it  is  especially  suitable  for complex cell types or potential novel cell types.

# MATERIALS AND METHODS

# General concept of cmCluster

The  cmCluster  strategy,  which  is  a  modified  Louvain clustering  method,  searched  the  optimal  clusters through  genetic  algorithm  (GA)  and  grid  search  based on  the  cell  type  annotation  results.  After  matrix preprocessing (Supplementary File S1), the strategy was summarized  by  the  following  four  steps  as  shown  in Fig. 1:  (i)  generate  a  set  of  initial  clustering  results through  grid  search  under  all  combination  of  input

parameter  values;  (ii)  each  cell  was  then  given  a consensus  label  based  on  the  clustering  results  with minimum  groups,  and  divided  into  Fcells  (cells  with fixed  label  in  different  clustering  results)  and  uFcells (cells  with  unfixed  label  in  different  clustering  results); (iii)  predict  cell  types  of  uFcells  by  individual  cell expression level or average group expression level, and evaluate  the  accuracy  of  each  clustering  result  through calculating  the  agreement  score  of  above  predicted labels; (iv) tuning consensus group labels after removing the  clustering  results  with  lowest  agreement  score,  and repeat step (ii) to (iv) until all clustering results with the agreement score over 0.95 or only one clustering result was left.

# Clustering consensus and Fcells/uFcells selection

We selected Louvain to test our strategy as this method was  widely  used  in  clustering  of  single  cells.  Louvain provided  three  main  parameters  to  produce  clusters including  Principal  Component  (PC),  K-nearest neighbors $( K )$ and  Resolution $( R )$ [21],  and  suggested users to try proper clusters by giving default values (PC near the knee point $( k p )$ of elbow plot, $K$ and $R$ were 30 and  0.8  in  formula 1,  respectively).  Here,  we produced initial  clustering  results  (ICR)  by  grid  search  with  a combination  of  these  three  parameters.  Each  parameter contained a slide window of the same width (W) with a center  of  default  values.  The  initial  clustering  results (ICR)  is  represented  by $\mathrm { I C R } = \{ c | c = C _ { P C } ^ { 1 } C _ { K } ^ { 1 } C _ { R } ^ { 1 } \}$ ,  and card $( \mathrm { I C R } ) = \mathbf { W } ^ { 3 }$ .

$$
\begin{array}{l} P C = \left\{k p - \frac {W - 1}{2}, \dots , k p - 1, k p, k p + 1, \dots , k p + \frac {W - 1}{2} \right\} \\ K = \left\{3 0 - \frac {W - 1}{2}, \dots , 2 9, 3 0, 3 1, \dots , 3 0 + \frac {W - 1}{2} \right\} \tag {1} \\ R = \left\{0. 8 - 0. 1 \times \frac {W - 1}{2}, \dots , 0. 7, 0. 8, 0. 9, \dots , 0. 8 + 0. 1 \times \frac {W - 1}{2} \right\} \\ \end{array}
$$

All  of  the  ICR  was  scanned  to  determine  the benchmark  with  the  minimum  groups,  and  each  ICR was  then  relabeled  according  to  the  benchmark  by  the similarity  of  cell  fraction,  under  the  hypothesis  that consensus  group  always  shared  same  single  cells.  The expression  level  of  some  single  cells  may  vary  even though  they  belong  to  the  same  cell  type  due  to  the limitations  of  technique  and  instability  of  the  cell  state [27].  These  cells  that  caused  bias  for  clustering  were defined as uFcells (unfixed-label cells or noise cells). In contrast,  cells  that  always  showed  in  the  same  group were defined as Fcells.

# Gene marker selection and cell type prediction

In order to introduce biological characteristics into GA, gene marker was used to describe the feature of uFcells. The gene marker was defined as the high expressed gene specific in a cell type. The gene marker list was acquired from  previous  article,  experiment  or  related  database such  as  CellMarker  [32].  As  for  the  lack  of  gene markers  for  novel  cell  type,  a  set  of  experimental  gene markers  for  the  rest  known  cell  types  were  strongly recommended.  When  the  classification  of  known  cell types  was  precise  enough,  a  group  of  cells  that  was

different from all of the know cell types was a potential reliable novel cell type.

Then the cell type of a uFcell will be predicted twice including average group expression level and individual cell  expression  level  to  overcome  the  uncertainty  of prediction method itself. An expression matrix $\mathrm { ( E X P } _ { m \times n }$ with  m  genes  and  n  cells)  in  step  (ii)  will  be  split  into uFcell  (noise  cell)  matrix $\mathrm { ( N O I S E } _ { m \times n ^ { \prime } }$ with m genes and $n ^ { \prime }$ cells)  and  Fcell  matrix $( \mathrm { A G R E E } _ { m \times ( n - n ^ { \prime } ) }$ with $m$ genes and $\left( n - n ^ { \prime } \right)$ cells) first. And the consensus group labels of  each  cell  were  defined  as  cell  meta  information  set (MI) that each element contains all of the cells with the same group label.

$$
\left\{ \begin{array}{l} \mathrm {E X P} _ {m \times n} = \left(\exp_ {i j}\right) _ {m \times n} \\ \text {N O I S E} _ {m \times n ^ {\prime}} = \left(n \exp_ {i j}\right) _ {m \times n ^ {\prime}} \\ \mathrm {A G R E E} _ {m \times (n - n ^ {\prime})} = \left(a \exp_ {i j}\right) _ {m \times (n - n ^ {\prime})} \end{array} \right. \tag {2}
$$

The cell type prediction of a uFcell in average group expression level were acquired by the predicted label of similar Fcells that share the consensus group label. Cell type  prediction  of  Fcell  matrix  were  conducted  as described  in  Fig. 5.  During  this  prediction,  sub expression  matrix  of  marker  genes  for  Fcells $\left( S \operatorname { E X P } _ { m ^ { \prime } \times ( n - n ^ { \prime } ) } = \left( s \mathbf { e x p } _ { i j } \right) _ { m ^ { \prime } \times ( n - n ^ { \prime } ) } \right)$ were  weighted  byghted  expression  matrix $( d r )$ ( $\mathrm { \Sigma } _ { W \mathrm { E X P } _ { m ^ { \prime } \times ( n - n ^ { \prime } ) } } = \left( s \mathrm { e x p } _ { i j } \times d r _ { i j } \right) _ { m ^ { \prime } \times ( n - n ^ { \prime } ) } = \left( w \mathrm { e x p } _ { i j } \right) _ { m ^ { \prime } \times ( n - n ^ { \prime } ) } \ \mathrm { ~ } )$ first.  Here,  dr  was  defined  as  the  ratio  of  marker  genes whose count was more than zero. Then a matrix of celltype-predicted  score  (CPS)  was  calculated  by  the average of weighted expression matrix according to the consensus  group  labels  of  cells  and  the  cell  types  of marker  genes  to  define  the  probability  of  given  cell types  for  all  consensus  groups.  The  predicted  cell  type for  Fcells  were  determined  by  the  maximum  of  CPS,

![](images/b55d3a76f0f8f0b66efde4278ceabecb325a45052583aa65bdf32debfc9b82f4.jpg)

![](images/568a934b9c5e01b936ae9708233c91f8edfb8dd3affa20d4a2674d8678a501df.jpg)  
Figure 5. Workflow for cell type prediction of noise cells in similar group level and single cell level. (A)  Cell  type prediction of noise cells in group level would be done by evaluating the weighted expression level of marker genes of each Fcell that shares the same consensus group label of uFcells as described in matrix PSG where the light of color represents the range of expression. The expression of each gene would be weighted according to the whole expression level of all marker genes in a cell and scored by CPS to be integrated by cell types and consensus groups. The light of color in CPS represents the range of prediction score. Finally, each cluster would be tagged as the cell type with highest expression level. (B) Cell type prediction of uFcells in individual level would be done according to expression level of marker genes.

and uFcells that shared the same consensus group label with  these  Fcells  will  obtain  the  same  predicted  cell type.

As  for  cell  type  prediction  of  uFcells  in  individual expression  level,  the  posteriori  probability  of  cell  types with  the  expression  level  of  marker  genes  was  used. cmCluster identified the cell types using cellassign [33] to annotate uFcells for markers provided by the original data source or CellMarker database [32] (Supplementary Table S1).

# Evaluation of cell type prediction and tuning consensus group labels

In  order  to  select  the  clustering  results  with  better biological  characteristics,  the  consistency  between  cell type  prediction  in  average  group  expression  level  and individual  cell  expression  level  was  taken  as  the standard during the iteration of parameter selection. The agreement  score  was  defined  by $f I$ -score  [34]  to describe this consistency.

$$
f 1 \_ s c o r e = \frac {2 * p r e c i s i o n * r e c a l l}{p r e c i s i o n + r e c a l l}
$$

$$
p r e c i s i o n = \frac {T P}{T P + F P} \tag {3}
$$

$$
\text {r e c a l l} = \frac {T P}{T P + F N}
$$

Cell type prediction in average group expression level was  taken  as  the  true  label  because  Fcells  showed similar  expression  pattern.  TP,  FP,  TN  and  FN represented  the  true  positive  rate,  false  positive,  true negative  and  false  negative  respectively.  Only  the clustering result with the lowest $f I$ -score were deleted in one iteration.

# Evaluation of clustering performance

We evaluated the cluster by classification accuracy and biological  interpretability  (purity,  confusion  matrix  and the list of DEGs). The accuracy of classification will be quantified  in  two  ways  including  the  consistence between  standard  and  predicted  labels  of  cell  types (adjust  rand  index  (ARI))  and  the  concentration  of clustering results (normalised mutual information (NMI) and the ratio of outliers beyond boundary) [35]. ARI and NMI can be calculated as below. Where $n _ { i j }$ represented the  number  overlap  cells  between  standard  label $i$ and predicted  label $j _ { : }$ , $\begin{array} { r } { a _ { i } = \sum _ { i } n _ { i j } , } \end{array}$ $\begin{array} { r } { b _ { j } = \sum _ { j } n _ { i j } } \end{array}$ P (i)  .    and $\mathrm { P } ^ { \prime } \left( j \right)$ represented the probability distribution function of $i$ and $j$ respectively,  and $\mathrm { P } ( i , j )$ represented  joint  probability distribution function of $i$ and $j$ .

$$
\operatorname {A R I} = \frac {\sum_ {i j} \binom {n _ {i j}} {2} - \left[ \sum_ {i} \binom {a _ {i}} {2} \sum_ {j} \binom {b _ {j}} {2} \right] / \binom {n} {2}}{\frac {1}{2} \left[ \sum_ {i} \binom {a _ {i}} {2} + \sum_ {j} \binom {b _ {j}} {2} \right] - \left[ \sum_ {i} \binom {a _ {i}} {2} \sum_ {j} \binom {b _ {j}} {2} \right] / \binom {n} {2}} \tag {4}
$$

$$
\mathrm {N M I} = \frac {2 \sum_ {i} \sum_ {j} \mathrm {P} (i , j) \log \left(\frac {\mathrm {P} (i , j)}{\mathrm {P} (i) \mathrm {P} ^ {\prime} (j)}\right)}{- \sum_ {i} \mathrm {P} (i) \log (\mathrm {P} (i)) - \sum_ {j} \mathrm {P} ^ {\prime} (j) \log (\mathrm {P} ^ {\prime} (j))}
$$

Next,  the  boundary  of  the  cluster  was  defined  as  the congregation  of  cells  whose  neighbors  came  from  the other cluster. The outliers were the cells far away from the  boundary  when $90 \%$ of  neighbor  cells  were  from different  cluster.  The  ratio  of  outliers  in  the  boundary cells  showed  if  the  cluster  was  suitable  enough  to exclude  potential  misclassified  cells.  Therefore,  the lower the ratio of outliers, the more accurate the clusters were.

Cluster purity was defined as the ratio of the true cell type  within  cluster  to  describe  the  consistency  of  cell population.  And  the  average  purity  for  all  clusters  was calculated  as  formula  5,  where $n _ { i j }$ represented  the number  of  cells  for  true  cell  type $j$ in  cluster $i _ { : }$ ,  and $N _ { \mathrm { i } }$ represented  the  number  of  all  cells  in  cluster $i$ when $N$ cells were divided into $m$ clusters from $k$ true cell types in total.

$$
a v e r a g e \_ p u r i t y = \sum_ {i = 1, j = 1} ^ {i = m, j = k} \frac {\max \left(n _ {i j}\right)}{N _ {i}} \tag {5}
$$

Finally, the confusion matrix [36] was used to check if the  clustering  results  were  accurate  enough  to  gather same cell types together.

# Benchmarking

In order to evaluate the applicability and effectiveness of our  strategy,  public  data  were  carefully  selected  as  our standard based on the following criterias. (i) scRNA-seq data with both known and unknown cell types were used to  test  the  distribution  of  biological  knowledge  for intense  adjustment  of  clustering  and  function description.  (ii)  Datasets  with  novel  cell  types  were selected  due  to  the  challenge  of  clustering  with incomplete or uncertain cell markers. (iii) Datasets from multiple  parallel  and  individual  studies  were  tested  to evaluate  the  influence  of  batch  effect.  Here,  other batches  influence  such  as  species  or  sequencing techniques  were  also  considered.  All  the  datasets  were listed in Table 1. The cell markers of these datasets were collected from the study of the original data [37–40] or from public libraries such as CellMarker database [36].

Since  the  strategy  of  grid  search  and  Louvain  were

Table 1 Datasets   

<table><tr><td>Datasets</td><td>Species</td><td>Tissue</td><td>Description</td><td>Technology</td><td>Cell types</td><td>Standard labels</td><td>Batch</td><td>Size (genes*cells)</td><td>Reference</td></tr><tr><td>10X PBMC</td><td>Human</td><td>PBMC</td><td>Health</td><td>10X</td><td>Known</td><td>Yes</td><td>Multi</td><td>18,161 *74,287</td><td>[37]</td></tr><tr><td>GSE136103</td><td>Human</td><td>Liver</td><td>Liver cirrhosis</td><td>10X</td><td>Unknown</td><td>No</td><td>Single</td><td>23,331 *27,787</td><td>[38]</td></tr><tr><td>SRP135960</td><td>Mouse</td><td>Brain</td><td>CD-1 or Wnt1-Cre: R26RTomato mice</td><td>10X</td><td>Unknown</td><td>Yes</td><td>Multi</td><td>22,059 *156,864</td><td>[39]</td></tr><tr><td>GSM2967053</td><td>Mouse</td><td>Lung</td><td>C57BL/6JN mice</td><td>Smart-seq2</td><td>Known</td><td>Yes</td><td>Single</td><td>17,396 *1,825</td><td>[40]</td></tr><tr><td>GSM2967057</td><td>Mouse</td><td>Pancreas</td><td>C57BL/6JN mice</td><td>Smart-seq2</td><td>Known</td><td>Yes</td><td>Single</td><td>23434*1960</td><td>[40]</td></tr></table>

partly  introduced  in  the  generation  of  our  initial  input, our  cmCluster  results  were  firstly  compared  with  the optimized  clustering  results  from  these  two  methods. Besides,  a  famous  consensus  clustering  method  with mathematical  approach  SC3  will  also  be  taken  into consideration.  All  of  the  clustering  and  annotation methods  involved  in  this  article  could  be  found  in Supplementary Table S6 [35,41–43].

# SUPPLEMENTARY MATERIALS

The  supplementary  materials  can  be  found  online  with  this  article  at https://doi.org/10.15302/J-QB-022-0311

# ACKNOWLEDGMENTS

This  work  was  supported  by  National  Major  Scientific  Instrument  and Equipment  Development  Project  of  NSFC  (81827901),  the  Strategic Priority  Research  Program  of  the  Chinese  Academy  of  Sciences (XDB38030100 and XDB38050200), II Phase External Project of Ningbo Institute of Life and Health Industry, University of Chinese Academy of Sciences  (2020YJY0217)  and  Shanghai  Municipal  Science  and Technology Major Project (2017SHZDZX01).

# COMPLIANCE WITH ETHICS GUIDELINES

The  authors  Yuwei  Huang,  Huidan  Chang,  Xiaoyi  Chen,  Jiayue  Meng, Mengyao Han, Tao Huang, Liyun Yuan and Guoqing Zhang declare that they have no conflicts of interest.

This article does not contain any studies with human or animal subjects performed  by  any  of  the  authors.  All  procedures  performed  in  studies were  in  accordance  with  the  ethical  standards  of  the  institutional  and/or national  research  committee  and  with  the  1964  Helsinki  declaration  and its later amendments or comparable ethical standards.

# OPEN ACCESS

This  article  is  licensed  by  the  CC  By  under  a  Creative  Commons Attribution  4.0  International  License,  which  permits  use,  sharing, adaptation,  distribution  and  reproduction  in  any  medium  or  format,  as long  as  you  give  appropriate  credit  to  the  original  author(s)  and  the source,  provide  a  link  to  the  Creative  Commons  licence,  and  indicate  if changes were made. The images or other third party material in this article are  included  in  the  article’s  Creative  Commons  licence,  unless  indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by  statutory  regulation  or  exceeds  the  permitted  use,  you  will  need  to

obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creativecommons.org/licenses/by/4.0/.

# REFERENCES

Gulati,  G.  S.,  Sikandar,  S.  S.,  Wesche,  D.  J.,  Manjunath,  A.,1. Bharadwaj,  A.,  Berger,  M.  J.,  Ilagan,  F.,  Kuo,  A.  H.,  Hsieh,  R. W., Cai, S., et al. (2020) Single-cell transcriptional diversity is a hallmark of developmental potential. Science, 367, 405−411   
Tang,  F.,  Barbacioru,  C.,  Wang,  Y.,  Nordman,  E.,  Lee,  C.,  Xu,2. N., Wang, X., Bodeau, J., Tuch, B. B., Siddiqui, A., et al. (2009) mRNA-Seq  whole-transcriptome  analysis  of  a  single  cell.  Nat. Methods, 6, 377−382   
Luecken, M. D. and Theis, F. J. (2019) Current best practices in3. single-cell  RNA-seq  analysis:  a  tutorial.  Mol.  Syst.  Biol.,  15, e8746   
Svensson,  V.,  Natarajan,  K.  N.,  Ly,  L.  H.,  Miragaia,  R.  J.,4. Labalette, C., Macaulay, I. C., Cvejic, A. and Teichmann, S. A. (2017)  Power  analysis  of  single-cell  RNA-sequencing experiments. Nat. Methods, 14, 381−387   
Natarajan, K. N., Miao, Z., Jiang, M., Huang, X., Zhou, H., Xie,5. J., Wang, C., Qin, S., Zhao, Z., Wu, L., et al. (2019) Comparative analysis  of  sequencing  technologies  for  single-cell transcriptomics. Genome Biol., 20, 70   
Chen,  R.,  Wu,  X.,  Jiang,  L.  and  Zhang,  Y.  (2017)  Single-cell6. RNA-seq  reveals  hypothalamic  cell  diversity.  Cell  Rep.,  18, 3227−3241   
Dulken, B. W., Buckley, M. T., Navarro Negredo, P., Saligrama,7. N.,  Cayrol,  R.,  Leeman,  D.  S.,  George,  B.  M.,  Boutet,  S.  C., Hebestreit, K., Pluvinage, J. V., et al. (2019) Single-cell analysis reveals  T  cell  infiltration  in  old  neurogenic  niches.  Nature,  571, 205−210   
Stevens  W.  W.,  Staudacher  A.  G.,  Hulse  K.  E.,  Carter  R.  G.,8. Winter D. R., Kato A., Suh L., Norton J. E., Huang J. H., Peters A. T., et al. (2021) Activation of the 15-lipoxygenase pathway in aspirin  exacerbated  respiratory  disease.  J.  Allergy  Clin. Immunol., 147, 600−612   
Yan, K. S., Gevaert, O., Zheng, G. X. Y., Anchang, B., Probert,9. C.  S.,  Larkin,  K.  A.,  Davies,  P.  S.,  Cheng,  Z.  F.,  Kaddis,  J.  S., Han,  A.,  et al.  (2017)  Intestinal  enteroendocrine  lineage  cells possess  homeostatic  and  injury-inducible  stem  cell  activity.  Cell Stem Cell, 21, 78−90.e6   
Regev, A., Teichmann, S. A., Lander, E. S., Amit, I., Benoist, C.,10. Birney,  E.,  Bodenmiller,  B.,  Campbell,  P.,  Carninci,  P.,

Clatworthy,  M.,  et al.  (2017)  The  human  cell  atlas.  eLife,  6, e27041   
Rozenblatt-Rosen,  O.,  Regev,  A.,  Oberdoerffer,  P.,  Nawy,  T.,11. Hupalowska, A., Rood, J. E., Ashenberg, O., Cerami, E., Coffey, R.  J.,  Demir,  E.,  et al.  (2020)  The  human  tumor  atlas  network: charting  tumor  transitions  across  space  and  time  at  single-cell resolution. Cell, 181, 236−249   
Kiselev,  V.  Y.,  Andrews,  T.  S.  and  Hemberg,  M.  (2019)12. Challenges  in  unsupervised  clustering  of  single-cell  RNA-seq data. Nat. Rev. Genet., 20, 273−282   
Abdelaal,  T.,  Michielsen,  L.,  Cats,  D.,  Hoogduin,  D.,  Mei,  H.,13. Reinders,  M.  J.  T.  and  Mahfouz,  A.  (2019)  A  comparison  of automatic  cell  identification  methods  for  single-cell  RNA sequencing data. Genome Biol., 20, 194   
Stegle,  O.,  Teichmann,  S.  A.  and  Marioni,  J.  C.  (2015)14. Computational  and  analytical  challenges  in  single-cell transcriptomics. Nat. Rev. Genet., 16, 133−145   
Bhat-Nakshatri, P., Gao, H., Sheng, L., McGuire, P. C., Xuei, X.,15. Wan, J., Liu, Y., Althouse, S. K., Colter, A., Sandusky, G., et al. (2021)  A  single-cell  atlas  of  the  healthy  breast  tissues  reveals clinically  relevant  clusters  of  breast  epithelial  cells.  Cell  Rep. Med., 2, 100219   
Donato,  C.,  Kunz,  L.,  Castro-Giner,  F.,  Paasinen-Sohns,  A.,16. Strittmatter,  K.,  Szczerba,  B.  M.,  Scherrer,  R.,  Di  Maggio,  N., Heusermann, W., Biehlmaier, O., et al. (2020) Hypoxia triggers the  intravasation  of  clustered  circulating  tumor  cells.  Cell  Rep., 32, 108105   
Linderman,  G.  C.,  Rachh,  M.,  Hoskins,  J.  G.,  Steinerberger,  S.17. and  Kluger,  Y.  (2019)  Fast  interpolation-based  t-SNE  for improved  visualization  of  single-cell  RNA-seq  data.  Nat. Methods, 16, 243−245   
Zhu,  X.,  Zhang,  J.,  Xu,  Y.,  Wang,  J.,  Peng,  X.  and  Li,  H.  D.18. (2020)  Single-cell  clustering  based  on  shared  nearest  neighbor and graph partitioning. Interdiscip. Sci., 12, 117−130   
Becht,  E.,  McInnes,  L.,  Healy,  J.,  Dutertre,  C.  A.,  Kwok,  I.  W.19. H.,  Ng,  L.  G.,  Ginhoux,  F.  and  Newell,  E.  W.  (2018) Dimensionality  reduction  for  visualizing  single-cell  data  using UMAP. Nat. Biotechnol   
Angerer, P., Haghverdi, L., Büttner, M., Theis, F. J., Marr, C. and20. Buettner, F. (2016) destiny: diffusion maps for large-scale singlecell data in R. Bioinformatics, 32, 1241−1243   
Butler,  A.,  Hoffman,  P.,  Smibert,  P.,  Papalexi,  E.  and  Satija,  R.21. (2018) Integrating single-cell transcriptomic data across different conditions,  technologies,  and  species.  Nat.  Biotechnol.,  36, 411−420   
Wolf, F. A., Angerer, P. and Theis, F. J. (2018) SCANPY: large-22. scale single-cell gene expression data analysis. Genome Biol., 19, 15   
Kiselev, V. Y., Kirschner, K., Schaub, M. T., Andrews, T., Yiu,23. A.,  Chandra,  T.,  Natarajan,  K.  N.,  Reik,  W.,  Barahona,  M., Green,  A.  R.,  et al.  (2017)  SC3:  consensus  clustering  of  singlecell RNA-seq data. Nat. Methods, 14, 483−486   
Wagner,  J.,  Rapsomaniki,  M.  A.,  Chevrier,  S.,  Anzeneder,  T.,24. Langwieder,  C.,  Dykgers,  A.,  Rees,  M.,  Ramaswamy,  A.,

Muenst, S., Soysal, S. D., et al. (2019) A single-cell atlas of the tumor and immune ecosystem of human breast cancer. Cell, 177, 1330−1345.e18   
Lin,  P.,  Troup,  M.  and  Ho,  J.  W.  (2017)  CIDR:  ultrafast  and25. accurate  clustering  through  imputation  for  single-cell  RNA-seq data. Genome Biol., 18, 59   
Shekhar,  K.  and  Menon,  V.  (2019)  Identification  of  Cell  Types26. from Single-Cell Transcriptomic Data. Methods Mol. Biol., 1935, 45−77   
Kim,  T.,  Lo,  K.,  Geddes,  T.  A.,  Kim,  H.  J.,  Yang,  J.  Y.  H.  and27. Yang, P. (2019) scReClassify: post hoc cell type classification of single-cell rNA-seq data. BMC Genomics, 20, 913   
Grün,  D.,  Lyubimova,  A.,  Kester,  L.,  Wiebrands,  K.,  Basak,  O.,28. Sasaki, N., Clevers, H. and van Oudenaarden, A. (2015) Singlecell messenger RNA sequencing reveals rare intestinal cell types. Nature, 525, 251−255   
Wang, B., Ramazzotti, D., De Sano, L., Zhu, J., Pierson, E. and29. Batzoglou,  S.  (2018)  SIMLR:  A  tool  for  large-scale  genomic analyses by multi-kernel learning. Proteomics, 18, 18   
Jackson,  H.  W.,  Fischer,  J.  R.,  Zanotelli,  V.  R.  T.,  Ali,  H.  R.,30. Mechera,  R.,  Soysal,  S.  D.,  Moch,  H.,  Muenst,  S.,  Varga,  Z., Weber, W. P., et al. (2020) The single-cell pathology landscape of breast cancer. Nature, 578, 615−620   
Alquicira-Hernandez,  J.,  Sathe,  A.,  Ji,  H.  P.,  Nguyen,  Q.  and31. Powell, J. E. (2019) scPred: accurate supervised method for celltype classification from single-cell RNA-seq data. Genome Biol., 20, 264   
Zhang, X., Lan, Y., Xu, J., Quan, F., Zhao, E., Deng, C., Luo, T.,32. Xu,  L.,  Liao,  G.,  Yan,  M.,  et al.  (2019)  CellMarker:  a  manually curated  resource  of  cell  markers  in  human  and  mouse.  Nucleic Acids Res., 47, D721−D728   
Zhang,  A.  W.,  O’Flanagan,  C.,  Chavez,  E.  A.,  Lim,  J.  L.  P.,33. Ceglia,  N.,  McPherson,  A.,  Wiens,  M.,  Walters,  P.,  Chan,  T., Hewitson,  B.,  et al.  (2019)  Probabilistic  cell-type  assignment  of single-cell RNA-seq for tumor microenvironment profiling. Nat. Methods, 16, 1007−1015   
Sullivan,  D.  P.,  Winsnes,  C.  F.,  Åkesson,  L.,  Hjelmare,  M.,34. Wiking, M., Schutten, R., Campbell, L., Leifsson, H., Rhodes, S., Nordgren,  A.,  et al.  (2018)  Deep  learning  is  combined  with massive-scale  citizen  science  to  improve  large-scale  image classification. Nat. Biotechnol., 36, 820−828   
Yu,  L.,  Cao,  Y.,  Yang,  J.  Y.  H.  and  Yang,  P.  (2022)35. Benchmarking clustering algorithms on estimating the number of cell types from single-cell RNA-sequencing data. Genome Biol., 23, 49   
Hinterreiter,  A.,  Ruch,  P.,  Stitz,  H.,  Ennemoser,  M.,  Bernard,  J.,36. Strobelt,  H.,  et al.  (2020)  ConfusionFlow:  A  model-agnostic visualization  for  temporal  analysis  of  classifier  confusion.  IEEE Trans Vis Comput Graph, 28, 1222−1236   
Zheng,  G.  X.,  Terry,  J.  M.,  Belgrader,  P.,  Ryvkin,  P.,  Bent,  Z.37. W., Wilson, R., Ziraldo, S. B., Wheeler, T. D., McDermott, G. P., Zhu,  J.,  et al.  (2017)  Massively  parallel  digital  transcriptional profiling of single cells. Nat. Commun., 8, 14049   
38. Ramachandran, P., Dobie, R., Wilson-Kanamori, J. R., Dora, E.

F., Henderson, B. E. P., Luu, N. T., Portman, J. R., Matchett, K. P., Brice, M., Marwick, J. A., et al. (2019) Resolving the fibrotic niche  of  human  liver  cirrhosis  at  single-cell  level.  Nature,  575, 512−518   
Zeisel, A., Hochgerner, H., Lönnerberg, P., Johnsson, A., Memic,39. F.,  van  der  Zwan,  J.,  Häring,  M.,  Braun,  E.,  Borm,  L.  E.,  La Manno,  G.,  et al.  (2018)  Molecular  Architecture  of  the  Mouse Nervous System. Cell, 174, 999−1014.e22   
Tabula  Muris  Consortium,  Overall  coordination,  Logistical40. coordination,  Organ  collection  and  processing,  Library preparation  and  sequencing,  Computational  data  analysis,  Cell type annotation, Writing group, Supplemental text writing group, and the Principal investigators. (2018) Single-cell transcriptomics of  20  mouse  organs  creates  a  Tabula  Muris.  Nature,  562,

367−372   
Pliner,  H.  A.,  Shendure,  J.  and  Trapnell,  C.  (2019)  Supervised41. classification  enables  rapid  annotation  of  cell  atlases.  Nat. Methods, 16, 983−986   
Wei,  Z.  and  Zhang,  S.  (2021)  CALLR:  a  semi-supervised  cell-42. type  annotation  method  for  single-cell  RNA  sequencing  data. Bioinformatics, 37, (Suppl_1), i51−i58   
Lameski, P., Zdravevski, E., Mingov, R. and Kulakov, A. (2015).43. SVM  parameter  tuning  with  grid  search  and  its  impact  on reduction  of  model  over-fitting.  In:  Yao,  Y.,  Hu,  Q.,  Yu,  H., Grzymala-Busse, J. (eds) Rough Sets, Fuzzy Sets, Data Mining, and  Granular  Computing.  Lecture  Notes  in  Computer  Science, 9437. Springer, Cham