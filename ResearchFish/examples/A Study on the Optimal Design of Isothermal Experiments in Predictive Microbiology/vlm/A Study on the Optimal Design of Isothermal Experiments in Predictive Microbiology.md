OPEN

# A study on the optimal design of isothermal experiments in predictive microbiology

Alba Muñoz del Río, Víctor Casero-Alonso & Mariano Amo-Salas

This study addresses from the Optimal Experimental Design perspective the use of the isothermal experimentation procedure to precisely estimate the parameters defining models used in predictive microbiology. Starting from a case study set out in the literature, and taking the Baranyi model as the primary model, and the Ratkowsky square-root model as the secondary, $D$ - and $c$ -optimal designs are provided for isothermal experiments, taking the temperature both as a value fixed by the experimenter and as a variable to be designed. The designs calculated show that those commonly used in practice are not efficient enough to estimate the parameters of the secondary model, leading to greater uncertainty in the predictions made via these models. Finally, an analysis is carried out to determine the effect on the efficiency of the possible reduction in the final experimental time.

Keywords Parameter estimation, $D$ - and $c$ -optimality, Efficient designs, Final experimental time, Baranyi and Ratkowsky square-root model

In the field of food safety, predictive microbiology has become an essential tool<sup>1</sup>, as it is responsible for developing the models which allow the behaviour of the microorganisms in food to be described. These models can be divided into two main categories, primary and secondary models<sup>2</sup>. The primary models describe the growth or inactivation of the microorganisms in static or constant environmental conditions, and therefore these models are expressed only as functions of time. In the secondary models, the kinetic parameters of the primary model are expressed as functions of environmental factors, such as temperature, pH or water activity. Dolan and Mishra<sup>3</sup> provides a comparison of the two types of model, with regard to the methodology for estimating the parameters, showing the main advantages and drawbacks of each one.

Experimentation is key to the construction of these models, since the quality of experiments is directly related to the precision with which model parameters are estimated. This is very important, as uncertainty in the estimations is reflected in the predictions made with these models<sup>4</sup>. Faced with this problem, many studies have considered using techniques of Optimal Experimental Design (OED). OED is a statistical methodology aimed at selecting the most informative experimental conditions according to specific optimality criteria. It allows experimenters to obtain parameter estimates that are unbiased and have minimum variance, using the fewest possible observations. In practical terms, this leads to reduced experimental costs and improved efficiency. In this context, many studies have considered using OED techniques to determine the best experimental points to obtain the maximum possible information, and thus more accurate estimations. The work of Versyck et al.<sup>5</sup>, pioneers in this area, applies OED in an Arrhenius-type secondary inactivation model. In the literature is widely used the combination of the Baranyi model as the primary model, and the Ratkowsky square-root model as the secondary, as it is the model type that has been most thoroughly analysed from the OED perspective, in both the isothermal and non-isothermal cases<sup>6-10</sup>. Nevertheless, there are also studies applying OED to other models, such as the modified Gompertz model<sup>11</sup> or the Bigelow, Mafart and Peleg models<sup>12</sup>.

When carrying out these experiments, there are two different possibilities: isothermal or non-isothermal experiments. Although the design of the experiments has been studied for both possibilities, various authors indicate the former are more appropriate for estimating the kinetic parameters of the model, due to the constant conditions throughout the experiments[13,14]. In addition, they are less expensive and easier to perform and analyse. In contrast, non-isothermal experiments provide a more realistic view of microbial behaviour. It is important to note that, in both types of experiments, the observations are obtained from different units of the food product under study. This ensures the use of genuine replicates, meaning that each measurement is taken independently by repeating the same experiment under identical conditions, thus avoiding correlation between observations. The usual procedure found in the literature for modelling microbial behaviour is to

Department of Mathematics, Institute of Mathematics Applied to Science and Engineering, University of Castilla-La Mancha, Ciudad Real, Spain. $\text{念}$ email: alba.munoz@uclm.es

carry out isothermal experiments for different temperatures and estimate the primary model parameters for each temperature. From the estimates of the kinetic parameter of the model for the different temperatures, the parameters of the secondary model are estimated. Once all the parameters have been fitted, the model is validated using non-isothermal experiments $^{15-17}$ . However, this procedure involves a significant problem from a statistical point of view, since it assumes the estimates of the kinetic parameter as observed values in order to perform the subsequent fitting of the parameters of the secondary model, ignoring the uncertainty of these estimates. It is clear that if, for each temperature, the estimates of the kinetic parameter of two experiments are equal, they will lead to the same estimates of the secondary model parameters regardless of the uncertainty in the first. However, if this inherent variability is taken into account, it is assumed that the lower the uncertainty in the estimates of the kinetic parameter, the lower the uncertainty in the estimates of the parameters of the secondary model, and the greater the confidence in the predictions made by the model.

The aim of this study is to analyse, from the perspective of OED, the different scenarios that can be considered when planning isothermal experiments, in order to accurately estimate the parameters of the primary and secondary models. In this study, it is considered the primary Baranyi model and as a secondary model the Ratkowsky square-root model, because they are the most widely used in the literature. These models are used with the data obtained in the growth experiments of Pseudomonas spp. on button mushrooms (Agaricus bisporus), described by Tarlak et al.[16]. This study shows both the optimal designs for each of these scenarios and the comparison between them, allowing the loss of efficiency that occurs in each case, and thus the robustness of the designs obtained, to be determined.

# Methods

# Mathematical models

Among the models considered in the predictive microbiology literature, the Baranyi model stands out, due to its specificity and the physical meaning of its parameters. The explicit expression of this primary model<sup>18</sup> is as follows:

$$
y (t) = y _ {0} + \mu_ {\max } F (t) - \ln \left(1 + \frac {e ^ {\mu_ {\max } F (t)} - 1}{e ^ {(y _ {\max } - y _ {0})}}\right), \tag {1}
$$

with

$$
F (t) = t + \frac {1}{\mu_ {m a x}} \ln \left(e ^ {- \mu_ {m a x} t} + e ^ {- \mu_ {m a x} \lambda} - e ^ {- \mu_ {m a x} t - \mu_ {m a x} \lambda}\right),
$$

where $y(t)$ is the natural logarithm of cell concentration (CFU/mL) at time $t$ (hours); $y_0$ and $y_{max}$ are the natural logarithms of initial and asymptotic concentrations, respectively; $\mu_{max}$ is the maximum growth rate and $\lambda$ is the lag phase duration (h). The function $F(t)$ is used to incorporate the adjustment for the lag phase in microbial growth. It ensures a smooth transition from the lag phase to the exponential growth phase, allowing the model to better represent real growth curves, especially at early time points. A graphical representation of the typical microbial growth curve is provided in Fig. 1, where the lag, exponential, and stationary phases are indicated to help visualize the dynamics captured by the Baranyi model. The Baranyi model can also be formulated in a differential form, which is commonly used in non-isothermal studies due to its flexibility for dynamically changing conditions.

![](images/01569819a7b0f7371701a69aea8d53b672de50d5eb7a4a20a13dfd1f29928cd5.jpg)  
Fig. 1. Microbial growth curve as described by the Baranyi model (1).

With the aim of considering the effect of the temperature on the experiments, the Ratkowsky square-root model<sup>19</sup> is taken as the secondary model. This describes the influence of suboptimal growth temperatures on the maximum specific growth rate of microorganisms $(\mu_{max})$ . This model can be expressed as:

$$
\sqrt {\mu_ {\max } (T (t))} = b (T (t) - T _ {\min }) \tag {2}
$$

where $T$ is the temperature $(^{\circ}\mathrm{C})$ , $b$ is a regression coefficient and $T_{min}$ is the theoretical minimum growth temperature. Note that the Ratkowsky model is generally valid for suboptimal temperature ranges. Although more complex models, such as the extended Ratkowsky model[20], may better describe microbial behaviour near maximum growth temperatures, the Ratkowsky model remains a standard choice for many applications.

# Optimal experimental design methodology

Starting from the premise that the total number of possible observations in an experiment is $N$ , exact design of size $N$ means a sequence of $N$ points in $\mathcal{X}$ , where $\mathcal{X}$ represents the set of observable points, also known as the design space, on which the controllable variables are evaluated. This design is denoted $x_{1},\ldots ,x_{N}$ , where some of these points may coincide. If $N_{x}$ is the number of observations to be made at point $x$ , we define it as the number of genuine replicates at that point, meaning independent repetitions of the experiment under identical conditions at $x$ . The discrete measure associated with that design is expressed as follows:

$$
\xi (x) = \frac {N _ {x}}{N}, \quad x \in \mathcal {X}.
$$

This gives the definition of approximate design, understood as a discrete probability measure $\xi$ on $\mathcal{X}$ , with finite support at $n$ distinct points, known as support points.

$$
\xi = \left\{ \begin{array}{c c c c} x _ {1} & x _ {2} & \dots & x _ {n} \\ w _ {1} & w _ {2} & \dots & w _ {n} \end{array} \right\} \in \Xi , \quad \sum_ {i = 1} ^ {n} w _ {i} = 1,
$$

where $\xi(x_i) = w_i$ are the weights or proportions observed at each point $x_i$ and $\Xi$ is the set of all approximate designs in $\mathcal{X}$ . Approximate designs are widely used in the OED literature due to their good properties for optimality calculation and verification. However, they must be adapted to the number of observations, $N$ , to be carried out, which means rounding and fitting the weights. The calculation of efficient exact designs is considered in studies such as[21]. Therefore, in this paper, the designs are considered approximate.

In this study, the model considered is a non-linear regression model

$$
y (x) = \eta (x, \theta) + \varepsilon , \qquad \varepsilon \sim N (0, \sigma^ {2}), \quad x \in \mathcal {X}
$$

where $y$ is the response variable, $x$ the vector of designable or controllable variables taking values in $\mathcal{X}$ , $\eta$ the regression function and $\theta$ is the vector of unknown parameters of the model. It is assumed that the error, $\varepsilon$ , follows a normal distribution with mean zero and constant variance $\sigma^2$ .

One of the main tools in this field is the Fisher Information Matrix (FIM)[22]. By definition, the inverse of the FIM is asymptotically proportional to the variance-covariance matrix of the estimators of the model parameters. Therefore, optimising the estimation of the parameters of a model is equivalent to optimising the inverse of the FIM. Assuming normality in the observations, the FIM can be defined as

$$
M (\xi) = \sum_ {x \in \mathcal {X}} f (x) f ^ {T} (x) \xi (x),
$$

where $f(x) = (f_{1}(x),\ldots ,f_{k}(x))^{T}$ and each $f_{i}(x) = \frac{\partial\eta(x,\theta)}{\partial\theta_{i}}\big|_{\theta^{(0)}}$ corresponds to the partial derivative of the model with respect to the $i$ -th parameter evaluated in $\theta^{(0)} = (\theta_1^{(0)},\dots,\theta_k^{(0)})^T$ which are the initial values of the parameters, called nominal values. The need for these nominal values leads to obtaining locally optimal designs, since it depends on the choice of these values.

Different optimality criteria arise from the varied ways in which the FIM can be optimised. Each of these criteria is defined via a criterion function, $\Phi$ , which is convex and lower bounded, and defined in $\mathcal{M}$ , the set of all information matrices. The design $\xi^{\star}$ which minimises $\Phi[M(\xi^{\star})]$ is called $\Phi$ -optimal. This paper uses the most popular criterion in OED theory, the criterion of $D$ -optimality. This is equivalent to minimising the volume of the confidence ellipsoid of the model parameter estimates, and so in practice it optimises the joint estimate of all the model parameters. Its criterion function is given by $\Phi_D[M(\xi)] = |M^{-1}(\xi)|$ when $|M(\xi)| \neq 0$ and 0 otherwise. Usually the determinant of the FIM is maximised, given the property that the determinant of the inverse of a matrix is the inverse of its determinant.

Furthermore, the criterion of $c$ -optimality is also considered, which allows estimating a linear combination of the parameters $c^T \theta$ with minimum variance, where $c$ is a known vector of constants. Its criterion function is given by $\Phi_c[M(\xi)] = c^T M^{-1}(\xi)c$ .

By means of the General Equivalence Theorem (GET) $^{23,24}$ , it is possible to verify the $\Phi$ -optimality of a design for those criteria based on the FIM, using the sensitivity function $\phi(x,\xi)$ . A design is optimal when $\phi(x,\xi^{\star}) \geq 0$ for all $x \in \mathcal{X}$ and $\phi(x,\xi^{\star}) = 0$ at the support points of $\xi^{\star}$ . In the case of the $D$ -optimality criterion, the sensitivity function is expressed as $\phi(x,\xi) = k - d(x,\xi)$ , where $d(x,\xi) = f^{T}(x)M^{-1}(\xi)f(x)$ is

Table 1. Sample times of the isothermal experimental designs for each temperature in the experiment carried out by Tarlak et al.16.   

<table><tr><td>T (°C)</td><td colspan="8">Sampling points (h)</td></tr><tr><td>4</td><td>0</td><td>24</td><td>60</td><td>96</td><td>144</td><td>192</td><td>240</td><td></td></tr><tr><td>12</td><td>0</td><td>24</td><td>48</td><td>72</td><td>100</td><td>144</td><td>192</td><td></td></tr><tr><td>20</td><td>0</td><td>12</td><td>24</td><td>36</td><td>48</td><td>72</td><td>96</td><td>120</td></tr><tr><td>28</td><td>0</td><td>12</td><td>24</td><td>36</td><td>48</td><td>60</td><td>72</td><td>84</td></tr></table>

Table 2. Estimation of the parameters for the Baranyi model in the isothermal experiment carried out by Tarlak et al. $^{16}$ .   

<table><tr><td>T (°C)</td><td>\( {y}_{0}\left( {\log \mathrm{{CFU}}/\mathrm{g}}\right) \)</td><td>\( {y}_{max} \) (log CFU/g)</td><td>\( {\mu }_{max}\left( {\mathrm{\;h}}^{-1}\right) \)</td><td>\( \lambda \left( \mathrm{h}\right) \)</td></tr><tr><td>4</td><td>\( {7.08} \pm  {0.06} \)</td><td>\( {8.65} \pm  {0.05} \)</td><td>\( {0.043} \pm  {0.007} \)</td><td>\( {44.1} \pm  {10.4} \)</td></tr><tr><td>12</td><td>\( {7.08} \pm  {0.06} \)</td><td>\( {10.14} \pm  {0.05} \)</td><td>\( {0.091} \pm  {0.006} \)</td><td>\( {33.2} \pm  {3.6} \)</td></tr><tr><td>20</td><td>\( {7.06} \pm  {0.12} \)</td><td>\( {10.71} \pm  {0.13} \)</td><td>\( {0.134} \pm  {0.015} \)</td><td>\( {23.5} \pm  {4.7} \)</td></tr><tr><td>28</td><td>\( {7.05} \pm  {0.07} \)</td><td>\( {10.64} \pm  {0.07} \)</td><td>\( {0.202} \pm  {0.013} \)</td><td>\( {20} \pm  {1.9} \)</td></tr></table>

the generalised variance function, and $k$ represents the number of parameters of the model. For the $c$ -optimality criterion, it is defined as $\phi(x, \xi) = c^T M^{-1}(\xi)c - (f^T(x)M^{-1}(\xi)c)^{25}$ .

The sensitivity function reflects the contribution of each design point to the variability in the estimation of the parameters, through the chosen optimality criterion. In the case of $D$ -optimality, this is captured by the generalised variance function $d(x,\xi)$ , which represents the variability associated with observing at point $x$ . Therefore, it is desirable to include in the design those points where this variability is highest, i.e., where $d(x,\xi)$ is large and thus $\phi (x,\xi)$ is low. According to the General Equivalence Theorem, a design is optimal when $\phi (x,\xi^{\star})\geq 0$ for all $x\in \mathcal{X}$ and $\phi (x,\xi^{\star}) = 0$ exactly at the support points of the optimal design. For the calculation of the optimal designs, it has been implemented in Python the Wynn-Fedorov algorithm, which is based on the GET26,27.

# Efficiency and sensitivity analysis

The $\Phi$ -efficiency of a design $\xi \in \Xi$ is a measurement that evaluates the quality of the design $\xi$ as compared to the $\Phi$ -optimal design, $\xi^{\star}$ . This efficiency takes values between 0 and 1, and is defined by the following expression:

$$
\Phi - \operatorname {E f f} (\xi | \xi^ {\star}) = \frac {\Phi [ M (\xi^ {\star}) ]}{\Phi [ M (\xi) ]}. \tag {3}
$$

It is common to calculate the efficiency of a design with respect to the optimal design, although it is also possible to determine relative efficiencies between different designs. In the case of relative efficiencies, the set of possible values the efficiency can take is $[0,\infty)$ .

The Atwood bound allows a minimum bound to be obtained for the efficiency of a design. It is used here to guarantee a minimum efficiency in cases where the Wynn-Fedorov algorithm has computational problems with convergence to the optimal design, as can occur in $c$ -optimal designs, usually singular. This bound can be expressed as

$$
\Phi \text {- E f f} (\xi | \xi^ {\star}) \geq \frac {T r [ M (\xi) \nabla \Phi (\xi) ]}{\max  _ {x \in \mathcal {X}} d (x , \xi)},
$$

where $Tr$ is the trace and $\nabla \Phi (\xi)$ is the gradient of the criterion function $\Phi$ .

Given the uncertainty in the choice of nominal values for parameters, it is useful to perform a sensitivity analysis for the design with respect to these nominal values. This analysis studies the efficiency of the design when the chosen nominal value is not the true value of the parameter. This is done by varying the nominal value within a range considered of interest and calculating the efficiency of the design in each case. When the variations in efficiency are significant, it is said that the design is sensitive to uncertainty in that parameter, while in the opposite case it is said that the design is robust.

# Dataset

As a reference to explain a standard procedure followed in predictive microbiology for the estimation of the parameters of primary and secondary models, the experiment carried out by Tarlak et al.16 is taken as a case study.

This experiment first considers four isothermal experiments at temperatures of 4, 12, 20 and $28^{\circ}\mathrm{C}$ (shown in Table 1). The results of these experiments give estimates for the kinetic parameters $y_{0}, y_{max}, \mu_{max}$ and $\lambda$ of the primary model expressed by Eq. (1) for each temperature, as shown in Table 2. Next, the estimate for the parameter $\mu_{max}$ , associated with each temperature, is taken as the observed value, to obtain the estimates for

the parameters of the secondary model ( $b = 0.0099 \pm 4.95 \times 10^{-4}$ and $T_{\min} = -17.5 \pm 1.7^{\circ}\mathrm{C}$ ) defined by Eq. (2). Finally, these models are validated by expressing them in the form of differential equations using non-isothermal experiments.

Based on this procedure, different experimentation strategies addressed through OED are provided for each of the possible scenarios.

# Results

# Optimal designs in isothermal experiments

# D-optimal designs

Firstly, to estimate precisely all the model parameters $(y_0, y_{max}, \mu_{max}, \lambda)$ , $D$ -optimal designs are given for each temperature proposed by Tarlak et al. The design space for time is considered from the beginning of the experiment (0 h) until the stationary phase of the model is reached, at which population growth no longer occurs. The parameter estimates provided by the authors for each temperature are considered as nominal values (Table 2). Table 3 shows the optimal designs obtained for each temperature, and the $D$ -efficiency of the design proposed in the work of Tarlak et al. for each temperature. To calculate these efficiencies, their designs are considered approximate, with weight $1/N$ at each observation time. The $D$ -optimal designs obtained are equally-weighted designs, with each support point corresponding to $25\%$ of the total observations. These efficiencies indicate that there is a loss of efficiency between 14 and $20\%$ compared to the obtained $D$ -optimal designs. Figure 2a shows the sensitivity functions of the $D$ -optimal designs. It is clear that the support points of the design are distributed similarly for the four cases, observing shorter distances between times the higher the temperature of the experiment. This behaviour is expected, since the higher the temperature, the faster the growth of microorganisms.

# c-optimal designs for $\mu_{max}$

Taking the $\mu_{max}$ parameter estimate as the observed value for estimating the secondary model parameters leads to ignoring its uncertainty in the second estimate. In this case, the best approach is to use an estimate of $\mu_{max}$ with minimum variance, and so $c$ -optimality should be considered, which provides designs to estimate the parameter $\mu_{max}$ with minimum variance for each temperature. Table 4 shows these $c$ -optimal designs for each temperature. It should be noted that in this case, equally-weighted designs are no longer obtained, but rather certain support points have a greater weight than others in the design. Thus, the central points of the design account for between 65 and $70\%$ of the observations to be made. This is related to the physical meaning of the kinetic parameter $\mu_{max}$ , as it defines the slope of the growth curve in the central phase, the exponential phase. A certain similarity can also be seen between the points and the weights of the various designs, and the phenomenon already mentioned for the $D$ -optimal designs, whereby the higher the temperature the shorter the time between support points, is seen again. These designs allow the parameters of the secondary model to be estimated based on the values of $\mu_{max}$ with minimal uncertainty. The third column of Table 4 gives the $c$ -efficiency of the designs proposed by the authors (Table 1) with respect to the $c$ -optimal design; that is, the goodness measure of how well they estimate the parameter $\mu_{max}$ with respect to the $c$ -optimal design. These $c$ -efficiencies, below $50\%$ in all cases, indicate that the parameter estimation of these designs entails $50\%$ more variability than that obtained with the $c$ -optimal design.

It is clear that these designs do not provide accurate individual estimations of the parameter $\mu_{max}$ . The last column of Table 4 shows the $c$ -efficiency of the $D$ -optimal designs obtained in Section "D-optimal designs", confirming that, even using these designs, the estimation of parameter $\mu_{max}$ is considerably more accurate than with those previously mentioned.

# Optimal designs controlling temperature and time

In the optimal designs calculated in the previous section, the temperatures considered are the ones fixed by the experimenters in the work of Tarlak et al.16. It is possible, however, that the temperatures chosen in the experiments also influence the estimation of the model parameters. Therefore, to accurately estimate the parameters of the primary model (function of time) and the secondary model (function of temperature), the most suitable solution is to design over both variables, time and temperature. To do this, the design is calculated

Table 3. Equally-weighted isothermal $D$ -optimal designs for estimating $y_0, y_{max}, \mu_{max}$ , and $\lambda$ for each temperature, and $D$ -efficiencies of designs of Table 1 with respect to $D$ -optimal designs.   

<table><tr><td>T (°C)</td><td colspan="4">D-optimal design</td><td>D-eff</td></tr><tr><td>4</td><td>01/4</td><td>451/4</td><td>921/4</td><td>4851/4</td><td>0.83</td></tr><tr><td>12</td><td>01/4</td><td>37.21/4</td><td>65.21/4</td><td>2801/4</td><td>0.82</td></tr><tr><td>20</td><td>01/4</td><td>27.51/4</td><td>481/4</td><td>1851/4</td><td>0.86</td></tr><tr><td>28</td><td>01/4</td><td>22.11/4</td><td>35.81/4</td><td>1221/4</td><td>0.8</td></tr></table>

![](images/f4901b32fee00476c005c243e3459ee669bad67cd5f2bc109ae1353e81ee0c2c.jpg)  
(a) $\mathrm{T} = 4^{\circ}\mathrm{C}$

![](images/cbb7671a8eafffe5d45e3a337685e761280fbb76b4ec548f093fb5f5ce811244.jpg)  
(b) $\mathrm{T} = 12^{\circ}\mathrm{C}$

![](images/5f6eeaf2ec8a092b24506546d37bca7854642d891a0a27b352853073977d3adf.jpg)  
(c) $\mathrm{T} = 20^{\circ}\mathrm{C}$

![](images/eb375e44648a6f8a682a24baf460ef9006480dc529aed8f4353ca5c3aa319adc.jpg)  
(d) $\mathrm{T} = 28^{\circ}\mathrm{C}$   
Fig. 2. Sensitivity function $\phi (x,\xi)$ for $D$ -optimal designs in Table 3.

Table 4. c-optimal designs for estimating ${\mu }_{max}$ and $c$ -efficiencies of designs of Table 1 and $D$ -optimal designs of Table 3 with respect to $c$ -optimal designs.   

<table><tr><td>T (°C)</td><td colspan="4">c-optimal design</td><td>Tarlak c-eff</td><td>D-optimal c-eff</td></tr><tr><td>4</td><td colspan="4">0 41 97.4 300 0.14 0.295 0.36 0.205</td><td>0.47</td><td>0.82</td></tr><tr><td>12</td><td colspan="4">0 34.6 67.34 200 0.145 0.33 0.345 0.165</td><td>0.44</td><td>0.82</td></tr><tr><td>20</td><td colspan="4">0 25.8 49.5 125 0.137 0.34 0.36 0.153</td><td>0.44</td><td>0.8</td></tr><tr><td>28</td><td colspan="4">0 21.15 36.97 100 0.145 0.337 0.342 0.151</td><td>0.42</td><td>0.81</td></tr></table>

for the primary model (Eq. (1)) in which the parameter $\mu_{max}$ is substituted for the secondary model (Eq. (2)). Calculating the $D$ -optimal design for this extended model provides the design that allows accurate estimation of the parameters $y_0, y_{max}, \lambda, b$ and $T_{min}$ , jointly. In this way, not only the times but also the temperatures at which the experiment should be carried out are obtained, thus eliminating the constraint of having to experiment at the fixed temperatures of 4, 12, 20 and $28^{\circ}\mathrm{C}$ . The design space considered for temperature is $[4^{\circ}\mathrm{C}, 28^{\circ}\mathrm{C}]$ .

Table 5. Nominal values for the parameters in the Baranyi primary model and Ratkowsky secondary model, for $D$ - and $c$ -optimal desings controlling temperature and time.   

<table><tr><td>Parameter</td><td>\( {y}_{0}\left( {\log \mathrm{{CFU}}/\mathrm{g}}\right) \)</td><td>\( {y}_{max} \) (log CFU/g)</td><td>\( \lambda \left( \mathrm{h}\right) \)</td><td>\( b \)</td><td>\( {T}_{min}\left( {{}^{ \circ  }\mathrm{C}}\right) \)</td></tr><tr><td>Nominal value</td><td>7.07</td><td>10.03</td><td>30.2</td><td>0.0099</td><td>-17.5</td></tr></table>

![](images/3591992022ed33d5a71b99d3e42a8fefddf5a75637e61bb156c42f49b7b51c29.jpg)  
Fig. 3. Opposite of the sensitivity function, $-\phi (x,\xi)$ , of the isothermal $D$ -optimal design in temperature $(T)$ and time $(t),\xi_T^*$ . Red marks stand for the optimal design support points.

# D-optimal design

In order to calculate the $D$ -optimal isothermal design in temperature and time, we take as nominal values of the primary model parameters the mean of the estimates provided by Tarlak et al. For the parameters of the secondary model, $b$ and $T_{min}$ , the nominal values taken are the estimates provided in that work. These nominal values are provided in Table 5.

Figure 3 shows, for ease of visualisation, the opposite of the $D$ -optimal design sensitivity function where the maxima, marked in red, correspond to the support points of the design. This design leaves the temperature of the first point to the experimenter's choice, since the maximum is reached for time 0 at any temperature. In the same way, the last support point of the design could be freely chosen from those that make up the flat surface that extends to the end of the experimentation time, that is, the time until which it would be necessary to observe in order to make the final observation. Considering that the optimal cost option is to stop experimenting as soon as possible, the optimal lengths of the experiments are calculated for the full temperature range $(4 - 28^{\circ}\mathrm{C})$ for which optimality is achieved in the design. The relationship between the temperature at which the experiment is to be performed and the final experimental time is then adjusted, using these values, via the function $t_f(T) = 744.7 - 186.8\ln (T)$ . This relationship also explains the final experimental time of the experiment for the isothermal $D$ -optimal designs in Table 3. Thus, the $D$ -optimal design obtained is

$$
\xi_ {T} ^ {\star} = \left\{ \begin{array}{c c c c c} (T, 0) & (4, 8 7. 8 8) & (2 8, 3 1. 1 7) & (2 8, 4 3. 7 5) & (T, t _ {f} (T)) \\ 0. 2 & 0. 2 & 0. 2 & 0. 2 & 0. 2 \end{array} \right\}.
$$

Note that this design could be applied when performing only two isothermal experiments, one at $4^{\circ}\mathrm{C}$ and the other at $28^{\circ}\mathrm{C}$ . Since at $0\mathrm{h}$ it would be possible to experiment at any temperature, either $4^{\circ}\mathrm{C}$ , or $28^{\circ}\mathrm{C}$ could be chosen. For the final experimental point, if the temperature is chosen to be $4^{\circ}\mathrm{C}$ , the final experimental time

would be $t_f(4) = 485.74 \, \text{h}$ , while if the decision is to experiment at $28^{\circ}\text{C}$ , it would be $t_f(28) = 122.24 \, \text{h}$ . Thus, for example, if the cost of increasing the temperature were high, the choice could be made to carry out three independent observations at $4^{\circ}\text{C}$ at $0 \, \text{h}$ , $87.88 \, \text{h}$ and $t_f(4) = 485.74 \, \text{h}$ and two independent observations at $28^{\circ}\text{C}$ , at $31.17 \, \text{h}$ and $43.75 \, \text{h}$ . While if the time cost is higher, then observations could be made at $4^{\circ}\text{C}$ at two time points, $0 \, \text{h}$ and $87.88 \, \text{h}$ , and at $28^{\circ}\text{C}$ at three points $31.17 \, \text{h}$ , $43.75 \, \text{h}$ and $t_f(28) = 122.24 \, \text{h}$ . Any of the above combinations maintains the optimality of the design, that is, it optimises precision in the joint estimation of all parameters.

For the purposes of making a comparison, the Tarlak design in two variables is considered to be the union of the four designs that they propose at each of the temperatures (Table 1). Thus, each experimental point has an associated weight of $1/30$ . The $D$ -efficiency of this design with respect to $\xi_T^{\star}$ is 0.58. In the case of the joint $D$ -optimal design, from the union of the four designs described in Table 3, its $D$ -efficiency with respect to $\xi_T^{\star}$ is 0.65. The efficiencies indicate that the designs applied previously, with the imposition of the fixed temperatures, are rather limited when it comes to accurately estimating the parameters of both models together.

# Sensitivity analysis

Since the nominal values of the primary model parameters, $y_0$ , $y_{max}$ and $\lambda$ , have been taken as the mean of the estimates of these parameters obtained by Tarlak et al. (Table 2), it is of interest to study the sensitivity of the $D$ -optimal design $\xi_T^*$ to the range of values of the estimates of these parameters. To carry out this analysis, the efficiency of the obtained $D$ -optimal design, $\xi_T^*$ , is calculated with respect to the $D$ -optimal design for another nominal value of this parameter using Eq. (3). Figure 4 provides a graphical representation of the sensitivity analysis. The red line indicates the maximum achievable efficiency, which is equal to 1. For this reason, the optimal design achieves maximum efficiency for the initial nominal value (marked by the vertical blue dashed line).

![](images/d700437fa61704ab3085809ba9192348b80d10a6615e8bcb59054d028790e172.jpg)  
(a)

![](images/e03bd34af3ab02ec1dff1643093a014d96582a55b31d17df0d2e93d0bf0befc3.jpg)  
(b)

![](images/b901d043a1391a59c26fd8042349a080b98a14357e0b4b198c8375b352e34a31.jpg)  
(c)   
Fig. 4. $D$ -efficiencies for the sensitivity analysis of $\xi_T^\star$ with respect to the nominal values of the primary model parameters $y_0$ (a), $y_{max}$ (b) and $\lambda$ (c).

line). As shown in Fig. 4, this design undergoes a greater loss of efficiency for variations in the nominal value of the parameter $\lambda$ , and is more pronounced in the case of underestimation of this parameter, while it behaves robustly for the range of estimates of the parameters $y_{0}$ and $y_{max}$ . As a solution to the loss of efficiency with respect to the uncertainty in the nominal values, Muñoz del Río et al.[28] describe a methodology through which the optimal design is made robust.

# Analysis of the relationship between temperature and final experimental time

As shown in Section "D-optimal design", $\xi_T^{\star}$ has a support point where the experiment time depends on the temperature at which the experiment is being carried out. As shown in the results, as the temperature increases, the final experimental time decreases. Furthermore, this relationship between final experimental time and temperature has been adjusted using a logarithmic model. It seems logical that for cost-saving reasons the experimenter would therefore seek to shorten the experiment as much as possible. Therefore, based on the $\xi_T^{\star}$ design, an efficiency analysis was carried out to determine the final experimental times that lead to designs with high efficiency, and so can lead to greater time savings. Figure 5a shows the behaviour of the relationship between temperature and final experimental time for both the $\xi_T^{\star}$ design and for designs with $99\%$ , $97\%$ and $95\%$ efficiency. It can be seen that assuming a $1\%$ efficiency loss already significantly reduces the final experimental times with a time saving of between 48 and $58\%$ . Table 6 also shows the adjustments to these relationships (represented in Fig. 5b) along with the RMSE value and the relative savings in experiment time. It should be noted that the best adjustments found after considering different options, such as polynomial and exponential functions, are shown.

# c-optimal design for $b$ and $T_{min}$

Although the solution proposed in Section "c-optimal designs for $\mu_{max}$ " represents a significant improvement when adjusting the parameters of the secondary model, a design solely intended to estimate these parameters solves the problem of avoiding the uncertainty associated with the estimation of the parameter $\mu_{max}$ when it is taken as an observed value. The $c$ -optimal design, obtained using the nominal values referenced in Table 5, of both parameters simultaneously is proposed for this purpose

$$
\xi_ {b, T _ {m i n}} ^ {\star} = \left\{ \begin{array}{c c c c c} (T, 0) & (4, 1 1 1. 5) & (2 6. 3, 6 0. 7) & (2 8, 4 4. 4) & (2 8, 1 6 0) \\ 0. 1 8 8 & 0. 2 8 7 & 0. 3 2 & 0. 1 9 6 & 0. 0 0 3 8 \end{array} \right\}.
$$

The $c$ -efficiency of the $D$ -optimal design, $\xi_{T}^{\star}$ , with respect to $\xi_{b,T_{min}}^{\star}$ is 0.015, indicating very poor precision in estimating the secondary model parameters with the design intended for accurate estimation of all parameters together. The option of calculating the $c$ -optimal for $b$ and $T_{min}$ separately was also explored. In the latter case, the design is the same as the joint $c$ -optimal design for $b$ and $T_{min}$ . In the case of the $c$ -optimal design for estimating parameter $b$ , its $c$ -efficiency with respect to the $c$ -optimal design for both parameters, $\xi_{b,T_{min}}^{\star}$ , is 0.41, so it does not represent a direct solution to the problem.

# Discussion

This study addresses the experimental procedure used in predictive microbiology for estimating model parameters from the OED perspective. The Baranyi model is considered as the primary model, and the Ratkowsky square-root model as the secondary model applied to the case study set out in $^{16}$ . Firstly, considering the isothermal experiments with the temperatures fixed and the objective being to estimate all the parameters of the primary model, the $D$ -optimal design is provided for each temperature. The $D$ -efficiency (Table 3) of the designs used in practice to estimate these parameters shows a loss of efficiency of around $20\%$ compared to the optimal ones, which results in lower precision in the joint estimation of the parameters. This loss in $D$ -efficiency results, in practical terms, in a larger volume of the confidence ellipsoid for the model parameter estimators. Consequently, Tarlak's designs imply wider confidence intervals, less precise predictions than optimal designs. On the other side, if the optimal designs are used approximately $20\%$ fewer experimental replicates are needed to achieve the same estimation accuracy, leading to a significant reduction in experimental costs. In predictive microbiology, the estimation of the parameters of the secondary model is carried out by fitting the values obtained from the estimation of the parameter $\mu_{max}$ in the previous step for each temperature. This fitting assumes the estimates of a parameter to be observed values, which is associated with an estimation error that is not considered. This paper proposes the use of the $c$ -optimal design to obtain an estimate with minimum variance of the parameter $\mu_{max}$ . In this way the fitting is made on a value with lower associated uncertainty. The results of the $c$ -efficiency (Table 4) of these designs compared to those used in practice show a reduction of more than $50\%$ in the number of required observations.

Now, in order to provide fair comparisons, the temperatures at which these experiments are designed are those taken from the study with which the results are compared. However, OED allows for the precise estimation of all parameters in a direct manner by designing in two variables, that is, providing not only the times but also the temperatures at which the experiment should be carried out. If the kinetic parameter $(\mu_{max})$ is replaced in the primary model by the secondary model, it provides a extended model in two variables, time and temperature, with all the parameters of interest. The $D$ -optimal design in two variables, $\xi_T^*$ , results in a $42\%$ reduction in the number of observations with respect to the designs used in practice. These reductions not only improve the statistical quality of the parameter estimates but also lead to significant savings in time, cost, and laboratory resources, making the experimental process more efficient and feasible, especially in industrial or regulatory settings. Since this optimal design depends on the choice of initial values for the parameters, a sensitivity analysis of the design is carried out against uncertainty in these values. This analysis shows that the design is robust for all parameters except $\lambda$ . To make the design more robust, the methodology developed by Muñoz del Río et

![](images/bc87c26887fe53c46fc1d77137e41317d674379663fc8a21bf34e6a56e8153f3.jpg)  
(a)

![](images/0cee53ac5652fff61b4579d489f5fe36086e1890c3014b699592c2dbdcf05a8b.jpg)  
(b)   
Fig. 5. Final time-saving curves of the experiment ensuring minimum efficiency. (a) Real temperature-time values obtained for each minimum guaranteed efficiency. (b) Mathematical function of final experimental time with respect to temperature expressed in Table 6.

al.[28] could be applied, in which points are added to the support of the optimal design to minimise its loss of efficiency with respect to the uncertainty in the selected parameter(s). This methodology is based on the idea of the maximin criterion with a previous step, which guarantees computational savings, in which the candidate points to enter the design are preselected.

Table 6. Relationship between temperature and final experimental time based on efficiency. First column: minimum guaranteed efficiency. Second column: mathematical expressions of final experimental time as a function of temperature. Third column: Root Mean Square Error (RMSE) associated with each function. Fourth and fifth column: minimum and maximum relative time saving with respect to the optimal experimental design $\xi_T^{\star}$ .   

<table><tr><td>Minimum efficiency (%)</td><td>tf(T)</td><td>RMSE</td><td>Minimum saving (%)</td><td>Maximum saving (%)</td></tr><tr><td>99</td><td>297.8 – 69.8 ln(T)</td><td>1.55</td><td>48.5</td><td>58.6</td></tr><tr><td>97</td><td>255.7 – 58.72 ln(T)</td><td>1.62</td><td>52.9</td><td>64</td></tr><tr><td>95</td><td>236.9 – 53.88 ln(T)</td><td>2.01</td><td>54.5</td><td>66.7</td></tr></table>

Two-variable $D$ -optimal design leaves the experimenter to choose two of the observation points, the initial and final points. For the initial point $(0\mathrm{h})$ , the experimenter can choose the temperature at which the sample is taken. For the final point, due to the construction of the design, it can be observed that there is a relationship between the temperature at which the experiment is carried out and its final experimental time. In order to save costs in the experiments, different reductions in the final experimental time of the experiment are proposed (Fig. 5), ensuring a minimum efficiency of the resulting design. These reductions show a minimum saving of $48\%$ in time with respect to the optimal time, with minimal losses in efficiency (between 1 and $5\%$ ). In addition, these relationships between temperature and final experimental time are expressed mathematically for various efficiencies (Table 6). This is of interest because the experimenter, knowing the relationship of costs of the experiment relative to time or temperature, can choose between waiting longer and experimenting at a lower temperature, or shortening the time of the experiment by increasing the temperature of the final observation.

Finally, in the case where the goal of the study is only to estimate the parameters of the secondary model, the $c$ -optimal design of both parameters in two variables is proposed, $\xi_{b,T_{min}}^{\star}$ . The $c$ -efficiency of the previous $D$ -optimal design, $\xi_T^\star$ , with respect to this one is $1.5\%$ , that is, when the only concern is to estimate these two parameters, $D$ -optimal design is not very efficient and a design intended solely for this estimation is necessary.

The methodology presented in this work focuses on the construction of approximate optimal designs, which provide the values of the controllable variables where observations should be taken, along with the proportion of replicates at each value. In practical terms, the efficiency of a design reflects the quality of parameter estimation when the total number of observations is fixed. Therefore, it quantifies the gain in estimation accuracy achieved by observing at certain points versus others. For example, if a design has $50\%$ efficiency relative to the optimal design, this means that the optimal design can achieve the same level of estimation precision using only half the number of observations. This translates directly into savings in experimental effort and cost. However, in cases where experiments have already been conducted, it is still possible to apply this framework to evaluate the quality of the existing design. When the optimal design is known, comparing it with the current design allows one to quantify potential gains in efficiency and estimate how many observations could have been saved without compromising precision. Additionally, when the optimal design is not available, tools such as the Atwood's bound can provide a lower bound on the efficiency of a given design. Moreover, methodologies such as sequential or adaptive design can be employed starting from existing designs to identify new observation points that incrementally guide the experiment towards optimality. These approaches offer a practical path for improving parameter estimation even after initial experimentation has been performed.

As future work, it would be of great interest to carry out experiments based on the proposed optimal designs and estimate the model parameters using the resulting data. This would allow an empirical evaluation of the expected improvements in parameter estimation precision, for example by comparing the width of the confidence intervals with those obtained using non-optimal designs.

# Data availability

The data supporting the findings of this study are derived from previously published research. Specifically, the data were obtained from the study by Tarlak et al., published in Food Research International, and are available at the following link: https://www.sciencedirect.com/science/article/abs/pii/S0963996919307987 with DOI http://doi.org/10.1016/j.foodres.2019.108912. Additionally, the relevant data are provided within our manuscript.

Received: 16 May 2025; Accepted: 11 August 2025

Published online: 20 August 2025

# References

1. McMeekin, T. et al. Predictive microbiology: Past, present and future. Model. Microorgan. Food 1, 7-11 (2007).   
2. Whiting, R. C. Microbial modeling in foods. Crit. Rev. Food Sci. Nutr. 35, 467-494 (1995).   
3. Dolan, K. D. & Mishra, D. K. Parameter estimation in food science. Annu. Rev. Food Sci. Technol. 4, 401-422 (2013).   
4. Vilas, C., Arias-Méndez, A., García, M. R., Alonso, A. A. & Balsa-Canto, E. Toward predictive food process models: A protocol for parameter estimation. Crit. Rev. Food Sci. Nutr. 58, 436-449 (2018).   
5. Versyck, K. J., Bernaerts, K., Geeraerd, A. H. & Van Impe, J. F. Introducing optimal experimental design in predictive modeling: A motivating example. Int. J. Food Microbiol. 51, 39-51 (1999).   
6. Bernaerts, K., Versyck, K. J. & Van Impe, J. F. On the design of optimal dynamic experiments for parameter estimation of a Ratkowsky-type growth kinetics at suboptimal temperatures. Int. J. Food Microbiol. 54, 27-38 (2000).

7. Bernaerts, K., Servaes, R. D., Kooyman, S., Versyck, K. J. & Van Impe, J. F. Optimal temperature input design for estimation of the square root model parameters: Parameter accuracy and model validity restrictions. Int. J. Food Microbiol. 73, 145-157 (2002).   
8. Grijspeerdt, K. & De Reu, K. Practical application of dynamic temperature profiles to estimate the parameters of the square root model. Int. J. Food Microbiol. 101, 83-92 (2005).   
9. Longhi, D. A. et al. Optimal experimental design for improving the estimation of growth parameters of Lactobacillus viridescens from data under non-isothermal conditions. Int. J. Food Microbiol. 240, 57-62 (2017).   
10. Longhi, D. A. et al. Optimal experimental design to model spoilage bacteria growth in vacuum-packaged ham. J. Food Eng. 216, 20-26 (2018).   
11. Gil, M. M., Miller, F. A., Silva, C. L. & Brandão, T. R. Application of optimal experimental design concept to improve the estimation of model parameters in microbial thermal inactivation kinetics. J. Food Eng. 134, 59-66 (2014).   
12. Penalver-Soto, J.L., Garre, A., Esnoz, A., Fernández, P.S. & Egea, J.A. Guidelines for the design of (optimal) isothermal inactivation experiments. Food Res. Int. 126, 108714 (2019).   
13. Braissant, O., Wirz, D., Gopfert, B. & Daniels, A. U. Use of isothermal microcalorimetry to monitor microbial activities. FEMS Microbiol. Lett. 303, 1-8 (2010).   
14. Gil, M. M., Miller, F. A., Brandão, T. R. & Silva, C. L. M. On the use of the gompertz model to predict microbial thermal inactivation under isothermal and non-isothermal conditions. Food Eng. Rev. 3, 17-25 (2011).   
15. da Silva, D. C. et al. Mathematical modelling and validation of Salmonella enterica growth in sushi exposed to different time-temperature scenarios found in real sushi establishments. Food Res. Int. 136, 109609 (2020).   
16. Tarlak, F., Ozdemir, M. & Melikoglu, M. Predictive modelling for the growth kinetics of Pseudomonas spp. on button mushroom (Agaricus bisporus) under isothermal and non-isothermal conditions. Food Res. Int. 130, 108912 (2020).   
17. Juneja, V. K. et al. Predictive model for growth of Clostridium botulinum from spores during cooling of cooked ground chicken. Food Res. Int. 149, 110695 (2021).   
18. Baranyi, J. & Roberts, T. A. A dynamic approach to predicting bacterial growth in food. Int. J. Food Microbiol. 23, 277-294 (1994).   
19. Ratkowsky, D. A., Olley, J., McMeekin, T. & Ball, A. Relationship between temperature and growth rate of bacterial cultures. J. Bacteriol. 149, 1-5 (1982).   
20. Ratkowsky, D., Lowry, R., McMeekin, T., Stokes, A. & Chandler, R. Model for bacterial culture growth rate throughout the entire biokinetic temperature range. J. Bacteriol. 154, 1222-1226 (1983).   
21. Pukelsheim, F. & Rieder, S. Efficient rounding of approximate designs. Biometrika 79, 763-770 (1992).   
22. Atkinson, A., Donev, A. & Tobias, R. Optimum Experimental Designs, with SAS, vol. 34 (OUP, 2007).   
23. Kiefer, J. & Wolfowitz, J. The equivalence of two extremum problems. Can. J. Math. 12, 363-366 (1960).   
24. White, L. V. An extension of the general equivalence theorem to nonlinear models. Biometrika 60, 345-348 (1973).   
25. López-Fidalgo, J. Optimal experimental design. Lect. Notes Stat. 226 (2023).   
26. Wynn, H. P. Results in the theory and construction of D-optimum experimental designs. J. Roy. Stat. Soc. Ser. B (Methodol.) 34, 133-147 (1972).   
27. Fedorov, V. V. Theory of optimal experiments (Elsevier, 2013).   
28. Muñoz del Río, A., Casero-Alonso, V. & Amo-Salas, M. A new methodology to robustify an experimental design: Application to the baranyi model. Chemom. Intell. Lab. Syst. 247, 105104 (2024).

# Acknowledgements

The authors would like to thank the editor and the reviewers for their careful reviews and helpful comments that improved the quality of this paper. This work was supported by Ministerio de Ciencia e Innovacion [Grant Number PID2020-113443RB-C21], by Junta de Comunidades de Castilla-La Mancha through Fondo Europeo de Desarrollo Regional, Spain [Grant Number SBPLY/21/180501/000126] and by Universidad de Castilla-La Mancha, Plan Propio co-funded by FEDER [Grant Number 2022-GRIN-34288].

# Author contributions

All authors are responsible for the conceptualization and design of the study, data collection, writing, reviewing, and editing of the manuscript. A. M. is responsible for Python programming and calculations.

# Declarations

# Competing interests

The authors declare no competing interests.

# Additional information

Correspondence and requests for materials should be addressed to A.M.d.R.

Reprints and permissions information is available at www.nature.com/reprints.

Publisher's note Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional affiliations.

Open Access This article is licensed under a Creative Commons Attribution 4.0 International License, which permits use, sharing, adaptation, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if changes were made. The images or other third party material in this article are included in the article's Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article's Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http://creativecommons.org/licenses/by/4.0/.

© The Author(s) 2025 




python citation_graph_builder_v2.py \
  "./output/A Study on the Optimal Design of Isothermal Experiments in Predictive Microbiology/vlm/A Study on the Optimal Design of Isothermal Experiments in Predictive Microbiology_content_list_v2.json" \
  --claude-key sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH \
  --skip-s2 \
  --ref-abstracts-json "./output/A Study on the Optimal Design of Isothermal Experiments in Predictive Microbiology/vlm/A Study on the Optimal Design of Isothermal Experiments in Predictive Microbiology_content_list_v2_citation_graph.json" \
  --out "./output/A Study on the Optimal Design of Isothermal Experiments in Predictive Microbiology/vlm/A Study on the Optimal Design of Isothermal Experiments in Predictive Microbiology_content_list_v2_citation_graph_v2_classified.json"