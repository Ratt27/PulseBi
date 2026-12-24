import React, { useRef, useState } from 'react';
import {
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Database,
  Download,
  FileSpreadsheet,
  Hash,
  KeyRound,
  Loader2,
  Play,
  ShieldCheck,
  Sparkles,
  Tag,
  ToggleLeft,
  UploadCloud,
} from 'lucide-react';
import { getCleanedCsvUrl } from '../api';
import { humanizeLabel } from '../utils/formatLabel';

const TYPE_META = {
  date: { label: 'Date', icon: Calendar },
  numeric_kpi: { label: 'Number', icon: Hash },
  categorical: { label: 'Category', icon: Tag },
  binary: { label: 'Yes / No', icon: ToggleLeft },
  id: { label: 'ID', icon: KeyRound },
  text: { label: 'Notes', icon: Tag },
  context: { label: 'Context', icon: KeyRound },
};

const ROW_LIMITS = [
  { value: '', label: 'All rows' },
  { value: '300', label: '300-row sample' },
  { value: '1000', label: '1,000 rows' },
  { value: '5000', label: '5,000 rows' },
];

export default function UploadAndProfile({
  samples,
  sessionId,
  cleaningReport,
  activeProfile,
  datasetName,
  targetOverride,
  setTargetOverride,
  allowAdvancedTarget,
  setAllowAdvancedTarget,
  capOutliers,
  setCapOutliers,
  forecastHorizon,
  setForecastHorizon,
  maxRows,
  setMaxRows,
  onUploadFile,
  onLoadSample,
  onRunAnalysis,
  isLoadingProfile,
  isAnalyzing,
  hasResult,
}) {
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [showAllSteps, setShowAllSteps] = useState(false);

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) onUploadFile(file);
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) onUploadFile(file);
    e.target.value = '';
  };

  const cStats = cleaningReport?.stats;
  const statChips = cStats
    ? [
      cStats.banner_rows_removed > 0 && { label: `${cStats.banner_rows_removed} banner row${cStats.banner_rows_removed === 1 ? '' : 's'} skipped` },
      cStats.blank_rows_removed > 0 && { label: `${cStats.blank_rows_removed} blank row${cStats.blank_rows_removed === 1 ? '' : 's'} removed` },
      cStats.summary_rows_removed > 0 && { label: `${cStats.summary_rows_removed} total/footer row${cStats.summary_rows_removed === 1 ? '' : 's'} removed` },
      cStats.empty_cols_removed > 0 && { label: `${cStats.empty_cols_removed} empty col${cStats.empty_cols_removed === 1 ? '' : 's'} dropped` },
      cStats.merged_cells_filled > 0 && { label: `${cStats.merged_cells_filled} merged cell${cStats.merged_cells_filled === 1 ? '' : 's'} filled` },
      cStats.duplicates_removed > 0 && { label: `${cStats.duplicates_removed} duplicate${cStats.duplicates_removed === 1 ? '' : 's'} removed` },
      cStats.placeholders_cleared > 0 && { label: `${cStats.placeholders_cleared} placeholder${cStats.placeholders_cleared === 1 ? '' : 's'} cleared` },
      cStats.date_cols_formatted > 0 && { label: `${cStats.date_cols_formatted} date col${cStats.date_cols_formatted === 1 ? '' : 's'} formatted` },
      cStats.numeric_cols_formatted > 0 && { label: `${cStats.numeric_cols_formatted} number col${cStats.numeric_cols_formatted === 1 ? '' : 's'} cleaned` },
      cStats.total_missing_filled > 0 && { label: `${cStats.total_missing_filled} blank${cStats.total_missing_filled === 1 ? '' : 's'} filled` },
      cStats.sampled && { label: `Sampled ${cStats.final_rows.toLocaleString()} of ${cStats.original_rows_before_sample.toLocaleString()} rows`, highlight: true },
    ].filter(Boolean)
    : [];

  return (
    <section className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Dropzone + Row Limit Selector */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`halden-glass h-rise flex cursor-pointer flex-col items-center justify-center p-7 text-center transition lg:col-span-5 ${dragActive ? 'bg-white ring-2 ring-[#F4B43A]' : 'hover:bg-white/80'
            }`}
          style={{ animationDelay: '180ms' }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            className="hidden"
            onChange={handleFileChange}
          />
          <div className="mb-3.5 flex h-12 w-12 items-center justify-center rounded-[16px] bg-[#FDF0D3] text-[#8A5A00]">
            {isLoadingProfile ? <Loader2 className="h-5 w-5 animate-spin" /> : <UploadCloud className="h-5 w-5" />}
          </div>
          <p className="text-[15px] font-semibold text-[#111216]">Drop your CSV or Excel file here</p>
          <p className="mt-1 max-w-xs text-[12px] leading-relaxed text-[#8A8D94]">
            We automatically clean title banners, merged cells, blank rows, totals, duplicates, dates, and currencies before analysis.
          </p>

          <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
            <span className="inline-flex items-center gap-2 rounded-full bg-[#111216] px-4 py-2 text-[12px] font-medium text-white shadow-sm">
              <FileSpreadsheet className="h-3.5 w-3.5" />
              Choose File
            </span>

            <select
              aria-label="Row limit for testing"
              value={maxRows}
              onClick={(e) => e.stopPropagation()}
              onChange={(e) => setMaxRows(e.target.value)}
              className="rounded-full border border-[#111216]/12 bg-white px-3.5 py-2 pr-8 text-[11.5px] font-medium text-[#3A3C42] focus:border-[#111216]/30 focus:outline-none"
            >
              {ROW_LIMITS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Sample Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7">
          {samples.map((s, idx) => {
            const selected = datasetName === s.name;
            return (
              <button
                key={s.id}
                onClick={() => onLoadSample(s.id)}
                disabled={isLoadingProfile || isAnalyzing}
                className={`halden-glass h-rise group flex flex-col justify-between p-6 text-left transition hover:-translate-y-0.5 hover:bg-white/85 ${selected ? 'ring-2 ring-[#F4B43A]' : ''
                  }`}
                style={{ animationDelay: `${240 + idx * 70}ms` }}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex h-10 w-10 items-center justify-center rounded-[14px] bg-[#FDF0D3] text-[#8A5A00]">
                      <Database className="h-4 w-4" />
                    </div>
                    <span className="rounded-full bg-[#111216]/[0.06] px-2.5 py-1 text-[10.5px] font-semibold text-[#3A3C42]">
                      {s.badge}
                    </span>
                  </div>
                  <h3 className="mt-4 text-[15px] font-semibold text-[#111216]">{s.name}</h3>
                  <p className="mt-1.5 line-clamp-2 text-[12px] leading-relaxed text-[#8A8D94]">
                    {s.description}
                  </p>
                </div>
                <div className="halden-num mt-5 flex items-center justify-between border-t border-[#111216]/[0.07] pt-3.5 text-[11.5px] text-[#8A8D94]">
                  <span>{s.rows.toLocaleString()} records &middot; {s.cols} cols</span>
                  <span className="font-semibold text-[#111216]">Load &rarr;</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* PLAIN-ENGLISH CLEANING SUMMARY CARD (runs right after upload, before goal pick & dashboard) */}
      {cleaningReport && activeProfile && (
        <div className="halden-glass h-rise overflow-hidden" style={{ animationDelay: '160ms' }}>
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#111216]/[0.07] bg-white/55 px-6 py-5">
            <div className="flex min-w-0 flex-1 items-start gap-3.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[12px] bg-[#FDF0D3] text-[#8A5A00]">
                <Sparkles className="h-4.5 w-4.5" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="halden-micro text-[#8A5A00]">Automatic Cleanup Complete</p>
                  {cStats?.total_sheets > 1 && cStats?.sheet_selected && (
                    <span className="rounded-full bg-[#111216]/[0.06] px-2.5 py-0.5 text-[10.5px] font-medium text-[#3A3C42]">
                      Sheet: {cStats.sheet_selected}
                    </span>
                  )}
                </div>
                <p className="mt-1.5 text-[14.5px] font-semibold leading-snug text-[#111216]">
                  {cleaningReport.headline_summary}
                </p>

                {statChips.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {statChips.map((chip, i) => (
                      <span
                        key={i}
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${chip.highlight
                          ? 'bg-[#F4B43A] font-semibold text-[#111216]'
                          : 'border border-[#111216]/[0.08] bg-white text-[#3A3C42]'
                          }`}
                      >
                        <CheckCircle2 className="h-3 w-3 shrink-0 text-[#8A5A00]" />
                        {chip.label}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2">
              {sessionId && (
                <a
                  href={getCleanedCsvUrl(sessionId)}
                  className="inline-flex h-9 items-center gap-1.5 rounded-full border border-[#111216]/12 bg-white px-3.5 text-[12px] font-semibold text-[#111216] shadow-[0_1px_2px_rgba(17,18,22,0.05)] transition hover:bg-[#FDF0D3]"
                >
                  <Download className="h-3.5 w-3.5 text-[#8A5A00]" />
                  Download cleaned CSV
                </a>
              )}
              {cleaningReport.steps?.length > 1 && (
                <button
                  onClick={() => setShowAllSteps((v) => !v)}
                  className="inline-flex h-9 items-center gap-1 rounded-full px-3 text-[12px] font-medium text-[#8A8D94] transition hover:bg-white/80 hover:text-[#111216]"
                >
                  {showAllSteps ? 'Hide details' : 'See what changed'}
                  {showAllSteps ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                </button>
              )}
            </div>
          </div>

          {showAllSteps && cleaningReport.steps?.length > 0 && (
            <div className="border-b border-[#111216]/[0.07] bg-white/40 px-6 py-4">
              <ul className="grid gap-1.5 text-[12.5px] text-[#3A3C42] sm:grid-cols-2">
                {cleaningReport.steps.map((step, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#F4B43A]" />
                    <span>{step}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Column Overview + Goal Picker */}
          <div className="grid gap-6 p-6 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <div className="flex flex-wrap items-center gap-2.5">
                <p className="halden-micro">Clean Columns Ready</p>
                <span className="inline-flex items-center gap-1 rounded-full bg-[#F4B43A] px-2.5 py-0.5 text-[10.5px] font-semibold text-[#111216]">
                  <ShieldCheck className="h-3 w-3" />
                  {activeProfile.cleaned_shape.rows.toLocaleString()} rows &times; {activeProfile.cleaned_shape.cols} cols
                </span>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                {activeProfile.column_details.map((col) => {
                  const meta = TYPE_META[col.detected_type] || TYPE_META.categorical;
                  const Icon = meta.icon;
                  const isTarget = col.name === (targetOverride || activeProfile.selected_target);
                  return (
                    <div
                      key={col.name}
                      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[11.5px] font-medium ${isTarget
                        ? 'bg-[#F4B43A] font-semibold text-[#111216]'
                        : 'border border-[#111216]/[0.08] bg-white/70 text-[#3A3C42]'
                        }`}
                    >
                      <Icon className="h-3 w-3 shrink-0 opacity-75" />
                      <span>{col.display_name || humanizeLabel(col.name)}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col justify-between gap-4 rounded-[20px] border border-[#111216]/[0.07] bg-white/80 p-5 lg:col-span-5">
              <div className="space-y-4">
                <div>
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                    <label htmlFor="main-metric-select" className="text-[12.5px] font-semibold text-[#111216]">
                      What do you want to analyze or predict?
                    </label>
                    {activeProfile.advanced_candidate_targets?.length > 0 && (
                      <button
                        type="button"
                        onClick={() => {
                          const next = !allowAdvancedTarget;
                          setAllowAdvancedTarget?.(next);
                          if (!next) {
                            const eligSet = new Set((activeProfile.candidate_targets || []).map((c) => c.column));
                            if (!eligSet.has(targetOverride)) {
                              setTargetOverride(activeProfile.selected_target);
                            }
                          }
                        }}
                        className={`rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold transition ${allowAdvancedTarget
                          ? 'bg-[#E0E7FF] text-[#4338CA]'
                          : 'border border-[#111216]/10 bg-white/70 text-[#717684] hover:text-[#111216]'
                          }`}
                      >
                        {allowAdvancedTarget ? 'Hide advanced' : 'Advanced / Show all columns'}
                      </button>
                    )}
                  </div>
                  <select
                    id="main-metric-select"
                    value={targetOverride || activeProfile.selected_target}
                    onChange={(e) => setTargetOverride(e.target.value)}
                    className="w-full rounded-full border border-[#111216]/12 bg-white px-4 py-2.5 text-[13px] font-medium text-[#111216] focus:border-[#3B82F6]/45 focus:outline-none"
                  >
                    <optgroup label="Recommended Outcomes">
                      {activeProfile.candidate_targets.map((c) => (
                        <option key={c.column} value={c.column}>
                          {c.display_name || humanizeLabel(c.column)} ({c.type_label || 'Number'})
                        </option>
                      ))}
                    </optgroup>
                    {allowAdvancedTarget && activeProfile.advanced_candidate_targets?.length > 0 && (
                      <optgroup label="Advanced (demographics / extra categories)">
                        {activeProfile.advanced_candidate_targets.map((c) => (
                          <option key={c.column} value={c.column}>
                            {c.display_name || humanizeLabel(c.column)} ({c.reason || c.type_label})
                          </option>
                        ))}
                      </optgroup>
                    )}
                  </select>
                  {activeProfile.excluded_targets && Object.keys(activeProfile.excluded_targets).length > 0 && (
                    <p className="mt-1.5 text-[11px] text-[#717684]">
                      Filtered out {Object.keys(activeProfile.excluded_targets).length} ID, constant, date, or demographic column
                      {Object.keys(activeProfile.excluded_targets).length === 1 ? '' : 's'} to keep predictions meaningful.
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="horizon-slider" className="mb-1.5 block text-[11.5px] text-[#8A8D94]">
                    Projection Length: <span className="halden-num font-semibold text-[#111216]">{forecastHorizon} periods</span>
                  </label>
                  <input
                    id="horizon-slider"
                    type="range"
                    min={3}
                    max={18}
                    value={forecastHorizon}
                    onChange={(e) => setForecastHorizon(Number(e.target.value))}
                    className="halden-slider mt-1 w-full"
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <label className="inline-flex cursor-pointer items-center gap-2 text-[12px] text-[#3A3C42]">
                  <input
                    id="smooth-spikes-check"
                    type="checkbox"
                    checked={capOutliers}
                    onChange={(e) => setCapOutliers(e.target.checked)}
                    className="h-4 w-4 rounded accent-[#111216]"
                  />
                  Smooth unusual spikes
                </label>

                <button
                  onClick={onRunAnalysis}
                  disabled={isAnalyzing}
                  className="inline-flex items-center gap-2 rounded-full bg-[#111216] px-5 py-2.5 text-[12.5px] font-semibold text-white shadow-[0_8px_20px_-8px_rgba(17,18,22,0.5)] transition hover:bg-[#23252d] disabled:opacity-60"
                >
                  {isAnalyzing ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Analyzing…
                    </>
                  ) : (
                    <>
                      <Play className="h-3.5 w-3.5 fill-current" />
                      {hasResult ? 'Refresh Insights' : 'Analyze My Data'}
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
