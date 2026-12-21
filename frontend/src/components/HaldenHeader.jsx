import React from 'react';
import { Download, Plus } from 'lucide-react';

const SEGMENTS = [
  { id: 'All', label: 'All' },
  { id: 'High', label: 'Urgent' },
  { id: 'Medium', label: 'Watch' },
];

export default function HaldenHeader({
  datasetName,
  pageTitle,
  takeaway,
  activeFilter,
  onSelectFilter,
  hasResult,
  showUploadPanel,
  onToggleUpload,
  exportInfo,
  onOpenExport,
}) {
  const segIdx = Math.max(0, SEGMENTS.findIndex((s) => s.id === activeFilter));

  return (
    <header className="h-rise flex flex-wrap items-end justify-between gap-4" style={{ animationDelay: '150ms' }}>
      <div className="min-w-0 max-w-2xl">
        <p className="text-[12px] font-medium text-[#8A8D94]">
          Workspace <span className="mx-1.5 text-[#111216]/25">/</span>
          <span className="text-[#3A3C42]">{datasetName || 'Upload Dataset'}</span>
        </p>
        <h1
          className="mt-1 text-[34px] font-medium leading-[1.08] text-[#111216]"
          style={{ letterSpacing: '-0.04em' }}
        >
          {pageTitle}
        </h1>
        {takeaway && (
          <p className="mt-1.5 text-[13.5px] leading-snug text-[#3A3C42]">
            {takeaway}
          </p>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        {/* Segmented control with sliding white pill */}
        {hasResult && !showUploadPanel && (
          <div className="relative inline-grid grid-cols-3 rounded-full border border-[#111216]/[0.07] bg-white/50 p-1 backdrop-blur">
            <div
              className="pointer-events-none absolute bottom-1 top-1 rounded-full bg-white shadow-[0_2px_8px_rgba(17,18,22,0.1)]"
              style={{
                width: 'calc((100% - 8px) / 3)',
                transform: `translateX(${segIdx * 100}%)`,
                left: '4px',
                transition: 'transform 340ms cubic-bezier(0.34, 1.56, 0.64, 1)',
              }}
            />
            {SEGMENTS.map((seg) => {
              const isAct = activeFilter === seg.id || (seg.id === 'All' && activeFilter === 'Low');
              return (
                <button
                  key={seg.id}
                  onClick={() => onSelectFilter(seg.id)}
                  className={`relative z-10 min-w-[68px] rounded-full px-3 py-1.5 text-[12px] transition-colors ${
                    isAct ? 'font-semibold text-[#111216]' : 'font-medium text-[#8A8D94] hover:text-[#111216]'
                  }`}
                >
                  {seg.label}
                </button>
              );
            })}
          </div>
        )}

        <button
          onClick={onToggleUpload}
          className="inline-flex h-10 items-center gap-1.5 rounded-full bg-[#111216] px-4 text-[12.5px] font-medium text-white shadow-[0_8px_20px_-8px_rgba(17,18,22,0.45)] transition hover:bg-[#23252d]"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>{showUploadPanel && hasResult ? 'Dashboard' : 'Upload file'}</span>
        </button>

        <button
          onClick={onOpenExport}
          disabled={!exportInfo}
          className={`inline-flex h-10 items-center gap-1.5 rounded-full border border-[#3B82F6]/25 bg-[#DBEAFE]/55 px-4 text-[12.5px] font-medium text-[#1D4ED8] transition ${
            exportInfo ? 'hover:bg-[#DBEAFE] hover:border-[#3B82F6]/45' : 'cursor-not-allowed opacity-40'
          }`}
        >
          <Download className="h-3.5 w-3.5" />
          <span>Export / Power BI</span>
        </button>
      </div>
    </header>
  );
}
