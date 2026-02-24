type KpiTooltipProps = {
  title: string;
  meaning: string;
  why: string;
  calculation: string;
};

export function KpiTooltip({ title, meaning, why, calculation }: KpiTooltipProps) {
  return (
    <span className="tooltip-wrap" tabIndex={0} aria-label={`${title} definition`}>
      <span className="tooltip-icon">i</span>
      <span className="tooltip-content" role="tooltip">
        <strong>{title}</strong>
        <span>
          <strong>Meaning:</strong> {meaning}
        </span>
        <span>
          <strong>Why it matters:</strong> {why}
        </span>
        <span>
          <strong>How calculated:</strong> {calculation}
        </span>
      </span>
    </span>
  );
}
