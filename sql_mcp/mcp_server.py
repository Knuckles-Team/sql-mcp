"""Main FastMCP server and tool registration for sql-mcp."""

from typing import Any

from scion_sdk.connector_hooks import Readiness

from sql_mcp.approved_sql import observed_source, served_sql_source_client
from sql_mcp.auth import get_api
from sql_mcp.mcp.mcp_sql import register_sql_tools

# SDK discovery registers the register_<tag>_tools functions bound in this module.
__all__ = ["register_sql_tools", "register_source_tools"]


async def readiness() -> Readiness:
    try:
        get_api()
    except Exception:
        return Readiness(False)
    return Readiness(True)


def register_source_tools(
    mcp: Any,
    client: Any | None = None,
    observe: Any | None = None,
) -> None:
    """Register the approved SQL source receiver on the served server.

    CONN-SQL-MCP-CONNECTOR-CONTENT-R002: discovery calls this with the server
    alone; the served client then owns the connector's engine, opened
    read-only, while the SDK keeps approval and bounds. A test may pass a
    local client and observation. The SDK import stays inside the function:
    discovery registers every ``register_<tag>_tools`` name in this module's
    namespace, and the SDK registrar has a different signature.
    """
    from scion_sdk.adapters.sql_source import register_sql_source_tools

    register_sql_source_tools(
        mcp,
        served_sql_source_client() if client is None else client,
        observed_source if observe is None else observe,
    )
