# Customer Engagement & Product Utilization Analytics for Retention Strategy

Research paper generator, Streamlit dashboard and executive summary for the
Unified Mentor / European Central Bank churn project.

## Folder layout

```
app.py                    Streamlit dashboard
run_pipeline.py           Runs the analysis, writes the paper, summary, figures and tables
src/churn_analysis.py     Validation, engagement profiles, KPIs, RSI, statistics
src/figures.py            Chart builders (used by the paper and the dashboard)
src/report.py             Builds the paper and executive summary text, and the Word files
generate_sample_data.py   Makes SYNTHETIC test data (for trying the tools only)
data/                     <- put the real churn CSV here
outputs/                  <- deliverables are written here
```

## Setup (Windows PowerShell or any shell)

```
pip install -r requirements.txt
```

No scipy or scikit-learn is needed. Only pandas, numpy, matplotlib, streamlit and python-docx.

## Run

1. Download the dataset from the "Access Dataset" link in the project brief and save it as
   `data/Churn_Modelling.csv` (any CSV name in `data/` works).
   Required columns: CustomerId, Surname, CreditScore, Geography, Gender, Age, Tenure, Balance,
   NumOfProducts, HasCrCard, IsActiveMember, EstimatedSalary, Exited. Extra columns such as
   RowNumber are ignored.
2. Generate the deliverables:

   ```
   python run_pipeline.py --data data/Churn_Modelling.csv --author "Your Name"
   ```

   This writes to `outputs/`:
   - `research_paper.docx` (and `.md`): EDA, findings, KPIs, recommendations, limitations
   - `executive_summary.docx` (and `.md`): plain-language summary for non-technical stakeholders
   - `figures/` and `tables/` (CSV for every table, including `at_risk_premium_customers.csv`)
   - `kpis.json`, `data_validation.csv`

   Every number and every directional statement in the paper is generated from the data,
   so the documents always match the dataset you supply.
3. Launch the dashboard:

   ```
   streamlit run app.py
   ```

   The sidebar also lets you upload a CSV directly.

## What is implemented (mapped to the brief)

| Brief requirement | Where |
| --- | --- |
| Data ingestion and validation | `load_and_validate`, section 2 of the paper |
| Four engagement profiles | `add_features` (`EngagementProfile`) |
| Churn by product count, single vs multi-product, depth vs churn | `compute_all`, section 4.2 |
| Balance vs activity, salary-balance mismatch, at-risk premium customers | section 4.3, dashboard tab 3 |
| Sticky profiles, engagement tiers and thresholds | section 4.4, dashboard tab 4 |
| KPIs: Engagement Retention Ratio, Product Depth Index, High-Balance Disengagement Rate, Credit Card Stickiness Score, Relationship Strength Index | section 4.5 and dashboard |
| Dashboard filters: engagement, product-count slider, balance and salary thresholds | sidebar of `app.py` |

## Definitions

- **High balance**: balance at or above the 75th percentile (adjustable in the dashboard or with `--balance-threshold`).
- **Profiles** (mutually exclusive, in priority order): Inactive high-balance, Active but low-product (1 product), Active engaged (2+ products), Inactive disengaged.
- **RSI** = 100 x (0.40 Active + 0.30 ProductScore + 0.20 min(Tenure/10, 1) + 0.10 CreditCard). ProductScore is the observed retention rate for the customer's product count rescaled to 0-1, so the RSI is descriptive, not an out-of-sample predictor.

## Note on synthetic data

`generate_sample_data.py` creates fake data with the same columns so the tools can be tried
without the real file. Never submit results produced from it.
