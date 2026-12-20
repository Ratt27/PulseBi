import React, { useEffect, useMemo, useRef, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import { runWhatIfSimulation } from '../api';
import { humanizeLabel } from '../utils/formatLabel';

export default function WhatIfSimulator({ sessionId, ml }) {
  const topControls = useMemo(() => {
    const ranges = ml.feature_ranges || {};
    const ordered = (ml.feature_importance || [])
      .map((f) => f.feature)
      .filter((f) => !f.startsWith('Calendar_') && ranges[f])
      .slice(0, 6);
    return ordered.map((feat) => ({ feature: feat, ...ranges[feat] }));
  }, [ml]);

  const initialValues = useMemo(() => {
    const vals = {};
    topControls.forEach((c) => {
      vals[c.feature] = c.type === 'numeric' ? c.median : c.default;
    });
    return vals;
  }, [topControls]);

  const [values, setValues] = useState(initialValues);
  const [simResult, setSimResult] = useState(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const debounceRef = useRef(null);

  useEffect(() => {
    setValues(initialValues);
  }, [initialValues]);

  useEffect(() => {
    if (!sessionId || topControls.length === 0) return;
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      setIsSimulating(true);
      try {
        const res = await runWhatIfSimulation({ sessionId, overrides: values });
        setSimResult(res);
      } catch {
        // silent
      } finally {
        setIsSimulating(false);
      }
    }, 120);
    return () => clearTimeout(debounceRef.current);
  }, [sessionId, values, topControls.length]);

  if (!topControls.length) return null;

  const deltaNum = Number(simResult?.delta || 0);

  return (
    <div id="strategy-section" className="halden-glass h-rise p-6" style={{ animationDelay: '300ms' }}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="halden-micro">Interactive</p>
          <h3 className="mt-1 text-[16px] font-semibold text-[#111216]">Test Your Strategy</h3>
          <p className="mt-0.5 text-[12px] text-[#8A8D94]">
            Slide any lever to preview how changes may shift your expected outcome.
          </p>
        </div>

        <button
          onClick={() => setValues(initialValues)}
          className="inline-flex items-center gap-1.5 rounded-full border border-[#111216]/10 bg-white/70 px-3.5 py-2 text-[12px] font-medium text-[#3A3C42] transition hover:bg-white hover:text-[#111216]"
        >
          <RotateCcw className="h-3.5 w-3.5" /> Reset
        </button>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="grid gap-3 sm:grid-cols-2 lg:col-span-8">
          {topControls.map((ctrl) => {
            const curVal = Number(values[ctrl.feature] ?? ctrl.median);
            const medVal = Number(ctrl.median || 0);
            const pctDiff =
              ctrl.type === 'numeric' && medVal !== 0
                ? Math.round(((curVal - medVal) / Math.abs(medVal)) * 100)
                : 0;
            return (
              <div key={ctrl.feature} className="rounded-[18px] border border-[#111216]/[0.07] bg-white/75 p-4">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <label htmlFor={`sim-${ctrl.feature}`} className="truncate text-[12px] font-medium text-[#111216]">
                    {humanizeLabel(ctrl.feature)}
                  </label>
                  {ctrl.type === 'numeric' && (
                    <span className="halden-num shrink-0 rounded-full bg-[#FDF0D3] px-2.5 py-0.5 text-[11px] font-semibold text-[#8A5A00]">
                      {curVal.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                      {pctDiff !== 0 ? ` (${pctDiff > 0 ? '+' : ''}${pctDiff}%)` : ''}
                    </span>
                  )}
                </div>

                {ctrl.type === 'numeric' ? (
                  <>
                    <input
                      id={`sim-${ctrl.feature}`}
                      type="range"
                      min={ctrl.min}
                      max={ctrl.max}
                      step={ctrl.step}
                      value={curVal}
                      onChange={(e) =>
                        setValues((prev) => ({ ...prev, [ctrl.feature]: Number(e.target.value) }))
                      }
                      className="halden-slider w-full"
                    />
                    <div className="halden-num mt-1.5 flex justify-between text-[10px] text-[#8A8D94]">
                      <span>{ctrl.min.toLocaleString()}</span>
                      <span>Typical {ctrl.median.toLocaleString()}</span>
                      <span>{ctrl.max.toLocaleString()}</span>
                    </div>
                  </>
                ) : (
                  <select
                    id={`sim-${ctrl.feature}`}
                    value={values[ctrl.feature] ?? ctrl.default}
                    onChange={(e) =>
                      setValues((prev) => ({ ...prev, [ctrl.feature]: e.target.value }))
                    }
                    className="mt-1 w-full appearance-none rounded-full border border-[#111216]/12 bg-white px-4 py-2 pr-9 text-[12px] font-medium text-[#111216] focus:border-[#111216]/30 focus:outline-none"
                  >
                    {ctrl.options.map((opt) => (
                      <option key={opt} value={opt}>{opt}</option>
                    ))}
                  </select>
                )}
              </div>
            );
          })}
        </div>

        {/* Ink Result Card */}
        <div className="flex flex-col justify-between rounded-[20px] bg-[#14151A] p-6 text-white shadow-[0_18px_36px_-18px_rgba(17,18,22,0.55)] lg:col-span-4">
          <div>
            <span className="inline-flex rounded-full bg-[#F4B43A] px-2.5 py-0.5 text-[10.5px] font-semibold text-[#111216]">
              {isSimulating ? 'Updating…' : 'Estimated Outcome'}
            </span>
            <p className="mt-4 text-[12px] text-white/55">
              {simResult?.unit_label
                ? humanizeLabel(simResult.unit_label.replace(' Risk (%)', '')) +
                  (simResult.unit_label.includes('(%)') ? ' Likelihood (%)' : '')
                : humanizeLabel(ml.target_column)}
            </p>
            <p className="halden-num mt-1 text-[44px] font-light leading-none tracking-tight text-white">
              {typeof simResult?.simulated_prediction === 'number'
                ? simResult.simulated_prediction.toLocaleString(undefined, { maximumFractionDigits: 2 })
                : simResult?.simulated_prediction ?? '—'}
              {simResult?.unit_label?.includes('(%)') ? '%' : ''}
            </p>
          </div>

          <div className="mt-6 space-y-2 border-t border-white/10 pt-4 text-[12px]">
            <div className="flex items-center justify-between">
              <span className="text-white/50">Current Typical</span>
              <span className="halden-num text-white/90">
                {typeof simResult?.baseline_prediction === 'number'
                  ? simResult.baseline_prediction.toLocaleString(undefined, { maximumFractionDigits: 2 })
                  : simResult?.baseline_prediction ?? '—'}
                {simResult?.unit_label?.includes('(%)') ? '%' : ''}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-white/50">Shift</span>
              <span className="halden-num rounded-full bg-white/10 px-2.5 py-0.5 font-semibold text-[#F4B43A]">
                {deltaNum >= 0 ? '+' : ''}
                {deltaNum.toFixed(2)} ({Number(simResult?.delta_pct || 0) >= 0 ? '+' : ''}
                {Number(simResult?.delta_pct || 0).toFixed(1)}%)
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
