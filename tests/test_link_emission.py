"""A table anchors the code-to-data and change-stream keys (CONN-SQL-MCP-CONNECTOR-CONTENT-R009, R010)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from scion_sdk.ingest import ContractSource, load_declaration
from scion_sdk.ingest.source_sync import SourceCheckpointState, SourceSyncRunner
from scion_sdk.links import get_contract, key_node_id, normalize_key
from sqlalchemy import text
from sqlalchemy.engine import make_url

from sql_mcp.api_client import Api
from sql_mcp.kg_ingest import TABLE_CONTRACTS, catalog_to_entities

CONTRACTS = {name: get_contract(name) for name in TABLE_CONTRACTS}


def _node(contract: str, raw: str) -> str:
    return key_node_id(CONTRACTS[contract], normalize_key(CONTRACTS[contract], raw))


@pytest.fixture
def file_api(tmp_path: Path):
    """An Api over a file database, so the connection has a logical name."""
    api = Api(
        connections={"primary": make_url(f"sqlite+pysqlite:///{tmp_path}/Shop.db")},
        allow_writes=False,
        max_rows=100,
        timeout=10.0,
    )
    with api.engine("primary").begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE orders (id INTEGER PRIMARY KEY)"))
    yield api
    api.dispose()


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R009")
@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R010")
def test_the_table_source_declares_both_anchor_edges() -> None:
    spec = load_declaration("sql_mcp").source("sql-schema-objects")
    assert spec.record_type == "DatabaseTable"
    assert {
        (e.contract, e.role, e.relationship, e.target_field) for e in spec.edges
    } == {
        ("code-data-link", "anchor", "hasLinkKey", "table_key"),
        ("cdc-table-link", "anchor", "hasLinkKey", "table_key"),
    }


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R009")
@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R010")
def test_the_catalog_names_each_table_by_its_logical_key(file_api: Api) -> None:
    catalog = file_api.schema_catalog(connection="primary")
    keys = {
        o["name"]: o["table_key"] for o in catalog["objects"] if o["type"] == "table"
    }
    assert keys == {"users": "Shop.main.users", "orders": "Shop.main.orders"}


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R009")
@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R010")
def test_a_table_carries_the_normalized_key_of_each_contract(file_api: Api) -> None:
    refused: list[str] = []
    entities, relationships = catalog_to_entities(
        file_api.schema_catalog(connection="primary"), refused=refused
    )
    assert refused == []
    links = {
        (r["source"], r["target"])
        for r in relationships
        if r["relationship"] == "hasLinkKey"
    }
    for table in ("users", "orders"):
        for contract in TABLE_CONTRACTS:
            assert (
                f"database:table:primary.default.{table}",
                _node(contract, f"shop.main.{table}"),
            ) in links
    keys = {e["id"]: e for e in entities if e["node_type"] == "LinkKey"}
    assert len(keys) == 4
    assert {k["contract"] for k in keys.values()} == set(TABLE_CONTRACTS)
    assert (
        keys[_node("cdc-table-link", "shop.main.users")]["key"]
        == "table:shop.main.users"
    )


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R009")
@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R010")
def test_an_unusable_key_refuses_the_edges_not_the_ingest(api: Api) -> None:
    refused: list[str] = []
    entities, relationships = catalog_to_entities(
        api.schema_catalog(connection="primary"), refused=refused
    )
    # An in-memory database has no logical name: each table refuses both edges.
    assert sorted(refused) == sorted(
        f"database:table:primary.default.{t}:{c}"
        for t in ("users", "orders")
        for c in TABLE_CONTRACTS
    )
    assert {e["id"] for e in entities if e["node_type"] == "DatabaseTable"} == {
        "database:table:primary.default.users",
        "database:table:primary.default.orders",
    }
    assert not [r for r in relationships if r["relationship"] == "hasLinkKey"]


class _Session:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.records, self.calls = records, 0

    async def tool_is_read_only(self, name: str) -> bool:
        return True

    async def call_tool(self, name: str, arguments: Mapping[str, Any]) -> Any:
        self.calls += 1
        return {"objects": self.records if self.calls == 1 else []}


class _Ingest:
    def __init__(self) -> None:
        self.batches: list[Any] = []

    async def submit(self, binding: Any, changes: Any) -> Any:
        self.batches.append(changes)
        return SimpleNamespace(batch_digest=f"digest-{len(self.batches)}")


class _Checkpoints:
    def __init__(self) -> None:
        self.stored: dict[tuple[str, str], tuple[Any, int]] = {}

    async def load(self, connector: str, source_id: str) -> Any:
        return self.stored.get(
            (connector, source_id),
            (SourceCheckpointState(connector=connector, source_id=source_id), 0),
        )

    async def store(self, state: Any, version: int) -> int:
        self.stored[(state.connector, state.source_id)] = (state, version + 1)
        return version + 1


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R009")
@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R010")
async def test_the_declared_source_emits_both_edges_and_refuses_one_record() -> None:
    ingest = _Ingest()
    runner = SourceSyncRunner(
        connector="sql-mcp",
        server="sql-mcp",
        session=_Session(
            [
                {"name": "users", "type": "table", "table_key": "Shop.Main.Users"},
                {"name": "bad", "type": "table", "table_key": "..bad"},
            ]
        ),
        ingest=ingest,
        checkpoints=_Checkpoints(),
        contract=ContractSource(digest="a" * 64),
    )
    spec = load_declaration("sql_mcp").source("sql-schema-objects")
    report = await runner.sync(spec, mode="full")
    assert report.state == "completed", report.reason
    assert report.link_refusals == 2
    linked = {
        (r.source.id, r.target)
        for r in ingest.batches[0].relationships
        if r.relationship == "hasLinkKey"
    }
    assert linked == {("users", _node(c, "shop.main.users")) for c in TABLE_CONTRACTS}
