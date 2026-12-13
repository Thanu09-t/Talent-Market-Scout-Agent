import { CheckCircle2, AlertTriangle, Clock, Loader2, XCircle, SkipForward, Database, Globe } from "lucide-react";
import type { WorkflowPhase } from "../types/research";

const PHASE_MAP: Record<WorkflowPhase, { label: string; classes: string; icon: "done" | "warn" | "run" | "wait" | "fail" }> = {
  queued: { label: "Queued", classes: "bg-slate-100 text-slate-700 border-slate-200", icon: "wait" },
  understanding_request: { label: "Understanding Request", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  awaiting_clarification: { label: "Needs Clarification", classes: "bg-amber-50 text-amber-800 border-amber-200", icon: "warn" },
  planning_search: { label: "Planning Search", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  discovering_postings: { label: "Discovering Postings", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  extracting_information: { label: "Extracting Data", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  analysing_market: { label: "Analysing Market", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  generating_report: { label: "Generating Report", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  validating_results: { label: "Validating Results", classes: "bg-blue-50 text-accent-600 border-blue-200", icon: "run" },
  completed: { label: "Completed", classes: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: "done" },
  completed_with_warnings: { label: "Completed (Warnings)", classes: "bg-amber-50 text-amber-800 border-amber-200", icon: "warn" },
  failed: { label: "Failed", classes: "bg-red-50 text-red-700 border-red-200", icon: "fail" },
};

export function PhaseBadge({ phase }: { phase: WorkflowPhase }) {
  const cfg = PHASE_MAP[phase] || PHASE_MAP.queued;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md border ${cfg.classes}`}>
      {cfg.icon === "done" && <CheckCircle2 className="w-3.5 h-3.5" />}
      {cfg.icon === "warn" && <AlertTriangle className="w-3.5 h-3.5" />}
      {cfg.icon === "run" && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
      {cfg.icon === "wait" && <Clock className="w-3.5 h-3.5" />}
      {cfg.icon === "fail" && <XCircle className="w-3.5 h-3.5" />}
      {cfg.label}
    </span>
  );
}

export function OriginBadge({ isSampleData }: { isSampleData: boolean }) {
  if (isSampleData) {
    return (
      <span
        title="Loaded from local curated benchmark sample dataset (not live scraping)"
        className="inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-medium rounded bg-amber-50 text-amber-800 border border-amber-200"
      >
        <Database className="w-3 h-3" />
        Sample Data
      </span>
    );
  }
  return (
    <span
      title="Retrieved from live public job API"
      className="inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-medium rounded bg-blue-50 text-accent-600 border border-blue-200"
    >
      <Globe className="w-3 h-3" />
      Live API
    </span>
  );
}

export function StepStatusIcon({ status }: { status: string }) {
  switch (status) {
    case "completed":
      return <CheckCircle2 className="w-4 h-4 text-emerald-600" />;
    case "in_progress":
      return <Loader2 className="w-4 h-4 text-accent-600 animate-spin" />;
    case "warning":
      return <AlertTriangle className="w-4 h-4 text-amber-600" />;
    case "failed":
      return <XCircle className="w-4 h-4 text-red-600" />;
    case "skipped":
      return <SkipForward className="w-4 h-4 text-slate-400" />;
    default:
      return <Clock className="w-4 h-4 text-slate-300" />;
  }
}
