# CONN-SQL-MCP-CONNECTOR-CONTENT — The connector serves its packaged content

Owner: sql-mcp. Cross-repo IDs: `SCION-CONNECTOR-CONTROL-R071`, `SCION-CONNECTOR-CONTROL-R073`.

## Purpose and user stories

The `sql-mcp` server serves its packaged skills, prompts and ontology to any client, with no wiring of its own.

## Delivery mapping

Component: sql-mcp connector
Part: conn.data.sql-mcp — sql-mcp

Code: ../../sql_mcp/__init__.py

## Why a new spec

Searched `specs/` of `sql-mcp` with `git grep` for the terms of this spec. No other spec of this repository owns the capability, so this spec owns it.

## User Scenarios & Testing

### User Story 1 - Default content (Priority: P1)

The fleet operator and the engine rely on this behaviour of `sql-mcp`: `pyproject.toml` declares `sql-mcp` as the single `scion_sdk.connector` entry point. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `sql-mcp` connector built from the default branch, **When** `tests/test_default_content_surfaces.py::test_default_content_surfaces` runs, **Then** `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt.

### User Story 2 - Register the approved SQL receiver in the served tool surface (Priority: P1)

The fleet operator and the engine rely on this behaviour of `sql-mcp`: Subsystem: connector. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `sql-mcp` connector built from the default branch, **When** `tests/test_approved_sql_served.py::test_sql_mcp_serves_approved_query` runs, **Then** test: `tests/test_approved_sql_served.py::test_sql_mcp_serves_approved_query` (L3) calls the registered tool against a local database. It asserts rows, bounds and a refusal for a write statement.

### User Story 3 - Column profile in the SQL catalog ingest (Priority: P1)

The fleet operator and the engine rely on this behaviour of `sql-mcp`: Subsystem: sql-mcp ingest. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `sql-mcp` connector built from the default branch, **When** `sql_mcp/kg_ingest.py::catalog_to_entities` runs, **Then** test: `tests/test_catalog_profile.py::test_every_column_entity_has_a_profile` (L3). A served test lists the column entities of a fixture database.

### User Story 4 - The pack extends only the core ontology (Priority: P1)

The fleet operator and the engine rely on this behaviour of ``: its pack adds terms under the core ontology and declares no second copy of a core term. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `` connector built from the default branch, **When** `tests/test_ontology_extends_core.py::test_pack_declares_no_core_term` runs, **Then** the served Turtle declares none of the listed core terms.

### User Story 5 - The shipped example verifies the server certificate (Priority: P1)

The fleet operator and the engine rely on this behaviour of `sql-mcp`: the shipped connection example selects a verified TLS mode, so copying the example never ships an unverified connection. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `sql-mcp` connector built from the default branch, **When** `tests/test_example_config.py::test_shipped_examples_use_verified_tls_mode` runs, **Then** both shipped example configs parse and their `SQL_OPTIONS` set `sslmode` to `verify-full` with a CA bundle path.

### User Story 6 - The engine secret never reaches the command line (Priority: P1)

The fleet operator and the engine rely on this behaviour of `sql-mcp`: the pg-wire password helper reads the engine secret from the environment only, and its module docstring states the derivation blast radius. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `sql-mcp` connector built from the default branch, **When** `tests/test_kg_pgwire.py::test_cli_refuses_secret_argument` runs, **Then** the CLI refuses `--secret` with a usage error and no error or output text carries the secret value.
2. **Given** `GRAPH_SERVICE_AUTH_SECRET` set in the environment, **When** the helper derives a password, **Then** the derivation matches the unchanged HMAC formula and no secret value appears in the output.

### Edge Cases

- The vendor service is unreachable or rejects the credential: the connector returns the SDK typed error and never a partial result.
- An argument outside the documented inputs is refused with the SDK typed refusal and causes no effect on the vendor service.
- An operator passes the engine secret on the command line: the helper refuses the argument with a usage error and never echoes the value.

## Requirements

- **FR-001**: Default content. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R001`.
- **FR-002**: Register the approved SQL receiver in the served tool surface. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R002`.
- **FR-003**: Column profile in the SQL catalog ingest. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R003`.
- **FR-004**: The pack extends only the core ontology. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R004`.
- **FR-005**: The shipped connection example uses a verified TLS mode. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R005`.
- **FR-006**: Engine-secret material is never accepted on a command line. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R006`.

## Success Criteria

- **SC-001**: `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R001`.
- **SC-002**: Test: `tests/test_approved_sql_served.py::test_sql_mcp_serves_approved_query` (L3) calls the registered tool against a local database. It asserts rows, bounds and a refusal for a write statement. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R002`.
- **SC-003**: Test: `tests/test_catalog_profile.py::test_every_column_entity_has_a_profile` (L3). A served test lists the column entities of a fixture database. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R003`.
- **SC-004**: The served Turtle declares none of the listed core terms. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R004`.
- **SC-005**: Both shipped example configs parse; `SQL_OPTIONS` sets `sslmode` to `verify-full` and names a CA bundle path with `sslrootcert`. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R005`.
- **SC-006**: Invoking the CLI with `--secret` errors; the environment path derives the unchanged password; no output or error text carries the secret value. Rows: `CONN-SQL-MCP-CONNECTOR-CONTENT-R006`.

## Assumptions

- The `sql-mcp` package keeps the entry point and module layout named in the rows.
- The shared SDK supplies the transport, authentication, retry and certification helpers the rows reuse.

## Cross-connector use cases

The database table classes join with the classes other fleet connectors serve through the shared key of the `code-data-link` contract.

### CQ-1 Which code reads a given table, collection or dataset?

- Join keys: sql-mcp serves DatabaseTable, vector-mcp serves VectorCollection, data-science-mcp serves Dataset; the repository index serves CodeSymbol
- OWL: CodeSymbol readsData LinkKey; DatabaseTable, VectorCollection and Dataset hasLinkKey LinkKey; core:readsData is derived over the shared key node
- SHACL: every data anchor carries exactly one hasLinkKey whose key matches its kind (table, topic or collection)
- UQL: SELECT ?s ?d WHERE { ?s core:readsData ?d }

### CQ-2 Which data stores hold the same logical table?

- Join keys: sql-mcp serves DatabaseTable, data-science-mcp serves Dataset, vector-mcp serves VectorCollection
- OWL: DatabaseTable hasLinkKey LinkKey; Dataset hasLinkKey LinkKey
- SHACL: two anchors of one logical name reach the same linkkey node id
- UQL: SELECT ?a ?b WHERE { ?a core:hasLinkKey ?k . ?b core:hasLinkKey ?k . FILTER(?a != ?b) }

### CQ-3 Which tables are tracked by a change-data-capture stream and read by code?

- Join keys: sql-mcp serves DatabaseTable, kafka-mcp serves CdcConnector, the repository index serves CodeSymbol
- OWL: CdcConnector tracksTable LinkKey; CodeSymbol readsData LinkKey; DatabaseTable hasLinkKey LinkKey
- SHACL: a table key matches table:<database>.<schema>.<table>
- UQL: SELECT ?t WHERE { ?c core:tracksTable ?t . ?s core:readsData ?t }

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R001` | plan.md Production caller chain | T-001 | tests/test_default_content_surfaces.py::test_default_content_surfaces |
| FR-002 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R002` | plan.md Production caller chain | T-002 | tests/test_approved_sql_served.py::test_sql_mcp_serves_approved_query |
| FR-003 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R003` | plan.md Production caller chain | T-003 | sql_mcp/kg_ingest.py::catalog_to_entities |
| FR-004 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R004` | plan.md Production caller chain | T-004 | tests/test_ontology_extends_core.py::test_pack_declares_no_core_term |
| FR-005 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R005` | plan.md Production caller chain | T-005 | tests/test_example_config.py::test_shipped_examples_use_verified_tls_mode |
| FR-006 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R006` | plan.md Production caller chain | T-006 | tests/test_kg_pgwire.py::test_cli_refuses_secret_argument |

Cross-repo ID: PIPE-PAGES-R071 (pipelines' video hosting rule — the release-asset publication of CONN-SQL-MCP-CONNECTOR-CONTENT-R012; it resolves against pipelines' main when its hosting PR merges).
