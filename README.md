# PulseBI Insights — Automated ML & Prescriptive Analytics Engine for Power BI Desktop

![Python](https://img.shields.io/badge/Python-3.10%2B-111216?style=flat-square)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-111216?style=flat-square)
![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite%20%2B%20Tailwind-F4B43A?style=flat-square&labelColor=111216)
![Scikit-Learn](https://img.shields.io/badge/ML-Scikit--Learn%20%2B%20Statsmodels-111216?style=flat-square)
![Power BI](https://img.shields.io/badge/Export-Power%20BI%20(.pbip%20%2F%20TMDL)-F4B43A?style=flat-square&labelColor=111216)

**PulseBI Insights** turns *any* raw `.csv` or `.xlsx` spreadsheet into a clean, calm, interactive web dashboard **and** a ready-to-refresh Power BI Desktop project (`.pbip`). Upload messy business exports, customer reviews, subscription logs, weather sheets, or multi-sheet Excel workbooks—the engine automatically cleans the data, picks the best analysis method, forecasts future periods when dates exist, translates patterns into plain-English **`Headline → Detail → Next Step`** actions, and syncs standardized Power BI tables into `/powerbi_feed/`.

> **Design Philosophy:** Zero technical jargon for end users. Managers and business owners see clear numbers, plain-English takeaways, controllable vs. observational guidance, and calm light frosted-glass visuals—while analysts still get full Scikit-Learn models, formatted multi-sheet Excel exports, TMDL semantic models, and exact DAX measures under the hood.

---

## Table of Contents

- [Project Snapshots](#-project-snapshots)
- [Key Features](#-key-features)
- [Architecture & Data Flow](#-architecture--data-flow)
- [Quick Start](#-quick-start)
- [Project Structure](#-project-structure)
- [Backend Modules Deep Dive](#-backend-modules-deep-dive)
- [Frontend Components Deep Dive](#-frontend-components-deep-dive)
- [REST API Reference](#-rest-api-reference)
- [Universal Dataset Support](#-universal-dataset-support)
- [Power BI Desktop & `.pbip` Integration](#-power-bi-desktop--pbip-integration)
- [Visual Design System](#-visual-design-system)
- [Verification & Testing](#-verification--testing)
- [Troubleshooting](#-troubleshooting)

---

## Project Snapshots

All screenshots below show the live **PulseBI Insights** web application running on the built-in **Retail Sales (2 Years Daily)** dataset.

### 1. Welcome & Upload Screen
![Welcome and Upload Screen](docs/screenshots/01-welcome-upload.png)

The landing experience features a **three-column floating layout** over a soft light-grey gradient canvas (`#F1F2F3 → #E3E5E8`) with a faint warm saffron glow in the top-right corner:
- **Far Left (`56px` Dark Floating Icon Rail `#14151A`)**: Crisp white `P` monogram tile with a `#F4B43A` saffron status dot, round navigation icons for **Overview**, **Action Plan**, **Key Drivers**, **Forecast**, and **Test Strategy**, a vertical `INSIGHTS · ON` label, and a dataset initial badge.
- **Left (`220px` Frosted-Glass Sidebar)**: Workspace title, `⌘K` search pill, `WORKSPACE` links, and live `STATUS` counts (`On Track`, `Watch`, `Urgent`).
- **Main Stage**: Drag-and-drop CSV/Excel upload zone plus two built-in one-click sample datasets (**Retail Sales** and **Customer Retention**).

---

### 2. Automatic Profiling, Data Health & Goal Selector
![Automatic File Profiling and Goal Selector](docs/screenshots/02-auto-profile-goal-selector.png)

As soon as a file is uploaded or a sample is selected, the backend automatically inspects, cleans, and summarizes it before running any analysis:
- **Data Health Strip**: Shows data quality score (`99.6%`), cleaned row/column counts (`720 rows · 15 columns`), blanks filled (`42`), spikes smoothed, and—for multi-sheet Excel files—which primary data sheet was selected.
- **Detected Columns**: Human-readable column pills with preserved units (`Discount (%)`, `Ad Spend`, `Avg Order Value`, `Gross Profit`, `Revenue`), clearly highlighting the selected goal column in warm saffron.
- **Prominent Goal Selector (`"What do you want to analyze or predict?"`)**: Users can override the auto-selected target (picking any numeric metric or Yes/No outcome), adjust **Projection Length**, toggle **Smooth unusual spikes**, and launch with **Analyze My Data**.

---

### 3. Overview Dashboard — Hero Metric, Trend Bars & Insight Strip
![Overview Dashboard with Hero Metric and Forecast Bar Chart](docs/screenshots/03-overview-hero-trend.png)

The **Overview** page surfaces the most important numbers and takeaway within the first second:
- **Breadcrumb, Title & 1-Sentence Plain-English Takeaway**: Immediately states the main metric, overall average, and #1 pattern (*"Revenue averages $5,376 across 720 records, and items in Electronics average $8,266 for Revenue, compared to $3,187 in Beauty."*).
- **Header Controls**: Sliding segmented control (`All` / `Urgent` / `Watch`), ink **`+ Upload file`** button, and subtle ghost **`Export / Power BI`** button.
- **Main Frosted Hero Card**:
  - **Left Column**: Huge light-weight tabular headline numeral (`$172.3K`), saffron delta pill (`-1.6%`), and three hairline-separated summary rows (**Expected Next Period**, **Urgent Items** in `#E5484D`, and human **Reliability**: `High` / `Medium` / `Early Pattern`—never negative percentages).
  - **Right Column**: Dense rounded `3px` bar chart with dashed grid lines, muted grey past bars, a **warm saffron `#F4B43A` current/key bar**, outlined dashed **forecast bars**, and a gliding dark-ink hover tooltip clamped inside the chart.
  - **Bottom White Insight Strip**: Pale saffron bolt tile (`#FDF0D3` / `#8A5A00`), the `#1` headline + one-line proof from data, `Dismiss`, and the primary **`Mark reviewed`** action button.

---

### 4. Interactive Insight Review State
![Insight Strip Morphed to Reviewed Pill](docs/screenshots/04-overview-reviewed-state.png)

Clicking **`Mark reviewed`** smoothly shrinks the ink pill into a circular spinner, then widens it into a **saffron `✓ Reviewed` pill** and appends a `· Reviewed` confirmation next to the headline. The reviewed state is preserved when navigating across views inside the same session.

---

### 5. Breakdown Table & Needs Attention Action Queue
![Breakdown Table and Needs Attention Cards](docs/screenshots/05-breakdown-needs-attention.png)

Directly below the hero card sits a balanced two-column operational workspace:
- **Left — Breakdown Table**: Filter tabs (`All` / `Urgent` / `Watch` / `On Track`) with an active ink underline, item icon tiles, plain-English action summaries, compact **mini bar strips** (red `#E5484D` for urgent, saffron `#F4B43A` for watch, ink for on track), formatted values, and sharp status pills. Clicking any row opens the frosted **Detail Modal**.
- **Right — Needs Attention**: Live saffron count badge (synced with the sidebar **`Action Plan`** badge) and top **Headline → Detail → Next Step** recommendation cards. Clicking **`Mark done`** morphs the button to saffron `✓ Done`, slides and collapses the card smoothly so lower cards glide upward, decrements both badges with a bump animation, and shows a dark-ink **`Action marked done · Undo`** toast in the bottom-right corner. Resolving all cards fades in a calm **`"You're all caught up"`** empty state.

--- run

### 6. Key Drivers & Future Trend Projection
![Key Drivers Bar Chart and Forecast Line Chart](docs/screenshots/06-key-drivers-forecast.png)

The **Key Drivers & Forecast** view explains *why* numbers behave the way they do and *where* they are heading:
- **What Drives Your Results Most (Left)**: Clean horizontal bar chart ranked by permutation importance. All supporting factors stay muted slate, while the **#1 driver** (`Product Category`) is highlighted in warm saffron `#F4B43A` with a crisp dark-ink **`56.1%`** pill.
- **Trend & Future Projection (Right)**: Solid dark-ink line for past actuals transitioning into a **dashed saffron projection line** surrounded by a translucent pale-saffron **Likely Range** band and a dark-ink endpoint pill (`168K`).

---

### 7. Interactive "Test Your Strategy" Simulator
![Interactive Test Your Strategy Sliders](docs/screenshots/07-test-your-strategy.png)

At the bottom of **Key Drivers & Forecast**, non-technical users can test "what-if" changes live against the **actual trained Scikit-Learn model**:
- Automatically builds dropdowns and sliders for the top numeric and categorical drivers (`Product Category`, `Units Sold`, `Avg Order Value`, `Gross Profit`, `Discount (%)`, `Stockout Risk`).
- Pale saffron value badges show both the live value and typical baseline range.
- The dark-ink **`Estimated Outcome`** card (`#14151A`) updates in real time via `POST /api/simulate`, displaying the projected result (`6,885.34`), current typical baseline, and net shift.

> *Note: The snapshots above were captured just before the final micro-polish pass, which aligned the active tab underline directly under each button, made the left rail/sidebar stay sticky across the full page gradient, clarified the hero eyebrow as `CURRENT MONTHLY AVERAGE · REVENUE` when forecasting is active, persisted the insight-strip `Reviewed` state across tabs, and extended the Undo toast timeout to `6.5s`.*

---

## Key Features

- **Upload Any CSV or Excel File**: Supports `.csv` (auto-detects `utf-8-sig`, `utf-8`, `cp1252`, `latin-1`, and delimiters `,`, `;`, `\t`, `|`) and `.xlsx`/`.xls` (streams via `openpyxl(read_only=True, data_only=True)`).
- **Multi-Sheet & Large Workbook Safety**: Auto-selects the primary tabular data sheet (skipping `README`/`Notes` sheets) and samples sheets larger than `25,000` rows for responsive performance.
- **Smart Header & Dirty Value Cleaning**: Detects leading blank/title rows (`Unnamed:` headers), strips currency symbols (`$`, `₹`, `€`, `£`, `¥`), commas, spaces, and `%`, converts accounting negatives like `(500.00)` → `-500.00`, fills blanks (median/mode), caps extreme `3×IQR` spikes (optional), and deduplicates exact rows.
- **Unit-Preserving Human Labels**: Turns `Temperature_C` → `Temperature (°C)`, `Cloud_Cover_Pct` → `Cloud Cover (%)`, `Pressure_hPa` → `Pressure (hPa)`, `Wind_Kmh` → `Wind (km/h)`, `Sales_USD` → `Sales (USD)` across recommendations, tables, and charts.
- **Non-Actionable Context Filtering**: Tags IDs, UUIDs, phone/zip codes, URLs, emails, person names, free-text comments, and time/age metadata (`date`, `year`, `years_ago`, `time_ago`) as `context` columns so the app never tells users to "improve Years Ago".
- **Automated Model Comparison & Forecasting**:
  - **Regression / Numeric Goal**: Compares `RandomForestRegressor` vs. `GradientBoostingRegressor` and selects the winner by `R²`.
  - **Binary / Multi-Class Goal**: Compares `RandomForestClassifier` vs. `GradientBoostingClassifier` and selects the winner by `ROC-AUC` (binary) or weighted `F1` (multi-class).
  - **Time-Series Forecasting**: When a valid Date column + numeric metric exist, compares **Holt-Winters Exponential Smoothing** vs. **Random Forest Lag Features** on holdout error and generates future predictions with confidence bounds.
  - **Summary Mode Fallback**: Never crashes on all-text, tiny (`< 10` rows), or unique-ID-only files—falls back cleanly to `Record_Volume` summary insights.
- **Safe Human Reliability Tiers**: Never displays negative `R²` percentages or `NaN`. Displays **`High`**, **`Medium`**, or **`Early Pattern`** with a hover tooltip explaining exact row count (`< 40` rows or low reliability → `Early Pattern`).
- **4 Universal Plain-English Insight Patterns (`Headline → Detail → Next Step`)**:
  - **Pattern A — Numeric Trend**: Computes real correlation direction (*"Higher Units Sold is usually linked to higher Revenue."*).
  - **Pattern B — Group Comparison**: Compares highest and lowest category averages (*"Items in Electronics average $8,266 for Revenue, compared to $3,187 in Beauty."*).
  - **Pattern C — Free-Text Feedback / Reviews**: Automatically scans `Comment`/`Review`/`Feedback`/`Notes` columns on low-rated (`Rating ≤ 3`) or negative/neutral rows across 5 themes (**Staff / Service**, **Hygiene / Quality**, **Portion / Quantity**, **Pricing / Value**, **Wait / Speed**) plus dynamic frequent-word extraction.
  - **Pattern D — Action vs. Observation Language**: Uses action verbs (`Improve`, `Lower`, `Fix`, `Review`) only for controllable factors and planning/observation phrasing (*"Watch Cloud Cover (%) as an early clue…"*) for uncontrollable factors (weather, age, region, dates).
- **Zero-Config Power BI Integration**: Every analysis run writes standardized tables into `/powerbi_feed/`, generates a styled multi-sheet Excel workbook, updates the 3-page `.pbip` + TMDL template (`compatibilityLevel: 1606`), and writes `POWERBI_SETUP_GUIDE.md` with exact DAX measures.

---

## Architecture & Data Flow

```mermaid
flowchart LR
    subgraph Input["1. Input Sources"]
        A1["Uploaded .CSV / .XLSX"]
        A2["Retail Sales Sample"]
        A3["Customer Retention Sample"]
    end

    subgraph Backend["2. Python FastAPI Engine (backend/)"]
        B1["profiler.py\nSmart headers, currency/date\nclean, units & goal auto-pick"]
        B2["ml_engine.py\nRF vs GBDT, Perm Importance,\nHolt-Winters / Lag Forecast"]
        B3["prescriber.py\nPatterns A-D, Text Themes,\nHeadline -> Detail -> Next Step"]
        B4["powerbi_exporter.py\nCSVs, Excel .xlsx, .pbip TMDL,\nPOWERBI_SETUP_GUIDE.md"]
        B5["main.py\nREST API + Static SPA Host"]
    end

    subgraph Outputs["3. Live Experiences"]
        C1["PulseBI Insights Web UI\n(React + Vite + Tailwind + Recharts)"]
        C2["/powerbi_feed/ Folder\nFact_Analytics, Dim_Prescriptions,\nFact_Forecast, Model_Metadata"]
        C3["Power BI Desktop\nPrescriptiveAnalytics.pbip\n(3 Pre-Built Report Pages)"]
    end

    A1 & A2 & A3 --> B1 --> B2 --> B3 --> B4
    B1 & B2 & B3 & B4 <--> B5
    B5 <--> C1
    B4 --> C2 --> C3
```

---

## Quick Start

### Prerequisites
- **Python 3.10+** (tested on Python `3.13`)
- **Node.js 18+** *(only needed if you want to modify or rebuild the frontend; `frontend/dist` is already built)*
- *(Optional)* **Power BI Desktop** with **Power BI Project (`.pbip`)** and **TMDL format** enabled under `Preview features`

### 1. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Run the Application
```powershell
python run.py
```
Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser. FastAPI serves both the REST API (`/api/*`) and the compiled React frontend (`frontend/dist`).

*(Tip on Windows if BLAS allocates too many threads under tight memory: run `$env:OPENBLAS_NUM_THREADS="1"; $env:OMP_NUM_THREADS="1"; python run.py`.)*

### 3. Frontend Development Mode *(Optional Hot Reload)*
```powershell
cd frontend
npm install
npm run dev
```
The Vite dev server runs at `http://localhost:5173` and proxies `/api` requests to `http://127.0.0.1:8000` (configured in [vite.config.js](file:///d:/PowerBi_project/frontend/vite.config.js)).

---

## Project Structure

```text
d:\PowerBi_project\
├── backend\
│   ├── __init__.py
│   ├── main.py                         # FastAPI routes, session store, downloads & SPA serving
│   ├── profiler.py                     # Multi-encoding/delimiter CSV, streaming Excel, cleaning & labels
│   ├── ml_engine.py                    # Forecasting, RF vs GBDT comparison, importance & What-If API
│   ├── prescriber.py                   # Patterns A-D, comment theme scanner & 1-sentence takeaway
│   ├── powerbi_exporter.py             # CSVs, formatted .xlsx, .pbip/TMDL & setup guide generator
│   └── sample_data_gen.py              # Generators for retail_sales.csv & customer_churn.csv
├── data\
│   └── samples\
│       ├── retail_sales.csv            # 720 daily rows, 15 cols (with injected blanks & outliers)
│       └── customer_churn.csv          # 1,200 account rows, 15 cols (binary churn classification)
├── docs\
│   └── screenshots\                    # Live UI snapshots embedded in this README
├── frontend\
│   ├── index.html                      # Entry HTML + Inter variable font
│   ├── package.json                    # React 18, Vite 5, Tailwind 3, Recharts, Lucide
│   ├── tailwind.config.js
│   ├── vite.config.js
│   ├── dist\                           # Compiled production bundle served by FastAPI
│   └── src\
│       ├── main.jsx
│       ├── index.css                   # Halden frosted-glass tokens, canvas & motion keyframes
│       ├── api.js                      # Fetch wrapper for /api/* endpoints
│       ├── App.jsx                     # Layout shell, session state, Undo toast & view routing
│       ├── utils\
│       │   ├── formatLabel.js          # Unit-preserving column humanizer (mirrors backend)
│       │   └── useCountUp.js           # requestAnimationFrame ease-out count-up hook
│       └── components\
│           ├── DarkIconRail.jsx        # 56px floating #14151A icon pill rail
│           ├── FrostedSidebar.jsx      # 220px frosted sidebar, ⌘K search, gliding pill & status counts
│           ├── HaldenHeader.jsx        # Breadcrumb, 34px title, takeaway, segmented control & CTAs
│           ├── HaldenOverview.jsx      # Hero metric, dense bar chart, strip, Breakdown & Needs Attention
│           ├── PrescriptiveActionsTab.jsx  # Full sortable, filterable & paginated Action Plan table
│           ├── DriversForecastTab.jsx  # Container for Key Drivers, Forecast & Test Your Strategy
│           ├── FeatureImportanceChart.jsx  # Horizontal bar chart (saffron #1 bar + ink pill)
│           ├── ForecastChart.jsx       # Past actual line, saffron dashed forecast & likely range band
│           ├── WhatIfSimulator.jsx     # Live driver sliders calling POST /api/simulate
│           ├── UploadAndProfile.jsx    # Dropzone, sample cards, data health & goal selector
│           ├── DetailDrawer.jsx        # Frosted modal with actual vs expected & morphing CTA
│           └── PowerBiExportModal.jsx  # One-click downloads & copy-ready DAX formulas
├── powerbi_feed\                       # Auto-synced Power BI-ready output tables & workbook
│   ├── Fact_Analytics.csv
│   ├── Dim_Prescriptions.csv
│   ├── Model_Metadata.csv
│   ├── Dim_Feature_Importance.csv
│   ├── Fact_Forecast.csv
│   └── Prescriptive_Analytics_Workbook.xlsx
├── powerbi_template\                   # Pre-built Power BI Project (.pbip) template
│   ├── PrescriptiveAnalytics.pbip
│   ├── powerbi_feature_importance_visual.py
│   ├── PrescriptiveAnalytics.Report\
│   │   ├── .platform
│   │   ├── definition.pbir
│   │   └── report.json                 # 3 pre-built report pages (12 visuals, 1280×720)
│   └── PrescriptiveAnalytics.SemanticModel\
│       ├── .platform
│       ├── definition.pbism
│       └── definition\
│           ├── database.tmdl           # compatibilityLevel: 1606
│           ├── expressions.tmdl        # FeedFolderPath Power Query parameter
│           ├── model.tmdl              # Model table references
│           └── tables\
│               ├── Fact_Analytics.tmdl
│               ├── Dim_Prescriptions.tmdl
│               ├── Model_Metadata.tmdl
│               ├── Dim_Feature_Importance.tmdl
│               ├── Fact_Forecast.tmdl
│               └── _Measures.tmdl      # Exact DAX measures
├── POWERBI_SETUP_GUIDE.md              # Auto-generated step-by-step Power BI guide
├── requirements.txt
├── run.py                              # Single-command launcher
└── test_pipeline.py                    # End-to-end backend & export verification script
```

---

## Backend Modules Deep Dive

| Module | Primary Responsibility | Key Outputs / Logic |
| :--- | :--- | :--- |
| [profiler.py](file:///d:/PowerBi_project/backend/profiler.py) | Universal file ingestion, cleaning, human label formatting, context tagging & goal selection | `load_dataframe()`, `profile_and_clean()`, `humanize_column_name()` (`_hPa → (hPa)`, `_C → (°C)`, `_Pct → (%)`, `_Kmh → (km/h)`), streaming Excel sheet selector (`MAX_ROWS_SAMPLE = 25_000`) |
| [ml_engine.py](file:///d:/PowerBi_project/backend/ml_engine.py) | Model comparison, permutation importance, forecasting, reliability tiers & live What-If inference | `run_ml_pipeline()`, `_run_time_series_forecast()` (Holt-Winters vs. RF lag features), `_run_summary_pipeline()`, `_confidence_meta()` (`High` / `Medium` / `Early Pattern`), `simulate_what_if()` |
| [prescriber.py](file:///d:/PowerBi_project/backend/prescriber.py) | Domain-agnostic plain-English insight generation & comment theme scanning | `generate_prescriptions()`, Patterns A–D, `_is_controllable()`, `COMPLAINT_THEMES` + dynamic frequent-word fallback, `summary_takeaway`, `rating_view`, `Headline` / `Detail` / `Next_Step` |
| [powerbi_exporter.py](file:///d:/PowerBi_project/backend/powerbi_exporter.py) | Power BI feed, styled Excel workbook, `.pbip` + TMDL generation & setup guide writer | `export_powerbi_bundle()`, `_build_report_json()` (12 visuals across 3 pages), `_write_powerbi_template()` (`compatibilityLevel: 1606`, single-backslash M paths), `_style_excel_workbook()` |
| [main.py](file:///d:/PowerBi_project/backend/main.py) | FastAPI HTTP API, session cache, artifact downloads & SPA static hosting | `/api/health`, `/api/samples`, `/api/load-sample/{id}`, `/api/upload`, `/api/analyze`, `/api/simulate`, `/api/download/{artifact}` |
| [sample_data_gen.py](file:///d:/PowerBi_project/backend/sample_data_gen.py) | Reproducible synthetic generators for the 2 built-in datasets | `generate_retail_sales()` (`720` rows), `generate_customer_churn()` (`1,200` rows) |

---

## Frontend Components Deep Dive

- **Navigation Shell**: [DarkIconRail.jsx](file:///d:/PowerBi_project/frontend/src/components/DarkIconRail.jsx) (sticky `56px` dark pill), [FrostedSidebar.jsx](file:///d:/PowerBi_project/frontend/src/components/FrostedSidebar.jsx) (`220px` frosted glass, gliding white row pill, `⌘K` global search, live saffron count badge), [HaldenHeader.jsx](file:///d:/PowerBi_project/frontend/src/components/HaldenHeader.jsx) (sliding segmented control, `+ Upload file`, `Export / Power BI`).
- **Overview**: [HaldenOverview.jsx](file:///d:/PowerBi_project/frontend/src/components/HaldenOverview.jsx) (huge `useCountUp` metric, dense rounded `3px` bar chart with clamped ink tooltip, white insight strip with morphing CTA, Breakdown table with mini bar strips, collapsible Needs Attention cards + empty state).
- **Action Plan**: [PrescriptiveActionsTab.jsx](file:///d:/PowerBi_project/frontend/src/components/PrescriptiveActionsTab.jsx) (status underline tabs, category dropdown, search parity, sortable headers, `15/25/50` pagination, click-to-inspect rows).
- **Key Drivers, Forecast & Strategy**: [DriversForecastTab.jsx](file:///d:/PowerBi_project/frontend/src/components/DriversForecastTab.jsx), [FeatureImportanceChart.jsx](file:///d:/PowerBi_project/frontend/src/components/FeatureImportanceChart.jsx), [ForecastChart.jsx](file:///d:/PowerBi_project/frontend/src/components/ForecastChart.jsx), [WhatIfSimulator.jsx](file:///d:/PowerBi_project/frontend/src/components/WhatIfSimulator.jsx).
- **Modals & Setup**: [UploadAndProfile.jsx](file:///d:/PowerBi_project/frontend/src/components/UploadAndProfile.jsx), [DetailDrawer.jsx](file:///d:/PowerBi_project/frontend/src/components/DetailDrawer.jsx), [PowerBiExportModal.jsx](file:///d:/PowerBi_project/frontend/src/components/PowerBiExportModal.jsx).
- **Shared Utilities**: [formatLabel.js](file:///d:/PowerBi_project/frontend/src/utils/formatLabel.js) (unit-preserving label formatter) and [useCountUp.js](file:///d:/PowerBi_project/frontend/src/utils/useCountUp.js) (`requestAnimationFrame` out-expo number counter).

---

## REST API Reference

| Method & Endpoint | Description |
| :--- | :--- |
| `GET /api/health` | Returns server status (`"ok"`), active session ID, and `/powerbi_feed/` directory path. |
| `GET /api/samples` | Lists built-in sample datasets with row/column counts and plain-English descriptions. |
| `POST /api/load-sample/{sample_id}` | Loads `retail_sales` or `customer_churn`, profiles & cleans it, and returns `session_id` + `profile`. |
| `POST /api/upload` | Accepts `multipart/form-data` (`.csv`, `.xlsx`, `.xls`), auto-profiles it, and returns `session_id` + `profile`. |
| `POST /api/analyze` | Runs ML pipeline, forecasting, prescriptive generation, and `/powerbi_feed/` export. Returns `kpi_summary`, `model_metadata`, `summary_takeaway`, `rating_view`, `dim_prescriptions`, `dim_feature_importance`, `fact_forecast`, `fact_rows` (up to `2,500`), and `export`. |
| `POST /api/simulate` | Runs live inference on the session's trained model with user-adjusted slider overrides. |
| `GET /api/download/{artifact}` | Downloads `workbook`, `fact`, `prescriptions`, `metadata`, `features`, `forecast`, `guide`, `python_visual`, or `pbip_zip`. |

### Example `POST /api/analyze` Request
```json
{
  "session_id": "63899f719661",
  "target_override": "Revenue",
  "cap_outliers": true,
  "forecast_horizon": 12
}
```

### Example `POST /api/simulate` Request
```json
{
  "session_id": "63899f719661",
  "overrides": {
    "Product_Category": "Electronics",
    "Units_Sold": 95,
    "Ad_Spend": 1200
  }
}
```

---

## Universal Dataset Support

Verified end-to-end across diverse dataset shapes:

| Dataset Scenario | What PulseBI Insights Does Automatically |
| :--- | :--- |
| **Retail Sales (`720` rows)** | Imputes `42` missing values, caps `4` extreme spikes, compares Gradient Boosting vs. Random Forest (`R² = 0.9177`), runs monthly forecasting, and generates Pattern A & B insights (`Electronics` vs. `Beauty`, `Units Sold`). |
| **Customer Retention (`1,200` rows)** | Auto-selects `Churn` (`Yes / No`), selects winning classifier (`ROC-AUC = 0.8834`), builds natural Yes/No pattern takeaways (`NPS Score` & `Support Tickets`), and enables live risk simulation. |
| **Weather / Sensor Logs** | Preserves units (`Temperature (°C)`, `Cloud Cover (%)`, `Humidity (%)`, `Pressure (hPa)`, `Wind (km/h)`), tags `Station_URL` as context, auto-ranks `Take Umbrella (Yes / No)`, and uses planning/observation phrasing instead of sales jargon. |
| **Small Review Datasets (`< 40` rows)** | Displays **`Early Pattern`** instead of negative `R²`, formats ratings as `X.XX / 5`, excludes `Years_Ago` / `Review_ID` / `Reviewer_Name`, and scans low-rated comments across complaint themes. |
| **Messy CSVs (Currencies, `;`, CP1252)** | Skips leading title/blank rows, detects `;`/`\t`/`|` delimiters, decodes `cp1252`/`latin-1`, and parses `$`, `₹`, `€`, `£`, `(500.00)`, and `%`. |
| **Multi-Sheet Excel (`.xlsx`)** | Streams with `read_only=True`, skips `README`/notes sheets, auto-selects the primary data sheet, and samples sheets `> 25,000` rows. |
| **All-Text / Unique-ID Files** | Falls back cleanly to **Summary Mode** (`Record_Volume`) without throwing hard errors. |

---

## Power BI Desktop & `.pbip` Integration

Every analysis run updates `/powerbi_feed/`, `/powerbi_template/`, and [POWERBI_SETUP_GUIDE.md](file:///d:/PowerBi_project/POWERBI_SETUP_GUIDE.md) automatically.

### Output Tables in `/powerbi_feed/`
- **`Fact_Analytics.csv`**: Original cleaned columns + `Predicted_Target`, `Prediction_Delta`, `Priority_Tier`, `Action_Category`, and `Row_Prescription`.
- **`Dim_Prescriptions.csv`**: Top strategic recommendations with `Headline`, `Detail`, `Next_Step`, driver weights, records impacted, and estimated impact.
- **`Model_Metadata.csv`**: Dataset name, target metric, winning model score, baseline vs. forecasted metric, record counts, and UTC refresh timestamp.
- **`Dim_Feature_Importance.csv`**: Ranked importance scores, directions, correlations, and top segments.
- **`Fact_Forecast.csv`**: Period dates, actuals, forecasts, and lower/upper bounds *(present when time-series forecasting runs)*.
- **`Prescriptive_Analytics_Workbook.xlsx`**: Styled single-file Excel workbook containing all sheets above with frozen headers and auto-filters.

### Pre-Built 3-Page `.pbip` Project (`powerbi_template/PrescriptiveAnalytics.pbip`)
Uses **PBIR-Legacy `report.json`** + **TMDL semantic model** (`compatibilityLevel: 1606`) with a parameterized `FeedFolderPath` M expression:
- **Page 1 — Executive Summary (`1280×720`)**: 5 KPI cards (`Baseline KPI`, `Forecasted KPI`, `Uplift %`, `High-Priority Action Count`, `Model Score`), Priority Tier Donut Chart, and `Dim_Prescriptions` table.
- **Page 2 — Prescriptive Actions (`1280×720`)**: `Priority_Tier` & `Action_Category` dropdown slicers + wide `Fact_Analytics` table.
- **Page 3 — Drivers & Forecast (`1280×720`)**: Horizontal `Dim_Feature_Importance` bar chart + `Fact_Forecast` line chart (`Actual_Value`, `Forecast_Value`, `Lower_Bound`, `Upper_Bound`).

### Exact DAX Measures (Pre-Wired in `_Measures.tmdl`)
```dax
Baseline KPI =
SELECTEDVALUE(Model_Metadata[Baseline_KPI], AVERAGE(Fact_Analytics[Revenue]))

Forecasted KPI =
SELECTEDVALUE(Model_Metadata[Forecasted_KPI], AVERAGE(Fact_Analytics[Predicted_Target]))

Uplift % =
DIVIDE([Forecasted KPI] - [Baseline KPI], ABS([Baseline KPI]), 0)

High-Priority Action Count =
CALCULATE(COUNTROWS(Fact_Analytics), Fact_Analytics[Priority_Tier] = "High")

Model Score =
SELECTEDVALUE(Model_Metadata[Primary_Metric_Score], 0)
```
See [POWERBI_SETUP_GUIDE.md](file:///d:/PowerBi_project/POWERBI_SETUP_GUIDE.md) for full setup instructions and the optional Python visual script ([powerbi_feature_importance_visual.py](file:///d:/PowerBi_project/powerbi_template/powerbi_feature_importance_visual.py)).

---

## Visual Design System

| Token | Value | Usage |
| :--- | :--- | :--- |
| Canvas Gradient | `#F1F2F3 → #E3E5E8` + faint top-right saffron glow | Full-viewport calm background |
| Frosted Glass | `rgba(255,255,255,0.66)` + `blur(24px) saturate(1.3)` | Cards, sidebar, modals (`24px` radius) |
| Ink | `#111216` / rail `#14151A` | Primary text, buttons, dark icon rail, tooltips |
| Secondary / Muted | `#3A3C42` / `#8A8D94` | Supporting copy, uppercase micro-labels |
| Single Accent — Saffron | `#F4B43A` (pale `#FDF0D3` / ink `#8A5A00`) | Count badges, current bar, delta chips, `✓ Done` pills |
| Alert Red | `#E5484D` | Reserved strictly for urgent/negative risk points |
| Typography | `Inter` (variable), `tabular-nums` | `72–84px` light headline metric (`-0.06em`), `10.5px` micro-labels |
| Motion | Spring `cubic-bezier(.34,1.56,.64,1)` · Out-expo `cubic-bezier(.16,1,.3,1)` | Staggered card rise, bar wave, gliding pills, morphing CTAs |

---

## Verification & Testing

Run the end-to-end verification suite:
```powershell
python test_pipeline.py
```
This validates both built-in datasets (`customer_churn` & `retail_sales`), target auto-detection, ML model selection, live `/api/simulate`, all exported CSV/Excel files in `/powerbi_feed/`, `POWERBI_SETUP_GUIDE.md`, `.pbip` JSON integrity, and all `/api/download/*` endpoints.

Rebuild the frontend production bundle after UI edits:
```powershell
cd frontend
npm run build
```

---

## Troubleshooting

- **Port `8000` already in use**: Check running Python processes (`Get-NetTCPConnection -LocalPort 8000 -State Listen`) or stop the previous `run.py` window before restarting.
- **OpenBLAS memory error on Windows**: Launch with `$env:OPENBLAS_NUM_THREADS="1"; $env:OMP_NUM_THREADS="1"; python run.py`.
- **Power BI `.pbip` won't open**: Enable **Power BI Project (`.pbip`) save option** and **Store semantic model using TMDL format** in `File → Options and settings → Options → Preview features`, then restart Power BI Desktop.
- **Moved project folder**: Update the `FeedFolderPath` parameter in Power BI Desktop via `Transform data → Edit parameters`, then click **Home → Refresh**.
- **UI shows an older build**: Run `npm run build` inside `frontend/` and hard-refresh your browser (`Ctrl + Shift + R`).

---

Built with **FastAPI**, **Pandas**, **Scikit-Learn**, **Statsmodels**, **OpenPyXL**, **React**, **Vite**, **Tailwind CSS**, and **Recharts**.
