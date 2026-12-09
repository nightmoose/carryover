"""Load layered standards from demo/standards.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

LAYERS = {"org", "lob", "project"}
KNOWN_CHECKS = {
    None,
    "pii_hash",
    "no_select_star",
    "money_cents",
    "timestamps_utc",
    "staging_name",
    "staging_pk_tests",
}


@dataclass(frozen=True)
class Standard:
    id: str
    layer: str
    title: str
    text: str
    check: str | None


def load_standards(path: str | Path) -> list[Standard]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path} must be a JSON list of standards")
    standards: list[Standard] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError(f"standard entry is not an object: {item!r}")
        rule_id = str(item["id"])
        layer = str(item["layer"])
        if layer not in LAYERS:
            raise ValueError(f"{rule_id} has unknown layer {layer!r}")
        check = item.get("check")
        if check is not None:
            check = str(check)
        if check not in KNOWN_CHECKS:
            raise ValueError(f"{rule_id} has unknown check {check!r}")
        if rule_id in seen:
            raise ValueError(f"duplicate standard id {rule_id}")
        seen.add(rule_id)
        standards.append(
            Standard(
                id=rule_id,
                layer=layer,
                title=str(item["title"]),
                text=str(item["text"]),
                check=check,
            )
        )
    return standards
