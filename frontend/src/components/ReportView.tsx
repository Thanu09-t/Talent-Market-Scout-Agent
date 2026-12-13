import { FileText, Download, ExternalLink, AlertTriangle, CheckCircle2, Table as TableIcon } from "lucide-react";
import type { MarketIntelligenceReport, ReportSection } from "../types/research";
import { OriginBadge } from "./StatusBadge";

interface ReportViewProps {
  report: MarketIntelligenceReport;
  pdfExportUrl: string;
  csvExportUrl: string;
  onViewPostings: () => void;
}

function NarrativeBlock({ number, title, section }: { number: number; title: string; section: ReportSection }) {
  return (
    <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
      <h3 className="text-base font-semibold text-navy-950">
        {number}. {title}
      </h3>
      <p className="text-sm text-slate-700 leading-relaxed">{section.narrative}</p>

      {(section.observed_facts.length > 0 || section.interpretations.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          {section.observed_facts.length > 0 && (
            <div className="p-3.5 rounded-md bg-blue-50/70 border border-blue-200/80">
              <div className="text-xs font-semibold uppercase tracking-wider text-accent-600 mb-2">
                Observed Facts (Verified Data)
              </div>
              <ul className="list-disc pl-4 space-y-1 text-xs text-navy-900">
                {section.observed_facts.map((fact, idx) => (
                  <li key={idx}>{fact}</li>
                ))}
              </ul>
            </div>
          )}
          {section.interpretations.length > 0 && (
            <div className="p-3.5 rounded-md bg-slate-50 border border-slate-200">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-600 mb-2">
                AI Interpretations
              </div>
              <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700">
                {section.interpretations.map((interp, idx) => (
                  <li key={idx}>{interp}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export function ReportView({ report, pdfExportUrl, csvExportUrl, onViewPostings }: ReportViewProps) {
  const lim = report.limitations_and_data_quality;
  const sc = report.search_criteria;
  const dc = report.data_collection_summary;

  return (
    <div className="space-y-6">
      {/* Executive Header & Export Actions */}
      <div className="bg-white border border-slate-200 rounded-lg p-6 shadow-sm flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200">
              <CheckCircle2 className="w-3.5 h-3.5" />
              Validation: {lim.validation_status.replace(/_/g, " ")}
            </span>
            <span className="text-xs font-mono text-slate-500">ID: {report.research_id}</span>
          </div>
          <h2 className="text-xl font-bold text-navy-950">{report.title}</h2>
          <p className="text-xs text-slate-500 mt-1">
            Generated {report.generated_at.slice(0, 19).replace("T", " ")} UTC · Engine: {lim.llm_processing_mode}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onViewPostings}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-navy-900 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
          >
            <TableIcon className="w-3.5 h-3.5" />
            Explore Postings
          </button>
          <a
            href={csvExportUrl}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-navy-900 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" />
            Download CSV
          </a>
          <a
            href={pdfExportUrl}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-accent-600 rounded-md hover:bg-accent-500"
          >
            <FileText className="w-3.5 h-3.5" />
            Export PDF
          </a>
        </div>
      </div>

      {/* Explicit Sample Data Disclosure if applicable */}
      {lim.sample_data_disclosure && (
        <div className="bg-amber-50 border border-amber-300 rounded-lg p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
          <div className="text-xs text-amber-900 leading-relaxed">
            <strong className="font-semibold">Data Provenance Notice: </strong>
            {lim.sample_data_disclosure}
          </div>
        </div>
      )}

      {/* 1. Executive Summary */}
      <NarrativeBlock number={1} title="Executive Summary" section={report.executive_summary} />

      {/* 2. Search Criteria & 3. Data Collection Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <h3 className="text-base font-semibold text-navy-950">2. Search Criteria</h3>
          <dl className="grid grid-cols-2 gap-y-2 gap-x-4 text-xs">
            <dt className="text-slate-500">Target Role</dt>
            <dd className="font-medium text-navy-950">{sc.target_role}</dd>
            <dt className="text-slate-500">Location & Remote</dt>
            <dd className="font-medium text-navy-950">
              {sc.location} ({sc.include_remote ? "Remote included" : "Onsite/Local only"})
            </dd>
            <dt className="text-slate-500">Experience</dt>
            <dd className="font-medium text-navy-950">
              {sc.experience_level} ({sc.experience_flexible ? "Flexible" : "Strict"})
            </dd>
            <dt className="text-slate-500">Employment Type</dt>
            <dd className="font-medium text-navy-950">{sc.employment_type}</dd>
            <dt className="text-slate-500">Priority Skills</dt>
            <dd className="font-medium text-navy-950">{sc.priority_skills.join(", ") || "Open"}</dd>
            <dt className="text-slate-500">Related Titles</dt>
            <dd className="font-medium text-navy-950">{sc.related_titles.join(", ") || sc.target_role}</dd>
          </dl>
        </section>

        <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
          <h3 className="text-base font-semibold text-navy-950">3. Data Collection Summary</h3>
          <dl className="grid grid-cols-2 gap-y-2 gap-x-4 text-xs">
            <dt className="text-slate-500">Total Collected</dt>
            <dd className="font-semibold font-mono text-navy-950">{dc.total_collected}</dd>
            <dt className="text-slate-500">Duplicates Removed</dt>
            <dd className="font-semibold font-mono text-navy-950">{dc.duplicates_removed}</dd>
            <dt className="text-slate-500">Unique Analysed</dt>
            <dd className="font-semibold font-mono text-accent-600">{dc.unique_postings_analysed}</dd>
            <dt className="text-slate-500">Live vs Sample</dt>
            <dd className="font-medium text-navy-950">
              {dc.live_postings_count} Live API / {dc.sample_postings_count} Sample
            </dd>
            <dt className="text-slate-500">Sources Queried</dt>
            <dd className="font-medium text-navy-950">{dc.sources_queried.join(", ")}</dd>
          </dl>
          <p className="text-xs text-slate-600 pt-1">{dc.data_origin_summary}</p>
        </section>
      </div>

      {/* Sections 4 - 8 */}
      <NarrativeBlock number={4} title="Job Demand Analysis" section={report.job_demand_analysis} />
      <NarrativeBlock number={5} title="Most In-Demand Skills" section={report.most_in_demand_skills} />
      <NarrativeBlock number={6} title="Experience Distribution" section={report.experience_distribution} />
      <NarrativeBlock number={7} title="Salary Insights" section={report.salary_insights} />
      <NarrativeBlock number={8} title="Emerging Technologies" section={report.emerging_technologies} />

      {/* 9. Key Market Observations */}
      <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
        <h3 className="text-base font-semibold text-navy-950">9. Key Market Observations</h3>
        <div className="space-y-2.5">
          {report.key_market_observations.map((obs, idx) => (
            <div key={idx} className="p-3 rounded-md border border-slate-200 bg-slate-50/50 flex flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`text-[11px] font-semibold px-2 py-0.5 rounded ${
                    obs.kind === "observed_fact"
                      ? "bg-blue-50 text-accent-600 border border-blue-200"
                      : "bg-slate-200 text-slate-700"
                  }`}
                >
                  {obs.kind === "observed_fact" ? "Observed Fact" : "AI Interpretation"}
                </span>
                <span className="text-sm font-medium text-navy-950">{obs.statement}</span>
              </div>
              <div className="text-xs text-slate-500">Evidence: {obs.evidence_citation}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 10. Recommendations & Actionable Insights */}
      <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
        <h3 className="text-base font-semibold text-navy-950">10. Recommendations and Actionable Insights</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {report.recommendations_and_actions.map((rec, idx) => (
            <div key={idx} className="p-4 rounded-md border border-slate-200 bg-slate-50/40 space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-accent-600">{rec.focus_area}</div>
              <div className="text-sm font-medium text-navy-950">{rec.action}</div>
              <p className="text-xs text-slate-600">{rec.rationale}</p>
              <div className="text-[11px] text-slate-500 pt-1 border-t border-slate-200">
                Basis: {rec.supporting_evidence}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 11. Sources and References */}
      <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
        <h3 className="text-base font-semibold text-navy-950">11. Sources and References</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
              <tr>
                <th className="px-3 py-2.5">Source Platform</th>
                <th className="px-3 py-2.5">Origin</th>
                <th className="px-3 py-2.5 text-right">Postings</th>
                <th className="px-3 py-2.5">Collection Status</th>
                <th className="px-3 py-2.5">Sample Original Links</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {report.sources_and_references.map((ref) => (
                <tr key={ref.source_platform}>
                  <td className="px-3 py-2.5 font-medium text-navy-950">{ref.source_platform}</td>
                  <td className="px-3 py-2.5">
                    <OriginBadge isSampleData={ref.is_sample_data} />
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono font-semibold">{ref.posting_count}</td>
                  <td className="px-3 py-2.5 text-slate-600">{ref.collection_status}</td>
                  <td className="px-3 py-2.5">
                    {ref.sample_urls.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {ref.sample_urls.slice(0, 2).map((u, idx) => (
                          <a
                            key={u}
                            href={u}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-accent-600 hover:underline"
                          >
                            Link {idx + 1} <ExternalLink className="w-3 h-3" />
                          </a>
                        ))}
                      </div>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 12. Limitations and Data Quality */}
      <section className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm space-y-3">
        <h3 className="text-base font-semibold text-navy-950">12. Limitations and Data Quality</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="space-y-1.5">
            <div className="font-semibold text-navy-900">Missing Data Disclosures</div>
            <ul className="list-disc pl-4 text-slate-600 space-y-1">
              {lim.missing_data_disclosures.map((d, i) => (
                <li key={i}>{d}</li>
              ))}
            </ul>
          </div>
          <div className="space-y-1.5">
            <div className="font-semibold text-navy-900">Methodological & Coverage Limitations</div>
            <ul className="list-disc pl-4 text-slate-600 space-y-1">
              {lim.limitations.map((l, i) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
