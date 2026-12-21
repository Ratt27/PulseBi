import React from 'react';
import {
  LayoutDashboard,
  ListChecks,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
} from 'lucide-react';

const RAIL_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'actions', label: 'Action Plan', icon: ListChecks },
  { id: 'drivers', label: 'Key Drivers', icon: Sparkles },
  { id: 'forecast', label: 'Forecast', icon: TrendingUp },
  { id: 'strategy', label: 'Test Strategy', icon: SlidersHorizontal },
];

export default function DarkIconRail({ activeNav, onSelectNav, disabled, onResetHome, datasetName }) {
  const initial = datasetName ? datasetName.trim().charAt(0).toUpperCase() : 'D';

  return (
    <aside
      className="h-rise sticky top-4 hidden h-[calc(100vh-32px)] w-[56px] shrink-0 flex-col items-center justify-between bg-[#14151A] py-3.5 text-white shadow-[0_22px_44px_-18px_rgba(17,18,22,0.55)] lg:flex"
      style={{ borderRadius: '28px', animationDelay: '0ms' }}
      aria-label="Primary icon navigation"
    >
      {/* Top: white P monogram tile with tiny saffron dot */}
      <button
        onClick={onResetHome}
        title="PulseBI Insights"
        className="relative flex h-9 w-9 items-center justify-center rounded-[12px] bg-white text-[15px] font-semibold text-[#14151A] transition hover:scale-105"
        style={{ transitionTimingFunction: 'cubic-bezier(0.34, 1.56, 0.64, 1)' }}
      >
        P
        <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-[#14151A] bg-[#F4B43A]" />
      </button>

      {/* Middle: round icon buttons */}
      <nav className="flex flex-col items-center gap-2">
        {RAIL_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeNav === item.id;
          return (
            <button
              key={item.id}
              disabled={disabled}
              onClick={() => onSelectNav(item.id)}
              title={item.label}
              className={`flex h-9 w-9 items-center justify-center rounded-full transition-all duration-200 ${
                disabled
                  ? 'cursor-not-allowed opacity-35'
                  : isActive
                  ? 'bg-gradient-to-br from-[#F4B43A] to-[#F59E0B] text-[#14151A] shadow-[0_0_0_3px_rgba(244,180,58,0.28),0_6px_16px_-4px_rgba(244,180,58,0.65)]'
                  : 'text-white/55 hover:bg-white/10 hover:text-white'
              }`}
              style={{ transitionTimingFunction: 'cubic-bezier(0.34, 1.56, 0.64, 1)' }}
            >
              <Icon className="h-[17px] w-[17px]" strokeWidth={isActive ? 2.1 : 1.7} />
            </button>
          );
        })}
      </nav>

      {/* Bottom: vertical label + tiny dataset avatar dot */}
      <div className="flex flex-col items-center gap-3">
        <span
          className="select-none text-[8.5px] font-semibold tracking-[0.2em] text-white/40"
          style={{ writingMode: 'vertical-rl', transform: 'rotate(180deg)' }}
        >
          INSIGHTS · ON
        </span>
        <div
          title={datasetName || 'Dataset'}
          className="flex h-7 w-7 items-center justify-center rounded-full border border-white/15 bg-white/10 text-[10px] font-semibold text-white/85"
        >
          {initial}
        </div>
      </div>
    </aside>
  );
}
