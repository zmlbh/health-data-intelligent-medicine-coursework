from __future__ import annotations

from pathlib import Path
import json
import sys

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier


PROJECT = Path(__file__).resolve().parents[2]
RESULTS = PROJECT / "submission_materials" / "results"
OUT = PROJECT / "submission_materials"
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

try:
    from audit_panel_alignment import require_matplotlib_panel_alignment
except ImportError:
    def require_matplotlib_panel_alignment(*args, **kwargs):
        """Optional local layout audit; figure generation does not depend on it."""
        return None

mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Microsoft YaHei", "Arial", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "font.size": 7.2,
        "axes.titlesize": 8.2,
        "axes.labelsize": 7.2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "legend.frameon": False,
        "legend.fontsize": 6.5,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
    }
)

TEAL = "#167C80"
ORANGE = "#D47732"
NAVY = "#244A64"
GRAY = "#9AA6AC"
RED = "#B84A4A"
PALE = "#DCEDEE"


def panel_label(ax, label: str) -> None:
    ax.annotate(
        label,
        xy=(0, 1),
        xycoords="axes fraction",
        xytext=(-20, 7),
        textcoords="offset points",
        fontsize=8,
        fontweight="bold",
        ha="left",
        va="bottom",
    )


def save_figure(fig: plt.Figure, stem: str) -> None:
    fig.canvas.draw()
    require_matplotlib_panel_alignment(
        fig,
        json_out=str(FIG / f"{stem}.alignment.json"),
        overlay_svg=str(FIG / f"{stem}.alignment.svg"),
        tolerance_pt=1.5,
        gutter_tolerance_pt=1.5,
        require_panel_labels=True,
        strict=True,
    )
    fig.savefig(FIG / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{stem}.svg", bbox_inches="tight")
    fig.savefig(FIG / f"{stem}.png", dpi=600, bbox_inches="tight")
    plt.close(fig)


def load_wdbc() -> tuple[np.ndarray, np.ndarray]:
    df = pd.read_csv(PROJECT / "data" / "wdbc.csv")
    features = [c for c in df.columns if c not in {"sample_id", "malignant", "split"}]
    return df[features].to_numpy(), df["malignant"].to_numpy()


def model_benchmark() -> pd.DataFrame:
    X, y = load_wdbc()
    rows: list[dict] = []
    for seed in range(30):
        X_tr, X_te, y_tr, y_te = train_test_split(
            X, y, test_size=0.30, stratify=y, random_state=1111 + seed
        )
        models = {
            "逻辑回归": make_pipeline(
                StandardScaler(), LogisticRegression(max_iter=5000, random_state=1111)
            ),
            "决策树": DecisionTreeClassifier(random_state=1111 + seed),
            "kNN": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5)),
            "SVM": make_pipeline(StandardScaler(), SVC(C=1.0, probability=True, random_state=1111)),
            "随机森林": RandomForestClassifier(
                n_estimators=300, random_state=1111 + seed, n_jobs=-1
            ),
        }
        for name, model in models.items():
            model.fit(X_tr, y_tr)
            train_auc = roc_auc_score(y_tr, model.predict_proba(X_tr)[:, 1])
            test_auc = roc_auc_score(y_te, model.predict_proba(X_te)[:, 1])
            rows.append(
                {
                    "seed": seed,
                    "model": name,
                    "train_auc": train_auc,
                    "validation_auc": test_auc,
                    "gap": train_auc - test_auc,
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "model_benchmark.csv", index=False)
    return out


def bootstrap_mean_ci(values: np.ndarray, seed: int = 1111) -> tuple[float, float, float]:
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = np.array(
        [rng.choice(values, size=len(values), replace=True).mean() for _ in range(5000)]
    )
    return float(values.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def summarize_effects() -> dict:
    e4 = pd.read_csv(RESULTS / "E4-feature-selection.csv")
    e5 = pd.read_csv(RESULTS / "E5-patient-split.csv")
    e6 = pd.read_csv(RESULTS / "E6-repeated-selection.csv")
    paired_e4 = e4.groupby(["repeat", "method"])["auc"].mean().unstack()
    paired_e5 = e5.pivot(index="repeat", columns="method", values="auc")
    e6_200 = e6[e6["candidates"] == 200]
    effects = {
        "feature_selection_optimism": bootstrap_mean_ci(
            (paired_e4["global_selection_leaky"] - paired_e4["fold_pipeline"]).to_numpy()
        ),
        "patient_overlap_optimism": bootstrap_mean_ci(
            (paired_e5["row_split_leaky"] - paired_e5["group_split"]).to_numpy()
        ),
        "selection_optimism_200": bootstrap_mean_ci(
            (e6_200["reused_holdout_auc"] - e6_200["fresh_audit_auc"]).to_numpy()
        ),
    }
    (OUT / "effect_summary.json").write_text(
        json.dumps(effects, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return effects


def figure1() -> None:
    e1 = pd.read_csv(RESULTS / "E1-complexity.csv")
    e1["order"] = e1["depth"].map(
        {"1": 1, "2": 2, "3": 3, "5": 4, "10": 5, "unlimited": 6}
    )
    e1 = e1.sort_values("order")
    e4 = pd.read_csv(RESULTS / "E4-feature-selection.csv")
    e5 = pd.read_csv(RESULTS / "E5-patient-split.csv")
    e6 = pd.read_csv(RESULTS / "E6-repeated-selection.csv")

    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.0), constrained_layout=True)
    ax = axes[0, 0]
    x = np.arange(len(e1))
    ax.plot(x, e1["train_auc"], "o-", color=NAVY, label="训练AUC")
    ax.plot(x, e1["validation_auc"], "o-", color=ORANGE, label="验证AUC")
    ax.set_xticks(x, ["1", "2", "3", "5", "10", "不限"])
    ax.set_ylim(0.82, 1.01)
    ax.set_xlabel("决策树最大深度")
    ax.set_ylabel("AUC")
    ax.set_title("模型复杂度暴露泛化差距", loc="left")
    ax.legend(loc="lower right")
    panel_label(ax, "a")

    ax = axes[0, 1]
    e4s = e4.groupby(["repeat", "method"])["auc"].mean().reset_index()
    groups = [
        e4s.loc[e4s.method == "global_selection_leaky", "auc"],
        e4s.loc[e4s.method == "fold_pipeline", "auc"],
    ]
    bp = ax.boxplot(groups, patch_artist=True, widths=0.55, showfliers=False)
    for patch, color in zip(bp["boxes"], [RED, TEAL]):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax.axhline(0.5, color=GRAY, linestyle="--", linewidth=0.8)
    ax.set_xticks([1, 2], ["全局筛选\n（泄露）", "折内筛选\n（正确）"])
    ax.set_ylim(0.35, 0.95)
    ax.set_ylabel("五折交叉验证AUC")
    ax.set_title("标签泄露制造虚高性能", loc="left")
    panel_label(ax, "b")

    ax = axes[1, 0]
    e5s = e5.groupby("method")["auc"].agg(["mean", "std"]).reindex(
        ["row_split_leaky", "group_split"]
    )
    ax.bar(
        [0, 1],
        e5s["mean"],
        yerr=e5s["std"],
        color=[RED, TEAL],
        width=0.6,
        capsize=3,
    )
    ax.axhline(0.5, color=GRAY, linestyle="--", linewidth=0.8)
    ax.set_xticks([0, 1], ["按记录划分\n（患者重叠）", "按患者划分\n（无重叠）"])
    ax.set_ylim(0.35, 1.05)
    ax.set_ylabel("验证AUC（均值±SD）")
    ax.set_title("错误划分让模型识别患者身份", loc="left")
    panel_label(ax, "c")

    ax = axes[1, 1]
    e6s = e6.groupby("candidates")[["reused_holdout_auc", "fresh_audit_auc"]].agg(
        ["mean", "std"]
    )
    budgets = e6s.index.to_numpy()
    for col, color, label in [
        ("reused_holdout_auc", RED, "复用留出集"),
        ("fresh_audit_auc", TEAL, "新审计集"),
    ]:
        mean = e6s[(col, "mean")].to_numpy()
        sd = e6s[(col, "std")].to_numpy()
        ax.plot(budgets, mean, "o-", color=color, label=label)
        ax.fill_between(budgets, mean - sd, mean + sd, color=color, alpha=0.12)
    ax.set_xscale("log")
    ax.set_xticks(budgets, [str(x) for x in budgets])
    ax.set_ylim(0.42, 0.76)
    ax.set_xlabel("候选模型数量")
    ax.set_ylabel("AUC（均值±SD）")
    ax.set_title("重复选择只抬高被查看的数据", loc="left")
    ax.legend(loc="upper left")
    panel_label(ax, "d")
    save_figure(fig, "figure1_controlled_bias")


def figure2(benchmark: pd.DataFrame) -> None:
    e1b = pd.read_csv(RESULTS / "E1-sample-features.csv")
    e2 = pd.read_csv(RESULTS / "E2-cv.csv")
    e3 = pd.read_csv(RESULTS / "E3-scaling.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.45), constrained_layout=True)

    ax = axes[0]
    stats = e1b.groupby(["n", "noise_features"])["validation_auc"].agg(["mean", "std"])
    for nf, color, label in [(0, TEAL, "原始30特征"), (300, ORANGE, "+300噪声特征")]:
        s = stats.xs(nf, level="noise_features")
        ax.errorbar(s.index, s["mean"], yerr=s["std"], marker="o", color=color, capsize=2, label=label)
    ax.set_ylim(0.93, 1.0)
    ax.set_xlabel("训练样本量")
    ax.set_ylabel("验证AUC（均值±SD）")
    ax.set_title("样本增加缓解噪声特征影响", loc="left")
    ax.legend(loc="lower right")
    panel_label(ax, "a")

    ax = axes[1]
    order = ["逻辑回归", "SVM", "随机森林", "kNN", "决策树"]
    data = [benchmark.loc[benchmark.model == m, "validation_auc"] for m in order]
    bp = ax.boxplot(data, patch_artist=True, widths=0.55, showfliers=False)
    for patch in bp["boxes"]:
        patch.set_facecolor(PALE)
        patch.set_edgecolor(TEAL)
    ax.set_xticks(range(1, len(order) + 1), order, rotation=35, ha="right")
    ax.set_ylim(0.84, 1.005)
    ax.set_ylabel("30次划分的验证AUC")
    ax.set_title("模型间稳定性不同", loc="left")
    panel_label(ax, "b")

    ax = axes[2]
    cv = e2.groupby("model")["auc"].agg(["mean", "std"]).reindex(["tree", "logistic"])
    x = np.array([0, 1])
    ax.bar(x - 0.18, cv["mean"], width=0.36, color=[ORANGE, TEAL], alpha=0.85)
    ax.errorbar(x - 0.18, cv["mean"], yerr=cv["std"], fmt="none", ecolor=NAVY, capsize=3)
    ax.set_xticks(x, ["决策树", "逻辑回归"])
    ax.set_ylim(0.88, 1.01)
    ax.set_ylabel("五折AUC（均值±SD）")
    # Show preprocessing audit as compact inset bars inside the same axis.
    inset = ax.inset_axes([0.58, 0.08, 0.38, 0.34])
    inset.bar([0, 1], e3["auc"], width=0.55, color=[GRAY, NAVY], alpha=0.85)
    inset.set_ylim(0.98, 0.99)
    inset.set_xticks([])
    inset.tick_params(axis="y", labelsize=5.2, pad=1)
    inset.set_ylabel("缩放AUC", fontsize=5.2, labelpad=0)
    inset.set_title("全数据 / 训练内", fontsize=5.2, pad=1)
    inset.spines["top"].set_visible(False)
    inset.spines["right"].set_visible(False)
    inset.spines["left"].set_linewidth(0.5)
    inset.spines["bottom"].set_linewidth(0.5)
    ax.set_title("审计需区分波动与轻微泄露", loc="left")
    panel_label(ax, "c")
    save_figure(fig, "figure2_sensitivity_stability")


def figure3() -> None:
    e7 = pd.read_csv(RESULTS / "E7-domain-shift.csv")
    e4 = pd.read_csv(RESULTS / "E4-feature-selection.csv")
    e5 = pd.read_csv(RESULTS / "E5-patient-split.csv")
    e6 = pd.read_csv(RESULTS / "E6-repeated-selection.csv")

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), constrained_layout=True)
    ax = axes[0]
    p = e7.pivot(index="model", columns="cohort", values="auc").reindex(
        ["both_markers", "biological_only"]
    )
    x = np.arange(2)
    w = 0.34
    ax.bar(x - w / 2, p["internal"], width=w, color=NAVY, label="内部验证")
    ax.bar(x + w / 2, p["shifted_simulated_site"], width=w, color=ORANGE, label="模拟新中心")
    ax.axhline(0.5, color=GRAY, linestyle="--", linewidth=0.8)
    ax.set_xticks(x, ["疾病指标+中心代理", "仅疾病指标"])
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("AUC")
    ax.set_title("内部高分不保证跨中心泛化", loc="left")
    ax.legend(loc="upper right")
    panel_label(ax, "a")

    ax = axes[1]
    complexity = pd.read_csv(RESULTS / "E1-complexity.csv")
    gap = float((complexity["train_auc"] - complexity["validation_auc"]).max())
    e4s = e4.groupby(["repeat", "method"])["auc"].mean().unstack()
    prep = float((e4s["global_selection_leaky"] - e4s["fold_pipeline"]).mean())
    e5s = e5.pivot(index="repeat", columns="method", values="auc")
    group = float((e5s["row_split_leaky"] - e5s["group_split"]).mean())
    e6s = e6[e6.candidates == 200]
    selection = float((e6s["reused_holdout_auc"] - e6s["fresh_audit_auc"]).mean())
    shift = float(p.loc["both_markers", "internal"] - p.loc["both_markers", "shifted_simulated_site"])
    labels = ["泛化差距", "筛选泄露", "患者重叠", "重复选择", "分布变化"]
    vals = [gap, prep, group, selection, shift]
    bars = ax.barh(labels, vals, color=[NAVY, RED, RED, ORANGE, ORANGE])
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("观测到的AUC偏差或损失")
    ax.set_title("多维审计指纹避免单分数归因", loc="left")
    for bar, value in zip(bars, vals):
        ax.text(value + 0.02, bar.get_y() + bar.get_height() / 2, f"{value:.3f}", va="center", fontsize=6.5)
    panel_label(ax, "b")
    save_figure(fig, "figure3_shift_audit_vector")


def main() -> None:
    benchmark = model_benchmark()
    effects = summarize_effects()
    figure1()
    figure2(benchmark)
    figure3()
    print(json.dumps(effects, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
