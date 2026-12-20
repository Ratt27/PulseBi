import React, { useState } from 'react';
import {
  Check,
  Copy,
  Download,
  FileSpreadsheet,
  FileText,
  FolderArchive,
  X,
} from 'lucide-react';
import { getDownloadUrl } from '../api';

export default function PowerBiExportModal({ isOpen, onClose, exportInfo, targetCol }) {
  const [copiedKey, setCopiedKey] = useState(null);

  if (!isOpen || !exportInfo) return null;

  const formulas = [
    {
      key: 'baseline',
      title: 'Current Average',
      code: `Baseline KPI =\nSELECTEDVALUE(Model_Metadata[Baseline_KPI], AVERAGE(Fact_Analytics[${targetCol}]))`,
    },
    {
      key: 'forecasted',
      title: 'Expected Next Period',
      code: `Forecasted KPI =\nSELECTEDVALUE(Model_Metadata[Forecasted_KPI], AVERAGE(Fact_Analytics[Predicted_Target]))`,
    },
    {
      key: 'uplift',
      title: 'Projected Change (%)',
      code: `Uplift % =\nDIVIDE([Forecasted KPI] - [Baseline KPI], ABS([Baseline KPI]), 0)`,
    },
    {
      key: 'urgent',
      title: 'Urgent Items Count',
      code: `High-Priority Action Count =\nCALCULATE(COUNTROWS(Fact_Analytics), Fact_Analytics[Priority_Tier] = "High")`,
    },
  ];

  const handleCopy = (key, text) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 1500);
  };

  const downloads = [
    { key: 'workbook', label: 'Complete Excel Report (.xlsx)', desc: 'Formatted workbook with summary, actions, and trends', icon: FileSpreadsheet, primary: true },
    { key: 'pbip_zip', label: 'Power BI Ready Package (.zip)', desc: 'Pre-built 3-page Power BI report ready to open', icon: FolderArchive, primary: true },
    { key: 'fact', label: 'Full Action List (.csv)', desc: 'Every record with expected results and next steps', icon: Download },
    { key: 'prescriptions', label: 'Top Recommendations (.csv)', desc: 'Executive priority summary table', icon: Download },
    { key: 'guide', label: 'Power BI Setup Guide (.md)', desc: 'Simple step-by-step instructions to connect', icon: FileText },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#111216]/30 p-4 backdrop-blur-sm" onClick={onClose}>
      <div
        className="halden-glass h-rise max-h-[88vh] w-full max-w-3xl overflow-y-auto bg-white/90 p-7"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[#111216]/[0.07] pb-4">
          <div>
            <h2 className="text-[22px] font-medium tracking-tight text-[#111216]">Export Report &amp; Power BI</h2>
            <p className="mt-0.5 text-[12px] text-[#8A8D94]">
              Download formatted spreadsheets or open the ready-made 3-page Power BI project.
            </p>
          </div>
          <button
            onClick={onClose}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#111216]/10 bg-white text-[#8A8D94] hover:text-[#111216]"
            aria-label="Close export modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-6 space-y-6">
          <div>
            <p className="halden-micro mb-3">Downloads</p>
            <div className="grid gap-3 sm:grid-cols-2">
              {downloads.map((d) => {
                const Icon = d.icon;
                return (
                  <a
                    key={d.key}
                    href={getDownloadUrl(d.key)}
                    className={`flex items-start gap-3 rounded-[18px] border p-4 transition ${
                      d.primary
                        ? 'border-[#111216] bg-[#111216] text-white hover:bg-[#23252d]'
                        : 'border-[#111216]/[0.08] bg-white/80 text-[#111216] hover:bg-white'
                    }`}
                  >
                    <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${d.primary ? 'text-[#F4B43A]' : 'text-[#8A5A00]'}`} />
                    <div>
                      <p className="text-[12.5px] font-semibold">{d.label}</p>
                      <p className={`mt-0.5 text-[11px] ${d.primary ? 'text-white/60' : 'text-[#8A8D94]'}`}>{d.desc}</p>
                    </div>
                  </a>
                );
              })}
            </div>
          </div>

          <div>
            <p className="halden-micro mb-3">Optional Power BI Formulas</p>
            <div className="grid gap-3 sm:grid-cols-2">
              {formulas.map((s) => (
                <div key={s.key} className="overflow-hidden rounded-[16px] border border-[#111216]/[0.08] bg-white">
                  <div className="flex items-center justify-between border-b border-[#111216]/[0.06] px-3.5 py-2">
                    <span className="text-[11.5px] font-semibold text-[#111216]">{s.title}</span>
                    <button
                      onClick={() => handleCopy(s.key, s.code)}
                      className="inline-flex items-center gap-1 rounded-full bg-[#FDF0D3] px-2.5 py-0.5 text-[10.5px] font-semibold text-[#8A5A00]"
                    >
                      {copiedKey === s.key ? (
                        <>
                          <Check className="h-3 w-3" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" /> Copy
                        </>
                      )}
                    </button>
                  </div>
                  <pre className="overflow-x-auto p-3.5 font-mono text-[10.5px] leading-relaxed text-[#3A3C42]">
                    {s.code}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
