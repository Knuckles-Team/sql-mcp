"""CONN-SQL-MCP-CONNECTOR-CONTENT-R002: the served receiver runs approved queries.

The registered tool runs against a local database through the connector's own
executor; the engine's approval check is faked at its outbound boundary, as
the SDK's own proof does. Rows, the approved bounds and the write refusal are
the contract; the served connector itself must expose the receiver.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

import pytest
from fastmcp import Client, FastMCP
from scion_sdk.adapters.sql_source import (
    SqlQuerySourceClient,
    UnsupportedDialect,
)
from scion_sdk.connector import build_server
from sqlalchemy import create_engine

from sql_mcp import auth
from sql_mcp.approved_sql import ServedSqlExecutor
from sql_mcp.mcp_server import register_source_tools

OBSERVED = {"source_revision": "r1", "schema_digest": "s1", "snapshot_ref": "snap"}


def approved(sql: str, parameters: list[dict[str, Any]] | None = None, **limits: int):
    base = {
        "chunk_bytes": 10_000,
        "chunk_rows": 2,
        "deadline_ms": 60_000,
        "max_bytes": 100_000,
        "max_resident_bytes": 100_000,
        "max_rows": 100,
        "queue_bytes": 10_000,
        "queue_depth": 1,
    }
    return {
        "approval_id": "ap-1",
        "query_id": "q-1",
        "query_digest": "d" * 8,
        "tenant_ref": "t",
        "owner_ref": "o",
        "actor_ref": "a",
        "request": {
            "sql": sql,
            "source_ref": "src",
            "schema_digest": "s1",
            "snapshot_ref": "snap",
            "parameters": parameters or [],
            "limits": {**base, **limits},
        },
    }


class _LocalVerifier:
    """The engine's approval check, local to this test."""

    def __init__(self) -> None:
        self.phases: list[str] = []

    async def __call__(self, request: dict[str, Any]) -> Mapping[str, Any]:
        self.phases.append(request["phase"])
        return {
            "approval_id": request["approved_query"]["approval_id"],
            "lease_revision": len(self.phases),
        }


def _seeded_url(tmp_path) -> str:
    url = f"sqlite+pysqlite:///{tmp_path / 'local.sqlite'}"
    seed = create_engine(url)
    with seed.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE item (id INTEGER PRIMARY KEY, name TEXT)"
        )
        for i in range(1, 6):
            connection.exec_driver_sql("INSERT INTO item VALUES (?, ?)", (i, f"n{i}"))
    seed.dispose()
    return url


def _row_count(url: str) -> int:
    check = create_engine(url)
    with check.connect() as connection:
        count = connection.exec_driver_sql("SELECT COUNT(*) FROM item").scalar()
    check.dispose()
    return count


async def _pages(mcp, request: dict[str, Any]) -> list[dict[str, Any]]:
    result = await mcp.call_tool("execute_approved_query", {"approved": request})
    return result.data


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R002")
async def test_sql_mcp_serves_approved_query(tmp_path, monkeypatch) -> None:
    url = _seeded_url(tmp_path)
    monkeypatch.setenv("SQL_URL", url)
    monkeypatch.setattr("sys.argv", ["sql-mcp"])
    auth.reset_api()
    try:
        verifier = _LocalVerifier()
        client = SqlQuerySourceClient(
            ServedSqlExecutor(auth.get_api().engine()), verifier
        )
        server = FastMCP("sql-mcp")
        register_source_tools(server, client, lambda: OBSERVED)
        async with Client(server) as mcp:
            names = {tool.name for tool in await mcp.list_tools()}
            assert {"execute_approved_query", "cancel_approved_query"} <= names

            pages = await _pages(mcp, approved("SELECT id, name FROM item ORDER BY id"))
            assert [page["row_count"] for page in pages] == [2, 2, 1, 0]
            assert pages[-1]["terminal"] == "complete"
            assert pages[-1]["cumulative_rows"] == 5
            assert verifier.phases == ["start"] + ["chunk"] * 3 + ["complete"]

            capped = await _pages(
                mcp, approved("SELECT id, name FROM item ORDER BY id", max_rows=3)
            )
            assert capped[-1]["terminal"] == "failed"
            assert capped[-1]["reason"] == "limit_exceeded"
            assert all(page["terminal"] != "complete" for page in capped)

            written = await _pages(
                mcp,
                approved(
                    "INSERT INTO item VALUES (?, ?)",
                    [
                        {"position": 0, "value": {"kind": "int64", "value": 99}},
                        {"position": 1, "value": {"kind": "str", "value": "x"}},
                    ],
                ),
            )
            assert written[-1]["terminal"] == "failed"
            assert written[-1]["reason"] == "query_failed"
        assert _row_count(url) == 5, "the write must never reach the table"

        _, served = build_server("sql_mcp", command_args=[])
        async with Client(served) as mcp:
            names = {tool.name for tool in await mcp.list_tools()}
        assert {"execute_approved_query", "cancel_approved_query"} <= names
    finally:
        auth.reset_api()


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R002")
async def test_a_dialect_without_a_read_only_session_is_refused() -> None:
    executor = ServedSqlExecutor(SimpleNamespace(dialect=SimpleNamespace(name="mssql")))
    with pytest.raises(UnsupportedDialect):
        await executor.open("SELECT 1", [])
