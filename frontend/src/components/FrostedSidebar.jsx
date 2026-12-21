import React, { useEffect, useRef, useState } from 'react';
import {
  LayoutDashboard,
  ListChecks,
  Search,
  TrendingUp,
} from 'lucide-react';

export default function FrostedSidebar({
  datasetName,
  activeNav,
  onSelectNav,
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  statusCounts,
  activeFilter,
  onSelectFilter,
  urgentBadgeCount,
  badgeBumpKey,
  disabled,
}) {
  const searchRef = useRef(null);
  const [hoveredIdx, setHoveredIdx] = useState(null);

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const navRows = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'actions', label: 'Action Plan', icon: ListChecks, badge: urgentBadgeCount },
    { id: 'drivers', label: 'Key Drivers & Forecast', icon: TrendingUp },
  ];

  const activeRowIdx =
    activeNav === 'overview'
      ? 0
      : activeNav === 'actions'
      ? 1
      : 2;
  const pillIdx = hoveredIdx !== null ? hoveredIdx : activeRowIdx;
  const ROW_H = 38;
  const ROW_GAP = 4;

  const statusRows = [
    { id: 'Low', label: 'On Track', count: statusCounts?.Low ?? 0, dot: 'bg-[#10B981] h-pulse-dot', numCls: 'text-[#047857] font-semibold' },
    { id: 'Medium', label: 'Watch', count: statusCounts?.Medium ?? 0, dot: 'bg-[#F4B43A]', numCls: 'text-[#92400E] font-semibold' },
    { id: 'High', label: 'Urgent', count: statusCounts?.High ?? 0, dot: 'bg-[#E5484D]', numCls: 'text-[#BE123C] font-semibold' },
  ];

  return (
    <aside
      className="halden-glass h-rise sticky top-4 hidden h-[calc(100vh-32px)] w-[220px] shrink-0 flex-col justify-between p-4 lg:flex"
      style={{ animationDelay: '90ms' }}
      aria-label="Workspace sidebar"
    >
      <div className="space-y-5">
        {/* Workspace Header */}
        <div className="px-1 pt-1">
          <p className="text-[14px] font-semibold tracking-tight text-[#111216]">
            PulseBI Insights
          </p>
          <p className="mt-0.5 truncate text-[12px] text-[#8A8D94]" title={datasetName || 'No dataset loaded'}>
            {datasetName || 'Choose a spreadsheet'}
          </p>
        </div>

        {/* Search Pill (⌘K) */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSearchSubmit?.();
          }}
          className="flex h-9 items-center gap-2 rounded-full border border-[#111216]/[0.07] bg-white/75 px-3 shadow-[0_1px_2px_rgba(17,18,22,0.04)] transition focus-within:bg-white focus-within:ring-1 focus-within:ring-[#111216]/15"
        >
          <Search className="h-3.5 w-3.5 shrink-0 text-[#8A8D94]" />
          <input
            ref={searchRef}
            id="sidebar-search"
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange?.(e.target.value)}
            placeholder="Search…"
            className="w-full bg-transparent text-[12px] text-[#111216] placeholder-[#8A8D94] focus:outline-none"
          />
          <kbd className="shrink-0 rounded border border-[#111216]/10 bg-[#F1F2F3] px-1.5 py-0.5 text-[9.5px] font-medium text-[#8A8D94]">
            ⌘K
          </kbd>
        </form>

        {/* WORKSPACE Group with Gliding White Pill */}
        <div>
          <p className="halden-micro mb-2 px-2">Workspace</p>
          <div
            className="relative flex flex-col"
            style={{ gap: `${ROW_GAP}px` }}
            onMouseLeave={() => setHoveredIdx(null)}
          >
            {/* Gliding highlight pill */}
            {!disabled && (
              <div
                className="pointer-events-none absolute left-0 right-0 rounded-xl bg-white"
                style={{
                  height: `${ROW_H}px`,
                  transform: `translateY(${pillIdx * (ROW_H + ROW_GAP)}px)`,
                  boxShadow: '0 0 0 1px rgba(17,18,22,0.06), 0 4px 10px -4px rgba(17,18,22,0.12)',
                  transition: 'transform 340ms cubic-bezier(0.34, 1.56, 0.64, 1)',
                }}
              />
            )}

            {navRows.map((row, idx) => {
              const Icon = row.icon;
              const isActive = idx === activeRowIdx && !disabled;
              return (
                <button
                  key={row.id}
                  disabled={disabled}
                  onMouseEnter={() => !disabled && setHoveredIdx(idx)}
                  onClick={() => onSelectNav(row.id)}
                  className={`relative z-10 flex items-center justify-between gap-2 rounded-xl px-2.5 text-left text-[12.5px] transition-colors ${
                    disabled
                      ? 'cursor-not-allowed text-[#8A8D94]/60'
                      : isActive
                      ? 'font-semibold text-[#111216]'
                      : 'font-medium text-[#3A3C42] hover:text-[#111216]'
                  }`}
                  style={{ height: `${ROW_H}px` }}
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Icon className="h-[15px] w-[15px] shrink-0" strokeWidth={isActive ? 2.1 : 1.75} />
                    <span className="truncate">{row.label}</span>
                  </span>
                  {!disabled && typeof row.badge === 'number' && row.badge > 0 && (
                    <span
                      key={badgeBumpKey}
                      className="h-badge-bump inline-flex h-[18px] min-w-[20px] items-center justify-center rounded-full bg-[#F4B43A] px-1.5 text-[10px] font-bold text-[#111216] halden-num"
                    >
                      {row.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>

        {/* STATUS Group */}
        <div>
          <p className="halden-micro mb-2 px-2">Status</p>
          <div className="flex flex-col gap-1">
            {statusRows.map((st) => {
              const isSelected = activeFilter === st.id && !disabled;
              return (
                <button
                  key={st.id}
                  disabled={disabled}
                  onClick={() => onSelectFilter(isSelected ? 'All' : st.id)}
                  className={`flex h-9 items-center justify-between rounded-xl px-2.5 text-[12.5px] transition ${
                    disabled
                      ? 'cursor-not-allowed opacity-45'
                      : isSelected
                      ? 'bg-white font-semibold text-[#111216] shadow-[0_0_0_1px_rgba(17,18,22,0.06)]'
                      : 'font-medium text-[#3A3C42] hover:bg-white/60'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <span className={`h-2 w-2 rounded-full ${st.dot}`} />
                    {st.label}
                  </span>
                  <span className={`halden-num text-[12px] ${st.numCls}`}>
                    {disabled ? '—' : st.count.toLocaleString()}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Bottom subtle status */}
      <div className="border-t border-[#111216]/[0.07] px-2 pt-3 text-[11px] text-[#8A8D94]">
        <div className="flex items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-[#F4B43A]" />
          <span>{disabled ? 'Ready for a file' : 'Synced with Power BI'}</span>
        </div>
      </div>
    </aside>
  );
}
