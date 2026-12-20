import React, { useState } from 'react';
import {
  LayoutDashboard,
  ListChecks,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
} from 'lucide-react';

const ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'actions', label: 'Action Plan', icon: ListChecks },
  { id: 'drivers', label: 'Key Drivers', icon: Sparkles },
  { id: 'forecast', label: 'Forecast', icon: TrendingUp },
  { id: 'strategy', label: 'Test Strategy', icon: SlidersHorizontal },
];

export default function FloatingRail({ activeNav, onSelectNav, disabled }) {
  const [expanded, setExpanded] = useState(false);
  const [hoveredIdx, setHoveredIdx] = useState(null);

  const activeIdx = Math.max(0, ITEMS.findIndex((it) => it.id === activeNav));
  const pillIdx = hoveredIdx !== null ? hoveredIdx : activeIdx;
  const ROW_H = 44;
  const ROW_GAP = 6;

  return (
    <>
      {/* Desktop Slim Floating Icon Rail */}
      <aside
        onMouseEnter={() => setExpanded(true)}
        onMouseLeave={() => {
          setExpanded(false);
          setHoveredIdx(null);
        }}
        className="pinea-glass anim-rail fixed left-4 top-1/2 z-40 hidden -translate-y-1/2 flex-col overflow-hidden p-2 lg:flex"
        style={{
          width: expanded ? '206px' : '62px',
          transition: 'width 420ms cubic-bezier(0.34, 1.56, 0.64, 1)',
          animationDelay: '80ms',
        }}
        aria-label="Primary navigation"
      >
        <div className="relative flex flex-col" style={{ gap: `${ROW_GAP}px` }}>
          {/* Gliding soft highlight pill */}
          <div
            className="pointer-events-none absolute left-0 right-0 rounded-full"
            style={{
              height: `${ROW_H}px`,
              transform: `translateY(${pillIdx * (ROW_H + ROW_GAP)}px)`,
              background: hoveredIdx !== null && hoveredIdx !== activeIdx
                ? 'rgba(255, 255, 255, 0.08)'
                : 'rgba(159, 214, 255, 0.16)',
              border: hoveredIdx !== null && hoveredIdx !== activeIdx
                ? '1px solid rgba(255, 255, 255, 0.10)'
                : '1px solid rgba(159, 214, 255, 0.32)',
              transition: 'transform 380ms cubic-bezier(0.34, 1.56, 0.64, 1), background-color 220ms ease',
            }}
          />

          {ITEMS.map((item, idx) => {
            const Icon = item.icon;
            const isActive = item.id === activeNav;
            return (
              <button
                key={item.id}
                disabled={disabled}
                onMouseEnter={() => setHoveredIdx(idx)}
                onClick={() => onSelectNav(item.id)}
                className={`relative z-10 flex items-center rounded-full px-3 text-left transition ${
                  disabled ? 'cursor-not-allowed opacity-40' : 'cursor-pointer'
                }`}
                style={{ height: `${ROW_H}px` }}
                title={!expanded ? item.label : undefined}
              >
                <span className="flex h-5 w-5 shrink-0 items-center justify-center">
                  <Icon
                    className={`h-[18px] w-[18px] transition-colors ${
                      isActive ? 'text-[#9FD6FF]' : 'text-white/60'
                    }`}
                    strokeWidth={isActive ? 2 : 1.6}
                  />
                </span>
                <span
                  className={`ml-3.5 whitespace-nowrap text-[13px] font-medium ${
                    isActive ? 'text-white' : 'text-white/75'
                  }`}
                  style={{
                    opacity: expanded ? 1 : 0,
                    transform: expanded ? 'translateX(0)' : 'translateX(-10px)',
                    transition: `opacity 240ms ease ${expanded ? idx * 30 : 0}ms, transform 320ms cubic-bezier(0.16, 1, 0.3, 1) ${expanded ? idx * 30 : 0}ms`,
                  }}
                >
                  {item.label}
                </span>
              </button>
            );
          })}
        </div>
      </aside>

      {/* Mobile / Tablet Compact Pill Nav */}
      {!disabled && (
        <nav
          className="pinea-pill mx-auto flex max-w-fit flex-wrap items-center justify-center gap-1 p-1.5 lg:hidden"
          aria-label="Mobile navigation"
        >
          {ITEMS.slice(0, 3).map((item) => {
            const Icon = item.icon;
            const isActive = item.id === activeNav || (item.id === 'drivers' && (activeNav === 'forecast' || activeNav === 'strategy'));
            return (
              <button
                key={item.id}
                onClick={() => onSelectNav(item.id)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-[12px] font-medium transition ${
                  isActive ? 'bg-[#9FD6FF] text-[#06202E]' : 'text-white/65 hover:text-white'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
        </nav>
      )}
    </>
  );
}
