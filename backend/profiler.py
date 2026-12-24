"""Universal dataset profiling, unit-preserving human labels, safe multi-sheet Excel loading & goal auto-pick."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import openpyxl
import pandas as pd


MAX_ROWS_SAMPLE = 25_000

ID_NAME_PATTERN = re.compile(
    r"(^id$|_id$|\bid\b|^uuid|^guid|^cust.*id|^txn|^trans.*id|^order.*id|^invoice.*id|^review.*id|^sku$|^code$|_code$|^ref$|^key$|phone|mobile|tel$|zip|postal|pin_?code)",
    re.IGNORECASE,
)
URL_EMAIL_NAME_PATTERN = re.compile(r"(url|link|website|href|email|e_?mail)", re.IGNORECASE)
PERSON_NAME_PATTERN = re.compile(
    r"(^name$|full_?name|first_?name|last_?name|customer_?name|reviewer_?name|author|user_?name|contact_?name|employee_?name|person)",
    re.IGNORECASE,
)
TIME_META_PATTERN = re.compile(
    r"(years?_?ago|time_?ago|months?_?ago|days?_?ago|weeks?_?ago|posted_?ago|^age_?of|^year$|^month$|^day$|^week$)",
    re.IGNORECASE,
)
DATE_NAME_PATTERN = re.compile(
    r"(date|time|timestamp|period|month|week|day|year|dt$|dob|created|updated|signed)",
    re.IGNORECASE,
)
FREE_TEXT_NAME_PATTERN = re.compile(
    r"(comment|review|feedback|notes?|description|message|remarks?|complaint|excerpt|body|text)",
    re.IGNORECASE,
)
CURRENCY_STRIP_RE = re.compile(r"[\$₹€£¥,\s%]")
ACCOUNTING_NEG_RE = re.compile(r"^\((.+)\)$")

# Explicit outcome / decision columns rank highest over raw descriptive numbers
EXPLICIT_OUTCOME_KEYWORDS = [
    ("attrition", 118),
    ("churn", 117),
    ("placed", 116),
    ("net_profit", 115),
    ("gross_profit", 114),
    ("profit", 113),
    ("revenue", 112),
    ("sales", 111),
    ("prognosis", 110),
    ("diagnosis", 109),
    ("disease", 108),
    ("target", 107),
    ("status", 106),
    ("readmitted", 105),
    ("readmission", 105),
    ("rating", 104),
    ("converted", 104),
    ("conversion", 103),
    ("default", 103),
    ("stars", 102),
    ("review_score", 102),
    ("monthlyincome", 101),
    ("monthly_income", 101),
    ("outcome", 99),
    ("result", 98),
    ("condition", 96),
    ("illness", 96),
    ("fraud", 95),
    ("approved", 94),
    ("cancel", 93),
    ("retain", 92),
    ("retention", 92),
    ("mrr", 91),
    ("arr", 91),
    ("gmv", 89),
    ("margin", 88),
    ("income", 87),
    ("amount", 85),
    ("total", 84),
    ("cost", 80),
    ("expense", 80),
    ("demand", 80),
    ("score", 76),
    ("nps", 76),
    ("dailyrate", 75),
    ("daily_rate", 75),
    ("value", 72),
    ("units_sold", 72),
    ("orders", 70),
    ("quantity", 69),
    ("price", 68),
    ("spend", 66),
    ("salary", 66),
]

TARGET_ID_NAME_RE = re.compile(
    r"(^id$|_id$|\bid\b|uuid|guid|number|\bno\.?\b|_no$|^no_|code|index|^sr[_.\s-]*no|^sl[_.\s-]*no|serial|phone|mobile|\btel$|email|e_?mail|\bname\b|_name$|^name_|sku|\bzip\b|postal|pin_?code)",
    re.IGNORECASE,
)

DEMOGRAPHIC_COMPACT_SET = {
    "maritalstatus",
    "gender",
    "sex",
    "race",
    "ethnicity",
    "nationality",
    "religion",
    "educationfield",
    "age",
    "dob",
    "dateofbirth",
    "birthdate",
    "address",
    "homeaddress",
    "caste",
    "bloodgroup",
}

DEMOGRAPHIC_TOKEN_SET = {
    "marital",
    "gender",
    "sex",
    "race",
    "ethnicity",
    "nationality",
    "religion",
    "educationfield",
    "age",
    "dob",
    "birthdate",
}

MAX_ELIGIBLE_CATEGORIES = 10
MAX_ADVANCED_CATEGORIES = 20

PRESERVE_ACRONYMS = {
    "id", "nps", "roas", "roi", "mrr", "arr", "aov", "clv", "ltv", "gmv",
    "hr", "it", "ai", "sku", "url", "api", "usa", "uk", "eu", "emea", "apac",
    "usd", "eur", "inr", "gbp", "gdp", "aqi", "bmi", "rpm", "mph",
}
UNIT_SUFFIX_MAP = {
    "pct": "(%)",
    "percent": "(%)",
    "percentage": "(%)",
    "c": "(°C)",
    "celsius": "(°C)",
    "degc": "(°C)",
    "f": "(°F)",
    "fahrenheit": "(°F)",
    "degf": "(°F)",
    "hpa": "(hPa)",
    "kpa": "(kPa)",
    "kmh": "(km/h)",
    "kph": "(km/h)",
    "mph": "(mph)",
    "ms": "(m/s)",
    "mm": "(mm)",
    "cm": "(cm)",
    "km": "(km)",
    "mi": "(mi)",
    "kg": "(kg)",
    "kgs": "(kg)",
    "lb": "(lb)",
    "lbs": "(lb)",
    "gm": "(g)",
    "gms": "(g)",
    "usd": "(USD)",
    "eur": "(EUR)",
    "inr": "(INR)",
    "gbp": "(GBP)",
    "hrs": "(hrs)",
    "hr": "(hr)",
    "min": "(min)",
    "sec": "(sec)",
}
DROP_SUFFIX_RE = re.compile(r"_(90d|30d|60d|12m|7d|flag|ind|bin|bool|num|val)$", re.IGNORECASE)

SPORTS_TEAM_ABBR = {
    "pak": "Pakistan",
    "ind": "India",
    "aus": "Australia",
    "eng": "England",
    "rsa": "South Africa",
    "nz": "New Zealand",
    "sl": "Sri Lanka",
    "ban": "Bangladesh",
    "afg": "Afghanistan",
    "wi": "West Indies",
    "zim": "Zimbabwe",
    "ire": "Ireland",
    "ned": "Netherlands",
    "sco": "Scotland",
}
SPORTS_STAT_TOKENS = {
    "runs", "run", "wkts", "wkt", "wickets", "wicket", "score", "scored",
    "overs", "over", "rr", "nrr", "sr", "econ", "economy", "fours", "sixes",
    "extras", "balls", "goals", "goal", "points", "pts", "wins", "win",
    "losses", "loss", "margin", "target", "batting", "bowling", "innings",
}
SPORTS_STAT_LABEL_MAP = {
    "wkts": "Wickets",
    "wkt": "Wicket",
    "rr": "Run Rate",
    "nrr": "Net Run Rate",
    "sr": "Strike Rate",
    "econ": "Economy Rate",
    "pts": "Points",
}


from backend.insight_rules import detect_domain, humanize_col_smart, load_rules


def humanize_column_name(name: str, domain_id: str | None = None) -> str:
    """Turn snake_case/camelCase column names into readable labels using insight_rules.json."""
    return humanize_col_smart(name, domain_id=domain_id)


def _friendly_type_label(ctype: str) -> str:
    return {
        "date": "Date",
        "numeric_kpi": "Number",
        "binary": "Yes / No",
        "categorical": "Category",
        "id": "Context / ID",
        "text": "Written Feedback",
        "context": "Context",
    }.get(ctype, "Category")


@dataclass
class ProfileResult:
    cleaned_df: pd.DataFrame
    raw_shape: tuple[int, int]
    cleaned_shape: tuple[int, int]
    column_types: dict[str, str]
    column_details: list[dict[str, Any]]
    date_columns: list[str]
    primary_date_col: str | None
    id_columns: list[str]
    numeric_columns: list[str]
    categorical_columns: list[str]
    binary_columns: list[str]
    context_columns: list[str]
    candidate_targets: list[dict[str, Any]]
    selected_target: str
    problem_type: str  # "regression", "classification", or "summary"
    has_time_series: bool
    cleaning_summary: dict[str, Any]
    missing_before: dict[str, int]
    outliers_capped: dict[str, int] = field(default_factory=dict)
    exploratory_mode: bool = False
    sheet_info: dict[str, Any] | None = None
    advanced_candidate_targets: list[dict[str, Any]] = field(default_factory=list)
    excluded_targets: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_shape": {"rows": self.raw_shape[0], "cols": self.raw_shape[1]},
            "cleaned_shape": {"rows": self.cleaned_shape[0], "cols": self.cleaned_shape[1]},
            "column_types": self.column_types,
            "column_details": self.column_details,
            "date_columns": self.date_columns,
            "primary_date_col": self.primary_date_col,
            "id_columns": self.id_columns,
            "numeric_columns": self.numeric_columns,
            "categorical_columns": self.categorical_columns,
            "binary_columns": self.binary_columns,
            "context_columns": self.context_columns,
            "candidate_targets": self.candidate_targets,
            "advanced_candidate_targets": self.advanced_candidate_targets,
            "excluded_targets": self.excluded_targets,
            "selected_target": self.selected_target,
            "selected_target_label": humanize_column_name(self.selected_target),
            "problem_type": self.problem_type,
            "has_time_series": self.has_time_series,
            "exploratory_mode": self.exploratory_mode,
            "cleaning_summary": self.cleaning_summary,
            "sheet_info": self.sheet_info,
            "missing_before": {k: int(v) for k, v in self.missing_before.items() if v > 0},
            "outliers_capped": {k: int(v) for k, v in self.outliers_capped.items() if v > 0},
        }


def _detect_delimiter(text_sample: str) -> str:
    candidates = [",", ";", "\t", "|"]
    lines = [ln for ln in text_sample.splitlines()[:15] if ln.strip()]
    if not lines:
        return ","
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:8]), delimiters=",;\t|")
        if dialect.delimiter in candidates:
            return dialect.delimiter
    except Exception:
        pass
    scores = {}
    for d in candidates:
        counts = [ln.count(d) for ln in lines[:10]]
        scores[d] = ((sum(counts) / len(counts)) - (np.std(counts) * 0.5)) if max(counts) > 0 else 0.0
    best = max(scores.items(), key=lambda x: x[1])
    return best[0] if best[1] > 0 else ","


def _looks_bad_header(df: pd.DataFrame) -> bool:
    cols = [str(c).strip() for c in df.columns]
    if not cols:
        return True
    unnamed_ratio = sum(1 for c in cols if not c or c.lower().startswith("unnamed:")) / len(cols)
    empty_col_ratio = float(df.isna().all(axis=0).mean()) if len(df) > 0 else 0.0
    return unnamed_ratio >= 0.4 or empty_col_ratio >= 0.5


def _find_best_header_row(raw_no_header: pd.DataFrame) -> int:
    best_row = 0
    best_score = -1.0
    for i in range(min(12, len(raw_no_header))):
        row = raw_no_header.iloc[i]
        non_null = [str(v).strip() for v in row if pd.notna(v) and str(v).strip() != ""]
        if len(non_null) < 2:
            continue
        unique_ratio = len(set(non_null)) / len(non_null)
        non_numeric_ratio = sum(
            1 for v in non_null if not re.fullmatch(r"[-+]?[\$₹€£¥]?\d[\d,\.]*%?", v)
        ) / len(non_null)
        score = len(non_null) * 1.5 + unique_ratio * 2.0 + non_numeric_ratio * 2.5
        if score > best_score:
            best_score = score
            best_row = i
    return best_row


def _dedupe_columns(cols: list[Any]) -> list[str]:
    seen: dict[str, int] = {}
    out: list[str] = []
    for idx, c in enumerate(cols):
        name = str(c).strip() if pd.notna(c) else ""
        if not name or name.lower().startswith("unnamed:"):
            name = f"Column_{idx + 1}"
        if name in seen:
            seen[name] += 1
            out.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 0
            out.append(name)
    return out


def _read_excel_safe_stream(content: bytes) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Open Excel in read_only=True mode, pick primary data sheet, and sample cleanly if > 25,000 rows."""
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        sheet_names = list(wb.sheetnames)
        if not sheet_names:
            raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

        # Score sheets to find the primary tabular data sheet
        skip_name_re = re.compile(r"^(readme|notes?|info|cover|contents|index|summary_?meta|instructions?)$", re.IGNORECASE)
        best_ws_name = sheet_names[0]
        best_score = -1.0
        for sname in sheet_names:
            ws = wb[sname]
            est_rows = ws.max_row or 0
            est_cols = ws.max_column or 0
            # Sample first 5 rows in case max_row/max_column metadata is missing
            if est_rows <= 1 or est_cols <= 1:
                probe = []
                for idx, row in enumerate(ws.iter_rows(values_only=True)):
                    probe.append(row)
                    if idx >= 15:
                        break
                est_rows = max(est_rows, len(probe))
                est_cols = max([est_cols] + [sum(1 for v in r if v is not None) for r in probe])
            if est_rows < 2 or est_cols < 2:
                score = 0.1
            else:
                score = float(min(est_rows, 50_000) * min(est_cols, 50))
            if skip_name_re.search(sname.strip()):
                score *= 0.25
            if score > best_score:
                best_score = score
                best_ws_name = sname

        ws = wb[best_ws_name]
        est_total = ws.max_row or 0
        stride = max(1, (est_total // MAX_ROWS_SAMPLE) + 1) if est_total > MAX_ROWS_SAMPLE + 200 else 1

        rows_collected: list[list[Any]] = []
        skipped_empty = 0
        total_seen = 0
        for row in ws.iter_rows(values_only=True):
            total_seen += 1
            if not any(v is not None and str(v).strip() != "" for v in row):
                skipped_empty += 1
                continue
            # Always keep first 15 rows intact for smart header detection
            if total_seen <= 15 or (total_seen % stride == 0):
                rows_collected.append(list(row))
                if len(rows_collected) >= MAX_ROWS_SAMPLE + 15:
                    continue
    finally:
        wb.close()

    if not rows_collected:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    max_len = max(len(r) for r in rows_collected)
    padded = [r + [None] * (max_len - len(r)) for r in rows_collected]
    raw_df = pd.DataFrame(padded)
    hdr_idx = _find_best_header_row(raw_df)
    if hdr_idx >= len(raw_df) - 1:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    new_cols = _dedupe_columns(raw_df.iloc[hdr_idx].tolist())
    df = raw_df.iloc[hdr_idx + 1 :].reset_index(drop=True)
    df.columns = new_cols
    df = df.dropna(how="all").reset_index(drop=True)
    if len(df) > MAX_ROWS_SAMPLE:
        df = df.iloc[:MAX_ROWS_SAMPLE].reset_index(drop=True)

    sheet_info = {
        "sheet_selected": best_ws_name,
        "total_sheets": len(sheet_names),
        "all_sheets": sheet_names,
        "sampled": stride > 1 or est_total > MAX_ROWS_SAMPLE,
        "original_rows_est": max(est_total - 1, len(df)),
    }
    return df, sheet_info


def load_dataframe(content: bytes, filename: str) -> pd.DataFrame:
    """Load CSV or Excel bytes safely with encoding/delimiter auto-detect, smart headers, and large-file sampling."""
    if not content:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    lower = filename.lower()
    if lower.endswith(".csv"):
        decoded_text: str | None = None
        used_enc = "utf-8-sig"
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                decoded_text = content.decode(enc)
                used_enc = enc
                break
            except UnicodeDecodeError:
                continue
        if decoded_text is None:
            raise ValueError("We couldn't read this file. Please re-save it as a standard CSV or Excel (.xlsx) workbook and try again.")
        if not decoded_text.strip():
            raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

        delim = _detect_delimiter(decoded_text)
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=used_enc, sep=delim, on_bad_lines="skip")
        except Exception as exc:
            raise ValueError("We couldn't read this CSV layout. Please verify the file has consistent rows and columns.") from exc

        if _looks_bad_header(df) and len(df) >= 1:
            raw = pd.read_csv(io.BytesIO(content), encoding=used_enc, sep=delim, header=None, on_bad_lines="skip")
            raw = raw.dropna(how="all").reset_index(drop=True)
            if not raw.empty:
                hdr_idx = _find_best_header_row(raw)
                if hdr_idx < len(raw) - 1:
                    new_cols = _dedupe_columns(raw.iloc[hdr_idx].tolist())
                    df = raw.iloc[hdr_idx + 1 :].reset_index(drop=True)
                    df.columns = new_cols
        else:
            df.columns = _dedupe_columns(list(df.columns))

        df = df.dropna(how="all").reset_index(drop=True)
        if len(df) > MAX_ROWS_SAMPLE:
            df = df.sample(n=MAX_ROWS_SAMPLE, random_state=42).reset_index(drop=True)
        if df.empty or len(df.columns) == 0:
            raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")
        return df

    if lower.endswith(".xlsx"):
        try:
            df, sheet_info = _read_excel_safe_stream(content)
            df.attrs["sheet_info"] = sheet_info
            return df
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("We couldn't open this Excel workbook. Please check that it isn't password-protected or corrupted.") from exc

    if lower.endswith(".xls"):
        try:
            df = pd.read_excel(io.BytesIO(content))
            if _looks_bad_header(df):
                raw = pd.read_excel(io.BytesIO(content), header=None).dropna(how="all").reset_index(drop=True)
                if not raw.empty:
                    hdr_idx = _find_best_header_row(raw)
                    if hdr_idx < len(raw) - 1:
                        df = raw.iloc[hdr_idx + 1 :].reset_index(drop=True)
                        df.columns = _dedupe_columns(raw.iloc[hdr_idx].tolist())
            else:
                df.columns = _dedupe_columns(list(df.columns))
            df = df.dropna(how="all").reset_index(drop=True)
            if len(df) > MAX_ROWS_SAMPLE:
                df = df.sample(n=MAX_ROWS_SAMPLE, random_state=42).reset_index(drop=True)
            return df
        except Exception as exc:
            raise ValueError("We couldn't open this Excel file. Please save it as .xlsx or .csv and try again.") from exc

    raise ValueError("Please upload a standard spreadsheet or CSV file (.csv or .xlsx).")


def _coerce_numeric_string_series(s: pd.Series) -> tuple[pd.Series | None, float]:
    if pd.api.types.is_bool_dtype(s):
        return None, 0.0
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce"), 1.0
    non_null = s.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) < 1:
        return None, 0.0

    def _clean_num_str(val: Any) -> str:
        if val is None or not isinstance(val, str):
            return ""
        t = val.strip()
        neg_match = ACCOUNTING_NEG_RE.match(t)
        if neg_match:
            t = "-" + neg_match.group(1)
        return CURRENCY_STRIP_RE.sub("", t)

    str_s = s.astype(str).str.strip()
    is_missing_tok = s.isna() | (str_s == "") | str_s.str.lower().isin(["na", "n/a", "null", "none", "-", "--"])
    cleaned = str_s.map(_clean_num_str)
    has_digit = cleaned.str.contains(r"\d", regex=True, na=False)
    cleaned = cleaned.where(has_digit & ~is_missing_tok, np.nan)
    parsed = pd.to_numeric(cleaned, errors="coerce")

    valid_denom = int((~is_missing_tok).sum())
    if valid_denom == 0:
        return None, 0.0
    ratio = float(parsed.notna().sum()) / valid_denom
    return (parsed, ratio) if ratio >= 0.70 else (None, ratio)


def _is_parseable_date_series(series: pd.Series, col_name: str) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if pd.api.types.is_bool_dtype(series) or pd.api.types.is_numeric_dtype(series):
        return False
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) < 2:
        return False
    sample = non_null.sample(min(len(non_null), 200), random_state=42)
    has_sep = sample.str.contains(
        r"[-/.]|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec", case=False, regex=True
    ).mean()
    if has_sep < 0.55 and not DATE_NAME_PATTERN.search(col_name):
        return False
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return float(parsed.notna().mean()) >= 0.70


def _looks_like_url_or_email(s: pd.Series, col_name: str) -> bool:
    if URL_EMAIL_NAME_PATTERN.search(col_name):
        return True
    non_null = s.dropna().astype(str).str.strip()
    if non_null.empty:
        return False
    sample = non_null.head(80)
    url_ratio = sample.str.contains(r"^(https?://|www\.)", case=False, regex=True).mean()
    email_ratio = sample.str.contains(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", regex=True).mean()
    return float(max(url_ratio, email_ratio)) >= 0.6


def _detect_column_type(df: pd.DataFrame, col: str) -> str:
    s = df[col]
    n_rows = max(len(df), 1)
    non_null = s.dropna()
    n_unique = int(non_null.nunique())
    unique_ratio = n_unique / max(len(non_null), 1)

    if len(non_null) == 0:
        return "context"

    if _is_parseable_date_series(s, col):
        return "date"

    if _looks_like_url_or_email(s, col):
        return "context"

    if ID_NAME_PATTERN.search(col) and unique_ratio >= 0.55 and not pd.api.types.is_float_dtype(s):
        return "id"

    if pd.api.types.is_bool_dtype(s):
        return "binary"

    if pd.api.types.is_numeric_dtype(s):
        if n_unique == 2:
            return "binary"
        if pd.api.types.is_integer_dtype(s) and unique_ratio >= 0.95 and n_rows >= 40:
            diffs = non_null.sort_values().diff().dropna()
            if len(diffs) > 0 and (diffs == 1).mean() > 0.95:
                return "id"
        if n_unique <= 1:
            return "context"
        return "numeric_kpi"

    # String / object columns
    str_vals = non_null.astype(str).str.strip()
    avg_len = float(str_vals.str.len().mean()) if len(str_vals) else 0.0
    if n_unique == 2:
        return "binary"
    if FREE_TEXT_NAME_PATTERN.search(col) and avg_len >= 10:
        return "text"
    if avg_len >= 28 and unique_ratio >= 0.45:
        return "text"
    if PERSON_NAME_PATTERN.search(col) and unique_ratio >= 0.45:
        return "context"
    if unique_ratio >= 0.92 and n_rows >= 25:
        return "id"
    return "categorical"


def _is_context_column(col: str, ctype: str) -> bool:
    if ctype in ("id", "date", "text", "context"):
        return True
    if TIME_META_PATTERN.search(col):
        return True
    return False


def _is_demographic_column(col: str) -> bool:
    compact = re.sub(r"[^a-z0-9]", "", str(col or "").lower())
    if compact in DEMOGRAPHIC_COMPACT_SET:
        return True
    tokens = {t.lower() for t in re.split(r"[^a-zA-Z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(col or ""))) if t}
    return bool(tokens & DEMOGRAPHIC_TOKEN_SET)


def _evaluate_target_candidate(
    col: str, col_type: str, s: pd.Series
) -> tuple[bool, bool, int, str, str | None]:
    """Return (eligible, advanced_eligible, score, reason, exclusion_reason)."""
    label = humanize_column_name(col)
    lower = col.lower().replace(" ", "_").replace("-", "_")
    compact = re.sub(r"[^a-z0-9]", "", lower)
    non_null = s.dropna()
    n_rows = max(len(non_null), 1)
    n_unique = int(non_null.nunique())
    unique_ratio = n_unique / n_rows

    # Rule 2: Constant / single-value columns
    if n_unique <= 1:
        return (
            False,
            False,
            -100,
            "Constant column",
            f"'{label}' only has 1 unique value, so there is nothing meaningful to predict.",
        )

    # Rule 5: Date / timeline columns
    if col_type == "date" or TIME_META_PATTERN.search(col):
        return (
            False,
            False,
            -100,
            "Timeline column",
            f"'{label}' is a date or timeline column. It is used to track trends over time, not as a prediction target.",
        )

    # Rule 1: IDs, contact info, names & unique keys
    if col_type == "id" or TARGET_ID_NAME_RE.search(col) or URL_EMAIL_NAME_PATTERN.search(col):
        return (
            False,
            False,
            -100,
            "Identifier column",
            f"'{label}' looks like an ID, number, code, or unique name, so it isn't a valid prediction target.",
        )
    if col_type != "numeric_kpi" and n_rows >= 20 and unique_ratio > 0.90:
        return (
            False,
            False,
            -100,
            "Unique identifier",
            f"'{label}' has over 90% unique values ({n_unique:,} of {n_rows:,} rows), so it acts like an ID rather than an outcome.",
        )
    if col_type == "numeric_kpi" and pd.api.types.is_integer_dtype(non_null) and n_rows >= 25 and unique_ratio > 0.90:
        diffs = non_null.sort_values().diff().dropna()
        if len(diffs) > 0 and float((diffs == 1).mean()) > 0.90:
            return (
                False,
                False,
                -100,
                "Row index column",
                f"'{label}' is a sequential row index, so it isn't a valid prediction target.",
            )

    # Rule 4a: Free-text notes
    if col_type == "text":
        return (
            False,
            False,
            -100,
            "Free-text notes",
            f"'{label}' contains free-text notes rather than a numeric metric or clean outcome category.",
        )

    if col_type == "context":
        return (
            False,
            False,
            -100,
            "Context column",
            f"'{label}' is a context column and isn't suited as a prediction target.",
        )

    # Rule 3: Personal / demographic attributes (hidden by default; allowed in Advanced toggle)
    if _is_demographic_column(col):
        return (
            False,
            True,
            18,
            "Personal / demographic attribute",
            f"'{label}' is a personal or demographic attribute. Enable 'Advanced / Show all columns' if you intentionally want to analyze it.",
        )

    # Rule 4b: High-cardinality categories (> 10 hidden by default; 11–20 allowed in Advanced; > 20 blocked)
    if col_type == "categorical":
        if n_unique > MAX_ADVANCED_CATEGORIES:
            return (
                False,
                False,
                -100,
                "Too many categories",
                f"'{label}' has {n_unique} unique categories (too many for a clean outcome target — best results need 2 to 10).",
            )
        if n_unique > MAX_ELIGIBLE_CATEGORIES:
            return (
                False,
                True,
                22,
                f"Many categories ({n_unique})",
                f"'{label}' has {n_unique} unique categories. Default targets allow 2–10 clean categories — enable 'Advanced / Show all columns' to include it.",
            )

    # Eligible business outcomes — score highest-priority outcomes first
    score = -100
    reason = ""
    for kw, kw_score in EXPLICIT_OUTCOME_KEYWORDS:
        kw_compact = kw.replace("_", "")
        if kw in lower or (len(kw_compact) >= 5 and kw_compact in compact):
            if col_type == "binary":
                score, reason = kw_score, f"Key outcome ({label})"
                break
            if col_type == "numeric_kpi":
                std = float(pd.to_numeric(s, errors="coerce").std() or 0.0)
                if std > 0:
                    score, reason = kw_score, f"Main metric ({label})"
                    break
            if col_type == "categorical" and 2 <= n_unique <= MAX_ELIGIBLE_CATEGORIES:
                score, reason = kw_score - 3, f"Key status ({label})"
                break

    if score < 0:
        if col_type == "binary":
            vc = non_null.value_counts(normalize=True)
            if len(vc) == 2 and vc.min() >= 0.02:
                uniq_str = {str(x).strip().lower() for x in non_null.unique()}
                if uniq_str <= {"0", "1", "0.0", "1.0"}:
                    score, reason = 48, "Yes / No indicator flag"
                else:
                    score, reason = 62, "Two-value outcome"
            else:
                score, reason = 35, "Two-value column"
        elif col_type == "numeric_kpi":
            std = float(pd.to_numeric(s, errors="coerce").std() or 0.0)
            if std == 0:
                return (
                    False,
                    False,
                    -100,
                    "Constant column",
                    f"'{label}' has zero variation, so there is nothing to predict.",
                )
            score, reason = 55, "Numeric metric"
        elif col_type == "categorical" and 2 <= n_unique <= MAX_ELIGIBLE_CATEGORIES:
            score, reason = 38, f"Category ({n_unique} values)"
        else:
            return (
                False,
                False,
                -100,
                "Not used as goal",
                f"'{label}' isn't a valid prediction target.",
            )

    return True, True, score, reason, None


def _score_target_candidate(col: str, col_type: str, s: pd.Series) -> tuple[int, str]:
    elig, _, score, reason, _ = _evaluate_target_candidate(col, col_type, s)
    return (score, reason) if elig else (-100, reason)


def _pick_primary_date_col(date_cols: list[str], df: pd.DataFrame) -> str | None:
    if not date_cols:
        return None
    scored: list[tuple[int, str]] = []
    for c in date_cols:
        lower = c.lower()
        score = 50
        if any(k in lower for k in ("order_date", "sale_date", "transaction_date", "invoice_date", "date", "period")):
            score += 30
        if any(k in lower for k in ("signup", "birth", "dob", "created", "join")):
            score -= 10
        score += min(int(df[c].dropna().nunique()), 40)
        scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def profile_and_clean(
    df: pd.DataFrame,
    target_override: str | None = None,
    cap_outliers: bool = True,
    allow_advanced_target: bool = False,
) -> ProfileResult:
    """Profile any dataset safely, preserve units in human names, tag context columns, and never crash."""
    if df is None or df.empty or len(df.columns) == 0:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    sheet_info = df.attrs.get("sheet_info")
    raw_shape = (int(df.shape[0]), int(df.shape[1]))
    cleaned = df.copy()
    cleaned.columns = _dedupe_columns(list(cleaned.columns))

    empty_cols = [c for c in cleaned.columns if cleaned[c].isna().all()]
    if empty_cols:
        cleaned = cleaned.drop(columns=empty_cols)
    cleaned = cleaned.dropna(how="all").reset_index(drop=True)

    if cleaned.empty or len(cleaned.columns) == 0:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    missing_before = {c: int(cleaned[c].isna().sum()) for c in cleaned.columns}

    # Aggressive numeric cleaning (strips $, ₹, €, £, commas, %, spaces)
    converted_numeric_cols: list[str] = []
    for col in cleaned.columns:
        if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
            if ID_NAME_PATTERN.search(col) or URL_EMAIL_NAME_PATTERN.search(col) or FREE_TEXT_NAME_PATTERN.search(col):
                continue
            if _is_parseable_date_series(cleaned[col], col):
                continue
            parsed_num, ratio = _coerce_numeric_string_series(cleaned[col])
            if parsed_num is not None and ratio >= 0.70:
                cleaned[col] = parsed_num
                converted_numeric_cols.append(col)

    column_types = {col: _detect_column_type(cleaned, col) for col in cleaned.columns}
    date_cols = [c for c, t in column_types.items() if t == "date"]
    id_cols = [c for c, t in column_types.items() if t == "id"]
    numeric_cols = [c for c, t in column_types.items() if t == "numeric_kpi"]
    categorical_cols = [c for c, t in column_types.items() if t == "categorical"]
    binary_cols = [c for c, t in column_types.items() if t == "binary"]
    context_cols = [c for c in cleaned.columns if _is_context_column(c, column_types[c])]

    # Clean dates
    primary_date_col = _pick_primary_date_col(date_cols, cleaned)
    total_imputed = 0
    for col in date_cols:
        parsed = pd.to_datetime(cleaned[col], errors="coerce", format="mixed")
        n_miss = int(parsed.isna().sum())
        if n_miss > 0:
            parsed = parsed.ffill().bfill()
            total_imputed += n_miss
        cleaned[col] = parsed.dt.strftime("%Y-%m-%d")

    # Clean numeric columns
    outliers_capped: dict[str, int] = {}
    for col in numeric_cols:
        s = pd.to_numeric(cleaned[col], errors="coerce")
        n_miss = int(s.isna().sum())
        if n_miss > 0:
            med = float(s.median()) if s.notna().any() else 0.0
            s = s.fillna(med)
            total_imputed += n_miss
        if cap_outliers and len(s) >= 20:
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            if iqr > 0:
                lower_b, upper_b = q1 - 3.0 * iqr, q3 + 3.0 * iqr
                n_out = int(((s < lower_b) | (s > upper_b)).sum())
                if n_out > 0:
                    s = s.clip(lower=lower_b, upper=upper_b)
                    outliers_capped[col] = n_out
        non_na = s.dropna()
        if len(non_na) > 0 and (non_na % 1 == 0).all() and col not in converted_numeric_cols:
            cleaned[col] = s.round().astype(int)
        else:
            cleaned[col] = s.round(4)

    # Clean categorical & binary columns
    for col in categorical_cols + binary_cols:
        s = cleaned[col]
        n_miss = int(s.isna().sum())
        if n_miss > 0:
            modes = s.dropna().mode()
            cleaned[col] = s.fillna(modes.iloc[0] if len(modes) > 0 else "Unknown")
            total_imputed += n_miss
        if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
            cleaned[col] = cleaned[col].astype(str).str.strip()

    # Keep text columns crisp (fill NaN with empty string)
    for col in [c for c, t in column_types.items() if t == "text"]:
        cleaned[col] = cleaned[col].fillna("").astype(str).str.strip()

    # Drop exact duplicates only if > 1 row survives
    duplicates_removed = 0
    if len(cleaned) > 1:
        dup_cnt = int(cleaned.duplicated().sum())
        if dup_cnt > 0 and dup_cnt < len(cleaned):
            cleaned = cleaned.drop_duplicates().reset_index(drop=True)
            duplicates_removed = dup_cnt

    # Keep currency_symbols metadata attached across copies/drops
    curr_meta = dict(df.attrs.get("currency_symbols", {})) if hasattr(df, "attrs") else {}
    if curr_meta:
        cleaned.attrs["currency_symbols"] = curr_meta

    # Candidate goals (strict eligibility filtering + domain-aware sorting)
    dom_info = detect_domain(cleaned)
    dom_target_kws = load_rules()["domains"].get(dom_info["id"], {}).get("target_priority", [])
    candidates: list[dict[str, Any]] = []
    advanced_candidates: list[dict[str, Any]] = []
    excluded_targets: dict[str, str] = {}

    for col in cleaned.columns:
        ctype = column_types[col]
        eligible, adv_eligible, score, reason, excl_reason = _evaluate_target_candidate(col, ctype, cleaned[col])
        if eligible and dom_target_kws:
            cl = col.lower()
            for rank_i, kw in enumerate(dom_target_kws):
                if kw.lower() in cl:
                    score = max(score, 118 - rank_i * 2)
                    break

        entry = {
            "column": col,
            "display_name": humanize_column_name(col),
            "column_type": ctype,
            "type_label": _friendly_type_label(ctype),
            "score": score,
            "problem_type": "classification" if ctype in ("binary", "categorical") else "regression",
            "reason": reason,
            "is_advanced": (not eligible) and adv_eligible,
        }
        if eligible:
            candidates.append(entry)
        elif adv_eligible:
            advanced_candidates.append(entry)
            if excl_reason:
                excluded_targets[col] = excl_reason
        elif excl_reason:
            excluded_targets[col] = excl_reason

    candidates.sort(key=lambda x: (-x["score"], x["display_name"].lower()))
    advanced_candidates.sort(key=lambda x: (-x["score"], x["display_name"].lower()))

    exploratory_mode = False
    if target_override is not None:
        if target_override not in cleaned.columns:
            raise ValueError(f"Column '{target_override}' was not found in the uploaded dataset.")
        elig_cols = {c["column"] for c in candidates}
        adv_cols = {c["column"] for c in advanced_candidates}
        if target_override not in elig_cols:
            if allow_advanced_target and target_override in adv_cols:
                pass
            else:
                msg = excluded_targets.get(
                    target_override,
                    f"'{humanize_column_name(target_override)}' isn't a valid prediction target.",
                )
                raise ValueError(msg)
        selected_target = target_override
        ctype = column_types[target_override]
        if ctype in ("binary", "categorical") and int(cleaned[target_override].nunique()) <= MAX_ADVANCED_CATEGORIES:
            problem_type = "classification"
        elif ctype == "numeric_kpi":
            problem_type = "regression"
        else:
            problem_type = "summary"
            exploratory_mode = True
    elif candidates:
        selected_target = candidates[0]["column"]
        problem_type = candidates[0]["problem_type"]
    else:
        exploratory_mode = True
        problem_type = "summary"
        cleaned["Record_Volume"] = 1
        column_types["Record_Volume"] = "numeric_kpi"
        numeric_cols.append("Record_Volume")
        selected_target = "Record_Volume"
        candidates.append(
            {
                "column": "Record_Volume",
                "display_name": "Record Count",
                "column_type": "numeric_kpi",
                "type_label": "Count",
                "score": 10,
                "problem_type": "summary",
                "reason": "Row count summary",
                "is_advanced": False,
            }
        )

    if len(cleaned) < 10:
        exploratory_mode = True
        problem_type = "summary"

    has_time_series = False
    if primary_date_col and problem_type in ("regression", "summary"):
        dt_series = pd.to_datetime(cleaned[primary_date_col], errors="coerce")
        if int(dt_series.nunique()) >= 7:
            has_time_series = True

    column_details: list[dict[str, Any]] = []
    for col in cleaned.columns:
        if col == "Record_Volume" and exploratory_mode:
            continue
        ctype = column_types[col]
        s = cleaned[col]
        detail: dict[str, Any] = {
            "name": col,
            "display_name": humanize_column_name(col),
            "detected_type": ctype,
            "type_label": _friendly_type_label(ctype),
            "is_context": col in context_cols,
            "missing_before": missing_before.get(col, 0),
            "outliers_capped": outliers_capped.get(col, 0),
            "unique_count": int(s.nunique()),
            "is_target": col == selected_target,
            "sample_values": [str(v) for v in s.dropna().head(3).tolist()],
        }
        if ctype == "numeric_kpi":
            detail["stats"] = {
                "mean": round(float(s.mean()), 2),
                "median": round(float(s.median()), 2),
                "min": round(float(s.min()), 2),
                "max": round(float(s.max()), 2),
            }
        column_details.append(detail)

    cleaning_summary = {
        "rows_raw": raw_shape[0],
        "rows_cleaned": int(cleaned.shape[0]),
        "empty_cols_dropped": len(empty_cols),
        "duplicates_removed": duplicates_removed,
        "missing_values_imputed": int(total_imputed),
        "total_outliers_capped": int(sum(outliers_capped.values())),
        "currency_cols_cleaned": len(converted_numeric_cols),
        "data_quality_score": round(
            max(
                55.0,
                100.0
                - (sum(missing_before.values()) / max(raw_shape[0] * raw_shape[1], 1)) * 110.0
                - (duplicates_removed / max(raw_shape[0], 1)) * 40.0,
            ),
            1,
        ),
    }

    return ProfileResult(
        cleaned_df=cleaned,
        raw_shape=raw_shape,
        cleaned_shape=(int(cleaned.shape[0]), int(cleaned.shape[1])),
        column_types=column_types,
        column_details=column_details,
        date_columns=date_cols,
        primary_date_col=primary_date_col,
        id_columns=id_cols,
        numeric_columns=numeric_cols,
        categorical_columns=categorical_cols,
        binary_columns=binary_cols,
        context_columns=context_cols,
        candidate_targets=candidates,
        advanced_candidate_targets=advanced_candidates,
        excluded_targets=excluded_targets,
        selected_target=selected_target,
        problem_type=problem_type,
        has_time_series=has_time_series,
        cleaning_summary=cleaning_summary,
        missing_before=missing_before,
        outliers_capped=outliers_capped,
        exploratory_mode=exploratory_mode,
        sheet_info=sheet_info,
    )
