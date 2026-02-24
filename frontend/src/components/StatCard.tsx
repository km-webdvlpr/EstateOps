import type { ReactNode } from "react";

import { Card } from "./Card";

type StatCardProps = {
  label: ReactNode;
  value: string | number;
  helper?: string;
};

export function StatCard({ label, value, helper }: StatCardProps) {
  return (
    <Card className="stat-card">
      <p className="stat-label">{label}</p>
      <p className="stat-value">{value}</p>
      {helper && <p className="stat-helper">{helper}</p>}
    </Card>
  );
}
