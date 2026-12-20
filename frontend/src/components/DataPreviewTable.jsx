import React, { useMemo, useState } from 'react';
import { Search, Table2 } from 'lucide-react';

const BADGE = {
  High: 'bg-rose-50 text-rose-700 ring-rose-200',
  Medium: 'bg-amber-50 text-amber-800 ring-amber-200',
  Low: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
};

export default function DataPreviewTable({ columns, rows }) {
  const [query, setQuery] = useState('');
  const [prio, setPrio] = useState('All');

  // Keep table readable: first 4 key source columns + ML/prescriptive output columns
  const displayCols = useMemo(() => {
    const special = ['Predicted_Target', 'Prediction_Delta', 'Priority_Tier', 'Row_Prescription'];
    const base = columns.filter((c) => !special.includes(c) && c !== 'Action_Category').slice(0, 4);
    return [...base, ...special.filter((c) => columns.includes(c))];
  }, [columns]);

  const filteredRows = useMemo(() => {
    return rows.filter((r) => {
      if (prio !== 'All' && r.Priority_Tier !== prio) return false;
      if (!query.trim()) return true;
      const q = query.toLowerCase();
      return Object.values(r).some((v) => String(v ?? '').toLowerCase().includes(q));
    });
  }, [rows, query, prio]);

  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-5">
        <div>
          <div className="flex items-center gap-2">
            <Table2 className="h-4 w-4 text-slate-700" />
            <h2 className="text-base font-bold text-slate-900">
              Fact_Analytics Preview (Power BI Output)
            </h2>
          </div>
          <p className="text-xs text-slate-500">
            Showing top 20 prioritized rows from <code className="rounded bg-slate-100 px-1 py-0.5">Fact_Analytics.csv</code>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search segment or action..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs text-slate-800 focus:border-slate-900 focus:bg-white focus:outline-none"
            />
          </div>
          <select
            value={prio}
            onChange={(e) => setPrio(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 focus:border-slate-900 focus:outline-none"
          >
            <option value="All">All Priorities</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              {displayCols.map((col) => (
                <th key={col} className="whitespace-nowrap px-4 py-3">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filteredRows.map((row, idx) => (
              <tr key={idx} className="hover:bg-slate-50/70">
                {displayCols.map((col) => {
                  const val = row[col];
                  if (col === 'Priority_Tier') {
                    return (
                      <td key={col} className="whitespace-nowrap px-4 py-3">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-bold ring-1 ${
                            BADGE[val] || BADGE.Low
                          }`}
                        >
                          {val}
                        </span>
                      </td>
                    );
                  }
                  if (col === 'Row_Prescription') {
                    return (
                      <td key={col} className="min-w-[280px] max-w-md px-4 py-3 leading-relaxed text-slate-600">
                        {val}
                      </td>
                    );
                  }
                  return (
                    <td key={col} className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                      {typeof val === 'number'
                        ? val.toLocaleString(undefined, { maximumFractionDigits: 3 })
                        : val ?? '—'}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
