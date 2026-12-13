import { useState, useMemo } from "react";
import { Search, ExternalLink, ArrowUpDown, Download } from "lucide-react";
import type { StructuredJobPosting } from "../types/research";
import { OriginBadge } from "./StatusBadge";
import { PostingDetailDrawer } from "./PostingDetailDrawer";

interface PostingsTableProps {
  postings: StructuredJobPosting[];
  csvExportUrl: string;
}

type SortKey = "relevance_score" | "job_title" | "company_name" | "location" | "experience_min_years" | "salary_normalized_annual" | "source_platform";

export function PostingsTable({ postings, csvExportUrl }: PostingsTableProps) {
  const [search, setSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [expFilter, setExpFilter] = useState("ALL");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [sortBy, setSortBy] = useState<SortKey>("relevance_score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [selectedPosting, setSelectedPosting] = useState<StructuredJobPosting | null>(null);

  const sources = useMemo(
    () => Array.from(new Set(postings.map((p) => p.source_platform))).sort(),
    [postings]
  );
  const expBands = useMemo(
    () => Array.from(new Set(postings.map((p) => p.experience_band))).sort(),
    [postings]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const rows = postings.filter((p) => {
      if (sourceFilter !== "ALL" && p.source_platform !== sourceFilter) return false;
      if (expFilter !== "ALL" && p.experience_band !== expFilter) return false;
      if (remoteOnly && !p.is_remote) return false;
      if (q) {
        const hay = `${p.job_title} ${p.company_name} ${p.location} ${p.required_skills.join(" ")} ${p.preferred_skills.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    rows.sort((a, b) => {
      const dir = sortDir === "asc" ? 1 : -1;
      if (sortBy === "relevance_score") return (a.relevance_score - b.relevance_score) * dir;
      if (sortBy === "salary_normalized_annual") {
        return ((a.salary_normalized_annual || -1) - (b.salary_normalized_annual || -1)) * dir;
      }
      if (sortBy === "experience_min_years") {
        return ((a.experience_min_years ?? 99) - (b.experience_min_years ?? 99)) * dir;
      }
      return String(a[sortBy]).localeCompare(String(b[sortBy])) * dir;
    });
    return rows;
  }, [postings, search, sourceFilter, expFilter, remoteOnly, sortBy, sortDir]);

  const toggleSort = (col: SortKey) => {
    if (sortBy === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(col);
      setSortDir(col === "job_title" || col === "company_name" ? "asc" : "desc");
    }
  };

  return (
    <div className="space-y-4">
      {/* Filter Toolbar */}
      <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 flex-1">
          <div className="relative min-w-[240px] flex-1 max-w-sm">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search title, company, location, or skill..."
              className="w-full pl-9 pr-3 py-1.5 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500"
            />
          </div>

          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="px-3 py-1.5 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-accent-500"
          >
            <option value="ALL">All Sources ({postings.length})</option>
            {sources.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <select
            value={expFilter}
            onChange={(e) => setExpFilter(e.target.value)}
            className="px-3 py-1.5 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-accent-500"
          >
            <option value="ALL">All Experience Levels</option>
            {expBands.map((b) => (
              <option key={b} value={b}>{b}</option>
            ))}
          </select>

          <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={remoteOnly}
              onChange={(e) => setRemoteOnly(e.target.checked)}
              className="rounded border-slate-300 text-accent-600 focus:ring-accent-500"
            />
            Remote only
          </label>
        </div>

        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500">
            Showing <strong className="text-navy-950">{filtered.length}</strong> of {postings.length}
          </span>
          <a
            href={csvExportUrl}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-navy-900 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-medium">
                  <button type="button" onClick={() => toggleSort("job_title")} className="inline-flex items-center gap-1 hover:text-navy-950">
                    Job Title <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 font-medium">
                  <button type="button" onClick={() => toggleSort("company_name")} className="inline-flex items-center gap-1 hover:text-navy-950">
                    Company <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 font-medium">
                  <button type="button" onClick={() => toggleSort("location")} className="inline-flex items-center gap-1 hover:text-navy-950">
                    Location <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 font-medium">
                  <button type="button" onClick={() => toggleSort("experience_min_years")} className="inline-flex items-center gap-1 hover:text-navy-950">
                    Experience <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 font-medium">Top Skills</th>
                <th className="px-4 py-3 font-medium">
                  <button type="button" onClick={() => toggleSort("salary_normalized_annual")} className="inline-flex items-center gap-1 hover:text-navy-950">
                    Salary <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 font-medium">
                  <button type="button" onClick={() => toggleSort("source_platform")} className="inline-flex items-center gap-1 hover:text-navy-950">
                    Source <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3 font-medium text-right">Link</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => setSelectedPosting(p)}
                  className="hover:bg-blue-50/40 cursor-pointer transition-colors"
                >
                  <td className="px-4 py-3 font-medium text-navy-950 max-w-[230px]">
                    <div className="truncate" title={p.job_title}>{p.job_title}</div>
                    <div className="text-[11px] text-slate-400 font-mono">
                      Match {Math.round(p.relevance_score * 100)}%
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-700 max-w-[160px] truncate">{p.company_name}</td>
                  <td className="px-4 py-3 text-slate-600 text-xs max-w-[150px] truncate">{p.location}</td>
                  <td className="px-4 py-3 text-xs text-slate-700 whitespace-nowrap">{p.experience_requirement}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1 max-w-[220px]">
                      {p.required_skills.slice(0, 3).map((sk) => (
                        <span key={sk} className="px-1.5 py-0.5 text-[11px] rounded bg-slate-100 text-navy-900">
                          {sk}
                        </span>
                      ))}
                      {p.required_skills.length > 3 && (
                        <span className="text-[11px] text-slate-400">+{p.required_skills.length - 3}</span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700 whitespace-nowrap">
                    {p.salary_range || <span className="text-slate-400">Not disclosed</span>}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <div className="flex flex-col gap-1">
                      <span className="text-xs font-medium text-slate-700">{p.source_platform}</span>
                      <OriginBadge isSampleData={p.is_sample_data} />
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                    {p.url_valid ? (
                      <a
                        href={p.application_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-accent-600 bg-blue-50 rounded hover:bg-blue-100"
                      >
                        Apply <ExternalLink className="w-3 h-3" />
                      </a>
                    ) : (
                      <span className="text-xs text-slate-400">N/A</span>
                    )}
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-sm text-slate-500">
                    No postings match the current filter criteria.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <PostingDetailDrawer posting={selectedPosting} onClose={() => setSelectedPosting(null)} />
    </div>
  );
}
