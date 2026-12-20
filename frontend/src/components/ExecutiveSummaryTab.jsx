import React, { useMemo } from 'react';
import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Check, ChevronRight } from 'lucide-react';
import ConcentricDonutCard from './ConcentricDonutCard';
import DatasetOverviewCard from './DatasetOverviewCard';
import { humanizeLabel } from '../utils/formatLabel';

const STATUS_LABEL = { High: 'Urgent', Medium: 'Watch', Low: 'On Track' };

function compactVal(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return '';
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return n.toFixed(Math.abs(n) >= 10 ? 0 : 1);
}

export default function ExecutiveSummaryTab({
  ml,
  prescriptive,
  kpiSummary,
  dimPrescriptions,
  ratingView,
  factForecast,
  summaryTakeaway,
  activeFilter,
  onSelectFilter,
  onOpenDetail,
  reviewedIds,
  animKey,
}) {
  const counts = prescriptive?.priority_counts || {
    High: kpiSummary?.high_priority_count || 0,
    Medium: kpiSummary?.medium_priority_count || 0,
    Low: kpiSummary?.low_priority_count || 0,
  };

  // Bottom-Left Bar Chart data: Trend/Forecast OR Rating distribution OR Top drivers
  const barChartMeta = useMemo(() => {
    if (ratingView?.is_rating && ratingView.rating_distribution?.length) {
      const dist = [...ratingView.rating_distribution].reverse().map((d) => ({
        label: d.stars,
        value: d.count,
      }));
      const maxIdx = dist.reduce((best, p, i) => (p.value > dist[best].value ? i : best), 0);
      return {
        title: 'Rating Distribution',
        sub: 'Count of reviews across 1★ to 5★.',
        data: dist,
        highlightIdx: maxIdx,
      };
    }
    if (factForecast && factForecast.length >= 4) {
      const actuals = factForecast.filter((r) => r.Actual_Value !== null && r.Actual_Value !== undefined).slice(-6);
      const forecasts = factForecast.filter((r) => r.Forecast_Value !== null && r.Forecast_Value !== undefined).slice(0, 4);
      const combined = [...actuals, ...forecasts];
      const pts = combined.map((r) => {
        const isFc = r.Forecast_Value !== null && r.Forecast_Value !== undefined;
        const val = isFc ? Number(r.Forecast_Value) : Number(r.Actual_Value || 0);
        return {
          label: String(r.Period_Date || '').slice(5, 7) + '/' + String(r.Period_Date || '').slice(2, 4),
          value: Math.round(val * 100) / 100,
          isFc,
        };
      });
      const firstFc = pts.findIndex((p) => p.isFc);
      const hi = firstFc >= 0 ? firstFc : pts.length - 1;
      return {
        title: 'Recent & Upcoming Trend',
        sub: `Highlighted bar marks the next expected ${humanizeLabel(ml.target_column)}.`,
        data: pts,
        highlightIdx: hi,
      };
    }
    const drivers = (ml.feature_importance || []).slice(0, 6).map((f) => ({
      label: humanizeLabel(f.feature).slice(0, 12),
      value: Number(f.importance_pct || 0),
    }));
    return {
      title: 'Top Influences',
      sub: 'Factors with the strongest connection to your results.',
      data: drivers,
      highlightIdx: 0,
    };
  }, [ratingView, factForecast, ml]);

  // Filtered Top Things To Do Next list
  const actionList = useMemo(() => {
    const raw = dimPrescriptions || prescriptive?.dim_prescriptions || [];
    if (!activeFilter || activeFilter === 'All') return raw;
    return raw.filter((r) => r.Priority === activeFilter);
  }, [dimPrescriptions, prescriptive, activeFilter]);

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_348px]">
      {/* MAIN CENTER COLUMN */}
      <div className="flex min-w-0 flex-col gap-5">
        {/* Top Hero Takeaway — crisp white 95%, subtle #9FD6FF left border glow */}
        <div
          className="pinea-glass anim-rise border-l-[3px] border-l-[#9FD6FF] px-6 py-5"
          style={{
            animationDelay: '60ms',
            boxShadow:
              'inset 0 1px 0 rgba(255,255,255,0.08), -4px 0 22px -8px rgba(159,214,255,0.45), 0 24px 60px rgba(2,8,16,0.46)',
          }}
        >
          <div className="flex items-center gap-2">
            <span
              className="h-2 w-2 rounded-full bg-[#9FD6FF]"
              style={{ boxShadow: '0 0 12px rgba(159,214,255,0.85)' }}
            />
            <span className="text-[11px] font-medium uppercase tracking-wider text-white/45">
              Main Takeaway
            </span>
          </div>
          <p className="mt-2.5 text-[17px] font-normal leading-snug tracking-tight text-white/95 sm:text-[19px]">
            {summaryTakeaway || prescriptive?.summary_takeaway || `Reviewing ${humanizeLabel(ml.target_column)} across your uploaded data.`}
          </p>
        </div>

        {/* Concentric Arc Donut */}
        <ConcentricDonutCard
          counts={counts}
          activeFilter={activeFilter}
          onSelectTier={onSelectFilter}
          animKey={animKey}
        />

        {/* Bottom Grid: Trend Bar Chart + Top Things To Do Next */}
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Bottom-Left Bar Chart with ONE #9FD6FF highlighted bar */}
          <div
            className="pinea-glass anim-rise flex flex-col p-6 lg:col-span-5"
            style={{ animationDelay: '220ms' }}
          >
            <h3 className="text-[14px] font-medium text-white/90">{barChartMeta.title}</h3>
            <p className="mt-0.5 text-[11px] text-white/50">{barChartMeta.sub}</p>

            <div className="mt-4 h-[230px] min-h-[230px] w-full">
              <ResponsiveContainer width="100%" height={230}>
                <BarChart data={barChartMeta.data} margin={{ top: 24, right: 6, left: -18, bottom: 0 }}>
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 10, fill: 'rgba(255,255,255,0.5)' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 10, fill: 'rgba(255,255,255,0.35)' }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={compactVal}
                  />
                  <Tooltip
                    cursor={{ fill: 'rgba(255,255,255,0.04)' }}
                    contentStyle={{
                      backgroundColor: 'rgba(8,20,34,0.92)',
                      borderColor: 'rgba(255,255,255,0.14)',
                      borderRadius: '14px',
                      color: '#fff',
                      fontSize: '12px',
                    }}
                    formatter={(v) => [Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 }), humanizeLabel(ml.target_column)]}
                  />
                  <Bar dataKey="value" radius={[8, 8, 4, 4]} barSize={20} isAnimationActive={false}>
                    {barChartMeta.data.map((_, idx) => (
                      <Cell
                        key={idx}
                        fill={idx === barChartMeta.highlightIdx ? '#9FD6FF' : 'rgba(255,255,255,0.18)'}
                      />
                    ))}
                    <LabelList
                      dataKey="value"
                      position="top"
                      content={({ x, y, width, value, index }) => {
                        if (index !== barChartMeta.highlightIdx) return null;
                        return (
                          <g>
                            <rect
                              x={x + width / 2 - 22}
                              y={y - 22}
                              width={44}
                              height={18}
                              rx={9}
                              fill="rgba(255,255,255,0.94)"
                            />
                            <text
                              x={x + width / 2}
                              y={y - 10}
                              textAnchor="middle"
                              fill="#06202E"
                              fontSize="10"
                              fontWeight="600"
                            >
                              {compactVal(value)}
                            </text>
                          </g>
                        );
                      }}
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Top Things To Do Next List */}
          <div
            className="pinea-glass anim-rise flex flex-col p-6 lg:col-span-7"
            style={{ animationDelay: '280ms' }}
          >
            <div className="flex items-center justify-between gap-2">
              <div>
                <h3 className="text-[14px] font-medium text-white/90">Top Things To Do Next</h3>
                <p className="mt-0.5 text-[11px] text-white/50">
                  Click any card for full details or to mark it reviewed.
                </p>
              </div>
              <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[10px] text-white/55 tabular-nums">
                {actionList.length} shown
              </span>
            </div>

            <div className="mt-4 flex flex-col gap-2.5">
              {actionList.slice(0, 6).map((rec, idx) => {
                const done = reviewedIds?.has(rec.Prescription_ID);
                const isHigh = rec.Priority === 'High';
                const isTopSpot = idx === 0 && !done;
                const headline = rec.Headline || rec.Action_Title || rec.Category;
                const detail = rec.Detail || rec.Action_Text;
                const nextStep = rec.Next_Step || '';
                return (
                  <button
                    key={rec.Prescription_ID}
                    onClick={() =>
                      onOpenDetail?.({
                        id: rec.Prescription_ID,
                        title: headline,
                        category: rec.Category,
                        priority: rec.Priority,
                        impact: rec.Expected_Impact,
                        detailText: detail,
                        nextStepText: nextStep,
                        actionText: rec.Action_Text,
                        meta: rec.Target_Segment,
                      })
                    }
                    className={`group flex items-start justify-between gap-3 rounded-[18px] p-4 text-left transition ${
                      isTopSpot
                        ? 'border border-[#9FD6FF]/45 bg-[#9FD6FF]/[0.06] shadow-[0_0_24px_rgba(159,214,255,0.08)] hover:bg-[#9FD6FF]/[0.09]'
                        : 'pinea-glass-soft hover:border-[#9FD6FF]/35 hover:bg-white/[0.06]'
                    }`}
                  >
                    <div className="flex min-w-0 items-start gap-3">
                      <span
                        className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold"
                        style={
                          done
                            ? { background: '#F8FAFC', color: '#06202E' }
                            : isHigh || isTopSpot
                            ? { background: 'rgba(159,214,255,0.20)', color: '#9FD6FF', border: '1px solid rgba(159,214,255,0.45)' }
                            : { background: 'rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.72)' }
                        }
                      >
                        {done ? <Check className="h-3.5 w-3.5" /> : String(rec.Category || 'A').slice(0, 2).toUpperCase()}
                      </span>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-[13px] font-semibold text-white/95">
                            {headline}
                          </span>
                          {isTopSpot && (
                            <span className="rounded-full bg-[#9FD6FF] px-2 py-0.5 text-[9.5px] font-bold uppercase tracking-wide text-[#06202E]">
                              Top Priority
                            </span>
                          )}
                          <span
                            className="rounded-full px-2.5 py-0.5 text-[10px] font-semibold"
                            style={
                              isHigh
                                ? { background: 'rgba(159,214,255,0.2)', color: '#9FD6FF', border: '1px solid rgba(159,214,255,0.4)' }
                                : rec.Priority === 'Medium'
                                ? { background: 'rgba(255,255,255,0.12)', color: 'rgba(255,255,255,0.88)', border: '1px solid rgba(255,255,255,0.18)' }
                                : { background: 'rgba(255,255,255,0.06)', color: 'rgba(255,255,255,0.62)', border: '1px solid rgba(255,255,255,0.10)' }
                            }
                          >
                            {STATUS_LABEL[rec.Priority] || rec.Priority}
                          </span>
                        </div>
                        <p className="mt-1.5 text-[11.5px] leading-snug text-white/60">
                          {detail}
                        </p>
                        {nextStep && (
                          <p className="mt-1 text-[11px] font-medium leading-snug text-[#9FD6FF]/90">
                            Next: {nextStep}
                          </p>
                        )}
                      </div>
                    </div>
                    <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-white/25 transition group-hover:translate-x-0.5 group-hover:text-[#9FD6FF]" />
                  </button>
                );
              })}

              {actionList.length === 0 && (
                <div className="pinea-glass-soft rounded-[18px] p-6 text-center text-[12px] text-white/50">
                  No items match the current status filter.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Optional Low Ratings snippet strip when viewing 1–5 review datasets */}
        {ratingView?.is_rating && ratingView.low_rating_items?.length > 0 && (
          <div className="pinea-glass anim-rise p-6" style={{ animationDelay: '330ms' }}>
            <h3 className="text-[14px] font-medium text-white/90">Low Ratings to Fix</h3>
            <p className="mt-0.5 text-[11px] text-white/50">
              Actual feedback rated 3★ or lower — click any note to review the suggested fix.
            </p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {ratingView.low_rating_items.slice(0, 4).map((item, idx) => {
                const rid = `rev-${idx}`;
                return (
                  <button
                    key={rid}
                    onClick={() =>
                      onOpenDetail?.({
                        id: rid,
                        title: `${item.rating}★ Review${item.source ? ` · ${item.source}` : ''}`,
                        category: (item.themes || ['Feedback']).join(', '),
                        priority: (item.rating || 3) <= 2 ? 'High' : 'Medium',
                        comment: item.comment,
                        source: item.source,
                        actionText: item.action,
                        meta: 'Customer feedback item',
                      })
                    }
                    className="pinea-glass-soft flex flex-col justify-between rounded-[18px] p-4 text-left transition hover:border-[#9FD6FF]/35 hover:bg-white/[0.06]"
                  >
                    <div className="flex items-center justify-between gap-2 text-[11px]">
                      <span className="rounded-full bg-[#9FD6FF]/15 px-2.5 py-0.5 font-medium text-[#9FD6FF]">
                        {item.rating}★ / 5
                      </span>
                      <span className="text-white/45">{item.source || 'Review'}</span>
                    </div>
                    <p className="mt-2.5 line-clamp-2 text-[12px] italic text-white/80">
                      &ldquo;{item.comment}&rdquo;
                    </p>
                    <p className="mt-2 text-[11px] text-[#9FD6FF]/90">{item.action}</p>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {/* RIGHT COLUMN: 2×2 Dataset Overview (~348px) */}
      <div className="w-full xl:w-[348px]">
        <DatasetOverviewCard
          ml={ml}
          prescriptive={prescriptive}
          kpiSummary={kpiSummary}
          ratingView={ratingView}
          factForecast={factForecast}
          animKey={animKey}
        />
      </div>
    </div>
  );
}
