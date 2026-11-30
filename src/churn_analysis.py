"""Core analytics for the Customer Engagement & Product Utilization project.

Only pandas / numpy / math are used (no scipy or scikit-learn), so the module
installs and runs anywhere pandas does.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "CustomerId", "Surname", "CreditScore", "Geography", "Gender", "Age",
    "Tenure", "Balance", "NumOfProducts", "HasCrCard", "IsActiveMember",
    "EstimatedSalary", "Exited",
]
BINARY_COLUMNS = ["HasCrCard", "IsActiveMember", "Exited"]
NUMERIC_COLUMNS = ["CreditScore", "Age", "Tenure", "Balance", "NumOfProducts",
                   "EstimatedSalary"] + BINARY_COLUMNS

PROFILE_ORDER = [
    "Active engaged",
    "Active but low-product",
    "Inactive disengaged",
    "Inactive high-balance",
]
BALANCE_BAND_ORDER = ["Zero balance", "Low", "Medium", "High"]
AGE_BAND_ORDER = ["<30", "30-39", "40-49", "50-59", "60+"]
RSI_TIER_ORDER = ["Weak (<40)", "Moderate (40-60)", "Strong (60-80)", "Elite (80+)"]
DEFAULT_RSI_WEIGHTS = {"active": 0.40, "product": 0.30, "tenure": 0.20, "card": 0.10}


# ----------------------------------------------------------------------------
# 1. Ingestion & validation
# ----------------------------------------------------------------------------
def load_and_validate(source):
    """Load a CSV path / file object / DataFrame, validate, and return
    (clean_df, checks) where checks is a list of dicts for reporting."""
    raw = source.copy() if isinstance(source, pd.DataFrame) else pd.read_csv(source)
    raw.columns = [str(c).strip() for c in raw.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"Dataset is missing required column(s): {missing}")

    checks = []

    def add(name, ok, detail):
        checks.append({"Check": name, "Result": "PASS" if ok else "FIXED / WARNING",
                       "Detail": detail})

    df = raw[REQUIRED_COLUMNS].copy()
    n0 = len(df)
    add("Required columns present", True,
        f"All {len(REQUIRED_COLUMNS)} required columns found; {n0:,} rows loaded")

    for c in NUMERIC_COLUMNS:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    analysis_cols = [c for c in REQUIRED_COLUMNS if c != "Surname"]
    n_null = int(df[analysis_cols].isna().any(axis=1).sum())
    df = df.dropna(subset=analysis_cols)
    add("No missing values in analysis fields", n_null == 0,
        "No missing values" if n_null == 0 else f"{n_null:,} rows with missing values removed")

    n_dup = int(df.duplicated("CustomerId").sum())
    df = df.drop_duplicates("CustomerId", keep="first")
    add("CustomerId is unique", n_dup == 0,
        "No duplicate customer IDs" if n_dup == 0 else f"{n_dup:,} duplicate customer rows removed")

    for c in BINARY_COLUMNS:
        bad = int((~df[c].isin([0, 1])).sum())
        df = df[df[c].isin([0, 1])]
        add(f"{c} is strictly binary (0/1)", bad == 0,
            "All values are 0 or 1" if bad == 0 else f"{bad:,} rows with invalid values removed")

    valid_products = (df["NumOfProducts"] >= 1) & (df["NumOfProducts"] % 1 == 0)
    bad = int((~valid_products).sum())
    df = df[valid_products]
    if len(df):
        lo, hi = int(df["NumOfProducts"].min()), int(df["NumOfProducts"].max())
        rng = f"Range {lo}-{hi}"
    else:
        rng = "no valid rows"
    add("NumOfProducts is a positive integer", bad == 0,
        rng if bad == 0 else f"{bad:,} invalid rows removed; {rng}")

    neg_bal = int((df["Balance"] < 0).sum())
    add("Balance is non-negative", neg_bal == 0,
        "No negative balances" if neg_bal == 0 else f"{neg_bal:,} negative balances (kept)")
    odd_age = int(((df["Age"] < 18) | (df["Age"] > 100)).sum())
    add("Age within 18-100", odd_age == 0,
        "All ages plausible" if odd_age == 0 else f"{odd_age:,} implausible ages (kept)")
    geos = sorted(df["Geography"].dropna().astype(str).unique().tolist())
    add("Geography limited to France / Spain / Germany",
        set(geos) <= {"France", "Spain", "Germany"}, ", ".join(geos))

    rate = float(df["Exited"].mean()) if len(df) else float("nan")
    ok = len(df) > 0 and 0 < rate < 0.9 and df["Exited"].nunique() == 2
    add("Churn label (Exited) has both classes and a plausible rate", ok,
        f"Overall churn rate {rate:.1%}")

    for c in BINARY_COLUMNS + ["NumOfProducts"]:
        df[c] = df[c].astype(int)
    add("Final analysis dataset", True, f"{len(df):,} customers retained of {n0:,} loaded")
    return df.reset_index(drop=True), checks


# ----------------------------------------------------------------------------
# 2. Feature engineering: engagement profiles, bands, RSI
# ----------------------------------------------------------------------------
def add_features(df, balance_threshold=None, mismatch_threshold=None, weights=None):
    """Add profiles, bands, salary-mismatch flag and the Relationship Strength
    Index. Returns (df, params); params records every threshold used."""
    df = df.copy()
    weights = weights or DEFAULT_RSI_WEIGHTS

    if balance_threshold is None:
        balance_threshold = float(df["Balance"].quantile(0.75))
    df["HighBalance"] = df["Balance"] >= balance_threshold

    active = df["IsActiveMember"] == 1
    # Mutually exclusive, evaluated in priority order (documented in the paper)
    profile = np.select(
        [~active & df["HighBalance"], active & (df["NumOfProducts"] == 1), active],
        ["Inactive high-balance", "Active but low-product", "Active engaged"],
        default="Inactive disengaged",
    )
    df["EngagementProfile"] = pd.Categorical(profile, PROFILE_ORDER, ordered=True)
    df["Activity"] = np.where(active, "Active", "Inactive")

    pos = df.loc[df["Balance"] > 0, "Balance"]
    median_pos = float(pos.median()) if len(pos) else 0.0
    low_cut = min(median_pos, balance_threshold)
    band = np.select(
        [df["Balance"] <= 0, df["Balance"] >= balance_threshold, df["Balance"] < low_cut],
        ["Zero balance", "High", "Low"], default="Medium")
    df["BalanceBand"] = pd.Categorical(band, BALANCE_BAND_ORDER, ordered=True)

    df["AgeBand"] = pd.cut(df["Age"], [-np.inf, 30, 40, 50, 60, np.inf], right=False,
                           labels=AGE_BAND_ORDER)

    # Salary-balance mismatch: balance very large relative to declared salary
    sal = df["EstimatedSalary"].where(df["EstimatedSalary"] > 0)
    df["BalanceToSalary"] = df["Balance"] / sal
    if mismatch_threshold is None:
        r = df.loc[df["Balance"] > 0, "BalanceToSalary"].dropna()
        mismatch_threshold = float(r.quantile(0.90)) if len(r) else float("inf")
    df["SalaryMismatch"] = (df["Balance"] > 0) & (df["BalanceToSalary"] >= mismatch_threshold)

    # Relationship Strength Index (0-100)
    ret_by_products = 1 - df.groupby("NumOfProducts")["Exited"].mean()
    lo, hi = ret_by_products.min(), ret_by_products.max()
    norm = (ret_by_products - lo) / (hi - lo) if hi > lo else ret_by_products * 0 + 0.5
    df["ProductScore"] = df["NumOfProducts"].map(norm).astype(float)
    df["TenureScore"] = (df["Tenure"] / 10).clip(0, 1)
    df["RSI"] = 100 * (weights["active"] * df["IsActiveMember"]
                       + weights["product"] * df["ProductScore"]
                       + weights["tenure"] * df["TenureScore"]
                       + weights["card"] * df["HasCrCard"])
    df["RSITier"] = pd.cut(df["RSI"], [-np.inf, 40, 60, 80, np.inf], right=False,
                           labels=RSI_TIER_ORDER)

    params = {
        "balance_threshold": float(balance_threshold),
        "mismatch_threshold": float(mismatch_threshold),
        "rsi_weights": dict(weights),
        "product_retention": {int(k): float(v) for k, v in ret_by_products.items()},
    }
    return df, params


# ----------------------------------------------------------------------------
# 3. Helpers
# ----------------------------------------------------------------------------
def _rate(df, mask):
    sub = df.loc[mask, "Exited"]
    return float(sub.mean()) if len(sub) else float("nan")


def _div(a, b):
    if b is None or pd.isna(b) or pd.isna(a) or float(b) == 0:
        return float("nan")
    return float(a) / float(b)


def churn_table(df, by):
    g = df.groupby(by, observed=True)["Exited"].agg(
        Customers="size", Churned="sum", ChurnRate="mean").reset_index()
    g["RetentionRate"] = 1 - g["ChurnRate"]
    return g


def chi_square_2x2(df, group_col, target="Exited"):
    """Pearson chi-square test of independence for a 2-level column (df=1).
    p-value uses the closed form p = erfc(sqrt(chi2 / 2))."""
    ct = pd.crosstab(df[group_col], df[target])
    if ct.shape != (2, 2):
        return {"chi2": float("nan"), "p_value": float("nan")}
    obs = ct.values.astype(float)
    exp = obs.sum(1, keepdims=True) * obs.sum(0, keepdims=True) / obs.sum()
    if (exp == 0).any():
        return {"chi2": float("nan"), "p_value": float("nan")}
    chi2 = float(((obs - exp) ** 2 / exp).sum())
    return {"chi2": chi2, "p_value": float(math.erfc(math.sqrt(chi2 / 2)))}


def _spaced(name):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return s.replace("R S I", "RSI")


def pretty(df):
    """Display copy: rate columns -> percentages, readable column names."""
    out = df.copy()
    ren = {}
    for c in list(out.columns):
        if c.endswith("Rate"):
            out[c] = (out[c] * 100).round(1)
            ren[c] = f"{_spaced(c)} (%)"
        elif c.endswith("Index"):
            out[c] = out[c].round(2)
            ren[c] = _spaced(c)
        elif c in ("Balance", "EstimatedSalary"):
            out[c] = out[c].round(0)
            ren[c] = _spaced(c)
        elif c == "RSI":
            out[c] = out[c].round(1)
        else:
            ren[c] = _spaced(c)
    return out.rename(columns=ren)


# ----------------------------------------------------------------------------
# 4. Full analysis
# ----------------------------------------------------------------------------
def premium_at_risk(df):
    """High-balance customers who are inactive, with extra risk flags."""
    overall = df["Exited"].mean()
    pt = churn_table(df, "NumOfProducts")
    risky = pt.loc[(pt["ChurnRate"] > overall) & (pt["Customers"] >= 30), "NumOfProducts"].tolist()
    out = df[df["HighBalance"] & (df["IsActiveMember"] == 0)].copy()
    out["FlagRiskyProductCount"] = out["NumOfProducts"].isin(risky)
    out["FlagSalaryMismatch"] = out["SalaryMismatch"]
    out["RiskFlags"] = (1 + out["FlagRiskyProductCount"].astype(int)
                        + out["FlagSalaryMismatch"].astype(int))
    cols = ["CustomerId", "Surname", "Geography", "Gender", "Age", "Tenure", "Balance",
            "EstimatedSalary", "NumOfProducts", "HasCrCard", "RSI", "FlagRiskyProductCount",
            "FlagSalaryMismatch", "RiskFlags", "Exited"]
    return out[cols].sort_values(["RiskFlags", "Balance"], ascending=False).reset_index(drop=True)


def compute_all(df, params):
    """Run every analysis block; returns a dict of tables plus a KPI dict."""
    R = {}
    overall = float(df["Exited"].mean())
    n = len(df)
    active = df["IsActiveMember"] == 1

    R["profiles"] = churn_table(df, "EngagementProfile")
    R["activity"] = churn_table(df, "Activity")
    R["products"] = churn_table(df, "NumOfProducts")

    pt = R["products"].copy()
    base = pt.loc[pt["NumOfProducts"] == 1, "RetentionRate"]
    base = float(base.iloc[0]) if len(base) else 1 - overall
    pt["ProductDepthIndex"] = pt["RetentionRate"] / base if base else np.nan
    R["product_depth"] = pt[["NumOfProducts", "Customers", "RetentionRate", "ProductDepthIndex"]]

    df2 = df.assign(ProductGroup=np.where(df["NumOfProducts"] == 1, "Single product",
                                          "Multi-product (2+)"))
    R["single_vs_multi"] = churn_table(df2, "ProductGroup")

    df3 = df.assign(CreditCard=np.where(df["HasCrCard"] == 1, "Has credit card", "No credit card"))
    R["card"] = churn_table(df3, "CreditCard")
    R["card_activity"] = churn_table(df3, ["CreditCard", "Activity"])

    R["balance_activity"] = churn_table(df, ["BalanceBand", "Activity"])
    R["age_activity"] = churn_table(df, ["AgeBand", "Activity"])
    R["geo_activity"] = churn_table(df, ["Geography", "Activity"])
    tenure_band = pd.cut(df["Tenure"], [-1, 2, 5, 8, 100],
                         labels=["0-2 yrs", "3-5 yrs", "6-8 yrs", "9+ yrs"])
    R["tenure"] = churn_table(df.assign(TenureBand=tenure_band), "TenureBand")
    R["rsi_tiers"] = churn_table(df, "RSITier")

    rows = []
    for cut in range(10, 100, 10):
        below, above = df["RSI"] < cut, df["RSI"] >= cut
        rows.append({"RSICutoff": cut, "CustomersBelow": int(below.sum()),
                     "ChurnRateBelow": _rate(df, below),
                     "CustomersAtOrAbove": int(above.sum()),
                     "ChurnRateAtOrAbove": _rate(df, above)})
    R["rsi_thresholds"] = pd.DataFrame(rows)

    seg = df.groupby(["IsActiveMember", "NumOfProducts", "HasCrCard"])["Exited"].agg(
        Customers="size", ChurnRate="mean").reset_index()
    seg = seg[seg["Customers"] >= max(50, int(0.01 * n))].sort_values("ChurnRate").reset_index(drop=True)
    R["segments"] = seg
    R["sticky"] = seg[seg["ChurnRate"] <= 0.5 * overall].reset_index(drop=True)

    R["at_risk"] = premium_at_risk(df)

    hb = df["HighBalance"]
    hb_inact = hb & ~active
    chi = chi_square_2x2(df, "IsActiveMember")
    card, nocard = _rate(df, df["HasCrCard"] == 1), _rate(df, df["HasCrCard"] == 0)
    churners = int(df["Exited"].sum())
    retained_risk = R["at_risk"][R["at_risk"]["Exited"] == 0]
    c_act, c_inact = _rate(df, active), _rate(df, ~active)
    R["kpis"] = {
        "customers": n,
        "overall_churn": overall,
        "churn_active": c_act,
        "churn_inactive": c_inact,
        "engagement_retention_ratio": _div(c_inact, c_act),
        "chi2_activity": chi["chi2"],
        "p_value_activity": chi["p_value"],
        "share_active": float(active.mean()),
        "high_balance_share": float(hb.mean()),
        "high_balance_churn": _rate(df, hb),
        "other_balance_churn": _rate(df, ~hb),
        "hb_inactive_share_of_hb": _div(hb_inact.sum(), hb.sum()),
        "hb_inactive_churn": _rate(df, hb_inact),
        "hb_active_churn": _rate(df, hb & active),
        "hb_inactive_share_of_churners": _div(df.loc[hb_inact, "Exited"].sum(), churners),
        "card_churn": card,
        "no_card_churn": nocard,
        "card_stickiness_pp": (nocard - card) * 100 if not (pd.isna(card) or pd.isna(nocard)) else float("nan"),
        "rsi_mean_retained": float(df.loc[df["Exited"] == 0, "RSI"].mean()),
        "rsi_mean_churned": float(df.loc[df["Exited"] == 1, "RSI"].mean()) if churners else float("nan"),
        "at_risk_total": int(len(R["at_risk"])),
        "at_risk_retained": int(len(retained_risk)),
        "at_risk_retained_balance": float(retained_risk["Balance"].sum()),
        "single_product_churn": _rate(df, df["NumOfProducts"] == 1),
        "multi_product_churn": _rate(df, df["NumOfProducts"] > 1),
    }
    return R
