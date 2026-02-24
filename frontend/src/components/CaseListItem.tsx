import type { ReactNode } from "react";

import type { CaseListItem } from "../api/types";
import { Badge } from "./Badge";

type CaseListItemProps = {
  item: CaseListItem;
  riskLabel: string;
  riskTone: "success" | "warning" | "danger" | "neutral";
  rightMeta?: ReactNode;
  onClick?: () => void;
};

export function CaseListItemCard({ item, riskLabel, riskTone, rightMeta, onClick }: CaseListItemProps) {
  return (
    <article className={`case-list-item ${onClick ? "case-list-item-clickable" : ""}`} onClick={onClick}>
      <div className="case-list-main">
        <p className="case-list-ref">{item.case_ref}</p>
        <p className="muted">
          {item.city}, {item.province} | {item.current_stage_code}
        </p>
      </div>
      <div className="case-list-meta">
        <Badge label={riskLabel} tone={riskTone} />
        {rightMeta}
      </div>
    </article>
  );
}

