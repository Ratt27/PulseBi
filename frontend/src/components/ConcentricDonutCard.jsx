import React, { useState } from 'react';
import { useCountUp } from '../utils/useCountUp';

const RINGS = [
  { key: 'High', label: 'Urgent', radius: 84, color: '#9FD6FF', stroke: 11 },
  { key: 'Medium', label: 'Watch', radius: 66, color: 'rgba(255, 255, 255, 0.72)', stroke: 11 },
  { key: 'Low', label: 'On Track', radius: 48, color: 'rgba(255, 255, 255, 0.30)', stroke: 11 },
];

export default function ConcentricDonutCard({ counts, onSelectTier, activeFilter, animKey }) {
  const [hoveredKey, setHoveredKey] = useState(null);
  const total = Math.max(
    0,
    Number(counts?.High || 0) + Number(counts?.Medium || 0) + Number(counts?.Low || 0)
  );
  const denom = Math.max(total, 1);

  const focusedRing = hoveredKey
    ? RINGS.find((r) => r.key === hoveredKey)
    : activeFilter && activeFilter !== 'All'
    ? RINGS.find((r) => r.key === activeFilter)
    : null;

  const centerTarget = focusedRing ? Number(counts?.[focusedRing.key] || 0) : total;
  const centerCount = useCountUp(centerTarget, 580, `${animKey}-${focusedRing?.key || 'all'}`);
  const centerLabel = focusedRing
    ? `${focusedRing.label} · ${Math.round((centerTarget / denom) * 100)}%`
    : 'Total Items';

  return (
    <div className="pinea-glass anim-rise flex flex-col justify-between gap-6 p-6 sm:flex-row sm:items-center" style={{ animationDelay: '140ms' }}>
      <div className="flex flex-col items-start">
        <h3 className="text-[15px] font-medium text-white/90">Priority Breakdown</h3>
        <p className="mt-1 max-w-[210px] text-[12px] leading-relaxed text-white/50">
          Hover a ring or click to focus those items across the dashboard.
        </p>

        <div className="mt-5 flex w-full flex-col gap-2">
          {RINGS.map((ring) => {
            const val = Number(counts?.[ring.key] || 0);
            const pct = Math.round((val / denom) * 100);
            const isDimmed = focusedRing && focusedRing.key !== ring.key;
            const isSelected = activeFilter === ring.key;
            return (
              <button
                key={ring.key}
                onMouseEnter={() => setHoveredKey(ring.key)}
                onMouseLeave={() => setHoveredKey(null)}
                onClick={() => onSelectTier?.(isSelected ? 'All' : ring.key)}
                className={`flex items-center justify-between gap-4 rounded-full px-3 py-1.5 text-left transition ${
                  isSelected
                    ? 'bg-[#9FD6FF]/15 ring-1 ring-[#9FD6FF]/40'
                    : 'hover:bg-white/5'
                }`}
                style={{ opacity: isDimmed ? 0.38 : 1 }}
              >
                <span className="flex items-center gap-2.5 text-[12px] text-white/85">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{
                      backgroundColor: ring.color,
                      boxShadow: ring.key === 'High' ? '0 0 8px rgba(159,214,255,0.65)' : undefined,
                    }}
                  />
                  {ring.label}
                </span>
                <span className="text-[12px] font-medium text-white/60 tabular-nums">
                  {val.toLocaleString()} <span className="text-white/35">· {pct}%</span>
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Concentric 3-Ring SVG Arc Donut */}
      <div className="relative mx-auto h-[212px] w-[212px] shrink-0 sm:mx-0">
        <svg viewBox="0 0 212 212" className="h-full w-full -rotate-90">
          {RINGS.map((ring, idx) => {
            const val = Number(counts?.[ring.key] || 0);
            const ratio = Math.min(1, Math.max(0.03, val / denom));
            const circ = 2 * Math.PI * ring.radius;
            const dashOffset = circ * (1 - (val > 0 ? ratio : 0));
            const isDimmed = focusedRing && focusedRing.key !== ring.key;
            return (
              <g
                key={`${animKey}-${ring.key}`}
                style={{ opacity: isDimmed ? 0.2 : 1, transition: 'opacity 260ms ease' }}
              >
                <circle
                  cx="106"
                  cy="106"
                  r={ring.radius}
                  fill="none"
                  stroke="rgba(255,255,255,0.07)"
                  strokeWidth={ring.stroke}
                />
                <circle
                  cx="106"
                  cy="106"
                  r={ring.radius}
                  fill="none"
                  stroke={ring.color}
                  strokeWidth={ring.stroke}
                  strokeLinecap="round"
                  strokeDasharray={circ}
                  strokeDashoffset={dashOffset}
                  style={{
                    transition: `stroke-dashoffset 950ms cubic-bezier(0.16, 1, 0.3, 1) ${idx * 110}ms`,
                    cursor: 'pointer',
                  }}
                  onMouseEnter={() => setHoveredKey(ring.key)}
                  onMouseLeave={() => setHoveredKey(null)}
                  onClick={() => onSelectTier?.(activeFilter === ring.key ? 'All' : ring.key)}
                />
              </g>
            );
          })}
        </svg>

        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="pinea-num text-[34px] leading-none text-white/95">
            {Math.round(centerCount).toLocaleString()}
          </span>
          <span className="mt-1.5 text-[11px] font-medium text-white/50">{centerLabel}</span>
        </div>
      </div>
    </div>
  );
}
