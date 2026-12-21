import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Check,
  Loader2,
  ShieldCheck,
  Star,
  TrendingUp,
  Zap,
} from 'lucide-react';
import { useCountUp } from '../utils/useCountUp';
import OverviewDonutRow from './OverviewDonutRow';
import {
  formatCallBadge,
  formatRowItemLabel,
  formatSignedDelta,
  formatTargetClassValue,
  humanizeLabel,
  isCurrencyColumn,
  pickDisplayItemCol,
} from '../utils/formatLabel';

const STATUS_LABEL = { High: 'Urgent', Medium: 'Watch', Low: 'On Track' };
const TABS = [
  { id: 'All', label: 'All' },
  { id: 'High', label: 'Urgent' },
  { id: 'Medium', label: 'Watch' },
  { id: 'Low', label: 'On Track' },
];

function isCurrencyName(name = '') {
  const l = name.toLowerCase();
  return ['revenue', 'sales', 'profit', 'cost', 'charge', 'spend', 'price', 'mrr', 'arr', 'amount', 'gmv', 'income', 'salary'].some((k) =>
    l.includes(k)
  );
}

function fmtHeroNum(val, isCurr, isPct, isRating, currSym = '$') {
  if (!Number.isFinite(val)) return '—';
  if (isRating) return `${val.toFixed(2)}`;
  if (isPct) return `${(val * 100).toFixed(1)}%`;
  const abs = Math.abs(val);
  const sign = val < 0 ? '-' : '';
  let body = abs.toLocaleString(undefined, { maximumFractionDigits: abs >= 100 ? 0 : 1 });
  if (abs >= 1_000_000) body = `${(abs / 1_000_000).toFixed(2)}M`;
  else if (abs >= 10_000) body = `${(abs / 1_000).toFixed(1)}K`;
  return isCurr ? `${sign}${currSym}${body}` : `${sign}${body}`;
}

function fmtShort(val, isCurr, currSym = '$') {
  if (!Number.isFinite(val)) return '—';
  const abs = Math.abs(val);
  const sign = val < 0 ? '-' : '';
  let body = abs.toLocaleString(undefined, { maximumFractionDigits: abs >= 100 ? 0 : 1 });
  if (abs >= 1_000_000) body = `${(abs / 1_000_000).toFixed(1)}M`;
  else if (abs >= 10_000) body = `${(abs / 1_000).toFixed(1)}K`;
  return isCurr ? `${sign}${currSym}${body}` : `${sign}${body}`;
}

export default function HaldenOverview({
  ml,
  prescriptive,
  kpiSummary,
  dimPrescriptions,
  ratingView,
  factForecast,
  factRows,
  targetCol,
  displayItemCol,
  outcomeMeta,
  domainInfo,
  targetUnit,
  targetDistribution,
  activeFilter,
  onSelectFilter,
  onOpenActions,
  onOpenDetail,
  resolvedIds,
  onMarkDone,
  onDismissAction,
  stripReviewed,
  onStripReviewDone,
  stripDismissed,
  onStripDismiss,
  badgeBumpKey,
  animKey,
}) {
  const isRating = Boolean(ratingView?.is_rating);
  const problemType = String(kpiSummary?.problem_type || ml.problem_type || '').toLowerCase();
  const isCurr = !isRating && (targetUnit ? targetUnit.unit_type === 'currency' : isCurrencyColumn(targetCol));
  const currSym = targetUnit?.currency_symbol || '$';
  const unitObj = targetUnit || (isCurr ? { unit_type: 'currency', currency_symbol: '$', decimals: 2 } : null);
  const isMulticlass = Boolean(outcomeMeta?.is_multiclass);
  const isBinary01 = Boolean(outcomeMeta?.is_binary_zero_one);
  const isPct = !isRating && problemType === 'classification';

  const baseTarget = isRating
    ? Number(ratingView.avg_rating || 0)
    : Number(kpiSummary?.baseline_kpi ?? ml.baseline_kpi ?? 0);
  const nextTarget = isRating
    ? Number(ratingView.rating_distribution?.find((d) => d.rating === 5)?.count || 0)
    : Number(kpiSummary?.forecasted_kpi ?? ml.predicted_kpi ?? 0);
  const uplift = Number(kpiSummary?.uplift_pct ?? ml.uplift_pct ?? 0);
  const urgentCount = isRating
    ? Number(ratingView.low_rating_count ?? 0)
    : Number(kpiSummary?.high_priority_count ?? prescriptive?.priority_counts?.High ?? 0);
  const totalCount = Number(kpiSummary?.total_records ?? 0);

  const confTier =
    kpiSummary?.confidence_tier ||
    ml.confidence_tier ||
    (totalCount < 40 ? 'Early Pattern' : Number(kpiSummary?.confidence_pct || 0) >= 80 ? 'High' : 'Medium');
  const confTooltip = kpiSummary?.confidence_note || ml.confidence_note || `Based on ${totalCount.toLocaleString()} rows.`;

  const animHero = useCountUp(baseTarget, 880, animKey);

  // Dense bar chart data (rounded 3px bars, dashed grid, saffron current bar, outlined forecast bars)
  const bars = useMemo(() => {
    if (factForecast && factForecast.length >= 6) {
      const actuals = factForecast.filter((r) => r.Actual_Value !== null && r.Actual_Value !== undefined).slice(-18);
      const forecasts = factForecast.filter((r) => r.Forecast_Value !== null && r.Forecast_Value !== undefined).slice(0, 6);
      const mapped = [
        ...actuals.map((r, i) => ({
          label: String(r.Period_Date || '').slice(0, 7),
          value: Number(r.Actual_Value || 0),
          isCurrent: i === actuals.length - 1,
          isForecast: false,
        })),
        ...forecasts.map((r) => ({
          label: String(r.Period_Date || '').slice(0, 7),
          value: Number(r.Forecast_Value || 0),
          isCurrent: false,
          isForecast: true,
        })),
      ];
      return mapped;
    }
    if (isRating && ratingView?.rating_distribution) {
      const dist = [...ratingView.rating_distribution].reverse();
      const maxVal = Math.max(...dist.map((d) => d.count), 1);
      return dist.map((d) => ({
        label: d.stars,
        value: d.count,
        isCurrent: d.count === maxVal,
        isForecast: false,
      }));
    }
    // Fallback: dense spread from top feature drivers or sample target distribution
    const drivers = (ml.feature_importance || []).slice(0, 12);
    if (drivers.length >= 2) {
      return drivers.map((d, i) => ({
        label: humanizeLabel(d.feature),
        value: Number(d.importance_pct || 0),
        isCurrent: i === 0,
        isForecast: false,
      }));
    }
    return [1, 2, 3].map((x) => ({ label: `Item ${x}`, value: baseTarget, isCurrent: x === 2, isForecast: false }));
  }, [factForecast, isRating, ratingView, ml, baseTarget]);

  const maxBar = useMemo(() => Math.max(...bars.map((b) => Math.abs(b.value)), 1), [bars]);

  // Clamped ink tooltip inside dense bar chart
  const chartBoxRef = useRef(null);
  const [hoveredBar, setHoveredBar] = useState(null); // { idx, x, y }

  // Bottom white insight strip morphing CTA (persisted by parent across tab nav)
  const allRecs = dimPrescriptions || prescriptive?.dim_prescriptions || [];
  const leadInsight = allRecs[0] || null;
  const [stripLoading, setStripLoading] = useState(false);

  const handleStripReview = () => {
    if (stripLoading || stripReviewed) return;
    setStripLoading(true);
    setTimeout(() => {
      setStripLoading(false);
      onStripReviewDone?.();
    }, 520);
  };
  const stripState = stripDismissed ? 'dismissed' : stripReviewed ? 'done' : stripLoading ? 'loading' : 'idle';

  // Needs Attention collapsible cards (top 3 unresolved)
  const [exitingIds, setExitingIds] = useState({});
  const unresolvedRecs = useMemo(
    () => allRecs.filter((r) => !resolvedIds?.has(r.Prescription_ID)),
    [allRecs, resolvedIds]
  );
  const visibleNeedsAttention = unresolvedRecs.slice(0, 3);

  const handleCardDone = (rec) => {
    if (exitingIds[rec.Prescription_ID]) return;
    setExitingIds((prev) => ({ ...prev, [rec.Prescription_ID]: 'done' }));
    setTimeout(() => {
      setExitingIds((prev) => ({ ...prev, [rec.Prescription_ID]: 'collapse' }));
    }, 260);
    setTimeout(() => {
      onMarkDone?.(rec);
      setExitingIds((prev) => {
        const copy = { ...prev };
        delete copy[rec.Prescription_ID];
        return copy;
      });
    }, 560);
  };

  const handleCardDismiss = (rec) => {
    if (exitingIds[rec.Prescription_ID]) return;
    setExitingIds((prev) => ({ ...prev, [rec.Prescription_ID]: 'collapse' }));
    setTimeout(() => {
      onDismissAction?.(rec);
      setExitingIds((prev) => {
        const copy = { ...prev };
        delete copy[rec.Prescription_ID];
        return copy;
      });
    }, 340);
  };

  // Bottom-Left Action Plan Breakdown Table (with sliding ink underline)
  const [tableTab, setTableTab] = useState(activeFilter || 'All');
  useEffect(() => {
    setTableTab(activeFilter || 'All');
  }, [activeFilter]);

  const contextCol = useMemo(() => {
    const sample = factRows?.[0];
    if (!sample) return null;
    return pickDisplayItemCol(Object.keys(sample), factRows, targetCol, displayItemCol);
  }, [factRows, targetCol, displayItemCol]);

  const tableRows = useMemo(() => {
    const base = (factRows || []).filter((r) => tableTab === 'All' || r.Priority_Tier === tableTab);
    return base.slice(0, 6);
  }, [factRows, tableTab]);

  return (
    <div className="space-y-4">
      {/* MAIN TOP CARD — Headline Metric & Dense Bar Chart + Bottom White Insight Strip */}
      <section className="halden-glass h-rise group relative overflow-hidden p-6" style={{ animationDelay: '210ms' }}>
        <div className="pointer-events-none absolute left-0 right-0 top-0 h-[3px] bg-gradient-to-r from-[#3B82F6] via-[#F4B43A] to-[#2A9D8F] opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
        <div className="grid gap-6 xl:grid-cols-12">
          {/* Left Column: Huge light-weight metric + delta chip + 3 hairline stat rows */}
          <div className="flex flex-col justify-between xl:col-span-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-[#DBEAFE] text-[#1D4ED8]">
                  <Activity className="h-3.5 w-3.5" />
                </span>
                <p className="halden-micro">
                  {isRating
                    ? 'Average Rating'
                    : ml.has_forecast && ml.forecast_summary
                    ? `Current ${ml.forecast_summary.frequency} Average · ${humanizeLabel(targetCol)}`
                    : `Current Average · ${humanizeLabel(targetCol)}`}
                </p>
                {domainInfo?.label && domainInfo.id !== 'general' && (
                  <span className="rounded-full bg-[#E0E7FF] px-2 py-0.5 text-[10px] font-semibold text-[#4338CA]">
                    {domainInfo.label}
                  </span>
                )}
              </div>
              <div className="mt-2 flex flex-wrap items-baseline gap-3">
                <span
                  className="halden-num text-[72px] leading-[0.95] text-[#111216] sm:text-[84px]"
                  style={{ fontWeight: 260, letterSpacing: '-0.06em' }}
                >
                  {fmtHeroNum(animHero, isCurr, isPct, isRating, currSym)}
                </span>
                {isRating && (
                  <span className="halden-num text-[22px] font-light text-[#8A8D94]">/ 5</span>
                )}
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center rounded-full bg-[#F4B43A] px-2.5 py-0.5 text-[11.5px] font-semibold text-[#111216] halden-num">
                  {isRating
                    ? `${Math.round(((ratingView.rating_distribution?.filter((d) => d.rating >= 4).reduce((a, b) => a + b.count, 0) || 0) / Math.max(ratingView.total_reviews || 1, 1)) * 100)}% positive`
                    : `${uplift >= 0 ? '+' : ''}${uplift.toFixed(1)}%`}
                </span>
                <span className="text-[12px] text-[#8A8D94]">
                  {isRating
                    ? `Across ${ratingView.total_reviews} customer reviews`
                    : ml.has_forecast && ml.forecast_summary
                    ? `Expected over next ${ml.forecast_summary.horizon_periods} ${ml.forecast_summary.frequency.toLowerCase()} periods`
                    : `Based on ${totalCount.toLocaleString()} records`}
                </span>
              </div>
            </div>

            {/* 3 Hairline-Separated Stat Rows with Tinted Semantic Icon Tiles */}
            <div className="mt-6 divide-y divide-[#111216]/[0.07] border-t border-[#111216]/[0.07]">
              <div className="flex items-center justify-between py-2.5 text-[12.5px]">
                <span className="flex items-center gap-2.5 text-[#3A3C42]">
                  <span className="flex h-7 w-7 items-center justify-center rounded-[10px] bg-[#D1FAE5] text-[#047857]">
                    <TrendingUp className="h-3.5 w-3.5" />
                  </span>
                  {isRating ? '5-Star Reviews' : 'Expected Next Period'}
                </span>
                <span className="halden-num font-semibold text-[#047857]">
                  {isRating ? nextTarget : fmtHeroNum(nextTarget, isCurr, isPct, false, currSym)}
                </span>
              </div>
              <div className="flex items-center justify-between py-2.5 text-[12.5px]">
                <span className="flex items-center gap-2.5 text-[#3A3C42]">
                  <span className="flex h-7 w-7 items-center justify-center rounded-[10px] bg-[#FFE4E6] text-[#BE123C]">
                    <AlertCircle className="h-3.5 w-3.5" />
                  </span>
                  {isRating ? 'Low Ratings to Fix' : 'Urgent Items'}
                </span>
                <span className={`halden-num font-semibold ${urgentCount > 0 ? 'text-[#BE123C]' : 'text-[#111216]'}`}>
                  {urgentCount.toLocaleString()}
                </span>
              </div>
              <div
                className="flex cursor-help items-center justify-between py-2.5 text-[12.5px]"
                title={confTooltip}
              >
                <span className="flex items-center gap-2.5 text-[#3A3C42]">
                  <span className="flex h-7 w-7 items-center justify-center rounded-[10px] bg-[#E0E7FF] text-[#4338CA]">
                    <ShieldCheck className="h-3.5 w-3.5" />
                  </span>
                  Reliability
                </span>
                <span className="inline-flex items-center gap-1.5 font-semibold text-[#4338CA]">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      confTier === 'High' ? 'bg-[#10B981]' : 'bg-[#F4B43A]'
                    }`}
                  />
                  {confTier}
                </span>
              </div>
            </div>
          </div>

          {/* Right Column: Legend + Open Action Plan + Dense Bar Chart */}
          <div className="flex flex-col justify-between xl:col-span-8 xl:border-l xl:border-[#111216]/[0.07] xl:pl-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-4 text-[11.5px] text-[#717684]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-[3px] bg-[#93C5FD]" /> Past / supporting
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-[3px] bg-[#F4B43A]" /> Current / key
                </span>
                {factForecast?.length > 0 && (
                  <span className="inline-flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-[3px] bg-[#2A9D8F]" /> Forecast
                  </span>
                )}
              </div>

              <button
                onClick={onOpenActions}
                className="inline-flex items-center gap-1.5 rounded-full border border-[#111216]/10 bg-white/60 px-3.5 py-1.5 text-[12px] font-medium text-[#3A3C42] transition hover:bg-white hover:text-[#111216]"
              >
                Open Action Plan
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>

            {/* Dense Rounded 3px Bar Chart with Dashed Grid & Clamped Ink Tooltip */}
            <div
              ref={chartBoxRef}
              onMouseLeave={() => setHoveredBar(null)}
              className="relative mt-5 flex h-[210px] w-full flex-col justify-end pb-6"
            >
              {/* Dashed grid lines */}
              {[0, 33, 66, 100].map((pct) => (
                <div
                  key={pct}
                  className="pointer-events-none absolute left-0 right-0 border-t border-dashed border-[#111216]/[0.08]"
                  style={{ bottom: `${24 + (pct / 100) * 168}px` }}
                />
              ))}

              {/* Bars */}
              <div className="relative z-10 flex h-[168px] items-end gap-[5px] sm:gap-[7px]">
                {bars.map((b, idx) => {
                  const hPct = Math.max(8, Math.round((Math.abs(b.value) / maxBar) * 100));
                  const isDim = hoveredBar !== null && hoveredBar.idx !== idx;
                  return (
                    <div
                      key={`${animKey}-bar-${idx}`}
                      className="flex h-full flex-1 cursor-pointer items-end justify-center"
                      onMouseEnter={(e) => {
                        const box = chartBoxRef.current?.getBoundingClientRect();
                        const rect = e.currentTarget.getBoundingClientRect();
                        if (!box) return;
                        const rawX = rect.left - box.left + rect.width / 2;
                        const clampedX = Math.max(58, Math.min(box.width - 58, rawX));
                        setHoveredBar({ idx, x: clampedX, y: 12 });
                      }}
                    >
                      <div
                        className="h-bar-wave w-full max-w-[30px] rounded-[3px] transition-opacity duration-200"
                        style={{
                          height: `${hPct}%`,
                          opacity: isDim ? 0.35 : 1,
                          animationDelay: `${180 + idx * 24}ms`,
                          background: b.isCurrent
                            ? '#F4B43A'
                            : b.isForecast
                            ? 'rgba(42, 157, 143, 0.72)'
                            : '#93C5FD',
                          border: b.isForecast ? '1.5px solid #2A9D8F' : 'none',
                        }}
                      />
                    </div>
                  );
                })}
              </div>

              {/* X-axis sparse labels */}
              <div className="pointer-events-none absolute bottom-0 left-0 right-0 flex justify-between text-[10px] text-[#8A8D94] halden-num">
                <span>{bars[0]?.label}</span>
                {bars.length > 4 && <span>{bars[Math.floor(bars.length / 2)]?.label}</span>}
                <span>{bars[bars.length - 1]?.label}</span>
              </div>

              {/* Gliding Clamped Ink Tooltip */}
              {hoveredBar !== null && bars[hoveredBar.idx] && (
                <div
                  className="pointer-events-none absolute z-20 -translate-x-1/2 rounded-xl bg-[#111216] px-3 py-1.5 text-center text-white shadow-lg"
                  style={{
                    left: `${hoveredBar.x}px`,
                    top: `${hoveredBar.y}px`,
                    transition: 'left 180ms cubic-bezier(0.16, 1, 0.3, 1)',
                  }}
                >
                  <p className="text-[10px] text-white/60">
                    {bars[hoveredBar.idx].label}{bars[hoveredBar.idx].isForecast ? ' · Forecast' : ''}
                  </p>
                  <p className="halden-num text-[12px] font-semibold text-white">
                    {fmtShort(bars[hoveredBar.idx].value, isCurr && !isRating && !(ml.feature_importance && !factForecast?.length), currSym)}
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Bottom White Insight Strip with Morphing CTA */}
        {leadInsight && stripState !== 'dismissed' && (
          <div
            className="mt-6 flex flex-wrap items-center justify-between gap-4 bg-white p-4 shadow-[0_0_0_1px_rgba(17,18,22,0.06)]"
            style={{ borderRadius: '16px' }}
          >
            <div className="flex min-w-0 flex-1 items-start gap-3.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px] bg-[#E0E7FF] text-[#4338CA]">
                <Zap className="h-4.5 w-4.5" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="pill-ai rounded-full px-2 py-0.5 text-[10px] font-semibold">Key Takeaway</span>
                  <p className="text-[13.5px] font-semibold text-[#111216]">
                    {leadInsight.Headline || leadInsight.Action_Title}
                    {stripState === 'done' && (
                      <span className="ml-2 text-[11px] font-medium text-[#047857]">· Reviewed</span>
                    )}
                  </p>
                </div>
                <p className="mt-0.5 text-[12.5px] text-[#3A3C42]">
                  {leadInsight.Detail || leadInsight.Action_Text}
                </p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-2">
              {stripState === 'idle' && (
                <button
                  onClick={() => onStripDismiss?.()}
                  className="rounded-full px-3.5 py-2 text-[12px] font-medium text-[#8A8D94] transition hover:bg-[#F1F2F3] hover:text-[#111216]"
                >
                  Dismiss
                </button>
              )}

              <button
                onClick={handleStripReview}
                disabled={stripState !== 'idle'}
                className="flex h-[38px] items-center justify-center rounded-full text-[12.5px] font-semibold transition-all"
                style={{
                  width: stripState === 'loading' ? '38px' : stripState === 'done' ? '124px' : '136px',
                  background: stripState === 'done' ? '#F4B43A' : '#111216',
                  color: stripState === 'done' ? '#111216' : '#FFFFFF',
                  transitionDuration: '380ms',
                  transitionTimingFunction: 'cubic-bezier(0.34, 1.56, 0.64, 1)',
                }}
              >
                {stripState === 'loading' ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : stripState === 'done' ? (
                  <span className="inline-flex items-center gap-1">
                    <Check className="h-3.5 w-3.5 stroke-[2.5]" />
                    Reviewed
                  </span>
                ) : (
                  'Mark reviewed'
                )}
              </button>
            </div>
          </div>
        )}
      </section>

      {/* BALANCED 2-DONUT VISUAL ROW: Target / Outcome Split + Priority / Action Split */}
      <OverviewDonutRow
        targetCol={targetCol}
        targetDistribution={targetDistribution}
        outcomeMeta={outcomeMeta}
        priorityCounts={prescriptive?.priority_counts}
        onSelectFilter={(tier) => {
          setTableTab(tier);
          onSelectFilter?.(tier);
        }}
      />

      {/* BOTTOM GRID: Breakdown Table (Left) + Needs Attention (Right) */}
      <div className="grid gap-4 xl:grid-cols-12">
        {/* Bottom-Left: Action Plan / Breakdown Table */}
        <section className="halden-glass h-rise overflow-hidden xl:col-span-7" style={{ animationDelay: '300ms' }}>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#111216]/[0.07] px-6 pt-5">
            <h2 className="pb-3.5 text-[15px] font-semibold text-[#111216]">Breakdown</h2>
            <div className="flex items-center gap-5">
              {TABS.map((t) => {
                const isAct = tableTab === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => {
                      setTableTab(t.id);
                      onSelectFilter?.(t.id);
                    }}
                    className={`relative pb-3.5 text-[12.5px] transition-colors ${
                      isAct ? 'font-semibold text-[#111216]' : 'font-medium text-[#8A8D94] hover:text-[#111216]'
                    }`}
                  >
                    {t.label}
                    {isAct && (
                      <span className="h-fade-in absolute bottom-0 left-0 right-0 h-[2px] rounded-full bg-[#111216]" />
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-[#111216]/[0.06] text-[10.5px] uppercase tracking-[0.1em] text-[#8A8D94]">
                  <th className="px-6 py-3 font-semibold">Item</th>
                  <th className="px-3 py-3 font-semibold">Trend / Impact</th>
                  <th className="px-3 py-3 text-right font-semibold">Value</th>
                  <th className="px-6 py-3 text-right font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#111216]/[0.06]">
                {tableRows.map((row, idx) => {
                  const prio = row.Priority_Tier || 'Low';
                  const actual = Number(row[targetCol]);
                  const expected = Number(row.Predicted_Target);
                  const rowConf = typeof row.Predicted_Confidence === 'number'
                    ? row.Predicted_Confidence
                    : (isPct && Number.isFinite(expected) ? expected : null);
                  const ratio = isPct && rowConf !== null
                    ? Math.min(100, Math.max(8, Math.round(rowConf * 100)))
                    : Number.isFinite(actual) && Number.isFinite(expected) && expected !== 0
                    ? Math.min(100, Math.max(15, (Math.abs(actual) / Math.abs(expected)) * 70))
                    : 50;
                  const title = formatRowItemLabel(row, idx, contextCol);
                  const isMcMatch = isMulticlass
                    ? String(row[targetCol] ?? '').trim().toLowerCase() === String(row.Predicted_Target ?? '').trim().toLowerCase()
                    : true;
                  const callMeta = isPct && !isMulticlass ? formatCallBadge(row.Prediction_Delta, expected, outcomeMeta) : null;
                  return (
                    <tr
                      key={idx}
                      onClick={() =>
                        onOpenDetail?.({
                          id: `tbl-${idx}-${title}`,
                          title,
                          category: row.Action_Category || 'Item',
                          priority: prio,
                          actual: (isPct && !isMulticlass) || isBinary01 ? formatTargetClassValue(row[targetCol], outcomeMeta) : row[targetCol],
                          expected: row.Predicted_Target,
                          confidence: rowConf,
                          delta: row.Prediction_Delta,
                          actionText: row.Row_Prescription,
                          meta: STATUS_LABEL[prio] || prio,
                        })
                      }
                      className="cursor-pointer transition hover:bg-white"
                    >
                      <td className="px-6 py-3.5">
                        <div className="flex items-center gap-3">
                          <div
                            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] ${
                              prio === 'High'
                                ? 'bg-[#E5484D]/10 text-[#E5484D]'
                                : prio === 'Medium'
                                ? 'bg-[#FDF0D3] text-[#8A5A00]'
                                : 'bg-[#111216]/[0.05] text-[#3A3C42]'
                            }`}
                          >
                            {isRating ? <Star className="h-3.5 w-3.5" /> : <AlertCircle className="h-3.5 w-3.5" />}
                          </div>
                          <div className="min-w-0">
                            <p className="truncate font-semibold text-[#111216]">{title}</p>
                            <p className="max-w-[230px] truncate text-[11px] text-[#8A8D94]">
                              {row.Row_Prescription}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3.5">
                        <div className="relative flex h-2 w-24 overflow-hidden rounded-full bg-[#111216]/[0.08]">
                          <div
                            className="h-full rounded-full"
                            style={{
                              width: `${ratio}%`,
                              background: prio === 'High' ? '#E5484D' : prio === 'Medium' ? '#F4B43A' : '#111216',
                            }}
                          />
                        </div>
                      </td>
                      <td className="halden-num whitespace-nowrap px-3 py-3.5 text-right">
                        {isMulticlass && rowConf !== null ? (
                          <>
                            <p className="font-semibold text-[#111216]">
                              {Math.round(rowConf * 100)}%
                            </p>
                            <p className={`text-[10.5px] font-medium ${!isMcMatch ? 'text-[#E5484D]' : 'text-[#8A8D94]'}`}>
                              {!isMcMatch ? 'Mismatch' : String(row[targetCol] ?? '')}
                            </p>
                          </>
                        ) : isPct && Number.isFinite(expected) ? (
                          <>
                            <p className="font-semibold text-[#111216]">
                              {Math.round(expected * 100)}%
                            </p>
                            <p
                              className={`text-[10.5px] font-medium ${
                                callMeta?.tone === 'urgent' ? 'text-[#E5484D]' : 'text-[#8A8D94]'
                              }`}
                            >
                              {isBinary01 || (isPct && !isMulticlass)
                                ? formatTargetClassValue(row[targetCol], outcomeMeta)
                                : (callMeta?.label || String(row[targetCol] ?? ''))}
                            </p>
                          </>
                        ) : (
                          <>
                            <p className={`font-semibold ${Number.isFinite(actual) && actual < 0 ? 'text-[#E5484D]' : 'text-[#111216]'}`}>
                              {isRating && Number.isFinite(actual)
                                ? `${actual} / 5`
                                : Number.isFinite(actual)
                                ? fmtShort(actual, isCurr, currSym)
                                : String(row[targetCol] ?? '—')}
                            </p>
                            {!isRating && typeof row.Prediction_Delta === 'number' && (
                              <p
                                className={`text-[10.5px] font-medium ${
                                  row.Prediction_Delta < 0
                                    ? 'text-[#E5484D]'
                                    : row.Prediction_Delta > 0
                                    ? 'text-[#15803D]'
                                    : 'text-[#8A8D94]'
                                }`}
                              >
                                {formatSignedDelta(row.Prediction_Delta, unitObj || isCurr)}
                              </p>
                            )}
                          </>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-6 py-3.5 text-right">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            prio === 'High'
                              ? 'pill-urgent'
                              : prio === 'Medium'
                              ? 'pill-watch'
                              : 'pill-on-track'
                          }`}
                        >
                          {STATUS_LABEL[prio] || prio}
                        </span>
                      </td>
                    </tr>
                  );
                })}
                {tableRows.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-6 py-10 text-center text-[12.5px] text-[#8A8D94]">
                      No items in this status view.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* Bottom-Right: Needs Attention (Collapsible Cards + Empty State) */}
        <section className="halden-glass h-rise flex flex-col p-6 xl:col-span-5" style={{ animationDelay: '380ms' }}>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-[15px] font-semibold text-[#111216]">Needs Attention</h2>
              <span
                key={badgeBumpKey}
                className="h-badge-bump inline-flex h-[20px] min-w-[22px] items-center justify-center rounded-full bg-[#F4B43A] px-1.5 text-[11px] font-bold text-[#111216] halden-num"
              >
                {unresolvedRecs.length}
              </span>
            </div>
            <button
              onClick={onOpenActions}
              className="text-[12px] font-medium text-[#8A8D94] transition hover:text-[#111216]"
            >
              Open all &rarr;
            </button>
          </div>

          <div className="mt-4 flex flex-1 flex-col gap-3">
            {visibleNeedsAttention.length > 0 ? (
              visibleNeedsAttention.map((rec) => {
                const state = exitingIds[rec.Prescription_ID];
                const isDoneAnim = state === 'done';
                const isCollapsing = state === 'collapse';
                return (
                  <div
                    key={rec.Prescription_ID}
                    style={{
                      maxHeight: isCollapsing ? '0px' : '220px',
                      opacity: isCollapsing ? 0 : 1,
                      transform: isCollapsing ? 'translateX(44px)' : 'translateX(0)',
                      marginBottom: isCollapsing ? '-12px' : '0px',
                      overflow: 'hidden',
                      transition: 'max-height 320ms cubic-bezier(0.16,1,0.3,1), opacity 260ms ease, transform 320ms cubic-bezier(0.16,1,0.3,1), margin-bottom 320ms ease',
                    }}
                  >
                    <div className="rounded-[18px] border border-[#111216]/[0.07] bg-white/80 p-4 transition hover:bg-white">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-[13.5px] font-semibold text-[#111216]">
                            {rec.Headline || rec.Action_Title}
                          </p>
                          <p className="mt-1 text-[12px] leading-snug text-[#3A3C42]">
                            {rec.Detail || rec.Action_Text}
                          </p>
                          {rec.Next_Step && (
                            <p className="mt-1 text-[11.5px] font-medium text-[#8A5A00]">
                              Next: {rec.Next_Step}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="mt-3.5 flex items-center justify-end gap-2">
                        <button
                          onClick={() => handleCardDismiss(rec)}
                          className="rounded-full px-3 py-1.5 text-[11.5px] font-medium text-[#8A8D94] transition hover:bg-[#F1F2F3] hover:text-[#111216]"
                        >
                          Dismiss
                        </button>
                        <button
                          onClick={() => handleCardDone(rec)}
                          className={`inline-flex items-center gap-1 rounded-full px-3.5 py-1.5 text-[11.5px] font-semibold transition-all ${
                            isDoneAnim
                              ? 'bg-[#F4B43A] text-[#111216]'
                              : 'bg-[#111216] text-white hover:bg-[#23252d]'
                          }`}
                        >
                          {isDoneAnim ? (
                            <>
                              <Check className="h-3 w-3 stroke-[2.5]" /> Done
                            </>
                          ) : (
                            'Mark done'
                          )}
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="h-fade-in flex flex-1 flex-col items-center justify-center rounded-[18px] border border-dashed border-[#111216]/12 bg-white/45 p-8 text-center">
                <div className="flex h-12 w-12 items-center justify-center rounded-full bg-[#F4B43A] text-[#111216] shadow-[0_8px_20px_-8px_rgba(244,180,58,0.65)]">
                  <Check className="h-6 w-6 stroke-[2.5]" />
                </div>
                <p className="mt-3 text-[15px] font-semibold text-[#111216]">
                  You&apos;re all caught up
                </p>
                <p className="mt-1 text-[12px] text-[#8A8D94]">
                  Every priority recommendation has been reviewed.
                </p>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
