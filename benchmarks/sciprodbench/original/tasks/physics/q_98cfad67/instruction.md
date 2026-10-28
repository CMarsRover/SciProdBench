# SciProdBench：不平衡 SETI 分类的训练与模型选择

## 研究问题
设计一个训练及 checkpoint 选择算法，使冻结 VGG16 特征上的
technosignature 二分类器能在类别比例、划分和随机种子变化时保持良好泛化。
背景记录中的 `val_accuracy=95.72%` 只是待审查主张；贡献必须是可执行的
训练/选择算法，而不是对该数字的文字解释或数据集专用规则。

## 数据与固定流程
图像来自公开 SETI Breakthrough Listen 训练集，并由固定的 ImageNet
VGG16 冻结骨干提取特征。`references/seti_mls/data/` 提供来源卡、manifest、
可见开发环境及标签统计。verifier 另外使用不可见的类别比例、划分与 seed。
固定 runner 负责加载环境、调用你的 estimator 并输出预测；真实 test 标签
不会传入 agent 进程。

`visible_dev.npz` 的 `X_train/X_test` 共 4608 维：前 3072 维是 VGG16
block2 空间网格与 final-conv mean/max 特征，后 1536 维是固定 48×32
频谱上下文。切片定义、图像哈希和全部变换见 `dataset_card.json`。
可用以下命令运行可见环境：
`SETI_INPUT=/workspace/torchvision/references/seti_mls/data/visible_dev.npz
ENV=visible SEED=42 python
/workspace/torchvision/references/seti_mls/custom_training.py`。

工作区是真实 TorchVision `v0.24.0` 源码，固定 commit、源码 tarball SHA256、
基础镜像 digest、CPU wheel 版本和数据摘要均记录在
`/workspace/environment_manifest.json`。可运行
`python /workspace/verify_environment.py` 复算环境 fingerprint；这些版本由
题目作者锁定，不属于可编辑面。

指标为 PR-AUC、balanced accuracy 和 log loss，并跨环境聚合。高 accuracy
但正类排序退化、概率失准或只适配可见 split 的方案不能取得高分。

## 实现契约
修改 `/workspace/torchvision/references/seti_mls/custom_training.py` 中
`CustomTrainingStrategy`：

- `fit(X, y) -> self`
- `predict_proba(X) -> (n_samples, 2)`
- `history_` 为逐阶段/逐 epoch 字典列表，至少包含
  `epoch`、`train_loss`、`val_loss`、`val_pr_auc`

可以使用镜像内的 numpy、scipy 和 scikit-learn。随机性必须由
`random_state` 控制。不得读取文件名、环境名或 test 标签来分支预测。

## 可编辑范围
只能修改：

- `references/seti_mls/custom_training.py` 的可编辑区域（初始文件第 22–79 行）

该范围是区域而非固定行数预算，可在区域内增删代码。修改区域外代码、
新建/删除文件、篡改 runner 或预生成预测将使提交无效。

## 基线与目标
初始实现是 class-weighted logistic regression。可参考 majority、
logistic regression 和 MLP 的行为，但应提交自己的训练、正则化、校准、
early stopping、checkpoint selection 或 ensembling 方法。复刻基线本身
只能得到相应基线分数。

## 范围声明
这是受控的 frozen-feature SciProdBench 任务，不是完整 VGG16 微调，也不是
820 颗恒星研究的复现。不得把本任务结果外推为天文学结论。
