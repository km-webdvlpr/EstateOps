import { useMemo } from "react";

import type { DocumentItem, StageEvent } from "../api/types";
import { Card } from "./Card";
import { StatusPill } from "./StatusPill";

type CaseJourneyProps = {
  stages: StageEvent[];
  documents: DocumentItem[];
};

export function CaseJourney({ stages, documents }: CaseJourneyProps) {
  const docsByStage = useMemo(() => {
    const map = new Map<string, DocumentItem[]>();
    for (const doc of documents) {
      const existing = map.get(doc.stage_code) ?? [];
      existing.push(doc);
      map.set(doc.stage_code, existing);
    }
    return map;
  }, [documents]);

  return (
    <div className="two-column-grid">
      <Card title="Stage Timeline" subtitle="Workflow progression by completed stages.">
        <ul className="timeline-vertical">
          {stages.map((stage) => (
            <li key={`${stage.stage_code}-${stage.stage_start_date}`} className="timeline-item">
              <div className="timeline-dot" />
              <div className="timeline-content">
                <p className="timeline-title">
                  <strong>{stage.stage_code}</strong> {stage.stage_name}
                </p>
                <p className="muted">
                  {stage.stage_start_date} to {stage.stage_end_date}
                </p>
                <p className="muted">{stage.duration_days} days</p>
              </div>
            </li>
          ))}
        </ul>
      </Card>

      <Card title="Document Checklist" subtitle="Grouped by stage with receipt and verification status.">
        {stages.map((stage) => (
          <details key={`${stage.stage_code}-docs`} className="doc-group" open>
            <summary className="doc-group-summary">
              <span>{stage.stage_code}</span>
              <span className="muted">{(docsByStage.get(stage.stage_code) ?? []).length} documents</span>
            </summary>
            <ul className="doc-list">
              {(docsByStage.get(stage.stage_code) ?? []).map((doc) => (
                <li key={`${doc.stage_code}-${doc.doc_type}`} className="doc-list-item">
                  <span>{doc.doc_type}</span>
                  <div className="doc-statuses">
                    <StatusPill label={doc.is_received ? "Received" : "Missing"} tone={doc.is_received ? "success" : "danger"} />
                    <StatusPill
                      label={doc.verification_status === "Verified" ? "Verified" : "Not Verified"}
                      tone={doc.verification_status === "Verified" ? "info" : "warning"}
                    />
                  </div>
                </li>
              ))}
            </ul>
          </details>
        ))}
      </Card>
    </div>
  );
}
