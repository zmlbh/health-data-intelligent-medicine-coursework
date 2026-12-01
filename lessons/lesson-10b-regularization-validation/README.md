# 第10讲b：过拟合的对抗：正则化与验证策略

本讲承接第10讲a，研究如何通过限制模型复杂度和改进验证流程来减少过拟合。

## 学习目标

- 理解L1、L2正则化和模型复杂度之间的关系；
- 区分训练集、验证集和最终测试集的作用；
- 使用交叉验证选择超参数，并避免重复使用测试集；
- 比较正则化强度、模型性能和结果稳定性。

## 目录

```text
project/
├── README.md
├── experiment-design.md
├── data/
├── scripts/
├── slides/
└── submission_materials/
ai-records/
└── README.md
assignment/
└── README.md
```

本目录包含WDBC数据、可运行的L1/L2正则化对照代码、实验结果、曲线和作业题。第10讲b的专属原始PPT尚未出现在提供的本地材料中，`project/slides/`内说明了这一情况。

运行方式：进入`project/`后执行`python scripts/run_regularization.py`。脚本只用WDBC文件中固定的398条训练记录做重复交叉验证和参数选择，最后对171条验证记录评价一次。
