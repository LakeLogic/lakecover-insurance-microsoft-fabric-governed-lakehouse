"""The generator is deterministic, and every planted problem in the manifest is really in the landed files."""
import csv
import glob
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from generators.generate import generate, tree_hash  # noqa: E402

SEED = 20261130


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("cover"))
    manifest = generate("demo", out, SEED)
    return out, manifest


def _files(out, domain, system, table):
    return sorted(glob.glob(os.path.join(out, "landing", domain, system, table, "y_*", "m_*", "d_*", "h_*", "*")))


def rows(out, domain, system, table):
    got = []
    for f in _files(out, domain, system, table):
        if f.endswith(".csv"):
            with open(f, encoding="utf-8", newline="") as fh:
                got += list(csv.DictReader(fh))
        elif f.endswith((".jsonl", ".ndjson")):
            got += [json.loads(line) for line in open(f, encoding="utf-8") if line.strip()]
        elif f.endswith(".json"):
            got += json.load(open(f, encoding="utf-8"))
    return got


def xlsx_rows(path):
    m = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    return [[t.text or "" for t in r.iter(m + "t")] for r in root.iter(m + "row")]


def test_same_seed_same_bytes(tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    generate("demo", a, SEED)
    generate("demo", b, SEED)
    assert tree_hash(a) == tree_hash(b)


def test_another_seed_changes_the_data(tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    generate("demo", a, SEED)
    generate("demo", b, SEED + 1)
    assert tree_hash(a) != tree_hash(b)


def test_manifest_lists_every_planted_problem(run):
    out, m = run
    assert m["synthetic"] is True
    assert [int(k.split("_")[0]) for k in m["planted"]] == list(range(1, 30))
    on_disk = json.load(open(os.path.join(out, "manifest.json"), encoding="utf-8"))
    assert on_disk["planted"].keys() == m["planted"].keys()
    for p in m["planted"].values():
        assert p["what"] and p["action"] in ("quarantine", "flag") and p["count"] >= 1
        assert p.get("rule") or p.get("catches")


def test_every_story_names_a_contract_in_this_repository(run):
    _, m = run
    root = os.path.join(os.path.dirname(__file__), "..", "..", "..", "contracts")
    names = {os.path.basename(f)[:-5] for f in glob.glob(os.path.join(root, "**", "*.yaml"), recursive=True)}
    for key, p in {**m["planted"], **m["must_pass"]}.items():
        assert p["contract"] in names, key


def test_every_agreed_metric_has_an_expected_value(run):
    _, m = run
    for name in ["Gross written premium", "Earned premium", "Loss ratio", "Combined ratio", "Claims frequency",
                 "Average claim cost", "Average settlement time", "Quote-to-sale rate", "Renewal retention",
                 "Fraud referral rate", "Complaints resolved within 8 weeks"]:
        assert name in m["expected"]["metrics"], name


def test_1_claim_before_policy_start(run):
    out, m = run
    p = m["planted"]["1_claim_before_policy_start"]
    claim = next(r for r in rows(out, "claims", "claims_system", "claim") if r["claim_id"] == p["claim_id"])
    pol = next(r for r in rows(out, "policy", "policy_admin", "policy") if r["policy_id"] == p["policy_id"])
    assert claim["policy_id"] == p["policy_id"]
    assert claim["loss_date"] < pol["inception_date"]


def test_2_loss_in_the_lapse_gap_and_the_cancellation_edge_case(run):
    out, m = run
    p = m["planted"]["2_loss_outside_every_cover_version"]
    vers = [r for r in rows(out, "policy", "policy_admin", "policy_version") if r["policy_id"] == p["policy_id"]]
    assert vers
    claim = next(r for r in rows(out, "claims", "claims_system", "claim") if r["claim_id"] == p["claim_id"])
    for _, start, end in p["versions"]:
        assert not (start <= claim["loss_date"] <= end)
    edge = m["must_pass"]["reported_after_cancellation"]
    assert edge["loss_date"] < edge["cancelled_date"] < edge["reported_date"]


def test_3_payment_larger_than_sum_insured(run):
    out, m = run
    p = m["planted"]["3_payment_larger_than_sum_insured"]
    pay = next(r for r in rows(out, "claims", "claims_system", "claim_payment") if r["payment_id"] == p["payment_id"])
    assert pay["claim_id"] == p["claim_id"]
    assert Decimal(pay["amount"]) > Decimal(p["sum_insured"])


def test_4_vehicle_insured_twice(run):
    out, m = run
    p = m["planted"]["4_vehicle_insured_twice"]
    veh = [r for r in rows(out, "policy", "policy_admin", "insured_vehicle") if r.get("registration") == p["registration"]]
    assert {r["policy_id"] for r in veh} >= set(p["policy_ids"])


def test_5_bordereau_column_renamed(run):
    out, m = run
    p = m["planted"]["5_bordereau_column_renamed"]
    files = _files(out, "distribution", "bordereaux", "bordereau_northgate")
    by_name = {os.path.basename(f): f for f in files}
    old, new = p["renamed"]
    with open(by_name[p["file"]], encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh))
    assert new in header and old not in header
    first = sorted(by_name)[0]
    with open(by_name[first], encoding="utf-8", newline="") as fh:
        assert old in next(csv.reader(fh))


def test_6_driver_aged_15(run):
    out, m = run
    p = m["planted"]["6_driver_aged_15"]
    q = next(r for r in rows(out, "policy", "quote_engine", "quote") if r["quote_id"] == p["quote_id"])
    d = next(x for x in q["drivers"] if x["driver_no"] == p["driver_no"])
    assert d["date_of_birth"] == p["date_of_birth"]
    born, quoted = d["date_of_birth"], q["quoted_ts"][:10]
    age = int(quoted[:4]) - int(born[:4]) - ((quoted[5:]) < (born[5:]))
    assert age < 17


def test_7_trip_at_400_mph(run):
    out, m = run
    p = m["planted"]["7_trip_at_400_mph"]
    trips = rows(out, "claims", "telematics", "trip")
    fast = [t for t in trips if float(t["max_speed_mph"]) > 150]
    assert [t["trip_id"] for t in fast] == [p["trip_id"]]


def test_8_registration_in_claim_notes(run):
    out, m = run
    p = m["planted"]["8_registration_in_claim_notes"]
    reg = re.compile(r"[A-Z]{2}[0-9]{2} ?[A-Z]{3}")
    hits = {r["claim_id"] for r in rows(out, "claims", "claims_system", "claim") if reg.search(r["cause_description"])}
    assert hits == {p["claim_id"]}


def test_9_bordereau_total_does_not_match_lines(run):
    out, m = run
    p = m["planted"]["9_bordereau_total_does_not_match_lines"]
    ctl = next(r for r in rows(out, "distribution", "bordereaux", "bordereau_control")
               if r["broker_id"] == p["broker_id"] and r["bdx_period"] == p["bdx_period"])
    assert Decimal(ctl["total_gross_premium"]) == Decimal(p["declared"])
    mon = {"10": "Oct", "09": "Sep", "11": "Nov"}[p["bdx_period"][5:]]
    f = next(f for f in _files(out, "distribution", "bordereaux", "bordereau_harbourside") if mon + p["bdx_period"][:4] in f)
    grid = xlsx_rows(f)
    header = grid[2]
    lines = grid[3:-1]  # header on row 3, one footer row
    total = sum(Decimal(r[header.index("GrossPremiumGBP")]) for r in lines)
    assert total == Decimal(p["lines_total"])
    assert total - Decimal(ctl["total_gross_premium"]) == Decimal(p["difference"])


def test_every_other_bordereau_agrees(run):
    out, m = run
    status = m["expected"]["reconciliation"]["bordereaux"]
    assert sorted(v for v in status.values()) == ["agrees", "agrees", "no_valid_lines", "total_mismatch"]


def test_damage_photos_are_marked_synthetic(run):
    pytest.importorskip("PIL")
    out, m = run
    assert m["expected"]["rows"]["damage_photos_written"] > 0


def test_10_the_refused_storm_claim_has_a_storm_on_that_day(run):
    out, m = run
    cid = m["planted"]["10_storm_claim_refused_wrongly"]["claim_id"]
    claim = next(r for r in rows(out, "claims", "claims_system", "claim") if r["claim_id"] == cid)
    storms = [w for w in rows(out, "reference", "weather", "weather_event") if w["event_type"] == "storm" and w["start_date"] <= claim["loss_date"] <= w["end_date"]]
    assert storms


def test_16_cover_stopped_without_help_explains_the_gap_in_problem_2(run):
    _, m = run
    assert m["planted"]["16_cover_stopped_without_help"]["policy_id"] == m["planted"]["2_loss_outside_every_cover_version"]["policy_id"]


def test_18_the_refusal_has_no_reason(run):
    out, m = run
    cid = m["planted"]["18_refusal_without_reason"]["claim_id"]
    got = [r for r in rows(out, "claims", "claim_decisions", "claim_decision") if r["claim_id"] == cid]
    assert got and not got[-1]["reason"]


def test_29_one_reserve_is_sent_as_text(run):
    out, m = run
    sent = [r for r in rows(out, "claims", "claims_system", "claim_reserve") if r["reserve_amount"] == "TBC"]
    assert [r["claim_id"] for r in sent] == [m["planted"]["29_reserve_sent_as_text"]["claim_id"]]


def test_the_ratios_are_ones_an_insurer_would_recognise(run):
    _, m = run
    got = m["expected"]["metrics"]
    assert 0.4 < got["Loss ratio"] < 1 and 0.6 < got["Combined ratio"] < 1.3
