"""The contracts and the generator must agree: every Bronze contract has files to read, every landed column is
a declared field (the Northgate rename is checked in test_generators), every agreed metric has exactly one owning contract, and no landing path names a workspace."""
import csv
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from generators.generate import generate  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
CONTRACTS = REPO / "contracts"
AGREED_METRICS = [
    "Gross written premium", "Earned premium", "Loss ratio", "Combined ratio", "Claims frequency", "Average claim cost",
    "Average settlement time", "Quote-to-sale rate", "Renewal retention", "Fraud referral rate",
    "Complaints resolved within 8 weeks",
]
DOMAINS = {"customer", "policy", "claims", "distribution", "fraud", "finance", "reference"}


def contracts(layer=None):
    out = []
    for p in sorted(CONTRACTS.rglob("*.yaml")):
        if p.name.startswith("_"):
            continue
        doc = yaml.safe_load(p.read_text(encoding="utf-8"))
        if layer is None or doc["info"]["target_layer"] == layer:
            out.append((p, doc))
    return out


@pytest.fixture(scope="module")
def landing(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("cover"))
    generate("demo", out, 20261130)
    return out


def test_six_domains_plus_reference():
    assert {p.name for p in CONTRACTS.iterdir() if p.is_dir()} == DOMAINS


def test_every_metric_name_has_exactly_one_owning_contract():
    owners = defaultdict(list)
    for p, doc in contracts():
        for m in doc.get("metrics") or []:
            owners[m["name"]].append(doc["dataset"])
    shared = {k: v for k, v in owners.items() if len(v) > 1}
    assert not shared, shared
    missing = [m for m in AGREED_METRICS if m not in owners]
    assert not missing, missing


def test_ratio_metrics_name_metrics_of_the_same_contract():
    for p, doc in contracts():
        names = {m["name"] for m in doc.get("metrics") or []}
        for m in doc.get("metrics") or []:
            if m.get("type") == "ratio":
                assert m["numerator"] in names and m["denominator"] in names, (p.name, m["name"])


def test_landing_paths_name_no_workspace():
    want = "abfss://{project_root}@onelake.dfs.fabric.microsoft.com/{domain_catalog_prefix}_{domain}.Lakehouse/Files/landing/{system}"
    for p in CONTRACTS.rglob("_system.yaml"):
        envs = yaml.safe_load(p.read_text(encoding="utf-8"))["environments"]
        for env in envs.values():
            if "landing_path" in env:
                assert env["landing_path"] == want, p


def test_licence_numbers_are_marked_pii_and_never_reach_gold():
    for p, doc in contracts():
        for f in doc["model"]["fields"]:
            if f["name"] == "licence_number":
                assert doc["info"]["target_layer"] != "gold", p.name
                assert f.get("pii") is True, p.name


def _landing_dir(out, doc):
    src = doc["source"]
    table = src["path"].split("{landing_root}/", 1)[1].split("/")[0]
    return os.path.join(out, "landing", doc["info"]["domain"], doc["info"]["system"], table)


def _xlsx_rows(path):
    import zipfile
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    return [[t.text or "" for t in r.iter("{%s}t" % ns["m"])] for r in root.iter("{%s}row" % ns["m"])]


def test_every_bronze_contract_has_files_to_read(landing):
    for p, doc in contracts("bronze"):
        found = glob.glob(os.path.join(_landing_dir(landing, doc), "y_*", "m_*", "d_*", "h_*", "*"))
        if doc["source"]["format"] == "image" and not found:
            pytest.importorskip("PIL")
        assert found, p.name


def test_landed_columns_are_the_contract_fields(landing):
    for p, doc in contracts("bronze"):
        fmt = doc["source"]["format"]
        declared = [f["name"] for f in doc["model"]["fields"]]
        files = sorted(glob.glob(os.path.join(_landing_dir(landing, doc), "y_*", "m_*", "d_*", "h_*", "*")))
        if fmt == "csv":
            with open(files[0], encoding="utf-8", newline="") as fh:
                assert next(csv.reader(fh)) == declared, p.name
        elif fmt == "ndjson":
            keys = set()
            for f in files[:20]:
                keys |= {k for line in open(f, encoding="utf-8") if line.strip() for k in json.loads(line)}
            assert keys == set(declared), (p.name, keys ^ set(declared))
        elif fmt == "json":
            recs = json.load(open(files[0], encoding="utf-8"))
            assert set(recs[0]) == set(declared), p.name
        elif fmt == "xml":
            el = next(ET.parse(files[0]).getroot().iter(doc["source"]["options"]["row_tag"]))
            assert [c.tag for c in el] == declared, p.name
        elif fmt == "xlsx":
            opts = doc["source"]["options"]
            for f in files:
                rows = _xlsx_rows(f)
                assert rows[opts["header_row"] - 1] == declared, (p.name, f)
        elif fmt == "fixed_width":
            length = doc["source"]["options"]["record_length"]
            ranges = sorted(f["range"] for f in doc["model"]["fields"])
            assert ranges[-1][1] == length, p.name
            detail = [ln for ln in open(files[0], encoding="utf-8").read().splitlines()[1:-1]]
            assert all(len(ln) == length for ln in detail), p.name
        else:  # documents: the extraction fields are checked in test_generators
            assert fmt in ("pdf", "image", "docx"), (p.name, fmt)


def test_every_system_with_sources_lands_data(landing):
    for p in CONTRACTS.rglob("_system.yaml"):
        reg = yaml.safe_load(p.read_text(encoding="utf-8"))
        # Bronze reads landed files, and the shared calendar reads its landed seed straight into Gold.
        docs = [yaml.safe_load(c.read_text(encoding="utf-8")) for c in p.parent.glob("contracts/*/*.yaml")]
        reads_files = any(d["info"]["target_layer"] == "bronze" or (d.get("source") or {}).get("type") == "landing" for d in docs)
        landed = os.path.isdir(os.path.join(landing, "landing", reg["domain"], reg["system"]))
        assert reads_files == landed, p
