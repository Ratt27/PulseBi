"""FastAPI Backend for Automated ML & Prescriptive Analytics Engine."""

from __future__ import annotations

import io
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.cleaner import clean_uploaded_file
from backend.insight_rules import get_frontend_rules_payload
from backend.ml_engine import MLResult, run_ml_pipeline, simulate_what_if
from backend.powerbi_exporter import (
    POWERBI_FEED_DIR,
    POWERBI_TEMPLATE_DIR,
    SETUP_GUIDE_PATH,
    WORKBOOK_FILENAME,
    export_powerbi_bundle,
)
from backend.prescriber import PrescriptiveResult, generate_prescriptions
from backend.profiler import ProfileResult, load_dataframe, profile_and_clean
from backend.sample_data_gen import ensure_sample_datasets


PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


@dataclass
class AnalysisSession:
    session_id: str
    dataset_name: str
    raw_df: pd.DataFrame
    profile: ProfileResult | None = None
    ml_result: MLResult | None = None
    prescriptive: PrescriptiveResult | None = None
    export_info: dict[str, Any] | None = None
    cleaning_report: dict[str, Any] | None = None
    source_filename: str = "dataset.csv"


SESSIONS: dict[str, AnalysisSession] = {}
ACTIVE_SESSION_ID: str | None = None

SAMPLE_META = {
    "retail_sales": {
        "id": "retail_sales",
        "name": "Retail Sales (2 Years Daily)",
        "filename": "retail_sales.csv",
        "badge": "Sales & Trend Forecast",
        "description": "720 daily store orders across 4 regions, 5 product lines & 3 sales channels — includes discounts, ad budgets, and seasonal peaks.",
    },
    "customer_churn": {
        "id": "customer_churn",
        "name": "Customer Retention (Subscriptions)",
        "filename": "customer_churn.csv",
        "badge": "Retention & Risk Watch",
        "description": "1,200 customer accounts with plan tiers, contract lengths, support tickets, satisfaction scores, and renewal risk.",
    },
}


app = FastAPI(
    title="Automated ML & Prescriptive Analytics Engine",
    description="Prepares any company CSV/Excel dataset for Power BI Desktop with automated ML, forecasting, and prescriptive actions.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    ensure_sample_datasets()


class AnalyzeRequest(BaseModel):
    session_id: str
    target_override: str | None = None
    cap_outliers: bool = True
    forecast_horizon: int = Field(default=12, ge=3, le=24)
    allow_advanced_target: bool = False


class SimulateRequest(BaseModel):
    session_id: str
    overrides: dict[str, Any] = Field(default_factory=dict)


def _df_preview_records(df: pd.DataFrame, max_rows: int = 12) -> list[dict[str, Any]]:
    sample = df.head(max_rows).copy()
    records: list[dict[str, Any]] = []
    for row in sample.to_dict(orient="records"):
        clean_row: dict[str, Any] = {}
        for k, v in row.items():
            if pd.isna(v):
                clean_row[k] = None
            elif hasattr(v, "item"):
                clean_row[k] = v.item()
            else:
                clean_row[k] = v
        records.append(clean_row)
    return records


def _get_session(session_id: str) -> AnalysisSession:
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Dataset session not found. Please upload a file or load a sample dataset.")
    return session


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "active_session": ACTIVE_SESSION_ID,
        "feed_dir": str(POWERBI_FEED_DIR),
    }


@app.get("/api/rules")
def get_rules() -> dict[str, Any]:
    return get_frontend_rules_payload()


@app.get("/api/samples")
def list_samples() -> dict[str, Any]:
    paths = ensure_sample_datasets()
    items = []
    for sid, meta in SAMPLE_META.items():
        path = paths[sid]
        df = pd.read_csv(path)
        items.append(
            {
                **meta,
                "rows": int(df.shape[0]),
                "cols": int(df.shape[1]),
                "preview_columns": list(df.columns)[:8],
            }
        )
    return {"samples": items}


@app.post("/api/load-sample/{sample_id}")
def load_sample(sample_id: str, max_rows: int | None = None) -> dict[str, Any]:
    global ACTIVE_SESSION_ID
    paths = ensure_sample_datasets()
    if sample_id not in paths:
        raise HTTPException(status_code=404, detail=f"Unknown sample dataset: {sample_id}")

    meta = SAMPLE_META[sample_id]
    content = paths[sample_id].read_bytes()
    clean_res = clean_uploaded_file(content, meta["filename"], max_rows=max_rows)
    profile = profile_and_clean(clean_res.cleaned_df)

    session_id = uuid.uuid4().hex[:12]
    SESSIONS[session_id] = AnalysisSession(
        session_id=session_id,
        dataset_name=meta["name"],
        raw_df=clean_res.cleaned_df,
        profile=profile,
        cleaning_report=clean_res.to_dict(),
        source_filename=meta["filename"],
    )
    ACTIVE_SESSION_ID = session_id

    return {
        "session_id": session_id,
        "dataset_name": meta["name"],
        "filename": meta["filename"],
        "cleaning_report": clean_res.to_dict(),
        "profile": profile.to_dict(),
        "preview_rows": _df_preview_records(profile.cleaned_df, 8),
    }


@app.post("/api/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    max_rows: int | None = Form(default=None),
) -> dict[str, Any]:
    global ACTIVE_SESSION_ID
    if not file.filename:
        raise HTTPException(status_code=400, detail="Please choose a file before uploading.")
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=400,
            detail="This file appears to be empty. Please upload a file with at least one header row and some data.",
        )

    try:
        clean_res = clean_uploaded_file(content, file.filename, max_rows=max_rows)
        profile = profile_and_clean(clean_res.cleaned_df)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="We couldn't read this file. Please re-save it as a standard CSV or Excel (.xlsx) workbook and try again.",
        )

    session_id = uuid.uuid4().hex[:12]
    display_name = Path(file.filename).stem.replace("_", " ").replace("-", " ").title()
    SESSIONS[session_id] = AnalysisSession(
        session_id=session_id,
        dataset_name=display_name,
        raw_df=clean_res.cleaned_df,
        profile=profile,
        cleaning_report=clean_res.to_dict(),
        source_filename=file.filename,
    )
    ACTIVE_SESSION_ID = session_id

    return {
        "session_id": session_id,
        "dataset_name": display_name,
        "filename": file.filename,
        "cleaning_report": clean_res.to_dict(),
        "profile": profile.to_dict(),
        "preview_rows": _df_preview_records(profile.cleaned_df, 8),
    }


@app.post("/api/analyze")
def analyze_dataset(req: AnalyzeRequest) -> dict[str, Any]:
    global ACTIVE_SESSION_ID
    session = _get_session(req.session_id)

    try:
        profile = profile_and_clean(
            session.raw_df,
            target_override=req.target_override,
            cap_outliers=req.cap_outliers,
            allow_advanced_target=req.allow_advanced_target,
        )
        ml_result = run_ml_pipeline(profile, forecast_horizon=req.forecast_horizon)
        prescriptive = generate_prescriptions(profile, ml_result)
        export_info = export_powerbi_bundle(
            dataset_name=session.dataset_name,
            profile=profile,
            ml_result=ml_result,
            prescriptive=prescriptive,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Something unexpected happened while analyzing this file. Please check the file formatting and try again.",
        )

    session.profile = profile
    session.ml_result = ml_result
    session.prescriptive = prescriptive
    session.export_info = export_info
    ACTIVE_SESSION_ID = session.session_id

    # Build full Fact_Analytics rows (capped at 2500 for snappy browser pagination/filtering)
    fact_df = pd.read_csv(POWERBI_FEED_DIR / "Fact_Analytics.csv")
    if "Priority_Tier" in fact_df.columns:
        order = {"High": 0, "Medium": 1, "Low": 2}
        fact_df["_ord"] = fact_df["Priority_Tier"].map(order).fillna(3)
        if "Prediction_Delta" in fact_df.columns:
            fact_df["_delta_num"] = pd.to_numeric(fact_df["Prediction_Delta"], errors="coerce").fillna(0.0)
            fact_df = fact_df.sort_values(["_ord", "_delta_num"], ascending=[True, True]).drop(columns=["_ord", "_delta_num"])
        else:
            fact_df = fact_df.sort_values("_ord").drop(columns=["_ord"])

    fact_total_rows = int(len(fact_df))
    fact_rows_out = _df_preview_records(fact_df, 2500)

    # Read exported Fact_Forecast & Dim_Feature_Importance directly for exact schema parity
    fc_path = POWERBI_FEED_DIR / "Fact_Forecast.csv"
    fact_forecast_rows = _df_preview_records(pd.read_csv(fc_path), 500) if fc_path.exists() else []
    fi_path = POWERBI_FEED_DIR / "Dim_Feature_Importance.csv"
    feature_importance_rows = _df_preview_records(pd.read_csv(fi_path), 100) if fi_path.exists() else []
    rx_path = POWERBI_FEED_DIR / "Dim_Prescriptions.csv"
    dim_prescriptions_rows = _df_preview_records(pd.read_csv(rx_path), 100) if rx_path.exists() else []

    meta_row = export_info["metadata"]
    ml_dict = ml_result.to_dict()
    presc_dict = prescriptive.to_dict()
    kpi_summary = {
        "baseline_kpi": meta_row.get("Baseline_KPI"),
        "forecasted_kpi": meta_row.get("Forecasted_KPI"),
        "uplift_pct": meta_row.get("Uplift_Pct"),
        "high_priority_count": meta_row.get("High_Priority_Count"),
        "medium_priority_count": meta_row.get("Medium_Priority_Count"),
        "low_priority_count": meta_row.get("Low_Priority_Count"),
        "total_records": meta_row.get("Records_Processed"),
        "model_score": max(0.0, float(meta_row.get("Primary_Metric_Score") or 0.0)),
        "confidence_pct": ml_dict.get("confidence_pct", 0.0),
        "confidence_status": ml_dict.get("confidence_status", "early_pattern"),
        "confidence_tier": ml_dict.get("confidence_tier", "Early Pattern"),
        "confidence_label": ml_dict.get("confidence_label", "Early Pattern"),
        "confidence_note": ml_dict.get("confidence_note", ""),
        "is_low_sample": ml_dict.get("is_low_sample", False),
        "primary_metric_name": meta_row.get("Primary_Metric_Name"),
        "selected_model": "Smart Forecast Engine" if meta_row.get("Selected_Model") != "Summary Insights Engine" else "Summary Insights",
        "target_kpi": meta_row.get("Target_KPI"),
        "problem_type": meta_row.get("Problem_Type"),
        "display_mode": presc_dict.get("display_mode", "numeric"),
    }

    return {
        "session_id": session.session_id,
        "dataset_name": session.dataset_name,
        "profile": profile.to_dict(),
        "ml": ml_dict,
        "prescriptive": presc_dict,
        "rating_view": presc_dict.get("rating_view"),
        "summary_takeaway": presc_dict.get("summary_takeaway", ""),
        "display_item_col": presc_dict.get("display_item_col"),
        "outcome_meta": presc_dict.get("outcome_meta"),
        "domain_info": presc_dict.get("domain_info"),
        "target_unit": presc_dict.get("target_unit"),
        "target_distribution": presc_dict.get("target_distribution") or [],
        "grouped_actions": presc_dict.get("grouped_actions") or [],
        "group_column": presc_dict.get("group_column"),
        "display_mode": presc_dict.get("display_mode", "numeric"),
        "multiclass_summary": presc_dict.get("multiclass_summary"),
        "export": export_info,
        "kpi_summary": kpi_summary,
        "model_metadata": meta_row,
        "dim_prescriptions": dim_prescriptions_rows,
        "dim_feature_importance": feature_importance_rows,
        "fact_forecast": fact_forecast_rows,
        "fact_columns": list(fact_df.columns),
        "fact_total_rows": fact_total_rows,
        "fact_rows": fact_rows_out,
        "fact_preview_columns": list(fact_df.columns),
        "fact_preview_rows": fact_rows_out[:20],
    }


@app.post("/api/simulate")
def simulate(req: SimulateRequest) -> dict[str, Any]:
    session = _get_session(req.session_id)
    if not session.ml_result:
        raise HTTPException(status_code=400, detail="Run analysis first before simulating What-If scenarios.")
    return simulate_what_if(session.ml_result, req.overrides)


@app.get("/api/download/cleaned/{session_id}")
def download_cleaned_csv(session_id: str):
    session = _get_session(session_id)
    csv_bytes = session.raw_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
    stem = Path(session.source_filename).stem.replace(" ", "_")
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="cleaned_{stem}.csv"'},
    )


@app.get("/api/download/{artifact}")
def download_artifact(artifact: str):
    file_map = {
        "workbook": (POWERBI_FEED_DIR / WORKBOOK_FILENAME, WORKBOOK_FILENAME),
        "fact": (POWERBI_FEED_DIR / "Fact_Analytics.csv", "Fact_Analytics.csv"),
        "prescriptions": (POWERBI_FEED_DIR / "Dim_Prescriptions.csv", "Dim_Prescriptions.csv"),
        "metadata": (POWERBI_FEED_DIR / "Model_Metadata.csv", "Model_Metadata.csv"),
        "features": (POWERBI_FEED_DIR / "Dim_Feature_Importance.csv", "Dim_Feature_Importance.csv"),
        "forecast": (POWERBI_FEED_DIR / "Fact_Forecast.csv", "Fact_Forecast.csv"),
        "guide": (SETUP_GUIDE_PATH, "POWERBI_SETUP_GUIDE.md"),
        "python_visual": (
            POWERBI_TEMPLATE_DIR / "powerbi_feature_importance_visual.py",
            "powerbi_feature_importance_visual.py",
        ),
    }

    if artifact == "pbip_zip":
        if not POWERBI_TEMPLATE_DIR.exists():
            raise HTTPException(status_code=404, detail="Power BI template not generated yet.")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in POWERBI_TEMPLATE_DIR.rglob("*"):
                if file_path.is_file():
                    zf.write(file_path, file_path.relative_to(POWERBI_TEMPLATE_DIR.parent))
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="PrescriptiveAnalytics_PBIP.zip"'},
        )

    if artifact not in file_map:
        raise HTTPException(status_code=404, detail=f"Unknown download artifact: {artifact}")
    path, dl_name = file_map[artifact]
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Artifact '{dl_name}' is not available yet. Run an analysis first.")
    return FileResponse(path, filename=dl_name)


# Serve built React SPA if frontend/dist exists
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target_file = FRONTEND_DIST / full_path
        if full_path and target_file.exists() and target_file.is_file():
            return FileResponse(target_file)
        return FileResponse(FRONTEND_DIST / "index.html")
