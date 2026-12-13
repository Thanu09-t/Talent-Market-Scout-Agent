import { PlusCircle, FileText, ArrowRight, Database, Globe, BarChart3, Clock } from "lucide-react";
import type { HealthResponse, ResearchSummaryResponse } from "../types/research";
import { PhaseBadge } from "../components/StatusBadge";
import { BrandLogo } from "../components/BrandLogo";

interface DashboardPageProps {
  sessions: ResearchSummaryResponse[];
  health: HealthResponse | null;
  loading: boolean;
  onStartNew: () => void;
  onOpenSession: (researchId: string, initialTab?: "execution" | "analytics" | "postings" | "report") => void;
}

export function DashboardPage({
  sessions,
  health,
  loading,
  onStartNew,
  onOpenSession,
}: DashboardPageProps) {
  const completedSessions = sessions.filter((s) => s.has_report);
  const totalUniquePostings = sessions.reduce((acc, s) => acc + s.unique_postings, 0);
  const totalLive = sessions.reduce((acc, s) => acc + s.live_postings_count, 0);
  const totalSample = sessions.reduce((acc, s) => acc + s.sample_postings_count, 0);

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="bg-white border border-slate-200 rounded-lg p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-4 max-w-2xl">
          <BrandLogo size={48} className="shrink-0 mt-0.5 hidden sm:block shadow-sm rounded-xl" />
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-accent-600 mb-1">
              Talent Intelligence Workspace
            </div>
            <h1 className="text-2xl font-bold text-navy-950 tracking-tight">
              Talent Market Scout Agent
            </h1>
            <p className="text-sm text-slate-600 mt-1.5">
              Orchestrated LangGraph system that clarifies job search goals, queries multi-source postings, extracts validated schemas, runs deterministic market analytics, and produces evidence-backed intelligence reports.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onStartNew}
          className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-accent-600 rounded-md hover:bg-accent-500 shadow-sm shrink-0"
        >
          <PlusCircle className="w-4 h-4" />
          New Market Research
        </button>
      </div>

      {/* Real Persisted Summary Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Research Sessions</span>
            <Clock className="w-4 h-4 text-accent-600" />
          </div>
          <div className="text-2xl font-bold text-navy-950 mt-2">{sessions.length}</div>
          <div className="text-xs text-slate-500 mt-0.5">Persisted in SQLite</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Generated Reports</span>
            <FileText className="w-4 h-4 text-accent-600" />
          </div>
          <div className="text-2xl font-bold text-navy-950 mt-2">{completedSessions.length}</div>
          <div className="text-xs text-slate-500 mt-0.5">12-section briefs ready</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Analysed Postings</span>
            <BarChart3 className="w-4 h-4 text-accent-600" />
          </div>
          <div className="text-2xl font-bold text-navy-950 mt-2">{totalUniquePostings}</div>
          <div className="text-xs text-slate-500 mt-0.5">
            {totalLive} live API · {totalSample} sample
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Active Data Sources</span>
            <Globe className="w-4 h-4 text-accent-600" />
          </div>
          <div className="text-2xl font-bold text-navy-950 mt-2">{health?.sources_count ?? "—"}</div>
          <div className="text-xs text-slate-500 mt-0.5">
            Mode: {health?.default_source_mode ?? "auto"}
          </div>
        </div>
      </div>

      {/* Recent Research Sessions & Previous Reports */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Sessions Table */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-navy-950">Recent Research Sessions</h2>
            <span className="text-xs text-slate-500">Click any session to inspect</span>
          </div>

          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading sessions...</div>
          ) : sessions.length === 0 ? (
            <div className="p-10 text-center space-y-3">
              <Database className="w-8 h-8 text-slate-300 mx-auto" />
              <div className="text-sm font-medium text-navy-950">No research sessions yet</div>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                Start your first market intelligence run to discover job postings, extract structured skills and compensation, and generate a validated report.
              </p>
              <button
                type="button"
                onClick={onStartNew}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-accent-600 rounded-md hover:bg-accent-500"
              >
                <PlusCircle className="w-3.5 h-3.5" />
                Start First Research
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Target Role</th>
                    <th className="px-4 py-2.5 font-medium">Location</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="px-4 py-2.5 font-medium text-right">Postings</th>
                    <th className="px-4 py-2.5 font-medium text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sessions.slice(0, 8).map((s) => (
                    <tr
                      key={s.research_id}
                      onClick={() => onOpenSession(s.research_id, s.has_report ? "analytics" : "execution")}
                      className="hover:bg-slate-50 cursor-pointer"
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-navy-950">{s.role}</div>
                        <div className="text-[11px] text-slate-500">
                          {s.experience_level || "Any experience"} · {s.employment_type || "Any type"}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">{s.location || "Global / Remote"}</td>
                      <td className="px-4 py-3">
                        <PhaseBadge phase={s.phase} />
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-xs">
                        {s.unique_postings > 0 ? (
                          <span>
                            <strong>{s.unique_postings}</strong>{" "}
                            <span className="text-slate-400">({s.live_postings_count}L/{s.sample_postings_count}S)</span>
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-accent-600">
                          {s.phase === "awaiting_clarification" ? "Clarify" : "Open"}
                          <ArrowRight className="w-3.5 h-3.5" />
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Previous Reports Panel */}
        <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden flex flex-col">
          <div className="px-5 py-4 border-b border-slate-200">
            <h2 className="text-sm font-semibold text-navy-950">Previous Market Reports</h2>
          </div>
          <div className="p-4 space-y-3 flex-1">
            {completedSessions.length === 0 ? (
              <div className="text-xs text-slate-500 py-8 text-center">
                Completed 12-section Market Intelligence Reports will appear here.
              </div>
            ) : (
              completedSessions.slice(0, 6).map((rep) => (
                <button
                  key={rep.research_id}
                  type="button"
                  onClick={() => onOpenSession(rep.research_id, "report")}
                  className="w-full text-left p-3 rounded-md border border-slate-200 hover:border-accent-500 hover:bg-blue-50/30 transition-colors space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-navy-950 truncate">{rep.role}</span>
                    <FileText className="w-4 h-4 text-accent-600 shrink-0" />
                  </div>
                  <div className="text-xs text-slate-500">
                    {rep.location || "Global"} · {rep.unique_postings} postings analysed
                  </div>
                  <div className="text-[11px] text-slate-400 font-mono">
                    {new Date(rep.created_at).toLocaleString()}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
