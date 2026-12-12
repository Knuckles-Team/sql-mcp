"""Tests for the medulla pg-wire backend helpers."""

import hashlib
import hmac

import pytest

from sql_mcp.kg_pgwire import derive_pg_password, kg_dsn, main


def _reference(secret: str, user: str) -> str:
    """Independent recomputation of the engine's derivation (auth.rs)."""
    mac = hmac.new(secret.encode("utf-8"), digestmod=hashlib.sha256)
    mac.update(b"pgwire:")
    mac.update(user.encode("utf-8"))
    return mac.hexdigest()


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R006")
def test_derive_pg_password_matches_engine_formula():
    secret = "example-engine-key"
    user = "sql-mcp"
    assert derive_pg_password(secret, user) == _reference(secret, user)


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R006")
def test_derive_pg_password_is_deterministic_and_user_scoped():
    secret = (
        "test-k"  # sanitizer:ignore - fixed synthetic key for the determinism assertion
    )
    assert derive_pg_password(secret, "a") == derive_pg_password(secret, "a")
    assert derive_pg_password(secret, "a") != derive_pg_password(secret, "b")
    # 64 hex chars = 32-byte HMAC-SHA256 digest.
    assert len(derive_pg_password(secret, "a")) == 64


def test_kg_dsn_shape():
    dsn = kg_dsn(
        "sql-mcp", "deadbeef", host="127.0.0.1", port=5433, graph="__commons__"
    )
    assert dsn == "postgresql+psycopg://sql-mcp:deadbeef@127.0.0.1:5433/__commons__"


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R006")
def test_cli_derive_password(capsys, monkeypatch):
    monkeypatch.setenv("GRAPH_SERVICE_AUTH_SECRET", "envsecret")
    rc = main(["derive-password", "--user", "sql-mcp"])
    out = capsys.readouterr().out.strip()
    assert rc == 0
    assert out == _reference("envsecret", "sql-mcp")


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R006")
def test_cli_dsn_reads_secret_from_environment(capsys, monkeypatch):
    monkeypatch.setenv("GRAPH_SERVICE_AUTH_SECRET", "envsecret")
    rc = main(["dsn", "--user", "kguser", "--graph", "team:alpha"])
    out = capsys.readouterr().out.strip()
    assert rc == 0
    expected_pw = _reference("envsecret", "kguser")
    assert out == f"postgresql+psycopg://kguser:{expected_pw}@127.0.0.1:5433/team:alpha"
    # The engine secret itself never appears in the printed DSN.
    assert "envsecret" not in out


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R006")
def test_cli_refuses_secret_argument(capsys, monkeypatch):
    monkeypatch.setenv("GRAPH_SERVICE_AUTH_SECRET", "envsecret")
    with pytest.raises(SystemExit) as excinfo:
        main(["derive-password", "--user", "sql-mcp", "--secret", "fixture-secret"])
    message = str(excinfo.value)
    assert "GRAPH_SERVICE_AUTH_SECRET" in message
    # The removed flag errors without echoing any secret material.
    assert "fixture-secret" not in message
    captured = capsys.readouterr()
    assert "fixture-secret" not in captured.out + captured.err


@pytest.mark.spec("CONN-SQL-MCP-CONNECTOR-CONTENT-R006")
def test_cli_requires_secret(monkeypatch):
    monkeypatch.delenv("GRAPH_SERVICE_AUTH_SECRET", raising=False)
    with pytest.raises(SystemExit) as excinfo:
        main(["derive-password", "--user", "sql-mcp"])
    assert "GRAPH_SERVICE_AUTH_SECRET" in str(excinfo.value)
