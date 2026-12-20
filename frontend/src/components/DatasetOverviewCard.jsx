import React, { useMemo } from 'react';
import { useCountUp } from '../utils/useCountUp';

function isCurrencyName(name = '') {
  const l = name.toLowerCase();
  return ['revenue', 'sales', 'profit', 'cost', 'charge', 'spend', 'price', 'mrr', 'arr', 'amount', 'gmv', 'income', 'salary'].some((k) =>
    l.includes(k)
  );
}

function compactNum(val, isCurr, isPct, isRating) {
  if (!Number.isFinite(val)) return '—';
  if (isRating) return `${val.toFixed(2)}`;
  if (isPct) return `${(val * 100).toFixed(1)}%`;
  const abs = Math.abs(val);
  let body = val.toLocaleString(undefined, { maximumFractionDigits: abs >= 100 ? 0 : 1 });
  if (abs >= 1_000_000) body = `${(val / 1_000_000).toFixed(2)}M`;
  else if (abs >= 10_000) body = `${(val / 1_000).toFixed(1)}K`;
  return isCurr ? `$${body}` : body;
}

export default function DatasetOverviewCard({
  ml,
  prescriptive,
  kpiSummary,
  ratingView,
  factForecast,
  animKey,
}) {
  const isRating = Boolean(ratingView?.is_rating);
  const problemType = String(kpiSummary?.problem_type || ml.problem_type || '').toLowerCase();
  const targetCol = kpiSummary?.target_kpi || ml.target_column || '';
  const isCurr = !isRating && isCurrencyName(targetCol);
  const isPct = !isRating && problemType === 'classification';

  const baseTarget = isRating
    ? Number(ratingView.avg_rating || 0)
    : Number(kpiSummary?.baseline_kpi ?? ml.baseline_kpi ?? 0);
  const nextTarget = isRating
    ? Number(ratingView.rating_distribution?.find((d) => d.rating === 5)?.count || 0)
    : Number(kpiSummary?.forecasted_kpi ?? ml.predicted_kpi ?? 0);
  const urgentTarget = isRating
    ? Number(ratingView.low_rating_count ?? 0)
    : Number(kpiSummary?.high_priority_count ?? prescriptive?.priority_counts?.High ?? 0);
  const totalCount = Number(kpiSummary?.total_records ?? 0);

  const rawConf = Number(kpiSummary?.confidence_pct ?? ml.confidence_pct ?? 0);
  const safeConf = Number.isFinite(rawConf) ? Math.max(0, Math.min(100, rawConf)) : 0;
  const confStatus = kpiSummary?.confidence_status || ml.confidence_status || 'early_pattern';
  const confTier =
    kpiSummary?.confidence_tier ||
    ml.confidence_tier ||
    (confStatus === 'early_pattern' || confStatus === 'low_sample' || confStatus === 'directional'
      ? 'Early Pattern'
      : safeConf >= 80
      ? 'High'
      : 'Medium');
  const confTooltip =
    kpiSummary?.confidence_note ||
    ml.confidence_note ||
    `Based on ${totalCount.toLocaleString()} rows.`;
  const isEarly = confTier === 'Early Pattern';
  const filledTicks = confTier === 'High' ? 36 : confTier === 'Medium' ? 24 : 12;

  const animBase = useCountUp(baseTarget, 760, animKey);
  const animNext = useCountUp(nextTarget, 820, animKey);
  const animUrgent = useCountUp(urgentTarget, 700, animKey);

  // Build real sparkline points from forecast series or fallback smooth curve
  const sparkPoints = useMemo(() => {
    const src = (factForecast || [])
      .map((r) => (r.Actual_Value !== null && r.Actual_Value !== undefined ? Number(r.Actual_Value) : null))
      .filter((v) => v !== null && Number.isFinite(v));
    if (src.length >= 4) return src.slice(-14);
    const base = Math.max(1, Math.abs(baseTarget));
    return [0.84, 0.88, 0.82, 0.91, 0.95, 0.9, 0.97, 1.0, 0.94, 1.03].map((m) => base * m);
  }, [factForecast, baseTarget]);

  const sparkSvg = useMemo(() => {
    const w = 136;
    const h = 44;
    const mn = Math.min(...sparkPoints);
    const mx = Math.max(...sparkPoints);
    const span = Math.max(mx - mn, 1e-6);
    const pts = sparkPoints.map((v, i) => {
      const x = (i / Math.max(sparkPoints.length - 1, 1)) * w;
      const y = h - 5 - ((v - mn) / span) * (h - 12);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const linePath = `M ${pts.join(' L ')}`;
    const areaPath = `${linePath} L ${w},${h} L 0,${h} Z`;
    return { linePath, areaPath, last: pts[pts.length - 1].split(',') };
  }, [sparkPoints]);

  // Lollipop / slim vertical bars
  const barHeights = useMemo(() => {
    const fc = (factForecast || [])
      .map((r) => (r.Forecast_Value !== null && r.Forecast_Value !== undefined ? Number(r.Forecast_Value) : null))
      .filter((v) => v !== null && Number.isFinite(v));
    if (fc.length >= 3) {
      const sl = fc.slice(0, 9);
      const mx = Math.max(...sl, 1);
      return sl.map((v) => Math.max(18, Math.round((v / mx) * 100)));
    }
    if (isRating && ratingView?.rating_distribution) {
      const counts = [...ratingView.rating_distribution].reverse().map((d) => d.count);
      const mx = Math.max(...counts, 1);
      return counts.map((v) => Math.max(14, Math.round((v / mx) * 100)));
    }
    return [42, 58, 52, 68, 76, 63, 84, 92, 78];
  }, [factForecast, isRating, ratingView]);

  // 41 half-circle gauge ticks
  const ticks = useMemo(() => {
    const total = 41;
    const cx = 70;
    const cy = 66;
    const rOuter = 54;
    const rInner = 43;
    return Array.from({ length: total }, (_, i) => {
      const angle = Math.PI + (i / (total - 1)) * Math.PI;
      const x1 = cx + Math.cos(angle) * rInner;
      const y1 = cy + Math.sin(angle) * rInner;
      const x2 = cx + Math.cos(angle) * rOuter;
      const y2 = cy + Math.sin(angle) * rOuter;
      return { i, x1, y1, x2, y2, active: i < filledTicks };
    });
  }, [filledTicks]);

  const uplift = Number(kpiSummary?.uplift_pct ?? ml.uplift_pct ?? 0);

  return (
    <div
      className="pinea-glass anim-rise flex flex-col gap-3 p-5"
      style={{ animationDelay: '180ms' }}
    >
      <div className="flex items-center justify-between px-1">
        <h3 className="text-[12px] font-medium text-white/60">Dataset Overview</h3>
        <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[10px] text-white/55 tabular-nums">
          {totalCount.toLocaleString()} items
        </span>
      </div>

      {/* 2x2 Inner Grid */}
      <div className="grid grid-cols-2 gap-3">
        {/* 1. Current Average + Drawing #9FD6FF Area Sparkline */}
        <div className="pinea-glass-soft flex flex-col justify-between rounded-[20px] p-3.5">
          <div className="flex items-center justify-between gap-1">
            <span className="text-[10.5px] text-white/45">Current Avg</span>
            <span className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[9.5px] text-white/50">
              {isRating ? '/ 5' : 'Avg'}
            </span>
          </div>
          <p className="pinea-num mt-2 text-[31px] leading-none text-white">
            {compactNum(animBase, isCurr, isPct, isRating)}
          </p>
          <svg viewBox="0 0 136 44" className="mt-3 h-11 w-full overflow-visible">
            <defs>
              <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#9FD6FF" stopOpacity="0.34" />
                <stop offset="100%" stopColor="#9FD6FF" stopOpacity="0" />
              </linearGradient>
            </defs>
            <path d={sparkSvg.areaPath} fill="url(#sparkFill)" />
            <path
              key={`spark-${animKey}`}
              d={sparkSvg.linePath}
              fill="none"
              stroke="#9FD6FF"
              strokeWidth="1.6"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="anim-stroke-draw"
            />
            <circle cx={sparkSvg.last[0]} cy={sparkSvg.last[1]} r="2.8" fill="#9FD6FF" />
          </svg>
        </div>

        {/* 2. Expected Next Period + Slim Vertical Bars / Lollipop */}
        <div className="pinea-glass-soft flex flex-col justify-between rounded-[20px] p-3.5">
          <div className="flex items-center justify-between gap-1">
            <span className="truncate text-[10.5px] text-white/45">
              {isRating ? '5-Star Count' : 'Expected'}
            </span>
            <span className="rounded-full bg-[#9FD6FF]/15 px-2 py-0.5 text-[9.5px] text-[#9FD6FF] tabular-nums">
              {isRating ? '5★' : `${uplift >= 0 ? '+' : ''}${uplift.toFixed(1)}%`}
            </span>
          </div>
          <p className="pinea-num mt-2 text-[31px] leading-none text-white">
            {isRating ? Math.round(animNext) : compactNum(animNext, isCurr, isPct, false)}
          </p>
          <div className="mt-3 flex h-11 items-end justify-between gap-1 px-0.5">
            {barHeights.map((pct, i) => {
              const highlight = i === barHeights.length - 1;
              return (
                <div
                  key={`${animKey}-b-${i}`}
                  className="flex h-full flex-1 flex-col items-center justify-end"
                >
                  <div
                    className="h-1.5 w-1.5 rounded-full"
                    style={{
                      backgroundColor: highlight ? '#9FD6FF' : 'rgba(255,255,255,0.45)',
                      marginBottom: '2px',
                    }}
                  />
                  <div
                    className="anim-bar-grow w-[3px] rounded-full"
                    style={{
                      height: `${Math.max(12, pct * 0.8)}%`,
                      backgroundColor: highlight ? '#9FD6FF' : 'rgba(255,255,255,0.22)',
                      animationDelay: `${160 + i * 45}ms`,
                    }}
                  />
                </div>
              );
            })}
          </div>
        </div>

        {/* 3. Urgent Items + Dotted Grid + White Trend Line + #9FD6FF Point */}
        <div className="pinea-glass-soft flex flex-col justify-between rounded-[20px] p-3.5">
          <div className="flex items-center justify-between gap-1">
            <span className="truncate text-[10.5px] text-white/45">
              {isRating ? 'Low Ratings' : 'Urgent Items'}
            </span>
            <span className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[9.5px] text-white/50 tabular-nums">
              {totalCount > 0 ? `${Math.round((urgentTarget / totalCount) * 100)}%` : '0%'}
            </span>
          </div>
          <p className="pinea-num mt-2 text-[31px] leading-none text-white">
            {Math.round(animUrgent).toLocaleString()}
          </p>
          <svg viewBox="0 0 136 44" className="mt-3 h-11 w-full overflow-visible">
            {[11, 22, 33].map((gy) => (
              <line
                key={gy}
                x1="0"
                x2="136"
                y1={gy}
                y2={gy}
                stroke="rgba(255,255,255,0.1)"
                strokeDasharray="2 4"
                strokeWidth="1"
              />
            ))}
            <path
              key={`urg-${animKey}`}
              d="M 4,34 L 28,28 L 52,31 L 76,20 L 102,24 L 128,12"
              fill="none"
              stroke="rgba(255,255,255,0.85)"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="anim-stroke-draw"
            />
            <circle cx="128" cy="12" r="4" fill="#9FD6FF" />
            <circle cx="128" cy="12" r="8" fill="rgba(159,214,255,0.22)" />
          </svg>
        </div>

        {/* 4. Reliability — 41-Tick Half-Circle Gauge (Human label + row-count tooltip) */}
        <div
          className="pinea-glass-soft flex cursor-help flex-col justify-between rounded-[20px] p-3.5"
          title={confTooltip}
        >
          <div className="flex items-center justify-between gap-1">
            <span className="text-[10.5px] text-white/45">Reliability</span>
            <span className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[9.5px] text-white/50">
              {totalCount.toLocaleString()} rows
            </span>
          </div>

          <div className="relative mx-auto mt-1 flex h-[74px] w-full max-w-[140px] flex-col items-center justify-end">
            <svg viewBox="0 0 140 74" className="h-full w-full overflow-visible">
              {ticks.map((t) => (
                <line
                  key={`${animKey}-t-${t.i}`}
                  x1={t.x1}
                  y1={t.y1}
                  x2={t.x2}
                  y2={t.y2}
                  stroke={t.active ? '#9FD6FF' : 'rgba(255,255,255,0.14)'}
                  strokeWidth={t.active ? '2' : '1.4'}
                  strokeLinecap="round"
                  style={{
                    opacity: 0,
                    animation: `pineaDotPop 0.25s ease forwards ${80 + t.i * 18}ms`,
                  }}
                />
              ))}
            </svg>
            <div className="pointer-events-none absolute bottom-1 text-center">
              <p
                className={
                  isEarly
                    ? 'text-[12px] font-medium text-[#9FD6FF]'
                    : 'pinea-num text-[24px] leading-none text-white'
                }
              >
                {confTier}
              </p>
            </div>
          </div>
          <p className="mt-0.5 truncate text-center text-[9.5px] text-white/42" title={confTooltip}>
            {isEarly ? 'Add more rows for stronger patterns' : `Based on ${totalCount.toLocaleString()} rows`}
          </p>
        </div>
      </div>
    </div>
  );
}
