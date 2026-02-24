export type TokenResponse = {
  access_token: string;
  token_type: "bearer";
  role: string;
  org: string;
};

export type CaseListItem = {
  case_ref: string;
  opened_date: string;
  province: string;
  city: string;
  channel: string;
  estate_value_band: string;
  priority: string;
  source_system: string;
  current_stage_code: string;
  is_closed: boolean;
  risk_score: number | null;
};

export type CaseListResponse = {
  items: CaseListItem[];
  total: number;
  limit: number;
  offset: number;
};

export type CaseDetail = {
  case_ref: string;
  opened_date: string;
  province: string;
  city: string;
  channel: string;
  estate_value_band: string;
  marital_status: string;
  has_will: boolean;
  dispute_flag: boolean;
  low_liquidity_flag: boolean;
  informal_docs_flag: boolean;
  assigned_case_manager_user_key: string;
  assigned_executor_user_key: string;
  priority: string;
  source_system: string;
};

export type StageEvent = {
  stage_code: string;
  stage_name: string;
  stage_start_date: string;
  stage_end_date: string;
  duration_days: number;
  assigned_user_key: string;
  master_office_involved: boolean;
};

export type DocumentItem = {
  stage_code: string;
  doc_type: string;
  is_received: boolean;
  verification_status: string;
  rejection_reason?: string | null;
};

export type AverageStageDurationItem = {
  stage_code: string;
  avg_duration_days: number;
};

export type StuckCaseItem = {
  case_ref: string;
  current_stage_code: string;
  cycle_time_days: number;
  risk_score: number;
};

export type PortfolioAnalytics = {
  backlog_by_stage: Record<string, number>;
  avg_stage_durations: AverageStageDurationItem[];
  stuck_cases: StuckCaseItem[];
  doc_completeness: {
    total_docs: number;
    received_docs: number;
    verified_docs: number;
    missing_docs: number;
    completeness_ratio: number;
  };
  masters_metrics: {
    cases_with_masters_touchpoint: number;
    avg_masters_touchpoints: number;
    high_friction_cases: number;
  };
};

export type TrendPoint = {
  week_start: string;
  avg_cycle_time: number | null;
  avg_master_review_days: number | null;
  new_cases_count: number;
  closed_cases_count: number;
};

export type TrendsResponse = {
  items: TrendPoint[];
};

export type RiskDistributionItem = {
  risk_band: "low" | "medium" | "high";
  province: string;
  source_system: string;
  executor: string;
  count: number;
};

export type RiskDistributionResponse = {
  items: RiskDistributionItem[];
};

export type ExecutorPerformanceItem = {
  executor_name: string;
  active_cases: number;
  avg_cycle_time: number;
  high_risk_pct: number;
  sla_breach_pct: number;
};

export type ExecutorPerformanceResponse = {
  items: ExecutorPerformanceItem[];
};

export type ExecutorPerformanceSummary = {
  median_cycle_time: number;
  average_cycle_time: number;
  sla_breach_rate: number;
  high_risk_rate: number;
  total_executors: number;
};

export type ExecutorPerformanceInsightsResponse = {
  items: ExecutorPerformanceItem[];
  summary: ExecutorPerformanceSummary;
  available_provinces: string[];
  available_source_systems: string[];
  available_risk_bands: Array<"low" | "medium" | "high">;
};

export type AdvancedStuckCaseItem = {
  case_ref: string;
  stage: string;
  days_in_stage: number;
  expected_days: number;
  risk_score: number;
};

export type StuckCasesResponse = {
  items: AdvancedStuckCaseItem[];
};

export type BottleneckHeatmapItem = {
  stage: string;
  avg_days: number;
  expected_days: number;
  pressure_ratio: number;
};

export type BottleneckHeatmapResponse = {
  items: BottleneckHeatmapItem[];
};

export type BacklogRagSummary = {
  total: number;
  green: number;
  amber: number;
  red: number;
};

export type StageAgingSummaryItem = {
  stage_code: string;
  case_count: number;
  expected_days: number;
  p50_days: number;
  p90_days: number;
  breach_rate: number;
};

export type BlockerBurdenItem = {
  blocker_type: string;
  open_count: number;
  aged_over_14: number;
  aged_over_30: number;
};

export type AtRiskCaseNowItem = {
  case_ref: string;
  current_stage_code: string;
  days_in_stage: number;
  expected_days: number;
  risk_score: number;
  open_blockers: number;
  rag_state: "green" | "amber" | "red";
};

export type OperationsControlTowerResponse = {
  generated_at: string;
  total_active_cases: number;
  backlog_rag: BacklogRagSummary;
  stage_aging: StageAgingSummaryItem[];
  blocker_burden: BlockerBurdenItem[];
  at_risk_cases: AtRiskCaseNowItem[];
};

export type PublicTrackCaseSummary = {
  case_ref: string;
  province: string;
  opened_date: string;
};

export type PublicTrackResponse = {
  case: PublicTrackCaseSummary;
  current_stage: string;
  is_closed: boolean;
  stages: Array<{
    stage_code: string;
    stage_name: string;
    stage_start_date: string;
    stage_end_date: string;
    duration_days: number;
    master_office_involved: boolean;
  }>;
  documents: Array<{
    stage_code: string;
    doc_type: string;
    is_received: boolean;
    verification_status: string;
  }>;
  milestones: Array<{
    stage_code: string;
    stage_name: string;
    status_label: string;
    owner_label: string;
    action_summary: string;
    started_on: string;
    ended_on: string;
    duration_days: number;
    expected_days: number;
    delayed_by_days: number;
  }>;
  blockers: Array<{
    blocker_type: string;
    reason: string;
    owner_label: string;
    next_action: string;
    status: string;
  }>;
  action_needed: Array<{
    item_type: string;
    detail: string;
    due_hint?: string | null;
  }>;
  document_receipts: Array<{
    doc_type: string;
    stage_code: string;
    received: boolean;
    received_date?: string | null;
  }>;
  expected_timeline_note?: string | null;
};

export type PublicMastersPerformanceResponse = {
  avg_master_stage_durations: AverageStageDurationItem[];
  master_backlog_distribution: Record<string, number>;
  weekly_master_review_trend: TrendPoint[];
  stuck_count: number;
};
