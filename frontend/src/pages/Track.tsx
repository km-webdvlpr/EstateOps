import { FormEvent, useEffect, useRef, useState } from "react";

import { ApiError, api, isAbortError } from "../api/client";
import type { PublicTrackResponse } from "../api/types";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { DocumentChecklist } from "../components/DocumentChecklist";
import { PageHeader } from "../components/PageHeader";
import { Timeline } from "../components/Timeline";
import { formatDateShort } from "../utils/date";
import { stageDelayDays } from "../utils/timeline";

function stageDescription(stage: string): string {
  const value = stage.trim().toLowerCase();
  if (value.includes("intake")) return "We registered your estate file and confirmed initial details.";
  if (value.includes("document") || value.includes("validation")) return "We are checking submitted documents for completeness and accuracy.";
  if (value.includes("master")) return "This case is currently being processed with the Masters Office.";
  if (value.includes("review")) return "A case officer is reviewing the latest update and deciding next actions.";
  if (value.includes("approval")) return "Final checks are in progress before case closure.";
  if (value.includes("close") || value.includes("completed")) return "Your case has completed the core process.";
  return "Your case is progressing through the next operational step.";
}

function toTitleCase(value: string): string {
  return value
    .toLowerCase()
    .split("_")
    .map((segment) => segment.charAt(0).toUpperCase() + segment.slice(1))
    .join(" ");
}

export default function TrackPage() {
  const requirePin = (import.meta.env.VITE_PUBLIC_TRACK_REQUIRE_PIN ?? "false") === "true";
  const [caseRef, setCaseRef] = useState("");
  const [pin, setPin] = useState("");
  const [result, setResult] = useState<PublicTrackResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => controllerRef.current?.abort();
  }, []);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!caseRef.trim()) {
      setError("Please enter a case reference.");
      setResult(null);
      return;
    }
    if (requirePin && !pin.trim()) {
      setError("Please enter your access pin.");
      setResult(null);
      return;
    }

    try {
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;
      setLoading(true);
      setError(null);
      const response = await api.publicTrack(caseRef.trim(), pin.trim() || undefined, { signal: controller.signal });
      setResult(response);
    } catch (err) {
      if (isAbortError(err)) return;
      if (err instanceof ApiError) {
        if (err.status === 404) {
          setError("We could not find that case reference. Please check and try again.");
        } else if (err.status === 401) {
          setError("Case reference or access pin is incorrect. Please check and try again.");
        } else if (err.status === 429) {
          setError("Too many attempts. Please wait a minute and try again.");
        } else {
          setError("Unable to load case tracking information right now.");
        }
      } else {
        setError("Unable to load case tracking information right now.");
      }
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-stack">
      <PageHeader
        title="Track Your Estate Case"
        subtitle="Follow your case progress, timeline, and required documents in one place."
      />
      <div className="sr-live" aria-live="polite">
        {loading ? "Searching case reference" : error ? `Tracking error: ${error}` : result ? "Tracking results loaded" : ""}
      </div>

      <Card title="Find your case" subtitle="Public access for families and beneficiaries. No login required.">
        <form className="track-form" onSubmit={onSubmit}>
          <input
            value={caseRef}
            onChange={(event) => setCaseRef(event.target.value)}
            placeholder="Enter case reference (e.g. EST-12345)"
            aria-label="Case reference"
          />
          {requirePin && (
            <input
              value={pin}
              onChange={(event) => setPin(event.target.value)}
              placeholder="Access pin"
              aria-label="Access pin"
            />
          )}
          <button type="submit" disabled={loading}>
            {loading ? "Searching..." : "Track Case"}
          </button>
        </form>
        <p className="muted track-helper">Tip: include hyphens exactly as shown on your case confirmation.</p>
        {error && <p className="error-text track-error">{error}</p>}
      </Card>

      {result && (
        <div className="track-results">
          {result.stages.some((stage) => stageDelayDays(stage) > 0) && (
            <Card
              title="Important update"
              subtitle="Some steps are delayed. This can happen when legal queries, missing documents, or disputes are being resolved."
            >
              <p className="muted">
                We recommend keeping your case reference ready and contacting support for the latest action required.
              </p>
            </Card>
          )}

          <Card
            title={`Case ${result.case.case_ref}`}
            subtitle={`${result.case.province} | Opened ${formatDateShort(result.case.opened_date)}`}
            rightSlot={<Badge label={result.is_closed ? "Closed" : "Active"} tone={result.is_closed ? "neutral" : "info"} />}
            className="track-summary-card"
          >
            <div className="track-summary">
              <div>
                <p className="track-summary-label">Current stage</p>
                <p className="track-summary-stage">{toTitleCase(result.current_stage)}</p>
                <p className="muted">{stageDescription(result.current_stage)}</p>
                {result.expected_timeline_note && <p className="muted track-expected-note">{result.expected_timeline_note}</p>}
              </div>
              <div className="track-summary-chips">
                <Badge label={`${result.stages.length} timeline updates`} tone="info" />
                <Badge label={`${result.documents.length} required documents`} tone="warning" />
                {result.stages.some((stage) => stageDelayDays(stage) > 0) && (
                  <Badge
                    label={`${result.stages.filter((stage) => stageDelayDays(stage) > 0).length} delayed stage(s)`}
                    tone="danger"
                  />
                )}
              </div>
            </div>
          </Card>

          <div className="track-grid">
            <Card title="What may be blocking progress" subtitle="Open issues that may cause delays.">
              {result.blockers.length ? (
                <ul className="track-list">
                  {result.blockers.map((blocker, idx) => (
                    <li key={`${blocker.blocker_type}-${idx}`} className="track-list-item">
                      <p>
                        <strong>{toTitleCase(blocker.blocker_type)}</strong>: {blocker.reason}
                      </p>
                      <p className="muted">Owner: {blocker.owner_label}</p>
                      <p className="muted">Next action: {blocker.next_action || "Pending follow-up"}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">No active blockers are currently recorded.</p>
              )}
            </Card>

            <Card title="Action needed from family" subtitle="Items you can help with right now.">
              {result.action_needed.length ? (
                <ul className="track-list">
                  {result.action_needed.map((item, idx) => (
                    <li key={`${item.item_type}-${idx}`} className="track-list-item">
                      <p>{item.detail}</p>
                      {item.due_hint && <p className="muted">Due: {item.due_hint}</p>}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">No action needed from family right now.</p>
              )}
            </Card>
          </div>

          <div className="track-grid">
            <Card title="Case timeline" subtitle="Latest progress events in chronological order.">
              <Timeline stages={result.stages} currentStage={result.current_stage} />
            </Card>

            <Card
              title="Document checklist"
              subtitle="Grouped by stage with received, verified, and missing status."
            >
              <DocumentChecklist stages={result.stages.map((stage) => stage.stage_code)} documents={result.documents} />
            </Card>
          </div>

          <Card title="Need help?" subtitle="Share your case reference when contacting support so the team can assist faster.">
            <div className="track-support-list">
              <p className="muted">
                Email: <a href="mailto:support@estateops.local">support@estateops.local</a>
              </p>
              <p className="muted">Support hours: Mon to Fri, 08:00 to 17:00</p>
              <p className="muted">Have your case reference ready before contacting support.</p>
            </div>
          </Card>
        </div>
      )}

      {loading && (
        <div className="track-grid">
          <Card title="Loading timeline" subtitle="Fetching case updates.">
            <div className="skeleton-stack">
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
            </div>
          </Card>
          <Card title="Loading documents" subtitle="Fetching checklist details.">
            <div className="skeleton-stack">
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
              <div className="skeleton skeleton-row" />
            </div>
          </Card>
        </div>
      )}
    </section>
  );
}
