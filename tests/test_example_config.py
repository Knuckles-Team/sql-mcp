"""The shipped connection examples select a verified TLS mode."""

import json
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]

EXAMPLE_CONFIGS = (
    _REPO_ROOT / "mcp_config.json",
    _REPO_ROOT / "sql_mcp" / "mcp_config.json",
)


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R005")
@pytest.mark.parametrize("config_path", EXAMPLE_CONFIGS, ids=("root", "packaged"))
def test_shipped_examples_use_verified_tls_mode(config_path: Path) -> None:
    """Both shipped examples encrypt and verify the server certificate."""
    config = json.loads(config_path.read_text(encoding="utf-8"))
    env = config["mcpServers"]["sql-mcp"]["env"]
    options = json.loads(env["SQL_OPTIONS"])
    assert options["sslmode"] == "verify-full"
    # The CA bundle is a stable runtime path, never workstation material.
    assert options["sslrootcert"].startswith("/")
