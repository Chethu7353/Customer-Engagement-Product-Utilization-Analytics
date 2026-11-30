"""Generates a SYNTHETIC dataset with the same columns as the real churn file.

For testing the pipeline / dashboard only. Results from this file are NOT real
findings and must never be reported as such. Use the real dataset for submission.

    python generate_sample_data.py            # writes sample_synthetic.csv
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n = 10000
geo = rng.choice(["France", "Spain", "Germany"], n, p=[0.5, 0.25, 0.25])
age = np.clip(rng.normal(39, 10, n).round(), 18, 85)
tenure = rng.integers(0, 11, n)
balance = np.where(rng.random(n) < 0.36, 0, rng.normal(120000, 30000, n).clip(3000))
products = rng.choice([1, 2, 3, 4], n, p=[0.51, 0.46, 0.025, 0.005])
card = (rng.random(n) < 0.7).astype(int)
active = (rng.random(n) < 0.51).astype(int)
salary = rng.uniform(11, 200000, n).round(2)
z = (-2.6 + 0.07 * (age - 38) - 1.0 * active + (products == 1) * 0.6 - (products == 2) * 1.2
     + (products >= 3) * 2.5 + (geo == "Germany") * 0.8 + (balance > 100000) * 0.3)
exited = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
df = pd.DataFrame({
    "RowNumber": np.arange(1, n + 1), "CustomerId": 15000000 + rng.permutation(n),
    "Surname": rng.choice(["Smith", "Garcia", "Muller", "Rossi", "Dubois"], n),
    "CreditScore": rng.normal(650, 96, n).clip(350, 850).round().astype(int),
    "Geography": geo, "Gender": rng.choice(["Male", "Female"], n), "Age": age.astype(int),
    "Tenure": tenure, "Balance": balance.round(2), "NumOfProducts": products,
    "HasCrCard": card, "IsActiveMember": active, "EstimatedSalary": salary, "Exited": exited})
df.to_csv("sample_synthetic.csv", index=False)
print("wrote sample_synthetic.csv", df.shape, "churn rate", round(exited.mean(), 3))
