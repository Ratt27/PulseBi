import React, { useMemo, useState } from 'react';
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  ArrowUpDown,
  Check,
  ChevronLeft,
  ChevronRight,
  LayoutGrid,
  RotateCcw,
  Table2,
  X,
} from 'lucide-react';
import {
  formatCallBadge,
  formatMetricValue,
  formatProbabilityLabel,
  formatRowItemLabel,
  formatSignedDelta,
  formatTargetClassValue,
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

const STATUS_ACCENT = {
  High: { border: '#E5484D', pill: 'pill-urgent', bar: '#E5484D', clueBg: 'bg-[#FFE4E6]/70 text-[#BE123C]' },
  Medium: { border: '#F4B43A', pill: 'pill-watch', bar: '#F4B43A', clueBg: 'bg-[#FEF3C7] text-[#92400E]' },
  Low: { border: '#10B981', pill: 'pill-on-track', bar: '#10B981', clueBg: 'bg-[#D1FAE5]/80 text-[#047857]' },
};

export default function PrescriptiveActionsTab({
  rows,
  columns,
  totalRows,
  targetCol,
  displayItemCol,
  outcomeMeta,
  targetUnit,
  groupedActions,
  groupColumn,
  priorityFilter,
  onPriorityFilterChange,
  searchQuery,
  onSearchChange,
  onOpenDetail,
  reviewedIds,
}) {
  const isClassification = Boolean(outcomeMeta?.is_classification);
  const isMulticlass = Boolean(outcomeMeta?.is_multiclass);
  const isBinary01 = Boolean(outcomeMeta?.is_binary_zero_one);
  const hasGroups = Array.isArray(groupedActions) && groupedActions.length > 0;

  const [viewMode, setViewMode] = useState(hasGroups ? 'grouped' : 'rows');
  const [activeGroupFilter, setActiveGroupFilter] = useState(null); // { column, value, label }
  const [doneGroups, setDoneGroups] = useState(() => new Set());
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
    cols.push(contextCol || '__item_label__');
    [targetCol, 'Predicted_Target', 'Prediction_Delta', 'Priority_Tier', 'Row_Prescription'].forEach((c) => {
      if (columns.includes(c)) cols.push(c);
    });
    return cols;
  }, [columns, contextCol, targetCol]);

  const filteredGroups = useMemo(() => {
    if (!hasGroups) return [];
    const q = (searchQuery || '').trim().toLowerCase();
    return groupedActions.filter((g) => {
      if (priorityFilter && priorityFilter !== 'All' && g.overall_status !== priorityFilter) return false;
      if (!q) return true;
      return (
        String(g.group_name || '').toLowerCase().includes(q) ||
        String(g.summary_headline || '').toLowerCase().includes(q) ||
        String(g.group_action || '').toLowerCase().includes(q) ||
        (g.top_drivers || []).some((d) => String(d).toLowerCase().includes(q))
      );
    });
  }, [groupedActions, hasGroups, priorityFilter, searchQuery]);

  const filteredRows = useMemo(() => {
    const q = (searchQuery || '').trim().toLowerCase();
    return rows.filter((r) => {
      if (priorityFilter && priorityFilter !== 'All' && r.Priority_Tier !== priorityFilter) return false;
      if (categoryFilter !== 'All' && r.Action_Category !== categoryFilter) return false;
      if (activeGroupFilter) {
        if (activeGroupFilter.column === 'Priority_Tier') {
          const mapRev = { Urgent: 'High', Watch: 'Medium', 'On Track': 'Low' };
          if (r.Priority_Tier !== (mapRev[activeGroupFilter.value] || activeGroupFilter.value)) return false;
        } else {
          if (String(r[activeGroupFilter.column] ?? '').trim() !== String(activeGroupFilter.value).trim()) return false;
        }
      }
      if (!q) return true;
      return Object.values(r).some((v) => String(v ?? '').toLowerCase().includes(q));
    });
  }, [rows, priorityFilter, categoryFilter, searchQuery, activeGroupFilter]);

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
    if (col === '__item_label__' || col === contextCol) return 'Item';
    if (col === targetCol) return outcomeMeta?.is_match ? 'Winner' : `Actual ${humanizeLabel(col)}`;
    if (col === 'Predicted_Target') return outcomeMeta?.expected_header || 'Expected';
    if (col === 'Prediction_Delta') return isMulticlass ? 'Match / Confidence' : isClassification ? (outcomeMeta?.call_header || 'Likelihood / Result') : 'Difference';
    if (col === 'Priority_Tier') return 'Status';
    if (col === 'Row_Prescription') return 'What To Do Next';
    return humanizeLabel(col);
  };

  const handleViewGroupRows = (grp) => {
    setActiveGroupFilter({ column: grp.group_column, value: grp.filter_value, label: grp.group_name });
    onPriorityFilterChange?.('All');
    setCategoryFilter('All');
    setPage(1);
    setViewMode('rows');
  };

  const toggleGroupDone = (groupId) => {
    setDoneGroups((prev) => {
      const next = new Set(prev);
      if (next.has(groupId)) next.delete(groupId);
      else next.add(groupId);
      return next;
    });
  };

  return (
    <div className="space-y-4">
      {/* Top Toolbar Card (Status Tabs, Category Dropdown, View Toggle) */}
      <div className="halden-glass h-rise px-6 pt-4" style={{ animationDelay: '160ms' }}>
        <div className="flex flex-wrap items-center justify-between gap-4">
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
                    isAct ? 'font-semibold text-[#111216]' : 'font-medium text-[#717684] hover:text-[#111216]'
                  }`}
                >
                  {t.label}
                  {isAct && (
                    <span className="h-fade-in absolute bottom-0 left-0 right-0 h-[2.5px] rounded-full bg-gradient-to-r from-[#3B82F6] to-[#6366F1]" />
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pb-3">
            {viewMode === 'rows' && (
              <select
                aria-label="Filter by category"
                value={categoryFilter}
                onChange={(e) => {
                  setCategoryFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-full border border-[#111216]/10 bg-white/85 px-3.5 py-1.5 text-[12px] font-medium text-[#3A3C42] focus:border-[#3B82F6]/40 focus:outline-none"
              >
                <option value="All">All Focus Areas</option>
                {categories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            )}

            {/* Sleek Pill Toggle: Grouped View (default) | All Rows */}
            {hasGroups && (
              <div className="inline-flex rounded-full border border-[#111216]/[0.08] bg-[#111216]/[0.04] p-0.5">
                <button
                  type="button"
                  onClick={() => setViewMode('grouped')}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[11.5px] font-semibold transition-all ${
                    viewMode === 'grouped'
                      ? 'bg-[#111216] text-white shadow-sm'
                      : 'text-[#717684] hover:text-[#111216]'
                  }`}
                >
                  <LayoutGrid className="h-3.5 w-3.5" /> Grouped View
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('rows')}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[11.5px] font-semibold transition-all ${
                    viewMode === 'rows'
                      ? 'bg-[#111216] text-white shadow-sm'
                      : 'text-[#717684] hover:text-[#111216]'
                  }`}
                >
                  <Table2 className="h-3.5 w-3.5" /> All Rows
                </button>
              </div>
            )}

            {(priorityFilter !== 'All' || categoryFilter !== 'All' || activeGroupFilter || (searchQuery || '').trim()) && (
              <button
                onClick={() => {
                  onPriorityFilterChange?.('All');
                  setCategoryFilter('All');
                  setActiveGroupFilter(null);
                  onSearchChange?.('');
                  setPage(1);
                }}
                className="inline-flex items-center gap-1 rounded-full border border-[#111216]/10 bg-white/75 px-3 py-1.5 text-[12px] font-medium text-[#3A3C42] hover:bg-white"
              >
                <RotateCcw className="h-3 w-3" /> Reset
              </button>
            )}
          </div>
        </div>
      </div>

      {/* GROUPED ACTION CARDS VIEW (Default) */}
      {viewMode === 'grouped' && hasGroups ? (
        <div className="space-y-3">
          {groupColumn && (
            <div className="flex flex-wrap items-center justify-between gap-2 px-1">
              <p className="text-[12.5px] text-[#717684]">
                Showing <strong className="text-[#111216]">{filteredGroups.length}</strong> action group{filteredGroups.length !== 1 ? 's' : ''} organized by{' '}
                <span className="pill-info rounded-full px-2 py-0.5 text-[11px] font-semibold">
                  {humanizeLabel(groupColumn)}
                </span>
              </p>
            </div>
          )}

          {filteredGroups.length > 0 ? (
            <div className="grid gap-4 md:grid-cols-2">
              {filteredGroups.map((grp, idx) => {
                const st = STATUS_ACCENT[grp.overall_status] || STATUS_ACCENT.Low;
                const sb = grp.status_breakdown || { urgent_count: 0, watch_count: 0, on_track_count: 0 };
                const total = Math.max(grp.record_count || 1, 1);
                const uPct = (sb.urgent_count / total) * 100;
                const wPct = (sb.watch_count / total) * 100;
                const oPct = (sb.on_track_count / total) * 100;
                const isDone = doneGroups.has(grp.group_id);

                return (
                  <article
                    key={grp.group_id}
                    className="halden-glass h-rise relative flex flex-col justify-between overflow-hidden p-5"
                    style={{
                      borderRadius: '20px',
                      borderLeft: `4px solid ${isDone ? '#10B981' : st.border}`,
                      animationDelay: `${120 + idx * 55}ms`,
                    }}
                  >
                    {/* Header */}
                    <div>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h3 className="truncate text-[18px] font-bold tracking-tight text-[#111216]">
                            {grp.group_name}
                          </h3>
                          <p className="mt-0.5 text-[11.5px] font-medium text-[#717684]">
                            {grp.comparison_label}
                          </p>
                        </div>

                        <div className="flex shrink-0 items-center gap-2">
                          <span className="pill-info halden-num rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                            {grp.record_count.toLocaleString()} records
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                              isDone ? 'pill-on-track' : st.pill
                            }`}
                          >
                            {isDone && <Check className="h-3 w-3" />}
                            {isDone ? 'Reviewed' : grp.overall_status_label}
                          </span>
                        </div>
                      </div>

                      {/* Key Comparison Strip: 3-segment status bar + Actual vs Expected */}
                      <div className="mt-4 rounded-[14px] bg-white/75 p-3 shadow-[0_0_0_1px_rgba(17,18,22,0.05)]">
                        <div className="flex h-2 w-full overflow-hidden rounded-full bg-[#111216]/[0.06]">
                          {uPct > 0 && <div style={{ width: `${uPct}%`, background: '#E5484D' }} title={`Urgent: ${sb.urgent_count}`} />}
                          {wPct > 0 && <div style={{ width: `${wPct}%`, background: '#F4B43A' }} title={`Watch: ${sb.watch_count}`} />}
                          {oPct > 0 && <div style={{ width: `${oPct}%`, background: '#2A9D8F' }} title={`On Track: ${sb.on_track_count}`} />}
                        </div>

                        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11.5px]">
                          <div className="flex flex-wrap items-center gap-3">
                            <span className="inline-flex items-center gap-1 font-medium text-[#BE123C] halden-num">
                              <span className="h-2 w-2 rounded-full bg-[#E5484D]" /> {sb.urgent_count}
                            </span>
                            <span className="inline-flex items-center gap-1 font-medium text-[#92400E] halden-num">
                              <span className="h-2 w-2 rounded-full bg-[#F4B43A]" /> {sb.watch_count}
                            </span>
                            <span className="inline-flex items-center gap-1 font-medium text-[#047857] halden-num">
                              <span className="h-2 w-2 rounded-full bg-[#2A9D8F]" /> {sb.on_track_count}
                            </span>
                          </div>

                          <div className="halden-num flex items-center gap-2 text-[12px]">
                            <span className="font-bold text-[#111216]">{grp.actual_display}</span>
                            <span className="text-[#717684]">vs</span>
                            <span className="font-medium text-[#3A3C42]">{grp.expected_display}</span>
                          </div>
                        </div>
                      </div>

                      {/* Overall Suggestion Box (White inner card) */}
                      <div className="mt-3.5 rounded-[16px] bg-white p-4 shadow-[0_0_0_1px_rgba(17,18,22,0.06)]">
                        <p className="text-[13.5px] font-semibold text-[#111216]">
                          {grp.summary_headline}
                        </p>

                        {grp.top_drivers && grp.top_drivers.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {grp.top_drivers.map((clue) => (
                              <span
                                key={clue}
                                className={`rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold ${st.clueBg}`}
                              >
                                {clue}
                              </span>
                            ))}
                          </div>
                        )}

                        <p className="mt-2.5 text-[12.5px] leading-relaxed text-[#3A3C42]">
                          {grp.group_action}
                        </p>
                      </div>
                    </div>

                    {/* Footer */}
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => handleViewGroupRows(grp)}
                        className="inline-flex items-center gap-1.5 rounded-full border border-[#3B82F6]/25 bg-[#DBEAFE]/55 px-3.5 py-1.5 text-[12px] font-semibold text-[#1D4ED8] transition hover:bg-[#DBEAFE]"
                      >
                        View rows ({grp.record_count.toLocaleString()})
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>

                      <button
                        type="button"
                        onClick={() => toggleGroupDone(grp.group_id)}
                        className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-[12px] font-semibold transition-all ${
                          isDone
                            ? 'bg-[#F4B43A] text-[#111216]'
                            : 'bg-[#111216] text-white hover:bg-[#23252d]'
                        }`}
                      >
                        {isDone ? (
                          <>
                            <Check className="h-3.5 w-3.5 stroke-[2.5]" /> Done
                          </>
                        ) : (
                          'Mark group done'
                        )}
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="halden-glass p-12 text-center text-[13px] text-[#717684]">
              No groups match your current search or filter.
            </div>
          )}
        </div>
      ) : (
        /* ALL ROWS TABLE VIEW (Drill-down / Optional Inspection) */
        <div className="halden-glass h-rise overflow-hidden" style={{ animationDelay: '180ms' }}>
          {activeGroupFilter && (
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#111216]/[0.06] bg-[#DBEAFE]/40 px-5 py-2.5 text-[12px] text-[#1D4ED8]">
              <span>
                Showing rows for <strong>{activeGroupFilter.label}</strong>
              </span>
              <button
                type="button"
                onClick={() => setActiveGroupFilter(null)}
                className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 text-[11px] font-semibold text-[#1D4ED8] shadow-sm hover:bg-[#DBEAFE]"
              >
                <X className="h-3 w-3" /> Clear group filter
              </button>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-[#111216]/[0.06] text-[10.5px] uppercase tracking-[0.1em] text-[#717684]">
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
                  const absIdx = startIdx + idx;
                  const itemLabel = formatRowItemLabel(row, absIdx, contextCol);
                  const rowId = `row-${absIdx}-${itemLabel}`;
                  const done = reviewedIds?.has(rowId);
                  const prio = row.Priority_Tier || 'Low';
                  const barColor = prio === 'High' ? '#E5484D' : prio === 'Medium' ? '#F4B43A' : '#10B981';
                  const rowConf = typeof row.Predicted_Confidence === 'number'
                    ? row.Predicted_Confidence
                    : (!isMulticlass && typeof row.Predicted_Target === 'number' ? row.Predicted_Target : null);
                  return (
                    <tr
                      key={rowId}
                      onClick={() =>
                        onOpenDetail?.({
                          id: rowId,
                          title: itemLabel,
                          category: row.Action_Category || 'Action Plan',
                          priority: prio,
                          actual: isClassification && !isMulticlass ? formatTargetClassValue(row[targetCol], outcomeMeta) : row[targetCol],
                          expected: row.Predicted_Target,
                          confidence: rowConf,
                          delta: row.Prediction_Delta,
                          actionText: row.Row_Prescription,
                          meta: `${STATUS_LABEL[prio] || prio} item`,
                        })
                      }
                      className="cursor-pointer transition hover:bg-white"
                    >
                      {displayCols.map((col) => {
                        const val = row[col];
                        if (col === '__item_label__' || col === contextCol) {
                          return (
                            <td key={col} className="max-w-[230px] truncate px-5 py-3.5 font-medium text-[#111216]" title={itemLabel}>
                              {itemLabel}
                            </td>
                          );
                        }
                        if (col === 'Priority_Tier') {
                          return (
                            <td key={col} className="whitespace-nowrap px-5 py-3.5">
                              <span
                                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                  done
                                    ? 'bg-[#F4B43A] text-[#111216]'
                                    : val === 'High'
                                    ? 'pill-urgent'
                                    : val === 'Medium'
                                    ? 'pill-watch'
                                    : 'pill-on-track'
                                }`}
                              >
                                {done && <Check className="h-3 w-3" />}
                                {done ? 'Reviewed' : STATUS_LABEL[val] || val}
                              </span>
                            </td>
                          );
                        }
                        if (col === 'Prediction_Delta' && typeof val === 'number') {
                          if (isMulticlass) {
                            const isMatch = String(row[targetCol] ?? '').trim().toLowerCase() === String(row.Predicted_Target ?? '').trim().toLowerCase();
                            const pct = rowConf !== null ? Math.round(Math.max(0, Math.min(1, rowConf)) * 100) : (isMatch ? 85 : 40);
                            const lbl = !isMatch ? `Mismatch · ${pct}%` : pct >= 78 ? `${pct}% match` : `${pct}% close call`;
                            return (
                              <td key={col} className="whitespace-nowrap px-5 py-3.5">
                                <div className="flex items-center gap-2.5">
                                  <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#111216]/[0.08]">
                                    <div className="h-full rounded-full" style={{ width: `${Math.max(8, pct)}%`, background: barColor }} />
                                  </div>
                                  <span
                                    className={`halden-num text-[11.5px] font-semibold ${
                                      !isMatch ? 'text-[#BE123C]' : pct >= 78 ? 'text-[#047857]' : 'text-[#92400E]'
                                    }`}
                                  >
                                    {lbl}
                                  </span>
                                </div>
                              </td>
                            );
                          }
                          if (isClassification) {
                            const pct = rowConf !== null ? Math.round(Math.max(0, Math.min(1, rowConf)) * 100) : 50;
                            const call = formatCallBadge(val, row.Predicted_Target, outcomeMeta);
                            return (
                              <td key={col} className="whitespace-nowrap px-5 py-3.5">
                                <div className="flex items-center gap-2.5">
                                  <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#111216]/[0.08]">
                                    <div className="h-full rounded-full" style={{ width: `${Math.max(8, pct)}%`, background: barColor }} />
                                  </div>
                                  <span
                                    className={`inline-flex rounded-full px-2 py-0.5 text-[10.5px] font-semibold ${
                                      call.tone === 'urgent'
                                        ? 'pill-urgent'
                                        : call.tone === 'watch'
                                        ? 'pill-watch'
                                        : 'pill-on-track'
                                    }`}
                                  >
                                    {call.label}
                                  </span>
                                </div>
                              </td>
                            );
                          }
                          return (
                            <td
                              key={col}
                              className={`halden-num whitespace-nowrap px-5 py-3.5 font-semibold ${
                                val < 0 ? 'text-[#BE123C]' : val > 0 ? 'text-[#047857]' : 'text-[#3A3C42]'
                              }`}
                            >
                              {formatSignedDelta(val, unitFmt)}
                            </td>
                          );
                        }
                        if (col === 'Predicted_Target' && isClassification && !isMulticlass && typeof val === 'number') {
                          const pct = Math.round(Math.max(0, Math.min(1, val)) * 100);
                          return (
                            <td key={col} className="whitespace-nowrap px-5 py-3.5 font-medium text-[#111216]">
                              {outcomeMeta?.is_match ? formatProbabilityLabel(val, outcomeMeta) : `${pct}% chance`}
                            </td>
                          );
                        }
                        if (col === targetCol && (isBinary01 || (isClassification && !isMulticlass))) {
                          return (
                            <td
                              key={col}
                              className="whitespace-nowrap px-5 py-3.5 font-medium text-[#111216]"
                              title={outcomeMeta?.mapping_note || undefined}
                            >
                              {formatTargetClassValue(val, outcomeMeta)}
                            </td>
                          );
                        }
                        if ((col === targetCol || col === 'Predicted_Target') && typeof val === 'number') {
                          return (
                            <td
                              key={col}
                              className={`halden-num whitespace-nowrap px-5 py-3.5 font-medium ${
                                col === targetCol && val < 0 ? 'text-[#BE123C]' : 'text-[#111216]'
                              }`}
                            >
                              {formatMetricValue(val, unitFmt)}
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
                    <td colSpan={displayCols.length} className="px-5 py-12 text-center text-[13px] text-[#717684]">
                      No records match your current search or filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#111216]/[0.07] px-6 py-3.5 text-[12px] text-[#717684]">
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
      )}
    </div>
  );
}
