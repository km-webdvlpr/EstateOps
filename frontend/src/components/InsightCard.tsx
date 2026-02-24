import type { ReactNode } from "react";

import { Card } from "./Card";

type InsightCardProps = {
  title: string;
  value: string;
  detail: string;
  rightSlot?: ReactNode;
  children?: ReactNode;
};

export function InsightCard({ title, value, detail, rightSlot, children }: InsightCardProps) {
  return (
    <Card title={title} rightSlot={rightSlot}>
      <p className="insight-value">{value}</p>
      <p className="muted">{detail}</p>
      {children}
    </Card>
  );
}

