import type { DocumentItem as ApiDocumentItem } from "../api/types";
import { Badge } from "./Badge";

type DocumentItemProps = {
  item: ApiDocumentItem;
};

function verificationTone(status: string): "success" | "warning" | "danger" | "neutral" {
  const value = status.trim().toLowerCase();
  if (value === "verified") return "success";
  if (value === "rejected") return "danger";
  if (value === "pending") return "warning";
  return "neutral";
}

function formatVerification(status: string): string {
  const value = status.trim();
  if (!value) return "Pending";
  return value;
}

export function DocumentItem({ item }: DocumentItemProps) {
  return (
    <li className="doc-list-item">
      <div>
        <p className="doc-type">{item.doc_type}</p>
        {item.rejection_reason && <p className="doc-reason">Reason: {item.rejection_reason}</p>}
      </div>
      <div className="doc-statuses">
        <Badge label={item.is_received ? "Received" : "Missing"} tone={item.is_received ? "success" : "danger"} />
        <Badge label={formatVerification(item.verification_status)} tone={verificationTone(item.verification_status)} />
      </div>
    </li>
  );
}

