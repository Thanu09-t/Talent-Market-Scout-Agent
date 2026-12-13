export type WorkflowPhase =
  | "queued"
  | "understanding_request"
  | "awaiting_clarification"
  | "planning_search"
  | "discovering_postings"
  | "extracting_information"
  | "analysing_market"
  | "generating_report"
  | "validating_results"
  | "completed"
  | "completed_with_warnings"
  | "failed";

export type SourceMode = "auto" | "live_only" | "sample_only";

export interface ResearchCreateRequest {
  role: string;
  location?: string | null;
  experience_level?: string | null;
  employment_type?: string | null;
  skills: string[];
  postings_limit: number;
  salary_expectation?: string | null;
  include_remote?: boolean | null;
  experience_flexible?: boolean | null;
  include_related_titles?: boolean | null;
  source_mode: SourceMode;
  skip_clarification: boolean;
}

export interface ClarificationQuestion {
  question_id: string;
  field_name: string;
  question: string;
  reason: string;
  options: string[];
  allow_custom: boolean;
  default_answer?: string | null;
}

export interface ClarificationAnswer {
  question_id: string;
  answer: string;
}

export interface ExecutionStepEvent {
  step_key: string;
  step_label: string;
  status: "pending" | "in_progress" | "completed" | "warning" | "failed" | "skipped";
  message: string;
  started_at?: string | null;
  completed_at?: string | null;
  details: Record<string, unknown>;
}

export interface ResearchStatusResponse {
  research_id: string;
  phase: WorkflowPhase;
  status_message: string;
  progress_percent: number;
  clarification_required: boolean;
  clarification_questions: ClarificationQuestion[];
  steps: ExecutionStepEvent[];
  warnings: string[];
  errors: string[];
  updated_at: string;
}

export interface ResearchSummaryResponse {
  research_id: string;
  role: string;
  location?: string | null;
  experience_level?: string | null;
  employment_type?: string | null;
  postings_limit: number;
  phase: WorkflowPhase;
  total_collected: number;
  unique_postings: number;
  live_postings_count: number;
  sample_postings_count: number;
  llm_mode: string;
  has_report: boolean;
  created_at: string;
  updated_at: string;
}

export interface DistributionItem {
  label: string;
  count: number;
  percentage: number;
}

export interface SourceDistributionItem {
  source_platform: string;
  data_origin: string;
  is_sample_data: boolean;
  count: number;
  percentage: number;
  status: string;
}

export interface SkillCountItem {
  skill: string;
  category: string;
  count: number;
  percentage: number;
  required_count: number;
  preferred_count: number;
}

export interface SkillPairItem {
  skill_a: string;
  skill_b: string;
  count: number;
  percentage: number;
}

export interface SalaryGroupStats {
  group_label: string;
  sample_size: number;
  min_salary: number;
  max_salary: number;
  mean_salary: number;
  median_salary: number;
}

export interface CurrencySalaryStats {
  currency: string;
  sample_size: number;
  min_salary: number;
  max_salary: number;
  mean_salary: number;
  median_salary: number;
  p25_salary?: number | null;
  p75_salary?: number | null;
  by_experience_band: SalaryGroupStats[];
  by_role: SalaryGroupStats[];
}

export interface MarketStatistics {
  total_collected: number;
  duplicates_removed: number;
  unique_postings: number;
  live_postings_count: number;
  sample_postings_count: number;
  job_title_distribution: DistributionItem[];
  source_distribution: SourceDistributionItem[];
  location_distribution: DistributionItem[];
  employment_type_distribution: DistributionItem[];
  remote_breakdown: Record<string, number>;
  experience_distribution: DistributionItem[];
  entry_level_count: number;
  entry_level_percentage: number;
  top_skills: SkillCountItem[];
  skills_by_category: Record<string, SkillCountItem[]>;
  skill_combinations: SkillPairItem[];
  emerging_technologies: SkillCountItem[];
  salary_summary: {
    disclosed_count: number;
    missing_count: number;
    disclosed_percentage: number;
    by_currency: CurrencySalaryStats[];
    insufficient_data_note?: string | null;
  };
  completeness_distribution: DistributionItem[];
  average_confidence_score: number;
  average_relevance_score: number;
}

export interface ReportSection {
  narrative: string;
  observed_facts: string[];
  interpretations: string[];
}

export interface EvidenceBackedObservation {
  statement: string;
  kind: "observed_fact" | "ai_interpretation";
  evidence_citation: string;
}

export interface RecommendationItem {
  focus_area: string;
  action: string;
  rationale: string;
  supporting_evidence: string;
}

export interface SourceReferenceItem {
  source_platform: string;
  data_origin: "live_api" | "sample_dataset";
  is_sample_data: boolean;
  posting_count: number;
  collection_status: string;
  sample_urls: string[];
}

export interface MarketIntelligenceReport {
  title: string;
  generated_at: string;
  research_id: string;
  executive_summary: ReportSection;
  search_criteria: {
    target_role: string;
    related_titles: string[];
    location: string;
    include_remote: boolean;
    experience_level: string;
    experience_flexible: boolean;
    employment_type: string;
    priority_skills: string[];
    requested_postings: number;
    salary_expectation?: string | null;
    clarifications_applied: Record<string, string>;
  };
  data_collection_summary: {
    total_collected: number;
    duplicates_removed: number;
    unique_postings_analysed: number;
    live_postings_count: number;
    sample_postings_count: number;
    sources_queried: string[];
    retrieval_timestamp: string;
    data_origin_summary: string;
  };
  job_demand_analysis: ReportSection;
  most_in_demand_skills: ReportSection;
  experience_distribution: ReportSection;
  salary_insights: ReportSection;
  emerging_technologies: ReportSection;
  key_market_observations: EvidenceBackedObservation[];
  recommendations_and_actions: RecommendationItem[];
  sources_and_references: SourceReferenceItem[];
  limitations_and_data_quality: {
    limitations: string[];
    missing_data_disclosures: string[];
    sample_data_disclosure?: string | null;
    llm_processing_mode: string;
    validation_status: "passed" | "passed_with_warnings" | "repaired";
    validation_notes: string[];
  };
}

export interface StructuredJobPosting {
  id: string;
  job_title: string;
  company_name: string;
  location: string;
  is_remote: boolean;
  employment_type: string;
  experience_requirement: string;
  experience_min_years?: number | null;
  experience_max_years?: number | null;
  experience_band: string;
  required_skills: string[];
  preferred_skills: string[];
  salary_range?: string | null;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_period?: string | null;
  salary_normalized_annual?: number | null;
  job_description: string;
  application_url: string;
  url_valid: boolean;
  source_platform: string;
  data_origin: "live_api" | "sample_dataset";
  is_sample_data: boolean;
  posting_date?: string | null;
  retrieval_date: string;
  collection_status: string;
  confidence_score: number;
  completeness_status: "complete" | "partial" | "minimal";
  extraction_method: string;
  relevance_score: number;
}

export interface SourceStatusTelemetry {
  source_name: string;
  data_origin: string;
  is_sample_data: boolean;
  status: string;
  fetched_count: number;
  matched_count: number;
  duration_ms: number;
  error_message?: string | null;
  queries_used?: string[];
}

export interface SearchStrategyPlan {
  primary_role: string;
  related_titles: string[];
  search_queries: string[];
  target_skills: string[];
  location_filters: string[];
  include_remote: boolean;
  selected_sources: string[];
  source_mode: SourceMode;
  rationale: string;
}

export interface ResearchDetailResponse {
  research_id: string;
  request_criteria: ResearchCreateRequest;
  normalized_requirements?: Record<string, unknown> | null;
  search_plan?: SearchStrategyPlan | null;
  phase: WorkflowPhase;
  status_message: string;
  progress_percent: number;
  clarification_required: boolean;
  clarification_questions: ClarificationQuestion[];
  clarification_answers: Record<string, string>;
  steps: ExecutionStepEvent[];
  source_statuses: SourceStatusTelemetry[];
  deduplication_summary?: {
    total_before_dedup: number;
    duplicates_removed: number;
    unique_count: number;
    url_duplicates: number;
    fuzzy_duplicates: number;
    duplicate_examples: string[];
  } | null;
  statistics?: MarketStatistics | null;
  report?: MarketIntelligenceReport | null;
  llm_mode: string;
  warnings: string[];
  errors: string[];
  created_at: string;
  updated_at: string;
}

export interface HealthResponse {
  status: string;
  database: string;
  llm_provider: string;
  llm_model: string;
  llm_configured: boolean;
  default_source_mode: SourceMode;
  sources_count: number;
  version: string;
}
