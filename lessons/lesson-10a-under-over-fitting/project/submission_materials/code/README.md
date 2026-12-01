# 结果与图的代码

- `../../scripts/run_experiments.py`：E1—E7实验主脚本，读取`../../data/`；
- `make_teaching_figures.py`：读取`../results/E*.csv`，绘制图4—图8；
- `make_paper_figures.py`：读取公开数据和实验结果，生成早期综合图及模型比较表；外部排版检查模块为可选项；
- `build_final_paper.py`：读取`../results/`与`../figures/`，生成可编辑论文Word到`../generated/`。

最小复现优先使用实验主脚本与`make_teaching_figures.py`。论文构建还需要`python-docx`，课件重建还需要`python-pptx`。
