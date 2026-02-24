-- Minimal baseline migration for EstateOps MVP (documented schema baseline).
-- Runtime schema creation is handled by SQLModel metadata in app startup.
-- Keep this file for migration lineage from MVP onward.

CREATE TABLE IF NOT EXISTS schema_migrations (
  version VARCHAR(64) PRIMARY KEY,
  applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO schema_migrations (version)
VALUES ('001_init_baseline')
ON CONFLICT (version) DO NOTHING;
