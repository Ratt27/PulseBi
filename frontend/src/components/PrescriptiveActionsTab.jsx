import React, { useMemo, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Check,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
} from 'lucide-react';
import {
  formatCallBadge,
  formatMetricValue,
  formatProbabilityLabel,
  formatSignedDelta,
  humanizeLabel,
  isCurrencyColumn,
  pickDisplayItemCol,
} from '../utils/formatLabel';

const STATUS_LABEL = { High: 'Urgent', Medium: 'Watch', Low: 'On Track' };
const PRIORITY_RANK = { High: 0, Medium: 1, Low: 2 };
const TABS = [
  { id: 'All', label: 'All' },
  { id: 'High', label: 'Urgent' },
  { id: 'Medium', label: 'Watch' },
  { id: 'Low', label: 'On Track' },
];

export default function PrescriptiveActionsTab({
  rows,
  columns,
  totalRows,
  targetCol,
  displayItemCol,
  outcomeMeta,
  targetUnit,
  priorityFilter,
  onPriorityFilterChange,
  searchQuery,
  onSearchChange,
  onOpenDetail,
  reviewedIds,
}) {
  const isClassification = Boolean(outcomeMeta?.is_classification);
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [sortCol, setSortCol] = useState(isClassification ? 'Priority_Tier' : 'Prediction_Delta');
  const [sortDir, setSortDir] = useState('asc');
  const [pageSize, setPageSize] = useState(15);
  const [page, setPage] = useState(1);
  const unitFmt = !isClassification ? (targetUnit || isCurrencyColumn(targetCol)) : null;

  const categories = useMemo(() => {
    const s = new Set();
    rows.forEach((r) => {
      if (r.Action_Category) s.add(String(r.Action_Category));
    });
    return Array.from(s).sort();
  }, [rows]);

  const contextCol = useMemo(
    () => pickDisplayItemCol(columns, rows, targetCol, displayItemCol),
    [columns, rows, targetCol, displayItemCol]
  );

  const displayCols = useMemo(() => {
    const cols = [];
    if (contextCol) cols.push(contextCol);
    [targetCol, 'Predicted_Target', 'Prediction_Delta', 'Priority_Tier', 'Row_Prescription'].forEach((c) => {
      if (columns.includes(c)) cols.push(c);
    });
    return cols;
  }, [columns, contextCol, targetCol]);

  const filteredRows = useMemo(() => {
    const q = (searchQuery || '').trim().toLowerCase();
    return rows.filter((r) => {
      if (priorityFilter && priorityFilter !== 'All' && r.Priority_Tier !== priorityFilter) return false;
      if (categoryFilter !== 'All' && r.Action_Category !== categoryFilter) return false;
      if (!q) return true;
      return Object.values(r).some((v) => String(v ?? '').toLowerCase().includes(q));
    });
  }, [rows, priorityFilter, categoryFilter, searchQuery]);

  const sortedRows = useMemo(() => {
    const list = [...filteredRows];
    list.sort((a, b) => {
      const av = a[sortCol];
      const bv = b[sortCol];
      let cmp = 0;
      if (sortCol === 'Priority_Tier') cmp = (PRIORITY_RANK[av] ?? 9) - (PRIORITY_RANK[bv] ?? 9);
      else if (typeof av === 'number' && typeof bv === 'number') cmp = av - bv;
      else cmp = String(av ?? '').localeCompare(String(bv ?? ''), undefined, { numeric: true });
      return sortDir === 'asc' ? cmp : -cmp;
    });
    return list;
  }, [filteredRows, sortCol, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sortedRows.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * pageSize;
  const pageRows = sortedRows.slice(startIdx, startIdx + pageSize);

  const toggleSort = (col) => {
    if (sortCol === col) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    else {
      setSortCol(col);
      setSortDir(col === 'Priority_Tier' ? 'asc' : 'desc');
    }
    setPage(1);
  };

  const SortIcon = ({ col }) => {
    if (sortCol !== col) return <ArrowUpDown className="h-3 w-3 opacity-35" />;
    return sortDir === 'asc' ? <ArrowUp className="h-3 w-3 text-[#111216]" /> : <ArrowDown className="h-3 w-3 text-[#111216]" />;
  };

  const headerText = (col) => {
    if (col === targetCol) return outcomeMeta?.is_match ? 'Winner' : `Actual ${humanizeLabel(col)}`;
    if (col === 'Predicted_Target') return outcomeMeta?.expected_header || 'Expected';
    if (col === 'Prediction_Delta') return isClassification ? (outcomeMeta?.call_header || 'Result vs Odds') : 'Difference';
    if (col === 'Priority_Tier') return 'Status';
    if (col === 'Row_Prescription') return 'What To Do Next';
    if (col === contextCol) return 'Item';
    return humanizeLabel(col);
  };

  return (
    <div className="halden-glass h-rise overflow-hidden" style={{ animationDelay: '180ms' }}>
      {/* Tabs & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#111216]/[0.07] px-6 pt-4">
        <div className="flex items-center gap-5">
          {TABS.map((t) => {
            const isAct = (priorityFilter || 'All') === t.id;
            return (
              <button
                key={t.id}
                onClick={() => {
                  onPriorityFilterChange?.(t.id);
                  setPage(1);
                }}
                className={`relative pb-3.5 text-[12.5px] transition-colors ${
                  isAct ? 'font-semibold text-[#111216]' : 'font-medium text-[#8A8D94] hover:text-[#111216]'
                }`}
              >
                {t.label}
                {isAct && (
                  <span className="h-fade-in absolute bottom-0 left-0 right-0 h-[2px] rounded-full bg-[#111216]" />
                )}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2.5 pb-3">
          <select
            aria-label="Filter by category"
            value={categoryFilter}
            onChange={(e) => {
              setCategoryFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-full border border-[#111216]/10 bg-white/80 px-3.5 py-1.5 text-[12px] font-medium text-[#3A3C42] focus:border-[#111216]/25 focus:outline-none"
          >
            <option value="All">All Categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          {(priorityFilter !== 'All' || categoryFilter !== 'All' || (searchQuery || '').trim()) && (
            <button
              onClick={() => {
                onPriorityFilterChange?.('All');
                setCategoryFilter('All');
                onSearchChange?.('');
                setPage(1);
              }}
              className="inline-flex items-center gap-1 rounded-full border border-[#111216]/10 bg-white/60 px-3 py-1.5 text-[12px] font-medium text-[#3A3C42] hover:bg-white"
            >
              <RotateCcw className="h-3 w-3" /> Reset
            </button>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-[12.5px]">
          <thead>
            <tr className="border-b border-[#111216]/[0.06] text-[10.5px] uppercase tracking-[0.1em] text-[#8A8D94]">
              {displayCols.map((col) => (
                <th key={col} className="whitespace-nowrap px-5 py-3 font-semibold">
                  <button onClick={() => toggleSort(col)} className="inline-flex items-center gap-1.5 hover:text-[#111216]">
                    {headerText(col)} <SortIcon col={col} />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#111216]/[0.06]">
            {pageRows.map((row, idx) => {
              const rowId = `row-${startIdx + idx}-${row[contextCol] ?? idx}`;
              const done = reviewedIds?.has(rowId);
              return (
                <tr
                  key={rowId}
                  onClick={() =>
                    onOpenDetail?.({
                      id: rowId,
                      title: contextCol ? String(row[contextCol]) : `Record #${startIdx + idx + 1}`,
                      category: row.Action_Category || 'Action Plan',
                      priority: row.Priority_Tier,
                      actual: row[targetCol],
                      expected: row.Predicted_Target,
                      delta: row.Prediction_Delta,
                      actionText: row.Row_Prescription,
                      meta: `${STATUS_LABEL[row.Priority_Tier] || row.Priority_Tier} item`,
                    })
                  }
                  className="cursor-pointer transition hover:bg-white"
                >
                  {displayCols.map((col) => {
                    const val = row[col];
                    if (col === 'Priority_Tier') {
                      return (
                        <td key={col} className="whitespace-nowrap px-5 py-3.5">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                              done
                                ? 'bg-[#F4B43A] text-[#111216]'
                                : val === 'High'
                                ? 'bg-[#E5484D]/12 text-[#C8282E]'
                                : val === 'Medium'
                                ? 'bg-[#F4B43A] text-[#111216]'
                                : 'bg-[#111216]/[0.06] text-[#3A3C42]'
                            }`}
                          >
                            {done && <Check className="h-3 w-3" />}
                            {done ? 'Reviewed' : STATUS_LABEL[val] || val}
                          </span>
                        </td>
                      );
                    }
                    if (col === 'Prediction_Delta' && typeof val === 'number') {
                      if (isClassification) {
                        const call = formatCallBadge(val, row.Predicted_Target, outcomeMeta);
                        return (
                          <td key={col} className="whitespace-nowrap px-5 py-3.5">
                            <span
                              className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                call.tone === 'urgent'
                                  ? 'bg-[#E5484D]/12 text-[#C8282E]'
                                  : call.tone === 'watch'
                                  ? 'bg-[#FDF0D3] text-[#8A5A00]'
                                  : 'bg-[#111216]/[0.05] text-[#3A3C42]'
                              }`}
                            >
                              {call.label}
                            </span>
                          </td>
                        );
                      }
                      return (
                        <td
                          key={col}
                          className={`halden-num whitespace-nowrap px-5 py-3.5 font-semibold ${
                            val < 0 ? 'text-[#E5484D]' : val > 0 ? 'text-[#15803D]' : 'text-[#3A3C42]'
                          }`}
                        >
                          {formatSignedDelta(val, unitFmt)}
                        </td>
                      );
                    }
                    if (col === 'Predicted_Target' && isClassification && typeof val === 'number') {
                      return (
                        <td key={col} className="whitespace-nowrap px-5 py-3.5 font-medium text-[#111216]">
                          {formatProbabilityLabel(val, outcomeMeta)}
                        </td>
                      );
                    }
                    if ((col === targetCol || col === 'Predicted_Target') && typeof val === 'number') {
                      return (
                        <td
                          key={col}
                          className={`halden-num whitespace-nowrap px-5 py-3.5 font-medium ${
                            col === targetCol && val < 0 ? 'text-[#E5484D]' : 'text-[#111216]'
                          }`}
                        >
                          {formatMetricValue(val, unitFmt)}
                        </td>
                      );
                    }
                    if (col === contextCol) {
                      return (
                        <td key={col} className="max-w-[230px] truncate px-5 py-3.5 font-medium text-[#111216]" title={String(val ?? '')}>
                          {val ?? '—'}
                        </td>
                      );
                    }
                    if (col === 'Row_Prescription') {
                      return (
                        <td key={col} className="min-w-[260px] max-w-md px-5 py-3.5 leading-relaxed text-[#3A3C42]">
                          {val}
                        </td>
                      );
                    }
                    return (
                      <td key={col} className="halden-num whitespace-nowrap px-5 py-3.5 font-medium text-[#111216]">
                        {typeof val === 'number'
                          ? val.toLocaleString(undefined, { maximumFractionDigits: 2 })
                          : val ?? '—'}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
            {pageRows.length === 0 && (
              <tr>
                <td colSpan={displayCols.length} className="px-5 py-12 text-center text-[13px] text-[#8A8D94]">
                  No records match your current search or filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#111216]/[0.07] px-6 py-3.5 text-[12px] text-[#8A8D94]">
        <div className="flex items-center gap-2.5">
          <span>Rows:</span>
          <select
            aria-label="Rows per page"
            value={pageSize}
            onChange={(e) => {
              setPageSize(Number(e.target.value));
              setPage(1);
            }}
            className="rounded-full border border-[#111216]/10 bg-white/80 px-2.5 py-1 text-[11px] font-medium text-[#111216]"
          >
            {[15, 25, 50].map((sz) => (
              <option key={sz} value={sz}>{sz}</option>
            ))}
          </select>
          <span className="halden-num">
            {sortedRows.length > 0
              ? `${startIdx + 1}–${Math.min(startIdx + pageSize, sortedRows.length)} of ${sortedRows.length.toLocaleString()}`
              : '0 items'}
            {totalRows > rows.length ? ` (loaded ${rows.length.toLocaleString()})` : ''}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={safePage <= 1}
            className="inline-flex items-center gap-1 rounded-full border border-[#111216]/10 bg-white/70 px-3 py-1.5 font-medium text-[#111216] transition hover:bg-white disabled:opacity-35"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Back
          </button>
          <span className="halden-num px-2 font-medium text-[#3A3C42]">
            {safePage} / {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={safePage >= totalPages}
            className="inline-flex items-center gap-1 rounded-full border border-[#111216]/10 bg-white/70 px-3 py-1.5 font-medium text-[#111216] transition hover:bg-white disabled:opacity-35"
          >
            Next <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
