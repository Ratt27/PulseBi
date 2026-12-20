"""Universal, domain-agnostic Plain-English Insight Generator (Patterns A–D + 1-sentence Takeaway)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from backend.ml_engine import MLResult
from backend.profiler import ProfileResult, humanize_column_name


NON_ACTIONABLE_DRIVER_RE = re.compile(
    r"(years?_?ago|time_?ago|months?_?ago|days?_?ago|weeks?_?ago|posted_?ago|^age_?of|review_?id|feedback_?id|comment_?id|^id$|_id$|^date$|^timestamp$|^time$|calendar_)",
    re.IGNORECASE,
)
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


def humanize_col(name: str) -> str:
    return humanize_column_name(name)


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
    abs_v = abs(val)
    prefix = "$" if is_curr else ""
    if abs_v >= 1_000_000:
        return f"{prefix}{val / 1_000_000:,.2f}M"
    if abs_v >= 10_000:
        return f"{prefix}{val / 1_000:,.1f}K"
    if abs_v >= 100:
        return f"{prefix}{val:,.0f}"
    return f"{prefix}{val:,.2f}".rstrip("0").rstrip(".")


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
    """Pattern D: Safe Action vs. Observation language."""
    d_label = humanize_col(col_name)
    if _is_controllable(col_name):
        if direction == "negative":
            return f"Lower {d_label} to help improve {target_label}."
        if direction == "positive":
            return f"Improve or support {d_label} to help lift {target_label}."
        return f"Review {d_label} to see where quick improvements fit best."
    # Uncontrollable factor: observation / planning language ONLY
    if direction == "positive":
        return f"Watch {d_label} as an early clue and plan ahead when {d_label} is high."
    if direction == "negative":
        return f"Watch {d_label} as an early clue and plan ahead when {d_label} is low."
    return f"Watch {d_label} as an early clue when planning ahead for {target_label}."


def _pattern_a_sentence(col_name: str, corr: float, target_label: str) -> str:
    """Pattern A: Numeric Trend (actual correlation direction)."""
    d_label = humanize_col(col_name)
    if corr >= 0.05:
        return f"Higher {d_label} is usually linked to higher {target_label}."
    if corr <= -0.05:
        return f"Higher {d_label} is usually linked to lower {target_label}."
    return f"{d_label} moves closely with {target_label} across your records."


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
            hints.append((humanize_col(col), "high" if p_m > n_m else "low"))
        if len(hints) == 2:
            break
    if len(hints) == 2:
        (f1, l1), (f2, l2) = hints
        if l1 == l2:
            return f"When {f1} and {f2} are {l1}, the result is usually {pos_label} for {target_label}."
        return f"When {f1} is {l1} and {f2} is {l2}, the result is usually {pos_label} for {target_label}."
    if len(hints) == 1:
        f1, l1 = hints[0]
        return f"When {f1} is {l1}, the result is usually {pos_label} for {target_label}."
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

    def to_dict(self) -> dict[str, Any]:
        return {
            "dim_prescriptions": self.dim_prescriptions,
            "priority_counts": self.priority_counts,
            "category_counts": self.category_counts,
            "summary_takeaway": self.summary_takeaway,
            "rating_view": self.rating_view,
        }


def generate_prescriptions(
    profile: ProfileResult,
    ml_result: MLResult,
    max_strategic: int = 8,
) -> PrescriptiveResult:
    """Apply universal Patterns A–D to produce plain-English takeaways, row notes, and top insights."""
    df = profile.cleaned_df.copy()
    target = profile.selected_target
    target_label = humanize_col(target)
    is_curr = _is_currency_col(target)
    pos_label = _friendly_outcome(ml_result.positive_class)
    n = len(df)

    text_cols = _detect_text_columns(df)
    primary_text_col = text_cols[0] if text_cols else None
    sentiment_col = _detect_sentiment_col(df)
    source_col = _detect_source_col(df, text_cols)
    is_rating = _is_rating_target(df, target)
    context_set = set(profile.context_columns) | set(profile.id_columns) | set(text_cols)

    top_drivers = [
        f for f in ml_result.feature_importance
        if f["feature"] not in context_set and not NON_ACTIONABLE_DRIVER_RE.search(f["feature"])
    ]
    lead_driver = top_drivers[0] if top_drivers else None
    num_drivers = [
        d for d in top_drivers if d.get("is_numeric") and d["feature"] in df.columns
    ]
    cat_cols = [
        c for c in profile.categorical_columns
        if c != target and c not in context_set and not NON_ACTIONABLE_DRIVER_RE.search(c)
        and 2 <= int(df[c].nunique()) <= 12
    ]

    priority_tiers: list[str] = []
    row_prescriptions: list[str] = []
    row_categories: list[str] = []
    strategic_recs: list[dict[str, Any]] = []
    rating_view: dict[str, Any] | None = None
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
        if ml_result.problem_type == "classification" and ml_result.prediction_probas is not None:
            y_vals = ml_result.prediction_probas
            is_binary_rate = True
            avg_rate = float(np.mean((y_vals >= 0.5).astype(float)))
            primary_seg = cat_cols[0] if cat_cols else None

            for i in range(n):
                p = float(y_vals[i])
                seg_txt = f"{df[primary_seg].iloc[i]}: " if primary_seg else ""
                top_d = num_drivers[0] if num_drivers else lead_driver
                if top_d:
                    d_lbl = humanize_col(top_d["feature"])
                    d_dir = top_d.get("direction", "neutral")
                    tip = _guidance_sentence(top_d["feature"], d_dir, target_label)
                else:
                    d_lbl = target_label
                    tip = f"Watch how {target_label} trends over time."

                if p >= 0.65:
                    priority_tiers.append("High")
                    row_categories.append(d_lbl)
                    row_prescriptions.append(f"{seg_txt}Likely {pos_label} for {target_label} ({p*100:.0f}%). {tip}")
                elif p >= 0.35:
                    priority_tiers.append("Medium")
                    row_categories.append(d_lbl)
                    row_prescriptions.append(f"{seg_txt}Mixed chance of {pos_label} ({p*100:.0f}%) — watch {d_lbl} closely.")
                else:
                    priority_tiers.append("Low")
                    row_categories.append("Steady")
                    neg_lbl = "No" if pos_label == "Yes" else f"not {pos_label}"
                    row_prescriptions.append(f"{seg_txt}Likely {neg_lbl} for {target_label} ({p*100:.0f}% chance of {pos_label}).")

            # Yes/No natural pattern card
            yn_sentence = _yes_no_pattern(df, (y_vals >= 0.5).astype(float), top_drivers, target_label, pos_label)
            if yn_sentence:
                strategic_recs.append(
                    {
                        "Priority": "High",
                        "Category": "Key Pattern",
                        "Target_Segment": target_label,
                        "Top_Driver": humanize_col(lead_driver["feature"]) if lead_driver else target_label,
                        "Driver_Weight_Pct": round(float(lead_driver["importance_pct"]), 1) if lead_driver else 0.0,
                        "Records_Impacted": int((y_vals >= 0.5).sum()),
                        "Expected_Impact_Value": round(avg_rate * 100.0, 1),
                        "Expected_Impact": f"{avg_rate*100:.0f}% {pos_label} across {n:,} records",
                        "Headline": f"When {target_label} Turns {pos_label}",
                        "Detail": yn_sentence,
                        "Next_Step": _guidance_sentence(lead_driver["feature"], lead_driver.get("direction", "neutral"), target_label) if lead_driver else f"Plan ahead for {pos_label} outcomes.",
                        "Action_Title": f"When {target_label} Turns {pos_label}",
                        "Action_Text": yn_sentence,
                        "Confidence_Score": round(min(96.0, max(55.0, max(0.0, float(ml_result.primary_metric_value) * 100.0))), 1),
                    }
                )
            summary_takeaway = (
                f"{target_label} is {pos_label} in {avg_rate*100:.0f}% of {n:,} records"
                + (f" — {yn_sentence[0].lower() + yn_sentence[1:]}" if yn_sentence else ".")
            )

        elif ml_result.problem_type == "regression":
            y_vals = pd.to_numeric(df[target], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            preds = np.asarray(ml_result.predictions, dtype=float)
            deltas = preds - y_vals
            abs_gap = np.abs(deltas)
            p80 = float(np.quantile(abs_gap, 0.78)) if n >= 5 else float(np.max(abs_gap))
            p50 = float(np.quantile(abs_gap, 0.45)) if n >= 5 else p80 * 0.5
            is_binary_rate = False
            primary_seg = cat_cols[0] if cat_cols else None

            for i in range(n):
                d = float(deltas[i])
                seg_txt = f"In {df[primary_seg].iloc[i]}, " if primary_seg else ""
                top_d = num_drivers[0] if num_drivers else lead_driver
                d_lbl = humanize_col(top_d["feature"]) if top_d else target_label
                if abs(d) >= p80 and p80 > 0:
                    priority_tiers.append("High")
                    row_categories.append(d_lbl)
                    word = "below" if d > 0 else "above"
                    guide = _guidance_sentence(top_d["feature"], top_d.get("direction", "neutral"), target_label) if top_d else ""
                    row_prescriptions.append(f"{seg_txt}{target_label} is {_fmt_num(abs(d), is_curr)} {word} expected. {guide}".strip())
                elif abs(d) >= p50 and p50 > 0:
                    priority_tiers.append("Medium")
                    row_categories.append(d_lbl)
                    word = "below" if d > 0 else "above"
                    row_prescriptions.append(f"{seg_txt}{target_label} is {_fmt_num(abs(d), is_curr)} {word} typical — keep watching {d_lbl}.")
                else:
                    priority_tiers.append("Low")
                    row_categories.append("Steady")
                    row_prescriptions.append(f"{seg_txt}{target_label} is close to typical levels.")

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

        # --- Pattern A cards: Numeric Trends (actual correlation direction!) ---
        for rank_idx, drv in enumerate(num_drivers[:3]):
            pct = float(drv["importance_pct"])
            if rank_idx > 0 and pct < 2.0:
                continue
            col = drv["feature"]
            corr = float(drv.get("correlation", 0.0))
            trend_line = _pattern_a_sentence(col, corr, target_label)
            guide_line = _guidance_sentence(col, drv.get("direction", "neutral"), target_label)
            d_lbl = humanize_col(col)
            verb_word = "Lifts" if corr >= 0.05 else ("Lowers" if corr <= -0.05 else "Shapes")
            strategic_recs.append(
                {
                    "Priority": "High" if pct >= 20 else "Medium",
                    "Category": d_lbl,
                    "Target_Segment": "Trend Pattern",
                    "Top_Driver": d_lbl,
                    "Driver_Weight_Pct": round(pct, 1),
                    "Records_Impacted": n,
                    "Expected_Impact_Value": round(pct, 1),
                    "Expected_Impact": f"{pct:.1f}% influence",
                    "Headline": f"{d_lbl} {verb_word} {target_label}",
                    "Detail": trend_line,
                    "Next_Step": guide_line,
                    "Action_Title": f"{d_lbl} {verb_word} {target_label}",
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
        for c_col in cat_cols[:3]:
            c_res = _pattern_b_comparison(df, c_col, y_vals, target_label, is_curr, is_binary_rate=is_binary_rate)
            if c_res:
                comps.append(c_res)
        comps.sort(key=lambda x: x["diff"], reverse=True)
        for c_res in comps[:3]:
            grp_ctrl = _is_controllable(c_res["group_col"])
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
                    "Detail": c_res["sentence"],
                    "Next_Step": next_line,
                    "Action_Title": f"{c_res['best_group']} Leads {c_res['worst_group']}",
                    "Action_Text": f"{c_res['sentence']} {next_line}",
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

    return PrescriptiveResult(
        priority_tiers=priority_tiers,
        row_prescriptions=row_prescriptions,
        row_categories=row_categories,
        dim_prescriptions=final_recs,
        priority_counts=priority_counts,
        category_counts=category_counts,
        summary_takeaway=summary_takeaway,
        rating_view=rating_view,
    )
