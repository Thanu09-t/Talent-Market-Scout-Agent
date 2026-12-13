import { X, ExternalLink, MapPin, Building2, Calendar, ShieldCheck } from "lucide-react";
import type { StructuredJobPosting } from "../types/research";
import { OriginBadge } from "./StatusBadge";

interface PostingDetailDrawerProps {
  posting: StructuredJobPosting | null;
  onClose: () => void;
}

export function PostingDetailDrawer({ posting, onClose }: PostingDetailDrawerProps) {
  if (!posting) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-navy-950/30">
      <div className="w-full max-w-2xl bg-white h-full shadow-xl border-l border-slate-200 flex flex-col">
        <div className="px-6 py-4 border-b border-slate-200 flex items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1.5">
              <OriginBadge isSampleData={posting.is_sample_data} />
              <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                {posting.source_platform}
              </span>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono">
                Relevance {Math.round(posting.relevance_score * 100)}%
              </span>
            </div>
            <h3 className="text-lg font-semibold text-navy-950">{posting.job_title}</h3>
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 mt-1">
              <span className="inline-flex items-center gap-1">
                <Building2 className="w-3.5 h-3.5" />
                {posting.company_name}
              </span>
              <span className="inline-flex items-center gap-1">
                <MapPin className="w-3.5 h-3.5" />
                {posting.location}
              </span>
              {posting.posting_date && (
                <span className="inline-flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5" />
                  Posted {posting.posting_date}
                </span>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-md text-slate-500 hover:bg-slate-100 hover:text-navy-950"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Employment Type</div>
              <div className="font-medium text-navy-950 mt-0.5">{posting.employment_type}</div>
            </div>
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Experience</div>
              <div className="font-medium text-navy-950 mt-0.5">{posting.experience_requirement}</div>
            </div>
            <div className="p-3 rounded-md bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Salary Range</div>
              <div className="font-medium text-navy-950 mt-0.5">{posting.salary_range || "Not disclosed"}</div>
            </div>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Required Skills</div>
            <div className="flex flex-wrap gap-1.5">
              {posting.required_skills.length > 0 ? (
                posting.required_skills.map((skill) => (
                  <span key={skill} className="px-2.5 py-1 text-xs font-medium rounded bg-blue-50 text-accent-600 border border-blue-200">
                    {skill}
                  </span>
                ))
              ) : (
                <span className="text-xs text-slate-500">No explicit required skills detected</span>
              )}
            </div>
          </div>

          {posting.preferred_skills.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Preferred Skills</div>
              <div className="flex flex-wrap gap-1.5">
                {posting.preferred_skills.map((skill) => (
                  <span key={skill} className="px-2.5 py-1 text-xs rounded bg-slate-100 text-slate-700 border border-slate-200">
                    {skill}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Preserved Job Description
            </div>
            <div className="p-4 rounded-md bg-slate-50 border border-slate-200 text-sm text-navy-900 whitespace-pre-line leading-relaxed">
              {posting.job_description || "No description provided by source."}
            </div>
          </div>

          <div className="p-3.5 rounded-md bg-slate-50 border border-slate-200 text-xs text-slate-600 space-y-1">
            <div className="flex items-center gap-1.5 font-medium text-navy-950">
              <ShieldCheck className="w-4 h-4 text-accent-600" />
              Provenance & Validation Metadata
            </div>
            <div>Completeness: {posting.completeness_status} (confidence {posting.confidence_score})</div>
            <div>Extraction method: {posting.extraction_method}</div>
            <div>Retrieved at: {posting.retrieval_date}</div>
          </div>
        </div>

        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-100"
          >
            Close
          </button>
          {posting.url_valid ? (
            <a
              href={posting.application_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-accent-600 rounded-md hover:bg-accent-500"
            >
              Open Original Source
              <ExternalLink className="w-4 h-4" />
            </a>
          ) : (
            <span className="text-xs text-slate-500">Original URL unavailable or invalid</span>
          )}
        </div>
      </div>
    </div>
  );
}
