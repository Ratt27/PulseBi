import React, { useMemo, useState } from 'react';
import { Lightbulb, ShieldAlert, TrendingUp, Wallet, Zap } from 'lucide-react';

const PRIO_STYLES = {
  High: 'bg-rose-50 text-rose-700 ring-rose-200',
  Medium: 'bg-amber-50 text-amber-800 ring-amber-200',
  Low: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
};

const CAT_ICON = {
  'Revenue Growth': TrendingUp,
  'Churn Prevention': ShieldAlert,
  'Cost Optimization': Wallet,
};

export default function PrescriptiveCards({ prescriptive }) {
  const [filter, setFilter] = useState('All');
  const recs = prescriptive.dim_prescriptions || [];

  const filtered = useMemo(() => {
    if (filter === 'All') return recs;
    return recs.filter((r) => r.Priority === filter);
  }, [recs, filter]);

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Lightbulb className="h-5 w-5 text-amber-500" />
            <h2 className="text-lg font-bold text-slate-900">
              Prescriptive Action Plan — What To Do Next
            </h2>
          </div>
          <p className="text-xs text-slate-500">
            Exported to <code className="rounded bg-slate-100 px-1 py-0.5">Dim_Prescriptions.csv</code> for executive decision cards in Power BI
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
          {['All', 'High', 'Medium', 'Low'].map((tab) => (
            <button
              key={tab}
              onClick={() => setFilter(tab)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                filter === tab
                  ? 'bg-slate-900 text-white'
                  : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {filtered.map((rec) => {
          const CatIcon = CAT_ICON[rec.Category] || Zap;
          return (
            <article
              key={rec.Prescription_ID}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-bold text-slate-600">
                      {rec.Prescription_ID}
                    </span>
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold ring-1 ${
                        PRIO_STYLES[rec.Priority] || PRIO_STYLES.Medium
                      }`}
                    >
                      {rec.Priority} Priority
                    </span>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-slate-50 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600 ring-1 ring-slate-200">
                    <CatIcon className="h-3 w-3" />
                    {rec.Category}
                  </span>
                </div>

                <h3 className="mt-3 text-sm font-bold text-slate-900">{rec.Action_Title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{rec.Action_Text}</p>
              </div>

              <div className="mt-4 space-y-2.5 border-t border-slate-100 pt-3">
                <div className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs">
                  <span className="font-medium text-slate-500">Expected Impact</span>
                  <span className="font-bold text-slate-900 text-right">{rec.Expected_Impact}</span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                  <span>
                    Driver: <strong className="text-slate-700">{rec.Top_Driver}</strong> ({rec.Driver_Weight_Pct}%)
                  </span>
                  <span>
                    {rec.Records_Impacted.toLocaleString()} records &middot; Conf:{' '}
                    <strong className="text-slate-700">{rec.Confidence_Score}%</strong>
                  </span>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      {filtered.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          No {filter.toLowerCase()}-priority strategic recommendations for this filter.
        </div>
      )}
    </section>
  );
}
