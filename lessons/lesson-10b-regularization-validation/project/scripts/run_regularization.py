"""第10讲b：在固定WDBC划分上比较正则化与验证策略。"""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "wdbc.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "submission_materials")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.data)
    features = [c for c in df if c not in ("sample_id", "malignant", "split")]
    train, val = df[df.split == "train"], df[df.split == "validation"]
    xtr, ytr = train[features], train.malignant
    xval, yval = val[features], val.malignant
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=1111)
    rows = []
    for penalty in ("l1", "l2"):
        for c in (0.001, 0.01, 0.1, 1, 10, 100):
            model = make_pipeline(StandardScaler(), LogisticRegression(penalty=penalty, C=c, solver="liblinear", max_iter=3000, random_state=1111))
            scores = cross_val_score(model, xtr, ytr, cv=cv, scoring="roc_auc", n_jobs=1)
            model.fit(xtr, ytr)
            rows.append({"penalty": penalty, "C": c, "cv_auc_mean": float(np.mean(scores)), "cv_auc_sd": float(np.std(scores, ddof=1)), "train_auc": float(roc_auc_score(ytr, model.predict_proba(xtr)[:, 1])), "nonzero_coefficients": int(np.count_nonzero(model[-1].coef_))})
    result = pd.DataFrame(rows)
    result.to_csv(args.output / "regularization_cv.csv", index=False)
    # 只根据训练集的交叉验证选择参数；固定验证集最后才使用。
    best = result.sort_values(["cv_auc_mean", "cv_auc_sd"], ascending=[False, True]).iloc[0]
    selected = make_pipeline(StandardScaler(), LogisticRegression(penalty=best.penalty, C=float(best.C), solver="liblinear", max_iter=3000, random_state=1111))
    selected.fit(xtr, ytr)
    summary = {"selected_penalty": best.penalty, "selected_C": float(best.C), "cv_auc_mean": float(best.cv_auc_mean), "cv_auc_sd": float(best.cv_auc_sd), "fixed_validation_auc": float(roc_auc_score(yval, selected.predict_proba(xval)[:, 1])), "train_n": len(train), "validation_n": len(val), "seed": 1111}
    (args.output / "selected_model.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(6.6, 3.8), constrained_layout=True)
    for penalty, color, marker in (("l1", "#176b8a", "o"), ("l2", "#c35a44", "s")):
        part = result[result.penalty == penalty]
        ax.errorbar(part.C, part.cv_auc_mean, yerr=part.cv_auc_sd, color=color, marker=marker, capsize=3, label=penalty.upper())
    ax.set_xscale("log")
    ax.set_xlabel("C (smaller means stronger regularization)")
    ax.set_ylabel("Repeated cross-validation ROC-AUC")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(args.output / "regularization_validation_curve.png", dpi=240)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
