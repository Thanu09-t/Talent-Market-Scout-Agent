import { useState } from "react";
import { Play, Plus, X, Sparkles, SlidersHorizontal } from "lucide-react";
import type { ResearchCreateRequest, SourceMode } from "../types/research";

interface CreateResearchPageProps {
  submitting: boolean;
  error: string | null;
  onSubmit: (payload: ResearchCreateRequest) => void;
  onCancel: () => void;
}

export function CreateResearchPage({
  submitting,
  error,
  onSubmit,
  onCancel,
}: CreateResearchPageProps) {
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("Fresher / 0-2 years");
  const [employmentType, setEmploymentType] = useState("");
  const [skillInput, setSkillInput] = useState("");
  const [skills, setSkills] = useState<string[]>([]);
  const [postingsLimit, setPostingsLimit] = useState(50);
  const [salaryExpectation, setSalaryExpectation] = useState("");
  const [includeRemote, setIncludeRemote] = useState<"unspecified" | "yes" | "no">("unspecified");
  const [experienceFlexible, setExperienceFlexible] = useState<"unspecified" | "yes" | "no">("unspecified");
  const [includeRelatedTitles, setIncludeRelatedTitles] = useState<"unspecified" | "yes" | "no">("unspecified");
  const [sourceMode, setSourceMode] = useState<SourceMode>("auto");
  const [skipClarification, setSkipClarification] = useState(false);

  const loadBengaluruPreset = () => {
    setRole("Generative AI Engineer");
    setLocation("Bengaluru, India");
    setExperienceLevel("Fresher / 0-2 years");
    setEmploymentType("Full-time");
    setSkills(["Python", "LangGraph", "RAG", "LLMs"]);
    setPostingsLimit(50);
    setSalaryExpectation("12-20 LPA");
    setIncludeRemote("unspecified");
    setExperienceFlexible("unspecified");
    setIncludeRelatedTitles("unspecified");
    setSourceMode("auto");
    setSkipClarification(false);
  };

  const addSkill = (raw: string) => {
    const parts = raw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (!parts.length) return;
    setSkills((prev) => {
      const existingLower = new Set(prev.map((x) => x.toLowerCase()));
      const next = [...prev];
      for (const p of parts) {
        if (!existingLower.has(p.toLowerCase())) {
          existingLower.add(p.toLowerCase());
          next.push(p);
        }
      }
      return next;
    });
    setSkillInput("");
  };

  const removeSkill = (skill: string) => {
    setSkills((prev) => prev.filter((s) => s !== skill));
  };

  const toBoolOrNull = (val: "unspecified" | "yes" | "no"): boolean | null => {
    if (val === "yes") return true;
    if (val === "no") return false;
    return null;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!role.trim()) return;
    onSubmit({
      role: role.trim(),
      location: location.trim() || null,
      experience_level: experienceLevel.trim() || null,
      employment_type: employmentType.trim() || null,
      skills,
      postings_limit: postingsLimit,
      salary_expectation: salaryExpectation.trim() || null,
      include_remote: toBoolOrNull(includeRemote),
      experience_flexible: toBoolOrNull(experienceFlexible),
      include_related_titles: toBoolOrNull(includeRelatedTitles),
      source_mode: sourceMode,
      skip_clarification: skipClarification,
    });
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-950">Create Market Research</h1>
          <p className="text-sm text-slate-600 mt-1">
            Specify your target job search criteria. Leave any optional preferences unspecified if you want the Clarification Agent to review them first.
          </p>
        </div>

        <button
          type="button"
          onClick={loadBengaluruPreset}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-accent-600 bg-blue-50 border border-blue-200 rounded-md hover:bg-blue-100"
        >
          <Sparkles className="w-3.5 h-3.5" />
          Fill Example: GenAI Engineer (Bengaluru)
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-md bg-red-50 border border-red-200 text-sm text-red-800">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="bg-white border border-slate-200 rounded-lg p-6 shadow-sm space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Target Job Title / Role <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              required
              value={role}
              onChange={(e) => setRole(e.target.value)}
              placeholder="e.g., Generative AI Engineer, Machine Learning Engineer, Backend Python Developer"
              className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Preferred Location
            </label>
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="e.g., Bengaluru, India (or leave blank to clarify)"
              className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Experience Level
            </label>
            <select
              value={experienceLevel}
              onChange={(e) => setExperienceLevel(e.target.value)}
              className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-accent-500"
            >
              <option value="Fresher / 0-2 years">Fresher / 0-2 years</option>
              <option value="Mid-level (2-5 years)">Mid-level (2-5 years)</option>
              <option value="Senior (5-8 years)">Senior (5-8 years)</option>
              <option value="Lead / Principal (8+ years)">Lead / Principal (8+ years)</option>
              <option value="">Any / Unspecified</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Employment Type
            </label>
            <select
              value={employmentType}
              onChange={(e) => setEmploymentType(e.target.value)}
              className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-accent-500"
            >
              <option value="">Unspecified (let agent clarify)</option>
              <option value="Full-time">Full-time</option>
              <option value="Internship">Internship</option>
              <option value="Full-time & Internship">Both Full-time & Internship</option>
              <option value="Contract">Contract</option>
              <option value="Part-time">Part-time</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Number of Postings to Analyse ({postingsLimit})
            </label>
            <input
              type="range"
              min={5}
              max={100}
              step={5}
              value={postingsLimit}
              onChange={(e) => setPostingsLimit(Number(e.target.value))}
              className="w-full accent-accent-600 mt-2"
            />
            <div className="flex justify-between text-[11px] text-slate-400 mt-1">
              <span>5 postings</span>
              <span>50 postings</span>
              <span>100 postings</span>
            </div>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Skills & Technologies
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addSkill(skillInput);
                  }
                }}
                placeholder="Type skills (e.g., Python, LangGraph, RAG, LLMs) and press Enter"
                className="flex-1 px-3.5 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500"
              />
              <button
                type="button"
                onClick={() => addSkill(skillInput)}
                className="inline-flex items-center gap-1 px-3.5 py-2 text-sm font-medium text-navy-900 bg-slate-100 border border-slate-300 rounded-md hover:bg-slate-200"
              >
                <Plus className="w-4 h-4" /> Add
              </button>
            </div>
            {skills.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2.5">
                {skills.map((s) => (
                  <span
                    key={s}
                    className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium rounded bg-blue-50 text-accent-600 border border-blue-200"
                  >
                    {s}
                    <button type="button" onClick={() => removeSkill(s)} className="hover:text-navy-950">
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Salary Expectations (Optional)
            </label>
            <input
              type="text"
              value={salaryExpectation}
              onChange={(e) => setSalaryExpectation(e.target.value)}
              placeholder="e.g., 12-20 LPA or $110k+"
              className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
              Data Source Strategy
            </label>
            <select
              value={sourceMode}
              onChange={(e) => setSourceMode(e.target.value as SourceMode)}
              className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-accent-500"
            >
              <option value="auto">Auto (Live APIs + Labelled Sample Fallback)</option>
              <option value="live_only">Live Public APIs Only (Strict)</option>
              <option value="sample_only">Curated Sample Dataset Only (Offline)</option>
            </select>
          </div>
        </div>

        {/* Agent Search Scope Preferences */}
        <div className="pt-4 border-t border-slate-200 space-y-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <SlidersHorizontal className="w-3.5 h-3.5" />
            Search Scope & Clarification Preferences
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Include Remote Roles?</label>
              <select
                value={includeRemote}
                onChange={(e) => setIncludeRemote(e.target.value as "unspecified" | "yes" | "no")}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-md bg-white"
              >
                <option value="unspecified">Ask during clarification</option>
                <option value="yes">Yes, include remote</option>
                <option value="no">No, local/onsite only</option>
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Experience Flexible?</label>
              <select
                value={experienceFlexible}
                onChange={(e) => setExperienceFlexible(e.target.value as "unspecified" | "yes" | "no")}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-md bg-white"
              >
                <option value="unspecified">Ask during clarification</option>
                <option value="yes">Yes, include adjacent</option>
                <option value="no">No, strict range</option>
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Include Related Titles?</label>
              <select
                value={includeRelatedTitles}
                onChange={(e) => setIncludeRelatedTitles(e.target.value as "unspecified" | "yes" | "no")}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-md bg-white"
              >
                <option value="unspecified">Ask during clarification</option>
                <option value="yes">Yes, expand titles</option>
                <option value="no">No, exact title only</option>
              </select>
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-xs text-slate-600 pt-1 cursor-pointer">
            <input
              type="checkbox"
              checked={skipClarification}
              onChange={(e) => setSkipClarification(e.target.checked)}
              className="rounded border-slate-300 text-accent-600 focus:ring-accent-500"
            />
            Skip interactive clarification step and run directly with defaults
          </label>
        </div>

        <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
          <button
            type="button"
            onClick={onCancel}
            className="px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting || !role.trim()}
            className="inline-flex items-center gap-2 px-5 py-2 text-sm font-semibold text-white bg-accent-600 rounded-md hover:bg-accent-500 disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {submitting ? "Launching Agent..." : "Start Research"}
          </button>
        </div>
      </form>
    </div>
  );
}
