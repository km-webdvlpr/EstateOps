import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ApiError, api, isAbortError } from "../api/client";
import type { CaseDetail, DocumentItem, StageEvent } from "../api/types";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { DocumentChecklist } from "../components/DocumentChecklist";
import { PageHeader } from "../components/PageHeader";
import { Timeline } from "../components/Timeline";
import { formatDateShort } from "../utils/date";

export default function CaseDetailPage() {
  const { caseRef } = useParams<{ caseRef: string }>();
  const [caseData, setCaseData] = useState<CaseDetail | null>(null);
  const [stages, setStages] = useState<StageEvent[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    (async () => {
      if (!caseRef) return;
      try {
        setLoading(true);
        setError(null);
        const [caseResponse, stagesResponse, docsResponse] = await Promise.all([
          api.getCase(caseRef, { signal: controller.signal }),
          api.listStages(caseRef, { signal: controller.signal }),
          api.listDocuments(caseRef, { signal: controller.signal }),
        ]);
        setCaseData(caseResponse);
        setStages(stagesResponse);
        setDocuments(docsResponse);
      } catch (err) {
        if (isAbortError(err)) return;
        setError(err instanceof ApiError ? err.message : "Failed to load case detail");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    })();
    return () => controller.abort();
  }, [caseRef]);

  return (
    <section className="page-stack">
      <div className="breadcrumb">
        <Link to="/cases">Cases</Link>
        <span>/</span>
        <span className="mono">{caseRef}</span>
      </div>

      <PageHeader
        title={`Case Detail: ${caseRef ?? ""}`}
        subtitle={
          caseData
            ? `${caseData.city}, ${caseData.province} | Opened ${formatDateShort(caseData.opened_date)}`
            : "Loading case metadata..."
        }
      />
      <div className="sr-live" aria-live="polite">
        {loading ? "Loading case details" : error ? `Case detail error: ${error}` : caseData ? "Case details loaded" : ""}
      </div>

      {error && <p className="error-text">{error}</p>}
      {loading && !caseData && (
        <div className="track-grid">
          <Card title="Loading summary" subtitle="Fetching case data.">
            <div className="skeleton-stack">
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
            </div>
          </Card>
          <Card title="Loading timeline" subtitle="Fetching stage history.">
            <div className="skeleton-stack">
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
            </div>
          </Card>
        </div>
      )}

      {caseData && (
        <Card title="Case Summary" subtitle={`${caseData.source_system} | ${caseData.estate_value_band}`}>
          <div className="case-summary-grid">
            <div>
              <p className="muted">Case Manager: {caseData.assigned_case_manager_user_key}</p>
              <p className="muted">Executor: {caseData.assigned_executor_user_key}</p>
            </div>
            <div className="case-summary-badges">
              <Badge label={caseData.priority} tone="warning" />
              <Badge label={caseData.has_will ? "Will Present" : "Will Missing"} tone={caseData.has_will ? "success" : "danger"} />
              <Badge label={caseData.dispute_flag ? "Dispute Flag" : "No Dispute"} tone={caseData.dispute_flag ? "danger" : "neutral"} />
              <Badge
                label={caseData.low_liquidity_flag ? "Low Liquidity" : "Liquidity OK"}
                tone={caseData.low_liquidity_flag ? "warning" : "neutral"}
              />
              <Badge
                label={caseData.informal_docs_flag ? "Informal Docs" : "Formal Docs"}
                tone={caseData.informal_docs_flag ? "warning" : "success"}
              />
            </div>
          </div>
        </Card>
      )}

      <div className="track-grid">
        <Card title="Timeline" subtitle="Case progression and duration by stage.">
          <Timeline stages={stages} currentStage={stages[stages.length - 1]?.stage_code} />
        </Card>
        <Card title="Document Checklist" subtitle="Documents grouped by stage.">
          <DocumentChecklist stages={stages.map((stage) => stage.stage_code)} documents={documents} />
        </Card>
      </div>

      <Card title="Action Panel" subtitle="Workflow actions will be activated once integration endpoints are enabled.">
        <div className="action-panel">
          <button type="button" disabled title="Coming soon">
            Request document
          </button>
          <button type="button" disabled title="Coming soon">
            Mark verified
          </button>
          <button type="button" disabled title="Coming soon">
            Add note
          </button>
        </div>
      </Card>
    </section>
  );
}
