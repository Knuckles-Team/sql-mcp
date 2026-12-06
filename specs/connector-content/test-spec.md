# CONN-SQL-MCP-CONNECTOR-CONTENT — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R001` | `tests/test_default_content_surfaces.py::test_default_content_surfaces` (planned) | `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. |
| T-002 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R002` | `tests/test_approved_sql_served.py::test_sql_mcp_serves_approved_query` (planned) | Test: `tests/test_approved_sql_served.py::test_sql_mcp_serves_approved_query` (L3) calls the registered tool against a local database. It asserts rows, bounds and a refusal for a write statement. |
| T-003 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R003` | `sql_mcp/kg_ingest.py::catalog_to_entities` | Test: `tests/test_catalog_profile.py::test_every_column_entity_has_a_profile` (L3). A served test lists the column entities of a fixture database. |
| T-004 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R004` | `tests/test_ontology_extends_core.py::test_pack_declares_no_core_term` | The served Turtle declares none of the listed core terms. |
| T-005 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R005` | `tests/test_example_config.py::test_shipped_examples_use_verified_tls_mode` (planned) | Both shipped example configs parse; `SQL_OPTIONS` sets `sslmode` to `verify-full` and names a CA bundle path with `sslrootcert`. |
| T-006 | `CONN-SQL-MCP-CONNECTOR-CONTENT-R006` | `tests/test_kg_pgwire.py::test_cli_refuses_secret_argument` (planned) | Invoking the CLI with `--secret` errors without echoing the value; the environment path derives the unchanged password; no output or error text carries the secret value. |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.
