import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ApiError, api, isAbortError } from "../api/client";
import type { PublicMastersPerformanceResponse } from "../api/types";
import { Card } from "../components/Card";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";

const MASTER_CHART_COLORS = {
  bars: "#7da9f9",
  trend: "#67c9a8",
};

export default function MastersPerformancePage() {
  const [data, setData] = useState<PublicMastersPerformanceResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      try {
        setLoading(true);
        setError(null);
        const response = await api.publicMastersPerformance({ signal: controller.signal });
        setData(response);
      } catch (err) {
        if (isAbortError(err)) return;
        setError(err instanceof ApiError ? err.message : "Unable to load public Masters performance.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    })();
    return () => controller.abort();
  }, []);

  const backlogRows = useMemo(() => {
    if (!data) return [];
    return Object.entries(data.master_backlog_distribution).map(([stage, count]) => ({ stage, count }));
  }, [data]);

  const trendRows = useMemo(
    () =>
      (data?.weekly_master_review_trend ?? []).map((row) => ({
        week: row.week_start,
        avg_master_review_days: row.avg_master_review_days ?? 0,
      })),
    [data]
  );

  return (
    <section className="page-stack">
      <PageHeader
        title="Public Masters Office Performance"
        subtitle="Aggregate-only public view of master-related processing performance."
      />
      <div className="sr-live" aria-live="polite">
        {loading ? "Loading masters performance" : error ? `Masters performance error: ${error}` : data ? "Masters performance loaded" : ""}
      </div>

      {error && <p className="error-text">{error}</p>}
      {loading && !data && (
        <Card title="Loading performance insights" subtitle="Preparing charts and summary metrics.">
          <div className="skeleton-stack">
            <div className="skeleton skeleton-row" />
            <div className="skeleton skeleton-row" />
            <div className="skeleton skeleton-row" />
          </div>
        </Card>
      )}

      <section>
        <h2 className="section-title">Summary</h2>
        <div className="kpi-grid">
          <StatCard
            label="Master-Related Stuck Count"
            value={data?.stuck_count.toLocaleString() ?? "-"}
            helper="Open cases in master-related stages exceeding expected days"
          />
          <StatCard
            label="Tracked Master Stages"
            value={(data?.avg_master_stage_durations.length ?? 0).toLocaleString()}
            helper="Distinct stages in public masters performance dataset"
          />
          <StatCard
            label="Active Master Backlog Stages"
            value={(Object.keys(data?.master_backlog_distribution ?? {}).length).toLocaleString()}
            helper="Stages currently carrying open master-related backlog"
          />
        </div>
      </section>

      <section>
        <h2 className="section-title">Master Stage Durations</h2>
        <Card title="Average Duration by Stage" subtitle="Average number of days for master-related stage activities.">
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={data?.avg_master_stage_durations ?? []}>
                <CartesianGrid stroke="#e2e8f0" strokeDasharray="4 4" />
                <XAxis dataKey="stage_code" tick={{ fill: "#64748b", fontSize: 12 }} />
                <YAxis tick={{ fill: "#64748b", fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="avg_duration_days" fill={MASTER_CHART_COLORS.bars} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </section>

      <section>
        <h2 className="section-title">Backlog Distribution</h2>
        <Card title="Open Backlog by Master Stage" subtitle="Counts only. No case references are shown publicly.">
          <DataTable
            columns={[
              { key: "stage", header: "Stage", render: (row: { stage: string; count: number }) => row.stage },
              {
                key: "count",
                header: "Cases",
                className: "align-right",
                render: (row: { stage: string; count: number }) => row.count.toLocaleString(),
              },
            ]}
            rows={backlogRows}
            rowKey={(row) => row.stage}
          />
        </Card>
      </section>

      <section>
        <h2 className="section-title">Weekly Trend</h2>
        <Card title="Master Review Duration Trend" subtitle="Weekly average of master-related stage durations.">
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={trendRows}>
                <CartesianGrid stroke="#e2e8f0" strokeDasharray="4 4" />
                <XAxis dataKey="week" tick={{ fill: "#64748b", fontSize: 12 }} />
                <YAxis tick={{ fill: "#64748b", fontSize: 12 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="avg_master_review_days"
                  stroke={MASTER_CHART_COLORS.trend}
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </section>
    </section>
  );
}
