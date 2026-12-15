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

## Row test entries

- `CONN-SQL-MCP-CONNECTOR-CONTENT-R007`: `tests/test_scion_0_17.py::test_the_scion_sdk_0_17_line_is_served` — parses pyproject.toml, asserts every scion-sdk requirement holds >=0.17.1,<0.18, reads uv.lock for a resolved 0.17.x scion-sdk, and imports the SDK RefusalError the served refusals ride on.
- `CONN-SQL-MCP-CONNECTOR-CONTENT-R008`: `tests/test_surface_aggregator.py::test_the_served_surface_is_byte_identical` (planned): the served surface reads byte-identical through the declaration module alone and through the aggregator's reachable modules.
- `CONN-SQL-MCP-CONNECTOR-CONTENT-R009`: `tests/test_link_emission.py::test_the_table_source_declares_both_anchor_edges`, `tests/test_link_emission.py::test_the_catalog_names_each_table_by_its_logical_key`, `tests/test_link_emission.py::test_a_table_carries_the_normalized_key_of_each_contract`, `tests/test_link_emission.py::test_an_unusable_key_refuses_the_edges_not_the_ingest`, `tests/test_link_emission.py::test_the_declared_source_emits_both_edges_and_refuses_one_record` (the emitted record carries the edge with the contract and role, the key normalizes through the contract, and a record with an unusable key yields a counted per-edge refusal that does not fail the run), `tests/test_served_declaration.py::test_the_served_declaration_carries_the_declared_edges`
- `CONN-SQL-MCP-CONNECTOR-CONTENT-R010`: `tests/test_link_emission.py::test_the_table_source_declares_both_anchor_edges`, `tests/test_link_emission.py::test_the_catalog_names_each_table_by_its_logical_key`, `tests/test_link_emission.py::test_a_table_carries_the_normalized_key_of_each_contract`, `tests/test_link_emission.py::test_an_unusable_key_refuses_the_edges_not_the_ingest`, `tests/test_link_emission.py::test_the_declared_source_emits_both_edges_and_refuses_one_record` (the emitted record carries the edge with the contract and role, the key normalizes through the contract, and a record with an unusable key yields a counted per-edge refusal that does not fail the run)

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-SQL-MCP-CONNECTOR-CONTENT-R007` | n/a: the row reads a manifest and a lock, it takes no input | n/a: the dependency set is fixed by pyproject.toml | n/a: resolution is single-threaded at build time | n/a: the manifest and the lock resolve whole or not at all | n/a: reading them is a pure read | n/a: no I/O beyond the local files | n/a: the row holds no credential | `CONN-SQL-MCP-CONNECTOR-CONTENT-R007` (the bound test fails when a pin leaves the 0.17 line or the lock resolves another line) |
| `CONN-SQL-MCP-CONNECTOR-CONTENT-R008` | `CONN-SQL-MCP-CONNECTOR-CONTENT-R008` (a malformed aggregator re-export refuses at the reader, naming the module and the line). | `CONN-SQL-MCP-CONNECTOR-CONTENT-R008` (the reader follows the aggregator's in-package imports; without the reachable modules it reads nothing rather than a partial surface). | n/a: the audit reads the package offline and holds no shared state. | n/a: the audit reads every reachable module in one run and reports all gaps at once. | n/a: the read is deterministic over the package content. | n/a: the read sets no limit and walks the package only. | n/a: the audit reads the package and holds no credentials. | n/a: the re-export is a module shape inside the package; a rollback restores the single-module declaration file. |
| `CONN-SQL-MCP-CONNECTOR-CONTENT-R009` | `CONN-SQL-MCP-CONNECTOR-CONTENT-R009` (a value that is no usable key refuses that one edge with LINK_KEY_INVALID; the run completes) | n/a: the key function ships in the pinned scion-sdk | n/a: the key is a pure function of the record's field | `CONN-SQL-MCP-CONNECTOR-CONTENT-R009` (a refused key leaves the record and its other edges in the batch) | `CONN-SQL-MCP-CONNECTOR-CONTENT-R009` (the key node id is a function of the contract and the normalized key, so a replay mints the same node) | n/a: the key is computed in process, no I/O | n/a: the edge reads a field of the record the read already returned | `CONN-SQL-MCP-CONNECTOR-CONTENT-R009` (the floor moves to scion-sdk 0.17, which carries the contract) |
| `CONN-SQL-MCP-CONNECTOR-CONTENT-R010` | `CONN-SQL-MCP-CONNECTOR-CONTENT-R010` (a value that is no usable key refuses that one edge with LINK_KEY_INVALID; the run completes) | n/a: the key function ships in the pinned scion-sdk | n/a: the key is a pure function of the record's field | `CONN-SQL-MCP-CONNECTOR-CONTENT-R010` (a refused key leaves the record and its other edges in the batch) | `CONN-SQL-MCP-CONNECTOR-CONTENT-R010` (the key node id is a function of the contract and the normalized key, so a replay mints the same node) | n/a: the key is computed in process, no I/O | n/a: the edge reads a field of the record the read already returned | `CONN-SQL-MCP-CONNECTOR-CONTENT-R010` (the floor moves to scion-sdk 0.17, which carries the contract) |
