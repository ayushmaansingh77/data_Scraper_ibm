"""Construct tercile ore-quality classes from audited continuous reject_share.

Uses mine-year observations from outputs/module_c_labels.csv:
  - High quality: lowest reject_share
  - Medium quality: middle reject_share
  - Low quality: highest reject_share

Does not force equal class sizes if tied cutpoints occur.
Also generates Plot 7: outputs/eda/07_tercile_class_distribution.png.
"""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def assign_terciles(values: pd.Series) -> tuple[pd.Series, float, float, bool]:
    """Assign High / Medium / Low quality classes using 33.3% and 66.7% quantiles."""
    q33 = float(values.quantile(1.0 / 3.0))
    q67 = float(values.quantile(2.0 / 3.0))
    tied = np.isclose(q33, q67)
    labels = pd.Series(pd.NA, index=values.index, dtype="object")
    if tied:
        labels.loc[values <= q33] = "High"
        labels.loc[values > q67] = "Low"
    else:
        labels.loc[values <= q33] = "High"
        labels.loc[(values > q33) & (values <= q67)] = "Medium"
        labels.loc[values > q67] = "Low"
    return labels, q33, q67, tied


def summarize_classes(df: pd.DataFrame, class_col: str = "ore_quality_class") -> dict:
    sub = df[df[class_col].notna()].copy()
    order = ["High", "Medium", "Low"]
    obs_counts = {k: int((sub[class_col] == k).sum()) for k in order}
    mine_counts = {k: int(sub.loc[sub[class_col] == k, "mine_id"].nunique()) for k in order}
    state_dist = (
        pd.crosstab(sub[class_col], sub["state"].fillna("MISSING").replace("", "MISSING"))
        .reindex(index=[k for k in order if k in sub[class_col].values], fill_value=0)
        .to_dict(orient="index")
    )
    return {
        "total_observations": int(len(sub)),
        "unique_mines": int(sub["mine_id"].nunique()),
        "observations_per_class": obs_counts,
        "unique_mines_per_class": mine_counts,
        "state_distribution_per_class": state_dist,
    }


def make_plot(sub: pd.DataFrame, q33: float, q67: float, eda_dir: Path) -> str:
    eda_dir.mkdir(parents=True, exist_ok=True)
    order = ["High", "Medium", "Low"]
    obs_c = [int((sub["ore_quality_class"] == k).sum()) for k in order]
    mine_c = [int(sub.loc[sub["ore_quality_class"] == k, "mine_id"].nunique()) for k in order]

    fig, ax = plt.subplots(figsize=(7, 4.3))
    x = np.arange(len(order))
    w = 0.35
    b1 = ax.bar(x - w / 2, obs_c, w, label="Mine-Year Observations", color="#2b5c8f")
    b2 = ax.bar(x + w / 2, mine_c, w, label="Unique Mines", color="#0f766e")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.5, str(int(h)), ha="center", va="bottom", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels([
        f"High Quality\n(<= {q33:.3f})",
        f"Medium Quality\n({q33:.3f}–{q67:.3f})",
        f"Low Quality\n(> {q67:.3f})",
    ])
    ax.set_ylabel("Count")
    ax.set_title("Tercile Ore-Quality Class Distribution (Audited Reject Share)")
    ax.legend()
    fig.tight_layout()
    out_p = eda_dir / "07_tercile_class_distribution.png"
    fig.savefig(out_p, dpi=150)
    plt.close(fig)
    return str(out_p)


def main():
    ap = argparse.ArgumentParser(description="Create tercile ore-quality classes from audited reject_share.")
    ap.add_argument("--input", default="ibm_mine_data/outputs/module_c_labels.csv")
    ap.add_argument("--output", default="ibm_mine_data/outputs/module_c_labels_with_classes.csv")
    ap.add_argument("--output-summary", default="ibm_mine_data/outputs/eda/quality_classes_summary.json")
    ap.add_argument("--eda-dir", default="ibm_mine_data/outputs/eda")
    ap.add_argument("--eligible-only", action="store_true",
                    help="Compute terciles only on satellite+label modelling_eligible rows instead of all label-verified rows.")
    args = ap.parse_args()

    in_path = Path(args.input)
    if not in_path.exists():
        raise FileNotFoundError(f"Input not found: {in_path}")

    df = pd.read_csv(in_path, dtype={"mine_id": str, "report_id": str})
    mask = df["label_modelling_eligible"] == True
    if args.eligible_only:
        mask = df["modelling_eligible"] == True

    valid = df.loc[mask].dropna(subset=["reject_share_calculated"]).copy()
    if len(valid) == 0:
        raise ValueError("No valid rows available for tercile construction.")

    labels, q33, q67, tied = assign_terciles(valid["reject_share_calculated"])
    df["ore_quality_class"] = pd.NA
    df.loc[valid.index, "ore_quality_class"] = labels

    # Exploratory mine-level mean comparison (not used as primary target)
    mine_means = valid.groupby("mine_id")["reject_share_calculated"].mean()
    m_labels, mq33, mq67, mtied = assign_terciles(mine_means)

    summary_all = summarize_classes(df)
    summary_elig = summarize_classes(df[df["modelling_eligible"] == True])
    plot_path = make_plot(df[df["ore_quality_class"].notna()], q33, q67, Path(args.eda_dir))

    out_summary = {
        "scope": "modelling_eligible_only" if args.eligible_only else "all_label_modelling_eligible",
        "tercile_q33": round(q33, 6),
        "tercile_q67": round(q67, 6),
        "tied_cutpoints": bool(tied),
        "mine_year_distribution": summary_all,
        "modelling_eligible_subset_distribution": summary_elig,
        "exploratory_mine_level_mean": {
            "q33": round(mq33, 6),
            "q67": round(mq67, 6),
            "tied_cutpoints": bool(mtied),
            "unique_mines_per_class": m_labels.value_counts().to_dict(),
        },
        "plot": plot_path,
    }

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    Path(args.output_summary).write_text(json.dumps(out_summary, indent=2), encoding="utf-8")

    print("=== QUALITY CLASSES SUMMARY ===")
    print(f"Tercile thresholds: q33={q33:.4f}, q67={q67:.4f} (tied={tied})")
    print("Obs per class:", summary_all["observations_per_class"])
    print("Unique mines per class:", summary_all["unique_mines_per_class"])
    print("Modelling-eligible subset mines per class:", summary_elig["unique_mines_per_class"])
    print("Saved:", args.output, "|", plot_path)


if __name__ == "__main__":
    main()
