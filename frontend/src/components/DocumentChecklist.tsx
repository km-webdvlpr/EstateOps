import { useMemo } from "react";

import type { DocumentItem } from "../api/types";
import { Badge } from "./Badge";
import { DocumentItem as DocumentItemRow } from "./DocumentItem";

type DocumentChecklistProps = {
  stages: string[];
  documents: DocumentItem[];
};

export function DocumentChecklist({ stages, documents }: DocumentChecklistProps) {
  const docsByStage = useMemo(() => {
    const map = new Map<string, DocumentItem[]>();
    for (const doc of documents) {
      const current = map.get(doc.stage_code) ?? [];
      current.push(doc);
      map.set(doc.stage_code, current);
    }
    return map;
  }, [documents]);

  const orderedStages = useMemo(() => {
    const stageSet = new Set(stages);
    const extraStages = [...docsByStage.keys()].filter((stage) => !stageSet.has(stage));
    return [...stages, ...extraStages];
  }, [docsByStage, stages]);

  if (!documents.length) {
    return <p className="muted">No required documents have been listed for this case yet.</p>;
  }

  return (
    <div className="document-groups">
      {orderedStages.map((stageCode) => {
        const stageDocs = docsByStage.get(stageCode) ?? [];
        const receivedCount = stageDocs.filter((doc) => doc.is_received).length;
        const verifiedCount = stageDocs.filter((doc) => doc.verification_status === "Verified").length;
        const missingCount = stageDocs.length - receivedCount;

        return (
          <section key={stageCode} className="doc-group">
            <div className="doc-group-summary">
              <strong>{stageCode}</strong>
              <div className="doc-stage-counters">
                <Badge label={`${receivedCount} received`} tone="success" />
                <Badge label={`${verifiedCount} verified`} tone="info" />
                <Badge label={`${missingCount} missing`} tone={missingCount > 0 ? "danger" : "neutral"} />
              </div>
            </div>
            <ul className="doc-list">
              {stageDocs.map((doc) => (
                <DocumentItemRow key={`${doc.stage_code}-${doc.doc_type}`} item={doc} />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
