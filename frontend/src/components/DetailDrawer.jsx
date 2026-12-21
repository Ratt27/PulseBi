import React, { useEffect, useState } from 'react';
import { Check, Loader2, X } from 'lucide-react';
import {
  formatCallBadge,
  formatMetricValue,
  formatProbabilityLabel,
  formatSignedDelta,
  humanizeLabel,
  isCurrencyColumn,
} from '../utils/formatLabel';

const STATUS_LABEL = { High: 'Urgent', Medium: 'Watch', Low: 'On Track' };

export default function DetailDrawer({ item, isReviewed, onMarkReviewed, onClose, targetCol, outcomeMeta, targetUnit }) {
  const [ctaState, setCtaState] = useState(isReviewed ? 'done' : 'idle');

  useEffect(() => {
    setCtaState(isReviewed ? 'done' : 'idle');
  }, [item?.id, isReviewed]);

  useEffect(() => {
    if (!item) return;
    const onEsc = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, [item, onClose]);

  if (!item) return null;

  const handleMark = () => {
    if (ctaState !== 'idle') return;
    setCtaState('loading');
    setTimeout(() => {
      setCtaState('done');
      onMarkReviewed?.(item.id);
    }, 580);
  };

  const prio = item.priority || 'Medium';
  const isClassification = Boolean(outcomeMeta?.is_classification);
  const isMulticlass = Boolean(outcomeMeta?.is_multiclass);
  const unitFmt = !isClassification ? (targetUnit || isCurrencyColumn(targetCol)) : null;
  const confNum = typeof item.confidence === 'number'
    ? item.confidence
    : (!isMulticlass && isClassification && typeof item.expected === 'number' ? item.expected : null);
  const confPct = confNum !== null ? Math.round(Math.max(0, Math.min(1, confNum)) * 100) : null;
  const barColor = prio === 'High' ? '#E5484D' : prio === 'Medium' ? '#F4B43A' : '#111216';
  const isMcMatch = isMulticlass
    ? String(item.actual ?? '').trim().toLowerCase() === String(item.expected ?? '').trim().toLowerCase()
    : true;
  const deltaVal =
    typeof item.delta === 'number'
      ? item.delta
      : typeof item.actual === 'number' && typeof item.expected === 'number'
      ? item.actual - item.expected
      : null;
  const callMeta = isClassification ? formatCallBadge(item.delta, item.expected, outcomeMeta) : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#111216]/28 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="halden-glass h-rise relative w-full max-w-lg bg-white/90 p-7"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span
                className={`inline-flex rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold ${
                  prio === 'High'
                    ? 'bg-[#E5484D]/12 text-[#C8282E]'
                    : prio === 'Medium'
                    ? 'bg-[#F4B43A] text-[#111216]'
                    : 'bg-[#111216]/[0.06] text-[#3A3C42]'
                }`}
              >
                {STATUS_LABEL[prio] || prio}
              </span>
              <span className="text-[11.5px] text-[#8A8D94]">{item.category || 'Overview'}</span>
            </div>
            <h3 className="mt-2.5 text-[22px] font-medium leading-tight tracking-tight text-[#111216]">
              {item.title}
            </h3>
          </div>

          <button
            onClick={onClose}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#111216]/10 bg-white text-[#8A8D94] transition hover:text-[#111216]"
            aria-label="Close detail card"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {(item.actual !== undefined || item.expected !== undefined || item.impact) && (
          <div className={`mt-5 grid gap-3 ${deltaVal !== null ? 'grid-cols-3' : 'grid-cols-2'}`}>
            {item.actual !== undefined && (
              <div className="rounded-[16px] border border-[#111216]/[0.07] bg-white p-4">
                <p className="halden-micro">{outcomeMeta?.is_match ? 'Winner' : `Actual ${humanizeLabel(targetCol)}`}</p>
                <p
                  className={`halden-num mt-1.5 text-[22px] font-light ${
                    typeof item.actual === 'number' && item.actual < 0 ? 'text-[#E5484D]' : 'text-[#111216]'
                  }`}
                >
                  {typeof item.actual === 'number'
                    ? formatMetricValue(item.actual, unitFmt)
                    : String(item.actual)}
                </p>
              </div>
            )}
            {item.expected !== undefined && (
              <div className="rounded-[16px] border border-[#111216]/[0.07] bg-[#FDF0D3]/60 p-4">
                <p className="halden-micro text-[#8A5A00]">{outcomeMeta?.expected_header || 'Expected'}</p>
                <p className="halden-num mt-1.5 text-[22px] font-light text-[#111216]">
                  {isClassification && !isMulticlass && typeof item.expected === 'number'
                    ? `${Math.round(Math.max(0, Math.min(1, item.expected)) * 100)}%`
                    : typeof item.expected === 'number'
                    ? formatMetricValue(item.expected, unitFmt)
                    : String(item.expected)}
                </p>
                {isClassification && !isMulticlass && typeof item.expected === 'number' && (
                  <p className="mt-0.5 text-[10.5px] text-[#8A5A00]">
                    {formatProbabilityLabel(item.expected, outcomeMeta)}
                  </p>
                )}
              </div>
            )}
            {deltaVal !== null && (
              <div className="rounded-[16px] border border-[#111216]/[0.07] bg-white p-4">
                <p className="halden-micro">
                  {isMulticlass ? 'Match / Confidence' : isClassification ? (outcomeMeta?.call_header || 'Result vs Odds') : 'Difference'}
                </p>
                {isMulticlass ? (
                  <>
                    <p
                      className={`mt-1.5 text-[17px] font-semibold ${
                        !isMcMatch ? 'text-[#E5484D]' : (confPct ?? 0) < 78 ? 'text-[#8A5A00]' : 'text-[#111216]'
                      }`}
                    >
                      {!isMcMatch ? `Mismatch` : `${confPct ?? 85}% match`}
                    </p>
                    {confPct !== null && (
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#111216]/[0.08]">
                        <div className="h-full rounded-full" style={{ width: `${Math.max(8, confPct)}%`, background: barColor }} />
                      </div>
                    )}
                  </>
                ) : isClassification ? (
                  <>
                    <p
                      className={`mt-2 text-[17px] font-semibold ${
                        callMeta?.tone === 'urgent'
                          ? 'text-[#E5484D]'
                          : callMeta?.tone === 'watch'
                          ? 'text-[#8A5A00]'
                          : 'text-[#111216]'
                      }`}
                    >
                      {callMeta?.label}
                    </p>
                    {confPct !== null && (
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#111216]/[0.08]">
                        <div className="h-full rounded-full" style={{ width: `${Math.max(8, confPct)}%`, background: barColor }} />
                      </div>
                    )}
                  </>
                ) : (
                  <p
                    className={`halden-num mt-1.5 text-[22px] font-light ${
                      deltaVal < 0 ? 'text-[#E5484D]' : deltaVal > 0 ? 'text-[#15803D]' : 'text-[#111216]'
                    }`}
                  >
                    {formatSignedDelta(deltaVal, unitFmt)}
                  </p>
                )}
              </div>
            )}
          </div>
        )}

        {item.comment && (
          <div className="mt-4 rounded-[16px] border border-[#111216]/[0.07] bg-white p-4">
            <p className="halden-micro">Customer Note{item.source ? ` · ${item.source}` : ''}</p>
            <p className="mt-1.5 text-[13px] italic leading-relaxed text-[#3A3C42]">
              &ldquo;{item.comment}&rdquo;
            </p>
          </div>
        )}

        <div className="mt-5">
          <p className="halden-micro">What To Do Next</p>
          <p className="mt-2 text-[14px] leading-relaxed text-[#3A3C42]">
            {item.nextStepText || item.actionText}
          </p>
        </div>

        <div className="mt-6 flex items-center justify-between gap-3 border-t border-[#111216]/[0.07] pt-5">
          <span className="text-[11.5px] text-[#8A8D94]">{item.meta || 'Tracked in this session'}</span>

          <button
            onClick={handleMark}
            disabled={ctaState !== 'idle'}
            className="flex h-[42px] items-center justify-center rounded-full text-[12.5px] font-semibold transition-all"
            style={{
              width: ctaState === 'loading' ? '42px' : '168px',
              background: ctaState === 'done' ? '#F4B43A' : '#111216',
              color: ctaState === 'done' ? '#111216' : '#FFFFFF',
              transitionDuration: '380ms',
              transitionTimingFunction: 'cubic-bezier(0.34, 1.56, 0.64, 1)',
            }}
          >
            {ctaState === 'loading' ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : ctaState === 'done' ? (
              <span className="inline-flex items-center gap-1.5">
                <Check className="h-4 w-4 stroke-[2.5]" /> Reviewed
              </span>
            ) : (
              'Mark reviewed'
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
