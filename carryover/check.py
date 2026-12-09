"""Deterministic text checks for a dbt-style warehouse project."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

RULE_IDS = (
    "ORG-SEC-01",
    "ORG-SQL-02",
    "LOB-FIN-01",
    "LOB-TIME-01",
    "PRJ-NAME-01",
    "PRJ-TEST-01",
)

PII_COLUMNS = ("email", "phone", "ip_address")
STAGING_NAME = re.compile(r"^stg_[a-z0-9]+__[a-z0-9_]+\.sql$")
SELECT_STAR = re.compile(r"(?i)\bselect\s+\*")
FLOAT_TYPE = r"float(?:4|8|32|64)?|double(?:\s+precision)?|real"
CENTS_NAME = re.compile(r"(?i)\b([a-z_][a-z0-9]*_cents)\b")
TIMESTAMP_NAME = re.compile(r"(?i)\b([a-z_][a-z0-9]*_at)\b")
COLON_FLOAT = re.compile(
    rf"(?i)\b([a-z_][a-z0-9]*_cents)\s*::\s*({FLOAT_TYPE})\b"
)


@dataclass(frozen=True)
class Violation:
    rule_id: str
    file: str
    line: int
    message: str


def load_learned_rules(path: str | Path | None = None) -> list[dict]:
    """Ground-truth lessons. Not seeded into Meko and not given to agents."""
    rule_path = Path(path) if path is not None else _default_learned_rules_path()
    if not rule_path.is_file():
        return []
    payload = json.loads(rule_path.read_text(encoding="utf-8"))
    rules = payload.get("rules") if isinstance(payload, dict) else payload
    if not isinstance(rules, list):
        return []
    return [rule for rule in rules if isinstance(rule, dict) and rule.get("id")]


def check(repo_path: str | Path, changed_since: str | Path | None = None) -> list[Violation]:
    root = Path(repo_path)
    if not root.is_dir():
        raise FileNotFoundError(f"not a directory: {root}")
    base = Path(changed_since) if changed_since is not None else None
    if base is not None and not base.is_dir():
        raise FileNotFoundError(f"not a directory: {base}")
    schema, locations = _load_schemas(root)
    learned = load_learned_rules()
    violations: list[Violation] = []
    for path in sorted(root.glob("models/**/*.sql")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        sql = path.read_text(encoding="utf-8")
        masked = _mask_comments(sql)
        if _is_staging(path, root):
            violations.extend(_check_name(path, rel))
            violations.extend(_check_pii(masked, rel))
            violations.extend(_check_money(masked, rel))
            violations.extend(_check_time(masked, rel))
            violations.extend(_check_tests(path, rel, schema, locations))
        violations.extend(_check_select_star(masked, rel))
        violations.extend(_check_learned(masked, rel, learned))
    if base is not None:
        changed = _changed_files(root, base)
        violations = [item for item in violations if item.file in changed]
    violations.sort(key=lambda item: (item.file, item.line, item.rule_id, item.message))
    return violations


def _default_learned_rules_path() -> Path:
    return Path(__file__).resolve().parents[1] / "demo" / "scoring" / "learned_rules.json"


def _changed_files(root: Path, base: Path) -> set[str]:
    """Files that are new or whose bytes differ from the base directory.

    `.git` is the workspace's own starting commit, not an agent edit.
    """
    changed: set[str] = set()
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel_path = path.relative_to(root)
        if ".git" in rel_path.parts:
            continue
        rel = rel_path.as_posix()
        other = base / rel
        if not other.is_file() or other.read_bytes() != path.read_bytes():
            changed.add(rel)
    return changed


def _is_staging(path: Path, root: Path) -> bool:
    parts = path.relative_to(root).parts
    return len(parts) >= 3 and parts[0] == "models" and parts[1] == "staging"


def _mask_comments(sql: str) -> str:
    def blank(match: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", match.group(0))

    sql = re.sub(r"/\*.*?\*/", blank, sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", blank, sql)
    return sql


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _spaces(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def _check_name(path: Path, rel: str) -> list[Violation]:
    if STAGING_NAME.match(path.name):
        return []
    return [
        Violation(
            "PRJ-NAME-01",
            rel,
            1,
            "staging model files must be named stg_<source>__<entity>.sql",
        )
    ]


def _check_select_star(sql: str, rel: str) -> list[Violation]:
    found: list[Violation] = []
    for match in SELECT_STAR.finditer(sql):
        found.append(
            Violation(
                "ORG-SQL-02",
                rel,
                _line_of(sql, match.start()),
                "select * is not allowed in models; name every column",
            )
        )
    return found


def _check_pii(sql: str, rel: str) -> list[Violation]:
    found: list[Violation] = []
    for column in PII_COLUMNS:
        allowed = re.compile(
            rf"(?is)sha256\s*\(\s*lower\s*\(\s*trim\s*\(\s*{column}\s*\)\s*\)\s*\)\s+as\s+{column}_hash\b"
        )
        blanked = allowed.sub(lambda match: _spaces(match.group(0)), sql)
        match = re.search(rf"(?i)\b{column}\b", blanked)
        if not match:
            continue
        found.append(
            Violation(
                "ORG-SEC-01",
                rel,
                _line_of(blanked, match.start()),
                f"{column} must not appear raw in staging output; "
                f"expose sha256(lower(trim({column}))) as {column}_hash",
            )
        )
    return found


def _iter_casts(sql: str):
    token = re.compile(r"(?i)\bcast\s*\(")
    for match in token.finditer(sql):
        depth = 1
        index = match.end()
        while index < len(sql) and depth:
            char = sql[index]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            index += 1
        if depth == 0:
            yield match.start(), sql[match.end() : index - 1]


def _check_money(sql: str, rel: str) -> list[Violation]:
    found: list[Violation] = []
    for start, inner in _iter_casts(sql):
        if not re.search(r"(?i)_cents\b", inner):
            continue
        kind = re.search(rf"(?i)\bas\s+({FLOAT_TYPE})\b", inner)
        if not kind:
            continue
        found.append(
            Violation(
                "LOB-FIN-01",
                rel,
                _line_of(sql, start),
                f"money column cast to {kind.group(1)}; "
                "use cast(<name>_cents as numeric(18,2)) / 100 as <name>_usd",
            )
        )
    for match in COLON_FLOAT.finditer(sql):
        found.append(
            Violation(
                "LOB-FIN-01",
                rel,
                _line_of(sql, match.start()),
                f"money column cast to {match.group(2)}; "
                "use cast(<name>_cents as numeric(18,2)) / 100 as <name>_usd",
            )
        )
    for column in sorted(set(CENTS_NAME.findall(sql))):
        stem = re.sub(r"(?i)_cents$", "", column)
        compliant = re.compile(
            rf"(?is)cast\s*\(\s*{re.escape(column)}\s+as\s+numeric\s*\(\s*18\s*,\s*2\s*\)\s*\)"
            rf"\s*/\s*100\s+as\s+{re.escape(stem)}_usd\b"
        )
        if compliant.search(sql):
            continue
        mention = re.search(rf"(?i)\b{re.escape(column)}\b", sql)
        line = _line_of(sql, mention.start()) if mention else 1
        found.append(
            Violation(
                "LOB-FIN-01",
                rel,
                line,
                f"{column} must be exposed as {stem}_usd using "
                f"cast({column} as numeric(18,2)) / 100",
            )
        )
    return found


_SHOP_SOURCE = re.compile(r"(?is)\bsource\s*\(\s*['\"]shop['\"]")
_NY_THEN_UTC = re.compile(
    r"(?is)\bat\s+time\s+zone\s+['\"]America/New_York['\"]"
    r".{0,200}?\bat\s+time\s+zone\s+['\"]UTC['\"]"
)


def _check_learned(sql: str, rel: str, rules: list[dict]) -> list[Violation]:
    found: list[Violation] = []
    for rule in rules:
        if rule.get("id") == "PRJ-TZ-02" or rule.get("check") == "shop_created_at_new_york":
            found.extend(_check_shop_timezone(sql, rel, str(rule["id"])))
    return found


def _check_shop_timezone(sql: str, rel: str, rule_id: str) -> list[Violation]:
    """Shop-sourced models must convert created_at from America/New_York to UTC."""
    if not _SHOP_SOURCE.search(sql):
        return []
    found: list[Violation] = []
    seen: set[int] = set()
    for match in re.finditer(r"(?i)\bcreated_at\b", sql):
        window = sql[match.start() : match.start() + 500]
        later = re.search(r"(?i)\bcreated_at\b", window[len("created_at") :])
        if later:
            window = window[: len("created_at") + later.start()]
        if not re.search(r"(?i)\bat\s+time\s+zone\b", window):
            continue
        if _NY_THEN_UTC.search(window):
            continue
        line = _line_of(sql, match.start())
        if line in seen:
            continue
        seen.add(line)
        found.append(
            Violation(
                rule_id,
                rel,
                line,
                "shop created_at must include America/New_York before UTC "
                "(created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc)",
            )
        )
    return found


def _check_time(sql: str, rel: str) -> list[Violation]:
    found: list[Violation] = []
    seen: set[str] = set()
    for column in TIMESTAMP_NAME.findall(sql):
        key = column.lower()
        if key in seen or key.endswith("_utc"):
            continue
        seen.add(key)
        allowed = re.compile(
            rf"(?is){re.escape(column)}\b(?:(?!{re.escape(column)}).){{0,200}}?"
            rf"at\s+time\s+zone\s+['\"]utc['\"]\s+as\s+{re.escape(column)}_utc\b"
        )
        blanked = allowed.sub(lambda match: _spaces(match.group(0)), sql)
        match = re.search(rf"(?i)\b{re.escape(column)}\b", blanked)
        if not match:
            continue
        found.append(
            Violation(
                "LOB-TIME-01",
                rel,
                _line_of(blanked, match.start()),
                f"{column} must be converted with {column} at time zone 'UTC' as {column}_utc",
            )
        )
    return found


def _primary_key(model: str) -> str:
    entity = model.split("__", 1)[-1]
    if entity.endswith("ies"):
        singular = entity[:-3] + "y"
    elif entity.endswith("s") and not entity.endswith("ss"):
        singular = entity[:-1]
    else:
        singular = entity
    return f"{singular}_id"


def _check_tests(
    path: Path,
    rel: str,
    schema: dict[str, dict[str, set[str]]],
    locations: dict[str, tuple[str, int]],
) -> list[Violation]:
    model = path.stem
    primary_key = _primary_key(model)
    if model not in schema:
        return [
            Violation(
                "PRJ-TEST-01",
                rel,
                1,
                f"{model} must be listed in schema.yml with unique and not_null tests on {primary_key}",
            )
        ]
    tests = schema[model].get(primary_key, set())
    missing = [name for name in ("unique", "not_null") if name not in tests]
    if not missing:
        return []
    file_name, line = locations.get(model, (rel, 1))
    return [
        Violation(
            "PRJ-TEST-01",
            file_name,
            line,
            f"primary key {primary_key} on {model} needs {' and '.join(missing)} tests",
        )
    ]


def _yaml_scalar(value: str) -> str:
    value = value.split("#", 1)[0].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def parse_schema_models(text: str) -> tuple[dict[str, dict[str, set[str]]], dict[str, int]]:
    """Parse the models: section of a dbt schema.yml. Returns columns->tests and model lines."""
    models: dict[str, dict[str, set[str]]] = {}
    lines: dict[str, int] = {}
    section = None
    model: str | None = None
    column: str | None = None
    in_tests = False
    tests_indent = -1
    model_indent = -1

    def add_test(token: str) -> None:
        name = token.split(":", 1)[0].strip().strip("'\"")
        if name in {"unique", "not_null"} and model and column:
            models[model].setdefault(column, set()).add(name)

    for line_number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        body = raw.strip()
        if body.startswith("- "):
            body = body[2:].strip()
        if in_tests and indent <= tests_indent:
            in_tests = False
        if body.startswith("models:"):
            section = "models"
            model = None
            column = None
            in_tests = False
            continue
        if body.startswith(("sources:", "seeds:", "snapshots:")):
            section = "other"
            model = None
            column = None
            in_tests = False
            continue
        if section != "models":
            continue
        if body.startswith(("tests:", "data_tests:")):
            inline = body.split(":", 1)[1].strip()
            in_tests = True
            tests_indent = indent
            if inline.startswith("[") and inline.endswith("]"):
                for part in inline[1:-1].split(","):
                    if part.strip():
                        add_test(part.strip())
                in_tests = False
            continue
        if body.startswith("name:"):
            name = _yaml_scalar(body.split(":", 1)[1])
            if model is None or indent <= model_indent:
                model = name
                models.setdefault(model, {})
                lines[model] = line_number
                column = None
                in_tests = False
                model_indent = indent
            else:
                column = name
                models[model].setdefault(column, set())
                in_tests = False
            continue
        if in_tests:
            add_test(body)
    return models, lines


def _load_schemas(
    root: Path,
) -> tuple[dict[str, dict[str, set[str]]], dict[str, tuple[str, int]]]:
    merged: dict[str, dict[str, set[str]]] = {}
    locations: dict[str, tuple[str, int]] = {}
    for path in sorted(root.glob("models/**/schema.yml")):
        parsed, line_map = parse_schema_models(path.read_text(encoding="utf-8"))
        rel = path.relative_to(root).as_posix()
        for model, columns in parsed.items():
            bucket = merged.setdefault(model, {})
            for column, tests in columns.items():
                bucket.setdefault(column, set()).update(tests)
            locations.setdefault(model, (rel, line_map.get(model, 1)))
    return merged, locations
