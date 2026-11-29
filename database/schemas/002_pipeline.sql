BEGIN;

CREATE SCHEMA pipeline;

CREATE TABLE pipeline.runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'RUNNING' CHECK (status IN ('RUNNING', 'SUCCEEDED', 'FAILED', 'INTERRUPTED')),
    detail jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK ((status = 'RUNNING') = (finished_at IS NULL))
);

CREATE TABLE pipeline.source_binding (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    source_id text NOT NULL
);

CREATE TABLE pipeline.rejections (
    rejection_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES pipeline.runs,
    worksheet text NOT NULL,
    sheet_row integer,
    source_key jsonb,
    code text NOT NULL,
    description text NOT NULL,
    source_values jsonb
);

CREATE INDEX rejections_by_run ON pipeline.rejections (run_id);

CREATE TABLE pipeline.missing_candidates (
    worksheet text NOT NULL,
    source_key jsonb NOT NULL,
    PRIMARY KEY (worksheet, source_key)
);

CREATE VIEW pipeline.latest_success AS
SELECT run_id, finished_at, detail
FROM pipeline.runs
WHERE status = 'SUCCEEDED'
ORDER BY run_id DESC
LIMIT 1;

ALTER TABLE finance.revenue_transactions
    ALTER CONSTRAINT revenue_transactions_invoice_id_branch_id_fkey DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE finance.operating_expenses
    ALTER CONSTRAINT operating_expenses_bill_id_branch_id_fkey DEFERRABLE INITIALLY IMMEDIATE;

COMMIT;
