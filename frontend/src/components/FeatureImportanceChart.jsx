import React from 'react';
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

  const top = raw.slice(0, 10);

  return (
    <div id="drivers-section" className="halden-glass h-rise flex h-full flex-col p-6" style={{ animationDelay: '180ms' }}>
      <p className="halden-micro">Key Drivers</p>
      <h3 className="mt-1 text-[16px] font-semibold text-[#111216]">What Drives Your Results Most</h3>
      <p className="mt-0.5 text-[12px] text-[#8A8D94]">
        The #1 factor is highlighted in saffron; longer bars carry more influence.
      </p>

      <div className="mt-5 h-[330px] min-h-[330px] w-full">
        <ResponsiveContainer width="100%" height={330}>
          <BarChart data={top} layout="vertical" margin={{ top: 4, right: 64, left: 6, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 4" stroke="rgba(17,18,22,0.08)" horizontal={false} />
            <XAxis
              type="number"
              unit="%"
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
              {top.map((entry, idx) => (
                <Cell key={entry.feature} fill={idx === 0 ? '#F4B43A' : 'rgba(17,18,22,0.20)'} />
              ))}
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
