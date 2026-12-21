"""Loader and universal rule engine backed by backend/insight_rules.json."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


RULES_PATH = Path(__file__).resolve().parent / "insight_rules.json"


@lru_cache(maxsize=1)
def load_rules() -> dict[str, Any]:
    with RULES_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def _norm_col(name: str) -> str:
    return re.sub(r"[_\s-]+", " ", str(name or "").strip().lower())


def _token_set(name: str) -> set[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name or ""))
    return {t.lower() for t in re.split(r"[^a-zA-Z0-9]+", spaced) if t}


def detect_domain(df: pd.DataFrame, target_col: str | None = None) -> dict[str, Any]:
    """Infer dataset domain generically from column names (never hardcoded to one file)."""
    rules = load_rules()
    domains: dict[str, Any] = rules["domains"]
    col_norms = [_norm_col(c) for c in df.columns]
    all_tokens: set[str] = set()
    for c in df.columns:
        all_tokens |= _token_set(c)
    target_norm = _norm_col(target_col or "")

    best_id = "general"
    best_score = 0
    for dom_id, cfg in domains.items():
        if dom_id == "general":
            continue
        score = 0
        for sig in cfg.get("column_signals", []):
            sig_l = sig.lower()
            if " " in sig_l or "_" in sig_l:
                sig_norm = _norm_col(sig_l)
                if any(sig_norm in cn for cn in col_norms):
                    score += 3
            else:
                if sig_l in all_tokens:
                    score += 2
                elif any(sig_l in cn for cn in col_norms):
                    score += 1
        # Boost if target column strongly matches this domain
        if target_norm:
            for tk in cfg.get("target_priority", []):
                if _norm_col(tk) in target_norm:
                    score += 3
                    break
        if score > best_score:
            best_score = score
            best_id = dom_id

    if best_score < 3:
        best_id = "general"

    cfg = domains[best_id]
    conf = "high" if best_score >= 8 else ("medium" if best_score >= 4 else "low")
    return {
        "id": best_id,
        "label": cfg["label"],
        "confidence": conf,
        "score": best_score,
        "outcome_style": cfg.get("outcome_style", "metric"),
    }


def is_leakage_pair(target_col: str, candidate_col: str) -> bool:
    """Return True if candidate_col directly leaks or is circular with target_col."""
    if not target_col or not candidate_col:
        return False
    if target_col == candidate_col:
        return True
    t_norm = _norm_col(target_col)
    c_norm = _norm_col(candidate_col)
    t_tokens = _token_set(target_col)
    c_tokens = _token_set(candidate_col)

    def _matches(norm_s: str, tok_s: set[str], group: list[str]) -> bool:
        for kw in group:
            kw_norm = _norm_col(kw)
            if " " in kw_norm:
                if kw_norm in norm_s:
                    return True
            else:
                if kw_norm in tok_s:
                    return True
        return False

    rules = load_rules()
    for pair in rules.get("leakage_pairs", []):
        ga = pair["group_a"]
        gb = pair["group_b"]
        if _matches(t_norm, t_tokens, ga) and _matches(c_norm, c_tokens, gb):
            return True
        if pair.get("bidirectional") and _matches(t_norm, t_tokens, gb) and _matches(c_norm, c_tokens, ga):
            return True
    return False


def detect_currency_symbol(df: pd.DataFrame, target_col: str) -> str | None:
    """Auto-detect whether target_col is currency and which symbol (₹, $, €, £, ¥) applies."""
    rules = load_rules()
    curr_cfg = rules["currency"]
    # 1. Check metadata captured during raw file cleaning (actual symbol in cells!)
    detected_map = df.attrs.get("currency_symbols", {}) if hasattr(df, "attrs") else {}
    if isinstance(detected_map, dict) and target_col in detected_map:
        sym = detected_map[target_col]
        if sym in curr_cfg["symbols"]:
            return sym

    # 2. Check column name itself for explicit symbol or currency code hints
    raw_name = str(target_col or "")
    low_name = raw_name.lower()
    tokens = _token_set(raw_name)
    for sym, hints in curr_cfg.get("symbol_name_hints", {}).items():
        for h in hints:
            if h in curr_cfg["symbols"] and h in raw_name:
                return sym
            if h.isalpha() and h in tokens:
                return sym

    # 3. Check if any column in the file carried a raw currency symbol (e.g., INR dataset)
    if isinstance(detected_map, dict) and detected_map:
        dataset_sym = next(iter(detected_map.values()))
    else:
        dataset_sym = curr_cfg.get("default_symbol", "$")

    # 4. Check generic currency column keywords
    kw_set = set(curr_cfg.get("column_keywords", []))
    if (tokens & kw_set) or any(k in low_name for k in kw_set if len(k) >= 5):
        return dataset_sym if dataset_sym in curr_cfg["symbols"] else "$"
    return None


def detect_target_unit(
    df: pd.DataFrame,
    target_col: str,
    problem_type: str,
    is_rating: bool = False,
) -> dict[str, Any]:
    """Classify the target's display unit so backend and frontend format identically."""
    rules = load_rules()
    if is_rating:
        return {"unit_type": "rating", "currency_symbol": None, "decimals": 2, "scale_max": 5}
    if str(problem_type).lower() == "classification":
        return {"unit_type": "probability", "currency_symbol": None, "decimals": 0}

    curr_sym = detect_currency_symbol(df, target_col)
    if curr_sym:
        # Decide 0 vs 2 decimals based on whether values carry meaningful cents/paise
        decimals = 2
        if target_col in df.columns:
            s = pd.to_numeric(df[target_col], errors="coerce").dropna()
            if not s.empty and float(np.mean(np.abs(s) >= 1000)) > 0.7:
                decimals = 0 if float((s % 1 == 0).mean()) > 0.9 else 2
        return {"unit_type": "currency", "currency_symbol": curr_sym, "decimals": decimals}

    pct_kws = set(rules.get("percentage_keywords", []))
    t_tokens = _token_set(target_col)
    t_low = str(target_col or "").lower()
    if "%" in t_low or (t_tokens & pct_kws):
        return {"unit_type": "percentage", "currency_symbol": None, "decimals": 1}

    return {"unit_type": "number", "currency_symbol": None, "decimals": 2}


def format_value_with_unit(val: float | None, unit_info: dict[str, Any], signed: bool = False) -> str:
    """Format a number consistently using unit_info (handles -₹312, -$419.05, +$50, 79%)."""
    if val is None or not np.isfinite(float(val)):
        return "—"
    v = float(val)
    utype = unit_info.get("unit_type", "number")
    sym = unit_info.get("currency_symbol") or ""
    if utype == "probability":
        return f"{int(round(max(0.0, min(1.0, v)) * 100))}%"
    if utype == "rating":
        return f"{v:.2f} / {unit_info.get('scale_max', 5)}"
    sign = "-" if v < 0 else ("+" if signed and v > 0 else "")
    av = abs(v)
    if utype == "percentage":
        return f"{sign}{av:.1f}%"
    if av >= 1_000_000:
        return f"{sign}{sym}{av / 1_000_000:,.2f}M"
    if av >= 10_000:
        return f"{sign}{sym}{av / 1_000:,.1f}K"
    if av >= 100:
        return f"{sign}{sym}{av:,.0f}"
    body = f"{av:,.2f}".rstrip("0").rstrip(".")
    return f"{sign}{sym}{body}"


def humanize_col_smart(name: str, domain_id: str | None = None) -> str:
    """Humanize any column name cleanly, expanding abbreviations and preserving units."""
    s = str(name or "").strip()
    if not s:
        return ""
    builtins = {
        "Record_Volume": "Record Count",
        "Predicted_Target": "Expected Result",
        "Prediction_Delta": "Difference from Expected",
        "Priority_Tier": "Status",
        "Row_Prescription": "What To Do Next",
        "Action_Category": "Focus Area",
    }
    if s in builtins:
        return builtins[s]

    rules = load_rules()
    abbr = rules["abbreviations"]
    acronyms = set(abbr.get("acronyms", []))
    gen_exp = abbr.get("general_word_expansions", {})
    teams = abbr.get("sports_teams", {})
    sports_stats = abbr.get("sports_stats", {})
    unit_map = abbr.get("unit_suffixes", {})

    s = re.sub(r"_(90d|30d|60d|12m|7d|flag|ind|bin|bool|num|val)$", "", s, flags=re.IGNORECASE)
    parts = [t for t in re.split(r"[_\-\s]+", s) if t]
    unit_suffix = ""
    if len(parts) >= 2 and parts[-1].lower() in unit_map:
        unit_suffix = f" {unit_map[parts[-1].lower()]}"
        parts = parts[:-1]

    body = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", " ".join(parts))
    tokens = [t for t in body.split(" ") if t]
    if not tokens:
        return s

    low_tokens = [t.lower() for t in tokens]
    is_sports_col = (domain_id == "sports") or any(t in sports_stats or t in ("score", "scored", "overs", "goals") for t in low_tokens)

    words: list[str] = []
    for t in tokens:
        tl = t.lower()
        if is_sports_col and tl in teams:
            words.append(teams[tl])
        elif is_sports_col and tl in sports_stats:
            words.append(sports_stats[tl])
        elif tl in gen_exp and not (tl == "hr" and domain_id != "hr"):
            # Only expand 'hr' when in HR or standalone; keep HR uppercase
            words.append(gen_exp[tl])
        elif tl in acronyms:
            words.append(t.upper())
        else:
            words.append(t.capitalize())
    out = f"{' '.join(words)}{unit_suffix}".strip()
    # Normalize inline temperature unit casing: (c)/(C) -> (°C), (f)/(F) -> (°F)
    out = re.sub(r"\(\s*[cC]\s*\)", "(°C)", out)
    out = re.sub(r"\(\s*[fF]\s*\)", "(°F)", out)
    out = re.sub(r"\(\s*[pP][cC][tT]\s*\)", "(%)", out)
    return out


def natural_col_phrase(col_name: str, domain_id: str | None = None, possessive: bool = True) -> str:
    """Turn raw column names into natural English phrases inside sentences."""
    raw = str(col_name or "").strip()
    if not raw:
        return ""
    rules = load_rules()
    abbr = rules["abbreviations"]
    teams = abbr.get("sports_teams", {})
    acronyms = set(abbr.get("acronyms", []))

    tokens = [t.lower() for t in re.split(r"[_\-\s]+", raw) if t]
    if len(tokens) == 2 and tokens[0] in teams:
        team = teams[tokens[0]]
        stat = tokens[1]
        if stat in ("runs", "run", "score", "scored"):
            return f"{team}'s score" if possessive else f"runs scored by {team}"
        if stat in ("wkts", "wkt", "wickets", "wicket"):
            return f"{team}'s wickets lost" if possessive else f"wickets lost by {team}"
        if stat in ("overs", "over"):
            return f"{team}'s overs"
        if stat in ("rr", "runrate"):
            return f"{team}'s run rate"
        if stat == "nrr":
            return f"{team}'s net run rate"
        if stat == "sr":
            return f"{team}'s strike rate"
        if stat in ("econ", "economy"):
            return f"{team}'s economy rate"
        if stat in ("goals", "goal"):
            return f"{team}'s goals"
        if stat in ("pts", "points"):
            return f"{team}'s points"
        return f"{team}'s {stat}"

    lbl = humanize_col_smart(raw, domain_id=domain_id)
    keep_caps = set(teams.values()) | {a.upper() for a in acronyms}
    out_words = []
    for w in lbl.split(" "):
        clean_w = w.strip("(),")
        if clean_w in keep_caps or w.startswith("("):
            out_words.append(w)
        else:
            out_words.append(w.lower())
    return " ".join(out_words)


def _is_sequential_int_col(series: pd.Series) -> bool:
    if not pd.api.types.is_numeric_dtype(series):
        return False
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 5 or not bool(((s % 1) == 0).all()):
        return False
    return (float(s.nunique()) / max(len(s), 1)) >= 0.90


def _is_binary_flag_col(series: pd.Series) -> bool:
    """Return True for raw binary 0/1 or boolean indicator columns — never use as Item labels."""
    if pd.api.types.is_bool_dtype(series):
        return True
    non_null = series.dropna()
    if non_null.empty:
        return True
    uniq = non_null.unique()
    if len(uniq) <= 2:
        uniq_strs = {str(x).strip().lower() for x in uniq}
        if uniq_strs <= {"0", "1", "0.0", "1.0", "true", "false", "yes", "no", "y", "n"}:
            return True
    return False


def pick_best_item_col(
    df: pd.DataFrame,
    target_col: str,
    date_cols: list[str] | None = None,
    domain_id: str | None = None,
) -> str | None:
    """Pick the most human-readable descriptive column for row labels (never raw 0/1 flags or row IDs)."""
    rules = load_rules()
    id_rules = rules["identifier_rules"]
    skip_res = [re.compile(p, re.IGNORECASE) for p in id_rules.get("skip_exact_or_regex", [])]
    allowed_ids = set(id_rules.get("allowed_descriptive_ids", []))
    pref_patterns = id_rules.get("preferred_item_patterns", [])

    internal = {
        target_col,
        "Predicted_Target",
        "Predicted_Confidence",
        "Prediction_Delta",
        "Priority_Tier",
        "Row_Prescription",
        "Action_Category",
    }
    date_set = set(date_cols or [])
    candidates: list[tuple[int, str]] = []

    for idx, col in enumerate(df.columns):
        if col in internal or col in date_set:
            continue
        low = str(col).strip().lower()
        norm = _norm_col(low)
        if any(rx.search(low) for rx in skip_res):
            continue
        if norm.endswith(" id") and norm not in allowed_ids:
            continue
        if _is_binary_flag_col(df[col]):
            continue
        if _is_sequential_int_col(df[col]):
            continue

        is_text = pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])
        score = 0
        for pat, pts in pref_patterns:
            if norm == pat:
                score = max(score, pts)
            elif pat in norm and not (pat == "match" and norm.endswith(" id")):
                score = max(score, pts - 5)

        if is_text:
            non_null = df[col].dropna().astype(str).str.strip()
            if non_null.empty:
                continue
            avg_len = float(non_null.str.len().mean())
            if score == 0:
                if 2 <= avg_len <= 60:
                    score = 35 - min(idx, 10)
                elif avg_len > 60:
                    score = 12
            elif avg_len > 90:
                score -= 20
            candidates.append((score, col))
        elif score >= 70:
            candidates.append((score - 15, col))

    if candidates:
        candidates.sort(key=lambda x: (-x[0], df.columns.get_loc(x[1])))
        return candidates[0][1]

    # Clean fallback: use primary date column instead of showing raw 0/1 or row index numbers
    for dc in (date_cols or []):
        if dc in df.columns and dc not in internal:
            return dc
    return None


def layman_check_sentence(
    text: str,
    known_raw_cols: list[str] | None = None,
    domain_id: str | None = None,
) -> str:
    """Final plain-English quality pass: strip jargon, rewrite raw snake_case, fix currency signs."""
    if not text:
        return ""
    s = str(text).strip()
    rules = load_rules()

    # 1. Replace any exact raw column names containing underscores or awkward internal names
    for col in sorted((known_raw_cols or []), key=len, reverse=True):
        if not col or len(col) < 3:
            continue
        if "_" in col and col in s:
            phrase = natural_col_phrase(col, domain_id=domain_id, possessive=False)
            s = re.sub(rf"\b{re.escape(col)}\b", phrase, s)

    # 2. Catch any remaining snake_case identifier inside prose (ignoring URLs/codes with digits only)
    def _replace_snake(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok.isupper() or re.match(r"^[A-Z]{2,}-\d+$", tok):
            return tok
        return natural_col_phrase(tok, domain_id=domain_id, possessive=False)

    s = re.sub(r"\b[a-zA-Z]{2,}_[a-zA-Z0-9_]+\b", _replace_snake, s)

    # 3. Apply banned-phrase rewrites from insight_rules.json
    for bp in rules.get("banned_phrases", []):
        s = re.sub(bp["pattern"], bp["replacement"], s, flags=re.IGNORECASE)

    # 4. Fix awkward currency signs & double spaces / punctuation
    s = re.sub(r"([₹$€£¥])-", r"-\1", s)
    s = re.sub(r"\bLoss of -([₹$€£¥])", r"Loss of \1", s)
    s = re.sub(r"\binto a -([₹$€£¥])", r"into a \1", s)
    s = re.sub(r"\s{2,}", " ", s)
    s = re.sub(r"\s+([.,;:!?])", r"\1", s)
    s = s.strip()
    if s and s[-1] not in ".!?…\"”":
        s += "."
    if s:
        s = s[0].upper() + s[1:]
    return s


TRUE_FLAG_NAME_RE = re.compile(
    r"(^(is|has|was|will|can|did|should)_|churn|stockout|default|fraud|readmit|approved|cancel|active|subscrib|convert|flag|indicator|present|umbrella|rain|fever|cough|chills|headache|diarrhea|fatigue|nausea|rash|symptom|breathing|smok|diabet|pain|ache|sore|vomit|sweat|dizzy|swell)",
    re.IGNORECASE,
)
GENDER_NAME_RE = re.compile(r"^(gender|sex|patient_?gender|emp_?gender|customer_?gender)$", re.IGNORECASE)


def resolve_binary_labels(col_name: str, unique_values: list[Any]) -> dict[str, Any]:
    """Resolve friendly display labels for any 2-value column without blindly renaming to Yes/No."""
    cleaned = [str(v).strip() for v in unique_values if v is not None and str(v).strip() != ""]
    dedup: list[str] = []
    for c in cleaned:
        if c not in dedup:
            dedup.append(c)
    low_set = {c.lower() for c in dedup}

    # Case 1: Literal Yes/No or True/False
    if low_set <= {"yes", "no", "y", "n", "true", "false"} and len(dedup) == 2:
        lmap = {
            c: ("Yes" if c.lower() in ("yes", "y", "true") else "No")
            for c in dedup
        }
        return {
            "is_true_yes_no": True,
            "class_label_map": lmap,
            "class_labels": ["No", "Yes"],
            "positive_label": "Yes",
            "negative_label": "No",
            "mapping_note": None,
        }

    # Case 2: Numeric 0/1 encoding
    if low_set <= {"0", "1", "0.0", "1.0"} and len(dedup) <= 2:
        neg_raw = next((c for c in dedup if c in ("0", "0.0")), "0")
        pos_raw = next((c for c in dedup if c in ("1", "1.0")), "1")
        if GENDER_NAME_RE.search(str(col_name or "").strip()):
            lmap = {neg_raw: "Female", pos_raw: "Male", "0": "Female", "1": "Male", "0.0": "Female", "1.0": "Male"}
            return {
                "is_true_yes_no": False,
                "class_label_map": lmap,
                "class_labels": ["Female", "Male"],
                "positive_label": "Male",
                "negative_label": "Female",
                "mapping_note": "0 = Female, 1 = Male",
            }
        if TRUE_FLAG_NAME_RE.search(str(col_name or "").strip()):
            lmap = {neg_raw: "No", pos_raw: "Yes", "0": "No", "1": "Yes", "0.0": "No", "1.0": "Yes"}
            return {
                "is_true_yes_no": True,
                "class_label_map": lmap,
                "class_labels": ["No", "Yes"],
                "positive_label": "Yes",
                "negative_label": "No",
                "mapping_note": "0 = No, 1 = Yes",
            }
        lmap = {neg_raw: "Group 0", pos_raw: "Group 1", "0": "Group 0", "1": "Group 1", "0.0": "Group 0", "1.0": "Group 1"}
        return {
            "is_true_yes_no": False,
            "class_label_map": lmap,
            "class_labels": ["Group 0", "Group 1"],
            "positive_label": "Group 1",
            "negative_label": "Group 0",
            "mapping_note": "0 = Group 0, 1 = Group 1",
        }

    # Case 3: Real named categories (e.g. Male vs Female, Online vs In-Store, Win vs Loss)
    lmap = {c: c for c in dedup}
    pos_l = dedup[-1] if dedup else "Group 1"
    neg_l = dedup[0] if len(dedup) >= 2 else "Other"
    return {
        "is_true_yes_no": False,
        "class_label_map": lmap,
        "class_labels": dedup,
        "positive_label": pos_l,
        "negative_label": neg_l,
        "mapping_note": None,
    }


def compute_target_distribution(
    df: pd.DataFrame,
    target_col: str,
    problem_type: str,
    class_label_map: dict[str, str] | None = None,
    max_slices: int = 6,
) -> list[dict[str, Any]]:
    """Compute clean donut-chart slices for ANY target type (binary, multi-class, or numeric)."""
    if target_col not in df.columns or df.empty:
        return []
    n_total = len(df)
    lmap = class_label_map or {}

    if str(problem_type).lower() == "classification":
        s = df[target_col].dropna().astype(str).str.strip()
        if lmap:
            s = s.map(lambda v: lmap.get(v, v))
        vc = s.value_counts()
        if vc.empty:
            return []
        slices: list[dict[str, Any]] = []
        if len(vc) > max_slices:
            top = vc.head(max_slices - 1)
            other_cnt = int(vc.iloc[max_slices - 1 :].sum())
            for lbl, cnt in top.items():
                slices.append({"name": str(lbl), "value": int(cnt), "pct": round(int(cnt) / max(n_total, 1) * 100.0, 1)})
            if other_cnt > 0:
                slices.append({"name": "Other", "value": other_cnt, "pct": round(other_cnt / max(n_total, 1) * 100.0, 1)})
        else:
            for lbl, cnt in vc.items():
                slices.append({"name": str(lbl), "value": int(cnt), "pct": round(int(cnt) / max(n_total, 1) * 100.0, 1)})
        return slices

    # Numeric / regression: use best low-cardinality category split if present, else quartiles
    num_s = pd.to_numeric(df[target_col], errors="coerce").dropna()
    if num_s.empty:
        return []
    try:
        bins = pd.qcut(num_s, q=4, duplicates="drop")
        vc = bins.value_counts().sort_index()
        names = ["Low", "Below Avg", "Above Avg", "Top"]
        slices = []
        for idx, (_, cnt) in enumerate(vc.items()):
            lbl = names[idx] if idx < len(names) else f"Tier {idx + 1}"
            slices.append({"name": lbl, "value": int(cnt), "pct": round(int(cnt) / max(len(num_s), 1) * 100.0, 1)})
        return slices
    except Exception:
        return []


def get_frontend_rules_payload() -> dict[str, Any]:
    rules = load_rules()
    return {
        "version": rules.get("version", "1.0.0"),
        "currency": rules.get("currency", {}),
        "formatting": rules.get("formatting", {}),
    }
