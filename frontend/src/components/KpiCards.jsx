import React from 'react';
import {
  AlertOctagon,
  ArrowDownRight,
  ArrowUpRight,
  ShieldCheck,
  Star,
  Target,
  TrendingUp,
} from 'lucide-react';
import { humanizeLabel } from '../utils/formatLabel';

function isCurrencyName(name = '') {
  const l = name.toLowerCase();
  return ['revenue', 'sales', 'profit', 'cost', 'charge', 'spend', 'price', 'mrr', 'arr', 'amount', 'gmv', 'income', 'salary'].some((k) =>
    l.includes(k)
  );
}

function formatMetric(value, targetCol, problemType) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const num = Number(value);
  if (String(problemType).toLowerCase() === 'classification') {
    return `${(num * 100).toFixed(1)}%`;
  }
  const curr = isCurrencyName(targetCol);
  const abs = Math.abs(num);
  let body = num.toLocaleString(undefined, { maximumFractionDigits: abs >= 100 ? 0 : 2 });
  if (abs >= 1_000_000) body = `${(num / 1_000_000).toFixed(2)}M`;
  else if (abs >= 10_000) body = `${(num / 1_000).toFixed(1)}K`;
  return curr ? `$${body}` : body;
}

export default function KpiCards({ ml, prescriptive, kpiSummary, ratingView }) {
  const problemType = kpiSummary?.problem_type || ml.problem_type;
  const targetCol = kpiSummary?.target_kpi || ml.target_column;
  const targetLabel = humanizeLabel(targetCol);
  const isRating = Boolean(ratingView?.is_rating);

  const baselineVal =
    isRating
      ? ratingView.avg_rating
      : (kpiSummary?.baseline_kpi ??
        (ml.has_forecast && ml.forecast_summary ? ml.forecast_summary.recent_period_avg : ml.baseline_kpi));
  const forecastedVal =
    kpiSummary?.forecasted_kpi ??
    (ml.has_forecast && ml.forecast_summary ? ml.forecast_summary.forecast_period_avg : ml.predicted_kpi);
  const uplift = Number(kpiSummary?.uplift_pct ?? ml.uplift_pct ?? 0);
  const isPositive = uplift >= 0;

  const totalCount = Number(
    kpiSummary?.total_records ??
      ((prescriptive.priority_counts?.High || 0) +
        (prescriptive.priority_counts?.Medium || 0) +
        (prescriptive.priority_counts?.Low || 0))
  );
  const urgentCount = isRating
    ? Number(ratingView.low_rating_count ?? (prescriptive.priority_counts?.High || 0))
    : Number(kpiSummary?.high_priority_count ?? prescriptive.priority_counts?.High ?? 0);

  // Never show a negative or NaN reliability percentage!
  const rawPct = Number(kpiSummary?.confidence_pct ?? ml.confidence_pct ?? (ml.primary_metric_value || 0) * 100);
  const safePct = Number.isFinite(rawPct) ? Math.max(0, Math.min(100, rawPct)) : 0;
  const confStatus =
    kpiSummary?.confidence_status ||
    ml.confidence_status ||
    (totalCount < 40 || safePct < 20 ? 'early_pattern' : safePct >= 85 ? 'high' : safePct >= 65 ? 'good' : 'moderate');
  const isEarlyPattern = confStatus === 'early_pattern' || confStatus === 'low_sample' || confStatus === 'directional';

  const confBadgeLabel =
    kpiSummary?.confidence_label ||
    ml.confidence_label ||
    (totalCount < 40
      ? 'Early Pattern (Small Sample)'
      : isEarlyPattern
      ? 'Early Pattern'
      : safePct >= 85
      ? 'High Confidence'
      : safePct >= 65
      ? 'Good Confidence'
      : 'Moderate Confidence');

  const confNote =
    kpiSummary?.confidence_note ||
    ml.confidence_note ||
    (isEarlyPattern ? 'Add more rows for stronger predictions.' : `Based on ${totalCount.toLocaleString()} records`);

  const confBadgeCls =
    confStatus === 'high'
      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
      : confStatus === 'good'
      ? 'border-sky-500/30 bg-sky-500/10 text-sky-300'
      : 'border-amber-500/30 bg-amber-500/10 text-amber-300';

  const cards = [
    {
      label: 'Current Average',
      value: isRating ? `${Number(baselineVal).toFixed(2)} / ${ratingView.scale_max || 5}` : formatMetric(baselineVal, targetCol, problemType),
      sub: isRating
        ? `Across ${ratingView.total_reviews} customer reviews`
        : ml.has_forecast && ml.forecast_summary
        ? `Recent ${ml.forecast_summary.frequency.toLowerCase()} pace`
        : `Average ${targetLabel}`,
      icon: isRating ? Star : Target,
      iconCls: isRating
        ? 'bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/25'
        : 'bg-[#17201D] text-[#94A3B8] ring-1 ring-[#1F2E29]',
    },
    {
      label: isRating ? '5-Star Share' : 'Expected Next Period',
      value: isRating
        ? `${Math.round(((ratingView.rating_distribution?.find((d) => d.rating === 5)?.count || 0) / Math.max(ratingView.total_reviews || 1, 1)) * 100)}%`
        : formatMetric(forecastedVal, targetCol, problemType),
      sub: isRating
        ? `${ratingView.rating_distribution?.find((d) => d.rating === 5)?.count || 0} of ${ratingView.total_reviews} reviews`
        : ml.has_forecast && ml.forecast_summary
        ? `Over next ${ml.forecast_summary.horizon_periods} periods`
        : 'Based on current patterns',
      icon: isRating ? Star : TrendingUp,
      iconCls: 'bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/25',
    },
    {
      label: isRating ? 'Positive Rate (4–5★)' : 'Projected Change',
      value: isRating
        ? `${Math.round((((ratingView.rating_distribution?.filter((d) => d.rating >= 4).reduce((a, b) => a + b.count, 0)) || 0) / Math.max(ratingView.total_reviews || 1, 1)) * 100)}%`
        : `${uplift >= 0 ? '+' : ''}${uplift.toFixed(1)}%`,
      sub: isRating ? 'Happy customers' : isPositive ? 'Trending upward' : 'Softening — worth reviewing',
      icon: isPositive ? ArrowUpRight : ArrowDownRight,
      iconCls:
        isRating || isPositive
          ? 'bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/25'
          : 'bg-rose-500/15 text-rose-400 ring-1 ring-rose-500/25',
      valueCls: isRating || isPositive ? 'text-emerald-400' : 'text-rose-400',
    },
    {
      label: isRating ? 'Low Ratings to Fix' : 'Urgent Items',
      value: urgentCount.toLocaleString(),
      sub: isRating
        ? 'Reviews rated 3★ or lower'
        : `${totalCount > 0 ? Math.round((urgentCount / totalCount) * 100) : 0}% of ${totalCount.toLocaleString()} records`,
      icon: AlertOctagon,
      iconCls: 'bg-rose-500/15 text-rose-400 ring-1 ring-rose-500/25',
      valueCls: urgentCount > 0 ? 'text-rose-400' : 'text-emerald-400',
    },
    {
      label: 'Reliability',
      value: isEarlyPattern ? null : `${safePct.toFixed(1)}% Reliable`,
      badge: { label: confBadgeLabel, cls: confBadgeCls },
      sub: confNote,
      icon: ShieldCheck,
      iconCls: isEarlyPattern
        ? 'bg-amber-500/15 text-amber-400 ring-1 ring-amber-500/25'
        : 'bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/25',
      isDirectional: isEarlyPattern,
    },
  ];

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {cards.map((c) => {
        const Icon = c.icon;
        return (
          <div
            key={c.label}
            className="flex flex-col justify-between rounded-2xl border border-[#1F2E29] bg-[#121816] p-5 transition hover:border-emerald-500/35"
          >
            <div className="flex items-start justify-between gap-2">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-[#94A3B8]">
                {c.label}
              </p>
              <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${c.iconCls}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>

            {c.isDirectional ? (
              <div className="mt-3">
                <span className={`inline-flex rounded-lg border px-2.5 py-1 text-xs font-bold leading-tight ${c.badge.cls}`}>
                  {c.badge.label}
                </span>
                <p className="mt-2 text-[11px] leading-snug text-[#94A3B8]">{c.sub}</p>
              </div>
            ) : (
              <div>
                <p className={`mt-3 text-2xl font-extrabold tracking-tight ${c.valueCls || 'text-[#F8FAFC]'}`}>
                  {c.value}
                </p>
                <div className="mt-1.5 flex items-center gap-2">
                  {c.badge ? (
                    <span className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-bold ${c.badge.cls}`}>
                      {c.badge.label}
                    </span>
                  ) : (
                    <p className="truncate text-xs text-[#94A3B8]" title={c.sub}>
                      {c.sub}
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
