import React from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CalendarRange } from 'lucide-react';
import { humanizeLabel } from '../utils/formatLabel';

function fmtTick(v) {
  if (Math.abs(v) >= 1_000_000) return `${(v / 1_000_000).toFixed(1)}M`;
  if (Math.abs(v) >= 1_000) return `${(v / 1_000).toFixed(0)}K`;
  return Number(v).toFixed(0);
}

export default function ForecastChart({ forecastSummary, factForecast, targetCol }) {
  const raw =
    factForecast && factForecast.length > 0
      ? factForecast.map((r) => ({
          period: String(r.Period_Date || ''),
          actual: r.Actual_Value !== null && r.Actual_Value !== undefined ? Number(r.Actual_Value) : null,
          forecast: r.Forecast_Value !== null && r.Forecast_Value !== undefined ? Number(r.Forecast_Value) : null,
          lower: r.Lower_Bound !== null && r.Lower_Bound !== undefined ? Number(r.Lower_Bound) : null,
          upper: r.Upper_Bound !== null && r.Upper_Bound !== undefined ? Number(r.Upper_Bound) : null,
        }))
      : forecastSummary?.series || [];

  if (!raw.length) {
    return (
      <div
        id="forecast-section"
        className="halden-glass h-rise flex h-full min-h-[380px] flex-col items-center justify-center p-8 text-center"
        style={{ animationDelay: '240ms' }}
      >
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-[14px] bg-[#FDF0D3] text-[#8A5A00]">
          <CalendarRange className="h-5 w-5" />
        </div>
        <h3 className="text-[15px] font-semibold text-[#111216]">No Future Trend Line Yet</h3>
        <p className="mt-1.5 max-w-sm text-[12px] leading-relaxed text-[#8A8D94]">
          Add a date column spanning several weeks or months to see where {humanizeLabel(targetCol)} is headed next.
        </p>
      </div>
    );
  }

  const lastActualIdx = raw.reduce((acc, p, idx) => (p.actual !== null ? idx : acc), -1);
  const data = raw.map((p, idx) => ({
    ...p,
    label: p.period.slice(0, 7),
    forecastLine: idx === lastActualIdx ? p.actual : p.forecast,
    bandBase: p.lower,
    bandSpan: p.upper !== null && p.lower !== null ? Number((p.upper - p.lower).toFixed(2)) : null,
  }));

  return (
    <div id="forecast-section" className="halden-glass h-rise flex h-full flex-col p-6" style={{ animationDelay: '240ms' }}>
      <p className="halden-micro">Outlook</p>
      <h3 className="mt-1 text-[16px] font-semibold text-[#111216]">Trend &amp; Future Projection</h3>
      <p className="mt-0.5 text-[12px] text-[#717684]">
        Past {humanizeLabel(targetCol)} in royal blue alongside the saffron forecast path and teal likely range.
      </p>

      <div className="mt-5 h-[330px] min-h-[330px] w-full">
        <ResponsiveContainer width="100%" height={330}>
          <ComposedChart data={data} margin={{ top: 20, right: 20, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 4" stroke="rgba(17,18,22,0.08)" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fontSize: 11, fill: '#8A8D94' }}
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tickFormatter={fmtTick}
              tick={{ fontSize: 11, fill: '#8A8D94' }}
              tickLine={false}
              axisLine={false}
              width={52}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#111216',
                border: 'none',
                borderRadius: '12px',
                color: '#FFFFFF',
                fontSize: '12px',
              }}
              labelStyle={{ color: 'rgba(255,255,255,0.6)', marginBottom: '2px' }}
              itemStyle={{ color: '#FFFFFF' }}
              labelFormatter={(label, payload) => payload?.[0]?.payload?.period || label}
              formatter={(value, name, props) => {
                if (name === 'bandBase' || value === null || value === undefined) return [null, null];
                if (name === 'bandSpan') {
                  const row = props?.payload;
                  if (row?.lower == null || row?.upper == null) return [null, null];
                  return [`${row.lower.toLocaleString()} – ${row.upper.toLocaleString()}`, 'Likely Range'];
                }
                return [Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 }), name === 'actual' ? 'Past Actual' : 'Expected Next'];
              }}
            />
            <Legend
              wrapperStyle={{ fontSize: '11px', paddingTop: '8px', color: '#8A8D94' }}
              formatter={(value) => {
                if (value === 'bandBase') return null;
                if (value === 'bandSpan') return 'Likely Range';
                if (value === 'actual') return 'Past Actual';
                if (value === 'forecastLine') return 'Expected Next';
                return value;
              }}
            />
            <Area type="monotone" dataKey="bandBase" stackId="band" stroke="none" fill="transparent" legendType="none" isAnimationActive={false} />
            <Area type="monotone" dataKey="bandSpan" stackId="band" stroke="none" fill="#2A9D8F" fillOpacity={0.14} isAnimationActive={false} />
            <Line type="monotone" dataKey="actual" stroke="#3B82F6" strokeWidth={2.3} dot={{ r: 2.5, fill: '#3B82F6' }} connectNulls={false} isAnimationActive={false} />
            <Line
              type="monotone"
              dataKey="forecastLine"
              stroke="#F4B43A"
              strokeWidth={2.6}
              strokeDasharray="6 4"
              dot={(props) => {
                const { cx, cy, index } = props;
                if (!cx || !cy) return null;
                if (index === data.length - 1) {
                  const val = data[index]?.forecastLine;
                  return (
                    <g key={`end-${index}`}>
                      <circle cx={cx} cy={cy} r={6} fill="rgba(244,180,58,0.28)" />
                      <circle cx={cx} cy={cy} r={3.5} fill="#F4B43A" />
                      {val !== null && val !== undefined && (
                        <g>
                          <rect x={cx - 46} y={cy - 34} width={46} height={18} rx={9} fill="#111216" />
                          <text x={cx - 23} y={cy - 22} textAnchor="middle" fill="#FFFFFF" fontSize="10" fontWeight="600">
                            {fmtTick(val)}
                          </text>
                        </g>
                      )}
                    </g>
                  );
                }
                return <circle key={`fdot-${index}`} cx={cx} cy={cy} r={2} fill="#F4B43A" />;
              }}
              connectNulls={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
