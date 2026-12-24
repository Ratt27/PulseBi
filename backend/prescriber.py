"""Universal, domain-agnostic Plain-English Insight Generator (Patterns A–D + 1-sentence Takeaway)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from backend.insight_rules import (
    compute_target_distribution,
    detect_domain,
    detect_target_unit,
    format_value_with_unit,
    humanize_col_smart,
    is_leakage_pair,
    layman_check_sentence,
    natural_col_phrase,
    pick_best_item_col,
    resolve_binary_labels,
)
from backend.ml_engine import MLResult
from backend.profiler import (
    PRESERVE_ACRONYMS,
    SPORTS_TEAM_ABBR,
    ProfileResult,
)


def _is_leakage_col(target: str, col: str) -> bool:
    return is_leakage_pair(target, col)


def _row_driver_cue(
    row: pd.Series,
    driver_stats: list[dict[str, Any]],
    domain_id: str | None = None,
) -> str | None:
    """Find the most unusual numeric driver value on this specific row vs dataset typical level."""
    best_z = 0.0
    best_txt: str | None = None
    for ds in driver_stats:
        col = ds["col"]
        v = pd.to_numeric(row.get(col), errors="coerce")
        if not np.isfinite(v):
            continue
        std = ds["std"]
        med = ds["median"]
        if std <= 1e-6:
            continue
        z = abs(float(v) - med) / std
        if z >= 0.85 and z > best_z:
            best_z = z
            phrase = natural_col_phrase(col, domain_id=domain_id, possessive=False)
            high_low = "high" if float(v) > med else "low"
            val_fmt = _fmt_num(float(v), False)
            med_fmt = _fmt_num(med, False)
            best_txt = f"{high_low} {phrase} ({val_fmt} vs typical {med_fmt})"
    return best_txt


NON_ACTIONABLE_DRIVER_RE = re.compile(
    r"(years?_?ago|time_?ago|months?_?ago|days?_?ago|weeks?_?ago|posted_?ago|^age_?of|review_?id|feedback_?id|comment_?id|^row_?id$|^index$|^id$|_id$|^date$|^timestamp$|^time$|calendar_)",
    re.IGNORECASE,
)
SKIP_DISPLAY_ITEM_RE = re.compile(
    r"(^row[_\s-]*id$|^index$|^unnamed|^sr[_\s.-]*no$|^s[_\s.-]*no$|^sl[_\s.-]*no$|^serial|^id$)",
    re.IGNORECASE,
)
PREFERRED_DISPLAY_ITEM_PATTERNS = [
    ("product name", 100),
    ("item name", 98),
    ("service name", 96),
    ("match", 95),
    ("fixture", 94),
    ("customer name", 94),
    ("account name", 92),
    ("client name", 90),
    ("company name", 88),
    ("store name", 86),
    ("venue", 86),
    ("stadium", 85),
    ("ground", 85),
    ("sub-category", 84),
    ("sub category", 84),
    ("subcategory", 84),
    ("tournament", 82),
    ("order id", 80),
    ("transaction id", 78),
    ("invoice id", 76),
    ("sku", 74),
    ("title", 72),
    ("name", 70),
    ("city", 64),
    ("category", 60),
    ("department", 58),
    ("segment", 54),
    ("region", 50),
]
FREE_TEXT_NAME_RE = re.compile(
    r"(comment|review|feedback|notes?|description|message|remarks?|complaint|excerpt|body|text)",
    re.IGNORECASE,
)
SENTIMENT_NAME_RE = re.compile(r"(sentiment|polarity|mood|tone)", re.IGNORECASE)
SOURCE_NAME_RE = re.compile(r"(source|platform|site|channel|origin|app|portal)", re.IGNORECASE)

# Pattern D: Controllable vs. Uncontrollable distinction
CONTROLLABLE_WORDS = (
    "service", "price", "pricing", "discount", "delivery", "packing", "packaging",
    "staff", "quality", "spend", "ad_spend", "marketing", "promo", "promotion",
    "stock", "stockout", "support", "ticket", "hygiene", "portion", "weight",
    "quantity", "speed", "wait", "contract", "plan", "onboarding", "adoption",
    "login", "usage", "return", "payment", "training", "response", "fee", "rate",
    "cost", "expense", "cleanliness", "shipping", "communication", "units",
)
UNCONTROLLABLE_WORDS = (
    "weather", "humidity", "cloud", "pressure", "temperature", "temp", "wind",
    "rain", "precip", "snow", "uv", "solar", "fog", "storm", "dew", "visibility",
    "age", "birth", "dob", "years_ago", "time_ago", "location", "city", "country",
    "region", "state", "season", "date", "year", "month", "day", "week", "hour",
    "holiday", "sunrise", "sunset", "altitude", "elevation", "latitude", "longitude",
)
CURRENCY_WORDS = ("revenue", "sales", "profit", "cost", "charge", "spend", "price", "mrr", "arr", "amount", "gmv", "income", "salary")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "was", "were", "are", "but", "not",
    "very", "too", "from", "have", "has", "had", "they", "them", "their", "our",
    "your", "you", "been", "being", "about", "after", "before", "just", "even",
    "also", "more", "most", "much", "many", "some", "only", "into", "over", "under",
    "got", "get", "went", "will", "would", "could", "should", "really", "always",
    "here", "there", "when", "what", "which", "while", "than", "then", "all", "one",
    "two", "can", "did", "does", "good", "great", "best", "nice", "well", "item",
    "items", "shop", "place", "time", "visit", "ordered", "order",
}

COMPLAINT_THEMES: list[dict[str, Any]] = [
    {
        "theme": "Staff / Service",
        "keywords": ["rude", "arrogant", "behavior", "behaviour", "service", "unfriendly", "busy", "attitude", "ignored", "staff", "cashier"],
        "action": "Improve staff politeness and customer service.",
    },
    {
        "theme": "Hygiene / Quality",
        "keywords": ["unhygienic", "hygiene", "dirty", "stale", "spoiled", "packing", "packaging", "hair", "fly", "smell", "unclean", "expired", "bad taste", "poor quality", "mold", "not fresh"],
        "action": "Tighten hygiene and packaging quality checks.",
    },
    {
        "theme": "Portion / Quantity",
        "keywords": ["portion", "weight", "less", "gm", "gms", "gram", "grams", "small", "short", "quantity", "underweight", "missing"],
        "action": "Verify portion weights and order accuracy before dispatch.",
    },
    {
        "theme": "Pricing / Value",
        "keywords": ["price", "pricing", "expensive", "costly", "overpriced", "increase", "increased", "too high", "not worth"],
        "action": "Review pricing and highlight the value you offer.",
    },
    {
        "theme": "Wait / Speed",
        "keywords": ["late", "delay", "delayed", "wait", "waiting", "slow", "queue", "rush"],
        "action": "Speed up service and handoff during busy hours.",
    },
]


def humanize_col(name: str, domain_id: str | None = None) -> str:
    return humanize_col_smart(name, domain_id=domain_id)


def natural_phrase_for_col(col_name: str, possessive: bool = True, domain_id: str | None = None) -> str:
    """Turn raw column names into natural English phrases using insight_rules.json."""
    return natural_col_phrase(col_name, domain_id=domain_id, possessive=possessive)


def _is_match_dataset(df: pd.DataFrame, target_col: str, positive_class: str | None) -> bool:
    """Detect sports / team match outcome datasets generically from column names."""
    target_is_match = bool(re.search(r"(winner|match_?result|won|victory|champion)", target_col, re.IGNORECASE))
    cols_low = [str(c).lower() for c in df.columns]
    has_venue = any(re.search(r"(venue|stadium|ground|pitch)", c) for c in cols_low)
    has_tourney = any(re.search(r"(tournament|series|cup|league|competition|format|innings|toss)", c) for c in cols_low)
    has_score = any(re.search(r"(_runs|_wkts|_wickets|_score|_overs|_goals|run_?rate|margin)", c) for c in cols_low)
    if target_is_match and (has_venue or has_tourney or has_score):
        return True
    if has_score and (has_venue or has_tourney):
        return True
    if positive_class and str(positive_class).strip().lower() in set(v.lower() for v in SPORTS_TEAM_ABBR.values()):
        return True
    return False


def _detect_other_class(df: pd.DataFrame, target_col: str, pos_label: str) -> str | None:
    if target_col not in df.columns:
        return None
    vals = [str(v).strip() for v in df[target_col].dropna().unique() if str(v).strip().lower() not in ("nan", "none", "unknown")]
    others = [v for v in vals if _friendly_outcome(v).lower() != pos_label.lower()]
    if len(others) == 1:
        return _friendly_outcome(others[0])
    if pos_label.lower() == "yes":
        return "No"
    if pos_label.lower() == "no":
        return "Yes"
    return None


def _extract_score_note(row: pd.Series, df: pd.DataFrame, pos_label: str) -> str:
    """Build a short natural score snippet if team run/score columns exist on this row."""
    score_cols = []
    for c in df.columns:
        tokens = [t.lower() for t in re.split(r"[_\-\s]+", str(c)) if t]
        if len(tokens) == 2 and tokens[0] in SPORTS_TEAM_ABBR and tokens[1] in ("runs", "score", "goals"):
            team = SPORTS_TEAM_ABBR[tokens[0]]
            val = pd.to_numeric(row.get(c), errors="coerce")
            if np.isfinite(val):
                score_cols.append((team, int(round(float(val))), tokens[1]))
    if len(score_cols) >= 2:
        # Put positive_class team first if present
        score_cols.sort(key=lambda x: (0 if x[0].lower() == pos_label.lower() else 1))
        t1, v1, _ = score_cols[0]
        t2, v2, _ = score_cols[1]
        return f" ({t1} {v1} vs {t2} {v2})"
    if len(score_cols) == 1:
        t1, v1, unit = score_cols[0]
        u_word = "goals" if unit == "goals" else "runs"
        return f" ({t1} scored {v1} {u_word})"
    return ""


def _is_binary_zero_one_series(s: pd.Series) -> bool:
    vals = {str(x).strip().lower() for x in s.dropna().unique()}
    return len(vals) > 0 and vals <= {"0", "1", "0.0", "1.0"}


_BARE_DEMOGRAPHIC_CLUES = {"gender", "sex", "no gender", "no sex"}


def _fix_unit_casing(text: str) -> str:
    """Restore proper unit & acronym capitalization after formatting (never leave '(°c)' or 'Hiv Aids')."""
    out = re.sub(r"\(\s*°?\s*[cC]\s*\)", "(°C)", text)
    out = re.sub(r"\(\s*°?\s*[fF]\s*\)", "(°F)", out)
    out = re.sub(r"\(\s*[kK][mM]\s*/\s*[hH]\s*\)", "(km/h)", out)
    out = re.sub(r"\(\s*[hH][pP][aA]\s*\)", "(hPa)", out)
    out = re.sub(r"\(\s*[kK][pP][aA]\s*\)", "(kPa)", out)
    out = re.sub(r"\(\s*[pP][cC][tT]\s*\)", "(%)", out)
    out = re.sub(r"\bhiv[\s/]+aids\b", "HIV / AIDS", out, flags=re.IGNORECASE)
    out = re.sub(r"\bhiv\b", "HIV", out, flags=re.IGNORECASE)
    out = re.sub(r"\baids\b", "AIDS", out, flags=re.IGNORECASE)
    return out


def _is_binary_driver_col(df: pd.DataFrame, col: str) -> bool:
    """True when a feature column represents a 2-value yes/no or 0/1 presence flag."""
    if col not in df.columns:
        return False
    s = df[col].dropna()
    if s.empty:
        return False
    vals = {str(x).strip().lower() for x in s.unique()}
    if len(vals) <= 2 and vals <= {"0", "1", "0.0", "1.0", "yes", "no", "true", "false", "y", "n"}:
        return True
    return False


def _humanize_clue(raw_clue: str) -> str | None:
    """Polish a single clue for natural English inside sentences (proper unit casing, no bare 'gender')."""
    if not raw_clue:
        return None
    s = re.sub(r"\s+", " ", str(raw_clue)).strip()
    if not s or s.lower() in _BARE_DEMOGRAPHIC_CLUES:
        return None
    # Preserve real named demographic values like "Male" / "Female" as-is
    if s.lower() in ("male", "female", "non-binary", "other"):
        return s.title()

    low = s.lower()
    # Natural weather/physical adjectives
    low = re.sub(r"\bhigh wind speed\b", "strong wind", low)
    low = re.sub(r"\blow wind speed\b", "calm wind", low)
    low = re.sub(r"\blow temperature\b", "cool temperature", low)
    low = re.sub(r"\bhigh temp\b", "high temperature", low)
    low = re.sub(r"\blow temp\b", "cool temperature", low)
    low = re.sub(r"\blow humidity\b", "dry air", low)
    low = re.sub(r"\bhigh humidity\b", "humid air", low)
    low = _fix_unit_casing(low)
    return low.strip()


def _format_clue_list(clues: list[str]) -> str:
    """Join 1–3 cleaned clues naturally without mangling unit casing."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for c in clues:
        hc = _humanize_clue(c)
        if hc and hc.lower() not in seen:
            seen.add(hc.lower())
            cleaned.append(hc)
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        return cleaned[0]
    if len(cleaned) == 2:
        return f"{cleaned[0]} and {cleaned[1]}"
    return ", ".join(cleaned[:-1]) + f", and {cleaned[-1]}"


def _extract_active_row_clues(
    row: pd.Series,
    df: pd.DataFrame,
    top_drivers: list[dict[str, Any]],
    target_col: str,
    domain_id: str | None = None,
    max_clues: int = 3,
    include_absent_top: bool = False,
) -> list[str]:
    """Extract top 2–3 human-readable active clues on this row (binary flags as words, real demographic values)."""
    clues: list[str] = []
    absent_clues: list[str] = []
    for d in top_drivers[:8]:
        col = d["feature"]
        if col == target_col or col not in df.columns:
            continue
        val = row.get(col)
        if val is None or pd.isna(val):
            continue
        col_low = str(col).strip().lower()
        is_gender_col = bool(re.match(r"^(gender|sex)$", col_low))
        phrase = natural_phrase_for_col(col, possessive=False, domain_id=domain_id)
        label = _fix_unit_casing(humanize_col(col, domain_id=domain_id))
        s = df[col]
        if is_gender_col:
            raw_s = str(val).strip()
            if _is_binary_zero_one_series(s):
                num_v = pd.to_numeric(val, errors="coerce")
                if np.isfinite(num_v):
                    b_info = resolve_binary_labels(col, ["0", "1"])
                    g_lbl = b_info["positive_label"] if float(num_v) >= 0.5 else b_info["negative_label"]
                    if g_lbl and g_lbl.lower() not in _BARE_DEMOGRAPHIC_CLUES:
                        clues.append(g_lbl)
            elif raw_s and raw_s.lower() not in ("unknown", "nan", "none", "0", "1"):
                clues.append(raw_s.title() if raw_s.lower() in ("male", "female") else raw_s)
        elif _is_binary_zero_one_series(s):
            num_v = pd.to_numeric(val, errors="coerce")
            if np.isfinite(num_v):
                if float(num_v) >= 0.5:
                    if label.lower() not in _BARE_DEMOGRAPHIC_CLUES:
                        clues.append(label)
                else:
                    if phrase.lower() not in _BARE_DEMOGRAPHIC_CLUES:
                        absent_clues.append(f"no {phrase}")
        elif pd.api.types.is_numeric_dtype(s):
            num_v = pd.to_numeric(val, errors="coerce")
            col_num = pd.to_numeric(s, errors="coerce").dropna()
            if np.isfinite(num_v) and len(col_num) >= 5 and float(col_num.std()) > 0:
                med = float(col_num.median())
                std = float(col_num.std())
                if float(num_v) >= med + 0.6 * std:
                    hc = _humanize_clue(f"high {label}")
                    if hc:
                        clues.append(hc)
                elif float(num_v) <= med - 0.6 * std:
                    hc = _humanize_clue(f"low {label}")
                    if hc:
                        clues.append(hc)
        else:
            txt = str(val).strip()
            if txt.lower() in ("yes", "true", "y"):
                if label.lower() not in _BARE_DEMOGRAPHIC_CLUES:
                    clues.append(label)
            elif txt.lower() in ("no", "false", "n"):
                if phrase.lower() not in _BARE_DEMOGRAPHIC_CLUES:
                    absent_clues.append(f"no {phrase}")
        if len(clues) >= max_clues:
            break
    if include_absent_top and len(clues) < max_clues and absent_clues:
        clues.extend(absent_clues[: max_clues - len(clues)])
    return [c for c in (_humanize_clue(x) for x in clues) if c][:max_clues]


def _build_specific_classification_action(
    row: pd.Series,
    df: pd.DataFrame,
    cols_map: dict[str, str | None],
    target_col: str,
    target_label: str,
    pos_label: str,
    other_label: str | None,
    p: float,
    is_match: bool,
    num_drivers: list[dict[str, Any]],
    idx: int,
    top_drivers: list[dict[str, Any]] | None = None,
    domain_id: str | None = None,
    class_label_map: dict[str, str] | None = None,
) -> tuple[str, str, str]:
    """Return (priority, category, plain_english_sentence) using actual row values."""
    pct = int(round(p * 100.0))
    raw_val_str = str(row.get(target_col, "")).strip()
    if class_label_map and raw_val_str in class_label_map:
        actual_raw = class_label_map[raw_val_str]
    else:
        actual_raw = _friendly_outcome(raw_val_str)
    actual_is_pos = actual_raw.lower() == pos_label.lower()
    opp_name = other_label or (f"another team" if is_match else f"not {pos_label}")

    def _clean(col: str | None) -> str:
        if not col:
            return ""
        v = row.get(col)
        if v is None or pd.isna(v):
            return ""
        s = str(v).strip()
        return "" if s.lower() in ("nan", "none", "unknown", "") else s

    venue_val = _clean(cols_map.get("venue"))
    event_val = _clean(cols_map.get("event"))
    seg_val = _clean(cols_map.get("segment"))
    if venue_val and event_val:
        prefix = f"{venue_val} ({event_val}): "
    elif venue_val:
        prefix = f"{venue_val}: "
    elif event_val:
        prefix = f"{event_val}: "
    elif seg_val:
        prefix = f"{seg_val}: "
    else:
        prefix = ""

    if is_match:
        score_note = _extract_score_note(row, df, pos_label)
        clue_bits = []
        if score_note:
            clue_bits.append("scoring trend")
        if venue_val:
            clue_bits.append("venue")
        if event_val and len(clue_bits) < 2:
            clue_bits.append("tournament form")
        basis_txt = f" based on {' and '.join(clue_bits)}" if clue_bits else ""

        # Big upset: won against low odds
        if actual_is_pos and p < 0.30:
            templates = [
                f"{prefix}Big upset — only gave {pos_label} a {pct}% chance, yet they won{score_note}.",
                f"{prefix}Defied the odds — {pos_label} won despite just a {pct}% win chance{score_note}.",
                f"{prefix}Major surprise — {pos_label} turned a {pct}% shot into a win{score_note}.",
            ]
            return ("High", "Big Upset", templates[idx % len(templates)])

        # Big upset: lost despite being heavy favorite
        if (not actual_is_pos) and p > 0.70:
            templates = [
                f"{prefix}Big upset — {pos_label} were favored at {pct}%, yet {actual_raw} won{score_note}.",
                f"{prefix}Surprising result — {pos_label} had a {pct}% win chance, but {actual_raw} edged it{score_note}.",
                f"{prefix}Against expectations — {pos_label} slipped despite {pct}% odds{score_note}.",
            ]
            return ("High", "Big Upset", templates[idx % len(templates)])

        # Close / toss-up match
        if 0.30 <= p <= 0.70:
            if actual_is_pos:
                templates = [
                    f"{prefix}Gave {pos_label} a {pct}% win chance{basis_txt} — and they came out ahead{score_note}.",
                    f"{prefix}Tight contest — leaned {pct}% toward {pos_label}, who got over the line{score_note}.",
                    f"{prefix}Close call ({pct}% chance for {pos_label}) — small swings tilted it to {pos_label}{score_note}.",
                ]
                return ("Medium", "Close Call", templates[idx % len(templates)])
            templates = [
                f"{prefix}Tight matchup — gave {pos_label} a {pct}% chance{basis_txt}, but {actual_raw} took it{score_note}.",
                f"{prefix}Close contest ({pct}% for {pos_label}) — {actual_raw} edged the key moments{score_note}.",
                f"{prefix}Toss-up on paper ({pct}% for {pos_label}) — {actual_raw} finished stronger{score_note}.",
            ]
            return ("Medium", "Close Call", templates[idx % len(templates)])

        # Clear favorite won as expected
        if actual_is_pos:
            templates = [
                f"{prefix}Strong favorite — gave {pos_label} a {pct}% win chance{basis_txt} and they delivered{score_note}.",
                f"{prefix}Expected win — {pos_label} held {pct}% odds and won comfortably{score_note}.",
            ]
            return ("Low", "Expected Win", templates[idx % len(templates)])

        # Clear underdog lost as expected
        templates = [
            f"{prefix}Toughest spot — only a {pct}% win chance for {pos_label}, and {actual_raw} won{score_note}.",
            f"{prefix}Expected loss — {opp_name} controlled the odds ({100 - pct}% against {pos_label}){score_note}.",
        ]
        return ("Low", "Expected Loss", templates[idx % len(templates)])

    # --- Generic Yes/No or Non-Sports Binary Classification (natural plain English, zero robotic templates) ---
    clues = _extract_active_row_clues(
        row=row,
        df=df,
        top_drivers=top_drivers or num_drivers,
        target_col=target_col,
        domain_id=domain_id,
        max_clues=3,
        include_absent_top=True,
    )
    clues_str = _format_clue_list(clues)
    t_name = _fix_unit_casing(target_label)

    def _with_clues(main: str, lead_words: tuple[str, ...]) -> str:
        if not clues_str:
            return main
        lead = lead_words[idx % len(lead_words)]
        return f"{main} {lead} {clues_str}."

    # Very unexpected (Urgent)
    if actual_is_pos and p < 0.30:
        headlines = [
            f"Surprise result — only a {pct}% chance of {t_name} was expected, but it ended up {actual_raw}.",
            f"Big surprise — our estimate gave {t_name} just {pct}%, yet it turned out {actual_raw}.",
            f"Unexpected {actual_raw} — {t_name} seemed unlikely at {pct}%, yet it happened.",
        ]
        txt = _with_clues(headlines[idx % len(headlines)], ("Look closely at:", "Worth checking:", "Signs to review:"))
        return ("High", "Big Surprise", f"{prefix}{txt}")

    if (not actual_is_pos) and p > 0.70:
        headlines = [
            f"Surprise result — a {pct}% chance of {t_name} was expected, yet it ended up {actual_raw}.",
            f"Big surprise — our estimate pointed strongly to {pos_label} ({pct}%), but it turned out {actual_raw}.",
            f"Unexpected {actual_raw} — {pos_label} looked likely at {pct}%, yet did not happen.",
        ]
        txt = _with_clues(headlines[idx % len(headlines)], ("Look closely at:", "Worth checking:", "Signs to review:"))
        return ("High", "Big Surprise", f"{prefix}{txt}")

    # Uncertain / low-to-mid estimate (Watch)
    if 0.30 <= p <= 0.70:
        if actual_is_pos:
            headlines = [
                f"Our estimate was only {pct}% for {t_name}, yet it still happened ({actual_raw}).",
                f"Only a {pct}% estimate for {t_name}, yet the result was {actual_raw}.",
                f"We gave {t_name} just a {pct}% chance, though it ended up {actual_raw}.",
            ]
            txt = _with_clues(headlines[idx % len(headlines)], ("Notable signs:", "Key signs:", "Signs behind it:"))
            return ("Medium", "Mild Surprise", f"{prefix}{txt}")
        headlines = [
            f"Our estimate gave {t_name} a {pct}% chance, yet it ended up {actual_raw}.",
            f"A {pct}% chance was estimated for {t_name}, though the result stayed {actual_raw}.",
            f"It leaned {pct}% toward {pos_label}, but {t_name} finished {actual_raw}.",
        ]
        txt = _with_clues(headlines[idx % len(headlines)], ("Notable signs:", "Key signs:", "Signs behind it:"))
        return ("Medium", "Mild Surprise", f"{prefix}{txt}")

    # High estimate and it happened as expected (On Track)
    if actual_is_pos:
        headlines = [
            f"As expected ({pct}% chance), {t_name} was {actual_raw}.",
            f"Right in line with our {pct}% estimate — {t_name} turned out {actual_raw}.",
            f"No surprise here ({pct}% estimate): {t_name} was {actual_raw}.",
        ]
        txt = _with_clues(headlines[idx % len(headlines)], ("Key signs:", "Notable signs:", "Main signs:"))
        return ("Low", "Confirmed", f"{prefix}{txt}")

    # Low estimate and it stayed negative as expected (On Track)
    conf_no = 100 - pct
    headlines = [
        f"As expected ({conf_no}% confident), {t_name} stayed {actual_raw}.",
        f"Right in line with our estimate ({pct}% chance of {pos_label}) — {t_name} stayed {actual_raw}.",
        f"No surprise here: {t_name} stayed {actual_raw} as estimated.",
    ]
    txt = _with_clues(headlines[idx % len(headlines)], ("Key signs:", "Notable signs:", "Main signs:"))
    return ("Low", "On Track", f"{prefix}{txt}")


def _is_sequential_index_col(series: pd.Series) -> bool:
    """Return True if a numeric column looks like raw row numbers (1..N or random unique ints)."""
    if not pd.api.types.is_numeric_dtype(series):
        return False
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 5:
        return False
    if not bool(((s % 1) == 0).all()):
        return False
    uniq_ratio = float(s.nunique()) / max(len(s), 1)
    return uniq_ratio >= 0.90


def pick_display_item_col(
    df: pd.DataFrame,
    target_col: str,
    date_cols: list[str] | None = None,
) -> str | None:
    """Pick the best human-readable label column for the dashboard 'Item' column (never Row ID)."""
    internal = {
        target_col,
        "Predicted_Target",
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
        norm = re.sub(r"[_\s-]+", " ", low)
        if SKIP_DISPLAY_ITEM_RE.search(low):
            continue
        if norm.endswith(" id") and norm not in ("order id", "transaction id", "invoice id"):
            continue
        if _is_sequential_index_col(df[col]):
            continue

        is_text = pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])
        score = 0
        for pat, pts in PREFERRED_DISPLAY_ITEM_PATTERNS:
            if norm == pat:
                score = max(score, pts)
            elif pat in norm:
                score = max(score, pts - 5)

        if is_text:
            non_null = df[col].dropna().astype(str).str.strip()
            if non_null.empty:
                continue
            avg_len = float(non_null.str.len().mean())
            # Prefer concise readable names over huge paragraphs, unless it's the only text
            if score == 0:
                if 2 <= avg_len <= 60:
                    score = 35 - min(idx, 10)
                elif avg_len > 60:
                    score = 12
            elif avg_len > 90:
                score -= 20
            candidates.append((score, col))
        elif score >= 70:
            # Explicit ID/code like Order ID or SKU stored as non-sequential
            candidates.append((score - 15, col))

    if not candidates:
        return None
    candidates.sort(key=lambda x: (-x[0], df.columns.get_loc(x[1])))
    return candidates[0][1]


def _find_col(df: pd.DataFrame, patterns: tuple[str, ...]) -> str | None:
    """Find first column whose normalized name matches one of the given patterns."""
    for pat in patterns:
        for col in df.columns:
            norm = re.sub(r"[_\s-]+", " ", str(col).strip().lower())
            if norm == pat:
                return col
    for pat in patterns:
        for col in df.columns:
            norm = re.sub(r"[_\s-]+", " ", str(col).strip().lower())
            if pat in norm:
                return col
    return None


def _parse_discount_pct(val: Any) -> int | None:
    """Convert decimal discount (0.2 -> 20) or whole percentage (20 -> 20) to integer %."""
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return None
    try:
        num = float(str(val).replace("%", "").strip())
    except (TypeError, ValueError):
        return None
    if not np.isfinite(num) or num <= 0:
        return None
    if num <= 1.0:
        return int(round(num * 100.0))
    return int(round(num))


def _fmt_signed_num(val: float, is_curr: bool = False) -> str:
    if val is None or not np.isfinite(val):
        return "—"
    sign = "-" if val < 0 else ("+" if val > 0 else "")
    return f"{sign}{_fmt_num(abs(val), is_curr)}"


def _build_specific_regression_action(
    row: pd.Series,
    cols_map: dict[str, str | None],
    target_col: str,
    target_label: str,
    actual: float,
    expected: float,
    delta: float,
    is_curr: bool,
    prio: str,
    idx: int,
) -> tuple[str, str]:
    """Build a varied, plain-English (category, action) tied to this row's real columns."""
    is_profit_target = bool(re.search(r"(profit|margin|ebitda|income)", target_col, re.IGNORECASE))
    disc_col = cols_map.get("discount")
    sub_col = cols_map.get("sub_category")
    cat_col = cols_map.get("category")
    ship_col = cols_map.get("ship_mode")
    qty_col = cols_map.get("quantity")
    region_col = cols_map.get("region")
    seg_col = cols_map.get("segment")

    def _clean_str(col: str | None) -> str:
        if not col:
            return ""
        v = row.get(col)
        if v is None or pd.isna(v):
            return ""
        s = str(v).strip()
        return "" if s.lower() in ("nan", "none", "unknown", "") else s

    disc_pct = _parse_discount_pct(row.get(disc_col)) if disc_col else None
    sub_val = _clean_str(sub_col)
    cat_val = _clean_str(cat_col)
    label_val = sub_val or cat_val
    on_label = f" on {label_val}" if label_val else ""
    ship_val = _clean_str(ship_col)
    region_val = _clean_str(region_col)
    seg_val = _clean_str(seg_col)

    qty_val: float | None = None
    if qty_col:
        qv = pd.to_numeric(row.get(qty_col), errors="coerce")
        if np.isfinite(qv):
            qty_val = float(qv)
    qty_int = int(round(qty_val)) if qty_val is not None else None

    gap_txt = _fmt_num(abs(delta), is_curr)
    actual_txt = _fmt_num(actual, is_curr)
    loss_txt = _fmt_num(abs(actual), is_curr)
    signed_gap = _fmt_signed_num(delta, is_curr)

    # --- Shortfall or Loss-making rows ---
    if delta < 0 or (is_profit_target and actual < 0):
        # 1) High discount (>= 20%)
        if disc_pct is not None and disc_pct >= 20:
            if is_profit_target and actual < 0:
                target_sub = label_val or "this line"
                templates = [
                    f"Discount of {disc_pct}% wiped out profit{on_label} ({actual_txt} actual) — cap discounts at 15% for {target_sub}.",
                    f"Heavy {disc_pct}% markdown pushed {target_sub} into a {loss_txt} loss — test a 10–15% discount cap.",
                    f"{disc_pct}% off erased margin{on_label} ({gap_txt} below expected) — require approval above 15%.",
                ]
                return ("Discount Cap", templates[idx % len(templates)])
            templates = [
                f"Discount of {disc_pct}% trimmed {target_label}{on_label} by {gap_txt} — cap discounts at 15%.",
                f"High {disc_pct}% discount left {target_label} {gap_txt} short{on_label} — tighten promo limits.",
            ]
            return ("Discount Cap", templates[idx % len(templates)])

        # 2) Moderate discount (10-19%)
        if disc_pct is not None and 10 <= disc_pct < 20:
            templates = [
                f"{disc_pct}% discount{on_label} put {target_label} {gap_txt} below expected — try bundling instead of price cuts.",
                f"Order fell {gap_txt} short with a {disc_pct}% discount{on_label} — review whether the promo paid off.",
            ]
            return ("Discount Review", templates[idx % len(templates)])

        # 3) Express / pricey ship mode
        if ship_val and any(k in ship_val.lower() for k in ("first class", "same day", "express", "overnight", "next day", "priority")):
            templates = [
                f"{ship_val} shipping order{on_label} underperformed ({gap_txt} below expected) — review shipping cost vs. order size.",
                f"Fast shipping ({ship_val}) dragged {target_label} {gap_txt} under target — pass on expedited fees on smaller orders.",
            ]
            return ("Shipping Cost", templates[idx % len(templates)])

        # 4) Small order quantity
        if qty_int is not None and 0 < qty_int <= 2:
            unit_word = "unit" if qty_int == 1 else "units"
            templates = [
                f"Small order ({qty_int} {unit_word}){on_label} fell {gap_txt} short — bundle items or set a higher minimum order.",
                f"Low volume ({qty_int} {unit_word}) kept {target_label} {gap_txt} below expected — offer a multi-item pack.",
            ]
            return ("Order Size", templates[idx % len(templates)])

        # 5) Negative profit even without high discount
        if is_profit_target and actual < 0:
            loc = f" in {region_val}" if region_val else ""
            templates = [
                f"Loss of {loss_txt}{on_label}{loc} — audit supplier cost and fulfillment fees.",
                f"Order lost {loss_txt}{on_label} ({gap_txt} short of expected) — check pricing floor before restocking.",
            ]
            return ("Pricing & Cost", templates[idx % len(templates)])

        # 6) Large bulk quantity underperforming
        if qty_int is not None and qty_int >= 6:
            templates = [
                f"Bulk order ({qty_int} units){on_label} landed {gap_txt} below expected — review bulk pricing tiers.",
                f"High quantity ({qty_int} units){on_label} underperformed by {gap_txt} — verify unit cost and volume rebates.",
            ]
            return ("Bulk Pricing", templates[idx % len(templates)])

        # 7) Region / Segment specific shortfall variations (domain-neutral!)
        where_parts = [p for p in [f"in {region_val}" if region_val else "", f"for {seg_val}" if seg_val else ""] if p]
        where_txt = f" {' '.join(where_parts)}" if where_parts else ""
        ship_note = f" ({ship_val})" if ship_val else ""
        if is_profit_target or re.search(r"(sales|revenue|price|cost|spend|margin)", target_col, re.IGNORECASE):
            templates = [
                f"Fell {gap_txt} short of expected {target_label}{on_label}{where_txt} — review pricing and fulfillment costs.",
                f"Underperformed by {gap_txt}{where_txt}{ship_note} — compare price point against top-performing peers{on_label}.",
                f"{target_label} missed target by {gap_txt}{on_label}{where_txt} — check order mix and promo terms.",
            ]
        else:
            templates = [
                f"Fell {gap_txt} below expected {target_label}{on_label}{where_txt} — compare against similar peers.",
                f"Came in {gap_txt} under typical {target_label}{where_txt} — worth reviewing what set this apart.",
                f"{target_label} landed {gap_txt} below expected{on_label}{where_txt} — check recent changes behind the gap.",
            ]
        cat_out = region_val if (region_val and idx % 2 == 0) else (label_val or "Performance Gap")
        return (cat_out, templates[idx % len(templates)])

    # --- Outperforming rows ---
    if delta > 0 and prio in ("High", "Medium"):
        if is_profit_target or re.search(r"(sales|revenue|price|cost|spend|margin)", target_col, re.IGNORECASE):
            if disc_pct is None or disc_pct <= 5:
                templates = [
                    f"Strong performer ({signed_gap} above expected){on_label} with minimal discounting — keep this full-price mix.",
                    f"Beat expected {target_label} by {gap_txt}{on_label} at near-full price — use this as a pricing benchmark.",
                ]
                return ("Top Performer", templates[idx % len(templates)])
            if qty_int is not None and qty_int >= 5:
                who = f" to {seg_val} buyers" if seg_val else ""
                return ("Top Performer", f"Top bulk order ({qty_int} units, {signed_gap} above expected){on_label} — promote this bundle{who}.")
            loc = f" in {region_val}" if region_val else ""
            return ("Top Performer", f"Outperformed by {gap_txt}{loc}{on_label} — repeat this pricing and discount mix.")
        loc = f" in {region_val}" if region_val else ""
        return ("Top Performer", f"Above expected {target_label} by {gap_txt}{loc}{on_label} — use this as a benchmark.")

    # --- Steady / On Track ---
    if region_val and label_val:
        steady_templates = [
            f"On track{on_label} in {region_val} — keep current pricing steady.",
            f"Performing near typical {target_label} ({signed_gap}){on_label} — no change needed.",
        ]
        return ("Steady", steady_templates[idx % len(steady_templates)])
    return ("Steady", f"Close to expected {target_label} ({signed_gap}) — keep monitoring.")


def _is_controllable(col_name: str) -> bool:
    low = str(col_name or "").lower()
    if any(u in low for u in UNCONTROLLABLE_WORDS):
        return False
    return any(c in low for c in CONTROLLABLE_WORDS)


def _is_currency_col(col_name: str) -> bool:
    low = str(col_name or "").lower()
    return any(k in low for k in CURRENCY_WORDS)


def _friendly_outcome(raw_label: str | None) -> str:
    if raw_label is None:
        return "Yes"
    low = str(raw_label).strip().lower()
    if low in ("1", "1.0", "true", "yes", "y"):
        return "Yes"
    if low in ("0", "0.0", "false", "no", "n"):
        return "No"
    return str(raw_label).strip()


def _fmt_num(val: float, is_curr: bool = False) -> str:
    if val is None or not np.isfinite(val):
        return "—"
    sign = "-" if val < 0 else ""
    abs_v = abs(val)
    prefix = "$" if is_curr else ""
    if abs_v >= 1_000_000:
        return f"{sign}{prefix}{abs_v / 1_000_000:,.2f}M"
    if abs_v >= 10_000:
        return f"{sign}{prefix}{abs_v / 1_000:,.1f}K"
    if abs_v >= 100:
        return f"{sign}{prefix}{abs_v:,.0f}"
    return f"{sign}{prefix}{abs_v:,.2f}".rstrip("0").rstrip(".")


def _detect_text_columns(df: pd.DataFrame) -> list[str]:
    text_cols: list[str] = []
    for col in df.columns:
        if not (pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])):
            continue
        non_null = df[col].dropna().astype(str).str.strip()
        if non_null.empty:
            continue
        avg_len = float(non_null.str.len().mean())
        uniq_ratio = float(non_null.nunique()) / max(len(non_null), 1)
        if FREE_TEXT_NAME_RE.search(col) and avg_len >= 8:
            text_cols.append(col)
        elif avg_len >= 24 and uniq_ratio >= 0.45:
            text_cols.append(col)
    return text_cols


def _detect_sentiment_col(df: pd.DataFrame) -> str | None:
    for col in df.columns:
        if SENTIMENT_NAME_RE.search(col):
            return col
    return None


def _detect_source_col(df: pd.DataFrame, text_cols: list[str]) -> str | None:
    for col in df.columns:
        if col not in text_cols and SOURCE_NAME_RE.search(col):
            return col
    return None


def _is_rating_target(df: pd.DataFrame, target_col: str) -> bool:
    if target_col not in df.columns:
        return False
    s = pd.to_numeric(df[target_col], errors="coerce").dropna()
    if s.empty:
        return False
    mn, mx = float(s.min()), float(s.max())
    if mx <= 5.5 and mn >= 0:
        if re.search(r"(rating|stars?|review_?score|satisfaction|score)", target_col, re.IGNORECASE):
            return True
        if mn >= 1 and mx <= 5 and float(((s * 2) % 1 == 0).mean()) >= 0.9:
            return True
    return False


def _scan_comment_themes(comment: str) -> list[dict[str, Any]]:
    low = str(comment or "").lower()
    if not low.strip():
        return []
    hits: list[dict[str, Any]] = []
    for t in COMPLAINT_THEMES:
        matched_kws = [
            kw for kw in t["keywords"]
            if (re.search(rf"\b{re.escape(kw)}\b", low) if " " not in kw else kw in low)
        ]
        if matched_kws:
            hits.append({"theme": t["theme"], "matched": matched_kws[:3], "action": t["action"]})
    return hits


def _extract_frequent_words(texts: list[str], top_k: int = 5) -> list[tuple[str, int]]:
    counter: Counter[str] = Counter()
    for txt in texts:
        words = re.findall(r"[a-zA-Z]{4,}", str(txt or "").lower())
        for w in words:
            if w not in STOPWORDS:
                counter[w] += 1
    return counter.most_common(top_k)


def _short_snippet(text: str, max_len: int = 130) -> str:
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    return clean if len(clean) <= max_len else clean[: max_len - 1].rstrip() + "…"


def _guidance_sentence(col_name: str, direction: str, target_label: str) -> str:
    """Pattern D: Safe Action vs. Observation language without robotic filler."""
    phrase = natural_phrase_for_col(col_name, possessive=False)
    t_phrase = natural_phrase_for_col(target_label, possessive=False)
    cap_phrase = phrase[0].upper() + phrase[1:] if phrase else humanize_col(col_name)
    if _is_controllable(col_name):
        if direction == "negative":
            return f"Lower {phrase} to help improve {t_phrase}."
        if direction == "positive":
            return f"Keeping {phrase} strong helps lift {t_phrase}."
        return f"Review {phrase} to spot quick wins."
    # Uncontrollable factor: natural observation wording (no repetitive "Watch X as an early clue...")
    if direction == "positive":
        return f"Higher {phrase} generally goes hand in hand with {t_phrase}."
    if direction == "negative":
        return f"Lower {phrase} generally goes hand in hand with {t_phrase}."
    return f"{cap_phrase} tends to shift alongside {t_phrase}."


def _pattern_a_sentence(col_name: str, corr: float, target_label: str) -> str:
    """Pattern A: Numeric Trend (actual correlation direction, natural prose)."""
    phrase = natural_phrase_for_col(col_name, possessive=False)
    t_phrase = natural_phrase_for_col(target_label, possessive=False)
    cap_phrase = phrase[0].upper() + phrase[1:] if phrase else humanize_col(col_name)
    if corr >= 0.05:
        return f"Higher {phrase} is usually linked to higher {t_phrase}."
    if corr <= -0.05:
        return f"Higher {phrase} is usually linked to lower {t_phrase}."
    return f"{cap_phrase} moves closely with {t_phrase} across your records."


def _pattern_b_comparison(
    df: pd.DataFrame,
    group_col: str,
    y_vals: np.ndarray,
    target_label: str,
    is_curr: bool,
    is_binary_rate: bool = False,
) -> dict[str, Any] | None:
    """Pattern B: Compare highest and lowest category averages."""
    tmp = pd.DataFrame({"grp": df[group_col].astype(str), "y": y_vals}).dropna()
    n = len(tmp)
    grp = tmp.groupby("grp")["y"].agg(["mean", "count"]).reset_index()
    grp = grp[grp["count"] >= max(3, int(n * 0.04))]
    if len(grp) < 2:
        return None
    grp = grp.sort_values("mean", ascending=False)
    best = grp.iloc[0]
    worst = grp.iloc[-1]
    if is_binary_rate:
        b_txt = f"{float(best['mean']) * 100:.0f}%"
        w_txt = f"{float(worst['mean']) * 100:.0f}%"
    else:
        b_txt = _fmt_num(float(best["mean"]), is_curr)
        w_txt = _fmt_num(float(worst["mean"]), is_curr)
    diff = abs(float(best["mean"]) - float(worst["mean"]))
    if diff < 1e-6:
        return None
    sentence = (
        f"Items in {best['grp']} average {b_txt} for {target_label}, "
        f"compared to {w_txt} in {worst['grp']}."
    )
    return {
        "group_col": group_col,
        "group_label": humanize_col(group_col),
        "best_group": str(best["grp"]),
        "worst_group": str(worst["grp"]),
        "best_val": b_txt,
        "worst_val": w_txt,
        "diff": diff,
        "count_total": int(best["count"] + worst["count"]),
        "sentence": sentence,
    }


def _yes_no_pattern(
    df: pd.DataFrame,
    y_bin: np.ndarray,
    top_drivers: list[dict[str, Any]],
    target_label: str,
    pos_label: str,
) -> str | None:
    pos_mask = y_bin >= 0.5
    neg_mask = y_bin < 0.5
    if pos_mask.sum() < 3 or neg_mask.sum() < 3:
        return None
    hints: list[tuple[str, str]] = []
    for d in top_drivers:
        col = d["feature"]
        if not d.get("is_numeric") or col not in df.columns:
            continue
        vals = pd.to_numeric(df[col], errors="coerce")
        p_m, n_m = float(vals[pos_mask].mean()), float(vals[neg_mask].mean())
        std = float(vals.std() or 1.0)
        if abs(p_m - n_m) / max(std, 1e-6) >= 0.25:
            hints.append((natural_phrase_for_col(col, possessive=True), "high" if p_m > n_m else "low"))
        if len(hints) == 2:
            break
    if len(hints) == 2:
        (f1, l1), (f2, l2) = hints
        dir1 = "higher" if l1 == "high" else "lower"
        dir2 = "higher" if l2 == "high" else "lower"
        if pos_label.lower() in ("yes", "no", "true", "false"):
            if l1 == l2:
                return f"when {f1} and {f2} are {l1}, {target_label} is usually {pos_label}."
            return f"when {f1} is {l1} and {f2} is {l2}, {target_label} is usually {pos_label}."
        return f"{dir1} {f1} and {dir2} {f2} lean toward {pos_label}."
    if len(hints) == 1:
        f1, l1 = hints[0]
        dir1 = "higher" if l1 == "high" else "lower"
        if pos_label.lower() in ("yes", "no", "true", "false"):
            return f"when {f1} is {l1}, {target_label} is usually {pos_label}."
        return f"{dir1} {f1} leans toward {pos_label}."
    return None


@dataclass
class PrescriptiveResult:
    priority_tiers: list[str]
    row_prescriptions: list[str]
    row_categories: list[str]
    dim_prescriptions: list[dict[str, Any]]
    priority_counts: dict[str, int]
    category_counts: dict[str, int]
    summary_takeaway: str = ""
    rating_view: dict[str, Any] | None = None
    display_item_col: str | None = None
    outcome_meta: dict[str, Any] | None = None
    domain_info: dict[str, Any] | None = None
    target_unit: dict[str, Any] | None = None
    target_distribution: list[dict[str, Any]] | None = None
    grouped_actions: list[dict[str, Any]] | None = None
    group_column: str | None = None
    display_mode: str = "numeric"
    multiclass_summary: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "dim_prescriptions": self.dim_prescriptions,
            "priority_counts": self.priority_counts,
            "category_counts": self.category_counts,
            "summary_takeaway": self.summary_takeaway,
            "rating_view": self.rating_view,
            "display_item_col": self.display_item_col,
            "outcome_meta": self.outcome_meta,
            "domain_info": self.domain_info,
            "target_unit": self.target_unit,
            "target_distribution": self.target_distribution,
            "grouped_actions": self.grouped_actions,
            "group_column": self.group_column,
            "display_mode": self.display_mode,
            "multiclass_summary": self.multiclass_summary,
        }


def _pick_group_column(
    df: pd.DataFrame,
    target_col: str,
    cat_cols: list[str],
    is_multiclass: bool,
) -> str | None:
    """Pick the best readable category column for Grouped Action Cards (fallback: Priority_Tier)."""
    if is_multiclass and target_col in df.columns and 2 <= int(df[target_col].nunique()) <= 16:
        return target_col
    preferred_order = (
        "prognosis", "diagnosis", "disease", "sub-category", "sub category", "subcategory",
        "category", "product", "department", "region", "channel", "segment", "venue",
        "tournament", "plan", "tier", "ward", "role", "job role", "source", "city",
    )
    scored: list[tuple[int, str]] = []
    for c in cat_cols:
        if c not in df.columns or c == target_col:
            continue
        nu = int(df[c].nunique(dropna=True))
        if not (2 <= nu <= 14):
            continue
        norm = re.sub(r"[_\s-]+", " ", str(c).strip().lower())
        score = 20
        for rank_i, pat in enumerate(preferred_order):
            if norm == pat:
                score = 100 - rank_i
                break
            if pat in norm:
                score = max(score, 85 - rank_i)
        scored.append((score, c))
    if not scored:
        return None
    scored.sort(key=lambda x: (-x[0], int(df[x[1]].nunique())))
    return scored[0][1]


def _build_grouped_actions(
    df: pd.DataFrame,
    target_col: str,
    target_label: str,
    problem_type: str,
    ml_result: MLResult,
    priority_tiers: list[str],
    top_drivers: list[dict[str, Any]],
    outcome_meta: dict[str, Any] | None,
    target_unit: dict[str, Any],
    cat_cols: list[str],
    domain_id: str | None,
) -> tuple[str, list[dict[str, Any]]]:
    """Aggregate row-level results into clean Grouped Action Cards for any uploaded dataset."""
    is_multiclass = bool(outcome_meta and outcome_meta.get("is_multiclass"))
    is_cls = problem_type == "classification"
    is_curr = target_unit.get("unit_type") == "currency"
    curr_sym = target_unit.get("currency_symbol") or "$"
    n_total = len(df)
    prio_arr = np.asarray(priority_tiers)

    chosen_col = _pick_group_column(df, target_col, cat_cols, is_multiclass)
    if chosen_col is None:
        grp_col_name = "Priority_Tier"
        grp_col_label = "Priority Status"
        lbl_map = {"High": "Urgent", "Medium": "Watch", "Low": "On Track"}
        grp_series = pd.Series([lbl_map.get(p, p) for p in priority_tiers])
        unique_groups = [g for g in ("Urgent", "Watch", "On Track") if (grp_series == g).any()]
    else:
        grp_col_name = chosen_col
        grp_col_label = humanize_col(chosen_col, domain_id=domain_id)
        grp_series = df[chosen_col].astype(str).str.strip().fillna("Other")
        vc = grp_series.value_counts()
        unique_groups = [str(g) for g in vc.head(12).index.tolist()]

    # Precompute global numeric stats for spotting group-level high/low clues
    num_stats: dict[str, tuple[float, float]] = {}
    for d in top_drivers[:10]:
        c = d["feature"]
        if c in df.columns and pd.api.types.is_numeric_dtype(df[c]) and not _is_binary_zero_one_series(df[c]):
            s = pd.to_numeric(df[c], errors="coerce").dropna()
            if len(s) >= 5 and float(s.std()) > 0:
                num_stats[c] = (float(s.median()), float(s.std()))

    preds_arr = np.asarray(ml_result.predictions)
    probas_arr = np.asarray(ml_result.prediction_probas, dtype=float) if ml_result.prediction_probas is not None else None
    y_num_all = pd.to_numeric(df[target_col], errors="coerce").to_numpy(dtype=float) if not is_cls else None
    class_label_map = (outcome_meta or {}).get("class_label_map") or {}
    pos_label = (outcome_meta or {}).get("positive_class") or "Yes"

    cards: list[dict[str, Any]] = []
    for g_idx, g_name in enumerate(unique_groups):
        mask = (grp_series == g_name).to_numpy()
        g_cnt = int(mask.sum())
        if g_cnt == 0:
            continue
        g_df = df.iloc[mask]
        g_prios = prio_arr[mask]
        u_cnt = int(np.sum(g_prios == "High"))
        w_cnt = int(np.sum(g_prios == "Medium"))
        o_cnt = int(np.sum(g_prios == "Low"))

        # Determine overall group status (Mode C multiclass NEVER uses red Urgent!)
        u_share = u_cnt / g_cnt
        w_share = w_cnt / g_cnt
        if is_multiclass:
            if w_share >= 0.30:
                overall_status, overall_label = "Medium", "Review Fit"
            else:
                overall_status, overall_label = "Low", "Clear Fit"
        elif u_cnt > 0 and (u_share >= 0.30 or (u_cnt >= w_cnt and u_cnt >= o_cnt)):
            overall_status, overall_label = "High", "Urgent"
        elif w_cnt > 0 and (w_share >= 0.35 or w_cnt >= o_cnt):
            overall_status, overall_label = "Medium", "Watch"
        else:
            overall_status, overall_label = "Low", "On Track"

        # Top 2–3 common clues/factors in this group
        clue_candidates: list[tuple[float, str, str]] = []  # (strength, display_clue, raw_col)
        for d in top_drivers[:10]:
            col = d["feature"]
            if col == grp_col_name or col == target_col or col not in g_df.columns:
                continue
            d_lbl = humanize_col(col, domain_id=domain_id)
            s_g = g_df[col]
            if _is_binary_zero_one_series(df[col]):
                rate = float(pd.to_numeric(s_g, errors="coerce").fillna(0).mean())
                if rate >= 0.55:
                    clue_candidates.append((rate, d_lbl, col))
            elif col in num_stats:
                g_med, _ = float(pd.to_numeric(s_g, errors="coerce").median()), 0.0
                all_med, all_std = num_stats[col]
                z = (g_med - all_med) / max(all_std, 1e-6)
                if abs(z) >= 0.35:
                    direction_word = "High" if z > 0 else "Low"
                    clue_candidates.append((min(1.5, abs(z)), f"{direction_word} {d_lbl}", col))
            else:
                vc_g = s_g.astype(str).value_counts(normalize=True)
                if not vc_g.empty and float(vc_g.iloc[0]) >= 0.65:
                    clue_candidates.append((float(vc_g.iloc[0]), f"{vc_g.index[0]} ({d_lbl})", col))

        clue_candidates.sort(key=lambda x: -x[0])
        top_clues = [c[1] for c in clue_candidates[:3]]
        top_raw_cols = [c[2] for c in clue_candidates[:3]]
        has_controllable = any(_is_controllable(rc) for rc in top_raw_cols)

        # Comparison metrics (Actual vs Expected / Group Share)
        if is_multiclass:
            share_pct = g_cnt / max(n_total, 1) * 100.0
            actual_avg = round(share_pct, 1)
            expected_avg = float(w_cnt)
            actual_display = f"{g_cnt:,} records"
            expected_display = f"{share_pct:.1f}% of dataset"
            comparison_label = "Group Size & Profile Fit"
            gap_note = f"{w_cnt} cross-group/review record{'s' if w_cnt != 1 else ''}" if w_cnt > 0 else "profiles sit cleanly inside group"
        elif is_cls:
            act_mapped = df[target_col].iloc[mask].astype(str).str.strip().map(lambda v: class_label_map.get(v, _friendly_outcome(v)))
            pos_pct = float((act_mapped.str.lower() == pos_label.lower()).mean()) * 100.0
            exp_pct = float(np.mean(probas_arr[mask])) * 100.0 if probas_arr is not None else pos_pct
            actual_avg = round(pos_pct, 1)
            expected_avg = round(exp_pct, 1)
            actual_display = f"{pos_pct:.0f}% {pos_label}"
            expected_display = f"{exp_pct:.0f}% expected"
            comparison_label = f"Actual vs Expected {pos_label}"
            gap_note = f"{abs(pos_pct - exp_pct):.0f}pt gap vs expected"
        else:
            act_g = y_num_all[mask]
            exp_g = preds_arr[mask].astype(float)
            a_mean = float(np.nanmean(act_g)) if len(act_g) else 0.0
            e_mean = float(np.nanmean(exp_g)) if len(exp_g) else 0.0
            actual_avg = round(a_mean, 2)
            expected_avg = round(e_mean, 2)
            actual_display = _fmt_num(a_mean, is_curr).replace("$", curr_sym) if is_curr else _fmt_num(a_mean, False)
            expected_display = _fmt_num(e_mean, is_curr).replace("$", curr_sym) if is_curr else _fmt_num(e_mean, False)
            comparison_label = f"Avg {target_label}"
            diff_g = a_mean - e_mean
            gap_note = "below expected" if diff_g < 0 else "above expected"

        # Plain-English group Headline & Action (controllable vs observation!)
        clue_phrase = ", ".join(top_clues[:2]) if top_clues else ""
        if overall_status == "High":
            if is_multiclass:
                headline = f"{u_cnt} unexpected {g_name} case{'s' if u_cnt != 1 else ''} need review"
                action_txt = (
                    f"Double-check the distinguishing clues ({clue_phrase}) on flagged {g_name} records to confirm why predictions differed."
                    if clue_phrase
                    else f"Open the {u_cnt} flagged {g_name} rows to compare expected vs. actual outcomes."
                )
            elif has_controllable:
                headline = f"Priority opportunity to lift {g_name}"
                action_txt = (
                    f"Focus first on {clue_phrase} for {g_name} — {u_cnt} of {g_cnt} records are flagged ({gap_note})."
                    if clue_phrase
                    else f"Review the {u_cnt} urgent records in {g_name} ({gap_note}) and address the largest gaps first."
                )
            else:
                headline = f"Noticeable gap vs. expected pattern"
                action_txt = (
                    f"Track {g_name} closely around {clue_phrase} — {u_cnt} of {g_cnt} records shifted away from typical results."
                    if clue_phrase
                    else f"Monitor {g_name} closely — {u_cnt} of {g_cnt} records diverged from expected patterns."
                )
        elif overall_status == "Medium":
            if is_multiclass:
                headline = f"Some {g_name} records share traits with other groups"
                action_txt = (
                    f"{w_cnt} of {g_cnt} {g_name} records show overlap on {clue_phrase} — review those profiles for shared characteristics."
                    if clue_phrase
                    else f"Review the {w_cnt} overlapping records in {g_name} to see which groups share traits."
                )
            else:
                headline = f"Mixed signals across {g_name} ({w_cnt} to watch)"
                if has_controllable and clue_phrase:
                    action_txt = f"Test targeted adjustments to {clue_phrase} on borderline {g_name} records before they slip further."
                elif clue_phrase:
                    action_txt = f"Keep an eye on {clue_phrase} in {g_name} to anticipate shifts early ({g_cnt} records)."
                else:
                    action_txt = f"Check the {w_cnt} borderline records in {g_name} to spot early changes."
        else:
            headline = f"{g_name} is tracking reliably"
            action_txt = (
                f"Maintain the current approach on {g_name} — consistent patterns tied to {clue_phrase}."
                if clue_phrase
                else f"No urgent intervention needed for {g_name}; keep monitoring periodically."
            )

        cards.append(
            {
                "group_id": f"GRP-{g_idx + 1:02d}",
                "group_name": g_name,
                "group_column": grp_col_name,
                "group_column_label": grp_col_label,
                "filter_value": g_name,
                "record_count": g_cnt,
                "status_breakdown": {
                    "urgent_count": u_cnt,
                    "watch_count": w_cnt,
                    "on_track_count": o_cnt,
                },
                "overall_status": overall_status,
                "overall_status_label": overall_label,
                "actual_avg": actual_avg,
                "expected_avg": expected_avg,
                "actual_display": actual_display,
                "expected_display": expected_display,
                "comparison_label": comparison_label,
                "top_drivers": top_clues,
                "summary_headline": headline,
                "group_action": action_txt,
            }
        )

    prio_rank = {"High": 0, "Medium": 1, "Low": 2}
    cards.sort(key=lambda c: (prio_rank.get(c["overall_status"], 9), -c["status_breakdown"]["urgent_count"], -c["record_count"]))
    return grp_col_name, cards


def generate_prescriptions(
    profile: ProfileResult,
    ml_result: MLResult,
    max_strategic: int = 8,
) -> PrescriptiveResult:
    """Apply universal insight_rules.json + Patterns A–D + Layman Check pass."""
    df = profile.cleaned_df.copy()
    if hasattr(profile.cleaned_df, "attrs") and profile.cleaned_df.attrs:
        df.attrs.update(profile.cleaned_df.attrs)
    target = profile.selected_target
    domain_info = detect_domain(df, target)
    domain_id = domain_info["id"]
    target_label = humanize_col(target, domain_id=domain_id)
    text_cols = _detect_text_columns(df)
    primary_text_col = text_cols[0] if text_cols else None
    sentiment_col = _detect_sentiment_col(df)
    source_col = _detect_source_col(df, text_cols)
    is_rating = _is_rating_target(df, target)
    target_unit = detect_target_unit(df, target, ml_result.problem_type, is_rating=is_rating)
    curr_sym = target_unit.get("currency_symbol") or "$"
    is_curr = target_unit["unit_type"] == "currency"
    pos_label = _friendly_outcome(ml_result.positive_class)
    n = len(df)
    context_set = set(profile.context_columns) | set(profile.id_columns) | set(text_cols)

    display_item_col = pick_best_item_col(df, target, profile.date_columns, domain_id=domain_id)
    top_drivers = [
        f for f in ml_result.feature_importance
        if f["feature"] not in context_set
        and not NON_ACTIONABLE_DRIVER_RE.search(f["feature"])
        and not _is_leakage_col(target, f["feature"])
    ]
    lead_driver = top_drivers[0] if top_drivers else None
    num_drivers = [
        d for d in top_drivers if d.get("is_numeric") and d["feature"] in df.columns
    ]
    cat_cols = [
        c for c in profile.categorical_columns
        if c != target
        and c not in context_set
        and not NON_ACTIONABLE_DRIVER_RE.search(c)
        and not _is_leakage_col(target, c)
        and 2 <= int(df[c].nunique()) <= 12
    ]

    priority_tiers: list[str] = []
    row_prescriptions: list[str] = []
    row_categories: list[str] = []
    strategic_recs: list[dict[str, Any]] = []
    rating_view: dict[str, Any] | None = None
    outcome_meta: dict[str, Any] | None = None
    multiclass_summary: dict[str, Any] | None = None
    display_mode = "numeric"
    summary_takeaway = ""

    # --- PATTERN C: Free-Text Feedback / Rating Mode ---
    if is_rating or (primary_text_col and sentiment_col):
        ratings_arr = pd.to_numeric(df[target], errors="coerce").to_numpy(dtype=float) if is_rating else np.full(n, np.nan)
        theme_buckets: dict[str, dict[str, Any]] = {}
        low_rating_items: list[dict[str, Any]] = []
        unhappy_texts: list[str] = []

        for i in range(n):
            r_val = float(ratings_arr[i]) if is_rating and np.isfinite(ratings_arr[i]) else None
            sent_val = str(df[sentiment_col].iloc[i]).strip().lower() if sentiment_col else ""
            comment_val = str(df[primary_text_col].iloc[i]).strip() if primary_text_col else ""
            src_val = str(df[source_col].iloc[i]).strip() if source_col else ""
            is_low_r = r_val is not None and r_val <= 3.0
            is_very_low_r = r_val is not None and r_val <= 2.0
            is_neg_sent = any(k in sent_val for k in ("neg", "bad", "poor", "angry"))
            is_neu_sent = "neu" in sent_val or "mix" in sent_val

            hits = _scan_comment_themes(comment_val) if (is_low_r or is_neg_sent or is_neu_sent) else []
            matched_themes = [h["theme"] for h in hits]
            matched_words = [kw for h in hits for kw in h["matched"]][:4]
            actions = [h["action"] for h in hits]

            if is_very_low_r or is_neg_sent:
                prio = "High"
            elif is_low_r or is_neu_sent:
                prio = "Medium"
            else:
                prio = "Low"
            priority_tiers.append(prio)

            star_txt = f"{int(r_val)}-star " if r_val is not None and r_val % 1 == 0 else (f"{r_val:.1f}-star " if r_val is not None else "")
            src_txt = f"{src_val} " if src_val and src_val.lower() not in ("nan", "none", "unknown") else ""
            tag = f"{star_txt}{src_txt}review".strip()

            if prio in ("High", "Medium"):
                if comment_val:
                    unhappy_texts.append(comment_val)
                if hits:
                    kw_txt = " & ".join(matched_words[:2])
                    row_categories.append(matched_themes[0])
                    row_prescriptions.append(f"Fix {kw_txt} ({tag}) — {' '.join(actions[:2])}")
                elif comment_val:
                    row_categories.append("Feedback")
                    row_prescriptions.append(f"Review this {tag}: \"{_short_snippet(comment_val, 90)}\"")
                else:
                    row_categories.append("Feedback")
                    row_prescriptions.append(f"Check what happened on this {tag} and follow up.")

                if prio == "High" or (r_val is not None and r_val <= 3.0):
                    low_rating_items.append(
                        {
                            "rating": int(r_val) if (r_val is not None and r_val % 1 == 0) else (round(r_val, 1) if r_val is not None else None),
                            "source": src_val if src_val and src_val.lower() not in ("nan", "none") else None,
                            "comment": _short_snippet(comment_val, 180) if comment_val else "No written comment provided.",
                            "themes": matched_themes or ["General Feedback"],
                            "action": " ".join(actions[:2]) if actions else "Follow up directly to understand the issue.",
                        }
                    )

                for h in hits:
                    b = theme_buckets.setdefault(
                        h["theme"],
                        {
                            "theme": h["theme"],
                            "count": 0,
                            "keywords": [],
                            "action": h["action"],
                            "lowest_rating": r_val if r_val is not None else 5.0,
                            "example_tag": tag,
                        },
                    )
                    b["count"] += 1
                    for kw in h["matched"]:
                        if kw not in b["keywords"]:
                            b["keywords"].append(kw)
                    if r_val is not None and r_val < b["lowest_rating"]:
                        b["lowest_rating"] = r_val
                        b["example_tag"] = tag
            else:
                row_categories.append("Positive Feedback")
                row_prescriptions.append(f"Positive {tag} — keep doing what worked here.")

        sorted_themes = sorted(theme_buckets.values(), key=lambda x: (x["lowest_rating"], -x["count"]))
        for tb in sorted_themes:
            kw_str = " & ".join(tb["keywords"][:3])
            low_r = tb["lowest_rating"]
            strategic_recs.append(
                {
                    "Priority": "High" if low_r <= 2.0 or tb["count"] >= 2 else "Medium",
                    "Category": tb["theme"],
                    "Target_Segment": f"{tb['count']} review{'s' if tb['count'] != 1 else ''}",
                    "Top_Driver": tb["theme"],
                    "Driver_Weight_Pct": round(tb["count"] / max(len(low_rating_items), 1) * 100.0, 1),
                    "Records_Impacted": tb["count"],
                    "Expected_Impact_Value": float(tb["count"] * (6.0 - min(low_r, 5.0))),
                    "Expected_Impact": f"{tb['count']} low review{'s' if tb['count'] != 1 else ''} (lowest {int(low_r)}★)",
                    "Headline": f"{tb['theme']} Issues" + (f" ({kw_str})" if kw_str else ""),
                    "Detail": f"Flagged in {tb['count']} low-rated review{'s' if tb['count'] != 1 else ''}, including a {tb['example_tag']}.",
                    "Next_Step": tb["action"],
                    "Action_Title": f"{tb['theme']} Issues",
                    "Action_Text": f"{tb['action']} Flagged in {tb['count']} review{'s' if tb['count'] != 1 else ''}, including a {tb['example_tag']}" + (f" ({kw_str})." if kw_str else "."),
                    "Confidence_Score": 88.0 if tb["count"] >= 2 else 75.0,
                }
            )

        # Fallback dynamic frequent words if preset themes didn't catch unusual domain complaints
        if not strategic_recs and unhappy_texts:
            freq_words = _extract_frequent_words(unhappy_texts, top_k=4)
            if freq_words:
                top_w = ", ".join(w for w, _ in freq_words)
                strategic_recs.append(
                    {
                        "Priority": "High",
                        "Category": "Frequent Feedback",
                        "Target_Segment": f"{len(unhappy_texts)} comments",
                        "Top_Driver": "Common Words",
                        "Driver_Weight_Pct": 100.0,
                        "Records_Impacted": len(unhappy_texts),
                        "Expected_Impact_Value": float(len(unhappy_texts)),
                        "Expected_Impact": f"Mentioned across {len(unhappy_texts)} low entries",
                        "Action_Title": "Most common words in low feedback",
                        "Action_Text": f"The most repeated words in low-rated comments are: {top_w}. Review these items first.",
                        "Confidence_Score": 75.0,
                    }
                )

        # Pattern B comparison across source/group columns
        if is_rating:
            for c_col in cat_cols[:2]:
                comp = _pattern_b_comparison(df, c_col, ratings_arr, target_label, False)
                if comp and comp["diff"] >= 0.35:
                    strategic_recs.append(
                        {
                            "Priority": "Medium",
                            "Category": comp["group_label"],
                            "Target_Segment": f"{comp['worst_group']} vs {comp['best_group']}",
                            "Top_Driver": comp["group_label"],
                            "Driver_Weight_Pct": 0.0,
                            "Records_Impacted": comp["count_total"],
                            "Expected_Impact_Value": round(comp["diff"], 2),
                            "Expected_Impact": f"{comp['worst_val']} vs {comp['best_val']} / 5",
                            "Headline": f"{comp['worst_group']} Trails {comp['best_group']}",
                            "Detail": comp["sentence"],
                            "Next_Step": f"Check recent feedback on {comp['worst_group']} and respond to unhappy reviewers.",
                            "Action_Title": f"{comp['worst_group']} Trails {comp['best_group']}",
                            "Action_Text": f"{comp['sentence']} Check recent feedback on {comp['worst_group']} first.",
                            "Confidence_Score": 80.0,
                        }
                    )

        if is_rating:
            valid_r = ratings_arr[np.isfinite(ratings_arr)]
            avg_r = round(float(np.mean(valid_r)), 2) if len(valid_r) else 0.0
            dist = [{"stars": f"{s}★", "rating": s, "count": int(np.sum((valid_r >= s - 0.49) & (valid_r <= s + 0.5)))} for s in (5, 4, 3, 2, 1)]
            low_rating_items.sort(key=lambda x: (x["rating"] if x["rating"] is not None else 9))
            low_cnt = int(sum(1 for p in priority_tiers if p in ("High", "Medium")))
            rating_view = {
                "is_rating": True,
                "scale_max": 5,
                "avg_rating": avg_r,
                "total_reviews": int(len(valid_r)),
                "low_rating_count": low_cnt,
                "urgent_rating_count": int(sum(1 for p in priority_tiers if p == "High")),
                "rating_distribution": dist,
                "low_rating_items": low_rating_items[:8],
                "theme_summary": sorted_themes,
            }
            if sorted_themes:
                top_issue_names = " and ".join(t["theme"] for t in sorted_themes[:2])
                summary_takeaway = (
                    f"{target_label} averages {avg_r:.2f} / 5 across {len(valid_r)} reviews, "
                    f"with {low_cnt} low rating{'s' if low_cnt != 1 else ''} mainly mentioning {top_issue_names}."
                )
            else:
                summary_takeaway = f"{target_label} averages {avg_r:.2f} / 5 across {len(valid_r)} reviews, with {low_cnt} low rating{'s' if low_cnt != 1 else ''} to review."
        else:
            top_t = sorted_themes[0]["theme"] if sorted_themes else "general feedback"
            summary_takeaway = f"Across {n} written entries, the most frequent concern in lower feedback is {top_t}."

    # --- GENERAL NUMERIC / YES-NO / SUMMARY MODES (Patterns A, B, D) ---
    else:
        if ml_result.problem_type == "classification" and getattr(ml_result, "is_multiclass", False):
            # --- MODE C: MULTI-CATEGORY / GROUP PROFILE (3–20 unique text categories) ---
            display_mode = "multiclass"
            preds_cls = np.asarray(ml_result.predictions).astype(str)
            confs = (
                np.asarray(ml_result.prediction_probas, dtype=float)
                if ml_result.prediction_probas is not None
                else np.full(n, 0.75)
            )
            y_actual_str = df[target].astype(str).str.strip().to_numpy()
            y_vals = confs
            is_binary_rate = False
            match_arr = np.array([a.lower() == p.lower() for a, p in zip(y_actual_str, preds_cls)])
            cross_group_cnt = int((~match_arr).sum())

            vc_all = df[target].astype(str).str.strip().value_counts()
            uniq_classes = int(len(vc_all))
            top_cls = str(vc_all.index[0]) if not vc_all.empty else target_label
            top_cls_cnt = int(vc_all.iloc[0]) if not vc_all.empty else 0
            top_cls_pct = round(top_cls_cnt / max(n, 1) * 100.0, 1)
            multiclass_summary = {
                "total_records": int(n),
                "distinct_groups": uniq_classes,
                "largest_group": top_cls,
                "largest_group_count": top_cls_cnt,
                "largest_group_pct": top_cls_pct,
                "cross_group_count": cross_group_cnt,
                "group_counts": [
                    {"name": str(k), "count": int(v), "pct": round(int(v) / max(n, 1) * 100.0, 1)}
                    for k, v in vc_all.head(12).items()
                ],
            }

            outcome_meta = {
                "display_mode": "multiclass",
                "is_classification": True,
                "is_multiclass": True,
                "is_match": False,
                "is_binary_zero_one": False,
                "positive_class": None,
                "other_class": None,
                "expected_header": "Profile Resembles",
                "expected_suffix": "",
                "call_header": "Status Tag",
            }

            for i in range(n):
                act_lbl = y_actual_str[i]
                pred_lbl = str(preds_cls[i]).strip()
                conf = float(confs[i])
                is_hit = bool(match_arr[i])
                clues = _extract_active_row_clues(
                    row=df.iloc[i],
                    df=df,
                    top_drivers=top_drivers,
                    target_col=target,
                    domain_id=domain_id,
                    max_clues=3,
                    include_absent_top=False,
                )
                clues_str = ", ".join(clues) if clues else "several shared traits"

                # Mode C NEVER uses red Urgent or "Mismatch"
                if not is_hit:
                    prio = "Medium"
                    cat_txt = "Cross-Group Match"
                    templates = [
                        f"Shares traits typical of {pred_lbl} ({clues_str}) rather than most {act_lbl} records.",
                        f"Profile leans closer to {pred_lbl} — driven by {clues_str} — even though it sits in {act_lbl}.",
                        f"Notable overlap with {pred_lbl}: {clues_str} stand out compared to typical {act_lbl} profiles.",
                    ]
                    row_txt = templates[i % len(templates)]
                elif conf < 0.78:
                    prio = "Medium"
                    cat_txt = "Review Fit"
                    templates = [
                        f"Fits {act_lbl} broadly, with some overlap from {clues_str}.",
                        f"Mostly aligned with {act_lbl}, though {clues_str} are worth a closer look.",
                    ]
                    row_txt = templates[i % len(templates)]
                else:
                    prio = "Low"
                    cat_txt = "Clear Fit"
                    templates = [
                        f"Closely matches typical {act_lbl} records ({clues_str}).",
                        f"Consistent {act_lbl} profile reflected by {clues_str}.",
                    ]
                    row_txt = templates[i % len(templates)]

                priority_tiers.append(prio)
                row_categories.append(cat_txt)
                row_prescriptions.append(row_txt)

            # Mode C clean, jargon-free Needs Attention cards (2–4 concise cards)
            top_sep = [humanize_col(d["feature"], domain_id=domain_id) for d in top_drivers[:3]]
            summary_takeaway = (
                f"{target_label} spans {uniq_classes} groups across {n:,} records — "
                f"{top_cls} is the largest at {top_cls_pct:.1f}%"
                + (f", and {', '.join(top_sep[:2])} best separate the groups." if len(top_sep) >= 2 else ".")
            )
            strategic_recs.append(
                {
                    "Priority": "Low",
                    "Category": "Group Concentration",
                    "Target_Segment": top_cls,
                    "Top_Driver": top_cls,
                    "Driver_Weight_Pct": top_cls_pct,
                    "Records_Impacted": top_cls_cnt,
                    "Expected_Impact_Value": top_cls_pct,
                    "Expected_Impact": f"{top_cls_cnt:,} of {n:,} records",
                    "Headline": f"{top_cls} Is Your Largest Group ({top_cls_pct:.1f}%)",
                    "Detail": f"{target_label} contains {uniq_classes} distinct groups, led by {top_cls} with {top_cls_cnt:,} records.",
                    "Next_Step": f"Compare how smaller groups differ from {top_cls} using the Action Plan group cards.",
                    "Action_Title": f"{top_cls} Is Your Largest Group",
                    "Action_Text": f"{top_cls} leads with {top_cls_pct:.1f}% of all {target_label} records.",
                    "Confidence_Score": 90.0,
                }
            )
            if top_sep:
                sep_list = ", ".join(top_sep[:2]) + (f" & {top_sep[2]}" if len(top_sep) >= 3 else "")
                strategic_recs.append(
                    {
                        "Priority": "Medium",
                        "Category": "Key Separators",
                        "Target_Segment": f"{uniq_classes} groups",
                        "Top_Driver": top_sep[0],
                        "Driver_Weight_Pct": round(float(lead_driver["importance_pct"]), 1) if lead_driver else 0.0,
                        "Records_Impacted": n,
                        "Expected_Impact_Value": round(float(lead_driver["importance_pct"]), 1) if lead_driver else 0.0,
                        "Expected_Impact": f"Top {len(top_sep)} separating traits",
                        "Headline": f"{sep_list} Best Separate {target_label}",
                        "Detail": f"These {len(top_sep)} factors account for the clearest differences between {target_label} groups.",
                        "Next_Step": f"Use these traits to profile new records or spot overlap inside {target_label}.",
                        "Action_Title": f"{sep_list} Separate {target_label}",
                        "Action_Text": f"Focus on {sep_list} when comparing {target_label} groups.",
                        "Confidence_Score": 86.0,
                    }
                )
            if cross_group_cnt > 0:
                strategic_recs.append(
                    {
                        "Priority": "Medium",
                        "Category": "Cross-Group Overlap",
                        "Target_Segment": f"{cross_group_cnt} records",
                        "Top_Driver": top_sep[0] if top_sep else target_label,
                        "Driver_Weight_Pct": round(cross_group_cnt / max(n, 1) * 100.0, 1),
                        "Records_Impacted": cross_group_cnt,
                        "Expected_Impact_Value": float(cross_group_cnt),
                        "Expected_Impact": f"{cross_group_cnt:,} shared-trait records",
                        "Headline": f"{cross_group_cnt:,} Record{'s' if cross_group_cnt != 1 else ''} Share Traits Across Groups",
                        "Detail": f"These profiles resemble a different {target_label} group more closely than their own.",
                        "Next_Step": "Open the Action Plan table and filter by Review Fit to explore shared traits neutrally.",
                        "Action_Title": f"{cross_group_cnt:,} Records Share Traits",
                        "Action_Text": f"Explore {cross_group_cnt:,} cross-group profiles in Action Plan.",
                        "Confidence_Score": 82.0,
                    }
                )

        elif ml_result.problem_type == "classification" and ml_result.prediction_probas is not None:
            # --- MODE B: BINARY OUTCOME (exactly 2 unique values) ---
            display_mode = "binary"
            y_vals = ml_result.prediction_probas
            is_binary_rate = True
            raw_unique_target = [str(v).strip() for v in df[target].dropna().unique()]
            bin_info = resolve_binary_labels(target, raw_unique_target)
            is_true_yes_no = bool(bin_info["is_true_yes_no"])
            class_label_map = bin_info["class_label_map"]
            class_labels = bin_info["class_labels"]

            # Resolve exact friendly label matching ml_result.positive_class!
            raw_pos_str = str(ml_result.positive_class).strip() if ml_result.positive_class is not None else (raw_unique_target[-1] if raw_unique_target else "1")
            pos_label = class_label_map.get(raw_pos_str, bin_info["positive_label"])
            other_label = next((lbl for lbl in class_labels if lbl.lower() != pos_label.lower()), bin_info["negative_label"])

            # Check if target is demographic (avoid marking ordinary demographic rows as red Urgent!)
            t_compact = re.sub(r"[^a-z0-9]", "", target.lower())
            is_demographic_target = t_compact in {
                "maritalstatus", "gender", "sex", "race", "ethnicity", "nationality", "religion", "educationfield",
            }
            actual_mapped = df[target].astype(str).str.strip().map(lambda v: class_label_map.get(v, v))
            pos_actual_share = float((actual_mapped.str.lower() == pos_label.lower()).mean()) * 100.0 if n else 0.0
            neg_actual_share = max(0.0, 100.0 - pos_actual_share)
            model_acc_pct = round(float(ml_result.metrics.get("Accuracy", ml_result.primary_metric_value)) * 100.0, 1)
            high_risk_cnt = 0 if is_demographic_target else int((y_vals >= 0.60).sum())
            is_match = _is_match_dataset(df, target, pos_label)
            is_bin_01 = _is_binary_zero_one_series(df[target])

            cls_cols_map = {
                "venue": _find_col(df, ("venue", "stadium", "ground", "city", "location", "branch")),
                "event": _find_col(df, ("tournament", "series", "cup", "league", "competition", "event", "format", "category")),
                "segment": _find_col(df, ("segment", "plan", "tier", "region", "department", "channel")),
            }

            if is_match:
                expected_suffix = f"chance {pos_label} wins"
                expected_header = "Win Chance"
                call_header = "Match Call"
            elif is_true_yes_no:
                expected_suffix = f"chance of {pos_label}"
                expected_header = "Our Estimate"
                call_header = "Surprise Level"
            else:
                expected_suffix = f"chance of {pos_label}"
                expected_header = "Our Estimate"
                call_header = "Surprise Level"

            outcome_meta = {
                "display_mode": "binary",
                "is_classification": True,
                "is_multiclass": False,
                "is_match": is_match,
                "is_true_yes_no": is_true_yes_no,
                "is_binary_zero_one": is_bin_01,
                "is_demographic_target": is_demographic_target,
                "outcome_rate_pct": round(pos_actual_share, 1),
                "model_accuracy_pct": model_acc_pct,
                "high_risk_count": high_risk_cnt,
                "class_labels": class_labels,
                "class_label_map": class_label_map,
                "mapping_note": bin_info.get("mapping_note"),
                "positive_class": pos_label,
                "negative_class": other_label,
                "other_class": other_label,
                "expected_header": expected_header,
                "expected_suffix": expected_suffix,
                "call_header": call_header,
            }

            for i in range(n):
                p_val = float(y_vals[i])
                prio, cat_txt, act_txt = _build_specific_classification_action(
                    row=df.iloc[i],
                    df=df,
                    cols_map=cls_cols_map,
                    target_col=target,
                    target_label=target_label,
                    pos_label=pos_label,
                    other_label=other_label,
                    p=p_val,
                    is_match=is_match,
                    num_drivers=num_drivers,
                    idx=i,
                    top_drivers=top_drivers,
                    domain_id=domain_id,
                    class_label_map=class_label_map,
                )
                # Mode B rule: only flag High Risk when predicted probability >= 60% (and never for demographic targets!)
                if not is_match:
                    if is_demographic_target:
                        prio = "Medium" if (0.35 <= p_val <= 0.65) else "Low"
                        cat_txt = "Borderline" if prio == "Medium" else "Clear Profile"
                    elif p_val >= 0.60:
                        prio = "High"
                        cat_txt = "High Risk"
                    elif p_val >= 0.35:
                        prio = "Medium"
                        cat_txt = "Needs Review"
                    else:
                        prio = "Low"
                        cat_txt = "On Track"
                priority_tiers.append(prio)
                row_categories.append(cat_txt)
                row_prescriptions.append(act_txt)

            # Natural pattern card using REAL class labels (never "When Gender Turns Yes"!)
            yn_sentence = _yes_no_pattern(df, (y_vals >= 0.5).astype(float), top_drivers, target_label, pos_label)
            if yn_sentence:
                yn_display = yn_sentence[0].upper() + yn_sentence[1:]
                if is_match:
                    headline_txt = f"What Tips Matches Toward {pos_label}"
                elif is_true_yes_no:
                    headline_txt = f"When {target_label} Is {pos_label}"
                else:
                    headline_txt = f"What Points Toward {pos_label} vs {other_label}"
                strategic_recs.append(
                    {
                        "Priority": "High",
                        "Category": "Key Pattern",
                        "Target_Segment": f"{pos_label} vs {other_label}" if not is_true_yes_no else f"{pos_label} outcomes",
                        "Top_Driver": humanize_col(lead_driver["feature"], domain_id=domain_id) if lead_driver else target_label,
                        "Driver_Weight_Pct": round(float(lead_driver["importance_pct"]), 1) if lead_driver else 0.0,
                        "Records_Impacted": int((actual_mapped.str.lower() == pos_label.lower()).sum()),
                        "Expected_Impact_Value": round(pos_actual_share, 1),
                        "Expected_Impact": f"{pos_actual_share:.1f}% {pos_label} across {n:,} {'matches' if is_match else 'records'}",
                        "Headline": headline_txt,
                        "Detail": yn_display,
                        "Next_Step": _guidance_sentence(lead_driver["feature"], lead_driver.get("direction", "neutral"), f"{pos_label} wins" if is_match else f"{pos_label} outcomes") if lead_driver else f"Compare {pos_label} and {other_label} records.",
                        "Action_Title": headline_txt,
                        "Action_Text": yn_display,
                        "Confidence_Score": round(min(96.0, max(55.0, max(0.0, float(ml_result.primary_metric_value) * 100.0))), 1),
                    }
                )
            unit_noun = "matches" if is_match else "records"
            if is_match:
                summary_takeaway = (
                    f"{pos_label} wins {pos_actual_share:.1f}% of {n:,} {unit_noun} (vs {neg_actual_share:.1f}% {other_label})"
                    + (f" — {yn_sentence}" if yn_sentence else ".")
                )
            elif is_true_yes_no:
                summary_takeaway = (
                    f"{target_label} is {pos_label} in {pos_actual_share:.1f}% of {n:,} {unit_noun}"
                    + (f" — {yn_sentence}" if yn_sentence else ".")
                )
            else:
                summary_takeaway = (
                    f"{pos_label} accounts for {pos_actual_share:.1f}% of {unit_noun} (vs {neg_actual_share:.1f}% {other_label})"
                    + (f" — {yn_sentence}" if yn_sentence else ".")
                )

        elif ml_result.problem_type == "regression":
            y_vals = pd.to_numeric(df[target], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            preds = np.asarray(ml_result.predictions, dtype=float)
            # Difference = Actual - Expected (negative = shortfall)
            deltas = y_vals - preds
            abs_gap = np.abs(deltas)
            p80 = float(np.quantile(abs_gap, 0.78)) if n >= 5 else float(np.max(abs_gap))
            p50 = float(np.quantile(abs_gap, 0.45)) if n >= 5 else p80 * 0.5
            is_binary_rate = False
            is_profit_target = bool(re.search(r"(profit|margin|ebitda|income)", target, re.IGNORECASE))

            cols_map = {
                "discount": _find_col(df, ("discount", "disc pct", "discount pct", "markdown")),
                "sub_category": _find_col(df, ("sub-category", "sub category", "subcategory", "product line", "line")),
                "category": _find_col(df, ("category", "dept", "department")),
                "ship_mode": _find_col(df, ("ship mode", "shipping mode", "shipping", "delivery mode", "carrier")),
                "quantity": _find_col(df, ("quantity", "qty", "units", "units sold", "items")),
                "region": _find_col(df, ("region", "territory", "zone", "area", "market")),
                "segment": _find_col(df, ("segment", "customer segment", "tier", "channel")),
            }
            driver_stats: list[dict[str, Any]] = []
            for d in num_drivers[:4]:
                c = d["feature"]
                sv = pd.to_numeric(df[c], errors="coerce").dropna()
                if len(sv) >= 5 and float(sv.std()) > 0:
                    driver_stats.append({"col": c, "median": float(sv.median()), "std": float(sv.std())})

            for i in range(n):
                d = float(deltas[i])
                act_v = float(y_vals[i])
                exp_v = float(preds[i])
                if (abs(d) >= p80 and p80 > 0) or (is_profit_target and act_v < -50):
                    prio = "High"
                elif abs(d) >= p50 and p50 > 0:
                    prio = "Medium"
                else:
                    prio = "Low"
                priority_tiers.append(prio)
                cat_txt, act_txt = _build_specific_regression_action(
                    row=df.iloc[i],
                    cols_map=cols_map,
                    target_col=target,
                    target_label=target_label,
                    actual=act_v,
                    expected=exp_v,
                    delta=d,
                    is_curr=is_curr,
                    prio=prio,
                    idx=i,
                )
                # Enrich generic rows in ANY domain (Healthcare, HR, Operations) with this row's unusual driver value!
                if cat_txt not in ("Discount Cap", "Discount Review", "Shipping Cost", "Order Size", "Bulk Pricing"):
                    cue = _row_driver_cue(df.iloc[i], driver_stats, domain_id=domain_id)
                    if cue and prio in ("High", "Medium"):
                        act_txt = f"Driven by {cue}. {act_txt}"
                row_categories.append(cat_txt)
                row_prescriptions.append(act_txt)

            summary_takeaway = f"{target_label} averages {_fmt_num(float(np.mean(y_vals)), is_curr)} across {n:,} records."

        else:
            # Summary Mode
            y_vals = np.ones(n, dtype=float)
            is_binary_rate = False
            primary_seg = cat_cols[0] if cat_cols else None
            for i in range(n):
                if primary_seg:
                    val = str(df[primary_seg].iloc[i])
                    share = int((df[primary_seg].astype(str) == val).sum()) / max(n, 1)
                    if share <= 0.12:
                        priority_tiers.append("High")
                        row_categories.append(humanize_col(primary_seg))
                        row_prescriptions.append(f"{val} is a smaller group ({share*100:.0f}% of records) worth a quick look.")
                    elif share <= 0.30:
                        priority_tiers.append("Medium")
                        row_categories.append(humanize_col(primary_seg))
                        row_prescriptions.append(f"{val} makes up {share*100:.0f}% of records — keep an eye on changes over time.")
                    else:
                        priority_tiers.append("Low")
                        row_categories.append("Steady")
                        row_prescriptions.append(f"{val} is a steady main group ({share*100:.0f}% of records).")
                else:
                    priority_tiers.append("Low")
                    row_categories.append("Overview")
                    row_prescriptions.append("Reviewed cleanly — add a numeric goal column anytime for deeper trend insights.")
            summary_takeaway = f"Your file has {n:,} cleaned records ready to explore across {len(df.columns)} columns."

        # --- Pattern A cards: Only run for numeric/binary (skip generic "[Feature] Shapes [Target]" for Mode C!) ---
        is_match_ctx = bool(outcome_meta and outcome_meta.get("is_match"))
        is_multiclass_ctx = bool(outcome_meta and outcome_meta.get("is_multiclass"))
        is_generic_yes_no = bool(outcome_meta and outcome_meta.get("is_true_yes_no") and not is_match_ctx)
        pat_target_lbl = (
            f"{pos_label} wins"
            if is_match_ctx
            else (target_label if is_multiclass_ctx else ("this result" if is_generic_yes_no else (f"{pos_label} outcomes" if outcome_meta else target_label)))
        )
        pat_target_title = (
            f"{pos_label} Wins"
            if is_match_ctx
            else (target_label if is_multiclass_ctx else ("This Result" if is_generic_yes_no else (f"{pos_label} Outcomes" if outcome_meta else target_label)))
        )
        for rank_idx, drv in enumerate([] if is_multiclass_ctx else num_drivers[:2]):
            pct = float(drv["importance_pct"])
            if rank_idx > 0 and pct < 5.0:
                continue
            col = drv["feature"]
            corr = float(drv.get("correlation", 0.0))
            d_lbl = _fix_unit_casing(humanize_col(col, domain_id=domain_id))
            is_bin_drv = _is_binary_driver_col(df, col)
            if is_match_ctx:
                phrase = natural_phrase_for_col(col, possessive=False, domain_id=domain_id)
                if corr >= 0.05:
                    trend_line = f"Higher {phrase} tends to favor a {pos_label} win."
                elif corr <= -0.05:
                    trend_line = f"Higher {phrase} makes a {pos_label} win less likely."
                else:
                    trend_line = f"{phrase.capitalize()} shifts closely with {pos_label} match outcomes."
                guide_line = _guidance_sentence(col, drv.get("direction", "neutral"), pat_target_lbl)
                card_headline = f"Higher {d_lbl} Favors {pos_label}" if corr >= 0.05 else (f"Higher {d_lbl} Cuts {pos_label} Odds" if corr <= -0.05 else f"{d_lbl} Moves With Match Outcomes")
            elif is_bin_drv:
                card_headline = f"{d_lbl} Strongly Tied to {pat_target_title}"
                if corr <= -0.05:
                    trend_line = f"Records without {d_lbl} are much more likely to match this outcome."
                    guide_line = f"Check whether {d_lbl} is absent on affected records."
                else:
                    trend_line = f"Records with {d_lbl} present are much more likely to match this outcome."
                    guide_line = f"Pay close attention to records where {d_lbl} is present."
            else:
                trend_line = _pattern_a_sentence(col, corr, pat_target_lbl)
                guide_line = _guidance_sentence(col, drv.get("direction", "neutral"), pat_target_lbl)
                if corr >= 0.05:
                    card_headline = f"Higher {d_lbl} Links to Higher {pat_target_title}"
                elif corr <= -0.05:
                    card_headline = f"Higher {d_lbl} Links to Lower {pat_target_title}"
                else:
                    card_headline = f"{d_lbl} Is a Top Driver of {pat_target_title}"
            strategic_recs.append(
                {
                    "Priority": "High" if pct >= 20 else "Medium",
                    "Category": d_lbl,
                    "Target_Segment": "Key Pattern",
                    "Top_Driver": d_lbl,
                    "Driver_Weight_Pct": round(pct, 1),
                    "Records_Impacted": n,
                    "Expected_Impact_Value": round(pct, 1),
                    "Expected_Impact": f"{pct:.1f}% influence",
                    "Headline": card_headline,
                    "Detail": trend_line,
                    "Next_Step": guide_line,
                    "Action_Title": card_headline,
                    "Action_Text": f"{trend_line} {guide_line}",
                    "Confidence_Score": round(min(96.0, max(55.0, float(ml_result.primary_metric_value) * 100.0)), 1),
                }
            )
            if rank_idx == 0 and ml_result.problem_type == "regression":
                summary_takeaway = (
                    f"{target_label} averages {_fmt_num(float(np.mean(y_vals)), is_curr)} across {n:,} records, "
                    f"and {trend_line[0].lower() + trend_line[1:]}"
                )

        # --- Pattern B cards: Group / Category Comparisons ---
        comps = []
        if not is_multiclass_ctx:
            for c_col in cat_cols[:3]:
                c_res = _pattern_b_comparison(df, c_col, y_vals, target_label, is_curr, is_binary_rate=is_binary_rate)
                if c_res:
                    comps.append(c_res)
        comps.sort(key=lambda x: x["diff"], reverse=True)
        for c_res in comps[:3]:
            grp_ctrl = _is_controllable(c_res["group_col"])
            if is_match_ctx:
                detail_line = (
                    f"In {c_res['best_group']}, {pos_label} wins {c_res['best_val']} of the time, "
                    f"compared to {c_res['worst_val']} in {c_res['worst_group']}."
                )
                next_line = (
                    f"Look closely at what gives {pos_label} the edge in {c_res['best_group']} vs {c_res['worst_group']}."
                )
            else:
                detail_line = c_res["sentence"]
                next_line = (
                    f"See what helps {c_res['best_group']} outperform and test it in {c_res['worst_group']}."
                    if grp_ctrl
                    else f"Plan ahead around higher {target_label} in {c_res['best_group']} vs {c_res['worst_group']}."
                )
            strategic_recs.append(
                {
                    "Priority": "High" if c_res == comps[0] else "Medium",
                    "Category": c_res["group_label"],
                    "Target_Segment": f"{c_res['best_group']} vs {c_res['worst_group']}",
                    "Top_Driver": c_res["group_label"],
                    "Driver_Weight_Pct": 0.0,
                    "Records_Impacted": c_res["count_total"],
                    "Expected_Impact_Value": round(c_res["diff"], 2),
                    "Expected_Impact": f"{c_res['best_val']} vs {c_res['worst_val']}",
                    "Headline": f"{c_res['best_group']} Leads {c_res['worst_group']}",
                    "Detail": detail_line,
                    "Next_Step": next_line,
                    "Action_Title": f"{c_res['best_group']} Leads {c_res['worst_group']}",
                    "Action_Text": f"{detail_line} {next_line}",
                    "Confidence_Score": 84.0,
                }
            )
        if comps and ml_result.problem_type == "regression" and (not num_drivers or (lead_driver and lead_driver["feature"] in cat_cols)):
            best_c = comps[0]
            summary_takeaway = (
                f"{target_label} averages {_fmt_num(float(np.mean(y_vals)), is_curr)} across {n:,} records, "
                f"and {best_c['sentence'][0].lower() + best_c['sentence'][1:]}"
            )

        # Forecast trend card (safe planning language!)
        if ml_result.has_forecast and ml_result.forecast_summary:
            fc = ml_result.forecast_summary
            growth = float(fc["forecast_growth_pct"])
            trend_word = "Surge" if growth >= 5 else ("Drop" if growth <= -5 else ("Rise" if growth > 0 else "Dip"))
            strategic_recs.insert(
                0,
                {
                    "Priority": "High" if abs(growth) >= 8.0 else "Medium",
                    "Category": "Trend Outlook",
                    "Target_Segment": f"Next {fc['horizon_periods']} {fc['frequency']} Periods",
                    "Top_Driver": "Future Trend",
                    "Driver_Weight_Pct": 0.0,
                    "Records_Impacted": n,
                    "Expected_Impact_Value": round(abs(growth), 1),
                    "Expected_Impact": f"{growth:+.1f}% expected",
                    "Headline": f"Expected {target_label} {trend_word} ({growth:+.1f}%)",
                    "Detail": f"Projected average {_fmt_num(fc['forecast_period_avg'], is_curr)} vs {_fmt_num(fc['recent_period_avg'], is_curr)} recently.",
                    "Next_Step": f"Plan ahead for the next {fc['horizon_periods']} {fc['frequency'].lower()} periods.",
                    "Action_Title": f"Expected {target_label} {trend_word}",
                    "Action_Text": (
                        f"Plan ahead for a projected {growth:+.1f}% change in {target_label} "
                        f"over the next {fc['horizon_periods']} {fc['frequency'].lower()} periods "
                        f"(expected {_fmt_num(fc['forecast_period_avg'], is_curr)} vs {_fmt_num(fc['recent_period_avg'], is_curr)} recently)."
                    ),
                    "Confidence_Score": round(min(95.0, max(60.0, 100.0 - float(fc["models_evaluated"][0]["mape"]))), 1),
                },
            )

    # Deduplicate, cap, and assign IDs
    prio_rank = {"High": 0, "Medium": 1, "Low": 2}
    seen: set[tuple[str, str]] = set()
    deduped: list[dict[str, Any]] = []
    for rec in strategic_recs:
        key = (rec["Action_Title"], rec["Target_Segment"])
        if key not in seen:
            seen.add(key)
            deduped.append(rec)
    deduped.sort(key=lambda r: (prio_rank.get(r["Priority"], 9), -float(r["Expected_Impact_Value"])))
    final_recs = deduped[:max_strategic]
    for idx, rec in enumerate(final_recs, start=1):
        rec["Prescription_ID"] = f"ACT-{idx:02d}"

    priority_counts = {
        "High": sum(1 for p in priority_tiers if p == "High"),
        "Medium": sum(1 for p in priority_tiers if p == "Medium"),
        "Low": sum(1 for p in priority_tiers if p == "Low"),
    }
    category_counts: dict[str, int] = {}
    for c in row_categories:
        category_counts[c] = category_counts.get(c, 0) + 1

    # Final Layman Check pass: rewrite any stray raw snake_case names, banned jargon, and swap ₹/€/$ symbol
    raw_cols = list(df.columns)
    def _polish(txt: str) -> str:
        out = layman_check_sentence(txt, known_raw_cols=raw_cols, domain_id=domain_id)
        out = _fix_unit_casing(out)
        if is_curr and curr_sym != "$":
            out = out.replace("$", curr_sym)
        return out

    row_prescriptions = [_polish(s) for s in row_prescriptions]
    summary_takeaway = _polish(summary_takeaway)
    for rec in final_recs:
        for field_k in ("Headline", "Detail", "Next_Step", "Action_Title", "Action_Text", "Expected_Impact"):
            if rec.get(field_k):
                if field_k in ("Headline", "Action_Title", "Expected_Impact"):
                    val_s = str(rec[field_k]).replace("$", curr_sym) if (is_curr and curr_sym != "$") else str(rec[field_k])
                    rec[field_k] = _fix_unit_casing(re.sub(r"([₹$€£¥])-", r"-\1", val_s).strip())
                else:
                    rec[field_k] = _polish(str(rec[field_k]))

    # Compute dynamic target distribution slices for the Overview Donut Chart
    target_distribution = compute_target_distribution(
        df=df,
        target_col=target,
        problem_type=ml_result.problem_type,
        class_label_map=(outcome_meta or {}).get("class_label_map"),
        max_slices=6,
    )

    # Compute Grouped Action Cards for the Action Plan tab
    group_column, grouped_actions = _build_grouped_actions(
        df=df,
        target_col=target,
        target_label=target_label,
        problem_type=ml_result.problem_type,
        ml_result=ml_result,
        priority_tiers=priority_tiers,
        top_drivers=top_drivers,
        outcome_meta=outcome_meta,
        target_unit=target_unit,
        cat_cols=cat_cols,
        domain_id=domain_id,
    )
    for gc in grouped_actions:
        gc["summary_headline"] = _polish(gc["summary_headline"])
        gc["group_action"] = _polish(gc["group_action"])

    return PrescriptiveResult(
        priority_tiers=priority_tiers,
        row_prescriptions=row_prescriptions,
        row_categories=row_categories,
        dim_prescriptions=final_recs,
        priority_counts=priority_counts,
        category_counts=category_counts,
        summary_takeaway=summary_takeaway,
        rating_view=rating_view,
        display_item_col=display_item_col,
        outcome_meta=outcome_meta,
        domain_info=domain_info,
        target_unit=target_unit,
        target_distribution=target_distribution,
        grouped_actions=grouped_actions,
        group_column=group_column,
        display_mode=display_mode,
        multiclass_summary=multiclass_summary,
    )
