import { Card } from "../components/Card";
import { PageHeader } from "../components/PageHeader";

export default function AdminPage() {
  return (
    <section className="page-stack">
      <PageHeader
        title="Admin Console"
        subtitle="Administrative controls for internal operations access."
      />
      <Card title="Access Policy" subtitle="This page is restricted to ADMIN role only.">
        <p className="muted">
          Use this page as the protected admin surface for pilot permission checks.
        </p>
      </Card>
    </section>
  );
}
