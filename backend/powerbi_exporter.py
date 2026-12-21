"""Power BI Feed Exporter, Excel Workbook Generator, .pbip Template & Setup Guide Writer."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from backend.ml_engine import MLResult
from backend.prescriber import PrescriptiveResult
from backend.profiler import ProfileResult


PROJECT_ROOT = Path(__file__).resolve().parent.parent
POWERBI_FEED_DIR = PROJECT_ROOT / "powerbi_feed"
POWERBI_TEMPLATE_DIR = PROJECT_ROOT / "powerbi_template"
SETUP_GUIDE_PATH = PROJECT_ROOT / "POWERBI_SETUP_GUIDE.md"
WORKBOOK_FILENAME = "Prescriptive_Analytics_Workbook.xlsx"


def _build_fact_analytics_df(
    profile: ProfileResult,
    ml_result: MLResult,
    prescriptive: PrescriptiveResult,
) -> pd.DataFrame:
    fact = profile.cleaned_df.copy()
    if ml_result.problem_type == "regression":
        fact["Predicted_Target"] = pd.Series(ml_result.predictions).round(4)
        fact["Prediction_Delta"] = pd.Series(ml_result.prediction_deltas).round(4)
    elif getattr(ml_result, "is_multiclass", False):
        fact["Predicted_Target"] = pd.Series(ml_result.predictions)
        if ml_result.prediction_probas is not None:
            fact["Predicted_Confidence"] = pd.Series(ml_result.prediction_probas).round(4)
        fact["Prediction_Delta"] = pd.Series(ml_result.prediction_deltas).round(4)
    elif ml_result.prediction_probas is not None:
        fact["Predicted_Target"] = pd.Series(ml_result.prediction_probas).round(4)
        fact["Predicted_Confidence"] = pd.Series(ml_result.prediction_probas).round(4)
        fact["Prediction_Delta"] = pd.Series(ml_result.prediction_deltas).round(4)
    else:
        fact["Predicted_Target"] = pd.Series(ml_result.predictions)
        fact["Prediction_Delta"] = pd.Series(ml_result.prediction_deltas).round(4)

    fact["Priority_Tier"] = prescriptive.priority_tiers
    fact["Action_Category"] = prescriptive.row_categories
    fact["Row_Prescription"] = prescriptive.row_prescriptions
    return fact


def _build_dim_prescriptions_df(prescriptive: PrescriptiveResult) -> pd.DataFrame:
    cols = [
        "Prescription_ID",
        "Priority",
        "Category",
        "Target_Segment",
        "Top_Driver",
        "Driver_Weight_Pct",
        "Records_Impacted",
        "Expected_Impact_Value",
        "Expected_Impact",
        "Confidence_Score",
        "Headline",
        "Detail",
        "Next_Step",
        "Action_Title",
        "Action_Text",
    ]
    df = pd.DataFrame(prescriptive.dim_prescriptions)
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    return df[cols]


def _build_model_metadata_df(
    dataset_name: str,
    profile: ProfileResult,
    ml_result: MLResult,
    prescriptive: PrescriptiveResult,
    timestamp_iso: str,
) -> pd.DataFrame:
    is_reg = ml_result.problem_type == "regression"
    forecast_kpi = (
        ml_result.forecast_summary["forecast_period_avg"]
        if (ml_result.has_forecast and ml_result.forecast_summary)
        else ml_result.predicted_kpi
    )
    baseline_val = (
        ml_result.forecast_summary["recent_period_avg"]
        if (ml_result.has_forecast and ml_result.forecast_summary)
        else ml_result.baseline_kpi
    )
    record = {
        "Dataset_Name": dataset_name,
        "Target_KPI": profile.selected_target,
        "Problem_Type": ml_result.problem_type.title(),
        "Selected_Model": ml_result.selected_model_name,
        "Primary_Metric_Name": ml_result.primary_metric_name,
        "Primary_Metric_Score": round(float(ml_result.primary_metric_value), 4),
        "Accuracy_Or_R2": round(
            float(ml_result.metrics.get("R2" if is_reg else "Accuracy", ml_result.primary_metric_value)),
            4,
        ),
        "MAE_Or_F1": round(
            float(ml_result.metrics.get("MAE" if is_reg else "F1", 0.0)),
            4,
        ),
        "Baseline_KPI": round(float(baseline_val), 4),
        "Forecasted_KPI": round(float(forecast_kpi), 4),
        "Uplift_Pct": round(float(ml_result.uplift_pct), 2),
        "Forecaster_Used": (
            ml_result.forecast_summary["selected_forecaster"]
            if (ml_result.has_forecast and ml_result.forecast_summary)
            else "N/A (Driver Model Only)"
        ),
        "Records_Processed": int(profile.cleaned_shape[0]),
        "Missing_Values_Imputed": int(profile.cleaning_summary["missing_values_imputed"]),
        "Outliers_Capped": int(profile.cleaning_summary["total_outliers_capped"]),
        "High_Priority_Count": int(prescriptive.priority_counts.get("High", 0)),
        "Medium_Priority_Count": int(prescriptive.priority_counts.get("Medium", 0)),
        "Low_Priority_Count": int(prescriptive.priority_counts.get("Low", 0)),
        "Last_Refresh_Timestamp": timestamp_iso,
    }
    return pd.DataFrame([record])


def _build_feature_importance_df(ml_result: MLResult) -> pd.DataFrame:
    df = pd.DataFrame(ml_result.feature_importance)
    if df.empty:
        return pd.DataFrame(columns=["feature", "importance_pct", "direction", "correlation", "top_segment"])
    keep = [c for c in ["feature", "importance_pct", "raw_importance", "direction", "correlation", "top_segment", "top_segment_lift_pct"] if c in df.columns]
    out = df[keep].rename(
        columns={
            "feature": "Feature",
            "importance_pct": "Importance_Pct",
            "raw_importance": "Raw_Importance",
            "direction": "Direction",
            "correlation": "Correlation",
            "top_segment": "Top_Segment",
            "top_segment_lift_pct": "Top_Segment_Lift_Pct",
        }
    )
    out.insert(0, "Rank", range(1, len(out) + 1))
    return out


def _build_forecast_df(ml_result: MLResult) -> pd.DataFrame | None:
    if not ml_result.has_forecast or not ml_result.forecast_summary:
        return None
    series = ml_result.forecast_summary.get("series", [])
    if not series:
        return None
    df = pd.DataFrame(series)
    return df.rename(
        columns={
            "period": "Period_Date",
            "actual": "Actual_Value",
            "forecast": "Forecast_Value",
            "lower": "Lower_Bound",
            "upper": "Upper_Bound",
            "is_forecast": "Is_Forecast",
        }
    )


def _style_excel_workbook(writer: pd.ExcelWriter) -> None:
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    header_align = Alignment(horizontal="left", vertical="center")

    for sheet_name, ws in writer.sheets.items():
        ws.freeze_panes = "A2"
        if ws.max_row >= 1 and ws.max_column >= 1:
            ws.auto_filter.ref = ws.dimensions
        for col_idx in range(1, ws.max_column + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_align

            col_letter = get_column_letter(col_idx)
            max_len = len(str(cell.value or ""))
            for row_idx in range(2, min(ws.max_row + 1, 60)):
                val = ws.cell(row=row_idx, column=col_idx).value
                if val is not None:
                    max_len = max(max_len, len(str(val)))
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 48)
        ws.row_dimensions[1].height = 24


def _escape_tmdl_col(col: str) -> str:
    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", col):
        return col
    return f"'{col}'"


def _tmdl_dtype(series: pd.Series, col_name: str = "") -> tuple[str, str]:
    """Return (TMDL dataType, M type)."""
    if col_name.lower() == "period_date":
        return "dateTime", "type date"
    if pd.api.types.is_bool_dtype(series):
        return "boolean", "type logical"
    if pd.api.types.is_integer_dtype(series):
        return "int64", "Int64.Type"
    if pd.api.types.is_float_dtype(series):
        return "double", "type number"
    return "string", "type text"


def _col_expr(alias: str, prop: str) -> dict[str, Any]:
    return {"Column": {"Expression": {"SourceRef": {"Source": alias}}, "Property": prop}}


def _measure_expr(alias: str, prop: str) -> dict[str, Any]:
    return {"Measure": {"Expression": {"SourceRef": {"Source": alias}}, "Property": prop}}


def _agg_expr(alias: str, prop: str, func_id: int) -> dict[str, Any]:
    """Power BI Aggregation Function codes: 0=Sum, 1=Avg, 2=Count, 5=CountNonNull."""
    return {"Aggregation": {"Expression": _col_expr(alias, prop), "Function": func_id}}


def _vc_objects(title_text: str, show_title: bool = True, font_size: int = 11) -> dict[str, Any]:
    return {
        "title": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true" if show_title else "false"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{title_text.replace(chr(39), chr(39)*2)}'"}}},
                    "fontSize": {"expr": {"Literal": {"Value": f"{font_size}D"}}},
                    "bold": {"expr": {"Literal": {"Value": "true"}}},
                    "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}},
                }
            }
        ],
        "background": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}},
                    "transparency": {"expr": {"Literal": {"Value": "0D"}}},
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#E2E8F0'"}}}}},
                    "radius": {"expr": {"Literal": {"Value": "8D"}}},
                }
            }
        ],
    }


def _make_visual_container(
    name: str,
    x: float,
    y: float,
    z: int,
    width: float,
    height: float,
    single_visual: dict[str, Any],
) -> dict[str, Any]:
    cfg = {
        "name": name,
        "layouts": [
            {
                "id": 0,
                "position": {"x": x, "y": y, "z": z, "width": width, "height": height, "tabOrder": z},
            }
        ],
        "singleVisual": single_visual,
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": width,
        "height": height,
        "config": json.dumps(cfg),
        "filters": "[]",
        "tabOrder": z,
    }


def _build_report_json(target_col: str, has_forecast: bool) -> dict[str, Any]:
    """Generate PBIR-Legacy report.json with all 3 pre-built, non-overlapping report pages."""
    # --- PAGE 1: Executive Summary (1280 x 720) ---
    card_specs = [
        ("p1_card_baseline", 20, "Baseline KPI"),
        ("p1_card_forecast", 271, "Forecasted KPI"),
        ("p1_card_uplift", 522, "Uplift %"),
        ("p1_card_highprio", 773, "High-Priority Action Count"),
        ("p1_card_model", 1024, "Model Score"),
    ]
    p1_visuals: list[dict[str, Any]] = []
    for idx, (vid, x_pos, measure_name) in enumerate(card_specs):
        qref = f"_Measures.{measure_name}"
        single = {
            "visualType": "card",
            "projections": {"Values": [{"queryRef": qref}]},
            "prototypeQuery": {
                "Version": 2,
                "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
                "Select": [
                    {
                        **_measure_expr("m", measure_name),
                        "Name": qref,
                        "NativeReferenceName": measure_name,
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
            "objects": {
                "labels": [
                    {
                        "properties": {
                            "fontSize": {"expr": {"Literal": {"Value": "24D"}}},
                            "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}},
                        }
                    }
                ],
                "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            },
            "vcObjects": _vc_objects(measure_name, font_size=10),
        }
        p1_visuals.append(_make_visual_container(vid, x_pos, 20, idx * 1000, 235, 110, single))

    # Donut Chart: Priority Tier distribution (count of rows)
    donut_single = {
        "visualType": "donutChart",
        "projections": {
            "Category": [{"queryRef": "Fact_Analytics.Priority_Tier", "active": True}],
            "Y": [{"queryRef": "CountNonNull(Fact_Analytics.Priority_Tier)"}],
        },
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": "Fact_Analytics", "Type": 0}],
            "Select": [
                {
                    **_col_expr("f", "Priority_Tier"),
                    "Name": "Fact_Analytics.Priority_Tier",
                    "NativeReferenceName": "Priority_Tier",
                },
                {
                    **_agg_expr("f", "Priority_Tier", 5),
                    "Name": "CountNonNull(Fact_Analytics.Priority_Tier)",
                    "NativeReferenceName": "Count of Priority_Tier",
                },
            ],
            "OrderBy": [
                {
                    "Direction": 2,
                    "Expression": _agg_expr("f", "Priority_Tier", 5),
                }
            ],
        },
        "drillFilterOtherVisuals": True,
        "objects": {
            "legend": [
                {
                    "properties": {
                        "show": {"expr": {"Literal": {"Value": "true"}}},
                        "position": {"expr": {"Literal": {"Value": "'Bottom'"}}},
                    }
                }
            ]
        },
        "vcObjects": _vc_objects("Records by Priority Tier"),
    }
    p1_visuals.append(_make_visual_container("p1_donut_priority", 20, 150, 5000, 440, 540, donut_single))

    # Table: Dim_Prescriptions
    rx_cols = ["Priority", "Category", "Target_Segment", "Action_Text", "Expected_Impact_Value"]
    rx_select = [
        {
            **_col_expr("d", c),
            "Name": f"Dim_Prescriptions.{c}",
            "NativeReferenceName": c,
        }
        for c in rx_cols
    ]
    rx_table_single = {
        "visualType": "tableEx",
        "projections": {"Values": [{"queryRef": f"Dim_Prescriptions.{c}"} for c in rx_cols]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "d", "Entity": "Dim_Prescriptions", "Type": 0}],
            "Select": rx_select,
            "OrderBy": [{"Direction": 2, "Expression": _col_expr("d", "Expected_Impact_Value")}],
        },
        "drillFilterOtherVisuals": True,
        "vcObjects": _vc_objects("Top Strategic Recommendations (Dim_Prescriptions)"),
    }
    p1_visuals.append(_make_visual_container("p1_table_prescriptions", 480, 150, 6000, 780, 540, rx_table_single))

    # --- PAGE 2: Prescriptive Actions (1280 x 720) ---
    p2_visuals: list[dict[str, Any]] = []
    for idx, (vid, x_pos, col_name, title_txt) in enumerate(
        [
            ("p2_slicer_priority", 20, "Priority_Tier", "Filter by Priority Tier"),
            ("p2_slicer_category", 650, "Action_Category", "Filter by Action Category"),
        ]
    ):
        slicer_single = {
            "visualType": "slicer",
            "projections": {"Values": [{"queryRef": f"Fact_Analytics.{col_name}", "active": True}]},
            "prototypeQuery": {
                "Version": 2,
                "From": [{"Name": "f", "Entity": "Fact_Analytics", "Type": 0}],
                "Select": [
                    {
                        **_col_expr("f", col_name),
                        "Name": f"Fact_Analytics.{col_name}",
                        "NativeReferenceName": col_name,
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
            "objects": {
                "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}],
                "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
            },
            "vcObjects": _vc_objects(title_txt, font_size=10),
        }
        p2_visuals.append(_make_visual_container(vid, x_pos, 20, idx * 1000, 610, 90, slicer_single))

    fact_cols = [target_col, "Predicted_Target", "Prediction_Delta", "Priority_Tier", "Row_Prescription"]
    fact_select = [
        {
            **_col_expr("f", c),
            "Name": f"Fact_Analytics.{c}",
            "NativeReferenceName": c,
        }
        for c in fact_cols
    ]
    fact_table_single = {
        "visualType": "tableEx",
        "projections": {"Values": [{"queryRef": f"Fact_Analytics.{c}"} for c in fact_cols]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": "Fact_Analytics", "Type": 0}],
            "Select": fact_select,
            "OrderBy": [{"Direction": 2, "Expression": _col_expr("f", "Prediction_Delta")}],
        },
        "drillFilterOtherVisuals": True,
        "vcObjects": _vc_objects(f"Row-Level Prescriptions — {target_col} vs Predicted"),
    }
    p2_visuals.append(_make_visual_container("p2_table_fact", 20, 130, 2000, 1240, 560, fact_table_single))

    # --- PAGE 3: Drivers & Forecast (1280 x 720) ---
    bar_single = {
        "visualType": "clusteredBarChart",
        "projections": {
            "Category": [{"queryRef": "Dim_Feature_Importance.Feature", "active": True}],
            "Y": [{"queryRef": "Sum(Dim_Feature_Importance.Importance_Pct)"}],
        },
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "i", "Entity": "Dim_Feature_Importance", "Type": 0}],
            "Select": [
                {
                    **_col_expr("i", "Feature"),
                    "Name": "Dim_Feature_Importance.Feature",
                    "NativeReferenceName": "Feature",
                },
                {
                    **_agg_expr("i", "Importance_Pct", 0),
                    "Name": "Sum(Dim_Feature_Importance.Importance_Pct)",
                    "NativeReferenceName": "Importance_Pct",
                },
            ],
            "OrderBy": [
                {
                    "Direction": 2,
                    "Expression": _agg_expr("i", "Importance_Pct", 0),
                }
            ],
        },
        "drillFilterOtherVisuals": True,
        "objects": {
            "labels": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}}}],
            "legend": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        },
        "vcObjects": _vc_objects("Top Business Drivers — Importance %"),
    }
    p3_visuals: list[dict[str, Any]] = [
        _make_visual_container("p3_bar_drivers", 20, 20, 0, 610, 670, bar_single)
    ]

    if has_forecast:
        fc_y_cols = ["Actual_Value", "Forecast_Value", "Lower_Bound", "Upper_Bound"]
        fc_select = [
            {
                **_col_expr("t", "Period_Date"),
                "Name": "Fact_Forecast.Period_Date",
                "NativeReferenceName": "Period_Date",
            }
        ] + [
            {
                **_agg_expr("t", c, 0),
                "Name": f"Sum(Fact_Forecast.{c})",
                "NativeReferenceName": c,
            }
            for c in fc_y_cols
        ]
        line_single = {
            "visualType": "lineChart",
            "projections": {
                "Category": [{"queryRef": "Fact_Forecast.Period_Date", "active": True}],
                "Y": [{"queryRef": f"Sum(Fact_Forecast.{c})"} for c in fc_y_cols],
            },
            "prototypeQuery": {
                "Version": 2,
                "From": [{"Name": "t", "Entity": "Fact_Forecast", "Type": 0}],
                "Select": fc_select,
                "OrderBy": [{"Direction": 1, "Expression": _col_expr("t", "Period_Date")}],
            },
            "drillFilterOtherVisuals": True,
            "objects": {
                "legend": [
                    {
                        "properties": {
                            "show": {"expr": {"Literal": {"Value": "true"}}},
                            "position": {"expr": {"Literal": {"Value": "'Top'"}}},
                        }
                    }
                ]
            },
            "vcObjects": _vc_objects(f"Actual vs Forecast Trend — {target_col}"),
        }
        p3_visuals.append(_make_visual_container("p3_line_forecast", 650, 20, 1000, 610, 670, line_single))

    return {
        "config": json.dumps(
            {
                "version": "5.54",
                "themeCollection": {
                    "baseTheme": {"name": "CY24SU06", "version": "5.54", "type": 2}
                },
                "activeSectionIndex": 0,
                "defaultDrillFilterOtherVisuals": True,
            }
        ),
        "layoutOptimization": 0,
        "sections": [
            {
                "displayName": "Executive Summary",
                "name": "ReportSectionExecutive",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
                "visualContainers": p1_visuals,
            },
            {
                "displayName": "Prescriptive Actions",
                "name": "ReportSectionActions",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
                "visualContainers": p2_visuals,
            },
            {
                "displayName": "Drivers & Forecast",
                "name": "ReportSectionDrivers",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
                "visualContainers": p3_visuals,
            },
        ],
    }


def _write_powerbi_template(
    fact_df: pd.DataFrame,
    dim_rx_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    feat_df: pd.DataFrame,
    feed_dir: Path,
    target_col: str,
    forecast_df: pd.DataFrame | None = None,
) -> Path:
    """Create a complete Power BI Project (.pbip) template using PBIR + TMDL."""
    report_dir = POWERBI_TEMPLATE_DIR / "PrescriptiveAnalytics.Report"
    model_dir = POWERBI_TEMPLATE_DIR / "PrescriptiveAnalytics.SemanticModel"
    def_dir = model_dir / "definition"
    tables_dir = def_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    pbip_path = POWERBI_TEMPLATE_DIR / "PrescriptiveAnalytics.pbip"
    pbip_content = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [
            {
                "report": {
                    "path": "PrescriptiveAnalytics.Report",
                }
            }
        ],
        "settings": {
            "enableAutoRecovery": True,
        },
    }
    pbip_path.write_text(json.dumps(pbip_content, indent=2), encoding="utf-8")

    # Report definition.pbir
    pbir_content = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {
            "byPath": {
                "path": "../PrescriptiveAnalytics.SemanticModel",
            },
            "byConnection": None,
        },
    }
    (report_dir / "definition.pbir").write_text(json.dumps(pbir_content, indent=2), encoding="utf-8")

    # Pre-populated Report JSON with all 3 pages & visuals
    report_json = _build_report_json(target_col=target_col, has_forecast=forecast_df is not None)
    (report_dir / "report.json").write_text(json.dumps(report_json, indent=2), encoding="utf-8")

    # SemanticModel definition.pbism
    pbism_content = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0",
        "settings": {},
    }
    (model_dir / "definition.pbism").write_text(json.dumps(pbism_content, indent=2), encoding="utf-8")

    # .platform metadata files
    platform_report = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": "PrescriptiveAnalytics"},
        "config": {"version": "2.0", "logicalId": "00000000-0000-4000-8000-000000000001"},
    }
    platform_model = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": "PrescriptiveAnalytics"},
        "config": {"version": "2.0", "logicalId": "00000000-0000-4000-8000-000000000002"},
    }
    (report_dir / ".platform").write_text(json.dumps(platform_report, indent=2), encoding="utf-8")
    (model_dir / ".platform").write_text(json.dumps(platform_model, indent=2), encoding="utf-8")

    # database.tmdl
    (def_dir / "database.tmdl").write_text(
        "database PrescriptiveAnalytics\n\tcompatibilityLevel: 1606\n",
        encoding="utf-8",
    )

    # expressions.tmdl (parameterized feed path; Power Query M does not escape backslashes)
    feed_path_win = str(feed_dir.resolve()).replace('"', '""')
    (def_dir / "expressions.tmdl").write_text(
        f'expression FeedFolderPath = "{feed_path_win}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        "\tannotation PBI_ResultType = Text\n",
        encoding="utf-8",
    )

    # model.tmdl
    forecast_ref = "ref table Fact_Forecast\n" if forecast_df is not None else ""
    (def_dir / "model.tmdl").write_text(
        "model Model\n"
        "\tculture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-US\n"
        "\tdataAccessOptions\n"
        "\t\tlegacyRedirects\n"
        "\t\treturnErrorValuesAsNull\n\n"
        "ref table Fact_Analytics\n"
        "ref table Dim_Prescriptions\n"
        "ref table Model_Metadata\n"
        "ref table Dim_Feature_Importance\n"
        f"{forecast_ref}"
        "ref table _Measures\n",
        encoding="utf-8",
    )

    # Helper to emit a table TMDL from a DataFrame
    def _emit_table_tmdl(table_name: str, csv_name: str, df: pd.DataFrame) -> None:
        lines = [f"table {table_name}"]
        m_types: list[str] = []
        for col in df.columns:
            tmdl_type, m_type = _tmdl_dtype(df[col], col_name=col)
            col_id = _escape_tmdl_col(col)
            escaped_m = col.replace('"', '""')
            m_types.append(f'{{"{escaped_m}", {m_type}}}')
            lines.append(f"\tcolumn {col_id}")
            lines.append(f"\t\tdataType: {tmdl_type}")
            if tmdl_type == "dateTime":
                lines.append("\t\tformatString: yyyy-mm-dd")
                lines.append("\t\tsummarizeBy: none")
            elif tmdl_type == "boolean":
                lines.append('\t\tformatString: """TRUE"";""TRUE"";""FALSE"""')
                lines.append("\t\tsummarizeBy: none")
            elif tmdl_type == "double":
                lines.append("\t\tformatString: #,##0.00")
                lines.append("\t\tsummarizeBy: sum")
            elif tmdl_type == "int64":
                lines.append("\t\tsummarizeBy: sum")
            else:
                lines.append("\t\tsummarizeBy: none")
            lines.append(f"\t\tsourceColumn: {col}")
            lines.append("")

        type_list = ", ".join(m_types)
        lines.append(f"\tpartition {table_name} = m")
        lines.append("\t\tmode: import")
        lines.append("\t\tsource =")
        lines.append("\t\t\tlet")
        lines.append(f'\t\t\t\tSource = Csv.Document(File.Contents(FeedFolderPath & "\\{csv_name}"),[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),')
        lines.append('\t\t\t\t#"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),')
        lines.append(f'\t\t\t\t#"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{{type_list}}})')
        lines.append("\t\t\tin")
        lines.append('\t\t\t\t#"Changed Type"')
        (tables_dir / f"{table_name}.tmdl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    _emit_table_tmdl("Fact_Analytics", "Fact_Analytics.csv", fact_df)
    _emit_table_tmdl("Dim_Prescriptions", "Dim_Prescriptions.csv", dim_rx_df)
    _emit_table_tmdl("Model_Metadata", "Model_Metadata.csv", meta_df)
    _emit_table_tmdl("Dim_Feature_Importance", "Dim_Feature_Importance.csv", feat_df)
    fc_tmdl_path = tables_dir / "Fact_Forecast.tmdl"
    if forecast_df is not None:
        _emit_table_tmdl("Fact_Forecast", "Fact_Forecast.csv", forecast_df)
    elif fc_tmdl_path.exists():
        fc_tmdl_path.unlink()

    # _Measures.tmdl with exact core DAX measures
    safe_target = target_col.replace("'", "''")
    measures_tmdl = f"""table _Measures

\tmeasure 'Baseline KPI' =
\t\t\tSELECTEDVALUE(Model_Metadata[Baseline_KPI], AVERAGE(Fact_Analytics[{safe_target}]))
\t\tformatString: #,##0.00
\t\tdisplayFolder: Executive KPIs

\tmeasure 'Forecasted KPI' =
\t\t\tSELECTEDVALUE(Model_Metadata[Forecasted_KPI], AVERAGE(Fact_Analytics[Predicted_Target]))
\t\tformatString: #,##0.00
\t\tdisplayFolder: Executive KPIs

\tmeasure 'Uplift %' =
\t\t\tDIVIDE([Forecasted KPI] - [Baseline KPI], ABS([Baseline KPI]), 0)
\t\tformatString: +0.0%;-0.0%;0.0%
\t\tdisplayFolder: Executive KPIs

\tmeasure 'High-Priority Action Count' =
\t\t\tCALCULATE(COUNTROWS(Fact_Analytics), Fact_Analytics[Priority_Tier] = "High")
\t\tformatString: #,##0
\t\tdisplayFolder: Prescriptive Actions

\tmeasure 'Medium-Priority Action Count' =
\t\t\tCALCULATE(COUNTROWS(Fact_Analytics), Fact_Analytics[Priority_Tier] = "Medium")
\t\tformatString: #,##0
\t\tdisplayFolder: Prescriptive Actions

\tmeasure 'Strategic Action Count' =
\t\t\tCOUNTROWS(Dim_Prescriptions)
\t\tformatString: #,##0
\t\tdisplayFolder: Prescriptive Actions

\tmeasure 'Model Score' =
\t\t\tSELECTEDVALUE(Model_Metadata[Primary_Metric_Score], 0)
\t\tformatString: 0.00%
\t\tdisplayFolder: Model Health

\tmeasure 'Avg Prediction Delta' =
\t\t\tAVERAGE(Fact_Analytics[Prediction_Delta])
\t\tformatString: +#,##0.00;-#,##0.00;0.00
\t\tdisplayFolder: Model Health

\tcolumn Value
\t\tdataType: int64
\t\tisHidden
\t\tsourceColumn: Value

\tpartition _Measures = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t\tSource = #table(type table [Value = Int64.Type], {{}})
\t\t\tin
\t\t\t\tSource
"""
    (tables_dir / "_Measures.tmdl").write_text(measures_tmdl, encoding="utf-8")

    # Python visual helper script
    py_visual_path = POWERBI_TEMPLATE_DIR / "powerbi_feature_importance_visual.py"
    py_visual_path.write_text(_python_visual_script(), encoding="utf-8")

    return pbip_path


def _python_visual_script() -> str:
    return '''# Power BI Python Visual Script: Top Business Drivers (Feature Importance)
# Setup in Power BI Desktop:
#   1. Add a "Python visual" to your report canvas.
#   2. Drag these fields from Dim_Feature_Importance into Values:
#        - Feature
#        - Importance_Pct
#        - Direction
#   3. Paste this entire script into the Python script editor and click Run.

import matplotlib.pyplot as plt
import pandas as pd

df = dataset.copy().drop_duplicates(subset=["Feature"])
df = df.sort_values("Importance_Pct", ascending=True).tail(10)

color_map = {
    "positive": "#0EA5E9",
    "negative": "#EF4444",
    "segment": "#8B5CF6",
    "neutral": "#64748B",
}
colors = [color_map.get(str(d).lower(), "#0EA5E9") for d in df["Direction"]]

fig, ax = plt.subplots(figsize=(8, 4.8), dpi=130)
fig.patch.set_facecolor("#FFFFFF")
ax.set_facecolor("#FFFFFF")

bars = ax.barh(df["Feature"], df["Importance_Pct"], color=colors, edgecolor="none", height=0.62)
for bar, val in zip(bars, df["Importance_Pct"]):
    ax.text(val + 0.4, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=9, fontweight="bold", color="#0F172A")

ax.set_title("Top Business Drivers (Permutation Importance)", fontsize=12, fontweight="bold", color="#0F172A", loc="left", pad=12)
ax.set_xlabel("Relative Impact (%)", fontsize=9, color="#475569")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.spines["left"].set_color("#CBD5E1")
ax.spines["bottom"].set_color("#CBD5E1")
ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94A3B8")
ax.set_axisbelow(True)

plt.tight_layout()
plt.show()
'''


def _write_setup_guide(
    dataset_name: str,
    profile: ProfileResult,
    ml_result: MLResult,
    prescriptive: PrescriptiveResult,
    feed_dir: Path,
    timestamp_iso: str,
) -> Path:
    feed_win = str(feed_dir.resolve())
    workbook_win = str((feed_dir / WORKBOOK_FILENAME).resolve())
    pbip_win = str((POWERBI_TEMPLATE_DIR / "PrescriptiveAnalytics.pbip").resolve())
    target_col = profile.selected_target
    safe_target = target_col.replace("'", "''")

    forecast_note = (
        f"- **Time-Series Forecast:** `{ml_result.forecast_summary['selected_forecaster']}` "
        f"({ml_result.forecast_summary['horizon_periods']} {ml_result.forecast_summary['frequency'].lower()} periods, "
        f"projected `{ml_result.forecast_summary['forecast_growth_pct']:+.2f}%` trend) -> `Fact_Forecast.csv`"
        if ml_result.has_forecast and ml_result.forecast_summary
        else "- **Time-Series Forecast:** Not triggered for this target/dataset (driver & risk prediction active)."
    )

    guide = f"""# Power BI Desktop Setup Guide — Automated ML & Prescriptive Analytics

**Last Generated:** `{timestamp_iso}`  
**Active Dataset:** `{dataset_name}`  
**Target KPI:** `{target_col}` ({ml_result.problem_type.title()})  
**Winning Model:** `{ml_result.selected_model_name}` (`{ml_result.primary_metric_name}` = `{ml_result.primary_metric_value:.4f}`)  
{forecast_note}

---

## 1. Ready-to-Load Tables in `/powerbi_feed/`

Your automated ML pipeline exported the following Power BI-ready files to:

```text
{feed_win}
```

| File | Power BI Table Name | Purpose |
| :--- | :--- | :--- |
| `Fact_Analytics.csv` | `Fact_Analytics` | Cleaned source rows + `Predicted_Target`, `Prediction_Delta`, `Priority_Tier`, `Action_Category`, `Row_Prescription` |
| `Dim_Prescriptions.csv` | `Dim_Prescriptions` | Top {len(prescriptive.dim_prescriptions)} strategic recommendations with driver weights, impacted counts & simulated impact |
| `Model_Metadata.csv` | `Model_Metadata` | Dataset name, target KPI, winning model score, baseline vs. forecasted KPI & refresh timestamp |
| `Dim_Feature_Importance.csv` | `Dim_Feature_Importance` | Ranked permutation importance scores & impact directions for every model driver |
| `Fact_Forecast.csv` | `Fact_Forecast` | *(Time-series runs)* Historical actuals + future period forecast & confidence bounds |
| `{WORKBOOK_FILENAME}` | Multi-sheet Excel | Combined workbook containing all tables above for single-file sharing |

---

## 2. Option A — Open the Power BI Project (`.pbip`) Template

1. Make sure **Power BI Project (.pbip) save option** is enabled in Power BI Desktop:
   - `File` -> `Options and settings` -> `Options` -> `Preview features` -> check **Power BI Project (.pbip) save option** & **Store semantic model using TMDL format**.
2. Open the pre-built project file:
   ```text
   {pbip_win}
   ```
3. In Power BI Desktop, click **Home -> Refresh** (or **Transform data -> Edit parameters** to update `FeedFolderPath` if you move the repo folder).
4. All tables (`Fact_Analytics`, `Dim_Prescriptions`, `Model_Metadata`, `Dim_Feature_Importance`) and `_Measures` load automatically.

---

## 3. Option B — Connect Manually from Power BI Desktop (CSV or Excel)

### Using the `/powerbi_feed/` Folder
1. Open **Power BI Desktop** -> **Home -> Get Data -> Text/CSV**.
2. Import each file from `{feed_win}`:
   - `Fact_Analytics.csv`
   - `Dim_Prescriptions.csv`
   - `Model_Metadata.csv`
   - `Dim_Feature_Importance.csv`
   - `Fact_Forecast.csv` *(if present)*
3. Alternatively, choose **Get Data -> Excel Workbook** and select:
   ```text
   {workbook_win}
   ```
   Check all sheets and click **Load**.
4. In **Model View**, keep `Dim_Prescriptions` and `Model_Metadata` ready as disconnected summary/KPI tables (or relate `Fact_Analytics[Action_Category]` to `Dim_Prescriptions[Category]` as Many-to-Many if cross-filtering by category).

---

## 4. Exact DAX Measures

Create a blank table named `_Measures` (`Home -> Enter Data -> Name: _Measures -> Load`), then add these measures:

### Baseline KPI
```dax
Baseline KPI =
SELECTEDVALUE(
    Model_Metadata[Baseline_KPI],
    AVERAGE(Fact_Analytics[{safe_target}])
)
```

### Forecasted KPI
```dax
Forecasted KPI =
SELECTEDVALUE(
    Model_Metadata[Forecasted_KPI],
    AVERAGE(Fact_Analytics[Predicted_Target])
)
```

### Uplift %
```dax
Uplift % =
DIVIDE(
    [Forecasted KPI] - [Baseline KPI],
    ABS([Baseline KPI]),
    0
)
```
*Format as Percentage (`+0.0%;-0.0%;0.0%`).*

### High-Priority Action Count
```dax
High-Priority Action Count =
CALCULATE(
    COUNTROWS(Fact_Analytics),
    Fact_Analytics[Priority_Tier] = "High"
)
```

### Bonus Recommended Measures
```dax
Medium-Priority Action Count =
CALCULATE(
    COUNTROWS(Fact_Analytics),
    Fact_Analytics[Priority_Tier] = "Medium"
)

Strategic Action Count =
COUNTROWS(Dim_Prescriptions)

Model Score =
SELECTEDVALUE(Model_Metadata[Primary_Metric_Score], 0)

Avg Prediction Delta =
AVERAGE(Fact_Analytics[Prediction_Delta])
```

---

## 5. Recommended Dashboard Layout (3 Pages)

1. **Executive Summary**
   - Top KPI Cards: `Baseline KPI`, `Forecasted KPI`, `Uplift %`, `High-Priority Action Count`, `Model Score`.
   - Stacked Bar / Donut: Record count by `Priority_Tier` (`High` = Red, `Medium` = Amber, `Low` = Green).
   - Matrix / Table: Top `Dim_Prescriptions` sorted by `Priority` and `Expected_Impact_Value`.
2. **Prescriptive Actions**
   - Slicers: `Priority_Tier`, `Action_Category` (plus key segment columns from your dataset).
   - Detail Table: Original identifiers, actual `{target_col}`, `Predicted_Target`, `Prediction_Delta`, `Priority_Tier`, and `Row_Prescription`.
3. **Drivers & Forecast**
   - Horizontal Bar Chart (or Python visual below): `Dim_Feature_Importance[Feature]` vs `Importance_Pct`.
   - Line & Area Chart (when `Fact_Forecast` exists): `Period_Date` on X-axis; `Actual_Value`, `Forecast_Value`, `Lower_Bound`, `Upper_Bound` on Y-axis.

---

## 6. Optional Power BI Python Visual — Feature Importance

1. Enable Python scripting in Power BI Desktop (`File -> Options -> Python scripting`).
2. Add a **Python visual** to your canvas.
3. Drag `Feature`, `Importance_Pct`, and `Direction` from `Dim_Feature_Importance` into the **Values** well.
4. Paste the script below (also saved at `powerbi_template/powerbi_feature_importance_visual.py`):

```python
{_python_visual_script().strip()}
```

---

## 7. Refresh Workflow

Whenever you upload a new CSV/Excel file in the Companion Web UI and click **Run Analysis & Export**, `/powerbi_feed/` is automatically overwritten with the latest predictions and prescriptions. Simply click **Refresh** in Power BI Desktop to update every visual and DAX measure.
"""
    SETUP_GUIDE_PATH.write_text(guide, encoding="utf-8")
    return SETUP_GUIDE_PATH


def export_powerbi_bundle(
    dataset_name: str,
    profile: ProfileResult,
    ml_result: MLResult,
    prescriptive: PrescriptiveResult,
    feed_dir: Path | None = None,
) -> dict[str, Any]:
    """Export all CSVs, formatted Excel workbook, .pbip template, and POWERBI_SETUP_GUIDE.md."""
    out_dir = feed_dir or POWERBI_FEED_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamp_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    fact_df = _build_fact_analytics_df(profile, ml_result, prescriptive)
    dim_rx_df = _build_dim_prescriptions_df(prescriptive)
    meta_df = _build_model_metadata_df(dataset_name, profile, ml_result, prescriptive, timestamp_iso)
    feat_df = _build_feature_importance_df(ml_result)
    forecast_df = _build_forecast_df(ml_result)

    # Write standardized Power BI feed CSVs
    fact_path = out_dir / "Fact_Analytics.csv"
    dim_rx_path = out_dir / "Dim_Prescriptions.csv"
    meta_path = out_dir / "Model_Metadata.csv"
    feat_path = out_dir / "Dim_Feature_Importance.csv"
    forecast_path = out_dir / "Fact_Forecast.csv"
    workbook_path = out_dir / WORKBOOK_FILENAME

    fact_df.to_csv(fact_path, index=False, encoding="utf-8-sig")
    dim_rx_df.to_csv(dim_rx_path, index=False, encoding="utf-8-sig")
    meta_df.to_csv(meta_path, index=False, encoding="utf-8-sig")
    feat_df.to_csv(feat_path, index=False, encoding="utf-8-sig")
    if forecast_df is not None:
        forecast_df.to_csv(forecast_path, index=False, encoding="utf-8-sig")
    elif forecast_path.exists():
        forecast_path.unlink()

    # Write multi-sheet formatted Excel workbook
    with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
        fact_df.to_excel(writer, sheet_name="Fact_Analytics", index=False)
        dim_rx_df.to_excel(writer, sheet_name="Dim_Prescriptions", index=False)
        meta_df.to_excel(writer, sheet_name="Model_Metadata", index=False)
        feat_df.to_excel(writer, sheet_name="Feature_Importance", index=False)
        if forecast_df is not None:
            forecast_df.to_excel(writer, sheet_name="Forecast_Series", index=False)
        _style_excel_workbook(writer)

    # Write .pbip template & POWERBI_SETUP_GUIDE.md
    pbip_path = _write_powerbi_template(
        fact_df=fact_df,
        dim_rx_df=dim_rx_df,
        meta_df=meta_df,
        feat_df=feat_df,
        feed_dir=out_dir,
        target_col=profile.selected_target,
        forecast_df=forecast_df,
    )
    guide_path = _write_setup_guide(
        dataset_name=dataset_name,
        profile=profile,
        ml_result=ml_result,
        prescriptive=prescriptive,
        feed_dir=out_dir,
        timestamp_iso=timestamp_iso,
    )

    files_written = [
        {"name": fact_path.name, "path": str(fact_path), "rows": len(fact_df)},
        {"name": dim_rx_path.name, "path": str(dim_rx_path), "rows": len(dim_rx_df)},
        {"name": meta_path.name, "path": str(meta_path), "rows": len(meta_df)},
        {"name": feat_path.name, "path": str(feat_path), "rows": len(feat_df)},
        {"name": workbook_path.name, "path": str(workbook_path), "rows": len(fact_df)},
    ]
    if forecast_df is not None:
        files_written.append({"name": forecast_path.name, "path": str(forecast_path), "rows": len(forecast_df)})

    return {
        "feed_dir": str(out_dir),
        "workbook_path": str(workbook_path),
        "pbip_path": str(pbip_path),
        "setup_guide_path": str(guide_path),
        "last_refresh_timestamp": timestamp_iso,
        "files": files_written,
        "metadata": meta_df.iloc[0].to_dict(),
    }
