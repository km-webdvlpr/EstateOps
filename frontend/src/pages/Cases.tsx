import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { ApiError, api, isAbortError } from "../api/client";
import type { CaseListItem } from "../api/types";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { CaseListItemCard } from "../components/CaseListItem";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/PageHeader";
import { StatusPill } from "../components/StatusPill";

const PAGE_SIZE = 20;

function parseOffset(value: string | null): number {
  const parsed = Number(value ?? "0");
  if (Number.isNaN(parsed) || parsed < 0) return 0;
  return Math.floor(parsed);
}

export default function Cases() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [rows, setRows] = useState<CaseListItem[]>([]);
  const [query, setQuery] = useState(searchParams.get("q") ?? "");
  const [offset, setOffset] = useState(parseOffset(searchParams.get("offset")));
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [viewMode, setViewMode] = useState<"cards" | "table">(
    searchParams.get("view") === "table" ? "table" : "cards"
  );
  const activeController = useRef<AbortController | null>(null);

  const persistParams = useCallback(
    (next: { q: string; offset: number; view: "cards" | "table" }) => {
      const params = new URLSearchParams();
      if (next.q.trim()) params.set("q", next.q.trim());
      if (next.offset > 0) params.set("offset", String(next.offset));
      if (next.view === "table") params.set("view", "table");
      setSearchParams(params, { replace: true });
    },
    [setSearchParams]
  );

  const load = useCallback(
    async (nextOffset: number, nextQuery = query) => {
      activeController.current?.abort();
      const controller = new AbortController();
      activeController.current = controller;
      setLoading(true);
      try {
        setError(null);
        const response = await api.listCases(
          { q: nextQuery.trim(), limit: PAGE_SIZE, offset: nextOffset },
          { signal: controller.signal }
        );
        setRows(response.items);
        setTotal(response.total);
        setOffset(response.offset);
        persistParams({ q: nextQuery, offset: response.offset, view: viewMode });
      } catch (err) {
        if (isAbortError(err)) return;
        setError(err instanceof ApiError ? err.message : "Failed to load cases");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    },
    [persistParams, query, viewMode]
  );

  useEffect(() => {
    load(offset, query);
    return () => {
      activeController.current?.abort();
    };
  }, []);

  useEffect(() => {
    persistParams({ q: query, offset, view: viewMode });
  }, [offset, persistParams, query, viewMode]);

  function riskLevel(score: number | null): { label: string; tone: "success" | "warning" | "danger" | "neutral" } {
    if (score === null || score === undefined) return { label: "Unknown", tone: "neutral" };
    if (score >= 70) return { label: "High", tone: "danger" };
    if (score >= 40) return { label: "Medium", tone: "warning" };
    return { label: "Low", tone: "success" };
  }

  return (
    <section className="page-stack">
      <PageHeader
        title="Cases"
        subtitle="Compact queue first, full table only when needed."
        rightSlot={
          <div className="toolbar-actions">
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search case ref, city, province"
            />
            <button type="button" onClick={() => load(0, query)} disabled={loading}>
              Search
            </button>
            <button type="button" onClick={() => setViewMode((prev) => (prev === "cards" ? "table" : "cards"))}>
              {viewMode === "cards" ? "View all" : "Cards"}
            </button>
          </div>
        }
      />

      <div className="sr-live" aria-live="polite">
        {loading ? "Loading cases" : error ? `Cases error: ${error}` : `Loaded ${rows.length} cases`}
      </div>

      {error && <p className="error-text">{error}</p>}

      <Card
        title={viewMode === "cards" ? "Case Worklist" : "Case Portfolio"}
        subtitle={`Showing ${rows.length.toLocaleString()} of ${total.toLocaleString()} records`}
      >
        {loading && rows.length === 0 ? (
          <div className="skeleton-stack">
            <div className="skeleton skeleton-row" />
            <div className="skeleton skeleton-row" />
            <div className="skeleton skeleton-row" />
          </div>
        ) : viewMode === "cards" ? (
          <div className="case-list-stack">
            {rows.slice(0, 10).map((row) => {
              const risk = riskLevel(row.risk_score);
              return (
                <CaseListItemCard
                  key={row.case_ref}
                  item={row}
                  riskLabel={risk.label}
                  riskTone={risk.tone}
                  rightMeta={<Badge label={row.source_system} tone="neutral" />}
                  onClick={() => navigate(`/cases/${encodeURIComponent(row.case_ref)}`)}
                />
              );
            })}
            <div className="cards-footer">
              <p className="muted">Showing first 10 cards for focus.</p>
              <button type="button" onClick={() => setViewMode("table")}>
                View all with pagination
              </button>
            </div>
          </div>
        ) : (
          <DataTable
            columns={[
              {
                key: "case_ref",
                header: "Case Ref",
                render: (row: CaseListItem) => <span className="mono">{row.case_ref}</span>,
              },
              {
                key: "province",
                header: "Province",
                render: (row: CaseListItem) => row.province,
              },
              {
                key: "city",
                header: "City",
                render: (row: CaseListItem) => row.city,
              },
              {
                key: "source_system",
                header: "Source System",
                render: (row: CaseListItem) => row.source_system,
              },
              {
                key: "estate_value_band",
                header: "Estate Value Band",
                render: (row: CaseListItem) => row.estate_value_band,
              },
              {
                key: "stage",
                header: "Current Stage",
                render: (row: CaseListItem) => row.current_stage_code,
              },
              {
                key: "risk",
                header: "Risk Level",
                render: (row: CaseListItem) => {
                  const risk = riskLevel(row.risk_score);
                  return <StatusPill label={risk.label} tone={risk.tone} />;
                },
              },
            ]}
            rows={rows}
            rowKey={(row) => row.case_ref}
            onRowClick={(row) => navigate(`/cases/${encodeURIComponent(row.case_ref)}`)}
          />
        )}

        <div className="pager">
          <span>
            Offset {offset.toLocaleString()} | Page Size {PAGE_SIZE}
          </span>
          <div>
            <button type="button" onClick={() => load(Math.max(0, offset - PAGE_SIZE), query)} disabled={offset === 0 || loading}>
              Prev
            </button>
            <button type="button" onClick={() => load(offset + PAGE_SIZE, query)} disabled={offset + PAGE_SIZE >= total || loading}>
              Next
            </button>
          </div>
        </div>
      </Card>
    </section>
  );
}

