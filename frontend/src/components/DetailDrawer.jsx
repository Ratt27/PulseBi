import React, { useEffect, useState } from 'react';
import { Check, Loader2, X } from 'lucide-react';
import { humanizeLabel } from '../utils/formatLabel';

const STATUS_LABEL = { High: 'Urgent', Medium: 'Watch', Low: 'On Track' };

export default function DetailDrawer({ item, isReviewed, onMarkReviewed, onClose, targetCol }) {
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
          <div className="mt-5 grid grid-cols-2 gap-3">
            {item.actual !== undefined && (
              <div className="rounded-[16px] border border-[#111216]/[0.07] bg-white p-4">
                <p className="halden-micro">Actual {humanizeLabel(targetCol)}</p>
                <p className="halden-num mt-1.5 text-[24px] font-light text-[#111216]">
                  {typeof item.actual === 'number'
                    ? item.actual.toLocaleString(undefined, { maximumFractionDigits: 2 })
                    : String(item.actual)}
                </p>
              </div>
            )}
            {item.expected !== undefined && (
              <div className="rounded-[16px] border border-[#111216]/[0.07] bg-[#FDF0D3]/60 p-4">
                <p className="halden-micro text-[#8A5A00]">Expected Result</p>
                <p className="halden-num mt-1.5 text-[24px] font-light text-[#111216]">
                  {typeof item.expected === 'number'
                    ? item.expected.toLocaleString(undefined, { maximumFractionDigits: 2 })
                    : String(item.expected)}
                </p>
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
