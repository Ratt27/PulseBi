import React, { useEffect, useRef } from 'react';
import { Download, Search, Upload } from 'lucide-react';

export default function Header({
  datasetName,
  exportInfo,
  hasResult,
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  onOpenExport,
  onToggleUpload,
  showUploadPanel,
}) {
  const inputRef = useRef(null);

  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  return (
    <header className="relative z-30 mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 pt-5 sm:px-6 lg:pl-[94px] lg:pr-[106px]">
      {/* Top-Left: Monogram tile + Search pill */}
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <button
          onClick={onToggleUpload}
          title="PulseBI — Calm Business Insights"
          className="pinea-glass relative flex h-12 w-12 shrink-0 items-center justify-center rounded-[16px] transition hover:border-[#9FD6FF]/40"
        >
          <span className="text-lg font-light tracking-tight text-white/95">P</span>
          <span
            className="absolute right-2.5 top-2.5 h-1.5 w-1.5 rounded-full bg-[#9FD6FF]"
            style={{ boxShadow: '0 0 10px rgba(159,214,255,0.8)' }}
          />
        </button>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSearchSubmit?.();
          }}
          className="pinea-pill flex h-12 w-full max-w-md items-center gap-2.5 px-4 transition focus-within:border-[#9FD6FF]/45"
        >
          <Search className="h-4 w-4 shrink-0 text-white/45" />
          <input
            ref={inputRef}
            id="global-search"
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange?.(e.target.value)}
            placeholder="Search items, categories, actions…"
            className="w-full bg-transparent text-[13px] text-white/95 placeholder-white/40 focus:outline-none"
          />
          <kbd className="hidden shrink-0 rounded-full border border-white/15 bg-white/5 px-2 py-0.5 text-[10px] font-medium text-white/50 sm:inline-block">
            ⌘K
          </kbd>
        </form>

        {datasetName && (
          <span className="hidden truncate text-[12px] text-white/45 xl:inline-block">
            {datasetName}
          </span>
        )}
      </div>

      {/* Top-Right: Upload / New File & Export Report / Power BI */}
      <div className="flex shrink-0 items-center gap-2.5">
        <button
          onClick={onToggleUpload}
          className={`pinea-pill inline-flex h-11 items-center gap-2 px-4 text-[12px] font-medium transition ${
            hasResult && !showUploadPanel
              ? 'text-white/90 hover:border-[#9FD6FF]/40 hover:text-white'
              : 'border-[#9FD6FF]/40 bg-[#9FD6FF] text-[#06202E] hover:bg-[#b8e2ff]'
          }`}
          style={
            !hasResult || showUploadPanel
              ? { background: '#9FD6FF', color: '#06202E', borderColor: 'transparent' }
              : undefined
          }
        >
          <Upload className="h-3.5 w-3.5" />
          <span>{showUploadPanel && hasResult ? 'Back to Dashboard' : hasResult ? 'Upload / New File' : 'Upload File'}</span>
        </button>

        <button
          onClick={onOpenExport}
          disabled={!exportInfo}
          className={`pinea-pill inline-flex h-11 items-center gap-2 px-4 text-[12px] font-medium transition ${
            exportInfo
              ? 'text-white/85 hover:border-[#9FD6FF]/40 hover:text-white'
              : 'cursor-not-allowed opacity-40'
          }`}
        >
          <Download className="h-3.5 w-3.5 text-[#9FD6FF]" />
          <span className="hidden sm:inline">Export Report / Power BI</span>
          <span className="sm:hidden">Export</span>
        </button>
      </div>
    </header>
  );
}
