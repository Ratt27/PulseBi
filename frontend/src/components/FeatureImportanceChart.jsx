import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Eye,
  EyeOff,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { humanizeLabel } from '../utils/formatLabel';

export default function FeatureImportanceChart({ ml, featureRows }) {
  const [hideTopDriver, setHideTopDriver] = useState(false);

  const raw =
    featureRows && featureRows.length > 0
      ? featureRows.map((r) => ({
          feature: humanizeLabel(r.Feature),
          importance_pct: Number(r.Importance_Pct || 0),
        }))
      : (ml.feature_importance || []).map((f) => ({
          feature: humanizeLabel(f.feature),
          importance_pct: Number(f.importance_pct || 0),
        }));

  const topDriver = raw[0] || null;
  const isDominant = Boolean(topDriver && topDriver.importance_pct > 80 && raw.length > 1);
  const canToggleTop = Boolean(topDriver && topDriver.importance_pct > 50 && raw.length > 1);

  useEffect(() => {
    setHideTopDriver(false);
  }, [ml?.target_column, topDriver?.feature]);

  const displayList = (hideTopDriver ? raw.slice(1) : raw).slice(0, 10);
  const maxPct = Math.max(...displayList.map((d) => d.importance_pct), 1);

  return (
    <div id="drivers-section" className="halden-glass h-rise flex h-full flex-col p-6" style={{ animationDelay: '180ms' }}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="halden-micro">Key Drivers</p>
          <h3 className="mt-1 text-[16px] font-semibold text-[#111216]">What Drives Your Results Most</h3>
          <p className="mt-0.5 text-[12px] text-[#8A8D94]">
            The #1 factor is highlighted in saffron; longer bars carry more influence.
          </p>
        </div>

        {canToggleTop && (
          <button
            onClick={() => setHideTopDriver((v) => !v)}
            className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[11.5px] font-semibold transition ${
              hideTopDriver
                ? 'bg-[#F4B43A] text-[#111216] shadow-sm'
                : 'border border-[#111216]/12 bg-white/80 text-[#3A3C42] hover:bg-white hover:text-[#111216]'
            }`}
          >
            {hideTopDriver ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
            {hideTopDriver ? 'Show all' : 'Hide #1 factor'}
          </button>
        )}
      </div>

      {isDominant && !hideTopDriver && (
        <div className="mt-4 flex items-start gap-2.5 rounded-[14px] border border-[#F4B43A]/60 bg-[#FDF0D3]/85 px-4 py-3 text-[12px] text-[#6B4600]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#8A5A00]" />
          <p className="leading-snug">
            <span className="font-semibold">Heads up:</span>{' '}
            <span className="font-semibold">{topDriver.feature}</span> alone explains{' '}
            <span className="font-semibold halden-num">{Math.round(topDriver.importance_pct)}%</span>{' '}
            of this result — try hiding it or switching your goal to see the real underlying factors.
          </p>
        </div>
      )}

      {hideTopDriver && topDriver && (
        <div className="mt-4 flex items-center justify-between gap-2 rounded-[14px] border border-[#111216]/[0.07] bg-white/75 px-4 py-2.5 text-[11.5px] text-[#3A3C42]">
          <span>
            Showing remaining factors without <strong className="text-[#111216]">{topDriver.feature}</strong> ({topDriver.importance_pct.toFixed(1)}%).
          </span>
          <button onClick={() => setHideTopDriver(false)} className="font-semibold text-[#8A5A00] hover:underline">
            Show all
          </button>
        </div>
      )}

      <div className="mt-5 h-[330px] min-h-[330px] w-full">
        <ResponsiveContainer width="100%" height={330}>
          <BarChart data={displayList} layout="vertical" margin={{ top: 4, right: 64, left: 6, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 4" stroke="rgba(17,18,22,0.08)" horizontal={false} />
            <XAxis
              type="number"
              unit="%"
              domain={[0, Math.ceil(maxPct * 1.15)]}
              tick={{ fontSize: 11, fill: '#8A8D94' }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="feature"
              width={142}
              tick={{ fontSize: 11.5, fill: '#111216', fontWeight: 500 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: 'rgba(17,18,22,0.04)' }}
              contentStyle={{
                backgroundColor: '#111216',
                border: 'none',
                borderRadius: '12px',
                color: '#FFFFFF',
                fontSize: '12px',
              }}
              itemStyle={{ color: '#FFFFFF' }}
              formatter={(v) => [`${Number(v).toFixed(1)}%`, 'Influence']}
            />
            <Bar dataKey="importance_pct" radius={[0, 4, 4, 0]} barSize={16} isAnimationActive={false}>
              {displayList.map((entry, idx) => {
                const ramp = ['#F4B43A', '#3B82F6', '#2A9D8F', '#6366F1'];
                return <Cell key={entry.feature} fill={ramp[idx] || '#94A3B8'} />;
              })}
              <LabelList
                dataKey="importance_pct"
                position="right"
                content={({ x, y, width, height, value, index }) => {
                  if (index !== 0) return null;
                  const rx = x + width + 8;
                  const ry = y + height / 2 - 9;
                  return (
                    <g>
                      <rect x={rx} y={ry} width={44} height={18} rx={9} fill="#111216" />
                      <text x={rx + 22} y={ry + 12.5} textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="600">
                        {Number(value).toFixed(1)}%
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
  );
}
