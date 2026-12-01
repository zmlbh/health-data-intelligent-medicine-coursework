# 数据说明

## wdbc.csv（真实公开数据，默认）

Breast Cancer Wisconsin (Diagnostic)，由 sklearn 内置版本导出：569 条乳腺肿块细针穿刺图像的细胞核特征记录，30 个连续特征，恶性 212 条、良性 357 条。一行是一份样本，不是一个细胞。表中没有患者分组或中心字段。

- `sample_id`：课程生成的编号，不作为特征。
- `malignant`：1 = 恶性（与 sklearn 原标签方向相反）。
- `split`：seed=1111 的分层 70/30 训练/验证划分（398 / 171）。
- 其余 30 列（`mean_*`、`*_error`、`worst_*`）为特征，定义见 sklearn 数据说明。

来源：https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic （DOI 10.24432/C5DW2B，CC BY 4.0；Wolberg、Street、Mangasarian）。sklearn 加载说明：https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_breast_cancer.html 。

本讲只使用 `wdbc.csv`。训练集内部用于交叉验证和选择正则化参数，固定验证集在参数确定后评价一次。CSV 已随仓库提供，运行实验不需要联网。
