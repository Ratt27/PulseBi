"""End-to-end verification script for samples, ML pipeline, prescriber, Power BI exports, and API."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import app
from backend.powerbi_exporter import POWERBI_FEED_DIR, POWERBI_TEMPLATE_DIR, SETUP_GUIDE_PATH
from backend.sample_data_gen import ensure_sample_datasets


def main() -> None:
    paths = ensure_sample_datasets()
    print("Sample datasets verified:", {k: str(v) for k, v in paths.items()})

    with TestClient(app) as client:
        # 1. Health & Samples
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        r = client.get("/api/samples")
        assert r.status_code == 200 and len(r.json()["samples"]) == 2

        # 2. Customer Churn (Classification)
        print("\n--- Testing Customer Churn (Classification) ---")
        r = client.post("/api/load-sample/customer_churn")
        assert r.status_code == 200, r.text
        churn_prof = r.json()
        print("Auto target:", churn_prof["profile"]["selected_target"], churn_prof["profile"]["problem_type"])
        assert churn_prof["profile"]["selected_target"] == "Churn"
        assert churn_prof["profile"]["problem_type"] == "classification"

        r = client.post(
            "/api/analyze",
            json={"session_id": churn_prof["session_id"], "cap_outliers": True, "forecast_horizon": 12},
        )
        assert r.status_code == 200, r.text
        churn_res = r.json()
        print("Winner:", churn_res["ml"]["selected_model_name"], churn_res["ml"]["primary_metric_name"], churn_res["ml"]["primary_metric_value"])
        print("Top 3 drivers:", [(f["feature"], f["importance_pct"]) for f in churn_res["ml"]["feature_importance"][:3]])
        print("Strategic recs:", len(churn_res["prescriptive"]["dim_prescriptions"]))
        print("Sample rec:", churn_res["prescriptive"]["dim_prescriptions"][0]["Action_Text"])

        # What-if simulation
        r = client.post(
            "/api/simulate",
            json={"session_id": churn_prof["session_id"], "overrides": {"Support_Tickets_90d": 6, "Contract_Type": "Month-to-Month"}},
        )
        assert r.status_code == 200, r.text
        print("What-if churn:", r.json())

        # 3. Retail Sales (Forecasting + Regression) — run second so default /powerbi_feed/ showcases forecasting + all tables
        print("\n--- Testing Retail Sales (Forecasting + Regression) ---")
        r = client.post("/api/load-sample/retail_sales")
        assert r.status_code == 200, r.text
        retail_prof = r.json()
        print("Auto target:", retail_prof["profile"]["selected_target"], "| time-series:", retail_prof["profile"]["has_time_series"])
        print("Missing imputed:", retail_prof["profile"]["cleaning_summary"]["missing_values_imputed"], "| Outliers capped:", retail_prof["profile"]["cleaning_summary"]["total_outliers_capped"])
        assert retail_prof["profile"]["selected_target"] == "Revenue"
        assert retail_prof["profile"]["has_time_series"] is True

        r = client.post(
            "/api/analyze",
            json={"session_id": retail_prof["session_id"], "cap_outliers": True, "forecast_horizon": 12},
        )
        assert r.status_code == 200, r.text
        retail_res = r.json()
        print("Winner:", retail_res["ml"]["selected_model_name"], retail_res["ml"]["primary_metric_name"], retail_res["ml"]["primary_metric_value"])
        fc = retail_res["ml"]["forecast_summary"]
        print("Forecaster:", fc["selected_forecaster"], "| Freq:", fc["frequency"], "| Growth %:", fc["forecast_growth_pct"])
        print("Top 3 drivers:", [(f["feature"], f["importance_pct"]) for f in retail_res["ml"]["feature_importance"][:3]])
        print("Strategic recs:", len(retail_res["prescriptive"]["dim_prescriptions"]))
        print("Sample rec:", retail_res["prescriptive"]["dim_prescriptions"][0]["Action_Text"])

        # What-if simulation on Retail Sales
        r = client.post(
            "/api/simulate",
            json={"session_id": retail_prof["session_id"], "overrides": {"Ad_Spend": 1200, "Promo_Active": 1}},
        )
        assert r.status_code == 200, r.text
        print("What-if retail:", r.json())

        # 4. Verify all exported Power BI files & downloads
        expected_files = [
            "Fact_Analytics.csv",
            "Dim_Prescriptions.csv",
            "Model_Metadata.csv",
            "Dim_Feature_Importance.csv",
            "Fact_Forecast.csv",
            "Prescriptive_Analytics_Workbook.xlsx",
        ]
        for fname in expected_files:
            fpath = POWERBI_FEED_DIR / fname
            assert fpath.exists() and fpath.stat().st_size > 0, f"Missing {fpath}"
        assert SETUP_GUIDE_PATH.exists(), "Missing POWERBI_SETUP_GUIDE.md"

        pbip_path = POWERBI_TEMPLATE_DIR / "PrescriptiveAnalytics.pbip"
        assert pbip_path.exists(), "Missing .pbip file"
        json.loads(pbip_path.read_text(encoding="utf-8"))
        for dl in ("workbook", "fact", "prescriptions", "metadata", "features", "forecast", "guide", "pbip_zip", "python_visual"):
            rd = client.get(f"/api/download/{dl}")
            assert rd.status_code == 200 and len(rd.content) > 100, f"Download failed for {dl}"

    print("\nALL END-TO-END CHECKS PASSED!")


if __name__ == "__main__":
    main()
