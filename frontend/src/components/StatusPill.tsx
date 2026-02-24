type StatusPillTone = "neutral" | "success" | "warning" | "danger" | "info";

type StatusPillProps = {
  label: string;
  tone?: StatusPillTone;
};

export function StatusPill({ label, tone = "neutral" }: StatusPillProps) {
  return <span className={`status-pill status-${tone}`}>{label}</span>;
}
