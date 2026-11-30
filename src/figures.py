"""Matplotlib figure builders shared by the report pipeline and the dashboard.
Each function takes the results dict from compute_all() and returns a Figure."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

C_MAIN, C_ACTIVE, C_INACTIVE, C_LINE = "#1f4e79", "#2e8b57", "#c0392b", "#555555"


def _label_bars(ax, bars, fmt="{:.1f}%"):
    for b in bars:
        h = b.get_height()
        if np.isfinite(h):
            ax.annotate(fmt.format(h), (b.get_x() + b.get_width() / 2, h),
                        ha="center", va="bottom", fontsize=8, xytext=(0, 2),
                        textcoords="offset points")


def _style(ax, title, ylabel="Churn rate (%)"):
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(bottom=0)


def fig_profiles(R):
    t = R["profiles"]
    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(t["EngagementProfile"].astype(str), t["ChurnRate"] * 100, color=C_MAIN)
    ax.axhline(R["kpis"]["overall_churn"] * 100, color=C_LINE, ls="--", lw=1)
    ax.text(len(t) - 0.5, R["kpis"]["overall_churn"] * 100, " overall", va="bottom",
            ha="right", fontsize=8, color=C_LINE)
    _label_bars(ax, bars)
    _style(ax, "Churn rate by engagement profile")
    ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    return fig


def fig_products(R):
    t = R["products"]
    fig, ax = plt.subplots(figsize=(7, 4))
    x = t["NumOfProducts"].astype(str)
    bars = ax.bar(x, t["ChurnRate"] * 100, color=C_MAIN)
    ax.axhline(R["kpis"]["overall_churn"] * 100, color=C_LINE, ls="--", lw=1)
    _label_bars(ax, bars)
    for i, n in enumerate(t["Customers"]):
        ax.text(i, 0, f"n={n:,}", ha="center", va="bottom", fontsize=7, color="white")
    _style(ax, "Churn rate by number of products")
    ax.set_xlabel("Number of products")
    fig.tight_layout()
    return fig


def _grouped(R, key, index, title):
    t = R[key]
    piv = t.pivot(index=index, columns="Activity", values="ChurnRate") * 100
    fig, ax = plt.subplots(figsize=(7, 4))
    idx = np.arange(len(piv))
    w = 0.38
    for j, (col, colr) in enumerate([("Active", C_ACTIVE), ("Inactive", C_INACTIVE)]):
        if col in piv:
            bars = ax.bar(idx + (j - 0.5) * w, piv[col].values, w, label=col, color=colr)
            _label_bars(ax, bars)
    ax.set_xticks(idx)
    ax.set_xticklabels([str(i) for i in piv.index])
    ax.legend(frameon=False, fontsize=8)
    _style(ax, title)
    fig.tight_layout()
    return fig


def fig_balance_activity(R):
    return _grouped(R, "balance_activity", "BalanceBand", "Churn by balance band and activity status")


def fig_age_activity(R):
    return _grouped(R, "age_activity", "AgeBand", "Churn by age band and activity status")


def fig_rsi_tiers(R):
    t = R["rsi_tiers"]
    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(t["RSITier"].astype(str), t["ChurnRate"] * 100, color=C_MAIN)
    _label_bars(ax, bars)
    for i, n in enumerate(t["Customers"]):
        ax.text(i, 0, f"n={n:,}", ha="center", va="bottom", fontsize=7, color="white")
    _style(ax, "Churn rate by Relationship Strength Index tier")
    ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    return fig


def fig_rsi_hist(df):
    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.linspace(0, 100, 21)
    ax.hist(df.loc[df["Exited"] == 0, "RSI"], bins=bins, alpha=0.7, label="Retained", color=C_ACTIVE)
    ax.hist(df.loc[df["Exited"] == 1, "RSI"], bins=bins, alpha=0.7, label="Churned", color=C_INACTIVE)
    ax.legend(frameon=False)
    _style(ax, "Relationship Strength Index distribution", ylabel="Customers")
    ax.set_xlabel("RSI (0-100)")
    fig.tight_layout()
    return fig


def fig_balance_salary(df, params, max_points=4000):
    sub = df[(df["IsActiveMember"] == 0) & df["HighBalance"]]
    if len(sub) > max_points:
        sub = sub.sample(max_points, random_state=1)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.scatter(sub["EstimatedSalary"], sub["Balance"], s=6, alpha=0.5,
               c=np.where(sub["Exited"] == 1, C_INACTIVE, C_MAIN))
    ax.set_xlabel("Estimated salary")
    ax.set_ylabel("Balance")
    ax.set_title("Inactive high-balance customers (red = churned)", fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


FIGURES_FOR_REPORT = {
    "fig_engagement_profiles.png": ("Churn rate by engagement profile", fig_profiles),
    "fig_products.png": ("Churn rate by number of products", fig_products),
    "fig_balance_activity.png": ("Churn by balance band and activity status", fig_balance_activity),
    "fig_age_activity.png": ("Churn by age band and activity status (age-controlled view)", fig_age_activity),
    "fig_rsi_tiers.png": ("Churn rate by Relationship Strength Index tier", fig_rsi_tiers),
}
