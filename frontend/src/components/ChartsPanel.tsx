import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts";
import { Layers, Briefcase, GraduationCap, Banknote, Sparkles, GitMerge } from "lucide-react";
import type { MarketStatistics } from "../types/research";

const BLUE_PALETTE = ["#1D4ED8", "#2563EB", "#0F2038", "#3B82F6", "#60A5FA", "#64748B", "#D97706"];

function formatCurrencyValue(val: number, currency: string): string {
  if (currency === "INR") {
    const lpa = val / 100_000;
    return `INR ${lpa.toFixed(1)} LPA`;
  }
  return `${currency} ${Math.round(val).toLocaleString()}`;
}

export function ChartsPanel({ statistics }: { statistics: MarketStatistics }) {
  const topSkillsChart = statistics.top_skills.slice(0, 10).map((s) => ({
    skill: s.skill,
    Required: s.required_count,
    Preferred: s.preferred_count,
    percentage: s.percentage,
  }));

  const titleChart = statistics.job_title_distribution.slice(0, 8).map((t) => ({
    name: t.label.length > 26 ? `${t.label.slice(0, 24)}…` : t.label,
    fullName: t.label,
    count: t.count,
    percentage: t.percentage,
  }));

  const expChart = statistics.experience_distribution.map((e) => ({
    name: e.label.replace(" / Entry (0-2 yrs)", "").replace(" (2-5 yrs)", "").replace(" (5-8 yrs)", ""),
    fullName: e.label,
    count: e.count,
    percentage: e.percentage,
  }));

  const sourceChart = statistics.source_distribution.map((s) => ({
    name: s.is_sample_data ? `${s.source_platform} [Sample]` : s.source_platform,
    value: s.count,
    isSample: s.is_sample_data,
  }));

  return (
    <div className="space-y-6">
      {/* KPI Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Collected / Deduplicated</span>
            <Layers className="w-4 h-4 text-accent-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-navy-950">{statistics.unique_postings}</span>
            <span className="text-xs text-slate-500">
              {statistics.total_collected - statistics.duplicates_removed > statistics.unique_postings
                ? `analysed of ${statistics.total_collected - statistics.duplicates_removed} unique (${statistics.total_collected} collected, ${statistics.duplicates_removed} dups)`
                : `unique of ${statistics.total_collected} (${statistics.duplicates_removed} dups removed)`}
            </span>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Data Origin Split</span>
            <Briefcase className="w-4 h-4 text-accent-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-navy-950">{statistics.live_postings_count}</span>
            <span className="text-xs text-slate-500">
              live API / <span className="font-medium text-amber-700">{statistics.sample_postings_count} sample</span>
            </span>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Entry / Fresher (0-2 yrs)</span>
            <GraduationCap className="w-4 h-4 text-accent-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-navy-950">{statistics.entry_level_percentage}%</span>
            <span className="text-xs text-slate-500">
              {statistics.entry_level_count} of {statistics.unique_postings} postings
            </span>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 uppercase tracking-wider">
            <span>Salary Disclosure</span>
            <Banknote className="w-4 h-4 text-accent-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-navy-950">{statistics.salary_summary.disclosed_percentage}%</span>
            <span className="text-xs text-slate-500">
              {statistics.salary_summary.disclosed_count} disclosed / {statistics.salary_summary.missing_count} missing
            </span>
          </div>
        </div>
      </div>

      {/* Main Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top Skills */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="mb-4">
            <h4 className="text-sm font-semibold text-navy-950">Most Demanded Technical Skills</h4>
            <p className="text-xs text-slate-500">Required vs preferred mentions across n={statistics.unique_postings} postings</p>
          </div>
          {topSkillsChart.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topSkillsChart} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis type="category" dataKey="skill" width={115} tick={{ fontSize: 11, fill: "#0F2038" }} />
                  <Tooltip
                    contentStyle={{ borderRadius: "6px", borderColor: "#CBD5E1", fontSize: "12px" }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="Required" stackId="a" fill="#1D4ED8" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="Preferred" stackId="a" fill="#93C5FD" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-60 flex items-center justify-center text-sm text-slate-500">No skills extracted.</div>
          )}
        </div>

        {/* Job Title Distribution */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="mb-4">
            <h4 className="text-sm font-semibold text-navy-950">Job Title Distribution</h4>
            <p className="text-xs text-slate-500">Volume by observed role cluster</p>
          </div>
          {titleChart.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={titleChart} margin={{ top: 5, right: 20, left: 0, bottom: 35 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis
                    dataKey="name"
                    angle={-22}
                    textAnchor="end"
                    interval={0}
                    height={65}
                    tick={{ fontSize: 10, fill: "#334155" }}
                  />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} />
                  <Tooltip contentStyle={{ borderRadius: "6px", borderColor: "#CBD5E1", fontSize: "12px" }} />
                  <Bar dataKey="count" name="Postings" fill="#0F2038" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-60 flex items-center justify-center text-sm text-slate-500">No titles available.</div>
          )}
        </div>
      </div>

      {/* Main Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Experience Distribution */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="mb-4">
            <h4 className="text-sm font-semibold text-navy-950">Experience Requirement Distribution</h4>
            <p className="text-xs text-slate-500">Breakdown by seniority band</p>
          </div>
          {expChart.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={expChart} margin={{ top: 5, right: 20, left: 0, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#334155" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} />
                  <Tooltip contentStyle={{ borderRadius: "6px", borderColor: "#CBD5E1", fontSize: "12px" }} />
                  <Bar dataKey="count" name="Postings" fill="#2563EB" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-60 flex items-center justify-center text-sm text-slate-500">No experience data.</div>
          )}
        </div>

        {/* Source Distribution */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="mb-4">
            <h4 className="text-sm font-semibold text-navy-950">Source Platform Distribution</h4>
            <p className="text-xs text-slate-500">Live public APIs vs labelled Curated Sample Dataset</p>
          </div>
          {sourceChart.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={sourceChart}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={2}
                  >
                    {sourceChart.map((entry, idx) => (
                      <Cell
                        key={entry.name}
                        fill={entry.isSample ? "#D97706" : BLUE_PALETTE[idx % (BLUE_PALETTE.length - 1)]}
                      />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={{ borderRadius: "6px", borderColor: "#CBD5E1", fontSize: "12px" }} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-60 flex items-center justify-center text-sm text-slate-500">No source data.</div>
          )}
        </div>
      </div>

      {/* Salary Insights Panel */}
      <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h4 className="text-sm font-semibold text-navy-950">Compensation & Salary Analysis</h4>
            <p className="text-xs text-slate-500">
              Calculated deterministically strictly from postings with explicitly disclosed ranges (never estimated)
            </p>
          </div>
        </div>

        {statistics.salary_summary.insufficient_data_note && (
          <div className="mb-4 px-3.5 py-2.5 bg-slate-50 border border-slate-200 rounded text-xs text-slate-700">
            {statistics.salary_summary.insufficient_data_note}
          </div>
        )}

        {statistics.salary_summary.by_currency.length > 0 ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {statistics.salary_summary.by_currency.map((cur) => (
              <div key={cur.currency} className="border border-slate-200 rounded-md p-4 bg-slate-50/50 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-navy-950">{cur.currency} Annual Compensation</span>
                  <span className="text-xs font-mono text-slate-600">n={cur.sample_size} postings</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="bg-white p-2.5 rounded border border-slate-200">
                    <div className="text-slate-500">Minimum</div>
                    <div className="font-semibold text-navy-950 mt-0.5">{formatCurrencyValue(cur.min_salary, cur.currency)}</div>
                  </div>
                  <div className="bg-white p-2.5 rounded border border-slate-200">
                    <div className="text-slate-500">Median</div>
                    <div className="font-semibold text-accent-600 mt-0.5">{formatCurrencyValue(cur.median_salary, cur.currency)}</div>
                  </div>
                  <div className="bg-white p-2.5 rounded border border-slate-200">
                    <div className="text-slate-500">Mean</div>
                    <div className="font-semibold text-navy-950 mt-0.5">{formatCurrencyValue(cur.mean_salary, cur.currency)}</div>
                  </div>
                  <div className="bg-white p-2.5 rounded border border-slate-200">
                    <div className="text-slate-500">Maximum</div>
                    <div className="font-semibold text-navy-950 mt-0.5">{formatCurrencyValue(cur.max_salary, cur.currency)}</div>
                  </div>
                </div>
                {cur.by_experience_band.length > 0 && (
                  <div className="h-44 pt-2">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={cur.by_experience_band.map((g) => ({
                          band: g.group_label.split(" (")[0],
                          Median: g.median_salary,
                          Mean: g.mean_salary,
                        }))}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="band" tick={{ fontSize: 10, fill: "#334155" }} />
                        <YAxis tick={{ fontSize: 10, fill: "#475569" }} />
                        <Tooltip contentStyle={{ borderRadius: "6px", borderColor: "#CBD5E1", fontSize: "12px" }} />
                        <Legend wrapperStyle={{ fontSize: "11px" }} />
                        <Bar dataKey="Median" fill="#1D4ED8" radius={[3, 3, 0, 0]} />
                        <Bar dataKey="Mean" fill="#64748B" radius={[3, 3, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="text-sm text-slate-500 py-4">
            No numeric salary ranges were available in this dataset.
          </div>
        )}
      </div>

      {/* Co-occurring Skills & Emerging Tech */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <GitMerge className="w-4 h-4 text-accent-600" />
            <h4 className="text-sm font-semibold text-navy-950">Recurring Skill Combinations</h4>
          </div>
          {statistics.skill_combinations.length > 0 ? (
            <div className="space-y-2">
              {statistics.skill_combinations.slice(0, 8).map((pair) => (
                <div key={`${pair.skill_a}-${pair.skill_b}`} className="flex items-center justify-between text-xs py-1.5 border-b border-slate-100 last:border-0">
                  <span className="font-medium text-navy-900">
                    {pair.skill_a} + {pair.skill_b}
                  </span>
                  <span className="font-mono text-slate-600">
                    {pair.count} postings ({pair.percentage}%)
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-slate-500">Not enough co-occurring pairs in this sample.</div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-accent-600" />
            <h4 className="text-sm font-semibold text-navy-950">Emerging Technologies Detected</h4>
          </div>
          {statistics.emerging_technologies.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {statistics.emerging_technologies.map((tech) => (
                <div
                  key={tech.skill}
                  className="px-2.5 py-1.5 rounded-md bg-blue-50 border border-blue-200 text-xs flex items-center gap-2"
                >
                  <span className="font-medium text-navy-950">{tech.skill}</span>
                  <span className="font-mono text-accent-600 font-semibold">{tech.percentage}%</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-slate-500">No emerging technologies matched in this cohort.</div>
          )}
        </div>
      </div>
    </div>
  );
}
