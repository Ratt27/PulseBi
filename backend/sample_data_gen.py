"""Generate realistic built-in sample datasets (Retail Sales & Customer Churn)."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"


def generate_retail_sales(seed: int = 42, n_rows: int = 720) -> pd.DataFrame:
    """Create a 24-month daily/store-level Retail Sales dataset with seasonality,
    missing values, and realistic outliers so auto-profiling can demonstrate cleaning."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=n_rows, freq="D")

    regions = ["North", "South", "East", "West"]
    categories = ["Electronics", "Apparel", "Home & Garden", "Beauty", "Sports"]
    channels = ["Online", "In-Store", "Marketplace"]
    customer_tiers = ["VIP", "Regular", "New"]

    region_mult = {"North": 1.08, "South": 0.94, "East": 1.12, "West": 1.02}
    cat_base = {
        "Electronics": 4800,
        "Apparel": 2300,
        "Home & Garden": 3100,
        "Beauty": 1900,
        "Sports": 2700,
    }
    cat_margin = {
        "Electronics": 0.21,
        "Apparel": 0.44,
        "Home & Garden": 0.36,
        "Beauty": 0.52,
        "Sports": 0.38,
    }
    channel_mult = {"Online": 1.14, "In-Store": 0.96, "Marketplace": 1.05}

    region = rng.choice(regions, size=n_rows, p=[0.27, 0.22, 0.28, 0.23])
    category = rng.choice(categories, size=n_rows, p=[0.24, 0.22, 0.19, 0.17, 0.18])
    channel = rng.choice(channels, size=n_rows, p=[0.42, 0.36, 0.22])
    tier = rng.choice(customer_tiers, size=n_rows, p=[0.20, 0.55, 0.25])

    day_of_year = dates.dayofyear.to_numpy()
    day_of_week = dates.dayofweek.to_numpy()
    trend = np.linspace(0.92, 1.24, n_rows)
    annual_seasonality = 1.0 + 0.18 * np.sin(2 * np.pi * (day_of_year - 80) / 365.25)
    holiday_boost = np.where((dates.month == 11) | (dates.month == 12), 1.28, 1.0)
    weekend_boost = np.where(day_of_week >= 5, 1.14, 0.97)

    discount_pct = np.clip(rng.normal(11.5, 6.2, size=n_rows), 0, 38).round(1)
    ad_spend = np.clip(rng.gamma(shape=4.0, scale=140.0, size=n_rows), 120, 2200).round(2)
    promo_flag = rng.choice([0, 1], size=n_rows, p=[0.68, 0.32])
    stockout_risk = np.clip(rng.beta(2, 8, size=n_rows), 0.01, 0.95).round(3)

    base = np.array([cat_base[c] for c in category], dtype=float)
    r_mult = np.array([region_mult[r] for r in region], dtype=float)
    ch_mult = np.array([channel_mult[c] for c in channel], dtype=float)
    margin = np.array([cat_margin[c] for c in category], dtype=float)

    revenue = (
        base
        * r_mult
        * ch_mult
        * trend
        * annual_seasonality
        * holiday_boost
        * weekend_boost
        * (1.0 + 0.00055 * ad_spend)
        * (1.0 + 0.11 * promo_flag)
        * (1.0 + 0.004 * discount_pct)
        * (1.0 - 0.18 * stockout_risk)
        + rng.normal(0, 320, size=n_rows)
    )
    revenue = np.clip(revenue, 350, None).round(2)
    units_sold = np.clip(
        np.round(revenue / np.maximum(38, base / 48) + rng.normal(0, 4, size=n_rows)),
        1,
        None,
    ).astype(int)
    avg_order_value = np.round(revenue / np.maximum(units_sold, 1) * rng.uniform(1.6, 2.8, size=n_rows), 2)
    gross_profit = np.round(revenue * (margin - discount_pct / 260.0) - ad_spend * 0.45, 2)
    return_rate = np.clip(
        0.045 + 0.0018 * discount_pct + 0.03 * (category == "Apparel") + rng.normal(0, 0.018, size=n_rows),
        0.005,
        0.32,
    ).round(3)

    df = pd.DataFrame(
        {
            "Transaction_ID": [f"TXN-{100000 + i}" for i in range(n_rows)],
            "Order_Date": dates.strftime("%Y-%m-%d"),
            "Region": region,
            "Product_Category": category,
            "Sales_Channel": channel,
            "Customer_Tier": tier,
            "Ad_Spend": ad_spend,
            "Discount_Pct": discount_pct,
            "Promo_Active": promo_flag,
            "Stockout_Risk": stockout_risk,
            "Units_Sold": units_sold,
            "Avg_Order_Value": avg_order_value,
            "Return_Rate": return_rate,
            "Gross_Profit": gross_profit,
            "Revenue": revenue,
        }
    )

    # Inject realistic data quality issues for auto-profiling demonstration
    miss_idx_ad = rng.choice(n_rows, size=18, replace=False)
    miss_idx_disc = rng.choice(n_rows, size=14, replace=False)
    miss_idx_tier = rng.choice(n_rows, size=10, replace=False)
    df.loc[miss_idx_ad, "Ad_Spend"] = np.nan
    df.loc[miss_idx_disc, "Discount_Pct"] = np.nan
    df.loc[miss_idx_tier, "Customer_Tier"] = np.nan
    # A couple of extreme outliers in Revenue
    outlier_idx = rng.choice(n_rows, size=4, replace=False)
    df.loc[outlier_idx, "Revenue"] = (df.loc[outlier_idx, "Revenue"] * 3.1).round(2)

    return df


def generate_customer_churn(seed: int = 123, n_rows: int = 1200) -> pd.DataFrame:
    """Create a realistic SaaS/Telecom Customer Churn dataset with strong actionable drivers."""
    rng = np.random.default_rng(seed)

    plans = ["Basic", "Standard", "Pro", "Enterprise"]
    contracts = ["Month-to-Month", "1-Year", "2-Year"]
    regions = ["North America", "EMEA", "APAC", "LATAM"]
    pay_methods = ["Credit Card", "ACH Bank", "Invoice", "Digital Wallet"]

    plan = rng.choice(plans, size=n_rows, p=[0.28, 0.34, 0.25, 0.13])
    contract = rng.choice(contracts, size=n_rows, p=[0.50, 0.28, 0.22])
    region = rng.choice(regions, size=n_rows, p=[0.38, 0.27, 0.22, 0.13])
    pay_method = rng.choice(pay_methods, size=n_rows, p=[0.44, 0.24, 0.16, 0.16])

    tenure_months = np.clip(rng.exponential(scale=18, size=n_rows).round().astype(int), 1, 72)
    plan_charge = {"Basic": 42, "Standard": 88, "Pro": 165, "Enterprise": 390}
    monthly_charges = np.array(
        [plan_charge[p] * rng.uniform(0.85, 1.28) for p in plan], dtype=float
    ).round(2)
    support_tickets = rng.poisson(lam=1.8 + 1.4 * (contract == "Month-to-Month"), size=n_rows)
    login_frequency = np.clip(
        rng.normal(14 - 1.1 * (contract == "Month-to-Month"), 6.0, size=n_rows).round(1), 0.5, 40
    )
    nps_score = np.clip(
        np.round(7.4 - 0.65 * support_tickets + 0.08 * login_frequency + rng.normal(0, 1.6, size=n_rows)),
        1,
        10,
    ).astype(int)
    late_payments = np.clip(rng.poisson(lam=0.45 + 0.35 * (pay_method == "Invoice"), size=n_rows), 0, 8)
    feature_adoption_pct = np.clip(
        np.round(52 + 2.1 * np.minimum(login_frequency, 20) - 4.0 * (plan == "Basic") + rng.normal(0, 14, size=n_rows), 1),
        5,
        100,
    )
    contract_discount = np.where(
        contract == "2-Year",
        rng.uniform(12, 24, size=n_rows),
        np.where(contract == "1-Year", rng.uniform(5, 15, size=n_rows), rng.uniform(0, 8, size=n_rows)),
    ).round(1)
    signup_dates = pd.Timestamp("2026-12-01") - pd.to_timedelta(tenure_months * 30, unit="D")

    # Log-odds churn risk driven by clear, realistic business factors
    logit = (
        -1.35
        + 1.45 * (contract == "Month-to-Month")
        - 0.75 * (contract == "2-Year")
        + 0.42 * support_tickets
        - 0.055 * tenure_months
        - 0.032 * feature_adoption_pct
        - 0.30 * (nps_score - 6.0)
        + 0.52 * late_payments
        + 0.0038 * (monthly_charges - 95)
        + rng.normal(0, 0.55, size=n_rows)
    )
    churn_prob = 1.0 / (1.0 + np.exp(-logit))
    churn = (rng.uniform(0, 1, size=n_rows) < churn_prob).astype(int)

    df = pd.DataFrame(
        {
            "Customer_ID": [f"CUST-{50000 + i}" for i in range(n_rows)],
            "Signup_Date": signup_dates.strftime("%Y-%m-%d"),
            "Subscription_Plan": plan,
            "Contract_Type": contract,
            "Region": region,
            "Payment_Method": pay_method,
            "Tenure_Months": tenure_months,
            "Monthly_Charges": monthly_charges,
            "Support_Tickets_90d": support_tickets,
            "Weekly_Logins": login_frequency,
            "Feature_Adoption_Pct": feature_adoption_pct,
            "NPS_Score": nps_score,
            "Late_Payments_12m": late_payments,
            "Discount_Pct": contract_discount,
            "Churn": churn,
        }
    )

    # Inject light missing values for cleaning showcase
    df.loc[rng.choice(n_rows, size=22, replace=False), "NPS_Score"] = np.nan
    df.loc[rng.choice(n_rows, size=16, replace=False), "Feature_Adoption_Pct"] = np.nan
    df.loc[rng.choice(n_rows, size=12, replace=False), "Payment_Method"] = np.nan

    return df


def ensure_sample_datasets() -> dict[str, Path]:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    retail_path = SAMPLES_DIR / "retail_sales.csv"
    churn_path = SAMPLES_DIR / "customer_churn.csv"
    if not retail_path.exists():
        generate_retail_sales().to_csv(retail_path, index=False)
    if not churn_path.exists():
        generate_customer_churn().to_csv(churn_path, index=False)
    return {"retail_sales": retail_path, "customer_churn": churn_path}


if __name__ == "__main__":
    paths = ensure_sample_datasets()
    for name, path in paths.items():
        print(f"Generated {name}: {path}")
