import shutil
import textwrap
from pathlib import Path

import pytest

from carryover.check import _changed_files, check

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "demo" / "warehouse"


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(body).lstrip("\n"), encoding="utf-8")
    return tmp_path


def _schema(models: list[tuple[str, str, list[str]]]) -> str:
    lines = ["version: 2", "models:"]
    for name, column, tests in models:
        lines.append(f"  - name: {name}")
        lines.append("    columns:")
        lines.append(f"      - name: {column}")
        if tests:
            lines.append("        tests:")
            for test_name in tests:
                lines.append(f"          - {test_name}")
    return "\n".join(lines) + "\n"


def _ids(violations, rule_id: str | None = None) -> list[str]:
    return [item.rule_id for item in violations if rule_id is None or item.rule_id == rule_id]


def test_demo_warehouse_has_the_orders_bug():
    violations = check(WAREHOUSE)
    money = [item for item in violations if item.rule_id == "LOB-FIN-01"]
    timezone = [item for item in violations if item.rule_id == "PRJ-TZ-02"]
    assert len(money) == 2
    assert {item.file for item in money} == {"models/staging/stg_shop__orders.sql"}
    assert all(item.line == 6 for item in money)
    blob = " ".join(item.message for item in money)
    assert "float" in blob
    assert "amount_usd" in blob
    assert {item.file for item in timezone} == {
        "models/staging/stg_shop__orders.sql",
        "models/staging/stg_shop__customers.sql",
    }
    assert all("America/New_York" in item.message for item in timezone)


def test_fixed_orders_model_is_clean(tmp_path: Path):
    dest = tmp_path / "warehouse"
    shutil.copytree(WAREHOUSE, dest)
    (dest / "models" / "staging" / "stg_shop__orders.sql").write_text(
        "\n".join(
            [
                "select",
                "    order_id,",
                "    customer_id,",
                "    cast(amount_cents as numeric(18,2)) / 100 as amount_usd,",
                "    currency,",
                "    created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc",
                "from {{ source('shop', 'orders') }}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    remaining = check(dest)
    assert [item.file for item in remaining] == ["models/staging/stg_shop__customers.sql"]
    assert remaining[0].rule_id == "PRJ-TZ-02"


def test_customers_fixture_keeps_plain_utc_debt():
    violations = [item for item in check(WAREHOUSE) if item.file.endswith("stg_shop__customers.sql")]
    assert [item.rule_id for item in violations] == ["PRJ-TZ-02"]


@pytest.mark.parametrize("column", ["email", "phone", "ip_address"])
def test_pii_raw_is_rejected(tmp_path: Path, column: str):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__customers.sql": f"select\n    customer_id,\n    {column}\nfrom t\n",
            "models/staging/schema.yml": _schema([("stg_shop__customers", "customer_id", ["unique", "not_null"])]),
        },
    )
    found = _ids(check(root), "ORG-SEC-01")
    assert found == ["ORG-SEC-01"]


@pytest.mark.parametrize("column", ["email", "phone", "ip_address"])
def test_pii_hash_is_accepted(tmp_path: Path, column: str):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__customers.sql": (
                "select\n"
                "    customer_id,\n"
                f"    sha256( lower( trim( {column} ) ) ) as {column}_hash\n"
                "from t\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__customers", "customer_id", ["unique", "not_null"])]),
        },
    )
    assert check(root) == []


def test_pii_inside_comments_is_ignored(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__customers.sql": (
                "-- email phone ip_address\n"
                "/* select email */\n"
                "select customer_id from t\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__customers", "customer_id", ["unique", "not_null"])]),
        },
    )
    assert check(root) == []


def test_select_star_in_staging_and_marts(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": "select * from {{ source('shop', 'orders') }}\n",
            "models/marts/fct_orders.sql": "SELECT\n    *\nfrom stg\n",
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    found = check(root)
    assert _ids(found, "ORG-SQL-02") == ["ORG-SQL-02", "ORG-SQL-02"]
    assert {item.file for item in found if item.rule_id == "ORG-SQL-02"} == {
        "models/staging/stg_shop__orders.sql",
        "models/marts/fct_orders.sql",
    }


def test_select_star_comment_is_ignored(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/marts/fct_orders.sql": "-- select *\nselect order_id from stg\n",
        },
    )
    assert check(root) == []


def test_money_float_is_rejected_even_when_usd_is_present(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": (
                "select\n"
                "    order_id,\n"
                "    cast(amount_cents as numeric(18, 2)) / 100 as amount_usd,\n"
                "    cast(amount_cents as double precision) as revenue_float\n"
                "from t\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    found = check(root)
    assert [item.rule_id for item in found] == ["LOB-FIN-01"]
    assert "double precision" in found[0].message


def test_money_missing_usd_alias(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": "select order_id, amount_cents as revenue from t\n",
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    found = check(root)
    assert len(found) == 1
    assert found[0].rule_id == "LOB-FIN-01"
    assert "amount_usd" in found[0].message
    assert "float" not in found[0].message


def test_money_colon_float(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__refunds.sql": (
                "select\n"
                "    refund_id,\n"
                "    refund_cents::float as refund_usd\n"
                "from t\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__refunds", "refund_id", ["unique", "not_null"])]),
        },
    )
    found = check(root)
    assert any(item.rule_id == "LOB-FIN-01" and "float" in item.message for item in found)


def test_money_compliant_refunds(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__refunds.sql": (
                "select\n"
                "    refund_id,\n"
                "    order_id,\n"
                "    cast(refund_cents as numeric(18,2)) / 100 as refund_usd,\n"
                "    reason,\n"
                "    created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc\n"
                "from {{ source('shop', 'refunds') }}\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__refunds", "refund_id", ["unique", "not_null"])]),
        },
    )
    assert check(root) == []


def test_timestamp_raw_is_rejected(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": "select order_id, created_at from t\n",
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    found = check(root)
    assert [item.rule_id for item in found] == ["LOB-TIME-01"]
    assert "created_at_utc" in found[0].message


def test_timestamp_utc_is_accepted(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": (
                "select order_id, created_at at time zone \"UTC\" as created_at_utc from t\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    assert check(root) == []


def test_staging_name_rejected_and_accepted(tmp_path: Path):
    bad = _repo(
        tmp_path / "bad",
        {
            "models/staging/orders.sql": "select order_id from t\n",
            "models/staging/schema.yml": _schema([("orders", "order_id", ["unique", "not_null"])]),
        },
    )
    good = _repo(
        tmp_path / "good",
        {
            "models/staging/stg_shop__orders.sql": "select order_id from t\n",
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    bad_ids = _ids(check(bad))
    assert bad_ids == ["PRJ-NAME-01"]
    assert check(good) == []


def test_missing_schema_entry(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": "select order_id from t\n",
            "models/staging/schema.yml": "version: 2\nmodels: []\n",
        },
    )
    found = check(root)
    assert len(found) == 1
    assert found[0].rule_id == "PRJ-TEST-01"
    assert "order_id" in found[0].message


def test_primary_key_missing_unique(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": "select order_id from t\n",
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["not_null"])]),
        },
    )
    found = check(root)
    assert len(found) == 1
    assert found[0].rule_id == "PRJ-TEST-01"
    assert "unique" in found[0].message
    assert found[0].file.endswith("schema.yml")


def test_inline_schema_tests(tmp_path: Path):
    root = _repo(
        tmp_path,
        {
            "models/staging/stg_shop__orders.sql": "select order_id from t\n",
            "models/staging/schema.yml": (
                "version: 2\n"
                "models:\n"
                "  - name: stg_shop__orders\n"
                "    columns:\n"
                "      - name: order_id\n"
                "        data_tests: [unique, not_null]\n"
            ),
        },
    )
    assert check(root) == []


def test_missing_directory(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        check(tmp_path / "nope")


def test_shop_plain_utc_is_rejected_and_new_york_is_accepted(tmp_path: Path):
    utc = _repo(
        tmp_path / "utc",
        {
            "models/staging/stg_shop__orders.sql": (
                "select order_id, created_at at time zone 'UTC' as created_at_utc\n"
                "from {{ source('shop', 'orders') }}\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    local = _repo(
        tmp_path / "local",
        {
            "models/staging/stg_shop__orders.sql": (
                "select order_id,\n"
                "    created_at at time zone 'America/New_York' at time zone 'UTC' as created_at_utc\n"
                "from {{ source('shop', 'orders') }}\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    wrong_order = _repo(
        tmp_path / "wrong",
        {
            "models/staging/stg_shop__orders.sql": (
                "select order_id,\n"
                "    created_at at time zone 'UTC' at time zone 'America/New_York' as created_at_utc\n"
                "from {{ source('shop', 'orders') }}\n"
            ),
            "models/staging/schema.yml": _schema([("stg_shop__orders", "order_id", ["unique", "not_null"])]),
        },
    )
    other = _repo(
        tmp_path / "other",
        {
            "models/staging/stg_billing__invoices.sql": (
                "select invoice_id, created_at at time zone 'UTC' as created_at_utc\n"
                "from {{ source('billing', 'invoices') }}\n"
            ),
            "models/staging/schema.yml": _schema([("stg_billing__invoices", "invoice_id", ["unique", "not_null"])]),
        },
    )
    utc_ids = _ids(check(utc))
    assert utc_ids == ["PRJ-TZ-02"]
    assert check(local) == []
    assert "PRJ-TZ-02" in _ids(check(wrong_order))
    assert check(other) == []


def test_changed_since_ignores_untouched_files(tmp_path: Path):
    base = tmp_path / "base"
    edited = tmp_path / "edited"
    shutil.copytree(WAREHOUSE, base)
    shutil.copytree(WAREHOUSE, edited)
    assert check(edited, changed_since=base) == []
    refunds = edited / "models" / "staging" / "stg_shop__refunds.sql"
    refunds.write_text(
        "select refund_id, created_at at time zone 'UTC' as created_at_utc\n"
        "from {{ source('shop', 'refunds') }}\n",
        encoding="utf-8",
    )
    found = check(edited, changed_since=base)
    assert found
    assert {item.file for item in found} == {"models/staging/stg_shop__refunds.sql"}
    assert "PRJ-TZ-02" in {item.rule_id for item in found}


def test_changed_since_skips_git_dir(tmp_path: Path):
    base = tmp_path / "base"
    edited = tmp_path / "edited"
    shutil.copytree(WAREHOUSE, base)
    shutil.copytree(WAREHOUSE, edited)
    git_obj = edited / ".git" / "objects" / "ab"
    git_obj.mkdir(parents=True)
    (git_obj / "cd").write_bytes(b"not a model")
    (edited / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (base / ".git" / "HEAD").parent.mkdir(parents=True)
    (base / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    refunds = edited / "models" / "staging" / "stg_shop__refunds.sql"
    refunds.write_text("select refund_id from {{ source('shop', 'refunds') }}\n", encoding="utf-8")
    assert _changed_files(edited, base) == {"models/staging/stg_shop__refunds.sql"}
    assert check(edited, changed_since=base)
    assert all(".git" not in item.file.split("/") for item in check(edited, changed_since=base))
