"""Translate DATABASE_URL to NUL-delimited libpq env fields, never shell code."""

import os
import sys
from urllib.parse import parse_qsl, unquote, urlsplit


def connection_env(url: str) -> dict[str, str]:
    parsed = urlsplit(url)
    if (
        parsed.scheme not in ("postgres", "postgresql", "postgresql+asyncpg")
        or not parsed.hostname
    ):
        raise ValueError("Invalid PostgreSQL DATABASE_URL")
    values = {"PGHOST": parsed.hostname, "PGPORT": str(parsed.port or 5432)}
    if parsed.username is not None:
        values["PGUSER"] = unquote(parsed.username)
    if parsed.password is not None:
        values["PGPASSWORD"] = unquote(parsed.password)
    options = {"sslmode": "PGSSLMODE", "connect_timeout": "PGCONNECT_TIMEOUT"}
    for key, value in parse_qsl(parsed.query):
        if key not in options:
            raise ValueError("Unsupported DATABASE_URL query parameter")
        values[options[key]] = value
    if any("\0" in value for value in values.values()):
        raise ValueError("Invalid null character in DATABASE_URL")
    return values


if __name__ == "__main__":
    try:
        pairs = connection_env(os.environ["DATABASE_URL"])
        for key, value in pairs.items():
            sys.stdout.buffer.write(key.encode() + b"\0" + value.encode() + b"\0")
    except (KeyError, ValueError):
        print(
            "Invalid PostgreSQL DATABASE_URL; no credentials were logged",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
