import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { api, isAbortError } from "../api/client";
import type {
  CaseDetail,
  CaseListItem,
  DocumentItem,
  OperationsControlTowerResponse,
  PortfolioAnalytics,
  TrendPoint,
} from "../api/types";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { CaseListItemCard } from "../components/CaseListItem";
import { FiltersBar } from "../components/FiltersBar";
import { InsightCard } from "../components/InsightCard";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { StatusPill } from "../components/StatusPill";
import { formatDateShort, formatDateTimeShort } from "../utils/date";

type RiskBand = "" | "low" | "medium" | "high";
type QueueTab = "my-cases" | "at-risk" | "missing-docs" | "recently-updated";
type AssigneeSnapshot = {
  executor: string;
  manager: string;
};
const SAMPLE_SIZE_OPTIONS = [20, 40, 80, 120, 200] as const;
const DEFAULT_SAMPLE_SIZE = 40;

const QUEUE_TABS: QueueTab[] = ["my-cases", "at-risk", "missing-docs", "recently-updated"];

function validQueueTab(value: string | null): QueueTab {
  return QUEUE_TABS.includes(value as QueueTab) ? (value as QueueTab) : "my-cases";
}

function validRisk(value: string | null): RiskBand {
  if (value === "low" || value === "medium" || value === "high") return value;
  return "";
}

function validSampleSize(value: string | null): number {
  if (!value) return DEFAULT_SAMPLE_SIZE;
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return DEFAULT_SAMPLE_SIZE;
  if (SAMPLE_SIZE_OPTIONS.includes(numeric as (typeof SAMPLE_SIZE_OPTIONS)[number])) return numeric;
  return DEFAULT_SAMPLE_SIZE;
}

function riskBand(score: number | null): Exclude<RiskBand, ""> {
  if (score === null || score === undefined) return "low";
  if (score >= 70) return "high";
  if (score >= 40) return "medium";
  return "low";
}

function riskPill(score: number | null): { label: string; tone: "success" | "warning" | "danger" | "neutral" } {
  if (score === null || score === undefined) return { label: "Unknown", tone: "neutral" };
  if (score >= 70) return { label: "High Risk", tone: "danger" };
  if (score >= 40) return { label: "Medium Risk", tone: "warning" };
  return { label: "Low Risk", tone: "success" };
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [health, setHealth] = useState<"loading" | "online" | "offline">("loading");
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [portfolio, setPortfolio] = useState<PortfolioAnalytics | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [stuckCaseRefs, setStuckCaseRefs] = useState<Set<string>>(new Set());
  const [controlTower, setControlTower] = useState<OperationsControlTowerResponse | null>(null);

  const [missingDocsByCase, setMissingDocsByCase] = useState<Record<string, number>>({});
  const [pendingVerificationByCase, setPendingVerificationByCase] = useState<Record<string, number>>({});
  const [assigneesByCase, setAssigneesByCase] = useState<Record<string, AssigneeSnapshot>>({});

  const [dashboardLoading, setDashboardLoading] = useState(true);
  const [reviewerLoading, setReviewerLoading] = useState(false);

  const [queueError, setQueueError] = useState<string | null>(null);
  const [insightsError, setInsightsError] = useState<string | null>(null);
  const [reviewerError, setReviewerError] = useState<string | null>(null);

  const [queueTab, setQueueTab] = useState<QueueTab>(validQueueTab(searchParams.get("queue")));
  const [provinceFilter, setProvinceFilter] = useState(searchParams.get("province") ?? "");
  const [stageFilter, setStageFilter] = useState(searchParams.get("stage") ?? "");
  const [riskFilter, setRiskFilter] = useState<RiskBand>(validRisk(searchParams.get("risk")));
  const [selectedExecutor, setSelectedExecutor] = useState(searchParams.get("executor") ?? "");
  const [sampleSize, setSampleSize] = useState<number>(validSampleSize(searchParams.get("sample")));

  const documentCacheRef = useRef<Map<string, DocumentItem[]>>(new Map());
  const caseCacheRef = useRef<Map<string, CaseDetail>>(new Map());

  useEffect(() => {
    const nextParams = new URLSearchParams();
    if (queueTab !== "my-cases") nextParams.set("queue", queueTab);
    if (provinceFilter) nextParams.set("province", provinceFilter);
    if (stageFilter) nextParams.set("stage", stageFilter);
    if (riskFilter) nextParams.set("risk", riskFilter);
    if (selectedExecutor) nextParams.set("executor", selectedExecutor);
    if (sampleSize !== DEFAULT_SAMPLE_SIZE) nextParams.set("sample", String(sampleSize));
    setSearchParams(nextParams, { replace: true });
  }, [provinceFilter, queueTab, riskFilter, sampleSize, selectedExecutor, setSearchParams, stageFilter]);

  useEffect(() => {
    let active = true;
    let currentController: AbortController | null = null;

    async function checkHealth() {
      currentController?.abort();
      const controller = new AbortController();
      currentController = controller;
      try {
        const healthResponse = await api.health({ signal: controller.signal });
        if (!active) return;
        setHealth(healthResponse.status === "ok" ? "online" : "offline");
      } catch (error) {
        if (!active || isAbortError(error)) return;
        setHealth("offline");
      }
    }

    checkHealth();
    const timer = window.setInterval(checkHealth, 10000);
    return () => {
      active = false;
      currentController?.abort();
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function loadDashboardData() {
      setDashboardLoading(true);
      setQueueError(null);
      setInsightsError(null);

      const [casesResult, portfolioResult, trendsResult, stuckResult, controlTowerResult] = await Promise.allSettled([
        api.listCases({ limit: 200, offset: 0 }, { signal: controller.signal }),
        api.portfolio({ signal: controller.signal }),
        api.trends({ signal: controller.signal }),
        api.stuckCases({ signal: controller.signal }),
        api.operationsControlTower({ signal: controller.signal }),
      ]);

      if (!active) return;

      if (casesResult.status === "fulfilled") {
        setCases(casesResult.value.items);
      } else if (!isAbortError(casesResult.reason)) {
        setQueueError("Failed to load case queue.");
      }

      if (portfolioResult.status === "fulfilled") {
        setPortfolio(portfolioResult.value);
      }
      if (trendsResult.status === "fulfilled") {
        setTrends(trendsResult.value.items);
      }
      if (stuckResult.status === "fulfilled") {
        setStuckCaseRefs(new Set(stuckResult.value.items.map((item) => item.case_ref)));
      }
      if (controlTowerResult.status === "fulfilled") {
        setControlTower(controlTowerResult.value);
      }

      const insightFailures = [portfolioResult, trendsResult, stuckResult, controlTowerResult].some(
        (result) => result.status === "rejected" && !isAbortError(result.reason)
      );
      if (insightFailures) setInsightsError("Some insight panels could not be loaded.");

      setLastUpdated(formatDateTimeShort(new Date().toISOString()));
      setDashboardLoading(false);
    }

    loadDashboardData().catch((error) => {
      if (!active || isAbortError(error)) return;
      setQueueError("Failed to load case queue.");
      setInsightsError("Some insight panels could not be loaded.");
      setDashboardLoading(false);
    });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const sample = cases.filter((item) => !item.is_closed).slice(0, sampleSize);

    async function enrichReviewerData() {
      if (!sample.length) {
        setMissingDocsByCase({});
        setPendingVerificationByCase({});
        setAssigneesByCase({});
        return;
      }

      setReviewerLoading(true);
      setReviewerError(null);

      const rows = await Promise.allSettled(
        sample.map(async (item) => {
          const cachedDocs = documentCacheRef.current.get(item.case_ref);
          const cachedDetail = caseCacheRef.current.get(item.case_ref);
          const docs =
            cachedDocs ??
            (await api.listDocuments(item.case_ref, { signal: controller.signal }));
          const detail =
            cachedDetail ??
            (await api.getCase(item.case_ref, { signal: controller.signal }));

          if (!cachedDocs) documentCacheRef.current.set(item.case_ref, docs);
          if (!cachedDetail) caseCacheRef.current.set(item.case_ref, detail);

          return {
            caseRef: item.case_ref,
            missingCount: docs.filter((doc) => !doc.is_received).length,
            pendingVerificationCount: docs.filter(
              (doc) => doc.is_received && doc.verification_status !== "Verified"
            ).length,
            assignee: {
              executor: detail.assigned_executor_user_key,
              manager: detail.assigned_case_manager_user_key,
            },
          };
        })
      );

      if (!active) return;
      const successRows = rows
        .filter((row): row is PromiseFulfilledResult<{
          caseRef: string;
          missingCount: number;
          pendingVerificationCount: number;
          assignee: AssigneeSnapshot;
        }> => row.status === "fulfilled")
        .map((row) => row.value);

      setMissingDocsByCase(Object.fromEntries(successRows.map((row) => [row.caseRef, row.missingCount])));
      setPendingVerificationByCase(
        Object.fromEntries(successRows.map((row) => [row.caseRef, row.pendingVerificationCount]))
      );
      setAssigneesByCase(Object.fromEntries(successRows.map((row) => [row.caseRef, row.assignee])));

      if (!successRows.length) setReviewerError("Reviewer workload details are unavailable.");
      setReviewerLoading(false);
    }

    enrichReviewerData().catch((error) => {
      if (!active || isAbortError(error)) return;
      setReviewerError("Reviewer workload details are unavailable.");
      setReviewerLoading(false);
    });

    return () => {
      active = false;
      controller.abort();
    };
  }, [cases, sampleSize]);

  const activeCases = useMemo(() => cases.filter((item) => !item.is_closed), [cases]);
  const filteredCases = useMemo(
    () =>
      activeCases.filter((item) => {
        if (provinceFilter && item.province !== provinceFilter) return false;
        if (stageFilter && item.current_stage_code !== stageFilter) return false;
        if (riskFilter && riskBand(item.risk_score) !== riskFilter) return false;
        return true;
      }),
    [activeCases, provinceFilter, riskFilter, stageFilter]
  );
  const atRiskCases = useMemo(
    () => filteredCases.filter((item) => riskBand(item.risk_score) === "high" || stuckCaseRefs.has(item.case_ref)),
    [filteredCases, stuckCaseRefs]
  );
  const missingDocsCases = useMemo(
    () => filteredCases.filter((item) => (missingDocsByCase[item.case_ref] ?? 0) > 0),
    [filteredCases, missingDocsByCase]
  );
  const recentlyUpdatedCases = useMemo(
    () =>
      [...filteredCases].sort(
        (a, b) => new Date(b.opened_date).getTime() - new Date(a.opened_date).getTime()
      ),
    [filteredCases]
  );
  const newThisWeekCount = useMemo(() => {
    if (!recentlyUpdatedCases.length) return 0;
    const latest = new Date(recentlyUpdatedCases[0].opened_date).getTime();
    const weekAgo = latest - 7 * 24 * 60 * 60 * 1000;
    return recentlyUpdatedCases.filter((item) => new Date(item.opened_date).getTime() >= weekAgo).length;
  }, [recentlyUpdatedCases]);
  const queueRows = useMemo(() => {
    const byTab: Record<QueueTab, CaseListItem[]> = {
      "my-cases": recentlyUpdatedCases,
      "at-risk": atRiskCases,
      "missing-docs": missingDocsCases,
      "recently-updated": recentlyUpdatedCases,
    };
    return byTab[queueTab].slice(0, 10);
  }, [atRiskCases, missingDocsCases, queueTab, recentlyUpdatedCases]);
  const noDataAvailable = !dashboardLoading && !queueError && cases.length === 0;
  const recentActivity = useMemo(
    () =>
      recentlyUpdatedCases.slice(0, 15).map((item) => ({
        id: item.case_ref,
        text: `${item.case_ref} is in ${item.current_stage_code} (${item.city}, ${item.province})`,
        date: formatDateShort(item.opened_date),
      })),
    [recentlyUpdatedCases]
  );
  const provinces = useMemo(() => [...new Set(activeCases.map((item) => item.province))].sort(), [activeCases]);
  const stages = useMemo(() => [...new Set(activeCases.map((item) => item.current_stage_code))].sort(), [activeCases]);

  const topBacklogProvince = useMemo(() => {
    const totals = new Map<string, number>();
    filteredCases.forEach((item) => totals.set(item.province, (totals.get(item.province) ?? 0) + 1));
    return [...totals.entries()].sort((a, b) => b[1] - a[1])[0] ?? ["-", 0];
  }, [filteredCases]);
  const longestStage = useMemo(() => {
    if (!portfolio?.avg_stage_durations.length) return null;
    return [...portfolio.avg_stage_durations].sort((a, b) => b.avg_duration_days - a.avg_duration_days)[0];
  }, [portfolio?.avg_stage_durations]);
  const missingDocsRate = useMemo(() => {
    const sampled = filteredCases.filter((item) => item.case_ref in missingDocsByCase);
    if (!sampled.length) return "0%";
    const missing = sampled.filter((item) => (missingDocsByCase[item.case_ref] ?? 0) > 0).length;
    return `${((missing / sampled.length) * 100).toFixed(1)}%`;
  }, [filteredCases, missingDocsByCase]);
  const atRiskRate = useMemo(
    () => (filteredCases.length ? `${((atRiskCases.length / filteredCases.length) * 100).toFixed(1)}%` : "0%"),
    [atRiskCases.length, filteredCases.length]
  );
  const provinceBars = useMemo(() => {
    const totals = new Map<string, number>();
    filteredCases.forEach((item) => totals.set(item.province, (totals.get(item.province) ?? 0) + 1));
    const rows = [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
    const max = rows[0]?.[1] ?? 1;
    return rows.map(([name, value]) => ({ name, value, width: `${Math.max(14, (value / max) * 100)}%` }));
  }, [filteredCases]);

  const latestTrend = trends[trends.length - 1];
  const availableExecutors = useMemo(
    () => [...new Set(Object.values(assigneesByCase).map((item) => item.executor))].sort(),
    [assigneesByCase]
  );
  const worstAgingStage = useMemo(
    () =>
      controlTower?.stage_aging.length
        ? [...controlTower.stage_aging].sort((a, b) => b.breach_rate - a.breach_rate || b.p90_days - a.p90_days)[0]
        : null,
    [controlTower?.stage_aging]
  );
  const topBlockerType = useMemo(() => controlTower?.blocker_burden[0] ?? null, [controlTower?.blocker_burden]);

  useEffect(() => {
    if (!availableExecutors.length) return;
    if (!selectedExecutor || !availableExecutors.includes(selectedExecutor)) {
      setSelectedExecutor(availableExecutors[0]);
    }
  }, [availableExecutors, selectedExecutor]);

  const executorCases = useMemo(
    () =>
      filteredCases.filter(
        (item) => selectedExecutor && assigneesByCase[item.case_ref]?.executor === selectedExecutor
      ),
    [assigneesByCase, filteredCases, selectedExecutor]
  );
  const executorDocsAwaitingVerification = useMemo(
    () => executorCases.reduce((total, item) => total + (pendingVerificationByCase[item.case_ref] ?? 0), 0),
    [executorCases, pendingVerificationByCase]
  );
  const executorNextActions = useMemo(
    () =>
      executorCases
        .map((item) => ({
          caseRef: item.case_ref,
          missingDocs: missingDocsByCase[item.case_ref] ?? 0,
          pendingDocs: pendingVerificationByCase[item.case_ref] ?? 0,
          risk: riskBand(item.risk_score),
        }))
        .sort((a, b) => b.missingDocs + b.pendingDocs - (a.missingDocs + a.pendingDocs))
        .slice(0, 6),
    [executorCases, missingDocsByCase, pendingVerificationByCase]
  );

  return (
    <section className="page-stack">
      <PageHeader
        title="Operations Dashboard"
        subtitle="Work queue, filterable insights, and case-level drill-down in one screen."
        rightSlot={
          <StatusPill
            label={health === "online" ? "API Connected" : health === "offline" ? "API Offline" : "Checking API"}
            tone={health === "online" ? "success" : health === "offline" ? "danger" : "info"}
          />
        }
      />

      <div className="sr-live" aria-live="polite">
        {dashboardLoading
          ? "Loading dashboard"
          : noDataAvailable
            ? "No data available. Seed is required."
          : queueError || insightsError || reviewerError
            ? `Dashboard errors: ${[queueError, insightsError, reviewerError].filter(Boolean).join(". ")}`
            : "Dashboard updated"}
      </div>

      <p className="muted">Last updated: {lastUpdated ?? "Loading..."}</p>
      {noDataAvailable && (
        <Card title="No Portfolio Data Found" subtitle="The platform is running but there are no seeded case records yet.">
          <p className="muted">
            Run once:{" "}
            <code>
              docker compose exec backend python -c "from sqlmodel import Session; from app.db import engine; from app.services.seed import seed_from_zip; s=Session(engine); print(seed_from_zip(s, '/data/estateops_synthetic_dataset.zip', create_demo_users=True)); s.close()"
            </code>
          </p>
        </Card>
      )}

      <section className="kpi-grid kpi-grid-wide">
        {(dashboardLoading ? [1, 2, 3, 4] : []).map((item) => (
          <div key={item} className="skeleton skeleton-card" />
        ))}
        {!dashboardLoading && (
          <>
            <button
              type="button"
              className="stat-card-button"
              onClick={() => {
                setRiskFilter("");
                setQueueTab("my-cases");
              }}
            >
              <StatCard label="Active Cases" value={filteredCases.length.toLocaleString()} helper="Click to reset work queue" />
            </button>
            <button
              type="button"
              className="stat-card-button"
              onClick={() => {
                setRiskFilter("high");
                setQueueTab("at-risk");
              }}
            >
              <StatCard label="At Risk" value={atRiskCases.length.toLocaleString()} helper="Click to filter high risk" />
            </button>
            <button type="button" className="stat-card-button" onClick={() => setQueueTab("missing-docs")}>
              <StatCard
                label="Missing Docs"
                value={missingDocsCases.length.toLocaleString()}
                helper={reviewerLoading ? `Scanning ${sampleSize} sampled cases...` : "Click for missing-doc queue"}
              />
            </button>
            <button type="button" className="stat-card-button" onClick={() => setQueueTab("recently-updated")}>
              <StatCard
                label="New This Week"
                value={newThisWeekCount.toLocaleString()}
                helper={`Trend feed: ${latestTrend?.new_cases_count ?? 0} new in latest week`}
              />
            </button>
          </>
        )}
      </section>

      <Card title="Filters" subtitle="Narrow the dashboard by province, stage, and risk profile.">
        <FiltersBar
          provinces={provinces}
          stages={stages}
          province={provinceFilter}
          stage={stageFilter}
          risk={riskFilter}
          onProvinceChange={setProvinceFilter}
          onStageChange={setStageFilter}
          onRiskChange={setRiskFilter}
          onClear={() => {
            setProvinceFilter("");
            setStageFilter("");
            setRiskFilter("");
            setQueueTab("my-cases");
          }}
        />
        <div className="sample-size-control">
          <label className="field-label" htmlFor="sample-size-select">
            Insights sample size
          </label>
          <select id="sample-size-select" value={sampleSize} onChange={(event) => setSampleSize(Number(event.target.value))}>
            {SAMPLE_SIZE_OPTIONS.map((size) => (
              <option key={size} value={size}>
                {size} active cases
              </option>
            ))}
          </select>
          <p className="muted">Larger samples improve insight accuracy but can load slower.</p>
        </div>
      </Card>

      <section className="dashboard-middle">
        <Card
          title="Work Queue"
          subtitle="Focused list of up to 10 cases to action now."
          rightSlot={
            <Link to="/cases" className="view-all-link">
              View all
            </Link>
          }
        >
          {queueError && <p className="error-text">{queueError}</p>}
          <div className="queue-tabs">
            <button type="button" className={queueTab === "my-cases" ? "queue-tab active" : "queue-tab"} onClick={() => setQueueTab("my-cases")}>
              My Cases
            </button>
            <button type="button" className={queueTab === "at-risk" ? "queue-tab active" : "queue-tab"} onClick={() => setQueueTab("at-risk")}>
              At Risk
            </button>
            <button
              type="button"
              className={queueTab === "missing-docs" ? "queue-tab active" : "queue-tab"}
              onClick={() => setQueueTab("missing-docs")}
            >
              Missing Docs
            </button>
            <button
              type="button"
              className={queueTab === "recently-updated" ? "queue-tab active" : "queue-tab"}
              onClick={() => setQueueTab("recently-updated")}
            >
              Recently Updated
            </button>
          </div>

          {dashboardLoading ? (
            <div className="skeleton-stack">
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
            </div>
          ) : (
            <div className="case-list-stack">
              {queueRows.length === 0 && <p className="muted">No cases match the current queue and filters.</p>}
              {queueRows.map((item) => {
                const risk = riskPill(item.risk_score);
                return (
                  <CaseListItemCard
                    key={item.case_ref}
                    item={item}
                    riskLabel={risk.label}
                    riskTone={risk.tone}
                    rightMeta={<Badge label={formatDateShort(item.opened_date)} tone="neutral" />}
                    onClick={() => navigate(`/cases/${encodeURIComponent(item.case_ref)}`)}
                  />
                );
              })}
            </div>
          )}
        </Card>

        <div className="insights-grid">
          {insightsError && <p className="error-text insights-error">{insightsError}</p>}
          <InsightCard
            title="Top Backlog Province"
            value={topBacklogProvince[0]}
            detail={`${topBacklogProvince[1].toLocaleString()} active cases in current filter`}
          />
          <InsightCard
            title="Longest Stage Avg Duration"
            value={longestStage ? `${longestStage.stage_code}` : "-"}
            detail={longestStage ? `${longestStage.avg_duration_days.toFixed(1)} days average` : "No duration data"}
          />
          <InsightCard
            title="At-Risk Mix"
            value={atRiskRate}
            detail={`Backlog RAG: ${controlTower?.backlog_rag.red ?? 0} red / ${controlTower?.backlog_rag.amber ?? 0} amber`}
          />
          <InsightCard
            title="Missing Documents (Sampled)"
            value={missingDocsRate}
            detail={`Based on up to ${sampleSize} sampled active cases for fast triage.`}
          />
          <InsightCard
            title="Worst Stage Aging (P90)"
            value={worstAgingStage?.stage_code ?? "-"}
            detail={
              worstAgingStage
                ? `${worstAgingStage.p90_days.toFixed(1)}d p90 vs ${worstAgingStage.expected_days}d expected`
                : "No aging profile"
            }
          />
          <InsightCard
            title="Top Blocker Type"
            value={topBlockerType?.blocker_type ?? "-"}
            detail={
              topBlockerType
                ? `${topBlockerType.open_count} open, ${topBlockerType.aged_over_30} older than 30 days`
                : "No active blockers"
            }
          />

          <Card title="Backlog by Province" subtitle="Quick pressure view for top five provinces.">
            <div className="mini-bars">
              {provinceBars.length === 0 && <p className="muted">No active cases in the selected filter.</p>}
              {provinceBars.map((row) => (
                <div key={row.name} className="mini-bar-row">
                  <span>{row.name}</span>
                  <div className="mini-bar-track">
                    <div className="mini-bar-fill" style={{ width: row.width }} />
                  </div>
                  <strong>{row.value}</strong>
                </div>
              ))}
            </div>
          </Card>

          <Card title="Intervention Queue (Top At-Risk)" subtitle="Cases likely to breach SLA or already delayed.">
            <ul className="activity-list">
              {(controlTower?.at_risk_cases ?? []).slice(0, 6).map((item) => (
                <li key={item.case_ref} className="activity-item">
                  <p>
                    {item.case_ref}: {item.current_stage_code} at {item.days_in_stage}d (expected {item.expected_days}d)
                  </p>
                  <div className="doc-statuses">
                    <Badge label={item.rag_state.toUpperCase()} tone={item.rag_state === "red" ? "danger" : item.rag_state === "amber" ? "warning" : "success"} />
                    <Badge label={`Risk ${item.risk_score}`} tone={item.risk_score >= 70 ? "danger" : item.risk_score >= 40 ? "warning" : "neutral"} />
                    <Badge label={`${item.open_blockers} blockers`} tone={item.open_blockers > 0 ? "warning" : "neutral"} />
                    <button type="button" onClick={() => navigate(`/cases/${encodeURIComponent(item.case_ref)}`)}>
                      Open case
                    </button>
                  </div>
                </li>
              ))}
              {!controlTower?.at_risk_cases.length && <li className="muted">No high-priority interventions detected.</li>}
            </ul>
          </Card>
        </div>
      </section>

      <Card title="Recent Activity" subtitle="Most recent 15 cases in the current filter.">
        <ul className="activity-list">
          {recentActivity.length === 0 && <li className="muted">No recent activity available.</li>}
          {recentActivity.map((item) => (
            <li key={item.id} className="activity-item">
              <p>{item.text}</p>
              <Badge label={item.date} tone="neutral" />
            </li>
          ))}
        </ul>
      </Card>

      <Card
        title="Executor / Reviewer Focus"
        subtitle={`Sample-based assignments, document verification queue, and next actions (up to ${sampleSize} active cases).`}
      >
        {reviewerError && <p className="error-text">{reviewerError}</p>}
        <div className="executor-toolbar">
          <div>
            <label className="field-label">Assigned Executor</label>
            <select value={selectedExecutor} onChange={(event) => setSelectedExecutor(event.target.value)}>
              {availableExecutors.length === 0 && <option value="">No sampled executor data</option>}
              {availableExecutors.map((executor) => (
                <option key={executor} value={executor}>
                  {executor}
                </option>
              ))}
            </select>
          </div>
          <div className="executor-stats">
            <Badge label={`${executorCases.length.toLocaleString()} assigned cases`} tone="info" />
            <Badge label={`${executorDocsAwaitingVerification.toLocaleString()} docs awaiting verification`} tone="warning" />
            <Badge label={`${executorNextActions.length.toLocaleString()} next actions`} tone="neutral" />
          </div>
        </div>

        {reviewerLoading ? (
          <div className="skeleton-stack">
            <div className="skeleton skeleton-row" />
            <div className="skeleton skeleton-row" />
            <div className="skeleton skeleton-row" />
          </div>
        ) : (
          <ul className="activity-list">
            {executorNextActions.length === 0 && <li className="muted">No action items for current selection.</li>}
            {executorNextActions.map((item) => (
              <li key={item.caseRef} className="activity-item">
                <p>
                  {item.caseRef}: {item.missingDocs} missing docs, {item.pendingDocs} pending verification
                </p>
                <div className="doc-statuses">
                  <Badge
                    label={item.risk.toUpperCase()}
                    tone={item.risk === "high" ? "danger" : item.risk === "medium" ? "warning" : "success"}
                  />
                  <button type="button" onClick={() => navigate(`/cases/${encodeURIComponent(item.caseRef)}`)}>
                    Open case
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}
