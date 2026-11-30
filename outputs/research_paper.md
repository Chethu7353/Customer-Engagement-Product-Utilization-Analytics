# Customer Engagement & Product Utilization Analytics for Retention Strategy

**Research paper: exploratory analysis, insights and recommendations**

Prepared for: Unified Mentor / The European Central Bank project brief
Prepared by: Antigravity Analytics
Date: 30 November 2026

## Abstract

This study examines 10,000 bank customers to understand how engagement and product utilization relate to churn (overall churn 10.3%). Inactive members churn at 14.4% compared with 6.4% for active members (2.24x; chi-square test, p < 0.001). Churn is lowest for customers holding 2 products (3.0%) and highest at 4 (47.5%), so product depth does not reduce churn in a straight line. High-balance customers churn at 11.8% versus 9.9% for others, and 1,017 high-balance, inactive customers are still with the bank. A composite Relationship Strength Index (RSI) separates retained customers (mean 63.7) from churned customers (mean 49.9). The paper closes with targeted recommendations.

## 1. Introduction and objectives

Customers can look financially strong, with a high balance or salary, and still leave because they are disengaged, use few products or have a shallow relationship with the bank. Retention strategy is often generic because the link between behaviour and churn is not quantified. This study evaluates retention through customer behaviour and relationship strength rather than demographics.

**Primary objectives**

- Evaluate the relationship between engagement and churn.
- Measure the retention impact of product count and product mix.
- Identify disengaged yet high-value customers.

**Secondary objectives:** support engagement-driven retention strategies, improve product bundling decisions and reduce silent churn among premium customers.

## 2. Data and validation

The dataset contains one row per customer with demographics (geography, gender, age), financial fields (credit score, balance, estimated salary), relationship fields (tenure, number of products, credit-card ownership, activity status) and the churn label `Exited`. Validation results:

| Check | Result | Detail |
| --- | --- | --- |
| Required columns present | PASS | All 13 required columns found; 10,000 rows loaded |
| No missing values in analysis fields | PASS | No missing values |
| CustomerId is unique | PASS | No duplicate customer IDs |
| HasCrCard is strictly binary (0/1) | PASS | All values are 0 or 1 |
| IsActiveMember is strictly binary (0/1) | PASS | All values are 0 or 1 |
| Exited is strictly binary (0/1) | PASS | All values are 0 or 1 |
| NumOfProducts is a positive integer | PASS | Range 1-4 |
| Balance is non-negative | PASS | No negative balances |
| Age within 18-100 | PASS | All ages plausible |
| Geography limited to France / Spain / Germany | PASS | France, Germany, Spain |
| Churn label (Exited) has both classes and a plausible rate | PASS | Overall churn rate 10.3% |
| Final analysis dataset | PASS | 10,000 customers retained of 10,000 loaded |

## 3. Methodology

1. **Ingestion and validation** (Section 2): schema check, missing values, duplicate customers, binary consistency of `HasCrCard`, `IsActiveMember` and `Exited`, product-count range and churn-label sanity.
2. **Engagement classification.** Four mutually exclusive profiles are assigned in priority order. *High balance* means a balance at or above 127,864 (the 75th percentile). (i) **Inactive high-balance**: inactive and high balance; (ii) **Active but low-product**: active with one product; (iii) **Active engaged**: active with two or more products; (iv) **Inactive disengaged**: all remaining inactive customers.
3. **Product utilization analysis.** Churn by number of products, single versus multi-product retention and a Product Depth Index (retention at k products divided by retention at one product).
4. **Financial commitment versus engagement.** Balance bands crossed with activity; a salary-balance mismatch flag for balances at least 5.8 times estimated salary (the 90th percentile among customers with a balance); at-risk premium customers are high-balance, inactive customers.
5. **Retention strength.** The Relationship Strength Index is RSI = 100 x (0.40 x Active + 0.30 x ProductScore + 0.20 x min(Tenure/10, 1) + 0.10 x CreditCard). ProductScore is the observed retention rate for the customer's product count, rescaled to 0-1. Tiers: Weak (<40), Moderate (40-60), Strong (60-80), Elite (80+).
6. **Statistics.** Pearson chi-square test of independence (1 degree of freedom) for activity versus churn. Because age is a known confounder of churn, engagement effects are also shown within age bands.

## 4. Findings

### 4.1 Engagement and churn

51% of customers are active members. Inactive customers churn more than active customers: 14.4% versus 6.4% (Engagement Retention Ratio 2.24; chi-square = 171.0, p < 0.001).

| Engagement Profile | Customers | Churned | Churn Rate (%) | Retention Rate (%) |
| --- | --- | --- | --- | --- |
| Active engaged | 2,498 | 89 | 3.6 | 96.4 |
| Active but low-product | 2,595 | 239 | 9.2 | 90.8 |
| Inactive disengaged | 3,692 | 509 | 13.8 | 86.2 |
| Inactive high-balance | 1,215 | 198 | 16.3 | 83.7 |

![Churn rate by engagement profile](figures/fig_engagement_profiles.png)

Controlling for age, inactive customers churn more than active customers in 5 of 5 age bands, so the engagement effect is not simply an age effect.

![Churn by age band and activity status (age-controlled view)](figures/fig_age_activity.png)

### 4.2 Product utilization

Single-product customers churn at 15.0% and multi-product customers (two or more) at 5.5%. By count, churn is lowest at 2 products (3.0%) and highest at 4 (47.5%). The relationship is **not monotonic**: holding more products does not automatically mean lower churn. Product counts with churn above the overall rate: 1, 3, 4.

| Num Of Products | Customers | Churned | Churn Rate (%) | Retention Rate (%) |
| --- | --- | --- | --- | --- |
| 1 | 5,117 | 768 | 15.0 | 85.0 |
| 2 | 4,588 | 136 | 3.0 | 97.0 |
| 3 | 255 | 112 | 43.9 | 56.1 |
| 4 | 40 | 19 | 47.5 | 52.5 |

![Churn rate by number of products](figures/fig_products.png)

**Product Depth Index** (retention relative to single-product customers = 1.00):

| Num Of Products | Customers | Retention Rate (%) | Product Depth Index |
| --- | --- | --- | --- |
| 1 | 5,117 | 85.0 | 1.00 |
| 2 | 4,588 | 97.0 | 1.14 |
| 3 | 255 | 56.1 | 0.66 |
| 4 | 40 | 52.5 | 0.62 |

**Credit Card Stickiness Score.** Customers with a credit card churn at 10.0% versus 11.1% without, a difference of 1.1 percentage points (a weak effect).

| Credit Card | Customers | Churned | Churn Rate (%) | Retention Rate (%) |
| --- | --- | --- | --- | --- |
| Has credit card | 6,927 | 694 | 10.0 | 90.0 |
| No credit card | 3,073 | 341 | 11.1 | 88.9 |

### 4.3 Financial commitment versus engagement

High-balance customers (25% of the base) churn at 11.8% compared with 9.9% for other customers, so a high balance does **not** by itself ensure loyalty. Within the high-balance group, 48.6% are inactive (the High-Balance Disengagement Rate); inactive high-balance customers churn at 16.3% versus 7.5% for active high-balance customers. They account for 19.1% of all churn.

| Balance Band | Activity | Customers | Churned | Churn Rate (%) | Retention Rate (%) |
| --- | --- | --- | --- | --- | --- |
| Zero balance | Active | 1,838 | 109 | 5.9 | 94.1 |
| Zero balance | Inactive | 1,744 | 217 | 12.4 | 87.6 |
| Low | Active | 1,614 | 103 | 6.4 | 93.6 |
| Low | Inactive | 1,595 | 226 | 14.2 | 85.8 |
| Medium | Active | 356 | 20 | 5.6 | 94.4 |
| Medium | Inactive | 353 | 66 | 18.7 | 81.3 |
| High | Active | 1,285 | 96 | 7.5 | 92.5 |
| High | Inactive | 1,215 | 198 | 16.3 | 83.7 |

![Churn by balance band and activity status](figures/fig_balance_activity.png)

**At-risk premium customers.** 1,215 customers are high-balance and inactive; 1,017 of them are still with the bank, holding 151,468,497 in total balances. The prioritised list is exported as `at_risk_premium_customers.csv`.

### 4.4 Retention strength

Retained customers have a mean RSI of 63.7 and churned customers 49.9. Churn is 22.1% in the Weak (<40) tier and 4.8% in the Elite (80+) tier, falling at every step up the index. The stickiest sizeable segments are active members with 2 products and a credit card (2.0% churn, 1,626 customers); active members with 2 products and no credit card (2.3% churn, 725 customers); inactive members with 2 products and no credit card (3.8% churn, 691 customers).

| RSITier | Customers | Churned | Churn Rate (%) | Retention Rate (%) |
| --- | --- | --- | --- | --- |
| Weak (<40) | 1,939 | 429 | 22.1 | 77.9 |
| Moderate (40-60) | 2,900 | 286 | 9.9 | 90.1 |
| Strong (60-80) | 2,075 | 171 | 8.2 | 91.8 |
| Elite (80+) | 3,086 | 149 | 4.8 | 95.2 |

![Churn rate by Relationship Strength Index tier](figures/fig_rsi_tiers.png)

**Engagement thresholds.** Churn below versus at-or-above selected RSI cut-offs:

| RSICutoff | Customers below | Churn Rate Below | Customers at/above | Churn Rate At Or Above |
| --- | --- | --- | --- | --- |
| 10 | 15 | 0.73 | 9,985 | 0.10 |
| 20 | 74 | 0.61 | 9,926 | 0.10 |
| 30 | 499 | 0.32 | 9,501 | 0.09 |
| 40 | 1,939 | 0.22 | 8,061 | 0.08 |
| 50 | 3,868 | 0.16 | 6,132 | 0.07 |
| 60 | 4,839 | 0.15 | 5,161 | 0.06 |
| 70 | 5,408 | 0.15 | 4,592 | 0.05 |
| 80 | 6,914 | 0.13 | 3,086 | 0.05 |
| 90 | 9,089 | 0.11 | 911 | 0.04 |

Note: the product component of the RSI is derived from observed retention, so the RSI is a descriptive relationship-strength measure, not an out-of-sample prediction.

### 4.5 KPI summary

| KPI | Value | Definition |
| --- | --- | --- |
| Engagement Retention Ratio | 2.24 | Inactive churn rate / active churn rate |
| Product Depth Index (best count) | 1.14 | Retention at 2 products / retention at 1 product |
| High-Balance Disengagement Rate | 48.6% | Share of high-balance customers who are inactive |
| Credit Card Stickiness Score | 1.1 pp | Churn without card minus churn with card |
| Relationship Strength Index (mean) | 62.3 | Composite engagement and product score, 0-100 |

## 5. Answers to the study questions

- **Which behaviours drive retention?** Activity status is the clearest behavioural signal (2.24x churn for inactive members), followed by product count.
- **Does product depth reduce churn?** Only up to a point: churn is lowest at 2 products and rises again for 1, 3, 4 products.
- **Do high balances alone ensure loyalty?** No. High-balance customers churn at least as much as others, and inactivity sharply raises their risk.

## 6. Recommendations

1. **Make activation the first retention lever.** Inactive members churn at 14.4% against 6.4% for active members (2.24x). Build re-activation journeys (usage nudges, digital onboarding, salary-account switching offers) for the 49% of customers who are inactive.
2. **Aim cross-sell at the depth with the best retention (2 products, 3.0% churn)**, not simply at more products. Treat 3 and 4-product holders as a watch-list rather than a success story: their churn is above the overall rate, so review bundle design and servicing quality for them.
3. **Run a relationship-manager outreach programme for premium inactive customers.** 1,017 customers still with the bank hold high balances (at or above 127,864) yet are inactive, together holding 151,468,497 in balances. Prioritise those carrying extra flags (risky product count, balance far above salary).
4. **Do not rely on credit cards as a retention tool.** Card ownership changes churn by only 1.1 percentage points.
5. **Monitor the Relationship Strength Index monthly** and trigger outreach when a customer slips into the Weak tier; validate each intervention with a controlled pilot before national roll-out.

## 7. Limitations

- The data are a single cross-sectional snapshot. Associations between engagement and churn are not proof of causation, and `IsActiveMember` may itself change as a customer prepares to leave.
- The RSI uses observed retention by product count, so it describes the data it was built on and should be re-estimated and validated on new data before operational use.
- High-balance and salary-mismatch thresholds are percentile-based choices; conclusions should be checked with alternative thresholds (the dashboard allows this).
- Estimated salary is an estimate, so salary-balance mismatch is a screening signal, not evidence of anything irregular.
- Currency and reporting period are not specified in the data.

## 8. Reproducibility

All tables, figures and the text of this paper were generated by `run_pipeline.py` from the supplied dataset. Re-running the pipeline on updated data regenerates every number. The interactive Streamlit dashboard (`app.py`) uses the same analysis code.

## Appendix A: Engagement effect by geography

| Geography | Activity | Customers | Churned | Churn Rate (%) | Retention Rate (%) |
| --- | --- | --- | --- | --- | --- |
| France | Active | 2,584 | 161 | 6.2 | 93.8 |
| France | Inactive | 2,431 | 296 | 12.2 | 87.8 |
| Germany | Active | 1,193 | 121 | 10.1 | 89.9 |
| Germany | Inactive | 1,249 | 265 | 21.2 | 78.8 |
| Spain | Active | 1,316 | 46 | 3.5 | 96.5 |
| Spain | Inactive | 1,227 | 146 | 11.9 | 88.1 |

## Appendix B: Lowest-churn segments (active status x products x credit card)

| Is Active Member | Num Of Products | Has Cr Card | Customers | Churn Rate (%) |
| --- | --- | --- | --- | --- |
| 1 | 2 | 1 | 1,626 | 2.0 |
| 1 | 2 | 0 | 725 | 2.3 |
| 0 | 2 | 0 | 691 | 3.8 |
| 0 | 2 | 1 | 1,546 | 3.9 |
| 1 | 1 | 1 | 1,809 | 9.0 |
| 1 | 1 | 0 | 786 | 9.8 |
| 0 | 1 | 1 | 1,743 | 20.2 |
| 0 | 1 | 0 | 779 | 22.7 |
