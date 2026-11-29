#!/usr/bin/env python3
"""Utility script to grant unlimited (or custom high) AI quota and upgrade user tier.

Usage:
    uv run --directory backend python ../scripts/grant_unlimited_quota.py --email hukhe23@gmail.com
    # or directly with python3 (uses docker exec fallback if asyncpg is not in host python):
    python3 scripts/grant_unlimited_quota.py --email hukhe23@gmail.com
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys


def run_via_docker(email: str, limit: int, tier: str) -> None:
    print(f"Connecting to Postgres via docker exec focusflow-postgres for {email}...")
    sql = f"""
BEGIN;
UPDATE users SET tier = '{tier}' WHERE email = '{email}';
UPDATE ai_quotas 
SET monthly_limit = {limit}, 
    used_calls = 0, 
    reserved_calls = 0, 
    cycle_end = '2099-12-31 23:59:59+00',
    updated_at = NOW() 
WHERE user_id = (SELECT id FROM users WHERE email = '{email}');
COMMIT;
SELECT u.id, u.email, u.role, u.tier, q.monthly_limit, q.used_calls, q.reserved_calls, q.cycle_end 
FROM users u 
LEFT JOIN ai_quotas q ON u.id = q.user_id 
WHERE u.email = '{email}';
"""
    cmd = [
        "docker", "exec", "focusflow-postgres",
        "psql", "-U", os.environ.get("POSTGRES_USER", "focusflow_user"),
        "-d", os.environ.get("POSTGRES_DB", "focusflow_db"),
        "-c", sql
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"Error running SQL via docker: {res.stderr}", file=sys.stderr)
        sys.exit(res.returncode)
    print(res.stdout)


async def run_via_asyncpg(email: str, limit: int, tier: str) -> None:
    import asyncpg  # type: ignore

    user = os.environ.get("POSTGRES_USER", "focusflow_user")
    password = os.environ.get("POSTGRES_PASSWORD", "focusflow_secure_password")
    db = os.environ.get("POSTGRES_DB", "focusflow_db")
    host = os.environ.get("POSTGRES_SERVER", "localhost")
    port = int(os.environ.get("POSTGRES_PORT", 5432))

    conn = await asyncpg.connect(user=user, password=password, database=db, host=host, port=port)
    try:
        async with conn.transaction():
            res_user = await conn.execute(
                "UPDATE users SET tier = $1 WHERE email = $2", tier, email
            )
            res_quota = await conn.execute(
                """
                UPDATE ai_quotas 
                SET monthly_limit = $1, 
                    used_calls = 0, 
                    reserved_calls = 0, 
                    cycle_end = '2099-12-31 23:59:59+00',
                    updated_at = NOW() 
                WHERE user_id = (SELECT id FROM users WHERE email = $2)
                """,
                limit,
                email,
            )
            print(f"Updated user: {res_user}")
            print(f"Updated quota: {res_quota}")

            row = await conn.fetchrow(
                """
                SELECT u.id, u.email, u.role, u.tier, q.monthly_limit, q.used_calls, q.reserved_calls, q.cycle_end 
                FROM users u 
                LEFT JOIN ai_quotas q ON u.id = q.user_id 
                WHERE u.email = $1
                """,
                email,
            )
            if row:
                print("\n[SUCCESS] Current account status:")
                for k, v in dict(row).items():
                    print(f"  {k}: {v}")
            else:
                print(f"[WARNING] No user found with email {email}")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Grant unlimited AI quota and upgrade tier.")
    parser.add_argument("--email", default="hukhe23@gmail.com", help="User email address")
    parser.add_argument("--limit", type=int, default=1_000_000, help="Monthly AI quota limit")
    parser.add_argument("--tier", default="PREMIUM", choices=["FREE", "PREMIUM"], help="User tier")
    args = parser.parse_args()

    try:
        import asyncio
        import asyncpg  # noqa: F401
        asyncio.run(run_via_asyncpg(args.email, args.limit, args.tier))
    except (ImportError, OSError):
        run_via_docker(args.email, args.limit, args.tier)


if __name__ == "__main__":
    main()
