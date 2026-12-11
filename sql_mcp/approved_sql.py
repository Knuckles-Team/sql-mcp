"""The connector side of the approved SQL source receiver.

CONN-SQL-MCP-CONNECTOR-CONTENT-R002: the connector keeps its driver and
credentials; the SDK keeps approval and bounds. This module holds the one
piece the SDK adapter needs from the connector — a ``SqlExecutor`` that opens
the configured database read-only with native parameters — and the served
source client the registration in ``sql_mcp/mcp_server.py`` builds from it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from typing import Any

import anyio
from scion_sdk.adapters.sql_source import (
    SqlCursor,
    SqlQuerySourceClient,
    UnsupportedDialect,
    Verifier,
)
from scion_sdk.engine_capability import EngineCapabilityUnavailable
from sqlalchemy.engine import Engine

from sql_mcp.auth import get_api


class _ReadCursor:
    """One open read-only result over a SQLAlchemy cursor result."""

    def __init__(self, result: Any, connection: Any) -> None:
        self._result = result
        self._connection = connection

    @property
    def columns(self) -> list[str]:
        return list(self._result.keys())

    async def fetchmany(self, size: int) -> list[tuple[Any, ...]]:
        return await anyio.to_thread.run_sync(self._result.fetchmany, size)

    async def close(self) -> None:
        def _close() -> None:
            self._result.close()
            self._connection.close()

        await anyio.to_thread.run_sync(_close)


class ServedSqlExecutor:
    """``SqlExecutor`` on the connector's SQLAlchemy engine, opened read-only.

    SQLite runs inside ``PRAGMA query_only = ON``, so a write statement fails
    at the database and never reaches the table; parameters are bound natively,
    never into SQL text. Every other dialect raises :class:`UnsupportedDialect`
    on open: this connector serves no read-only session for them, and the SDK
    answers with the ``unsupported_dialect`` refusal.
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @property
    def dialect(self) -> str:
        return self._engine.dialect.name

    async def open(self, query: str, params: Sequence[Any]) -> SqlCursor:
        if self.dialect != "sqlite":
            raise UnsupportedDialect(
                f"dialect {self.dialect!r} has no read-only session in sql-mcp"
            )
        return await anyio.to_thread.run_sync(
            lambda: self._open_read_only(query, tuple(params))
        )

    def _open_read_only(self, query: str, params: tuple[Any, ...]) -> _ReadCursor:
        connection = self._engine.connect()
        try:
            connection.exec_driver_sql("PRAGMA query_only = ON")
            result = connection.execution_options(stream_results=True).exec_driver_sql(
                query, params
            )
        except Exception:
            connection.close()
            raise
        return _ReadCursor(result, connection)


def _approval_verifier() -> Verifier:
    """The engine approval check for the served receiver.

    sql-mcp keeps no engine client — its cross-repo seams are the published
    scion-sdk only — so every verification phase answers with the typed
    refusal the SDK maps to ``verification_unavailable``. The receiver never
    pretends an approval succeeded; a wired engine client turns this refusal
    into the real check.
    """

    async def refuse(_request: Mapping[str, Any]) -> Mapping[str, Any]:
        raise EngineCapabilityUnavailable("VerifySourceQueryApproval")

    return refuse


def served_sql_source_client(verifier: Verifier | None = None) -> SqlQuerySourceClient:
    """The served source client: the connector's engine, opened read-only."""
    return SqlQuerySourceClient(
        ServedSqlExecutor(get_api().engine()), verifier or _approval_verifier()
    )


def observed_source() -> Mapping[str, str]:
    """The observed source state reported with every verification check."""
    engine = get_api().engine()
    digest = hashlib.sha256()
    if engine.dialect.name == "sqlite":
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA query_only = ON")
            schema = connection.exec_driver_sql(
                "SELECT type, name, tbl_name, sql FROM sqlite_master"
                " ORDER BY type, name"
            ).all()
        for row in schema:
            digest.update(repr(row).encode("utf-8"))
    return {
        "source_revision": engine.url.render_as_string(hide_password=True),
        "schema_digest": digest.hexdigest(),
        "snapshot_ref": "",
    }
