"""The catalog ingest puts an SDK column profile on every column entity."""

import json

import pytest
from sqlalchemy import text

from sql_mcp.kg_ingest import catalog_to_entities
from sql_mcp.mcp.mcp_sql import _column_samples
from tests.test_sql_mcp_validation import call, mcp  # noqa: F401  (served fixture)

Q32 = 1 << 32


def _columns(entities):
    return [e for e in entities if e["node_type"] == "DatabaseColumn"]


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R003")
async def test_every_column_entity_has_a_profile(mcp, monkeypatch):  # noqa: F811
    """A served ``sql_ingest_schema`` call over a fixture database."""
    monkeypatch.setenv("SQL_ALLOW_KG_INGEST", "True")
    submitted: list = []

    async def record(entities, relationships=None, **_kwargs):
        submitted.extend(entities)
        return {"nodes": len(entities), "edges": 0}

    monkeypatch.setattr("sql_mcp.kg_ingest.ingest_entities", record)
    await call(mcp, "sql_ingest_schema", connection="primary")
    columns = _columns(submitted)
    assert len(columns) == 6
    for column in columns:
        assert set(column["column_profile"]) == {
            "sql_type",
            "is_foreign_key",
            "distinct_ratio_q32",
            "sample_count",
        }
    by_name = {c["externalToolId"].split(".", 2)[-1]: c for c in columns}
    assert by_name["users.id"]["column_profile"]["sql_type"] == "numeric"
    assert by_name["users.id"]["column_profile"]["distinct_ratio_q32"] == Q32
    assert by_name["users.name"]["column_profile"]["sql_type"] == "text"
    assert by_name["users.email"]["column_profile"]["sample_count"] == 2
    assert by_name["orders.user_id"]["column_profile"]["is_foreign_key"] is True
    assert by_name["orders.user_id"]["column_profile"]["distinct_ratio_q32"] == Q32


def test_sample_size_comes_from_the_environment(api, monkeypatch):
    import asyncio

    with api.engine("primary").begin() as conn:
        for i in range(20, 260):
            conn.execute(text(f"INSERT INTO users (id, name) VALUES ({i}, 'u')"))
    monkeypatch.setenv("SQL_PROFILE_SAMPLE_ROWS", "100")
    catalog = api.schema_catalog(connection="primary")
    samples = asyncio.run(_column_samples(api, catalog, None, "primary"))
    assert len(samples["users"]["id"]) == 100
    entities, _ = catalog_to_entities(catalog, samples=samples)
    name = next(c for c in _columns(entities) if c["name"] == "name")
    assert name["column_profile"]["sample_count"] == 100


def test_no_samples_means_no_profile(api):
    entities, _ = catalog_to_entities(api.schema_catalog(connection="primary"))
    assert all("column_profile" not in c for c in _columns(entities))


@pytest.mark.asyncio
async def test_a_profiled_column_passes_the_sdk_request_builder():
    from scion_sdk.ingest import KnowledgeIngest

    from sql_mcp.kg_ingest import ingest_entities
    from tests.test_kg_ingest import _catalog, _FakeTransport

    samples = {"users": {"id": [1, 2, 3], "org_id": [7, 7]}}
    entities, relationships = catalog_to_entities(_catalog(), samples=samples)
    transport = _FakeTransport()
    await ingest_entities(
        entities, relationships, ingest=KnowledgeIngest(transport, loop=None)
    )
    records = {r.record_id: r for r in transport.requests[0].records}
    profile = json.loads(
        records["database:column:default.public.users.org_id"].payload["column_profile"]
    )
    assert profile["is_foreign_key"] is True
    assert profile["sample_count"] == 2
    assert profile["distinct_ratio"] == 0.5
