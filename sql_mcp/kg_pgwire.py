"""medulla pg-wire backend helpers for sql-mcp.

The medulla engine exposes its Knowledge Graph over the Postgres wire
protocol (CONCEPT:AU-KG.query.raw-python): a server built ``--features pgwire`` and run with
``MEDULLA_PGWIRE_ADDR`` set (documented loopback ``127.0.0.1:5433``)
accepts native SQLAlchemy/psycopg connections and runs read-only SQL over the
``nodes``/``edges`` tables. That makes the KG just another named sql-mcp
connection — no special transport, no bespoke connector.

Auth (CONCEPT:EG-KG.query.concept-13): under SCRAM mode a pg ``user`` maps to an engine
``agent_id`` and its password is **derived** from the engine's shared secret::

    derived_password(user) = hex(HMAC-SHA256(GRAPH_SERVICE_AUTH_SECRET,
                                             "pgwire:" + user))

The derivation is deterministic: one engine secret always derives the same
password for one user, and the engine validates the SCRAM proof against the
same derivation without storing per-user passwords. Its blast radius is the
engine secret itself: anyone who holds it computes every agent's pg password
offline, so treat the secret as the master credential for all derived pg
passwords. This module reproduces that derivation so the sql-mcp ``kg``
connection's password can be generated and stored as a vault ref (OpenBao
``apps/sql-mcp`` key ``KG_PGWIRE_PASSWORD``).

The engine secret is read only from the ``GRAPH_SERVICE_AUTH_SECRET``
environment variable, through the sanctioned ``scion_sdk.config.setting``
accessor. It is never accepted on the command line, never printed, and never
appears in an error message; the deployment injects it from its secret store
at start time.

CLI::

    python -m sql_mcp.kg_pgwire derive-password --user sql-mcp
    python -m sql_mcp.kg_pgwire dsn --user sql-mcp [--host 127.0.0.1] [--port 5433]
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import sys

from scion_sdk.config import setting

#: HMAC prefix the engine uses (`auth.rs::derive_pg_password`). Keep in lockstep.
_PGWIRE_PREFIX = b"pgwire:"


def derive_pg_password(secret: str, user: str) -> str:
    """Return ``hex(HMAC-SHA256(secret, "pgwire:"+user))``.

    Byte-for-byte the engine's ``derive_pg_password`` in
    ``medulla/src/server/pgwire/auth.rs`` — the SCRAM password the engine
    validates a login against, computable offline by anyone holding the engine
    secret. A change there is a breaking change here (No-Legacy: keep them atomic).
    """
    mac = hmac.new(secret.encode("utf-8"), digestmod=hashlib.sha256)
    mac.update(_PGWIRE_PREFIX)
    mac.update(user.encode("utf-8"))
    return mac.hexdigest()


def kg_dsn(
    user: str,
    password: str,
    *,
    host: str = "127.0.0.1",
    port: int = 5433,
    graph: str = "__commons__",
) -> str:
    """Build the SQLAlchemy DSN for the KG pg-wire connection.

    ``postgresql+psycopg://<user>:<password>@<host>:<port>/<graph>`` — the
    ``database`` segment selects the engine graph the connection runs against
    (`CONCEPT:AU-KG.query.raw-python`), defaulting to ``__commons__``.

    WARNING: The returned DSN contains the password. Never log or print it.
    """
    # Build DSN safely (caller is responsible for not exposing the password)
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{graph}"


def _resolve_secret() -> str:
    """Return the engine secret from the environment; never from argv."""
    secret = setting("GRAPH_SERVICE_AUTH_SECRET", "")
    if not secret:
        raise SystemExit(
            "no engine secret: set GRAPH_SERVICE_AUTH_SECRET in the environment."
        )
    return secret


def _refuse_secret_argument(argv: list[str]) -> None:
    """Refuse the removed ``--secret`` argument without echoing its value."""
    if any(arg == "--secret" or arg.startswith("--secret=") for arg in argv):
        raise SystemExit(
            "error: --secret is removed; set GRAPH_SERVICE_AUTH_SECRET in the "
            "environment instead."
        )


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _refuse_secret_argument(argv)
    parser = argparse.ArgumentParser(
        prog="sql_mcp.kg_pgwire",
        description="Derive the medulla pg-wire SCRAM password / DSN.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pw = sub.add_parser(
        "derive-password",
        help="Print the derived pg password (use carefully, may be logged by shell).",
    )
    p_pw.add_argument("--user", required=True, help="pg user = engine agent_id.")

    p_dsn = sub.add_parser("dsn", help="Print the full SQLAlchemy DSN.")
    p_dsn.add_argument("--user", required=True, help="pg user = engine agent_id.")
    p_dsn.add_argument("--host", default="127.0.0.1")
    p_dsn.add_argument("--port", type=int, default=5433)
    p_dsn.add_argument("--graph", default="__commons__")

    args = parser.parse_args(argv)
    secret = _resolve_secret()
    password = derive_pg_password(secret, args.user)

    if args.cmd == "derive-password":
        # SECURITY: Password output goes to stdout; callers must handle securely.
        print(password)
    else:  # dsn
        print(
            kg_dsn(
                args.user,
                password,
                host=args.host,
                port=args.port,
                graph=args.graph,
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
