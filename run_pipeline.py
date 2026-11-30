"""Runs the full analysis and writes every deliverable to outputs/.

Usage (from the project folder):
    python run_pipeline.py --data data/Churn_Modelling.csv
    python run_pipeline.py --data data/Churn_Modelling.csv --author "Your Name"

Outputs (in outputs/):
    research_paper.docx / .md        full paper with tables and figures
    executive_summary.docx / .md     short plain-language summary
    figures/*.png                    charts used in the paper
    tables/*.csv                     every table, incl. at_risk_premium_customers.csv
    kpis.json, data_validation.csv
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt

from src.churn_analysis import add_features, compute_all, load_and_validate, pretty
from src.figures import FIGURES_FOR_REPORT
from src.report import build_exec_summary, build_paper, md_to_docx

ROOT = Path(__file__).resolve().parent


def find_data():
    cands = sorted((ROOT / "data").glob("*.csv"))
    return cands[0] if cands else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="path to the churn CSV (default: first CSV in data/)")
    ap.add_argument("--out", default=str(ROOT / "outputs"))
    ap.add_argument("--author", default=None, help="name printed on the paper and summary")
    ap.add_argument("--balance-threshold", type=float, default=None,
                    help="override the high-balance threshold (default: 75th percentile)")
    ap.add_argument("--mismatch-threshold", type=float, default=None,
                    help="override the balance/salary mismatch ratio (default: 90th percentile)")
    args = ap.parse_args()

    data = Path(args.data) if args.data else find_data()
    if not data or not data.exists():
        sys.exit("No dataset found. Put the churn CSV in the data/ folder or pass --data path/to/file.csv")

    out = Path(args.out)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    (out / "tables").mkdir(parents=True, exist_ok=True)

    print(f"Loading {data} ...")
    df, checks = load_and_validate(data)
    df, params = add_features(df, args.balance_threshold, args.mismatch_threshold)
    R = compute_all(df, params)

    import pandas as pd
    pd.DataFrame(checks).to_csv(out / "data_validation.csv", index=False)
    for key, tbl in R.items():
        if isinstance(tbl, pd.DataFrame):
            fname = "at_risk_premium_customers.csv" if key == "at_risk" else f"{key}.csv"
            tbl.to_csv(out / "tables" / fname, index=False)
    kp = {k: (None if v != v else v) for k, v in R["kpis"].items()}
    (out / "kpis.json").write_text(json.dumps({"kpis": kp, "parameters": params}, indent=2, default=float))

    figs = {}
    for fname, (caption, fn) in FIGURES_FOR_REPORT.items():
        fig = fn(R)
        fig.savefig(out / "figures" / fname, dpi=160)
        plt.close(fig)
        figs[fname] = caption

    paper = build_paper(R, df, params, checks, figs, args.author)
    summary = build_exec_summary(R, df, params, args.author)
    (out / "research_paper.md").write_text(paper, encoding="utf-8")
    (out / "executive_summary.md").write_text(summary, encoding="utf-8")
    md_to_docx(paper, out / "research_paper.docx", out)
    md_to_docx(summary, out / "executive_summary.docx", out)

    K = R["kpis"]
    print(f"\nCustomers: {K['customers']:,} | churn {K['overall_churn']:.1%} | "
          f"inactive/active churn ratio {K['engagement_retention_ratio']:.2f}")
    print(f"Outputs written to {out}")
    for f in ("research_paper.docx", "executive_summary.docx"):
        print("  -", f)


if __name__ == "__main__":
    main()
