import { useState, useMemo } from "react";
import { Search, Trash2, ArrowRight, FileText } from "lucide-react";
import type { ResearchSummaryResponse } from "../types/research";
import { PhaseBadge } from "../components/StatusBadge";

interface HistoryPageProps {
  sessions: ResearchSummaryResponse[];
  onOpenSession: (researchId: string, tab?: "execution" | "analytics" | "postings" | "report") => void;
  onDeleteSession: (researchId: string) => void;
}

export function HistoryPage({ sessions, onOpenSession, onDeleteSession }: HistoryPageProps) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter(
      (s) =>
        s.role.toLowerCase().includes(q) ||
        (s.location || "").toLowerCase().includes(q) ||
        s.research_id.toLowerCase().includes(q)
    );
  }, [sessions, query]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-950">Research History</h1>
          <p className="text-sm text-slate-600 mt-1">
            All persisted market intelligence sessions, extracted datasets, and generated reports.
          </p>
        </div>
        <div className="relative w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by role, location, or ID..."
            className="w-full pl-9 pr-3 py-1.5 text-sm bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500"
          />
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-medium">Role & Scope</th>
                <th className="px-4 py-3 font-medium">Location</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium text-right">Unique (Live / Sample)</th>
                <th className="px-4 py-3 font-medium">Created</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((s) => (
                <tr key={s.research_id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-medium text-navy-950">{s.role}</div>
                    <div className="text-[11px] font-mono text-slate-400">{s.research_id}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{s.location || "Global"}</td>
                  <td className="px-4 py-3">
                    <PhaseBadge phase={s.phase} />
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs">
                    {s.unique_postings} ({s.live_postings_count} / {s.sample_postings_count})
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {new Date(s.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      {s.has_report && (
                        <button
                          type="button"
                          onClick={() => onOpenSession(s.research_id, "report")}
                          className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-navy-900 bg-slate-100 rounded hover:bg-slate-200"
                        >
                          <FileText className="w-3.5 h-3.5" /> Report
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => onOpenSession(s.research_id, s.has_report ? "analytics" : "execution")}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-accent-600 bg-blue-50 rounded hover:bg-blue-100"
                      >
                        Open <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onDeleteSession(s.research_id)}
                        title="Delete session"
                        className="p-1.5 text-slate-400 hover:text-red-600 rounded"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">
                    No matching research sessions found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
