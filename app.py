"""Streamlit dashboard: Customer Engagement & Product Utilization Analytics.

Run:  streamlit run app.py
Data: put the churn CSV in the data/ folder, or upload it in the sidebar.
"""
import io
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.churn_analysis import (PROFILE_ORDER, add_features, compute_all,
                                load_and_validate, pretty)
from src.figures import (fig_age_activity, fig_balance_activity, fig_balance_salary,
                         fig_products, fig_profiles, fig_rsi_hist, fig_rsi_tiers)

ROOT = Path(__file__).resolve().parent

st.set_page_config(page_title="Engagement & Retention Analytics", page_icon="🏦", layout="wide")
st.title("🏦 Customer Engagement & Product Utilization Analytics")
st.caption("Retention strategy through the lens of customer behaviour and relationship strength")


# ----------------------------------------------------------------------------
# data loading (cached)
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading and validating data...")
def load_clean(path_or_bytes):
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    return load_and_validate(src)


@st.cache_data(show_spinner=False)
def featurize(clean_df, balance_threshold):
    return add_features(clean_df, balance_threshold=balance_threshold)


def show(fig):
    st.pyplot(fig)
    plt.close(fig)


def table(df):
    st.dataframe(pretty(df), hide_index=True)


uploaded = st.sidebar.file_uploader("Upload churn dataset (CSV)", type="csv")
default_files = sorted((ROOT / "data").glob("*.csv"))
if uploaded is not None:
    clean, checks = load_clean(uploaded.getvalue())
    source_name = uploaded.name
elif default_files:
    clean, checks = load_clean(str(default_files[0]))
    source_name = default_files[0].name
else:
    st.info("No dataset found. Place the churn CSV in the `data/` folder or upload it in the sidebar.")
    st.stop()

st.sidebar.success(f"Data: {source_name} ({len(clean):,} customers)")
with st.sidebar.expander("Data validation checks"):
    st.dataframe(pd.DataFrame(checks), hide_index=True)

# ----------------------------------------------------------------------------
# sidebar controls
# ----------------------------------------------------------------------------
st.sidebar.header("Filters and thresholds")
default_hb = int(round(clean["Balance"].quantile(0.75), -3))
max_bal = int(clean["Balance"].max()) + 1
hb_threshold = st.sidebar.slider("High-balance threshold", 0, max_bal, min(default_hb, max_bal), step=1000,
                                 help="Customers at or above this balance count as high-balance. Default is the 75th percentile.")
df_all, params = featurize(clean, float(hb_threshold))

profiles = st.sidebar.multiselect("Engagement profile", PROFILE_ORDER, default=PROFILE_ORDER)
geos = st.sidebar.multiselect("Geography", sorted(df_all["Geography"].unique()),
                              default=sorted(df_all["Geography"].unique()))
genders = st.sidebar.multiselect("Gender", sorted(df_all["Gender"].unique()),
                                 default=sorted(df_all["Gender"].unique()))

pmin, pmax = int(df_all["NumOfProducts"].min()), int(df_all["NumOfProducts"].max())
prod_range = (pmin, pmax)
if pmin < pmax:
    prod_range = st.sidebar.slider("Number of products", pmin, pmax, (pmin, pmax))

bmin, bmax = 0, max_bal
bal_range = st.sidebar.slider("Balance range", bmin, bmax, (bmin, bmax), step=1000)
smin, smax = int(df_all["EstimatedSalary"].min()), int(df_all["EstimatedSalary"].max()) + 1
sal_range = st.sidebar.slider("Estimated salary range", smin, smax, (smin, smax), step=1000)

mask = (
    df_all["EngagementProfile"].astype(str).isin(profiles)
    & df_all["Geography"].isin(geos)
    & df_all["Gender"].isin(genders)
    & df_all["NumOfProducts"].between(*prod_range)
    & df_all["Balance"].between(*bal_range)
    & df_all["EstimatedSalary"].between(*sal_range)
)
df = df_all[mask]
if len(df) < 30:
    st.warning("Fewer than 30 customers match the current filters. Widen the filters to see results.")
    st.stop()

R = compute_all(df, params)
K = R["kpis"]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Customers", f"{K['customers']:,}", f"{K['customers'] / len(df_all):.0%} of all")
c2.metric("Overall churn", f"{K['overall_churn']:.1%}")
c3.metric("Engagement Retention Ratio", f"{K['engagement_retention_ratio']:.2f}",
          help="Inactive churn rate divided by active churn rate")
c4.metric("High-Balance Disengagement", f"{K['hb_inactive_share_of_hb']:.1%}" if K["hb_inactive_share_of_hb"] == K["hb_inactive_share_of_hb"] else "n/a",
          help="Share of high-balance customers who are inactive")
c5.metric("Mean RSI", f"{df['RSI'].mean():.1f}", help="Relationship Strength Index, 0-100")

tab1, tab2, tab3, tab4 = st.tabs(["Engagement vs churn", "Product utilization",
                                  "High-value disengaged detector", "Retention strength"])

# ----------------------------------------------------------------------------
with tab1:
    st.subheader("Engagement versus churn")
    a, b = st.columns(2)
    a.metric("Active members churn", f"{K['churn_active']:.1%}")
    b.metric("Inactive members churn", f"{K['churn_inactive']:.1%}")
    left, right = st.columns(2)
    with left:
        show(fig_profiles(R))
        table(R["profiles"])
    with right:
        show(fig_age_activity(R))
        st.caption("Engagement effect within age bands, since age is a known driver of churn.")
    st.markdown("**Engagement effect by geography**")
    table(R["geo_activity"])

# ----------------------------------------------------------------------------
with tab2:
    st.subheader("Product utilization impact")
    left, right = st.columns(2)
    with left:
        show(fig_products(R))
        table(R["products"])
    with right:
        st.markdown("**Product Depth Index** (retention relative to 1-product customers)")
        table(R["product_depth"])
        st.markdown("**Single vs multi-product**")
        table(R["single_vs_multi"])
        st.markdown("**Credit Card Stickiness Score**")
        pp = K["card_stickiness_pp"]
        st.metric("Churn without card minus with card",
                  f"{pp:.1f} pp" if pp == pp else "n/a")
        table(R["card"])

# ----------------------------------------------------------------------------
with tab3:
    st.subheader("High-value disengaged customer detector")
    st.caption(f"High-balance means balance of {params['balance_threshold']:,.0f} or more; "
               f"salary mismatch means balance at least {params['mismatch_threshold']:.1f}x estimated salary.")
    left, right = st.columns(2)
    with left:
        show(fig_balance_activity(R))
    with right:
        show(fig_balance_salary(df, params))

    m1, m2, m3 = st.columns(3)
    m1.metric("High-balance inactive customers", f"{K['at_risk_total']:,}")
    m2.metric("Still with the bank", f"{K['at_risk_retained']:,}")
    m3.metric("Balances at stake", f"{K['at_risk_retained_balance']:,.0f}")

    only_current = st.checkbox("Only customers still with the bank (not yet churned)", value=True)
    min_flags = st.selectbox("Minimum risk flags", [1, 2, 3], index=0,
                             help="1 = inactive high-balance; +1 for a high-churn product count; +1 for salary mismatch")
    risk = R["at_risk"]
    if only_current:
        risk = risk[risk["Exited"] == 0]
    risk = risk[risk["RiskFlags"] >= min_flags]
    st.write(f"{len(risk):,} customers match.")
    st.dataframe(pretty(risk.head(500)), hide_index=True)
    st.download_button("Download list as CSV", risk.to_csv(index=False).encode("utf-8"),
                       file_name="at_risk_premium_customers.csv", mime="text/csv")

# ----------------------------------------------------------------------------
with tab4:
    st.subheader("Retention strength scoring")
    w = params["rsi_weights"]
    st.caption(f"RSI = 100 x ({w['active']:.2f} Active + {w['product']:.2f} ProductScore + "
               f"{w['tenure']:.2f} Tenure/10 + {w['card']:.2f} CreditCard). ProductScore is the observed retention "
               "rate for the customer's product count, rescaled to 0-1.")
    left, right = st.columns(2)
    with left:
        show(fig_rsi_hist(df))
    with right:
        show(fig_rsi_tiers(R))
    st.markdown("**Engagement threshold explorer**")
    cut = st.slider("RSI cut-off", 0, 100, 60)
    below, above = df[df["RSI"] < cut], df[df["RSI"] >= cut]
    t1, t2 = st.columns(2)
    t1.metric(f"Churn below RSI {cut}", f"{below['Exited'].mean():.1%}" if len(below) else "n/a",
              f"{len(below):,} customers", delta_color="off")
    t2.metric(f"Churn at or above RSI {cut}", f"{above['Exited'].mean():.1%}" if len(above) else "n/a",
              f"{len(above):,} customers", delta_color="off")
    st.markdown("**Sticky customer profiles** (churn at or below half the overall rate)")
    if len(R["sticky"]):
        table(R["sticky"])
    else:
        st.write("No sizeable segment meets the sticky definition for the current filters.")
    with st.expander("All segments (active x products x credit card)"):
        table(R["segments"])
