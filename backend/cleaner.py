"""Dedicated Automated Data Cleaning & Restructuring Engine.

Runs immediately after any .csv or .xlsx upload and BEFORE target selection,
modeling, or dashboard rendering. Produces both a clean, typed DataFrame and
a plain-English cleaning summary report.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import numpy as np
import openpyxl
import pandas as pd


MAX_AUTO_ROWS = 25_000
MERGED_SCAN_MAX_BYTES = 3 * 1024 * 1024  # 3 MB safe threshold for non-read_only merge scan
MERGED_SCAN_MAX_ROWS = 5_000

PLACEHOLDER_VALUES = {
    "", "-", "--", "---", "n/a", "na", "n.a.", "null", "none", "nan",
    "nil", "?", "#n/a", "#value!", "#ref!", "#div/0!", "#name?", "tbd",
}
CURRENCY_STRIP_RE = re.compile(r"[\$₹€£¥,\s%]")
ACCOUNTING_NEG_RE = re.compile(r"^\((.+)\)$")
WS_COLLAPSE_RE = re.compile(r"[\s\u00a0]+")

SUMMARY_FOOTER_RE = re.compile(
    r"^\s*(grand\s*total|sub[\s\-]*total|subtotal|overall\s*total|total|totals|"
    r"overall\s+average|average|avg|summary|sum|net\s+total|page\s+\d+|"
    r"end\s+of\s+report|generated\s+(on|by|at)|prepared\s+by|source:|note:|notes:|\*+)",
    re.IGNORECASE,
)
SKIP_SHEET_RE = re.compile(
    r"^(readme|notes?|info|cover|contents|index|instructions?|metadata)$",
    re.IGNORECASE,
)
DATE_NAME_HINT_RE = re.compile(
    r"(date|time|timestamp|period|month|week|day|year|dt$|dob|created|updated|signed)",
    re.IGNORECASE,
)
ID_NAME_HINT_RE = re.compile(
    r"(^id$|_id$|\bid\b|^uuid|^guid|^cust.*id|^txn|^trans.*id|^order.*id|^invoice.*id|^review.*id|^sku$|^code$|_code$|^ref$|^key$|phone|mobile|tel$|zip|postal|pin_?code)",
    re.IGNORECASE,
)
URL_EMAIL_NAME_RE = re.compile(r"(url|link|website|href|email|e_?mail)", re.IGNORECASE)
FREE_TEXT_NAME_RE = re.compile(
    r"(comment|review|feedback|notes?|description|message|remarks?|complaint|excerpt|body|text)",
    re.IGNORECASE,
)


@dataclass
class CleaningResult:
    cleaned_df: pd.DataFrame
    raw_rows: int
    raw_cols: int
    headline_summary: str
    steps: list[str]
    stats: dict[str, Any] = field(default_factory=dict)
    sheet_info: dict[str, Any] | None = None
    imputed_columns: dict[str, str] = field(default_factory=dict)
    formatted_date_cols: list[str] = field(default_factory=list)
    formatted_numeric_cols: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline_summary": self.headline_summary,
            "steps": self.steps,
            "stats": self.stats,
            "sheet_info": self.sheet_info,
            "imputed_columns": self.imputed_columns,
            "formatted_date_cols": self.formatted_date_cols,
            "formatted_numeric_cols": self.formatted_numeric_cols,
        }


def _clean_text_val(val: Any) -> Any:
    """Trim whitespace, collapse internal linebreaks/spaces, and replace placeholders with NaN."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return np.nan
    if isinstance(val, (datetime, pd.Timestamp)):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, (int, float, np.number, bool)):
        return val
    s = WS_COLLAPSE_RE.sub(" ", str(val)).strip()
    if s.lower() in PLACEHOLDER_VALUES:
        return np.nan
    return s


def _standardize_col_name(val: Any, idx: int) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return f"Column {idx + 1}"
    s = WS_COLLAPSE_RE.sub(" ", str(val)).strip()
    if not s or s.lower().startswith("unnamed:") or s.lower() in PLACEHOLDER_VALUES:
        return f"Column {idx + 1}"
    return s


def _dedupe_col_names(cols: list[Any]) -> tuple[list[str], int]:
    """Standardize and deduplicate column headers, returning (names, unnamed_fixed_count)."""
    seen: dict[str, int] = {}
    out: list[str] = []
    fixed = 0
    for idx, raw in enumerate(cols):
        base = _standardize_col_name(raw, idx)
        if raw is None or (isinstance(raw, float) and np.isnan(raw)) or str(raw).strip().lower().startswith("unnamed:"):
            fixed += 1
        if base in seen:
            seen[base] += 1
            out.append(f"{base} {seen[base] + 1}")
        else:
            seen[base] = 0
            out.append(base)
    return out, fixed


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
    scores = {
        d: ((sum(ln.count(d) for ln in lines[:10]) / max(len(lines[:10]), 1)) - np.std([ln.count(d) for ln in lines[:10]]) * 0.5)
        if max(ln.count(d) for ln in lines[:10]) > 0
        else 0.0
        for d in candidates
    }
    best = max(scores.items(), key=lambda x: x[1])
    return best[0] if best[1] > 0 else ","


def _is_numeric_like_str(val: str) -> bool:
    t = val.strip()
    m = ACCOUNTING_NEG_RE.match(t)
    if m:
        t = "-" + m.group(1)
    t = CURRENCY_STRIP_RE.sub("", t)
    return bool(re.fullmatch(r"[-+]?\d+(\.\d+)?", t))


def _row_non_empty_values(row: list[Any]) -> list[str]:
    vals = []
    for v in row:
        cv = _clean_text_val(v)
        if isinstance(cv, float) and np.isnan(cv):
            continue
        if cv is not None and str(cv).strip() != "":
            vals.append(str(cv).strip())
    return vals


def _find_header_row(rows: list[list[Any]]) -> int:
    """Detect the true header row skipping banners, title rows, metadata, and blanks."""
    if not rows:
        return 0
    max_non_empty = max((len(_row_non_empty_values(r)) for r in rows[:20]), default=0)
    best_idx = 0
    best_score = -1.0
    for i in range(min(20, len(rows))):
        vals = _row_non_empty_values(rows[i])
        if len(vals) < 2:
            continue
        # Reject single-banner-like rows when wider table exists below
        if max_non_empty >= 4 and len(vals) < max(2, int(max_non_empty * 0.45)):
            continue
        uniq_ratio = len(set(v.lower() for v in vals)) / len(vals)
        text_ratio = sum(1 for v in vals if not _is_numeric_like_str(v)) / len(vals)
        # Penalize rows that look like report metadata ("Report Date: ...", "Generated on ...")
        meta_penalty = 3.0 if any(
            re.match(r"^(report|generated|prepared|exported|period:|date range:|company:|title:)", v, re.I)
            for v in vals[:2]
        ) and len(vals) <= 3 else 0.0
        # Slight bonus if the NEXT row has data (especially numeric or distinct values)
        next_bonus = 0.0
        if i + 1 < len(rows):
            nvals = _row_non_empty_values(rows[i + 1])
            if len(nvals) >= max(2, int(len(vals) * 0.6)):
                next_bonus = 2.0
                if any(_is_numeric_like_str(v) for v in nvals):
                    next_bonus += 1.5
        score = (len(vals) * 1.4) + (uniq_ratio * 2.5) + (text_ratio * 3.0) + next_bonus - meta_penalty
        if score > best_score:
            best_score = score
            best_idx = i
    return best_idx


def _maybe_combine_multirow_header(rows: list[list[Any]], hdr_idx: int) -> tuple[list[Any], int]:
    """Handle 2-row grouped headers where row `hdr_idx` has sparse parent labels
    (e.g., merged 'Sales' over Q1, Q2) and row `hdr_idx+1` has sub-column names."""
    if hdr_idx + 2 >= len(rows):
        return rows[hdr_idx], hdr_idx
    top = rows[hdr_idx]
    sub = rows[hdr_idx + 1]
    width = max(len(top), len(sub))
    top_pad = list(top) + [None] * (width - len(top))
    sub_pad = list(sub) + [None] * (width - len(sub))

    top_vals = _row_non_empty_values(top_pad)
    sub_vals = _row_non_empty_values(sub_pad)
    if not top_vals or not sub_vals:
        return rows[hdr_idx], hdr_idx

    top_fill_ratio = len(top_vals) / max(width, 1)
    sub_fill_ratio = len(sub_vals) / max(width, 1)
    sub_text_ratio = sum(1 for v in sub_vals if not _is_numeric_like_str(v)) / len(sub_vals)
    # Detect stacked header: top is sparser than sub, and sub row is overwhelmingly text labels
    if top_fill_ratio < 0.75 and sub_fill_ratio >= 0.75 and sub_text_ratio >= 0.85 and len(sub_vals) > len(top_vals):
        # Forward-fill top group labels
        ff_top = []
        last = ""
        for v in top_pad:
            cv = _clean_text_val(v)
            if isinstance(cv, float) and np.isnan(cv):
                ff_top.append(last)
            else:
                last = str(cv)
                ff_top.append(last)
        combined = []
        for t, s in zip(ff_top, sub_pad):
            cs = _clean_text_val(s)
            s_str = "" if (isinstance(cs, float) and np.isnan(cs)) else str(cs)
            if t and s_str and t.lower() != s_str.lower():
                combined.append(f"{t} - {s_str}")
            else:
                combined.append(s_str or t)
        return combined, hdr_idx + 1
    return rows[hdr_idx], hdr_idx


def _is_summary_or_footer_row(row: list[Any], row_pos: int, total_data_rows: int) -> bool:
    vals = _row_non_empty_values(row)
    if not vals:
        return False
    first_val = vals[0]
    # Note / footnote / metadata line anywhere near bottom or single-cell note
    if len(vals) == 1 and row_pos >= max(1, int(total_data_rows * 0.65)):
        return True
    if SUMMARY_FOOTER_RE.search(first_val):
        # Guard against matching a legitimate row value like "Total Care Clinic" when row has rich unique text
        if re.match(r"^\s*(grand\s*total|sub[\s\-]*total|subtotal|overall\s*total|total|totals|net\s+total|summary|average|avg|sum|note:|notes:|source:|generated\s+(on|by|at)|page\s+\d+|end\s+of\s+report|\*+)\s*(:|$|\s)", first_val, re.I):
            return True
    # Check 2nd cell too (common when column A is blank/index and column B says "Grand Total")
    if len(vals) >= 2 and re.match(r"^\s*(grand\s*total|sub[\s\-]*total|subtotal|overall\s*total|total|totals)\s*(:|$)", vals[1], re.I):
        return True
    return False


def _pick_primary_excel_sheet(wb: openpyxl.Workbook) -> str:
    names = list(wb.sheetnames)
    if not names:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")
    best_name = names[0]
    best_score = -1.0
    for sname in names:
        ws = wb[sname]
        est_r = ws.max_row or 0
        est_c = ws.max_column or 0
        if est_r <= 2 or est_c <= 2:
            probe = []
            for idx, r in enumerate(ws.iter_rows(values_only=True)):
                probe.append(r)
                if idx >= 20:
                    break
            est_r = max(est_r, len(probe))
            est_c = max([est_c] + [sum(1 for v in r if v is not None) for r in probe])
        score = float(min(est_r, 50_000) * min(est_c, 60)) if (est_r >= 2 and est_c >= 2) else 0.1
        if SKIP_SHEET_RE.search(sname.strip()):
            score *= 0.2
        if score > best_score:
            best_score = score
            best_name = sname
    return best_name


def _read_xlsx_rows(content: bytes, max_rows: int | None) -> tuple[list[list[Any]], dict[str, Any], int]:
    """Read Excel sheet safely (handles merged cells for moderate files, read_only=True streaming for large ones)."""
    row_cap = max_rows if (max_rows and max_rows > 0) else MAX_AUTO_ROWS
    merged_cells_filled = 0

    # Fast initial pass in read_only=True mode to inspect sheets & dimensions without hanging
    wb_ro = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        sheet_names = list(wb_ro.sheetnames)
        best_sheet = _pick_primary_excel_sheet(wb_ro)
        ws_ro = wb_ro[best_sheet]
        est_total = ws_ro.max_row or 0
    finally:
        wb_ro.close()

    # For small/medium workbooks, unmerge cells cleanly and forward-fill their values
    if len(content) <= MERGED_SCAN_MAX_BYTES and est_total <= MERGED_SCAN_MAX_ROWS:
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=False, data_only=True)
        try:
            ws = wb[best_sheet]
            merged_ranges = list(ws.merged_cells.ranges)
            if merged_ranges:
                # Build unmerged value grid without mutating slowly cell-by-cell
                grid = [list(r) for r in ws.iter_rows(values_only=True)]
                for rng in merged_ranges:
                    r1, r2 = rng.min_row - 1, rng.max_row - 1
                    c1, c2 = rng.min_col - 1, rng.max_col - 1
                    if r1 >= len(grid) or c1 >= len(grid[r1]):
                        continue
                    top_val = grid[r1][c1]
                    # Skip huge banner spans covering an entire title row horizontally (> 3 cols on top rows)
                    is_wide_banner = (c2 - c1) >= 2 and r1 <= 6 and r1 == r2
                    if is_wide_banner:
                        continue
                    for rr in range(r1, min(r2 + 1, len(grid))):
                        row_list = grid[rr]
                        if len(row_list) <= c2:
                            row_list.extend([None] * (c2 + 1 - len(row_list)))
                        for cc in range(c1, c2 + 1):
                            if rr == r1 and cc == c1:
                                continue
                            if row_list[cc] is None:
                                row_list[cc] = top_val
                                merged_cells_filled += 1
                raw_rows = grid
            else:
                raw_rows = [list(r) for r in ws.iter_rows(values_only=True)]
        finally:
            wb.close()
        sheet_info = {
            "sheet_selected": best_sheet,
            "total_sheets": len(sheet_names),
            "all_sheets": sheet_names,
            "sampled": False,
            "original_rows_est": len(raw_rows),
        }
        return raw_rows, sheet_info, merged_cells_filled

    # Large / heavily styled workbook: strict read_only=True streaming + sampling
    wb_ro = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        ws_ro = wb_ro[best_sheet]
        stride = max(1, (est_total // row_cap) + 1) if est_total > row_cap + 200 else 1
        raw_rows = []
        for idx, row in enumerate(ws_ro.iter_rows(values_only=True), start=1):
            if idx <= 25 or (idx % stride == 0):
                raw_rows.append(list(row))
                if len(raw_rows) >= row_cap + 25:
                    continue
    finally:
        wb_ro.close()

    sheet_info = {
        "sheet_selected": best_sheet,
        "total_sheets": len(sheet_names),
        "all_sheets": sheet_names,
        "sampled": stride > 1 or est_total > row_cap,
        "original_rows_est": est_total,
    }
    return raw_rows, sheet_info, 0


def _read_csv_rows(content: bytes) -> list[list[Any]]:
    decoded_text: str | None = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded_text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if decoded_text is None:
        raise ValueError("We couldn't read this file. Please re-save it as a standard CSV or Excel (.xlsx) workbook and try again.")
    if not decoded_text.strip():
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    delim = _detect_delimiter(decoded_text)
    reader = csv.reader(io.StringIO(decoded_text), delimiter=delim)
    return [list(r) for r in reader]


def _coerce_numeric_series(s: pd.Series) -> tuple[pd.Series | None, float]:
    if pd.api.types.is_bool_dtype(s):
        return None, 0.0
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce"), 1.0

    def _strip_num(v: Any) -> str:
        if v is None or (isinstance(v, float) and np.isnan(v)) or not isinstance(v, str):
            return ""
        t = v.strip()
        m = ACCOUNTING_NEG_RE.match(t)
        if m:
            t = "-" + m.group(1)
        return CURRENCY_STRIP_RE.sub("", t)

    is_na = s.isna()
    non_na_count = int((~is_na).sum())
    if non_na_count == 0:
        return None, 0.0
    cleaned = s.map(_strip_num)
    has_digit = cleaned.str.contains(r"\d", regex=True, na=False)
    cleaned = cleaned.where(has_digit & ~is_na, np.nan)
    parsed = pd.to_numeric(cleaned, errors="coerce")
    ratio = float(parsed.notna().sum()) / non_na_count
    return (parsed, ratio) if ratio >= 0.70 else (None, ratio)


def _is_date_series(s: pd.Series, col_name: str) -> bool:
    if pd.api.types.is_datetime64_any_dtype(s):
        return True
    if pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s):
        return False
    non_null = s.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) < 2:
        return False
    sample = non_null.sample(min(len(non_null), 200), random_state=42)
    has_sep = sample.str.contains(
        r"[-/.]|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec", case=False, regex=True
    ).mean()
    if has_sep < 0.55 and not DATE_NAME_HINT_RE.search(col_name):
        return False
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return float(parsed.notna().mean()) >= 0.70


def clean_uploaded_file(
    content: bytes,
    filename: str,
    max_rows: int | None = None,
) -> CleaningResult:
    """Full automated cleaning & restructuring pipeline for any uploaded .csv or .xlsx file."""
    if not content:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    lower = filename.lower()
    merged_cells_filled = 0
    sheet_info: dict[str, Any] | None = None

    if lower.endswith(".csv"):
        raw_rows = _read_csv_rows(content)
    elif lower.endswith(".xlsx"):
        try:
            raw_rows, sheet_info, merged_cells_filled = _read_xlsx_rows(content, max_rows=max_rows)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("We couldn't open this Excel workbook. Please make sure it isn't password-protected or corrupted.") from exc
    elif lower.endswith(".xls"):
        try:
            df_xls = pd.read_excel(io.BytesIO(content), header=None)
            raw_rows = df_xls.values.tolist()
        except Exception as exc:
            raise ValueError("We couldn't open this older Excel (.xls) file. Please re-save it as .xlsx or .csv and try again.") from exc
    else:
        raise ValueError("Please upload a standard spreadsheet or CSV file (.csv or .xlsx).")

    if not raw_rows:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    raw_row_count = len(raw_rows)
    max_width = max((len(r) for r in raw_rows), default=0)
    if max_width == 0:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    padded = [r + [None] * (max_width - len(r)) for r in raw_rows]

    # Step 1: Remove leading/interior completely empty rows BEFORE header detection? Track exact counts!
    leading_blank_rows = 0
    non_empty_rows: list[list[Any]] = []
    blank_rows_removed = 0
    seen_any = False
    for r in padded:
        cleaned_vals = [_clean_text_val(v) for v in r]
        has_data = any(not (isinstance(v, float) and np.isnan(v)) for v in cleaned_vals)
        if not has_data:
            blank_rows_removed += 1
            if not seen_any:
                leading_blank_rows += 1
        else:
            seen_any = True
            non_empty_rows.append(cleaned_vals)

    if len(non_empty_rows) < 2:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    # Count placeholder strings cleared across original raw data
    placeholders_cleared = 0
    for r in raw_rows:
        for v in r:
            if isinstance(v, str) and WS_COLLAPSE_RE.sub(" ", v).strip().lower() in PLACEHOLDER_VALUES and v.strip() != "":
                placeholders_cleared += 1

    # Step 2: Detect real header row (skipping banner/title/metadata rows!) & 2-row stacked headers
    hdr_idx = _find_header_row(non_empty_rows)
    header_raw, effective_hdr_idx = _maybe_combine_multirow_header(non_empty_rows, hdr_idx)
    banner_rows_removed = effective_hdr_idx  # includes title banners + stacked top row if merged

    data_rows_raw = non_empty_rows[effective_hdr_idx + 1 :]
    if not data_rows_raw:
        raise ValueError("This file has headers but no data rows beneath them. Please check the file and try again.")

    # Step 3: Remove summary / footer rows ("Total", "Grand Total", "Sub-total", trailing notes)
    summary_rows_removed = 0
    filtered_data_rows: list[list[Any]] = []
    total_candidates = len(data_rows_raw)
    for pos, r in enumerate(data_rows_raw):
        if _is_summary_or_footer_row(r, pos, total_candidates):
            summary_rows_removed += 1
        else:
            filtered_data_rows.append(r)

    if not filtered_data_rows:
        raise ValueError("After removing header banners and summary rows, no data rows remained in this file.")

    # Standardize & deduplicate column names
    std_cols, unnamed_cols_fixed = _dedupe_col_names(header_raw)
    df = pd.DataFrame(filtered_data_rows, columns=std_cols)

    # Step 4: Drop completely empty columns
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
    empty_cols_removed = len(empty_cols)

    if df.empty or len(df.columns) == 0:
        raise ValueError("This file appears to be empty. Please upload a file with at least one header row and some data.")

    # Step 5: Remove exact duplicate rows
    duplicates_removed = 0
    if len(df) > 1:
        dup_cnt = int(df.duplicated().sum())
        if 0 < dup_cnt < len(df):
            df = df.drop_duplicates().reset_index(drop=True)
            duplicates_removed = dup_cnt

    # Step 6: Optional / safeguard row sampling
    original_rows_before_sample = len(df)
    effective_cap = max_rows if (max_rows and max_rows > 0) else MAX_AUTO_ROWS
    sampled = False
    if len(df) > effective_cap:
        df = df.sample(n=effective_cap, random_state=42).reset_index(drop=True)
        sampled = True
    elif sheet_info and sheet_info.get("sampled"):
        sampled = True
        original_rows_before_sample = max(original_rows_before_sample, int(sheet_info.get("original_rows_est", len(df))))

    # Step 7: Infer & cast data types + fill missing values gracefully
    formatted_date_cols: list[str] = []
    formatted_numeric_cols: list[str] = []
    currency_symbols: dict[str, str] = {}
    imputed_columns: dict[str, str] = {}
    missing_filled_numeric = 0
    missing_filled_text = 0
    missing_filled_date = 0

    for col in df.columns:
        s = df[col]
        if ID_NAME_HINT_RE.search(col) or URL_EMAIL_NAME_RE.search(col) or FREE_TEXT_NAME_RE.search(col):
            # Clean text only, fill blanks cleanly
            n_miss = int(s.isna().sum())
            if n_miss > 0:
                df[col] = s.fillna("Unknown" if not FREE_TEXT_NAME_RE.search(col) else "").astype(str).str.strip()
                if not FREE_TEXT_NAME_RE.search(col):
                    missing_filled_text += n_miss
                    imputed_columns[col] = f"Filled {n_miss} blank cells with 'Unknown'"
            else:
                df[col] = s.astype(str).str.strip()
            continue

        if _is_date_series(s, col):
            parsed_dt = pd.to_datetime(s, errors="coerce", format="mixed")
            n_miss = int(parsed_dt.isna().sum())
            if n_miss > 0:
                parsed_dt = parsed_dt.ffill().bfill()
                missing_filled_date += n_miss
                imputed_columns[col] = f"Filled {n_miss} blank dates"
            df[col] = parsed_dt.dt.strftime("%Y-%m-%d")
            formatted_date_cols.append(col)
            continue

        parsed_num, ratio = _coerce_numeric_series(s)
        if parsed_num is not None and ratio >= 0.70:
            was_str = pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s)
            if was_str:
                non_na_str = s.dropna().astype(str).head(250)
                sym_counts = {
                    sym: int(non_na_str.str.contains(re.escape(sym), regex=True, na=False).sum())
                    for sym in ("₹", "$", "€", "£", "¥")
                }
                top_sym, top_cnt = max(sym_counts.items(), key=lambda x: x[1])
                if top_cnt >= max(1, int(len(non_na_str) * 0.15)):
                    currency_symbols[col] = top_sym
            n_miss = int(parsed_num.isna().sum())
            if n_miss > 0:
                med = float(parsed_num.median()) if parsed_num.notna().any() else 0.0
                parsed_num = parsed_num.fillna(med)
                missing_filled_numeric += n_miss
                imputed_columns[col] = f"Filled {n_miss} missing numbers with median ({med:,.2f})"
            non_na = parsed_num.dropna()
            if len(non_na) > 0 and (non_na % 1 == 0).all() and not was_str:
                df[col] = parsed_num.round().astype(int)
            else:
                df[col] = parsed_num.round(4)
            if was_str:
                formatted_numeric_cols.append(col)
            continue

        # Categorical / text column -> fill missing with "Unknown"
        n_miss = int(s.isna().sum())
        if n_miss > 0:
            df[col] = s.fillna("Unknown").astype(str).str.strip()
            missing_filled_text += n_miss
            imputed_columns[col] = f"Filled {n_miss} blank cells with 'Unknown'"
        else:
            df[col] = s.astype(str).str.strip()

    # Persist detected currency symbols for downstream formatting
    if currency_symbols:
        df.attrs["currency_symbols"] = currency_symbols

    # Step 8: Build plain-English summary & step bullets
    final_rows = int(len(df))
    final_cols = int(len(df.columns))
    total_missing_filled = missing_filled_numeric + missing_filled_text + missing_filled_date

    summary_parts: list[str] = []
    steps: list[str] = []
    if banner_rows_removed > 0:
        lbl = f"{banner_rows_removed} header banner row{'s' if banner_rows_removed != 1 else ''}"
        summary_parts.append(f"removed {lbl}")
        steps.append(f"Skipped {lbl} to find your real column headers.")
    if blank_rows_removed > 0:
        lbl = f"{blank_rows_removed} blank row{'s' if blank_rows_removed != 1 else ''}"
        summary_parts.append(f"{lbl}")
        steps.append(f"Removed {lbl} to keep your table tight and continuous.")
    if empty_cols_removed > 0:
        lbl = f"{empty_cols_removed} empty column{'s' if empty_cols_removed != 1 else ''}"
        steps.append(f"Dropped {lbl} that had no values.")
    if merged_cells_filled > 0:
        steps.append(f"Unmerged and filled {merged_cells_filled} grouped cell{'s' if merged_cells_filled != 1 else ''} so every row stays complete.")
    if summary_rows_removed > 0:
        lbl = f"{summary_rows_removed} summary/total row{'s' if summary_rows_removed != 1 else ''}"
        summary_parts.append(lbl)
        steps.append(f"Removed {lbl} so totals aren't double-counted.")
    if duplicates_removed > 0:
        lbl = f"{duplicates_removed} duplicate entr{'ies' if duplicates_removed != 1 else 'y'}"
        summary_parts.append(lbl)
        steps.append(f"Removed {lbl}.")
    if placeholders_cleared > 0:
        steps.append(f"Converted {placeholders_cleared} placeholder value{'s' if placeholders_cleared != 1 else ''} (like '-', 'N/A', or 'null') into proper blanks.")
    if formatted_date_cols:
        lbl = f"{len(formatted_date_cols)} date column{'s' if len(formatted_date_cols) != 1 else ''}"
        summary_parts.append(f"formatted {lbl}")
        steps.append(f"Standardized {lbl} ({', '.join(formatted_date_cols[:4])}) to YYYY-MM-DD.")
    if formatted_numeric_cols:
        lbl = f"{len(formatted_numeric_cols)} number column{'s' if len(formatted_numeric_cols) != 1 else ''}"
        steps.append(f"Cleaned currency, commas, and percent symbols in {lbl} ({', '.join(formatted_numeric_cols[:4])}).")
    if unnamed_cols_fixed > 0:
        steps.append(f"Gave clean names to {unnamed_cols_fixed} blank or unnamed column header{'s' if unnamed_cols_fixed != 1 else ''}.")
    if total_missing_filled > 0:
        steps.append(f"Filled {total_missing_filled} missing value{'s' if total_missing_filled != 1 else ''} cleanly so charts never break.")
    if sampled:
        steps.append(f"Sampled {final_rows:,} rows from {original_rows_before_sample:,} to keep analysis fast.")

    if summary_parts:
        joined = ", ".join(summary_parts[:-1]) + (f", and {summary_parts[-1]}" if len(summary_parts) > 1 else summary_parts[0])
        headline = f"{joined[0].upper() + joined[1:]} — ready with {final_rows:,} clean rows and {final_cols} columns."
    else:
        headline = f"Your file was already tidy — ready with {final_rows:,} clean rows and {final_cols} columns."

    if not steps:
        steps.append("No structural problems, duplicates, or placeholder blanks were found.")

    stats = {
        "raw_rows": raw_row_count,
        "raw_cols": max_width,
        "final_rows": final_rows,
        "final_cols": final_cols,
        "banner_rows_removed": banner_rows_removed,
        "blank_rows_removed": blank_rows_removed,
        "empty_cols_removed": empty_cols_removed,
        "summary_rows_removed": summary_rows_removed,
        "merged_cells_filled": merged_cells_filled,
        "duplicates_removed": duplicates_removed,
        "placeholders_cleared": placeholders_cleared,
        "unnamed_cols_fixed": unnamed_cols_fixed,
        "numeric_cols_formatted": len(formatted_numeric_cols),
        "date_cols_formatted": len(formatted_date_cols),
        "missing_filled_numeric": missing_filled_numeric,
        "missing_filled_text": missing_filled_text,
        "missing_filled_date": missing_filled_date,
        "total_missing_filled": total_missing_filled,
        "sampled": sampled,
        "original_rows_before_sample": original_rows_before_sample,
        "sheet_selected": sheet_info["sheet_selected"] if sheet_info else None,
        "total_sheets": sheet_info["total_sheets"] if sheet_info else 1,
    }

    if sheet_info:
        df.attrs["sheet_info"] = sheet_info

    return CleaningResult(
        cleaned_df=df,
        raw_rows=raw_row_count,
        raw_cols=max_width,
        headline_summary=headline,
        steps=steps,
        stats=stats,
        sheet_info=sheet_info,
        imputed_columns=imputed_columns,
        formatted_date_cols=formatted_date_cols,
        formatted_numeric_cols=formatted_numeric_cols,
    )
