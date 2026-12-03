# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.3.11] - 2026-12-03

### Added
- The schema ingest samples each table (`SQL_PROFILE_SAMPLE_ROWS` rows) and puts the SDK column profile (type class, foreign-key flag, distinct ratio, sample count) on each column entity as `column_profile`.

## [2.3.10] - 2026-12-03

### Changed
- Require scion-sdk 0.14.1. The server starts under the SDK's served-security profile and its owner-approval check.

## [2.3.8] - 2026-10-30

### Changed
- Require `scion-sdk>=0.6.4,<0.7.0`; `uv.lock` relocked.

## [2.3.5] - 2026-10-24

### Changed
- Central connector migration: requires `agent-connector-sdk>=0.5.4`; server bootstrap, version, containers, ontology artifacts, security scaffold and pre-commit config are provided centrally.

## [2.3.4] - 2026-10-23

### Changed
- Requires `agent-connector-sdk>=0.4.1`; data sources are declared in code (`connector_sources`).

## [Unreleased]
### Surface backfill (scion-sdk 0.9.0)
- Removed the unserved action-routed `sql_query`/`sql_execute`/`sql_schema`/`sql_admin` code and its params_json models; every operation is one typed tool. Plumbing (`engine`, `dispose`, `dialect_spec`) is no longer served as a tool. `sql_admin_dialects` is now `sql_list_dialects` and `sql_ingest_schema` takes typed arguments.
- Declared a data resource, tool-use contracts, links, data locations and business roles; replaced the single prompt with an operator prompt and three business-role prompts; raised `scion-sdk` to `>=0.9.0`.


## [0.1.0] - 2026-06-11
### Added
- `SqlApi` — SQLAlchemy 2.x Core facade with named multi-connection support,
  read-only statement gate, per-call row cap + timeout, and bounded result
  envelopes (columns + rows + truncation flag).
- Dialect registry for SQLite (core), PostgreSQL, MySQL/MariaDB, MSSQL, and
  Oracle with per-dialect pip extras and self-explanatory missing-driver errors.
- Four action-routed MCP tools: `sql_query` (execute/explain), `sql_execute`
  (execute/script, gated by `SQL_ALLOW_WRITES`), `sql_schema`
  (schemas/tables/views/columns/indexes/foreign_keys/ddl/sample), and
  `sql_admin` (ping/version/active_connections/connections/dialects).
- Named connections from `SQL_CONNECTIONS` JSON, `SQL_URL`, or discrete
  `SQL_HOST`/`SQL_USERNAME`/... env fields; zero-infra in-memory SQLite
  fallback; passwords only rendered redacted.
- `sql-agent` A2A agent server entry point.
- Full pytest suite against in-memory SQLite plus mock-based dialect-path tests.
