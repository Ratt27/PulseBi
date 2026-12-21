import React, { useEffect, useMemo, useRef, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import { runWhatIfSimulation } from '../api';
import { formatMetricValue, humanizeLabel, isCurrencyColumn } from '../utils/formatLabel';

function isBinaryControl(ctrl) {
  if (!ctrl) return false;
  if (ctrl.type === 'binary') return true;
  if (ctrl.type === 'numeric' && Number(ctrl.min) === 0 && Number(ctrl.max) === 1) return true;
  if (ctrl.type === 'categorical' && Array.isArray(ctrl.options) && ctrl.options.length === 2) {
    const low = new Set(ctrl.options.map((o) => String(o).trim().toLowerCase()));
    if (
      (low.has('yes') && low.has('no')) ||
      (low.has('true') && low.has('false')) ||
      (low.has('0') && low.has('1'))
    ) {
      return true;
    }
  }
  return false;
}

function getBinaryOptions(ctrl) {
  if (Array.isArray(ctrl.options) && ctrl.options.length === 2 && typeof ctrl.options[0] === 'object') {
    return ctrl.options;
  }
  if (ctrl.type === 'numeric' && Number(ctrl.min) === 0 && Number(ctrl.max) === 1) {
    return [
      { label: 'No', value: 0 },
      { label: 'Yes', value: 1 },
    ];
  }
  const opts = Array.isArray(ctrl.options) ? ctrl.options : ['No', 'Yes'];
  const neg = opts.find((o) => ['no', 'false', '0'].includes(String(o).trim().toLowerCase())) ?? opts[0];
  const pos = opts.find((o) => ['yes', 'true', '1'].includes(String(o).trim().toLowerCase())) ?? opts[1];
  return [
    { label: 'No', value: neg },
    { label: 'Yes', value: pos },
  ];
}

function normalizeOverrideValue(ctrl, rawVal) {
  if (isBinaryControl(ctrl)) {
    if (ctrl.is_binary_01 || (ctrl.type === 'numeric' && Number(ctrl.min) === 0 && Number(ctrl.max) === 1)) {
      const s = String(rawVal).trim().toLowerCase();
      return ['1', '1.0', 'yes', 'true'].includes(s) ? 1 : 0;
    }
    return rawVal;
  }
  if (ctrl.type === 'numeric') return Number(rawVal);
  return rawVal;
}

export default function WhatIfSimulator({ sessionId, ml, targetUnit }) {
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
      if (isBinaryControl(c)) {
        const rawDef = c.default !== undefined ? c.default : c.median ?? 0;
        vals[c.feature] = normalizeOverrideValue(c, rawDef);
      } else if (c.type === 'numeric') {
        vals[c.feature] = c.median;
      } else {
        vals[c.feature] = c.default;
      }
    });
    return vals;
  }, [topControls]);

  const [values, setValues] = useState(initialValues);
  const [simResult, setSimResult] = useState(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [simError, setSimError] = useState('');
  const debounceRef = useRef(null);

  useEffect(() => {
    setValues(initialValues);
  }, [initialValues]);

  useEffect(() => {
    if (!sessionId || topControls.length === 0) return;
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      setIsSimulating(true);
      setSimError('');
      try {
        const payload = {};
        topControls.forEach((ctrl) => {
          payload[ctrl.feature] = normalizeOverrideValue(ctrl, values[ctrl.feature]);
        });
        const res = await runWhatIfSimulation({ sessionId, overrides: payload });
        setSimResult(res);
      } catch (err) {
        setSimError(err?.message || 'Unable to update simulation right now.');
      } finally {
        setIsSimulating(false);
      }
    }, 150);
    return () => clearTimeout(debounceRef.current);
  }, [sessionId, values, topControls]);

  if (!topControls.length) return null;

  const isCls = Boolean(simResult?.is_classification || ml.problem_type === 'classification');
  const unitFmt = !isCls ? (targetUnit || isCurrencyColumn(ml.target_column)) : null;
  const deltaPctNum = Number(simResult?.delta_pct || 0);
  const topClasses = Array.isArray(simResult?.top_classes) ? simResult.top_classes.slice(0, 3) : [];

  return (
    <div id="strategy-section" className="halden-glass h-rise p-6" style={{ animationDelay: '300ms' }}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="inline-flex rounded-full bg-[#E0E7FF] px-2.5 py-0.5 text-[10.5px] font-semibold text-[#4338CA]">
            Interactive · AI Simulator
          </span>
          <h3 className="mt-1.5 text-[16px] font-semibold text-[#111216]">Test Your Strategy</h3>
          <p className="mt-0.5 text-[12px] text-[#8A8D94]">
            Flip any toggle or slide a lever to see how your expected outcome shifts live.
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
            const binary = isBinaryControl(ctrl);
            if (binary) {
              const opts = getBinaryOptions(ctrl);
              const curNorm = normalizeOverrideValue(ctrl, values[ctrl.feature]);
              return (
                <div key={ctrl.feature} className="flex flex-col justify-between rounded-[18px] border border-[#111216]/[0.07] bg-white/75 p-4">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className="truncate text-[12px] font-medium text-[#111216]">
                      {humanizeLabel(ctrl.feature)}
                    </span>
                    <span
                      className="text-[10.5px] font-medium text-[#8A8D94]"
                      title={ctrl.mapping_note || undefined}
                    >
                      {opts.map((o) => o.label).join(' / ')}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-1 rounded-full border border-[#111216]/[0.08] bg-[#111216]/[0.04] p-1">
                    {opts.map((opt) => {
                      const active = String(curNorm) === String(opt.value);
                      return (
                        <button
                          key={opt.label}
                          type="button"
                          onClick={() =>
                            setValues((prev) => ({
                              ...prev,
                              [ctrl.feature]: normalizeOverrideValue(ctrl, opt.value),
                            }))
                          }
                          className={`rounded-full py-1.5 text-[12px] font-semibold transition-all ${
                            active
                              ? 'bg-[#F4B43A] text-[#111216] shadow-sm'
                              : 'text-[#6B6F76] hover:text-[#111216]'
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            }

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

        {/* Dark-Ink Estimated Outcome Card */}
        <div className="flex flex-col justify-between rounded-[20px] bg-gradient-to-br from-[#14151A] via-[#171925] to-[#1E1B3A] p-6 text-white shadow-[0_18px_36px_-18px_rgba(30,27,75,0.45)] lg:col-span-4">
          <div>
            <span className="inline-flex rounded-full bg-[#6366F1] px-2.5 py-0.5 text-[10.5px] font-semibold text-white">
              {isSimulating ? 'Updating…' : 'Estimated Outcome'}
            </span>
            <p className="mt-4 text-[12px] text-white/55">
              {humanizeLabel(ml.target_column)}
            </p>

            {isCls ? (
              <>
                <div className="mt-1.5 flex flex-wrap items-center gap-2.5">
                  <p className="text-[30px] font-semibold leading-tight tracking-tight text-white">
                    {simResult?.predicted_label || '—'}
                  </p>
                  {typeof simResult?.predicted_prob === 'number' && (
                    <span className="halden-num inline-flex rounded-full bg-[#F4B43A] px-2.5 py-0.5 text-[11px] font-semibold text-[#111216]">
                      {simResult.predicted_prob}% likely
                    </span>
                  )}
                </div>

                {topClasses.length > 0 && (
                  <div className="mt-5 space-y-2.5">
                    <p className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-white/45">
                      Top Possibilities
                    </p>
                    {topClasses.map((item, idx) => (
                      <div key={item.label}>
                        <div className="mb-1 flex items-center justify-between text-[11.5px]">
                          <span className={idx === 0 ? 'font-semibold text-white' : 'text-white/70'}>
                            {item.label}
                          </span>
                          <span className={`halden-num ${idx === 0 ? 'font-semibold text-[#F4B43A]' : 'text-white/55'}`}>
                            {item.prob}%
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/[0.12]">
                          <div
                            className="h-full rounded-full transition-all duration-300"
                            style={{
                              width: `${Math.max(item.prob, item.prob > 0 ? 4 : 0)}%`,
                              background: idx === 0 ? '#F4B43A' : 'rgba(255,255,255,0.55)',
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <p className="halden-num mt-1 text-[42px] font-light leading-none tracking-tight text-white">
                {typeof simResult?.simulated_prediction === 'number'
                  ? formatMetricValue(simResult.simulated_prediction, unitFmt)
                  : '—'}
              </p>
            )}

            {simError && (
              <p className="mt-3 rounded-xl bg-[#E5484D]/15 px-3 py-2 text-[11.5px] text-[#FCA5A5]">
                {simError}
              </p>
            )}
          </div>

          <div className="mt-6 space-y-2.5 border-t border-white/10 pt-4 text-[12px]">
            {isCls ? (
              <>
                <div className="flex items-center justify-between">
                  <span className="text-white/50">Usual Result</span>
                  <span className="font-medium text-white/90">
                    {simResult?.baseline_label || '—'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-white/50">Status</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      simResult?.changed
                        ? 'bg-[#F4B43A] text-[#111216]'
                        : 'bg-white/10 text-white/65'
                    }`}
                  >
                    {simResult?.changed ? 'Changed' : 'Unchanged'}
                  </span>
                </div>
              </>
            ) : (
              <>
                <div className="flex items-center justify-between">
                  <span className="text-white/50">Current Typical</span>
                  <span className="halden-num text-white/90">
                    {typeof simResult?.baseline_prediction === 'number'
                      ? formatMetricValue(simResult.baseline_prediction, unitFmt)
                      : '—'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-white/50">Shift</span>
                  <span
                    className={`halden-num rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      deltaPctNum < 0
                        ? 'bg-[#E5484D]/20 text-[#FCA5A5]'
                        : 'bg-white/10 text-[#F4B43A]'
                    }`}
                  >
                    {deltaPctNum >= 0 ? '+' : ''}
                    {deltaPctNum.toFixed(1)}%
                  </span>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
