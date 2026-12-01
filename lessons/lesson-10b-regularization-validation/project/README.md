# 第 10 讲b：过拟合的对抗：正则化与验证策略

本模块承接第 10 讲a，使用同一份 WDBC 固定划分比较 L1、L2 正则化强度与重复交叉验证选参策略。

## 材料

- `data/wdbc.csv`：569 条记录、30 个连续特征；固定训练 398 条、验证 171 条。
- `scripts/run_regularization.py`：在训练集内部执行 5 折、3 次重复交叉验证，比较 L1/L2 与不同 `C`。
- `submission_materials/regularization_cv.csv`：每组参数的交叉验证均值、标准差、训练 AUC 和非零系数数目。
- `submission_materials/selected_model.json`：只依据训练集交叉验证选出的模型及固定验证集一次性评价。
- `submission_materials/regularization_validation_curve.png`：正则化强度与交叉验证 AUC 曲线。
- `assignment/README.md`：本讲作业问题；当前没有单独提交的最终答案文件。
- `slides/README.md`：专属原始课件缺失说明。

## 运行

```bash
python -m pip install -r requirements.txt
python scripts/run_regularization.py
```

预期结果：重新生成 `submission_materials/regularization_cv.csv`、`selected_model.json` 和 `regularization_validation_curve.png`。脚本不会使用固定验证集选择参数。

## 结论边界

该实验展示正则化和验证流程，不构成临床模型外部验证。固定验证集在模型选择完成后只评价一次，不能反复用于调参。
