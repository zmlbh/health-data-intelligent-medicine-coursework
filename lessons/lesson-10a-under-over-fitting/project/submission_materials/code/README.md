# 结果与图的代码

- `../../scripts/run_experiments.py`：E1—E7实验主脚本，读取`../../data/`；
- `make_teaching_figures.py`：读取`../results/E*.csv`，绘制图4—图8；
- `make_paper_figures.py`：早期综合图的历史脚本，依赖作者机器上的`nature-figure`排版辅助模块，保留用于追溯；
- `build_final_paper.py`：论文Word的历史构建脚本，依赖原工作目录中的图和结果，保留用于追溯。

可移植复现优先使用实验主脚本与`make_teaching_figures.py`。历史脚本不应被当作已经通过独立环境验证的一键构建命令。
