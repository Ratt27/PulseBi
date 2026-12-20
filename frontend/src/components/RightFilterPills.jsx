import React from 'react';

const FILTERS = [
  { id: 'All', label: 'All' },
  { id: 'High', label: 'Urgent' },
  { id: 'Medium', label: 'Watch' },
  { id: 'Low', label: 'On Track' },
];

export default function RightFilterPills({ value, onChange, counts }) {
  return (
    <div
      className="fixed right-4 top-1/2 z-30 hidden -translate-y-1/2 flex-col items-end gap-2 lg:flex"
      aria-label="Priority filter pills"
    >
      {FILTERS.map((f, idx) => {
        const isActive = value === f.id;
        const count = counts?.[f.id];
        return (
          <button
            key={f.id}
            onClick={() => onChange(f.id)}
            className={`anim-pill-in flex items-center gap-2 rounded-full px-4 py-2 text-[12px] font-medium transition duration-200 ${
              isActive
                ? 'bg-[#9FD6FF] text-[#06202E] shadow-[0_8px_24px_rgba(159,214,255,0.32)]'
                : 'pinea-pill text-white/70 hover:border-[#9FD6FF]/40 hover:text-white'
            }`}
            style={{ animationDelay: `${180 + idx * 70}ms` }}
          >
            <span>{f.label}</span>
            {typeof count === 'number' && (
              <span
                className={`text-[10px] tabular-nums ${
                  isActive ? 'text-[#06202E]/75' : 'text-white/40'
                }`}
              >
                {count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
