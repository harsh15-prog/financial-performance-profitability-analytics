-- Run as the database owner after the schema migrations.
-- Create the two login roles first. Set their passwords outside this file.
BEGIN;

GRANT CONNECT ON DATABASE postgres TO finance_etl, finance_dashboard;
GRANT USAGE ON SCHEMA finance, pipeline TO finance_etl;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA finance TO finance_etl;
GRANT SELECT, INSERT, UPDATE ON pipeline.runs, pipeline.source_binding TO finance_etl;
GRANT SELECT, INSERT, DELETE ON pipeline.missing_candidates TO finance_etl;
GRANT INSERT ON pipeline.rejections TO finance_etl;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA pipeline TO finance_etl;

GRANT USAGE ON SCHEMA finance, analytics, pipeline TO finance_dashboard;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO finance_dashboard;
GRANT SELECT ON finance.branches, finance.departments, finance.customers,
                finance.monthly_budgets, finance.financial_targets, finance.settlements TO finance_dashboard;
GRANT SELECT ON pipeline.latest_success, pipeline.runs TO finance_dashboard;

COMMIT;
