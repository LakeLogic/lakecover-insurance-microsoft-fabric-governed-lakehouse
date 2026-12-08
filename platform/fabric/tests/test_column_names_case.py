"""No contract may hold two columns whose names differ only by case.

Spark and Delta resolve column names case-insensitively, so `Amount` beside `amount` fails the
table DDL on Fabric ("duplicate column"), while Polars, case-sensitive, accepts it. Found on the
first Fabric run (2026-12-07): silver_payments_hub_payment held the raw text `Amount` and the
typed `amount`.
"""
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def test_no_two_columns_differ_only_by_case():
    clashes = []
    for f in sorted((ROOT / "contracts").rglob("*.yaml")):
        doc = yaml.safe_load(f.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            continue
        names = [x.get("name") for x in (doc.get("model") or {}).get("fields") or [] if isinstance(x, dict)]
        dup = [n for n, k in Counter(n.lower() for n in names if n).items() if k > 1]
        if dup:
            clashes.append(f"{f.relative_to(ROOT).as_posix()}: {dup}")
    assert not clashes, "columns differing only by case:\n" + "\n".join(clashes)
