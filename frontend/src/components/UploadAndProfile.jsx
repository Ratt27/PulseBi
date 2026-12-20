import React, { useRef, useState } from 'react';
import {
  Calendar,
  Database,
  FileSpreadsheet,
  Hash,
  KeyRound,
  Loader2,
  Play,
  ShieldCheck,
  Tag,
  ToggleLeft,
  UploadCloud,
} from 'lucide-react';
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

export default function UploadAndProfile({
  samples,
  activeProfile,
  datasetName,
  targetOverride,
  setTargetOverride,
  capOutliers,
  setCapOutliers,
  forecastHorizon,
  setForecastHorizon,
  onUploadFile,
  onLoadSample,
  onRunAnalysis,
  isLoadingProfile,
  isAnalyzing,
  hasResult,
}) {
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);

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

  return (
    <section className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`halden-glass h-rise flex cursor-pointer flex-col items-center justify-center p-8 text-center transition lg:col-span-5 ${
            dragActive ? 'bg-white ring-2 ring-[#F4B43A]' : 'hover:bg-white/80'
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
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-[16px] bg-[#FDF0D3] text-[#8A5A00]">
            {isLoadingProfile ? <Loader2 className="h-5 w-5 animate-spin" /> : <UploadCloud className="h-5 w-5" />}
          </div>
          <p className="text-[15px] font-semibold text-[#111216]">Drop your CSV or Excel file here</p>
          <p className="mt-1.5 max-w-xs text-[12px] leading-relaxed text-[#8A8D94]">
            Automatically handles currencies, dates, blank cells, title rows, and multi-sheet Excel workbooks.
          </p>
          <span className="mt-5 inline-flex items-center gap-2 rounded-full bg-[#111216] px-4 py-2 text-[12px] font-medium text-white shadow-sm">
            <FileSpreadsheet className="h-3.5 w-3.5" />
            Choose File
          </span>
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
                className={`halden-glass h-rise group flex flex-col justify-between p-6 text-left transition hover:-translate-y-0.5 hover:bg-white/85 ${
                  selected ? 'ring-2 ring-[#F4B43A]' : ''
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

      {/* File Check & Prominent Goal Dropdown */}
      {activeProfile && (
        <div className="halden-glass h-rise overflow-hidden" style={{ animationDelay: '220ms' }}>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#111216]/[0.07] px-6 py-3.5 text-[12px]">
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F4B43A] px-3 py-0.5 text-[11px] font-semibold text-[#111216]">
                <ShieldCheck className="h-3.5 w-3.5" />
                Data Health {activeProfile.cleaning_summary.data_quality_score}%
              </span>
              <span className="halden-num text-[#3A3C42]">
                <strong>{activeProfile.cleaned_shape.rows.toLocaleString()}</strong> rows &middot;{' '}
                <strong>{activeProfile.cleaned_shape.cols}</strong> columns
              </span>
              {activeProfile.cleaning_summary.missing_values_imputed > 0 && (
                <span className="text-[#8A8D94]">
                  Blanks filled: <strong className="text-[#111216]">{activeProfile.cleaning_summary.missing_values_imputed}</strong>
                </span>
              )}
              {activeProfile.sheet_info?.total_sheets > 1 && (
                <span className="rounded-full bg-[#111216]/[0.06] px-2.5 py-0.5 text-[11px] font-medium text-[#3A3C42]">
                  Sheet: {activeProfile.sheet_info.sheet_selected}{activeProfile.sheet_info.sampled ? ' (25K sample)' : ''}
                </span>
              )}
            </div>
          </div>

          <div className="grid gap-6 p-6 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <p className="halden-micro">Detected Columns</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {activeProfile.column_details.map((col) => {
                  const meta = TYPE_META[col.detected_type] || TYPE_META.categorical;
                  const Icon = meta.icon;
                  const isTarget = col.name === (targetOverride || activeProfile.selected_target);
                  return (
                    <div
                      key={col.name}
                      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[11.5px] font-medium ${
                        isTarget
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
                  <label htmlFor="main-metric-select" className="mb-1.5 block text-[12.5px] font-semibold text-[#111216]">
                    What do you want to analyze or predict?
                  </label>
                  <select
                    id="main-metric-select"
                    value={targetOverride || activeProfile.selected_target}
                    onChange={(e) => setTargetOverride(e.target.value)}
                    className="w-full rounded-full border border-[#111216]/12 bg-white px-4 py-2.5 text-[13px] font-medium text-[#111216] focus:border-[#111216]/35 focus:outline-none"
                  >
                    {activeProfile.candidate_targets.map((c) => (
                      <option key={c.column} value={c.column}>
                        {c.display_name || humanizeLabel(c.column)} ({c.type_label || 'Number'})
                      </option>
                    ))}
                  </select>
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
