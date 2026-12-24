import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, ArrowRight, RotateCcw } from 'lucide-react';
import {
  fetchSamples,
  loadSampleDataset,
  runAnalysis,
  uploadDatasetFile,
} from './api';
import DarkIconRail from './components/DarkIconRail';
import FrostedSidebar from './components/FrostedSidebar';
import HaldenHeader from './components/HaldenHeader';
import HaldenOverview from './components/HaldenOverview';
import PrescriptiveActionsTab from './components/PrescriptiveActionsTab';
import DriversForecastTab from './components/DriversForecastTab';
import UploadAndProfile from './components/UploadAndProfile';
import DetailDrawer from './components/DetailDrawer';
import PowerBiExportModal from './components/PowerBiExportModal';

export default function App() {
  const [samples, setSamples] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [datasetName, setDatasetName] = useState('');
  const [activeProfile, setActiveProfile] = useState(null);
  const [cleaningReport, setCleaningReport] = useState(null);
  const [maxRows, setMaxRows] = useState('');
  const [targetOverride, setTargetOverride] = useState('');
  const [allowAdvancedTarget, setAllowAdvancedTarget] = useState(false);
  const [capOutliers, setCapOutliers] = useState(true);
  const [forecastHorizon, setForecastHorizon] = useState(12);

  const [analysisResult, setAnalysisResult] = useState(null);
  const [animKey, setAnimKey] = useState(0);
  const [activeNav, setActiveNav] = useState('overview'); // overview | actions | drivers | forecast | strategy
  const [priorityFilter, setPriorityFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [showUploadPanel, setShowUploadPanel] = useState(true);
  const [selectedItem, setSelectedItem] = useState(null);
  const [resolvedIds, setResolvedIds] = useState(() => new Set());
  const [stripReviewed, setStripReviewed] = useState(false);
  const [stripDismissed, setStripDismissed] = useState(false);
  const [badgeBumpKey, setBadgeBumpKey] = useState(0);

  // Dark ink Undo toast
  const [toast, setToast] = useState(null); // { id, message, undoId }
  const toastTimerRef = useRef(null);

  const [isLoadingProfile, setIsLoadingProfile] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState('');
  const [showExportModal, setShowExportModal] = useState(false);

  useEffect(() => {
    fetchSamples()
      .then((res) => setSamples(res.samples || []))
      .catch(() =>
        setError('Unable to reach the local analytics service. Make sure python run.py is running and refresh.')
      );
  }, []);

  const showUndoToast = useCallback((message, undoId) => {
    clearTimeout(toastTimerRef.current);
    setToast({ message, undoId, key: Date.now() });
    toastTimerRef.current = setTimeout(() => {
      setToast(null);
    }, 6500);
  }, []);

  const handleUndo = useCallback(() => {
    if (!toast?.undoId) return;
    const undoId = toast.undoId;
    setResolvedIds((prev) => {
      const next = new Set(prev);
      next.delete(undoId);
      return next;
    });
    setBadgeBumpKey((k) => k + 1);
    setToast(null);
    clearTimeout(toastTimerRef.current);
  }, [toast]);

  const applyProfilePayload = (payload) => {
    setSessionId(payload.session_id);
    setDatasetName(payload.dataset_name);
    setActiveProfile(payload.profile);
    setCleaningReport(payload.cleaning_report || null);
    setTargetOverride(payload.profile.selected_target);
    setAllowAdvancedTarget(false);
    setAnalysisResult(null);
    setShowUploadPanel(true);
    setActiveNav('overview');
    setPriorityFilter('All');
    setResolvedIds(new Set());
    setStripReviewed(false);
    setStripDismissed(false);
    setToast(null);
    setError('');
  };

  const handleLoadSample = async (sampleId) => {
    setIsLoadingProfile(true);
    setError('');
    try {
      const payload = await loadSampleDataset(sampleId, maxRows ? Number(maxRows) : null);
      applyProfilePayload(payload);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoadingProfile(false);
    }
  };

  const handleUploadFile = async (file) => {
    setIsLoadingProfile(true);
    setError('');
    try {
      const payload = await uploadDatasetFile(file, maxRows ? Number(maxRows) : null);
      applyProfilePayload(payload);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoadingProfile(false);
    }
  };

  const handleRunAnalysis = async () => {
    if (!sessionId) return;
    setIsAnalyzing(true);
    setError('');
    try {
      const result = await runAnalysis({
        sessionId,
        targetOverride,
        capOutliers,
        forecastHorizon,
        allowAdvancedTarget,
      });
      setAnalysisResult(result);
      setActiveProfile(result.profile);
      setActiveNav('overview');
      setPriorityFilter('All');
      setShowUploadPanel(false);
      setResolvedIds(new Set());
      setStripReviewed(false);
      setStripDismissed(false);
      setAnimKey((k) => k + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleSelectNav = useCallback((navId) => {
    setShowUploadPanel(false);
    setActiveNav(navId);
    if (navId === 'forecast' || navId === 'strategy' || navId === 'drivers') {
      const targetId =
        navId === 'forecast'
          ? 'forecast-section'
          : navId === 'strategy'
            ? 'strategy-section'
            : 'drivers-section';
      setTimeout(() => {
        document.getElementById(targetId)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, []);

  const handleSearchChange = useCallback(
    (q) => {
      setSearchQuery(q);
      if (analysisResult && q.trim() && activeNav !== 'actions') {
        setShowUploadPanel(false);
        setActiveNav('actions');
      }
    },
    [analysisResult, activeNav]
  );

  const handleMarkDone = useCallback(
    (rec) => {
      const id = typeof rec === 'string' ? rec : rec.Prescription_ID;
      setResolvedIds((prev) => {
        const next = new Set(prev);
        next.add(id);
        return next;
      });
      setBadgeBumpKey((k) => k + 1);
      showUndoToast('Action marked done', id);
    },
    [showUndoToast]
  );

  const handleDismissAction = useCallback(
    (rec) => {
      const id = rec.Prescription_ID;
      setResolvedIds((prev) => {
        const next = new Set(prev);
        next.add(id);
        return next;
      });
      setBadgeBumpKey((k) => k + 1);
      showUndoToast('Action dismissed', id);
    },
    [showUndoToast]
  );

  const statusCounts = analysisResult?.prescriptive?.priority_counts || { High: 0, Medium: 0, Low: 0 };
  const allRecs = analysisResult?.dim_prescriptions || [];
  const unresolvedCount = allRecs.filter((r) => !resolvedIds.has(r.Prescription_ID)).length;

  const pageTitle = showUploadPanel && !analysisResult
    ? 'Welcome'
    : showUploadPanel
      ? 'Upload Dataset'
      : activeNav === 'actions'
        ? 'Action Plan'
        : activeNav === 'overview'
          ? 'Overview'
          : 'Key Drivers & Forecast';

  const pageTakeaway = !analysisResult
    ? 'Upload any CSV or Excel workbook—or pick a sample—to see clear numbers and next steps.'
    : showUploadPanel
      ? 'Switch datasets or pick a different goal column anytime.'
      : activeNav === 'actions'
        ? 'Search, filter, and review every row with plain-English guidance.'
        : activeNav === 'overview'
          ? analysisResult.summary_takeaway
          : 'Explore what influences your results most, see upcoming trends, and test changes live.';

  return (
    <div className="min-h-screen p-4">
      <div className="mx-auto flex max-w-[1520px] gap-4">
        {/* Far Left: Dark Floating Icon Rail (56px pill) */}
        <DarkIconRail
          activeNav={activeNav}
          onSelectNav={handleSelectNav}
          disabled={!analysisResult}
          onResetHome={() => setShowUploadPanel((v) => !v)}
          datasetName={datasetName}
        />

        {/* Sidebar: 220px Frosted Glass Panel */}
        <FrostedSidebar
          datasetName={datasetName}
          activeNav={activeNav}
          onSelectNav={handleSelectNav}
          searchQuery={searchQuery}
          onSearchChange={handleSearchChange}
          onSearchSubmit={() => {
            if (analysisResult) {
              setShowUploadPanel(false);
              setActiveNav('actions');
            }
          }}
          statusCounts={statusCounts}
          activeFilter={priorityFilter}
          onSelectFilter={(tier) => {
            setPriorityFilter(tier);
            if (activeNav !== 'overview' && activeNav !== 'actions') {
              setActiveNav('overview');
            }
          }}
          urgentBadgeCount={unresolvedCount}
          badgeBumpKey={badgeBumpKey}
          disabled={!analysisResult}
        />

        {/* Main Content Stage */}
        <div className="min-w-0 flex-1 space-y-5 pb-14 pt-2">
          <HaldenHeader
            datasetName={datasetName}
            pageTitle={pageTitle}
            takeaway={pageTakeaway}
            activeFilter={priorityFilter}
            onSelectFilter={setPriorityFilter}
            hasResult={Boolean(analysisResult)}
            showUploadPanel={showUploadPanel}
            onToggleUpload={() => setShowUploadPanel((v) => !v)}
            exportInfo={analysisResult?.export}
            onOpenExport={() => setShowExportModal(true)}
          />

          {/* Compact Mobile Navigation */}
          {analysisResult && !showUploadPanel && (
            <div className="flex flex-wrap gap-1.5 lg:hidden">
              {[
                { id: 'overview', label: 'Overview' },
                { id: 'actions', label: 'Action Plan' },
                { id: 'drivers', label: 'Key Drivers & Forecast' },
              ].map((t) => (
                <button
                  key={t.id}
                  onClick={() => handleSelectNav(t.id)}
                  className={`rounded-full px-3.5 py-1.5 text-[12px] font-medium transition ${activeNav === t.id
                    ? 'bg-[#111216] text-white'
                    : 'border border-[#111216]/10 bg-white/70 text-[#3A3C42]'
                    }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          )}

          {error && (
            <div className="halden-glass flex items-start gap-3 px-5 py-4 text-[13px] text-[#111216]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#E5484D]" />
              <div>
                <p className="font-semibold">Couldn&apos;t complete that step</p>
                <p className="mt-0.5 text-[12px] text-[#3A3C42]">{error}</p>
              </div>
            </div>
          )}

          {(!analysisResult || showUploadPanel) && (
            <UploadAndProfile
              samples={samples}
              sessionId={sessionId}
              cleaningReport={cleaningReport}
              activeProfile={activeProfile}
              datasetName={datasetName}
              targetOverride={targetOverride}
              setTargetOverride={setTargetOverride}
              allowAdvancedTarget={allowAdvancedTarget}
              setAllowAdvancedTarget={setAllowAdvancedTarget}
              capOutliers={capOutliers}
              setCapOutliers={setCapOutliers}
              forecastHorizon={forecastHorizon}
              setForecastHorizon={setForecastHorizon}
              maxRows={maxRows}
              setMaxRows={setMaxRows}
              onUploadFile={handleUploadFile}
              onLoadSample={handleLoadSample}
              onRunAnalysis={handleRunAnalysis}
              isLoadingProfile={isLoadingProfile}
              isAnalyzing={isAnalyzing}
              hasResult={Boolean(analysisResult)}
            />
          )}

          {!analysisResult && !activeProfile && (
            <div className="halden-glass h-rise mx-auto max-w-xl p-10 text-center" style={{ animationDelay: '300ms' }}>
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#F4B43A]" />
              <h2 className="mt-3 text-[24px] font-light tracking-tight text-[#111216]">
                Calm clarity for any spreadsheet
              </h2>
              <p className="mx-auto mt-2 max-w-md text-[13px] leading-relaxed text-[#8A8D94]">
                Upload a CSV or Excel file—or open one of the sample datasets above—to view your headline metric, trends, and prioritized next steps.
              </p>
              {samples.length > 0 && (
                <button
                  onClick={() => handleLoadSample(samples[0].id)}
                  className="mt-6 inline-flex items-center gap-2 rounded-full bg-[#111216] px-6 py-2.5 text-[13px] font-medium text-white shadow-sm transition hover:bg-[#23252d]"
                >
                  Open Retail Sales
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          )}

          {analysisResult && !showUploadPanel && (
            <>
              {activeNav === 'overview' && (
                <HaldenOverview
                  key={`ov-${animKey}`}
                  ml={analysisResult.ml}
                  prescriptive={analysisResult.prescriptive}
                  kpiSummary={analysisResult.kpi_summary}
                  dimPrescriptions={analysisResult.dim_prescriptions}
                  ratingView={analysisResult.rating_view}
                  factForecast={analysisResult.fact_forecast}
                  factRows={analysisResult.fact_rows || analysisResult.fact_preview_rows || []}
                  targetCol={analysisResult.ml.target_column}
                  displayItemCol={analysisResult.display_item_col}
                  outcomeMeta={analysisResult.outcome_meta}
                  domainInfo={analysisResult.domain_info}
                  targetUnit={analysisResult.target_unit}
                  targetDistribution={analysisResult.target_distribution}
                  displayMode={analysisResult.display_mode}
                  multiclassSummary={analysisResult.multiclass_summary}
                  activeFilter={priorityFilter}
                  onSelectFilter={setPriorityFilter}
                  onOpenActions={() => handleSelectNav('actions')}
                  onOpenDetail={setSelectedItem}
                  resolvedIds={resolvedIds}
                  onMarkDone={handleMarkDone}
                  onDismissAction={handleDismissAction}
                  stripReviewed={stripReviewed}
                  onStripReviewDone={() => setStripReviewed(true)}
                  stripDismissed={stripDismissed}
                  onStripDismiss={() => setStripDismissed(true)}
                  badgeBumpKey={badgeBumpKey}
                  animKey={animKey}
                />
              )}

              {activeNav === 'actions' && (
                <PrescriptiveActionsTab
                  key={`act-${analysisResult.session_id}`}
                  rows={analysisResult.fact_rows || analysisResult.fact_preview_rows || []}
                  columns={analysisResult.fact_columns || analysisResult.fact_preview_columns || []}
                  totalRows={analysisResult.fact_total_rows || 0}
                  targetCol={analysisResult.ml.target_column}
                  displayItemCol={analysisResult.display_item_col}
                  outcomeMeta={analysisResult.outcome_meta}
                  targetUnit={analysisResult.target_unit}
                  groupedActions={analysisResult.grouped_actions}
                  groupColumn={analysisResult.group_column}
                  displayMode={analysisResult.display_mode}
                  priorityFilter={priorityFilter}
                  onPriorityFilterChange={setPriorityFilter}
                  searchQuery={searchQuery}
                  onSearchChange={setSearchQuery}
                  onOpenDetail={setSelectedItem}
                  reviewedIds={resolvedIds}
                />
              )}

              {(activeNav === 'drivers' || activeNav === 'forecast' || activeNav === 'strategy') && (
                <DriversForecastTab
                  key={`drv-${analysisResult.session_id}`}
                  sessionId={analysisResult.session_id}
                  ml={analysisResult.ml}
                  featureRows={analysisResult.dim_feature_importance}
                  factForecast={analysisResult.fact_forecast}
                  targetUnit={analysisResult.target_unit}
                />
              )}
            </>
          )}
        </div>
      </div>

      {/* Floating Frosted Detail Modal */}
      <DetailDrawer
        item={selectedItem}
        isReviewed={selectedItem ? resolvedIds.has(selectedItem.id) : false}
        onMarkReviewed={handleMarkDone}
        onClose={() => setSelectedItem(null)}
        targetCol={analysisResult?.ml?.target_column || 'Result'}
        outcomeMeta={analysisResult?.outcome_meta}
        targetUnit={analysisResult?.target_unit}
        displayMode={analysisResult?.display_mode}
      />

      {/* Export / Power BI Modal */}
      <PowerBiExportModal
        isOpen={showExportModal}
        onClose={() => setShowExportModal(false)}
        exportInfo={analysisResult?.export}
        targetCol={analysisResult?.ml?.target_column || 'Target'}
      />

      {/* Bottom-Right Dark Ink Undo Toast */}
      {toast && (
        <div
          key={toast.key}
          className="h-toast-in fixed bottom-5 right-5 z-50 flex items-center gap-3 rounded-full bg-[#111216] py-2.5 pl-4 pr-2.5 text-[12.5px] font-medium text-white shadow-[0_18px_36px_-10px_rgba(17,18,22,0.55)]"
        >
          <span className="h-2 w-2 rounded-full bg-[#F4B43A]" />
          <span>{toast.message}</span>
          <button
            onClick={handleUndo}
            className="inline-flex items-center gap-1 rounded-full bg-white/12 px-3 py-1 text-[11.5px] font-semibold text-[#F4B43A] transition hover:bg-white/20"
          >
            <RotateCcw className="h-3 w-3" /> Undo
          </button>
        </div>
      )}
    </div>
  );
}
