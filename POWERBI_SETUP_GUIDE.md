# Power BI Desktop Setup Guide — Automated ML & Prescriptive Analytics

**Last Generated:** `2026-12-20 16:47:06 UTC`  
**Active Dataset:** `Soft Drinks Sales 350`  
**Target KPI:** `Customer_Rating` (Regression)  
**Winning Model:** `Random Forest` (`R²` = `-0.2323`)  
- **Time-Series Forecast:** `Holt-Winters (Seasonal=4)` (12 weekly periods, projected `+8.70%` trend) -> `Fact_Forecast.csv`

---

## 1. Ready-to-Load Tables in `/powerbi_feed/`

Your automated ML pipeline exported the following Power BI-ready files to:

```text
D:\PowerBi_project\powerbi_feed
```

| File | Power BI Table Name | Purpose |
| :--- | :--- | :--- |
| `Fact_Analytics.csv` | `Fact_Analytics` | Cleaned source rows + `Predicted_Target`, `Prediction_Delta`, `Priority_Tier`, `Action_Category`, `Row_Prescription` |
| `Dim_Prescriptions.csv` | `Dim_Prescriptions` | Top 2 strategic recommendations with driver weights, impacted counts & simulated impact |
| `Model_Metadata.csv` | `Model_Metadata` | Dataset name, target KPI, winning model score, baseline vs. forecasted KPI & refresh timestamp |
| `Dim_Feature_Importance.csv` | `Dim_Feature_Importance` | Ranked permutation importance scores & impact directions for every model driver |
| `Fact_Forecast.csv` | `Fact_Forecast` | *(Time-series runs)* Historical actuals + future period forecast & confidence bounds |
| `Prescriptive_Analytics_Workbook.xlsx` | Multi-sheet Excel | Combined workbook containing all tables above for single-file sharing |

---

## 2. Option A — Open the Power BI Project (`.pbip`) Template

1. Make sure **Power BI Project (.pbip) save option** is enabled in Power BI Desktop:
   - `File` -> `Options and settings` -> `Options` -> `Preview features` -> check **Power BI Project (.pbip) save option** & **Store semantic model using TMDL format**.
2. Open the pre-built project file:
   ```text
   D:\PowerBi_project\powerbi_template\PrescriptiveAnalytics.pbip
   ```
3. In Power BI Desktop, click **Home -> Refresh** (or **Transform data -> Edit parameters** to update `FeedFolderPath` if you move the repo folder).
4. All tables (`Fact_Analytics`, `Dim_Prescriptions`, `Model_Metadata`, `Dim_Feature_Importance`) and `_Measures` load automatically.

---

## 3. Option B — Connect Manually from Power BI Desktop (CSV or Excel)

### Using the `/powerbi_feed/` Folder
1. Open **Power BI Desktop** -> **Home -> Get Data -> Text/CSV**.
2. Import each file from `D:\PowerBi_project\powerbi_feed`:
   - `Fact_Analytics.csv`
   - `Dim_Prescriptions.csv`
   - `Model_Metadata.csv`
   - `Dim_Feature_Importance.csv`
   - `Fact_Forecast.csv` *(if present)*
3. Alternatively, choose **Get Data -> Excel Workbook** and select:
   ```text
   D:\PowerBi_project\powerbi_feed\Prescriptive_Analytics_Workbook.xlsx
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
    AVERAGE(Fact_Analytics[Customer_Rating])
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
   - Detail Table: Original identifiers, actual `Customer_Rating`, `Predicted_Target`, `Prediction_Delta`, `Priority_Tier`, and `Row_Prescription`.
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
# Power BI Python Visual Script: Top Business Drivers (Feature Importance)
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
```

---

## 7. Refresh Workflow

Whenever you upload a new CSV/Excel file in the Companion Web UI and click **Run Analysis & Export**, `/powerbi_feed/` is automatically overwritten with the latest predictions and prescriptions. Simply click **Refresh** in Power BI Desktop to update every visual and DAX measure.
