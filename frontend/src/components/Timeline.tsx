import { Badge } from "./Badge";
import { stageActionSummary, stageDelayDays } from "../utils/timeline";

type TimelineStage = {
  stage_code: string;
  stage_name: string;
  stage_start_date: string;
  stage_end_date: string;
  duration_days: number;
  master_office_involved: boolean;
};

type TimelineProps = {
  stages: TimelineStage[];
  currentStage?: string;
};

export function Timeline({ stages, currentStage }: TimelineProps) {
  if (!stages.length) {
    return <p className="muted">No timeline updates are available yet.</p>;
  }

  return (
    <ol className="timeline-vertical">
      {stages.map((stage) => {
        const isCurrent = currentStage ? stage.stage_code === currentStage : false;
        const dateRange = `${stage.stage_start_date} to ${stage.stage_end_date}`;
        const delayDays = stageDelayDays(stage);
        return (
          <li key={`${stage.stage_code}-${stage.stage_start_date}`} className="timeline-item">
            <div className="timeline-dot" />
            <div className="timeline-content">
              <p className="timeline-title">
                <strong>{stage.stage_name}</strong> <span className="muted">({stage.stage_code})</span>
              </p>
              <p className="timeline-action">{stageActionSummary(stage.stage_code, stage.stage_name)}</p>
              <p className="muted">{dateRange}</p>
              <div className="timeline-meta-row">
                <Badge label={`${stage.duration_days} days`} tone="neutral" />
                {delayDays > 0 && <Badge label={`Delay +${delayDays} days`} tone="danger" />}
                {stage.master_office_involved && <Badge label="Masters Office" tone="info" />}
                {isCurrent && <Badge label="Current Stage" tone="warning" />}
              </div>
              {delayDays > 0 && (
                <p className="timeline-impediment">
                  This stage is taking longer than expected. Escalation or additional documents may be required.
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
