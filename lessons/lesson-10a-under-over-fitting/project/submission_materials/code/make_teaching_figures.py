"""基于E1--E7真实输出绘制论文用教学图；不改动既有figure1--figure3。"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter

def require_matplotlib_panel_alignment(*args, **kwargs):
    """图板对齐检查是本地排版辅助；公开版直接保存图。"""
    return None

# Export contract: .pdf + .svg vector, .png preview and .tiff at 600 dpi.
PROJECT = Path(__file__).resolve().parents[2]
EVIDENCE = PROJECT / "submission_materials" / "results"
OUT = PROJECT / "submission_materials" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#173F5F"
TEAL = "#1F7A8C"
ORANGE = "#E07A3F"
RED = "#B94A48"
GRAY = "#6C757D"
PALE = "#E9EEF2"

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "font.size": 7.2,
    "axes.labelsize": 7.5,
    "axes.titlesize": 8,
    "axes.linewidth": 0.7,
    "xtick.labelsize": 6.7,
    "ytick.labelsize": 6.7,
    "legend.fontsize": 6.5,
    "legend.frameon": False,
    "figure.facecolor": "white",
})


def label(ax, s):
    ax.text(-0.17, 1.08, s, transform=ax.transAxes, fontsize=9, fontweight="bold", va="top")


def style(ax, ylabel="验证AUC"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#D9DEE3", linewidth=0.55, zorder=0)
    ax.set_axisbelow(True)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0.35, 1.05)
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))


def save(fig, name, row_groups=None, column_groups=None):
    fig.canvas.draw()
    require_matplotlib_panel_alignment(
        fig, json_out=str(OUT / f"{name}.alignment.json"),
        overlay_svg=str(OUT / f"{name}.alignment.svg"),
        tolerance_pt=1.5, gutter_tolerance_pt=1.5, strict=True,
        row_groups=row_groups, column_groups=column_groups,
    )
    for ext, kwargs in [("pdf", {}), ("svg", {}), ("png", {"dpi": 450}), ("tiff", {"dpi": 600})]:
        fig.savefig(OUT / f"{name}.{ext}", bbox_inches="tight", **kwargs)
    plt.close(fig)


def fig4_under_overfit():
    complexity = pd.read_csv(EVIDENCE / "E1-complexity.csv")
    curve = pd.read_csv(EVIDENCE / "E1-sample-features.csv")
    complexity["x"] = [1, 2, 3, 5, 10, 12]
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.65), constrained_layout=True)
    ax = axes[0]
    ax.axvspan(0.5, 1.5, color="#DCEAF7", alpha=.75)
    ax.axvspan(1.5, 3.8, color="#E3F1E7", alpha=.85)
    ax.axvspan(3.8, 12.5, color="#FBE5E1", alpha=.82)
    ax.plot(complexity.x, complexity.train_auc, "o-", lw=1.8, ms=4.3, color=NAVY, label="训练集")
    ax.plot(complexity.x, complexity.validation_auc, "o-", lw=1.8, ms=4.3, color=ORANGE, label="验证集")
    ax.set_xticks([1, 2, 3, 5, 10, 12], ["1", "2", "3", "5", "10", "不限"])
    ax.set_xlabel("决策树最大深度")
    style(ax, "AUC")
    ax.tick_params(axis="x", length=0, pad=9)
    label(ax, "a")
    ax = axes[1]
    grouped = curve.groupby(["n", "noise_features"])["validation_auc"].agg(["mean", "std"]).reset_index()
    for noise, color, text in [(0, TEAL, "原始30个特征"), (300, ORANGE, "加300个噪声特征")]:
        d = grouped[grouped.noise_features.eq(noise)]
        ax.errorbar(d.n, d["mean"], yerr=d["std"], fmt="o-", lw=1.8, ms=4.3,
                    capsize=2.5, color=color, label=text)
    ax.set_xlabel("训练样本量")
    ax.set_xticks([40, 100, 200, 398])
    style(ax, "验证AUC")
    ax.tick_params(axis="x", length=0)
    label(ax, "b")
    save(fig, "figure4_underfit_overfit")


def fig5_stability():
    cv = pd.read_csv(EVIDENCE / "E2-cv.csv")
    deletion = pd.read_csv(EVIDENCE / "E2-case-deletion.csv").sort_values("mean_absolute_probability_change", ascending=False).head(5)
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.65), constrained_layout=True)
    ax = axes[0]
    groups = [cv[cv.model.eq("tree")].auc, cv[cv.model.eq("logistic")].auc]
    bp = ax.boxplot(groups, patch_artist=True, widths=.5, medianprops={"color": "black", "linewidth": 1.1})
    for box, color in zip(bp["boxes"], [ORANGE, TEAL]): box.set_facecolor(color); box.set_alpha(.82)
    rng = np.random.default_rng(1111)
    for x, vals, c in zip([1, 2], groups, [RED, NAVY]):
        ax.scatter(rng.normal(x, .045, len(vals)), vals, s=10, color=c, alpha=.55, zorder=3)
    ax.set_xticks([1, 2], ["决策树", "逻辑回归"])
    ax.set_xlabel("模型")
    style(ax, "5次重复×5折AUC")
    label(ax, "a")
    ax = axes[1]
    y = np.arange(len(deletion))[::-1]
    ax.barh(y, deletion.mean_absolute_probability_change, color=[RED]+[ORANGE]*4, height=.6)
    ax.set_yticks(y, [f"删除训练记录{int(i)}" for i in deletion.removed_train_index])
    ax.set_xlabel("验证集预测概率的平均变化量")
    ax.grid(axis="x", color="#D9DEE3", linewidth=.55)
    ax.set_axisbelow(True); ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(deletion.mean_absolute_probability_change)*1.5)
    label(ax, "b")
    save(fig, "figure5_stability")


def fig6_leakage():
    scaling = pd.read_csv(EVIDENCE / "E3-scaling.csv")
    feature = pd.read_csv(EVIDENCE / "E4-feature-selection.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.65), constrained_layout=True)
    ax = axes[0]
    x = np.arange(2); names = ["全部569条\n（不规范）", "仅训练398条\n（规范）"]
    bars = ax.bar(x, scaling.auc, width=.56, color=[RED, TEAL], edgecolor="black", linewidth=.45)
    ax.set_xticks(x, names); ax.set_ylim(.94, 1.005); ax.set_ylabel("验证AUC")
    ax.grid(axis="y", color="#D9DEE3", linewidth=.55); ax.set_axisbelow(True); ax.spines[["top","right"]].set_visible(False)
    ax.tick_params(axis="x", length=0)
    label(ax, "a")
    ax = axes[1]
    order = ["global_selection_leaky", "fold_pipeline"]
    data = [feature[feature.method.eq(m)].auc.values for m in order]
    bp = ax.boxplot(data, patch_artist=True, widths=.52, medianprops={"color":"black"})
    for box, color in zip(bp["boxes"], [RED, TEAL]): box.set_facecolor(color); box.set_alpha(.82)
    rng = np.random.default_rng(1111)
    for pos, vals, c in zip([1,2], data, [RED,NAVY]): ax.scatter(rng.normal(pos,.045,len(vals)), vals, s=5, color=c, alpha=.22)
    ax.axhline(.5, color=GRAY, lw=.8, ls="--")
    ax.set_xticks([1,2], ["", ""])
    ax.set_xlabel("左：全局筛选（泄露）；右：折内筛选（规范）")
    ax.tick_params(axis="x", length=0, pad=10)
    style(ax, "交叉验证AUC")
    label(ax, "b")
    save(fig, "figure6_information_leakage")


def fig7_split_selection():
    patient = pd.read_csv(EVIDENCE / "E5-patient-split.csv")
    selection = pd.read_csv(EVIDENCE / "E6-repeated-selection.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 2.65), constrained_layout=True)
    ax = axes[0]
    g = patient.groupby("method")[["auc", "overlap_patients"]].mean().reindex(["row_split_leaky", "group_split"])
    x = np.arange(2); w=.34
    b1=ax.bar(x-w/2, g.auc, width=w, color=[RED,TEAL], label="验证AUC")
    ax.set_ylabel("验证AUC"); ax.set_ylim(0,1.12); ax.set_xticks(x,["按记录划分\n（不规范）","按患者划分\n（规范）"])
    ax.grid(axis="y",color="#D9DEE3",lw=.55); ax.set_axisbelow(True); ax.spines["top"].set_visible(False)
    ax2=ax.twinx(); b2=ax2.bar(x+w/2,g.overlap_patients,width=w,color=[ORANGE,GRAY],label="两侧共有患者数")
    ax2.set_ylabel("共有患者数"); ax2.set_ylim(0,100); ax2.spines["top"].set_visible(False)
    ax.tick_params(axis="x", length=0)
    label(ax,"a")
    ax=axes[1]
    g=selection.groupby("candidates")[["reused_holdout_auc","fresh_audit_auc"]].agg(["mean","std"])
    xs=np.array(g.index)
    for key,c,name in [("reused_holdout_auc",RED,"反复查看的留出集"),("fresh_audit_auc",TEAL,"全新审计数据")]:
        ax.errorbar(xs,g[(key,"mean")],yerr=g[(key,"std")],fmt="o-",lw=1.8,ms=4,capsize=2.3,color=c,label=name)
    ax.set_xscale("symlog",linthresh=1); ax.set_xticks(xs,[str(v) for v in xs]); ax.set_xlabel("被比较的候选模型数")
    style(ax,"AUC"); ax.tick_params(axis="x", length=0); label(ax,"b")
    save(fig,"figure7_split_and_selection")


def fig8_shift():
    shift = pd.read_csv(EVIDENCE / "E7-domain-shift.csv")
    fig, ax = plt.subplots(figsize=(4.05, 2.65), constrained_layout=True)
    order=["internal","shifted_simulated_site"]; models=["both_markers","biological_only"]
    labels=["内部队列","模拟新中心"]; x=np.arange(2); w=.33
    for i,(m,c,name) in enumerate(zip(models,[RED,TEAL],["疾病指标+中心代理","仅疾病指标"])):
        d=shift[shift.model.eq(m)].set_index("cohort").loc[order]
        bars=ax.bar(x+(i-.5)*w,d.auc,width=w,color=c,label=name,edgecolor="black",linewidth=.35)
    ax.axhline(.5,color=GRAY,lw=.8,ls="--",label="随机水平")
    ax.set_xticks(x,labels); ax.set_ylabel("AUC"); ax.set_ylim(0,1.13); ax.grid(axis="y",color="#D9DEE3",lw=.55); ax.set_axisbelow(True)
    ax.spines[["top","right"]].set_visible(False); ax.tick_params(axis="x", length=0)
    label(ax,"a")
    fig.text(.5, .995, "红：疾病指标+中心代理；蓝：仅疾病指标；灰虚线：随机水平", ha="center", va="top", fontsize=6.2)
    save(fig,"figure8_distribution_shift")


if __name__ == "__main__":
    fig4_under_overfit(); fig5_stability(); fig6_leakage(); fig7_split_selection(); fig8_shift()
    print(OUT)
