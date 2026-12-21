import React, { useMemo, useState } from 'react';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import { humanizeLabel } from '../utils/formatLabel';

const TARGET_PALETTE = ['#F4B43A', '#2A9D8F', '#3B82F6', '#6366F1', '#F43F5E', '#FB923C'];

function DonutTooltip({ active, payload, total }) {
  if (!active || !payload || !payload.length) return null;
  const item = payload[0].payload;
  const pct = total > 0 ? ((item.value / total) * 100).toFixed(1) : item.pct ?? '0.0';
  return (
    <div className="rounded-xl bg-[#111216] px-3 py-2 text-[11.5px] text-white shadow-lg">
      <div className="flex items-center gap-1.5">
        <span className="h-2 w-2 rounded-full" style={{ background: item.color }} />
        <span className="font-semibold">{item.name}</span>
      </div>
      <p className="halden-num mt-0.5 text-white/80">
        {Number(item.value).toLocaleString()} records · {pct}%
      </p>
    </div>
  );
}

export default function OverviewDonutRow({
  targetCol,
  targetDistribution,
  outcomeMeta,
  priorityCounts,
  onSelectFilter,
}) {
  const [hoveredTargetIdx, setHoveredTargetIdx] = useState(null);
  const [hoveredPrioIdx, setHoveredPrioIdx] = useState(null);

  const targetSlices = useMemo(() => {
    const raw = Array.isArray(targetDistribution) ? targetDistribution : [];
    const total = raw.reduce((acc, r) => acc + Number(r.value || 0), 0) || 1;
    return raw.map((r, i) => ({
      name: String(r.name),
      value: Number(r.value || 0),
      pct: Number.isFinite(Number(r.pct)) ? Number(r.pct) : Number(((Number(r.value || 0) / total) * 100).toFixed(1)),
      color: TARGET_PALETTE[i % TARGET_PALETTE.length],
    }));
  }, [targetDistribution]);

  const targetTotal = useMemo(() => targetSlices.reduce((acc, s) => acc + s.value, 0), [targetSlices]);

  const prioSlices = useMemo(() => {
    const counts = priorityCounts || {};
    const list = [
      { id: 'Low', name: 'On Track', value: Number(counts.Low || 0), color: '#2A9D8F' },
      { id: 'Medium', name: 'Watch', value: Number(counts.Medium || 0), color: '#F4B43A' },
      { id: 'High', name: 'Urgent', value: Number(counts.High || 0), color: '#E5484D' },
    ];
    const total = list.reduce((acc, s) => acc + s.value, 0) || 1;
    return list.map((s) => ({ ...s, pct: Number(((s.value / total) * 100).toFixed(1)) }));
  }, [priorityCounts]);

  const prioTotal = useMemo(() => prioSlices.reduce((acc, s) => acc + s.value, 0), [prioSlices]);
  const nonZeroPrio = prioSlices.filter((s) => s.value > 0);

  const activeTargetSlice = hoveredTargetIdx !== null ? targetSlices[hoveredTargetIdx] : targetSlices[0] || null;
  const activePrioSlice = hoveredPrioIdx !== null ? nonZeroPrio[hoveredPrioIdx] : null;

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {/* Left Donut: Target / Outcome Split */}
      <section className="halden-glass h-rise flex flex-col p-6" style={{ animationDelay: '250ms' }}>
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="halden-micro">Outcome Split</p>
            <h2 className="mt-1 text-[15px] font-semibold text-[#111216]">
              {humanizeLabel(targetCol)} Breakdown
            </h2>
          </div>
          {outcomeMeta?.mapping_note && (
            <span
              className="cursor-help rounded-full bg-[#111216]/[0.05] px-2.5 py-0.5 text-[10.5px] font-medium text-[#3A3C42]"
              title={`Original file codes mapped automatically: ${outcomeMeta.mapping_note}`}
            >
              {outcomeMeta.mapping_note}
            </span>
          )}
        </div>

        <div className="relative mt-4 h-[210px] w-full">
          {targetSlices.length > 0 ? (
            <>
              <ResponsiveContainer width="100%" height={210}>
                <PieChart>
                  <Pie
                    data={targetSlices}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={62}
                    outerRadius={88}
                    paddingAngle={targetSlices.length > 1 ? 3 : 0}
                    stroke="#FFFFFF"
                    strokeWidth={2}
                    isAnimationActive={false}
                    onMouseEnter={(_, idx) => setHoveredTargetIdx(idx)}
                    onMouseLeave={() => setHoveredTargetIdx(null)}
                  >
                    {targetSlices.map((s) => (
                      <Cell key={s.name} fill={s.color} />
                    ))}
                  </Pie>
                  <Tooltip content={<DonutTooltip total={targetTotal} />} />
                </PieChart>
              </ResponsiveContainer>

              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="halden-num text-[28px] font-light leading-none tracking-tight text-[#111216]">
                  {activeTargetSlice ? `${activeTargetSlice.pct.toFixed(1)}%` : `${targetTotal.toLocaleString()}`}
                </span>
                <span className="mt-1 max-w-[110px] truncate text-[11px] font-medium text-[#8A8D94]">
                  {activeTargetSlice ? activeTargetSlice.name : 'records'}
                </span>
              </div>
            </>
          ) : (
            <div className="flex h-full items-center justify-center text-[12.5px] text-[#8A8D94]">
              No breakdown available yet.
            </div>
          )}
        </div>

        {targetSlices.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center justify-center gap-x-4 gap-y-2 border-t border-[#111216]/[0.06] pt-3">
            {targetSlices.map((s, idx) => (
              <div
                key={s.name}
                onMouseEnter={() => setHoveredTargetIdx(idx)}
                onMouseLeave={() => setHoveredTargetIdx(null)}
                className="flex cursor-default items-center gap-1.5 text-[11.5px] text-[#3A3C42]"
              >
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: s.color }} />
                <span className="font-medium text-[#111216]">{s.name}</span>
                <span className="halden-num text-[#8A8D94]">{s.pct.toFixed(1)}%</span>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Right Donut: Priority / Action Split */}
      <section className="halden-glass h-rise flex flex-col p-6" style={{ animationDelay: '280ms' }}>
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="halden-micro">Action Status</p>
            <h2 className="mt-1 text-[15px] font-semibold text-[#111216]">Priority Split</h2>
          </div>
          <span className="rounded-full bg-[#111216]/[0.05] px-2.5 py-0.5 text-[10.5px] font-medium text-[#8A8D94]">
            Click to filter
          </span>
        </div>

        <div className="relative mt-4 h-[210px] w-full">
          {nonZeroPrio.length > 0 ? (
            <>
              <ResponsiveContainer width="100%" height={210}>
                <PieChart>
                  <Pie
                    data={nonZeroPrio}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={62}
                    outerRadius={88}
                    paddingAngle={nonZeroPrio.length > 1 ? 3 : 0}
                    stroke="#FFFFFF"
                    strokeWidth={2}
                    isAnimationActive={false}
                    onMouseEnter={(_, idx) => setHoveredPrioIdx(idx)}
                    onMouseLeave={() => setHoveredPrioIdx(null)}
                    onClick={(entry) => entry?.id && onSelectFilter?.(entry.id)}
                    style={{ cursor: 'pointer' }}
                  >
                    {nonZeroPrio.map((s) => (
                      <Cell key={s.name} fill={s.color} />
                    ))}
                  </Pie>
                  <Tooltip content={<DonutTooltip total={prioTotal} />} />
                </PieChart>
              </ResponsiveContainer>

              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="halden-num text-[28px] font-light leading-none tracking-tight text-[#111216]">
                  {activePrioSlice ? `${activePrioSlice.pct.toFixed(1)}%` : prioTotal.toLocaleString()}
                </span>
                <span className="mt-1 text-[11px] font-medium text-[#8A8D94]">
                  {activePrioSlice ? activePrioSlice.name : 'total records'}
                </span>
              </div>
            </>
          ) : (
            <div className="flex h-full items-center justify-center text-[12.5px] text-[#8A8D94]">
              No records available.
            </div>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 border-t border-[#111216]/[0.06] pt-3">
          {prioSlices.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => onSelectFilter?.(s.id)}
              className="flex items-center gap-1.5 text-[11.5px] text-[#3A3C42] transition hover:text-[#111216]"
            >
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: s.color }} />
              <span className="font-medium text-[#111216]">{s.name}</span>
              <span className="halden-num text-[#8A8D94]">
                {s.value.toLocaleString()} ({s.pct.toFixed(0)}%)
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
