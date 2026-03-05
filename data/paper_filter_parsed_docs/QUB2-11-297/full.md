# RESEARCH ARTICLE

# Tuning hyperparameters of doubletdetection methods for single-cell RNA sequencing data

Nan Miles $\mathbf { \times } \mathbf { i } ^ { \star }$ , Angelos Vasilopoulos

Department of Mathematics and Statistics, Loyola University Chicago, Chicago, IL 60660, USA

* Correspondence: mxi1@luc.edu

Received October 29, 2022; Revised January 13, 2023; Accepted February 5, 2023

Background: The existence of doublets in single-cell RNA sequencing (scRNA-seq) data poses a great challenge in downstream data analysis. Computational doublet-detection methods have been developed to remove doublets from scRNA-seq data. Yet, the default hyperparameter settings of those methods may not provide optimal performance.

Methods: We propose a strategy to tune hyperparameters for a cutting-edge doublet-detection method. We utilize a full factorial design to explore the relationship between hyperparameters and detection accuracy on 16 real scRNAseq datasets. The optimal hyperparameters are obtained by a response surface model and convex optimization.

Results: We show that the optimal hyperparameters provide top performance across scRNA-seq datasets under various biological conditions. Our tuning strategy can be applied to other computational doublet-detection methods. It also offers insights into hyperparameter tuning for broader computational methods in scRNA-seq data analysis.

Conclusions: The hyperparameter configuration significantly impacts the performance of computational doubletdetection methods. Our study is the first attempt to systematically explore the optimal hyperparameters under various biological conditions and optimization objectives. Our study provides much-needed guidance for hyperparameter tuning in computational doublet-detection methods.

Keywords: scRNA-seq; doublet detection; hyperparameter tuning; experimental design; response surface model

Author summary: Doublet  is  a  major  confounder  in  single-cell  RNA  sequencing  data  analysis.  Computational doublet-detection methods aim to remove doublets from scRNA-seq data. The performance of those methods relies on the appropriate  setting  of  their  hyperparameters.  In  this  study,  we  explore  the  optimal  hyperparameters  for  scDblFinder,  a cutting-edge doublet-detection method. Our optimization utilizes a full factorial design, a response surface model, and 16 real scRNA-seq datasets. The optimal hyperparameters achieve top doublet-detection performance under a wide range of biological conditions. Our methodology is applicable to broader computational methods in scRNA-seq data analysis.

# INTRODUCTION

Single-cell  RNA  sequencing  (scRNA-seq)  is  a  cuttingedge  sequencing  technology  that  can  quantify  genomewide  gene  expression  levels  in  a  large  number  of  cells [1,2].  Since  its  debut,  scRNA-seq  has  been  widely applied  in  various  fields,  including  precision  medicine [3], drug discovery [4], cancer therapy [5], and vaccine development [6]. The successful application of scRNA-

seq  relies  on  separating  and  labeling  mRNA  molecules from  different  cells.  However,  results  may  be confounded by the formation of doublets — when two cells are captured in one reaction volume by chance [7]. Because  doublets  appear  as  but  are  not  real  cells,  they potentially  bias  downstream  scRNA-seq  data  analysis. For example, doublets may be falsely identified as new cell  types  in  cell  clustering  analysis  [8].  To  tackle  this issue,  the  scRNA-seq  community  has  developed computational  methods  to  detect  doublets  from

scRNA-seq data [7–11]. These methods utilize statistical and machine learning models, each with a set of default hyperparameters. Despite rapid development in methodology,  one  critical  question  remains  untouched:  whether default hyperparameters offer the best doublet-detection performance,  especially  for  scRNA-seq  datasets generated under various biological conditions.

Here, we systematically explore the optimal hyperparameters of scDblFinder [9], one cutting-edge computational  doublet-detection  method.  We  collect  detection accuracy data for various hyperparameter combinations from  16  real  scRNA-seq  datasets  with  experimentally annotated  doublets.  Then,  we  fit  a  second-degree polynomial  regression  model  with  first-order,  secondorder,  and  interaction  terms  of  three  key  hyperparameters.  Convex  optimization  is  performed  to  find  the hyperparameters  that  maximize  average  detection accuracy  across  16  datasets.  We  show  that  our  optimal hyperparameters significantly improve doublet-detection accuracy  over  the  method’s  default  settings  on  most datasets. The detection accuracy of our optimal hyperparameters also ranks close to the best performance obtained by exhaustive searches in many datasets. We also apply our tuning strategy to scRNA-seq datasets under various biological  conditions  using  different  double-detection measurements. We find similar benefits from hyperparameter  tuning,  and  the  optimal  hyperparameters  vary depending  on  the  biological  conditions  and  accuracy measurements.  Our  exploratory  strategy  can  be  easily extended  to  other  computational  doublet-detection methods  and  provides  hyperparameter  tuning  insights for  broader  computational  methods  in  scRNA-seq  data analysis.

# RESULTS

# Overall optimal hyperparameter evaluation

We consider three key hyperparameters of scDblFinder, i.e.,  the  number  of  top  features,  the  number  of  top principal  components,  and  the  maximum  depths  of n f pc depthdecision  trees.  We  refer  to  them  as  ,  ,  and moving  forward,  respectively.  The  optimal  hyperparameters  are  obtained  by  maximizing  the  average  area under  the  precision-recall  curve  (AUPRC)  of  doublet detection  across  16  scRNA-seq  datasets  (see  methods). To  examine  if  these  parameters  can  improve  doubletdetection  accuracy  on  individual  datasets,  we  execute scDblFinder with optimal $n f$ and $p c$ on all 16 scRNAdepthseq datasets. Since   is not significant, we set it to the default value in the execution. Table 1 compares the AUPRCs of the optimal hyperparameters, the method’s default  hyperparameters,  and  the  maximal  AUPRCs achieved  by  one  of  125  hyperparameter  combinations.

Our  optimal  hyperparameters  outperform  the  method’s performance  with  default  settings  on  12  out  of  16 scRNA-seq  datasets.  Figure 1  summarizes  the  AUPRC improvement  by  hyperparameters  tuning  over  the method’s default settings. The most significant improvement  is  over $5 \%$ on  dataset  pbmc-1B-dm.  There  are

Table 1 The AUPRC of doublet detection under optimal and default hyperparameters   

<table><tr><td>Dataset</td><td>Optimum</td><td>Default</td><td>Maximum</td></tr><tr><td>cline-ch</td><td>0.4280</td><td>0.4202</td><td>0.4369</td></tr><tr><td>HEK-HMEC-MULTI</td><td>0.4723</td><td>0.4830</td><td>0.4966</td></tr><tr><td>HEK-orig-MULTI</td><td>0.4911</td><td>0.4873</td><td>0.5054</td></tr><tr><td>hm-12k</td><td>0.9281</td><td>0.9506</td><td>0.9850</td></tr><tr><td>hm-6k</td><td>0.9737</td><td>0.9896</td><td>0.9972</td></tr><tr><td>HMEC-rep-MULTI</td><td>0.6010</td><td>0.5964</td><td>0.6020</td></tr><tr><td>J293t-dm</td><td>0.2052</td><td>0.1999</td><td>0.2525</td></tr><tr><td>mkidney-ch</td><td>0.6125</td><td>0.6080</td><td>0.6183</td></tr><tr><td>nuc-MULTI</td><td>0.4600</td><td>0.4430</td><td>0.4704</td></tr><tr><td>pbmc-1A-dm</td><td>0.5454</td><td>0.5441</td><td>0.5693</td></tr><tr><td>pbmc-1B-dm</td><td>0.4375</td><td>0.4145</td><td>0.4818</td></tr><tr><td>pbmc-1C-dm</td><td>0.5953</td><td>0.5744</td><td>0.6082</td></tr><tr><td>pbmc-2ctrl-dm</td><td>0.6980</td><td>0.6749</td><td>0.7088</td></tr><tr><td>pbmc-2stim-dm</td><td>0.7003</td><td>0.6763</td><td>0.7124</td></tr><tr><td>pbmc-ch</td><td>0.6405</td><td>0.6472</td><td>0.6520</td></tr><tr><td>pdb-MULTI</td><td>0.4457</td><td>0.4268</td><td>0.4477</td></tr></table>

The last column shows the highest AUPRC achieved by one of the 125 hyperparameter combinations. The highest AUPRC between the optimum and default of each dataset is underscored.

![](images/79a65517ba07c27003af5fee68149e42e5f425171927eae12f60ac721af46e6a.jpg)  
Figure 1. AUPRC improvement by hyperparameter optimization over the method’s default settings on 16 scRNA-seq datasets.

eight  datasets  on  which  the  improvement  is  over $2 \%$ . Figure 2  shows  each  dataset’s  AUPRC  ranking  under optimal  hyperparameters  among  125  hyperparameter combinations. We can see that the AUPRCs of optimal hyperparameters  rank  at  or  higher  than  the  20th percentile on ten datasets. The highest ranking is 3rd on dataset  pdx-MULTI.  The  optimal  hyperparameters  also achieve the 50th percentile or higher on all 16 datasets.

![](images/176445a157038a3aeb07a584f8366a58508875931bd5518a70152b3c7a7d71ff.jpg)  
Figure 2. Rankings of optimal hyperparameter performances by AUPRC among 125 hyperparameter combinations on 16 datasets.

# Tuning hyperparameters for various biological conditions

The  previous  analysis  presents  the  optimal  hyperparameters based on the average of 16 scRNA-seq datasets. In  practice,  users  mainly  conduct  doublet  detection  on datasets generated under specific biological or technical conditions.  Those  datasets  need  unique  hyperparameter settings to achieve optimal performance. To demonstrate the  generability  of  our  tuning  strategy  to  those applications, we replicate the hyperparameter optimization on two subsets of 16 datasets.

The  first  is  the  pbmc-related  subset,  including  six datasets:  pbmc-1A-dm,  pbmc-1B-dm,  pbmc-1C-dm, pbmc-2ctrl-dm, pbmc-2stim-dm, and pbmc-ch. We find that  the  optimal $p c$ is  18  (after  rounding  to  the  nearest integer),  with  the  other  two  hyperparameters  insignificant  (Supplementary  Table  S1).  Supplementary  Table S2  compares  the  AUPRCs  of  the  optimal  hyperparameters,  the  method’s  default  hyperparameters,  and  the maximal  AUPRCs  achieved  by  one  of  125  hyperparameter  combinations  on  pbmc-related  datasets.  Supplementary  Fig.  S1A  shows  each  dataset’s  AUPRC

improvement by hyperparameters optimization over the method’s  default  settings,  and  AUPRC  ranking  under optimal  hyperparameters  among  125  hyperparameter combinations. Compared with the optimization on all 16 datasets  (Figs. 1  and  2),  the  AUPRC  improvement  is greater  with  hyperparameters  specifically  tuned  for pbmc-related datasets.

The  second  subset  includes  the  three  HMEC-related datasets: HMEC-orig-MULTI, HMEC-rep-MULTI, and HEK-HMEC-MULTI.  We  find  that  the  optimal $n f$ is 1520  (after  rounding  to  the  nearest  integer),  with  the other two hyperparameters insignificant (Supplementary Table  S1).  Supplementary  Table  S3  compares  the AUPRCs of the optimal hyperparameters, the method’s default  hyperparameters,  and  the  maximal  AUPRCs achieved by one of 125 hyperparameter combinations on HMEC-related datasets. Supplementary Fig. S1B shows each  dataset’s  AUPRC  improvement  by  hyperparameters optimization over the method’s default settings, and AUPRC ranking under optimal hyperparameters among 125  hyperparameter  combinations.  Compared  with  the optimization  on  all  16  datasets  (Figs. 1 and  2),  the AUPRC  improvement  is  greater  with  hyperparameters specifically tuned for HMEC-related datasets.

The  two  analyses  provide  guidance  for  choosing appropriate  hyperparameters  for  specific  biological conditions. Future studies can easily expand our tuning strategies to other cell types or platforms if datasets with doublet  labels  under  more  diverse  biological  and technical  conditions  are  available.  For  example,  users can  optimize  hyperparameters  for  different  sequencing protocols (Smart-seq2, Drop-seq, Chromium, etc.) or the combinations  of  biological  and  technical  conditions (pbmc and Drop-seq, HMEC and Smart-seq2, etc.).

# Tuning hyperparameters for various measurements

The previous analyses use AUPRC, an overall accuracy measurement  of  doublet  detection,  as  the  optimization objective. In practice, users may also be interested in the method’s  capacity  to  identify  doublets  or  singlets,  i.e., the  true  positive  or  negative  rate.  Different  from AUPRC,  the  calculation  of  true  positive/negative  rate requires  a  user-specified  doublet  rate.  The  true  doublet rate  is  typically  unknown  to  the  users  and  needs  to  be estimated based on the sequencing platform, sequencing throughput,  and  prior  knowledge  [12,13].  Because optimization relies on the doublet rate, it is infeasible to find  universal  optimal  hyperparameters  for  the  true positive/negative rate.

To  provide  hyperparameter  guidance  under  this scenario, we set the doublet rates to their true values for each  dataset  (Table 2)  and  calculate  the  corresponding

Table 2 The 16 scRNA-seq datasets with experimentally annotated doublets in this study   

<table><tr><td>Dataset</td><td>Cell type</td><td>Droplet #</td><td>Gene #</td><td>Doublet rate</td><td>Doublet annotation technique</td></tr><tr><td>pbmc-ch</td><td>pbmc</td><td>15,272</td><td>21,639</td><td>16.66%</td><td>Cell hashing [14]</td></tr><tr><td>cline-ch</td><td>HEK293T, K562, KG1, THP1</td><td>7954</td><td>25,221</td><td>18.42%</td><td>Cell hashing</td></tr><tr><td>mkidney-ch</td><td>mouse kidney</td><td>21,179</td><td>18,940</td><td>37.31%</td><td>Cell hashing</td></tr><tr><td>hm-12k</td><td>HEK293T, NIH3T3</td><td>12,820</td><td>15,106</td><td>5.69%</td><td>Species mixture [15]</td></tr><tr><td>hm-6k</td><td>HEK293T, NIH3T3</td><td>6806</td><td>15,080</td><td>2.51%</td><td>Species mixture</td></tr><tr><td>pbmc-1A-dm</td><td>pbmc</td><td>3298</td><td>15,170</td><td>3.64%</td><td>Demuxlet [16]</td></tr><tr><td>pbmc-1B-dm</td><td>pbmc</td><td>3790</td><td>15,143</td><td>3.43%</td><td>Demuxlet</td></tr><tr><td>pbmc-1C-dm</td><td>pbmc</td><td>5270</td><td>15,865</td><td>6.00%</td><td>Demuxlet</td></tr><tr><td>pbmc-2ctrl-dm</td><td>pbmc</td><td>13,913</td><td>17,584</td><td>11.49%</td><td>Demuxlet</td></tr><tr><td>pbmc-2stim-dm</td><td>pbmc</td><td>13,916</td><td>17,315</td><td>11.72%</td><td>Demuxlet</td></tr><tr><td>J293t-dm</td><td>jurkat, HEK293T</td><td>500</td><td>16,374</td><td>8.40%</td><td>Demuxlet</td></tr><tr><td>pdb-MULTI</td><td>human breast cancer, mouse immune</td><td>10,296</td><td>14,025</td><td>12.79%</td><td>MULTI-seq [17]</td></tr><tr><td>HMEC-orig-MULTI</td><td>HMEC</td><td>26,426</td><td>24,199</td><td>13.50%</td><td>MULTI-seq</td></tr><tr><td>HMEC-rep-MULTI</td><td>HMEC</td><td>10,580</td><td>17,473</td><td>31.02%</td><td>MULTI-seq</td></tr><tr><td>HEK-HMEC-MULTI</td><td>HEK293T, HMEC</td><td>10,641</td><td>23,982</td><td>4.60%</td><td>MULTI-seq</td></tr><tr><td>nuc-MULTI</td><td>nuclei (HEK293T, MEF, Jurkat)</td><td>5578</td><td>21,490</td><td>8.52%</td><td>MULTI-seq</td></tr></table>

true  positive/negative  rates  for  125  hyperparameter combinations.  Then  we  replicate  our  tuning  strategy using  these  two  measurements  as  objectives.  We  find that  the  optimal  maximum  depth  of  decision  trees depth( )  is  5  for  both  measurements  (after  rounding  to the nearest integer), with the other two hyperparameters insignificant (Supplementary Table S1). Supplementary Fig. S2A and Table S4 show each dataset’s true positive rate improvement by hyperparameters optimization over the  method’s  default  settings  and  true  positive  rate ranking  under  optimal  hyperparameters  among  125 hyperparameter  combinations.  Most  datasets  exhibit similar  improvement  as  AUPRC,  except  for  J293t-dm, with  a $2 9 \%$ increase,  significantly  larger  than  others. Such  a  difference  indicates  this  dataset’s  unique biological  and  technical  characteristics,  which  require stronger hyperparameter tuning efforts.

Supplementary  Fig.  S2B  and  Table  S5  show  each dataset’s  true  negative  rate  improvement  and  ranking. Although  most  datasets  still  benefit  from  hyperparameter tuning, the improvement of the true negative rate is  milder  (below $1 \%$ )  compared  to  other  metrics.  One reason  is  that  the  true  negative  rates  under  default hyperparameters  are  already  high  on  many  datasets (above  0.95,  Supplementary  Table  S5),  limiting  the improvement  space  by  hyperparameter  optimization.  It is  worth  noting  that  the  optimal  hyperparameters  and corresponding  true  positive/negative  rates  are  obtained using  the  true  doublet  rates.  If  users  choose  different doublet  rates,  the  optimization  results  will  be  different. It is straightforward to generalize our tuning strategy in those cases.

# DISCUSSION

The  existence  of  doublets  is  a  key  confounder  in scRNA-seq  data  analysis.  With  the  wide  application  of scRNA-seq technologies, much effort has been invested in developing computational doublet-detection methods. Such  methods  are  primarily  based  on  statistical  and machine  learning  algorithms  and  are  sensitive  to hyperparameter  configurations  [18].  Although  most methods  provide  a  set  of  default  hyperparameters,  they cannot guarantee the best doublet-detection performance universally,  especially  when  scRNA-seq  data  are generated under various biological conditions [19,20].

In this study, we utilize a full factorial design to build a  model  of  hyperparameters  and  overall  doubletdetection  accuracy  based  on  a  leading  method, scDblFinder,  and  16  scRNA-seq  datasets.  The  optimal hyperparameter  combination  obtained  by  convex optimization  not  only  surpasses  the  default  setting  but also  offers  close-to-best  detection  accuracy  on  many datasets.  We  expand  our  optimization  strategy  to  two subgroups  of  16  datasets  separately,  providing  optimal parameters  for  various  biological  conditions.  We  show that our method can also be applied to optimize different measurements of doublet-detection accuracy.

The improved doublet-detection performance by hyperparameter tuning presents several insights regarding the data generalization and doublet annotation mechanisms. First, there are two datasets, hm-6k and hm-12k, whose doublets  are  annotated  by  species  mixture  [15].  Both have  lower  AUPRCs  using  optimal  hyperparameters than  default  hyperparameters  (Fig. 1).  In  contrast,  most

datasets generated by the other three doublet annotation techniques,  i.e.,  cell  hashing  [14],  demuxlet  [16],  and MULTI-seq  [17],  benefit  from  hyperparameter  tuning. One  possible  reason  is  due  to  their  different  doubletannotation mechanisms. While species mixture can only annotate  doublets  from  two  species,  the  other  three techniques utilize oligo-tagged antibody, SNP, or lipidtagged  index  to  label  doublets  from  much  broader sources.  Consequently,  the  true  doublets  in  hm-6k  and $_ \mathrm { h m - 1 2 k }$ are  likely  undercounted,  causing  their inconsistent optimization results.

Second,  the  hyperparameter  tuning  fails  to  improve the  AUPRC  for  dataset  pbmc-ch,  even  if  the hyperparameters  are  optimized  specifically  for  pbmcrelated  datasets  (Supplementary  Fig.  S1).  In  contrast, optimal  hyperparameters  consistently  improve  AUPRC for  the  other  five  pbmc-related  datasets,  and  the improvements  are  greater  with  specifically  tuned hyperparameters  (Fig. 1  and  Supplementary  Fig.  S1). Such  discrepancy  is  potentially  due  to  the  different doublet  annotation  techniques  (cell  hashing  vs. demuxlet)  and  batch  effects  among  those  datasets. Further investigations, especially from the experimental perspective,  are  needed  to  reveal  the  impacts  of  these two factors on doublet detection.

Third, the optimal hyperparameters vary depending on the  biological  conditions  and  optimization  objectives. There  are  no  universal  hyperparameters  adaptive  to  all scenarios.  The  significant  hyperparameters  when optimizing AUPRC across all 16 datasets are pc and nf, with  optimal  values  as  19  and  1252,  respectively (Supplementary Table S1). If optimized on pbmc-related datasets,  nf  is  no  longer  significant,  and  the  optimal value  of  pc  changes  to  18.  If  optimized  on  HMECrelated  datasets,  pc  is  no  longer  significant,  and  the optimal value of nf changes to 1520. Depth is the only significant  hyperparameter  when  optimizing  the  true positive  and  negative  rate  on  all  16  datasets,  with optimal  values  as  5  in  both  cases.  This  result  indicates that existing and future doublet-detection methods need to  fine-tune  hyperparameters  for  a  variety  of  biological conditions and accuracy measurements.

# CONCLUSION

In  summary,  doublet  detection  is  one  essential  step  in the  quality  control  of  scRNA-seq  data  analysis.  The hyperparameter  configuration  significantly  impacts  the performance  of  computational  doublet-detection methods. Our study is the first attempt to systematically explore  the  optimal  hyperparameters  under  various biological  conditions  and  optimization  objectives.  Our study  provides  much-needed  guidance  for  hyperparameter  tuning  in  computational  doublet-detection

methods.  Future  directions  of  our  study  include increasing  the  exploratory  space  by  utilizing  advanced experimental design strategies, e.g., space-filling design [21,22]  and  fractional  factorial  design  [23,24].  Another direction  is  to  optimize  hyperparameters  for  other doublet-detection methods by our tuning strategy. More scRNA-seq  datasets  with  experimentally  annotated doublets  could  also  be  incorporated  into  the  tuning process  to  enhance  the  generalizability  of  optimal hyperparameters.

# METHODS

# Datasets

In  this  study,  we  utilize  16  public  scRNA-seq  datasets collected  in  a  previous  benchmark  study  [12].  All datasets  contain  ground-truth  doublet  labels  annotated by  experimental  techniques.  They  are  so  far  the  most comprehensive scRNA-seq data collection with groundtruth doublet labels. The datasets cover a wide range of cell types, droplet numbers, gene numbers, and doublet rates,  representing  various  difficulty  levels  in  detecting doublets from scRNA-seq data. Table 2 summarizes the key characteristics of the 16 datasets used in this study. In scRNA-seq experiments, droplets refer to the reaction volumes  that  encapsulate  the  cell  suspension.  While most  droplets  contain  one  cell  (singlets)  as  expected, others  accidentally  encapsulate  two  cells  (doublets). Therefore,  we  will  use  “droplet”  instead  of  “cell”  to denote  one  data  point  in  scRNA-seq  datasets  in  the following text.

# Hyperparameter setting

We  choose  scDblFinder  as  the  target  method  for exploring  optimal  hyperparameter  settings.  The  design of  scDblFinder  can  be  summarized  in  the  following steps. First, it generates artificial doublets by combining gene  expression  profiles  of  two  randomly  selected droplets  in  the  dataset.  Second,  it  conducts  PCA dimension  reduction  on  the  union  of  artificial  doublets and true droplets using top highly variable genes. Third, scDblFinder  constructs  a  nearest  neighbor  network  on top  of  the  low-dimensional  representations  from  the dimension  reduction.  Fourth,  it  sets  different  neighborhood sizes to create multiple predictors that will be used for  binary  classification.  Finally,  it  performs  crossvalidation  to  assign  a  doublet  score  to  each  droplet.  In each  iteration  of  cross-validation,  it  trains  a  gradient boosting model to distinguish true droplets and artificial doublets  in  the  training  set,  and  then  assigns  each droplet  in  the  test  set  a  doublet  probability  (doublet score).  The  design  of  scDblFinder  helps  to  reduce  the

impact of batch effects on doublet detection: since crossvalidation  randomly  assigns  droplets  from  different batches  to  training  and  test  sets,  the  batch  effects  will not  cause  the  domain  shift  problem  [25]  in  the  final classification step.

scDblFinder  has  shown  superior  performance  in previous  benchmark  studies  [12,26].  We  consider  three key  hyperparameters  of  scDblFinder,  including  the number of top features $( n f )$ , the number of top principal components $( p c )$ , and the maximum depths of decision depth trees  ( ).  These  three  hyperparameters  are  discrete numerical  variables,  and  we  set  each  of  them  to  five different  levels  (Table 3).  Therefore,  there  are $5 \times 5 \times 5 = 1 2 5$ hyperparameter combinations in total. In experimental  design  literature,  this  is  a $3 ^ { 5 }$ full  factorial design  [27].  It  allows  investigation  of  the  effects  of individual  hyperparameters,  as  well  as  the  effects  of interactions  between  different  hyperparameters  on  the performance of doublet detection.

Table 3 The three hyperparameters and their default and exploratory values in this study   

<table><tr><td>Hyperparameter</td><td>Default values</td><td>Exploratory values</td></tr><tr><td>nf</td><td>1000</td><td>500, 1000, 1500, 2000, 2500</td></tr><tr><td>pc</td><td>10</td><td>5, 10, 15, 20, 25</td></tr><tr><td>depth</td><td>4</td><td>2, 3, 4, 5, 6</td></tr></table>

We  choose  the  five  values  for  each  hyperparameter according  to  the  following  rule.  First,  we  start  with  the default  values  of  each  hyperparameter  (Table 3).  In general, the default values are selected by the developers based on extensive numerical experiments and thus are likely  close  to  a  local  optimum  in  the  hyperparameter space.  Second,  with  the  default  value  as  the  center,  we increase  or  decrease  each  hyperparameter  by  one  or several fixed step sizes, generating four extra alternative values. We determine the step size and the search space boundaries  for  each  hyperparameter  based  on  the common practice in scRNA-seq data analysis.

The hyperparameter $n f$ refers to the number of highly variable  genes  used  in  the  downstream  analysis.  Its value  is  often  set  from  several  hundred  to  several thousand  in  many  applications.  For  example, scDblFinder  uses  1000  as  the  default  value  and  Seurat [28], a popular R package for scRNA-seq data analysis, chooses  2000.  After  including  these  two  values  in  our search space, we insert 1500, the median value between 1000 and 2000, as the third search value, resulting in a step  size  of  500.  We  further  expand  the  search  space downward and upward by one step size separately. The final search space for $n f$ is 500, 1000, 1500, 2000, and 2500.

The  hyperparameter $p c$ is  the  number  of  principal

components  used  in  the  downstream  analysis  after performing PCA dimension reduction on highly variable genes. Its value is often set from single digits to several dozen  in  practice.  For  example,  the  Seurat  tutorial suggests  exploring  between  5  to  20  for  various scenarios.  We  start  with  the  default  value  of  10  and include 5 (the lower bound suggested by Seurat) in the search space, using a step size of 5. We further expand the search space by three step sizes up to 25. The final pcsearch space for  is 5, 10, 15, 20, and 25.

depthThe  hyperparameter  is  the  maximum  depth  of decision  trees  in  the  gradient  boosting  model  used  in scDblFinder.  The  larger  values  indicate  more  complex gradient boosting models in binary classification (singlet vs.  doublet).  This  hyperparameter  is  often  set  to  below ten  in  ordinary  classification  tasks  to  avoid  overfitting. For example, XGBoost [29], a generic gradient boosting package,  chooses  6  as  the  default  value.  We  use scDblFinder’s  default  value  of  4  as  the  center  of  the search space. With 6 as the maximum and 1 as the step depthsize, we create a final search space for   including 2, 3, 4, 5, and 6.

# Doublet detection

We use the R package DoubletCollection [26] to execute scDblFinder  on  16  real  datasets  with  the  125 hyperparameter  combinations  listed  in  Table 3.  Since doublet  detection  is  essentially  a  binary  classification task,  we  use  AUPRC  to  measure  the  overall  doubletdetection accuracy. After execution, each dataset results in a $1 2 5 { \times } 4$ data matrix, in which the first three columns are  nf, $p c$ ,  and  depth,  and  the  last  column  is  AUPRC. Each row in the data matrix represents one combination of  three  hyperparameters  and  corresponding  AUPRC. The  16  scRNA-seq  datasets  generate  16  such  data matrices.  Finally,  we  merge  the  16  data  matrices  by averaging  their  AUPRCs  for  each  hyperparameter combination.  The  final  data  matrix  is $1 2 5 { \times } 4$ ,  which contains  the  relationship  between  hyperparameters  and overall doublet-detection accuracy. We refer to this data matrix as detection accuracy data moving forward.

# Model setup and optimization

We build a second-degree polynomial regression model to  examine  the  relationship  between  hyperparameters and  doublet-detection  accuracy.  Specifically,  we  set average  AUPRC  as  the  response  variable  and  the  first order of the three hyperparameters, the second order of the  three  hyperparameters,  and  their  interactions  as  the (1)independent  variables.  Model  shows  the  complete setup of this second-degree polynomial regression.

$$
\begin{array}{l} A U P R C = \beta_ {0} + \beta_ {1} n f + \beta_ {2} p c + \beta_ {3} d e p t h + \beta_ {4} n f ^ {2} \\ + \beta_ {5} p c ^ {2} + \beta_ {6} d e p t h ^ {2} + \beta_ {7} n f p c \\ + \beta_ {8} n f d e p t h + \beta_ {9} p c d e p t h + \epsilon \tag {1} \\ \end{array}
$$

where $\beta _ { i } , i = 0 , 1 , . . . , 9$ , are  the  unknown  model  parameters, and  is the random error.

Second-degree  polynomial  regression  is  one  classic model in the response surface methodology (RSM) [30]. It is commonly used to explore the relationship between several  independent  variables  (hyperparameters)  and one response variable (AUPRC) based on a full factorial design  [31].  It  can  obtain  an  optimal  response  by estimating hyperparameters’ main and quadratic effects and  interactions  between  them.  The  second-degree polynomial  regression  balances  model  complexity  and interpretation,  while  higher-degree  models  may  cause overfitting and are harder to interpret.

We  fit  this  model  by  least  square  estimation  using detection  accuracy  data.  We  perform  a $t$ -test  to  assess the significance of estimated parameters ${ \widehat { \beta } } _ { i }$ and set 0.01 as the $p$ -value cutoff. We find that the first and second orders of $n f$ and $p c$ (2) are significant. Equation   shows the  estimated  model  (1)  with  significant  independent variables (including the intercept).

$$
\begin{array}{l} A U P R C = 5. 4 4 4 \times 1 0 ^ {- 1} + 1. 0 1 6 \times 1 0 ^ {- 5} n f + 1. 3 3 6 \times 1 0 ^ {- 3} p c \\ - 3. 7 6 0 \times 1 0 ^ {- 9} n f ^ {2} - 3. 4 8 4 \times 1 0 ^ {- 5} p c ^ {2} \tag {2} \\ \end{array}
$$

To  obtain  the $n f$ and $p c$ that  maximize  AUPRC,  we n ftake  the  partial  derivative  of  AUPRC  in  respect  of and $p c$ in  Eq.  (2)  and  let  the  derivatives  equal  zero simultaneously.

$$
\left\{ \begin{array}{l} \frac {\partial A U P R C}{\partial n f} = 1. 0 1 6 \times 1 0 ^ {- 5} - 7. 5 2 0 \times 1 0 ^ {- 9} n f = 0 \\ \frac {\partial A U P R C}{\partial p c} = 1. 3 3 6 \times 1 0 ^ {- 3} - 6. 9 6 8 \times 1 0 ^ {- 5} p c = 0 \end{array} \right. \tag {3}
$$

Solving  Eq.  (3)  gives  the  optimal $n f$ and $p c$ (after rounding to the nearest integers).

$$
\left\{ \begin{array}{c} n f = 1 3 5 2 \\ p c = 1 9 \end{array} \right. \tag {4}
$$

# Model diagnostics

The  16  scRNA-seq  datasets  are  generated  by  different sequencing  protocols  using  various  doublet  annotation techniques. The error terms in model (1) may have nonconstant  variance,  causing  the  heterogeneity  issue.  We conduct model diagnostics to examine the existence and severity  of  heterogeneity.  First,  we  plot  the  residue against the fitted value of model (1). Supplementary Fig.

S3A  shows  that  most  residues  have  constant  variance with  no  obvious  patterns.  The  only  concern  is  on  the left, where the six residues may have a smaller variance. Second,  we  perform  a  Breusch-Pagan  test  [32]  for heterogeneity.  With  the $p$ -value  as  0.451,  we  fail  to reject  the  null  hypothesis  that  constant  variance  is present.

Additionally,  we  perform  a  sensitivity  analysis  to examine  the  robustness  of  model  (1).  We  conduct  a natural  log  transformation  and  a  square  root  transformation on the response variable AUPRC in the detection accuracy  data.  We  then  fit  model  (1)  on  the  two transformed  datasets  and  obtain  the  optimal  hyperparameters  using  the  same  optimization  method  in  Eq.  (3). We  find  that  the  significant  hyperparameters  in  model (1) and their optimal values are identical (after rounding to the nearest integers) to the results without transformation (Supplementary Table S6). The patterns of residue plots (Supplementary Figs. S3B and C) are also similar to  those  before  transformation  (Supplementary  Fig. S3A).  Log  transformation  and  square  root  transformation on the response variable are common remedies for heterogeneity.  If  heterogeneity  exists,  then  these  two transformations  would  significantly  change  the  model fitting,  optimization,  and  residue  plot.  Similar  results before  and  after  transformations  indicate  that  the heterogeneity  is  very  mild,  if  any.  We  suspect  that  the heterogeneity  is  largely  reduced  or  removed  by averaging the AUPRCs of 16 datasets when creating the detection accuracy data (on which we fit model (1)).

# Data availability

The  16  scRNA-seq  datasets  used  in  this  study  are  available  at  Zenodo repository (DOI: 4562782)

# SUPPLEMENTARY MATERIALS

The  supplementary  materials  can  be  found  online  with  this  article  at https://doi.org/10.15302/J-QB-022-0324.

# ACKNOWLEDGEMENTS

We would like to express our sincere gratitude to Dr. Lin Wang at Purdue University  Department  of  Statistics  for  generously  sharing  her  expert insights and knowledge regarding statistical analysis.

# COMPLIANCE WITH ETHICS GUIDELINES

The  authors  Nan  Miles  Xi  and  Angelos  Vasilopoulos  declare  that  they have no conflict of interest or financial conflicts to disclose.

This article does not contain any studies with human or animal materials performed by any of the authors

# OPEN ACCESS

This  article  is  licensed  by  the  CC  By  under  a  Creative  Commons Attribution  4.0  International  License,  which  permits  use,  sharing, adaptation,  distribution  and  reproduction  in  any  medium  or  format,  as long  as  you  give  appropriate  credit  to  the  original  author(s)  and  the source,  provide  a  link  to  the  Creative  Commons  licence,  and  indicate  if changes were made. The images or other third party material in this article are  included  in  the  article’s  Creative  Commons  licence,  unless  indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by  statutory  regulation  or  exceeds  the  permitted  use,  you  will  need  to obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creativecommons.org/licenses/by/4.0/.

# REFERENCES

Kolodziejczyk,  A.  A.,  Kim,  J.  K.,  Svensson,  V.,  Marioni,  J.  C.1. and  Teichmann,  S.  A.  (2015)  The  technology  and  biology  of single-cell RNA sequencing. Mol. Cell, 58, 610−620   
Saliba,  A.-E.,  Westermann,  A.  J.,  Gorski,  S.  A.  and  Vogel,  J.2. (2014)  Single-cell  RNA-seq:  advances  and  future  challenges. Nucleic Acids Res., 42, 8845−8860   
Wiedmeier, J. E., Noel, P., Lin, W., Von Hoff, D. D. and Han, H.3. (2019)  Single-cell  sequencing  in  precision  medicine.  Cancer Treat. Res., 178, 237−252   
Aissa,  A.  F.,  Islam,  A.  B.  M.  M.  K.,  Ariss,  M.  M.,  Go,  C.  C.,4. Rader,  A.  E.,  Conrardy,  R.  D.,  Gajda,  A.  M.,  Rubio-Perez,  C., Valyi-Nagy,  K.,  Pasquinelli,  M.,  et al.  (2021)  Single-cell transcriptional  changes  associated  with  drug  tolerance  and response to combination therapies in cancer. Nat. Commun., 12, 1628   
Sun,  G.,  Li,  Z.,  Rong,  D.,  Zhang,  H.,  Shi,  X.,  Yang,  W.,  Zheng,5. W.,  Sun,  G.,  Wu,  F.,  Cao,  H.,  et al.  (2021)  Single-cell  RNA sequencing  in  cancer:  applications,  advances,  and  emerging challenges. Mol. Ther. Oncolytics, 21, 183−206   
Noé,  A.,  Cargill,  T.  N.,  Nielsen,  C.  M.,  Russell,  A.  J.  C.  and6. Barnes, E. (2020) The application of single-cell RNA sequencing in vaccinology. J. Immunol. Res., 2020, 8624963   
Wolock,  S.  L.,  Lopez,  R.  and  Klein,  A.  M.  (2019)  Scrublet:7. computational  identification  of  cell  doublets  in  single-cell transcriptomic data. Cell Syst., 8, 281−291.e9   
McGinnis,  C.  S.,  Murrow,  L.  M.  and  Gartner,  Z.  J.  (2019)8. DoubletFinder: doublet detection in single-cell RNA sequencing data using artificial nearest neighbors. Cell Syst., 8, 329−337.e4   
Germain,  P.-L.,  Lun,  A.,  Garcia  Meixide,  C.,  Macnair,  W.  and9. Robinson,  M.  D.  (2021)  Doublet  identification  in  single-cell sequencing data using scDblFinder. F1000 Res., 10, 979   
Bais, A. S. and Kostka, D. (2019) scds: computational annotation10. of doublets in single-cell RNA sequencing data. Bioinformatics, 15, 1150−1158   
Bernstein, N. J., Fong, N. L., Lam, I., Roy, M. A., Hendrickson,11. D. G.  and  Kelley,  D.  R.  (2020)  Solo:  doublet  identification  in single-cell  RNA-seq  via  semi-supervised  deep  learning.  Cell Syst., 11, 95−101.e5

Xi,  N.  M.  and  Li,  J.  J.  (2021)  Benchmarking  computational12. doublet-detection methods for single-cell RNA sequencing data. Cell Syst., 12, 176−194.e6   
Luecken, M. D. and Theis, F. J. (2019) Current best practices in13. single-cell  RNA-seq  analysis:  a  tutorial.  Mol.  Syst.  Biol.,  15, e8746   
Stoeckius, M., Zheng, S., Houck-Loomis, B., Hao, S., Yeung, B.14. Z.,  Mauck,  W.  M.  3rd,  Smibert,  P.  and  Satija,  R.  (2018)  Cell Hashing  with  barcoded  antibodies  enables  multiplexing  and doublet detection for single cell genomics. Genome Biol., 19, 224   
Alles, J., Karaiskos, N., Praktiknjo, S. D., Grosswendt, S., Wahle,15. P.,  Ruffault,  P.-L.,  Ayoub,  S.,  Schreyer,  L.,  Boltengagen,  A., Birchmeier,  C.,  et al.  (2017)  Cell  fixation  and  preservation  for droplet-based single-cell transcriptomics. BMC Biol., 15, 44   
Kang,  H.  M.,  Subramaniam,  M.,  Targ,  S.,  Nguyen,  M.,16. Maliskova,  L.,  McCarthy,  E.,  Wan,  E.,  Wong,  S.,  Byrnes,  L., Lanata, C. M., et al. (2018) Multiplexed droplet single-cell RNAsequencing using natural genetic variation. Nat. Biotechnol., 36, 89−94   
McGinnis,  C.  S.,  Patterson,  D.  M.,  Winkler,  J.,  Conrad,  D.  N.,17. Hein, M. Y., Srivastava, V., Hu, J. L., Murrow, L. M., Weissman, J. S.,  Werb,  Z.,  et al.  (2019)  MULTI-seq:  sample  multiplexing for  single-cell  RNA  sequencing  using  lipid-tagged  indices.  Nat. Methods, 16, 619−626   
Probst,  P.,  Boulesteix,  A.  L.  and  Bischl,  B.  (2019)  Tunability:18. importance  of  hyperparameters  of  machine  learning  algorithms. arXiv,1802.09596   
Hu, Q. and Greene, C. S. (2019) Parameter tuning is a key part of19. dimensionality  reduction  via  deep  variational  autoencoders  for single  cell  RNA  transcriptomics.  Pac.  Symp.  Biocomput.,  24, 362−373   
Raimundo,  F.,  Vallot,  C.  and  Vert,  J.-P.  (2020)  Tuning20. parameters  of  dimensionality  reduction  methods  for  single-cell RNA-seq analysis. Genome Biol., 21, 212   
Wang,  L.,  Xiao,  Q.  and  Xu,  H.  (2018)  Optimal  maximin21. $\mathrm { L } _ { \mathrm { l } } .$ - distance  Latin  hypercube  designs  based  on  good  lattice  point designs. Ann Stat., Ann. Statist. 46, 3741–3766   
Wang,  L.,  Sun,  F.,  Lin,  D.  K.  J.  and  Liu,  M.-Q.  (2018)22. Construction  of  orthogonal  symmetric  Latin  hypercube  designs. Stat. Sin., 28, 1503−1520   
Wang,  L.,  Xu,  H.  and  Liu,  M.-Q.  (2022)  Fractional  factorial23. designs for Fourier-cosine models. Metrika, 86, 373−390   
Wang,  L.  and  Xu,  H.  (2022)  A  class  of  multilevel  nonregular24. designs for studying quantitative factors. Stat. Sin., 32, 825−845   
Redko, I., Morvant, E., Habrard, A., Sebban, M. and Bennani, Y.25. (2019)  Advances  in  Domain  Adaptation  Theory.  Amsterdam: Elsevier   
Xi,  N.  M.  and  Li,  J.  J.  (2021)  Protocol  for  executing  and26. benchmarking eight computational doublet-detection methods in single-cell  RNA  sequencing  data  analysis.  STAR  Protoc.,  2, 100699   
Steinberg, D. M. and Hunter, W. G. (1984) Experimental design:27. review and comment. Technometrics, 26, 71−97

Hao,  Y.,  Hao,  S.,  Andersen-Nissen,  E.,  Mauck,  W.  M.  3rd,28. Zheng,  S.,  Butler,  A.,  Lee,  M.  J.,  Wilk,  A.  J.,  Darby,  C.,  Zager, M.,  et al.  (2021)  Integrated  analysis  of  multimodal  single-cell data. Cell, 184, 3573−3587.e29   
Chen,  T.  and  Guestrin,  C.  (2016)  XGBoost:  a  scalable  tree29. boosting  system.  In:  Proceedings  of  the  22nd  ACM  SIGKDD International  Conference  on  Knowledge  Discovery  and  Data Mining, pp. 785–794

Box, G. E. P. and Draper, N. R. (1987) Empirical Model-building30. and Response Surfaces. New York: John Wiley & Sons   
Box,  G.  E.  P.  and  Wilson,  K.  B.  (1951)  On  the  experimental31. attainment of optimum conditions. J. R. Stat. Soc. Series B Stat. Methodol., 13, 1−45   
Breusch,  T.  and  Pagan,  A.  (1979)  A  simple  test  for32. heteroscedasticity  and  random  coefficient  variation. Econometrica, 47, 1287−1294