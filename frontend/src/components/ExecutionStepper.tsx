import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { ExecutionStepEvent, SourceStatusTelemetry, WorkflowPhase } from "../types/research";
import { PhaseBadge, StepStatusIcon, OriginBadge } from "./StatusBadge";

interface ExecutionStepperProps {
  phase: WorkflowPhase;
  statusMessage: string;
  progressPercent: number;
  steps: ExecutionStepEvent[];
  sourceStatuses?: SourceStatusTelemetry[];
  warnings?: string[];
  errors?: string[];
}

export function ExecutionStepper({
  phase,
  statusMessage,
  progressPercent,
  steps,
  sourceStatuses = [],
  warnings = [],
  errors = [],
}: ExecutionStepperProps) {
  return (
    <div className="space-y-5">
      {/* Header Progress Card */}
      <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <div>
            <h3 className="text-base font-semibold text-navy-950">Agent Workflow Execution</h3>
            <p className="text-sm text-slate-600 mt-0.5">{statusMessage}</p>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm font-mono font-medium text-navy-900">{progressPercent}%</span>
            <PhaseBadge phase={phase} />
          </div>
        </div>

        <div className="w-full h-2 bg-slate-100 rounded overflow-hidden">
          <div
            className={`h-full transition-all duration-300 ${
              phase === "failed"
                ? "bg-red-600"
                : phase === "completed_with_warnings" || phase === "awaiting_clarification"
                ? "bg-amber-500"
                : phase === "completed"
                ? "bg-emerald-600"
                : "bg-accent-600"
            }`}
            style={{ width: `${progressPercent}%` }}
          />
        </div>
      </div>

      {/* 8-Step LangGraph Pipeline Status */}
      <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50/60 flex items-center justify-between">
          <span className="text-sm font-semibold text-navy-950">LangGraph Orchestration Steps</span>
          <span className="text-xs text-slate-500">Live state updates from backend</span>
        </div>
        <div className="divide-y divide-slate-100">
          {steps.map((step, idx) => (
            <div key={step.step_key} className="px-5 py-3.5 flex items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <div className="mt-0.5">
                  <StepStatusIcon status={step.status} />
                </div>
                <div>
                  <div className="text-sm font-medium text-navy-950">
                    {idx + 1}. {step.step_label}
                  </div>
                  <div className="text-xs text-slate-600 mt-0.5">{step.message || "Pending"}</div>
                </div>
              </div>
              <div className="text-right shrink-0">
                <span className="inline-block text-[11px] font-medium uppercase tracking-wide px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                  {step.status.replace("_", " ")}
                </span>
                {step.completed_at && (
                  <div className="text-[11px] text-slate-400 mt-1 font-mono">
                    {step.completed_at.slice(11, 19)} UTC
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Source Adapter Telemetry */}
      {sourceStatuses.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50/60">
            <h4 className="text-sm font-semibold text-navy-950">Source Collection Telemetry</h4>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Source Platform</th>
                  <th className="px-4 py-2.5 font-medium">Origin</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium text-right">Fetched</th>
                  <th className="px-4 py-2.5 font-medium text-right">Matched</th>
                  <th className="px-4 py-2.5 font-medium text-right">Latency</th>
                  <th className="px-4 py-2.5 font-medium">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sourceStatuses.map((src) => (
                  <tr key={src.source_name} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 font-medium text-navy-950">{src.source_name}</td>
                    <td className="px-4 py-2.5">
                      <OriginBadge isSampleData={src.is_sample_data} />
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded ${
                          src.status === "success"
                            ? "bg-emerald-50 text-emerald-700"
                            : src.status === "empty" || src.status === "skipped" || src.status === "disabled"
                            ? "bg-slate-100 text-slate-600"
                            : "bg-amber-50 text-amber-700"
                        }`}
                      >
                        {src.status === "success" && <CheckCircle2 className="w-3 h-3" />}
                        {src.status}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs">{src.fetched_count}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs font-semibold">{src.matched_count}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-xs text-slate-500">{src.duration_ms} ms</td>
                    <td className="px-4 py-2.5 text-xs text-slate-500 max-w-xs truncate" title={src.error_message || ""}>
                      {src.error_message || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Warnings & Errors */}
      {warnings.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-900">
            <Info className="w-4 h-4 text-amber-700" />
            Data Quality & Execution Notices
          </div>
          <ul className="list-disc pl-5 text-xs text-amber-900 space-y-1">
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {errors.length > 0 && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-sm font-semibold text-red-900">
            <AlertTriangle className="w-4 h-4 text-red-700" />
            Errors Encountered
          </div>
          <ul className="list-disc pl-5 text-xs text-red-800 space-y-1">
            {errors.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
