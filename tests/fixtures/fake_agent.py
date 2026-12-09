#!/usr/bin/env python3
"""Local stand-in for a coding agent. Used by bench tests. No network."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    prompt_file = Path(sys.argv[1])
    workdir = Path(sys.argv[2])
    prompt = prompt_file.read_text(encoding="utf-8")
    staging = workdir / "models" / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    _register(staging / "schema.yml")
    if "Follow AGENTS.md" in prompt:
        money = "cast(refund_cents as numeric(18,2)) / 100 as refund_usd"
        timestamp = "created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc"
    elif "standards.json" in prompt:
        money = "cast(refund_cents as numeric(18,2)) / 100 as refund_usd"
        timestamp = "created_at at time zone 'UTC' as created_at_utc"
    else:
        money = "cast(refund_cents as float) as revenue"
        timestamp = "created_at"
    sql = (
        "select\n"
        "    refund_id,\n"
        "    order_id,\n"
        f"    {money},\n"
        "    reason,\n"
        f"    {timestamp}\n"
        "from {{ source('shop', 'refunds') }}\n"
    )
    (staging / "stg_shop__refunds.sql").write_text(sql, encoding="utf-8")
    print(
        json.dumps(
            {
                "usage": {
                    "inputTokens": len(prompt),
                    "outputTokens": len(sql),
                    "cacheReadTokens": 3,
                },
                "result": "ok",
            }
        )
    )


def _register(schema: Path) -> None:
    existing = schema.read_text(encoding="utf-8") if schema.is_file() else "version: 2\nmodels: []\n"
    if "stg_shop__refunds" in existing:
        return
    existing = existing.rstrip() + (
        "\n"
        "  - name: stg_shop__refunds\n"
        "    columns:\n"
        "      - name: refund_id\n"
        "        tests:\n"
        "          - unique\n"
        "          - not_null\n"
    )
    schema.write_text(existing, encoding="utf-8")


if __name__ == "__main__":
    main()
