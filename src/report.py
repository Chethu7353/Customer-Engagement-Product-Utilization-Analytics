"""Builds the research paper and executive summary from computed results.

Every number and every directional statement in the text is generated from the
data it is run on, so the documents always agree with the dataset supplied.
"""
from __future__ import annotations

import datetime as _dt
import re

import numpy as np
import pandas as pd

from .churn_analysis import pretty

TITLE = "Customer Engagement & Product Utilization Analytics for Retention Strategy"


# ----------------------------------------------------------------------------
# formatting helpers
# ----------------------------------------------------------------------------
def pct(x, d=1):
    return "n/a" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def num(x):
    return "n/a" if x is None or pd.isna(x) else f"{x:,.0f}"


def pval(p):
    if p is None or pd.isna(p):
        return "n/a"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def md_table(df):
    """Markdown table from a DataFrame (use pretty() first for rate columns)."""
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |",
             "| " + " | ".join("---" for _ in cols) + " |"]
    for ri in range(len(df)):
        cells = []
        for c in cols:
            v = df[c].iloc[ri]
            if isinstance(v, (bool, np.bool_)):
                cells.append("Yes" if v else "No")
            elif isinstance(v, (int, np.integer)):
                cells.append(f"{v:,}" if ("Customers" in str(c) or "Churned" in str(c)) else str(v))
            elif isinstance(v, (float, np.floating)):
                if pd.isna(v):
                    cells.append("n/a")
                elif "Index" in str(c):
                    cells.append(f"{v:.2f}")
                elif "(%)" in str(c) or str(c) == "RSI":
                    cells.append(f"{v:.1f}")
                else:
                    cells.append(f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.2f}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _row(tbl, col, val):
    r = tbl[tbl[col] == val]
    return r.iloc[0] if len(r) else None


# ----------------------------------------------------------------------------
# insights derived from the results
# ----------------------------------------------------------------------------
def derive(R, df, params):
    K = R["kpis"]
    I = {}
    pt = R["products"].sort_values("NumOfProducts")
    ok = pt[pt["Customers"] >= 30]
    best, worst = ok.loc[ok["ChurnRate"].idxmin()], ok.loc[ok["ChurnRate"].idxmax()]
    I["best_k"], I["best_rate"] = int(best["NumOfProducts"]), float(best["ChurnRate"])
    I["worst_k"], I["worst_rate"] = int(worst["NumOfProducts"]), float(worst["ChurnRate"])
    I["monotonic_down"] = bool((pt["ChurnRate"].diff().dropna() <= 1e-12).all())
    I["risky_counts"] = [int(k) for k in
                         pt.loc[(pt["ChurnRate"] > K["overall_churn"]) & (pt["Customers"] >= 30),
                                "NumOfProducts"]]
    I["multi_beats_single"] = K["multi_product_churn"] < K["single_product_churn"]

    aa = R["age_activity"]
    higher, total = 0, 0
    for band, g in aa.groupby("AgeBand", observed=True):
        a, i = g[g["Activity"] == "Active"], g[g["Activity"] == "Inactive"]
        if len(a) and len(i):
            total += 1
            higher += int(i["ChurnRate"].iloc[0] > a["ChurnRate"].iloc[0])
    I["age_bands_inactive_higher"], I["age_bands_total"] = higher, total

    ba = R["balance_activity"]
    hi = ba[ba["BalanceBand"] == "High"]
    ha, hi_in = hi[hi["Activity"] == "Active"], hi[hi["Activity"] == "Inactive"]
    I["hb_active_vs_inactive_gap_pp"] = (
        (float(hi_in["ChurnRate"].iloc[0]) - float(ha["ChurnRate"].iloc[0])) * 100
        if len(ha) and len(hi_in) else float("nan"))

    rt = R["rsi_tiers"]
    I["rsi_first"], I["rsi_last"] = rt.iloc[0], rt.iloc[-1]
    I["rsi_monotonic"] = bool((rt["ChurnRate"].diff().dropna() <= 1e-12).all())
    I["hb_not_safe"] = K["high_balance_churn"] >= K["other_balance_churn"]
    I["act_drives"] = K["engagement_retention_ratio"] > 1.1
    I["card_weak"] = abs(K["card_stickiness_pp"]) < 2
    return I


def _sticky_text(R):
    s = R["sticky"]
    if not len(s):
        return "No segment of meaningful size has churn at or below half the overall rate."
    parts = []
    for _, r in s.head(3).iterrows():
        parts.append(
            f"{'active' if r['IsActiveMember'] == 1 else 'inactive'} members with "
            f"{int(r['NumOfProducts'])} product{'s' if r['NumOfProducts'] != 1 else ''} and "
            f"{'a' if r['HasCrCard'] == 1 else 'no'} credit card "
            f"({pct(r['ChurnRate'])} churn, {num(r['Customers'])} customers)")
    return "The stickiest sizeable segments are " + "; ".join(parts) + "."


def recommendations(R, I, params):
    K = R["kpis"]
    recs = []
    if I["act_drives"]:
        recs.append(
            f"**Make activation the first retention lever.** Inactive members churn at "
            f"{pct(K['churn_inactive'])} against {pct(K['churn_active'])} for active members "
            f"({K['engagement_retention_ratio']:.2f}x). Build re-activation journeys (usage nudges, "
            f"digital onboarding, salary-account switching offers) for the {pct(1 - K['share_active'], 0)} of "
            f"customers who are inactive.")
    else:
        recs.append("**Do not over-invest in generic activation campaigns.** In this data, activity status "
                    "shows only a small difference in churn; test before scaling.")
    if I["best_k"] > 1:
        extra = ""
        if I["risky_counts"]:
            ks = [str(k) for k in I["risky_counts"] if k != 1]
            counts = " and ".join(ks) if len(ks) <= 2 else ", ".join(ks[:-1]) + " and " + ks[-1]
            if counts:
                extra = (f" Treat {counts}-product holders as a watch-list rather than a success story: their churn "
                         f"is above the overall rate, so review bundle design and servicing quality for them.")
        recs.append(
            f"**Aim cross-sell at the depth with the best retention ({I['best_k']} products, "
            f"{pct(I['best_rate'])} churn)**, not simply at more products.{extra}")
    else:
        recs.append(
            "**Do not assume more products means more loyalty.** Churn is lowest for single-product customers "
            "in this data; focus on service quality and relevance of the products customers already hold.")
    if K["at_risk_retained"] > 0:
        recs.append(
            f"**Run a relationship-manager outreach programme for premium inactive customers.** "
            f"{num(K['at_risk_retained'])} customers still with the bank hold high balances "
            f"(at or above {num(params['balance_threshold'])}) yet are inactive, together holding "
            f"{num(K['at_risk_retained_balance'])} in balances. Prioritise those carrying extra flags "
            f"(risky product count, balance far above salary).")
    if I["card_weak"]:
        recs.append(
            f"**Do not rely on credit cards as a retention tool.** Card ownership changes churn by only "
            f"{abs(K['card_stickiness_pp']):.1f} percentage points.")
    else:
        direction = "lowers" if K["card_stickiness_pp"] > 0 else "raises"
        recs.append(
            f"**Credit-card ownership {direction} churn by {abs(K['card_stickiness_pp']):.1f} percentage points**; "
            f"factor this into bundle and offer design.")
    recs.append(
        "**Monitor the Relationship Strength Index monthly** and trigger outreach when a customer slips into the "
        "Weak tier; validate each intervention with a controlled pilot before national roll-out.")
    return recs


# ----------------------------------------------------------------------------
# research paper
# ----------------------------------------------------------------------------
def build_paper(R, df, params, checks, figs, author=None):
    K, I = R["kpis"], derive(R, df, params)
    w = params["rsi_weights"]
    today = _dt.date.today().strftime("%d %B %Y")
    L = []
    a = L.append

    a(f"# {TITLE}")
    a("")
    a("**Research paper: exploratory analysis, insights and recommendations**")
    a("")
    a("Prepared for: Unified Mentor / The European Central Bank project brief")
    if author:
        a(f"Prepared by: {author}")
    a(f"Date: {today}")
    a("")

    a("## Abstract")
    a("")
    a(f"This study examines {num(K['customers'])} bank customers to understand how engagement and product "
      f"utilization relate to churn (overall churn {pct(K['overall_churn'])}). Inactive members churn at "
      f"{pct(K['churn_inactive'])} compared with {pct(K['churn_active'])} for active members "
      f"({K['engagement_retention_ratio']:.2f}x; chi-square test, {pval(K['p_value_activity'])}). "
      f"Churn is lowest for customers holding {I['best_k']} product{'s' if I['best_k'] != 1 else ''} "
      f"({pct(I['best_rate'])}) and highest at {I['worst_k']} ({pct(I['worst_rate'])}), "
      f"{'a steadily declining pattern' if I['monotonic_down'] else 'so product depth does not reduce churn in a straight line'}. "
      f"High-balance customers churn at {pct(K['high_balance_churn'])} versus {pct(K['other_balance_churn'])} for "
      f"others, and {num(K['at_risk_retained'])} high-balance, inactive customers are still with the bank. "
      f"A composite Relationship Strength Index (RSI) separates retained customers (mean {K['rsi_mean_retained']:.1f}) "
      f"from churned customers (mean {K['rsi_mean_churned']:.1f}). The paper closes with targeted recommendations.")
    a("")

    a("## 1. Introduction and objectives")
    a("")
    a("Customers can look financially strong, with a high balance or salary, and still leave because they are "
      "disengaged, use few products or have a shallow relationship with the bank. Retention strategy is often "
      "generic because the link between behaviour and churn is not quantified. This study evaluates retention "
      "through customer behaviour and relationship strength rather than demographics.")
    a("")
    a("**Primary objectives**")
    a("")
    a("- Evaluate the relationship between engagement and churn.")
    a("- Measure the retention impact of product count and product mix.")
    a("- Identify disengaged yet high-value customers.")
    a("")
    a("**Secondary objectives:** support engagement-driven retention strategies, improve product bundling "
      "decisions and reduce silent churn among premium customers.")
    a("")

    a("## 2. Data and validation")
    a("")
    a(f"The dataset contains one row per customer with demographics (geography, gender, age), financial fields "
      f"(credit score, balance, estimated salary), relationship fields (tenure, number of products, credit-card "
      f"ownership, activity status) and the churn label `Exited`. Validation results:")
    a("")
    a(md_table(pd.DataFrame(checks)))
    a("")

    a("## 3. Methodology")
    a("")
    a("1. **Ingestion and validation** (Section 2): schema check, missing values, duplicate customers, binary "
      "consistency of `HasCrCard`, `IsActiveMember` and `Exited`, product-count range and churn-label sanity.")
    a(f"2. **Engagement classification.** Four mutually exclusive profiles are assigned in priority order. "
      f"*High balance* means a balance at or above {num(params['balance_threshold'])} (the 75th percentile). "
      f"(i) **Inactive high-balance**: inactive and high balance; (ii) **Active but low-product**: active with one "
      f"product; (iii) **Active engaged**: active with two or more products; (iv) **Inactive disengaged**: all "
      f"remaining inactive customers.")
    a("3. **Product utilization analysis.** Churn by number of products, single versus multi-product retention "
      "and a Product Depth Index (retention at k products divided by retention at one product).")
    a(f"4. **Financial commitment versus engagement.** Balance bands crossed with activity; a salary-balance "
      f"mismatch flag for balances at least {params['mismatch_threshold']:.1f} times estimated salary (the 90th "
      f"percentile among customers with a balance); at-risk premium customers are high-balance, inactive customers.")
    a(f"5. **Retention strength.** The Relationship Strength Index is "
      f"RSI = 100 x ({w['active']:.2f} x Active + {w['product']:.2f} x ProductScore + {w['tenure']:.2f} x "
      f"min(Tenure/10, 1) + {w['card']:.2f} x CreditCard). ProductScore is the observed retention rate for the "
      f"customer's product count, rescaled to 0-1. Tiers: Weak (<40), Moderate (40-60), Strong (60-80), Elite (80+).")
    a("6. **Statistics.** Pearson chi-square test of independence (1 degree of freedom) for activity versus churn. "
      "Because age is a known confounder of churn, engagement effects are also shown within age bands.")
    a("")

    a("## 4. Findings")
    a("")
    a("### 4.1 Engagement and churn")
    a("")
    a(f"{pct(K['share_active'], 0)} of customers are active members. "
      f"{'Inactive customers churn more than active customers' if K['churn_inactive'] > K['churn_active'] else 'Active customers churn at least as much as inactive customers'}: "
      f"{pct(K['churn_inactive'])} versus {pct(K['churn_active'])} (Engagement Retention Ratio "
      f"{K['engagement_retention_ratio']:.2f}; chi-square = {K['chi2_activity']:.1f}, {pval(K['p_value_activity'])}).")
    a("")
    a(md_table(pretty(R["profiles"])))
    a("")
    a(f"![{figs['fig_engagement_profiles.png']}](figures/fig_engagement_profiles.png)")
    a("")
    a(f"Controlling for age, inactive customers churn more than active customers in "
      f"{I['age_bands_inactive_higher']} of {I['age_bands_total']} age bands, so the engagement effect "
      f"{'is not simply an age effect' if I['age_bands_inactive_higher'] >= max(1, I['age_bands_total'] - 1) else 'is partly confounded by age and should be read with care'}.")
    a("")
    a(f"![{figs['fig_age_activity.png']}](figures/fig_age_activity.png)")
    a("")

    a("### 4.2 Product utilization")
    a("")
    a(f"Single-product customers churn at {pct(K['single_product_churn'])} and multi-product customers "
      f"(two or more) at {pct(K['multi_product_churn'])}. By count, churn is lowest at {I['best_k']} "
      f"product{'s' if I['best_k'] != 1 else ''} ({pct(I['best_rate'])}) and highest at {I['worst_k']} "
      f"({pct(I['worst_rate'])}). "
      + ("Churn falls steadily as products increase. "
         if I['monotonic_down'] else
         "The relationship is **not monotonic**: holding more products does not automatically mean lower churn. ")
      + (f"Product counts with churn above the overall rate: {', '.join(str(k) for k in I['risky_counts'])}."
         if I['risky_counts'] else ""))
    a("")
    a(md_table(pretty(R["products"])))
    a("")
    a(f"![{figs['fig_products.png']}](figures/fig_products.png)")
    a("")
    a("**Product Depth Index** (retention relative to single-product customers = 1.00):")
    a("")
    a(md_table(pretty(R["product_depth"])))
    a("")
    a(f"**Credit Card Stickiness Score.** Customers with a credit card churn at {pct(K['card_churn'])} versus "
      f"{pct(K['no_card_churn'])} without, a difference of {K['card_stickiness_pp']:.1f} percentage points"
      f"{' (a weak effect)' if I['card_weak'] else ''}.")
    a("")
    a(md_table(pretty(R["card"])))
    a("")

    a("### 4.3 Financial commitment versus engagement")
    a("")
    a(f"High-balance customers ({pct(K['high_balance_share'], 0)} of the base) churn at "
      f"{pct(K['high_balance_churn'])} compared with {pct(K['other_balance_churn'])} for other customers, so "
      f"{'a high balance does **not** by itself ensure loyalty' if I['hb_not_safe'] else 'a high balance is associated with lower churn overall, but not uniformly'}. "
      f"Within the high-balance group, {pct(K['hb_inactive_share_of_hb'])} are inactive (the "
      f"High-Balance Disengagement Rate); inactive high-balance customers churn at {pct(K['hb_inactive_churn'])} "
      f"versus {pct(K['hb_active_churn'])} for active high-balance customers. They account for "
      f"{pct(K['hb_inactive_share_of_churners'])} of all churn.")
    a("")
    a(md_table(pretty(R["balance_activity"])))
    a("")
    a(f"![{figs['fig_balance_activity.png']}](figures/fig_balance_activity.png)")
    a("")
    a(f"**At-risk premium customers.** {num(K['at_risk_total'])} customers are high-balance and inactive; "
      f"{num(K['at_risk_retained'])} of them are still with the bank, holding {num(K['at_risk_retained_balance'])} "
      f"in total balances. The prioritised list is exported as `at_risk_premium_customers.csv`.")
    a("")

    a("### 4.4 Retention strength")
    a("")
    a(f"Retained customers have a mean RSI of {K['rsi_mean_retained']:.1f} and churned customers "
      f"{K['rsi_mean_churned']:.1f}. Churn is {pct(I['rsi_first']['ChurnRate'])} in the {I['rsi_first']['RSITier']} "
      f"tier and {pct(I['rsi_last']['ChurnRate'])} in the {I['rsi_last']['RSITier']} tier"
      f"{', falling at every step up the index' if I['rsi_monotonic'] else ''}. {_sticky_text(R)}")
    a("")
    a(md_table(pretty(R["rsi_tiers"])))
    a("")
    a(f"![{figs['fig_rsi_tiers.png']}](figures/fig_rsi_tiers.png)")
    a("")
    a("**Engagement thresholds.** Churn below versus at-or-above selected RSI cut-offs:")
    a("")
    thr = pretty(R["rsi_thresholds"]).rename(columns={
        "R S I Cutoff": "RSI cut-off", "Customers Below": "Customers below",
        "Churn Rate Below (%)": "Churn below (%)", "Customers At Or Above": "Customers at/above",
        "Churn Rate At Or Above (%)": "Churn at/above (%)"})
    a(md_table(thr))
    a("")
    a("Note: the product component of the RSI is derived from observed retention, so the RSI is a "
      "descriptive relationship-strength measure, not an out-of-sample prediction.")
    a("")

    a("### 4.5 KPI summary")
    a("")
    kp = pd.DataFrame([
        ["Engagement Retention Ratio", f"{K['engagement_retention_ratio']:.2f}",
         "Inactive churn rate / active churn rate"],
        ["Product Depth Index (best count)", f"{R['product_depth'].set_index('NumOfProducts').loc[I['best_k'], 'ProductDepthIndex']:.2f}",
         f"Retention at {I['best_k']} products / retention at 1 product"],
        ["High-Balance Disengagement Rate", pct(K["hb_inactive_share_of_hb"]),
         "Share of high-balance customers who are inactive"],
        ["Credit Card Stickiness Score", f"{K['card_stickiness_pp']:.1f} pp",
         "Churn without card minus churn with card"],
        ["Relationship Strength Index (mean)", f"{df['RSI'].mean():.1f}", "Composite engagement and product score, 0-100"],
    ], columns=["KPI", "Value", "Definition"])
    a(md_table(kp))
    a("")

    a("## 5. Answers to the study questions")
    a("")
    a(f"- **Which behaviours drive retention?** Activity status is the clearest behavioural signal "
      f"({K['engagement_retention_ratio']:.2f}x churn for inactive members), followed by product count.")
    a(f"- **Does product depth reduce churn?** "
      + ("Yes, steadily." if I['monotonic_down'] else
         f"Only up to a point: churn is lowest at {I['best_k']} products and "
         f"{'rises again for ' + ', '.join(str(k) for k in I['risky_counts'] if k != I['best_k']) + ' products' if I['risky_counts'] else 'varies by count'}."))
    a(f"- **Do high balances alone ensure loyalty?** "
      + ("No. High-balance customers churn at least as much as others, and inactivity sharply raises their risk."
         if I['hb_not_safe'] else
         f"No. Although high-balance customers churn less overall, inactive ones churn at {pct(K['hb_inactive_churn'])}."))
    a("")

    a("## 6. Recommendations")
    a("")
    for i, r in enumerate(recommendations(R, I, params), 1):
        a(f"{i}. {r}")
    a("")

    a("## 7. Limitations")
    a("")
    a("- The data are a single cross-sectional snapshot. Associations between engagement and churn are not proof of "
      "causation, and `IsActiveMember` may itself change as a customer prepares to leave.")
    a("- The RSI uses observed retention by product count, so it describes the data it was built on and should be "
      "re-estimated and validated on new data before operational use.")
    a("- High-balance and salary-mismatch thresholds are percentile-based choices; conclusions should be checked "
      "with alternative thresholds (the dashboard allows this).")
    a("- Estimated salary is an estimate, so salary-balance mismatch is a screening signal, not evidence of anything "
      "irregular.")
    a("- Currency and reporting period are not specified in the data.")
    a("")

    a("## 8. Reproducibility")
    a("")
    a("All tables, figures and the text of this paper were generated by `run_pipeline.py` from the supplied dataset. "
      "Re-running the pipeline on updated data regenerates every number. The interactive Streamlit dashboard "
      "(`app.py`) uses the same analysis code.")
    a("")

    a("## Appendix A: Engagement effect by geography")
    a("")
    a(md_table(pretty(R["geo_activity"])))
    a("")
    a("## Appendix B: Lowest-churn segments (active status x products x credit card)")
    a("")
    a(md_table(pretty(R["segments"].head(8))))
    a("")
    return "\n".join(L)


# ----------------------------------------------------------------------------
# executive summary
# ----------------------------------------------------------------------------
def build_exec_summary(R, df, params, author=None):
    K, I = R["kpis"], derive(R, df, params)
    today = _dt.date.today().strftime("%d %B %Y")
    L = []
    a = L.append
    a("# Executive Summary")
    a("")
    a(f"**{TITLE}**")
    a("")
    a(f"Date: {today}" + (f" | Prepared by: {author}" if author else ""))
    a("")
    a("## Purpose")
    a("")
    a(f"Banks hold rich data on how customers use their services, yet retention programmes are often generic. "
      f"This study analysed {num(K['customers'])} customer records to show which behaviours are linked to "
      f"customers leaving and where retention effort should be focused. It contains aggregate analysis only.")
    a("")
    a("## Key findings")
    a("")
    a(f"- **Engagement matters.** {pct(K['overall_churn'])} of customers left. Inactive members left at "
      f"{pct(K['churn_inactive'])} versus {pct(K['churn_active'])} for active members, "
      f"{K['engagement_retention_ratio']:.1f} times as often.")
    a(f"- **More products is not always better.** Customers with {I['best_k']} product"
      f"{'s' if I['best_k'] != 1 else ''} are the most loyal ({pct(I['best_rate'])} left); the highest "
      f"departure rate is at {I['worst_k']} ({pct(I['worst_rate'])}).")
    a(f"- **A large balance does not guarantee loyalty.** High-balance customers left at "
      f"{pct(K['high_balance_churn'])} versus {pct(K['other_balance_churn'])} for others; "
      f"high-balance customers who are inactive left at {pct(K['hb_inactive_churn'])}.")
    a(f"- **Silent risk among premium customers.** {num(K['at_risk_retained'])} high-balance customers who are "
      f"still with the bank show no recent activity, holding {num(K['at_risk_retained_balance'])} in balances.")
    a(f"- **A simple relationship score works.** Customers in the weakest tier left at "
      f"{pct(I['rsi_first']['ChurnRate'])} against {pct(I['rsi_last']['ChurnRate'])} in the strongest tier.")
    a("")
    a("## Recommendations")
    a("")
    for i, r in enumerate(recommendations(R, I, params)[:3], 1):
        a(f"{i}. {r}")
    a("")
    a("## Caveats")
    a("")
    a("The analysis is a snapshot and shows association, not proof of cause. Interventions should be piloted with "
      "control groups before wide roll-out. An interactive dashboard and full research paper accompany this summary.")
    a("")
    return "\n".join(L)


# ----------------------------------------------------------------------------
# markdown -> docx (small converter for the constructs used above)
# ----------------------------------------------------------------------------
def _add_inline(par, text):
    parts = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text)
    for p in parts:
        if not p:
            continue
        if p.startswith("**") and p.endswith("**"):
            par.add_run(p[2:-2]).bold = True
        elif p.startswith("`") and p.endswith("`"):
            r = par.add_run(p[1:-1])
            r.font.name = "Consolas"
        elif p.startswith("*") and p.endswith("*") and len(p) > 2:
            par.add_run(p[1:-1]).italic = True
        else:
            par.add_run(p)


def md_to_docx(md_text, out_path, base_dir):
    from pathlib import Path

    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt

    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(1)
        s.top_margin = s.bottom_margin = Inches(0.9)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)

    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
        elif line.startswith("# "):
            doc.add_heading(line[2:].strip(), 0)
            i += 1
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), 1)
            i += 1
        elif line.startswith("### "):
            doc.add_heading(line[4:].strip(), 2)
            i += 1
        elif line.startswith("!["):
            m = re.match(r"!\[(.*?)\]\((.*?)\)", line)
            path = Path(base_dir) / m.group(2)
            if path.exists():
                doc.add_picture(str(path), width=Inches(5.8))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap = doc.add_paragraph()
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = cap.add_run(f"Figure: {m.group(1)}")
                r.italic = True
                r.font.size = Pt(9)
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= {"-", " "} for c in cells):
                    rows.append(cells)
                i += 1
            t = doc.add_table(rows=len(rows), cols=len(rows[0]))
            t.style = "Light Grid Accent 1"
            for ri, row in enumerate(rows):
                for ci, val in enumerate(row):
                    cell = t.cell(ri, ci)
                    cell.text = ""
                    run = cell.paragraphs[0].add_run(val)
                    run.font.size = Pt(8.5)
                    run.bold = ri == 0
            doc.add_paragraph()
        elif line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            _add_inline(p, line[2:])
            i += 1
        elif re.match(r"\d+\. ", line):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.3)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            _add_inline(p, line)
            i += 1
        else:
            p = doc.add_paragraph()
            _add_inline(p, line)
            i += 1
    doc.save(out_path)
