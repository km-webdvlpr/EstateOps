import { Badge } from "./Badge";

type ChipProps = {
  label: string;
  tone?: "neutral" | "info" | "success" | "warning" | "danger";
};

export function Chip({ label, tone = "neutral" }: ChipProps) {
  return <Badge label={label} tone={tone} />;
}

