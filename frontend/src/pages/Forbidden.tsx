import { Link } from "react-router-dom";

export default function Forbidden() {
  return (
    <section className="page-stack">
      <h1>403 Forbidden</h1>
      <p className="muted">Your role is not allowed to access this page.</p>
      <Link to="/">Return to dashboard</Link>
    </section>
  );
}
