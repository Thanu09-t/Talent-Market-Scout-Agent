import { useEffect, useState, useCallback } from "react";
import { ArrowLeft, Activity, BarChart3, Table as TableIcon, FileText, RefreshCw } from "lucide-react";
import { api } from "../api/client";
import type {
  ClarificationAnswer,
  ResearchDetailResponse,
  ResearchStatusResponse,
  StructuredJobPosting,
  WorkflowPhase,
} from "../types/research";
import { PhaseBadge } from "../components/StatusBadge";
import { ExecutionStepper } from "../components/ExecutionStepper";
import { ClarificationPanel } from "../components/ClarificationPanel";
import { ChartsPanel } from "../components/ChartsPanel";
import { PostingsTable } from "../components/PostingsTable";
import { ReportView } from "../components/ReportView";

export type DetailTab = "execution" | "analytics" | "postings" | "report";

interface ResearchDetailPageProps {
  researchId: string;
  initialTab?: DetailTab;
  onBack: () => void;
}

const TERMINAL_PHASES = new Set<WorkflowPhase>([
  "completed",
  "completed_with_warnings",
  "failed",
  "awaiting_clarification",
]);

export function ResearchDetailPage({
  researchId,
  initialTab = "execution",
  onBack,
}: ResearchDetailPageProps) {
  const [activeTab, setActiveTab] = useState<DetailTab>(initialTab);
  const [detail, setDetail] = useState<ResearchDetailResponse | null>(null);
  const [status, setStatus] = useState<ResearchStatusResponse | null>(null);
  const [postings, setPostings] = useState<StructuredJobPosting[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submittingClarify, setSubmittingClarify] = useState(false);

  const loadFullData = useCallback(async () => {
    let lastErr: unknown = null;
    try {
      for (let attempt = 0; attempt < 3; attempt += 1) {
        try {
          const [det, postResp] = await Promise.all([
            api.getResearchDetail(researchId),
            api.getPostings(researchId),
          ]);
          setDetail(det);
          setPostings(postResp.items);
          setStatus({
            research_id: det.research_id,
            phase: det.phase,
            status_message: det.status_message,
            progress_percent: det.progress_percent,
            clarification_required: det.clarification_required,
            clarification_questions: det.clarification_questions,
            steps: det.steps,
            warnings: det.warnings,
            errors: det.errors,
            updated_at: det.updated_at,
          });
          setError(null);
          return;
        } catch (err) {
          lastErr = err;
          const msg = err instanceof Error ? err.message.toLowerCase() : "";
          if (attempt < 2 && msg.includes("not found")) {
            await new Promise((resolve) => window.setTimeout(resolve, 400));
            continue;
          }
          break;
        }
      }
      setError(lastErr instanceof Error ? lastErr.message : "Failed to load research details.");
    } finally {
      setLoading(false);
    }
  }, [researchId]);

  useEffect(() => {
    setActiveTab(initialTab);
    setLoading(true);
    loadFullData();
  }, [researchId, initialTab, loadFullData]);

  // Real polling loop while workflow is actively executing
  useEffect(() => {
    if (!status || TERMINAL_PHASES.has(status.phase)) {
      return;
    }

    const timer = window.setInterval(async () => {
      try {
        const nextStatus = await api.getResearchStatus(researchId);
        setStatus(nextStatus);
        if (TERMINAL_PHASES.has(nextStatus.phase)) {
          await loadFullData();
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Error polling workflow status.");
      }
    }, 1000);

    return () => window.clearInterval(timer);
  }, [researchId, status, loadFullData]);

  const handleClarifySubmit = async (answers: ClarificationAnswer[], proceedWithDefaults: boolean) => {
    setSubmittingClarify(true);
    setError(null);
    try {
      const nextStatus = await api.submitClarifications(researchId, answers, proceedWithDefaults);
      setStatus(nextStatus);
      if (TERMINAL_PHASES.has(nextStatus.phase)) {
        await loadFullData();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit clarifications.");
    } finally {
      setSubmittingClarify(false);
    }
  };

  if (loading && !detail) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading research session...</div>;
  }

  if (error && !detail) {
    return (
      <div className="space-y-4">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-navy-950"
        >
          <ArrowLeft className="w-4 h-4" /> Back
        </button>
        <div className="p-4 rounded-md bg-red-50 border border-red-200 text-sm text-red-800">{error}</div>
      </div>
    );
  }

  const currentPhase = status?.phase || detail?.phase || "queued";
  const hasStats = Boolean(detail?.statistics);
  const hasReport = Boolean(detail?.report);

  const tabs: { id: DetailTab; label: string; icon: typeof Activity; disabled?: boolean }[] = [
    { id: "execution", label: "Agent Execution", icon: Activity },
    { id: "analytics", label: "Market Analytics", icon: BarChart3, disabled: !hasStats },
    { id: "postings", label: `Job Postings (${postings.length})`, icon: TableIcon, disabled: postings.length === 0 },
    { id: "report", label: "Intelligence Report", icon: FileText, disabled: !hasReport },
  ];

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-navy-950 mb-1"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Dashboard
          </button>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-navy-950">{detail?.request_criteria.role}</h1>
            <PhaseBadge phase={currentPhase} />
          </div>
          <div className="text-xs text-slate-500 flex flex-wrap gap-3">
            <span>Location: {detail?.request_criteria.location || "Unspecified"}</span>
            <span>·</span>
            <span>Experience: {detail?.request_criteria.experience_level || "Any"}</span>
            <span>·</span>
            <span>Target: {detail?.request_criteria.postings_limit} postings</span>
            <span>·</span>
            <span className="font-mono">ID: {researchId}</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadFullData}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
          {hasReport && activeTab === "execution" && (
            <button
              type="button"
              onClick={() => setActiveTab("analytics")}
              className="inline-flex items-center gap-1.5 px-4 py-1.5 text-xs font-semibold text-white bg-accent-600 rounded-md hover:bg-accent-500"
            >
              View Results Dashboard
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-md bg-red-50 border border-red-200 text-sm text-red-800">{error}</div>
      )}

      {/* Navigation Tabs */}
      <div className="border-b border-slate-200 flex flex-wrap gap-1">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              disabled={tab.disabled}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                isActive
                  ? "border-accent-600 text-accent-600"
                  : tab.disabled
                  ? "border-transparent text-slate-300 cursor-not-allowed"
                  : "border-transparent text-slate-600 hover:text-navy-950 hover:border-slate-300"
              }`}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      {activeTab === "execution" && status && (
        <div className="space-y-6">
          {status.clarification_required && status.clarification_questions.length > 0 && (
            <ClarificationPanel
              questions={status.clarification_questions}
              submitting={submittingClarify}
              onSubmit={handleClarifySubmit}
            />
          )}

          {detail?.search_plan && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-2">
              <div className="text-sm font-semibold text-navy-950">Search Strategy Plan</div>
              <p className="text-xs text-slate-600">{detail.search_plan.rationale}</p>
              <div className="flex flex-wrap gap-2 pt-1 text-xs">
                <span className="text-slate-500">Queries:</span>
                {detail.search_plan.search_queries.map((q) => (
                  <span key={q} className="px-2 py-0.5 rounded bg-slate-100 text-navy-900 font-mono">
                    {q}
                  </span>
                ))}
              </div>
            </div>
          )}

          <ExecutionStepper
            phase={status.phase}
            statusMessage={status.status_message}
            progressPercent={status.progress_percent}
            steps={status.steps}
            sourceStatuses={detail?.source_statuses || []}
            warnings={status.warnings}
            errors={status.errors}
          />
        </div>
      )}

      {activeTab === "analytics" && detail?.statistics && (
        <ChartsPanel statistics={detail.statistics} />
      )}

      {activeTab === "postings" && (
        <PostingsTable
          postings={postings}
          csvExportUrl={api.getCsvExportUrl(researchId)}
        />
      )}

      {activeTab === "report" && detail?.report && (
        <ReportView
          report={detail.report}
          pdfExportUrl={api.getPdfExportUrl(researchId)}
          csvExportUrl={api.getCsvExportUrl(researchId)}
          onViewPostings={() => setActiveTab("postings")}
        />
      )}
    </div>
  );
}
