"""Synthetic data for the LakeCover blueprint. ILLUSTRATIVE: LakeCover is a fictional insurer and every value is made up.

    cd scripts/cover_data && python -m generators.generate --scale demo --out ../../data --seed 20261130

Writes every source the Bronze contracts read, under
    <out>/landing/<domain>/<system>/<table>/y_YYYY/m_MM/d_DD/h_HH/<file>
(the layout every Bronze contract reads), plus <out>/manifest.json: each planted problem with the keys
that find it, the rule that catches it, the expected action and count, and the expected figures for
the agreed metrics. One seed always gives the same bytes; one generator serves all three scales.

No real insurer, person, vehicle or broker appears: names come from made-up lists, emails end in
@example.test, phone numbers are in the 07700 900xxx drama range, driving licence numbers start LKCVR,
vehicle registrations use the ZZ memory tag, which is never issued, and postcodes use the LK area,
which does not exist.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
import os
import random
from collections import defaultdict
from datetime import date, datetime, timedelta

from . import extended
from .documents import write_docx, write_photo_image, write_xlsx
from .pdf import write_text_pdf

END = date(2026, 11, 30)
#: Three month ends, so reserves have a history and one bordereau can arrive a month late.
MIN_DAYS = 91
SCALES = {
    # about 3% of benchmark: every planted problem can be counted by hand
    "demo": dict(policyholders=600, days=91, claims=40, trips_per_day=0.5),
    # about 10%: more files per source (the restart, late and resent files the spec asks for are not generated yet)
    "integration": dict(policyholders=2000, days=183, claims=480, trips_per_day=1.0),
    # the spec's benchmark: 20,000 policyholders, ~25,000 policies, 3,000 claims, ~2M telematics events
    "benchmark": dict(policyholders=20000, days=365, claims=3000, trips_per_day=1.4),
}
FIRST = ["Alex", "Bea", "Cal", "Dana", "Eli", "Fen", "Gus", "Hana", "Ivo", "Jo", "Kit", "Lio", "Mae", "Nia", "Oli", "Pip",
         "Quin", "Rae", "Sol", "Tam", "Uma", "Vic", "Wren", "Xan", "Yas", "Zed"]
LAST = ["Ashdown", "Brookfield", "Carrow", "Dunmere", "Ellery", "Farrowby", "Glenholt", "Hartwell", "Ingleby", "Kestrel",
        "Larkspur", "Merrow", "Nethercott", "Oakhurst", "Pennick", "Quarry", "Rushmere", "Stellan", "Thornby", "Underhill"]
DISTRICTS = [("LK1", "Lakeford", "medium", "high", 62), ("LK2", "Ashbourne Vale", "low", "low", 18), ("LK3", "Millbrook", "high", "low", 71),
             ("LK4", "Kingsmere", "low", "medium", 35), ("LK5", "Harrowfield", "medium", "medium", 48), ("LK6", "Westcombe", "high", "medium", 77),
             ("LK7", "Northam Cross", "low", "high", 55), ("LK8", "Elmstead", "medium", "low", 30), ("LK9", "Saltmarsh", "high", "high", 88)]
STREETS = ["Mill Lane", "Station Road", "Orchard Way", "Church Street", "Meadow Close", "Harbour Row", "Willow Drive", "King's Walk"]
MAKES = [("Arden", ["Sprite", "Tourer", "Vista", "Ridge"]), ("Belmont", ["One", "Coupe", "Estate", "Trail"]),
         ("Corvan", ["Mini", "City", "Grand", "Volt"]), ("Dalesman", ["Pioneer", "Ranger", "Summit", "Scout"]),
         ("Everly", ["Lark", "Swift", "Heron", "Kite"]), ("Fenwick", ["Bolt", "Spark", "Arc", "Pulse"])]
BODIES = ["hatchback", "saloon", "estate", "suv"]
FUELS = ["petrol", "diesel", "hybrid", "electric"]
PRODUCTS = [("MOT-COMP", "Motor Comprehensive", "motor", "comprehensive", "2015-04-01"),
            ("MOT-TPFT", "Motor Third Party, Fire and Theft", "motor", "third_party_fire_theft", "2015-04-01"),
            ("HOM-BC", "Home Buildings and Contents", "home", "buildings_and_contents", "2017-02-01"),
            ("HOM-B", "Home Buildings", "home", "buildings", "2017-02-01"),
            ("HOM-C", "Home Contents", "home", "contents", "2018-06-01")]
LINE = {p[0]: p[2] for p in PRODUCTS}
PERILS = {"MOT-COMP": ["accident", "fire", "theft", "windscreen", "third_party"], "MOT-TPFT": ["fire", "theft", "third_party"],
          "HOM-BC": ["fire", "storm", "flood", "escape_of_water", "theft", "accidental_damage"],
          "HOM-B": ["fire", "storm", "flood", "escape_of_water"], "HOM-C": ["fire", "escape_of_water", "theft", "accidental_damage"]}
CLAIM_PERILS = {"MOT-COMP": ["accident"] * 5 + ["windscreen"] * 3 + ["theft", "third_party"], "MOT-TPFT": ["third_party"] * 3 + ["theft", "fire"],
                "HOM-BC": ["escape_of_water"] * 3 + ["theft", "accidental_damage", "accidental_damage", "fire"],
                "HOM-B": ["escape_of_water", "escape_of_water", "fire"], "HOM-C": ["theft", "accidental_damage", "escape_of_water"]}
COST = {"accident": (1500, 9000), "windscreen": (150, 600), "theft": (900, 9000), "third_party": (2000, 16000), "fire": (2500, 20000),
        "storm": (1200, 9000), "flood": (4000, 22000), "escape_of_water": (1500, 9000), "accidental_damage": (250, 2000)}
COST_PENCE = 28  # keeps the claims of this small book in proportion to its premium
NOTES = {"accident": ["rear-ended at a roundabout near {d}", "hit a parked car while reversing", "collision at a junction near {d}, third party admits fault",
                      "side swipe on the bypass, both drivers stopped"],
         "windscreen": ["stone chip on the motorway spread across the screen", "windscreen cracked by falling branch"],
         "theft": ["vehicle taken from driveway overnight in {d}", "items stolen after a break-in", "bike stolen from the garage"],
         "third_party": ["policyholder hit the back of a third party vehicle in traffic", "third party cyclist clipped while turning"],
         "fire": ["kitchen fire spread to the dining room", "engine fire on the hard shoulder"],
         "storm": ["roof tiles lifted in high winds in {d}", "fence and shed flattened by the storm"],
         "flood": ["ground floor flooded when the river burst its banks in {d}", "surface water entered the hallway and lounge"],
         "escape_of_water": ["burst pipe under the bathroom floor", "washing machine hose split and leaked through the ceiling"],
         "accidental_damage": ["laptop dropped down the stairs", "paint spilled on the lounge carpet", "television knocked off its stand"]}
INJURIES = ["whiplash, soft tissue injury to the neck", "bruised ribs, treated at a minor injuries unit", "wrist sprain, two physiotherapy sessions"]
BROKERS = [("BRK-001", "Northgate Cover Partners", "0.125", "active", "2018-03-01", "northgate_csv"),
           ("BRK-002", "Harbourside Insurance Brokers", "0.150", "active", "2019-07-15", "harbourside_xlsx"),
           ("BRK-003", "Fernlea Insurance Services", "0.100", "active", "2021-01-11", "none"),
           ("BRK-004", "Kestrel Point Brokers", "0.120", "suspended", "2016-05-20", "none")]
RATE = {b[0]: int(round(float(b[2]) * 1000)) for b in BROKERS}  # per mille
SITES = ["CompareLake", "QuoteHarbour"]
GL = [("1000", "Bank", "asset", ""), ("1100", "Premium receivable", "asset", ""), ("2300", "Claims reserves", "liability", ""),
      ("4000", "Gross written premium", "income", "written_premium"), ("4100", "Reinsurance premium ceded", "expense", ""),
      ("5000", "Claims paid", "expense", ""), ("5100", "Reinsurance recoveries", "income", ""), ("6000", "Broker commission", "expense", ""),
      ("6100", "Operating expenses", "expense", "")]
REG_LETTERS = "ABCDEFGHJKLMNPRSTUVWXY"
NG_TYPE = {"new_business": "NB", "mid_term_adjustment": "MTA", "cancellation": "CAN", "renewal": "REN"}
HB_TYPE = {"new_business": "New Business", "mid_term_adjustment": "Adjustment", "cancellation": "Cancellation", "renewal": "Renewal"}


def money(p: int) -> str:
    """Pence to a pounds string with two decimals."""
    sign = "-" if p < 0 else ""
    p = abs(p)
    return f"{sign}{p // 100}.{p % 100:02d}"


def landed(domain: str, system: str, table: str, day: date, filename: str, hour: int = 6) -> str:
    return f"landing/{domain}/{system}/{table}/y_{day:%Y}/m_{day:%m}/d_{day:%d}/h_{hour:02d}/{filename}"


def ts(d: date, h: int, m: int = 0, s: int = 0) -> str:
    return datetime(d.year, d.month, d.day, h, m, s).isoformat()


def reg(n: int) -> str:
    """A unique synthetic registration on the ZZ memory tag, which is never issued."""
    a, b = divmod(n, 70)
    l1, rest = divmod(a, len(REG_LETTERS) ** 2)
    l2, l3 = divmod(rest, len(REG_LETTERS))
    return f"ZZ{b + 10:02d} {REG_LETTERS[l1 % len(REG_LETTERS)]}{REG_LETTERS[l2]}{REG_LETTERS[l3]}"


def month_end(d: date) -> date:
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def ipt(amount_p: int) -> int:
    """Insurance premium tax at 12%, contained in a gross amount."""
    return int(round(amount_p * 12 / 112))


class Writer:
    def __init__(self, root: str):
        self.root = root
        self.files: list[str] = []

    def path(self, rel: str) -> str:
        p = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        self.files.append(rel)
        return p

    def csv(self, rel: str, header: list[str], rows) -> None:
        with open(self.path(rel), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)

    def text(self, rel: str, body: str) -> None:
        with open(self.path(rel), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(body)

    def jsonl(self, rel: str, recs) -> None:
        self.text(rel, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))


DIM_DATE_COLUMNS = ("date_key full_date year month day day_of_week day_of_year day_name day_abbrev month_name "
                    "month_abbrev quarter year_quarter year_month iso_year iso_week iso_weekday is_weekend "
                    "is_business_day is_holiday holiday_name is_month_start is_month_end is_quarter_start "
                    "is_quarter_end is_year_start is_year_end fiscal_year fiscal_quarter fiscal_month "
                    "fiscal_year_quarter").split()


def _write_dim_date_seed(out: str) -> None:
    """The header-only file gold_dim_date loads before its generator fills it. On a platform
    the orchestrator's seed step writes it; a local run (the demo refresh) needs it landed here."""
    folder = os.path.join(out, "landing", "reference", "internal", "dim_date_seed")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "dim_date_seed.csv"), "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerow(DIM_DATE_COLUMNS)


def generate(scale: str, out: str, seed: int, days: int | None = None) -> dict:
    cfg = dict(SCALES[scale], **({"days": days} if days else {}))
    if cfg["days"] < MIN_DAYS:
        raise ValueError(f"at least {MIN_DAYS} days: reserves need three month ends and one bordereau lands a month late")
    rng = random.Random(seed)
    W = Writer(out)
    DAYS = [END - timedelta(days=cfg["days"] - 1 - i) for i in range(cfg["days"])]
    START = DAYS[0]
    MONTH_ENDS = sorted({month_end(d) for d in DAYS if month_end(d) <= END})
    MONTHS = [f"{m:%Y-%m}" for m in MONTH_ENDS if date(m.year, m.month, 1) >= START]
    planted: dict = {}
    manifest = {"synthetic": True, "label": "LakeCover, a fictional insurer. All data is synthetic.", "seed": seed, "scale": scale,
                "days": cfg["days"], "window": [START.isoformat(), END.isoformat()]}

    def L(day: date) -> date:  # the landing day: history before the window lands in the first file
        return max(day, START)

    # ------------------------------------------------------------------ reference: vehicle register (full reload weekly)
    models = []
    for mi, (make, names) in enumerate(MAKES):
        for ni, name in enumerate(names):
            k = len(models)
            models.append([f"VM-{k + 1:03d}", make, name, str(min(50, 4 + mi * 7 + ni * 3)), BODIES[(mi + ni) % 4], FUELS[(mi * 2 + ni) % 4]])
    withdrawn_model, withdrawn_from = models[-1][0], DAYS[35]
    reload_days = [d for i, d in enumerate(DAYS) if i % 7 == 0]
    for d in reload_days:
        rows = [m for m in models if not (m[0] == withdrawn_model and d >= withdrawn_from)]
        W.csv(landed("reference", "vehicle_register", "vehicle_model", d, f"vehicle_register_{d.isoformat()}.csv", 2),
              ["vehicle_model_code", "make", "model", "insurance_group", "body_type", "fuel"], rows)
    live_models = [m[0] for m in models[:-1]]
    # postcode risk: full reload on the first day of each month
    for d in [x for x in DAYS if x.day == 1 or x == START]:
        W.csv(landed("reference", "postcode_risk", "postcode_risk", d, f"postcode_risk_{d.isoformat()}.csv", 2),
              ["postcode_district", "town", "flood_risk", "theft_risk", "risk_score"], [list(x[:4]) + [str(x[4])] for x in DISTRICTS])
    # weather: named storms, a flood and a freeze, published on their first day
    weather = []
    for k, (etype, name, sev, dist, frac, length) in enumerate([("storm", "Storm Aldous", "amber", ["LK3", "LK6", "LK9"], 0.25, 2),
                                                                ("flood", "", "red", ["LK3", "LK9"], 0.45, 3),
                                                                ("storm", "Storm Brannagh", "yellow", ["LK1", "LK5", "LK6", "LK8"], 0.7, 1),
                                                                ("freeze", "", "yellow", ["LK2", "LK7"], 0.9, 4)]):
        s = DAYS[int(frac * (len(DAYS) - 6))]
        weather.append(dict(event_id=f"WX-{s:%Y%m%d}-{k + 1:02d}", event_type=etype, event_name=name, start_date=s.isoformat(),
                            end_date=(s + timedelta(days=length - 1)).isoformat(), severity=sev, affected_districts=dist))
    for e in weather:
        d = date.fromisoformat(e["start_date"])
        W.text(landed("reference", "weather", "weather_event", d, f"weather_events_{d.isoformat()}.json", 7),
               json.dumps([e], ensure_ascii=False, indent=1) + "\n")
    storm_windows = [(e, date.fromisoformat(e["start_date"]), date.fromisoformat(e["end_date"])) for e in weather if e["event_type"] in ("storm", "flood")]

    # ------------------------------------------------------------------ distribution: brokers; policy: products
    W.csv(landed("distribution", "broker_portal", "broker", START, "brokers.csv", 5),
          ["broker_id", "broker_name", "commission_rate", "status", "appointed_date", "bordereau_layout"], [list(b) for b in BROKERS])
    W.csv(landed("policy", "policy_admin", "product", START, "products.csv", 5),
          ["product_code", "product_name", "line", "cover_type", "launched_date"], [list(p) for p in PRODUCTS])

    # ------------------------------------------------------------------ policyholders
    N = cfg["policyholders"]
    people = []
    for i in range(N):
        dk = rng.randrange(len(DISTRICTS))
        dob = date(1950, 1, 1) + timedelta(days=rng.randrange(0, 20000))
        if dob > date(START.year - 18, START.month, 1):
            dob = date(START.year - 19, dob.month, min(dob.day, 28))
        people.append(dict(id=f"PH-{i + 1:06d}", name=f"{FIRST[i % len(FIRST)]} {LAST[(i * 7) % len(LAST)]}", dob=dob,
                           email=f"policyholder{i + 1:06d}@example.test", phone=f"07700 900{i % 1000:03d}",
                           licence=f"LKCVR{(i * 7919) % 1000000:06d}Z9", district=DISTRICTS[dk][0], town=DISTRICTS[dk][1],
                           postcode=f"{DISTRICTS[dk][0]} {i % 9 + 1}{chr(65 + i % 26)}{chr(65 + (i * 3) % 26)}",
                           street=f"{1 + i % 120} {STREETS[i % len(STREETS)]}", quote_only=rng.random() < 0.15, since=None, events=[]))
    # ------------------------------------------------------------------ policies
    pol_n = veh_n = cov_n = prop_n = prm_n = reg_n = 0
    policies, txns = [], []

    def new_reg():
        nonlocal reg_n
        reg_n += 1
        return reg(reg_n * 37 + 11)

    def premium_for(product):
        return rng.randrange(45000, 140000, 100) if LINE[product] == "motor" else rng.randrange(18000, 60000, 100)

    def add_covers(pol, ver):
        nonlocal cov_n
        for peril in PERILS[pol["product"]]:
            cov_n += 1
            if pol["line"] == "motor":
                si = {"windscreen": 150000, "third_party": 2000000000}.get(peril, pol["vehicle_value"])
                ex = {"windscreen": 9500}.get(peril, 25000)
            else:
                si = pol["contents_value"] if peril in ("theft", "accidental_damage") or pol["product"] == "HOM-C" else pol["rebuild_value"]
                ex = {"escape_of_water": 50000}.get(peril, 25000)
            ver["covers"].append([f"CVR-{cov_n:07d}", pol["id"], ver["no"], peril, si, ex])

    def add_version(pol, vf, vt, reason, premium_p, recorded):
        ver = dict(no=len(pol["versions"]) + 1, vf=vf, vt=vt, reason=reason, premium=premium_p, excess=25000 if pol["line"] == "motor" else 35000,
                   recorded=recorded, covers=[])
        pol["versions"].append(ver)
        add_covers(pol, ver)
        return ver

    def add_vehicle(pol, ver, registration, vf, vt, model=None, year=None):
        nonlocal veh_n
        veh_n += 1
        pol["vehicles"].append(dict(id=f"VEH-{veh_n:07d}", version=ver["no"], reg=registration, model=model or rng.choice(live_models),
                                    year=year or rng.randrange(2009, 2026), vf=vf, vt=vt, recorded=ver["recorded"]))

    def add_txn(pol, version, ttype, eff, amount_p, posted):
        nonlocal prm_n
        prm_n += 1
        t = dict(id=f"PRM-{prm_n:07d}", policy=pol["id"], version=version, type=ttype, eff=eff, amount=amount_p, ipt=ipt(amount_p), posted=posted)
        txns.append(t)
        pol["txns"].append(t)
        return t

    def new_policy(person, product, inception, channel, broker, quote_id, sale_day, renewal_of="", template=None, premium_p=None):
        nonlocal pol_n, prop_n
        pol_n += 1
        pol = dict(id=f"POL-{pol_n:07d}", ph=person["id"], person=person, product=product, line=LINE[product], channel=channel, broker=broker,
                   quote_id=quote_id, inception=inception, expiry=inception + timedelta(days=364), status=[(sale_day, "live", None)],
                   renewal_of=renewal_of, versions=[], vehicles=[], prop=None, txns=[], sale_day=sale_day, device=None,
                   vehicle_value=rng.randrange(400000, 3500000, 10000), rebuild_value=rng.randrange(15000000, 45000000, 100000),
                   contents_value=rng.randrange(2000000, 6000000, 50000), claims=[])
        if template:
            for k in ("vehicle_value", "rebuild_value", "contents_value", "device"):
                pol[k] = template[k]
        v1 = add_version(pol, inception, pol["expiry"], "new_business", premium_p or premium_for(product), sale_day)
        if pol["line"] == "motor":
            if template and template["vehicles"]:
                tv = template["vehicles"][-1]
                add_vehicle(pol, v1, tv["reg"], inception, pol["expiry"], tv["model"], tv["year"])
            else:
                add_vehicle(pol, v1, new_reg(), inception, pol["expiry"])
                if rng.random() < 0.3:
                    pol["device"] = f"DEV-{pol_n:06d}"
        else:
            prop_n += 1
            pol["prop"] = [f"PRP-{prop_n:06d}", pol["id"], person["street"], person["postcode"], rng.choice(["house", "flat", "bungalow"]),
                           str(rng.randrange(1890, 2024)), pol["rebuild_value"]]
        add_txn(pol, 1, "renewal" if renewal_of else "new_business", inception, v1["premium"], sale_day)
        policies.append(pol)
        person["policies"] = person.get("policies", []) + [pol]
        return pol

    def pick_channel():
        r = rng.random()
        if r < 0.45:
            return "direct", ""
        if r < 0.8:
            return "broker", rng.choice(["BRK-001", "BRK-001", "BRK-002", "BRK-002", "BRK-003"])
        return "comparison", ""

    quote_n = 0
    quotes = []  # dicts

    def next_quote_id():
        nonlocal quote_n
        quote_n += 1
        return f"QTE-{quote_n:07d}"

    window_sales = []
    for p in people:
        if p["quote_only"]:
            continue
        lines = ["motor" if rng.random() < 0.65 else "home"]
        if rng.random() < 0.2:
            lines.append("home" if lines[0] == "motor" else "motor")
        for ln in lines:
            product = (rng.choice(["MOT-COMP"] * 4 + ["MOT-TPFT"]) if ln == "motor" else rng.choice(["HOM-BC", "HOM-BC", "HOM-BC", "HOM-B", "HOM-C"]))
            channel, broker = pick_channel()
            offset = rng.randrange(-360, (END - START).days - 4)
            sale = START + timedelta(days=offset)
            if sale >= START:
                qid = next_quote_id()
                inception = min(sale + timedelta(days=rng.randrange(0, 15)), END)
                pol = new_policy(p, product, inception, channel, broker, qid, sale)
                window_sales.append(pol)
                quotes.append(dict(id=qid, person=p, product=product, channel=channel, broker=broker, day=sale, converted=pol["id"]))
            else:
                pol = new_policy(p, product, sale, channel, broker, "", sale)
    for p in people:
        firsts = [pol["sale_day"] for pol in p.get("policies", [])]
        p["since"] = min(firsts) if firsts else None

    # Mid-term changes (motor) and cancellations, avoiding the policies the planted cases need.
    reserved = set()
    motor_pre = [pol for pol in policies if pol["line"] == "motor" and pol["inception"] < START - timedelta(days=40) and pol["expiry"] > END + timedelta(days=30)]
    lapse_pol = motor_pre[0]
    double_a = motor_pre[1]
    reserved |= {lapse_pol["id"], double_a["id"]}
    cancel_edge = next(pol for pol in policies if pol["line"] == "home" and pol["inception"] < START - timedelta(days=30) and pol["expiry"] > END + timedelta(days=30))
    reserved.add(cancel_edge["id"])
    for pol in list(policies):
        if pol["id"] in reserved or pol["line"] != "motor" or rng.random() >= 0.2:
            continue
        lo, hi = max(pol["inception"] + timedelta(days=20), START - timedelta(days=200)), min(pol["expiry"], END) - timedelta(days=5)
        if hi <= lo:
            continue
        d = lo + timedelta(days=rng.randrange(0, (hi - lo).days))
        old = pol["versions"][-1]
        reason = rng.choice(["add_driver", "change_vehicle"])
        newp = int(round(old["premium"] * (1 + (rng.uniform(0.05, 0.25) if reason == "add_driver" else rng.uniform(-0.1, 0.15))) / 100)) * 100
        old["vt"] = d - timedelta(days=1)
        pol["vehicles"][-1]["vt"] = old["vt"]
        ver = add_version(pol, d, pol["expiry"], reason, newp, d)
        if reason == "change_vehicle":
            add_vehicle(pol, ver, new_reg(), d, pol["expiry"])
        else:
            tv = pol["vehicles"][-1]
            add_vehicle(pol, ver, tv["reg"], d, pol["expiry"], tv["model"], tv["year"])
        add_txn(pol, ver["no"], "mid_term_adjustment", d, int(round((newp - old["premium"]) * ((pol["expiry"] - d).days + 1) / 365)), d)
        reserved.add(pol["id"])

    def cancel(pol, c):
        ver = pol["versions"][-1]
        ver["vt"] = c
        for v in pol["vehicles"]:
            if v["version"] == ver["no"]:
                v["vt"] = c
        pol["status"].append((c, "cancelled", c))
        add_txn(pol, ver["no"], "cancellation", c, -int(round(ver["premium"] * (pol["expiry"] - c).days / 365)), c)
        pol["cancelled"] = c

    cancel_day = DAYS[len(DAYS) // 2]
    cancel(cancel_edge, cancel_day)
    for pol in list(policies):
        if pol["id"] in reserved or rng.random() >= 0.04:
            continue
        lo = max(pol["inception"] + timedelta(days=10), START)
        hi = min(pol["expiry"], END) - timedelta(days=2)
        if hi > lo:
            cancel(pol, lo + timedelta(days=rng.randrange(0, (hi - lo).days)))
            reserved.add(pol["id"])

    # Planted 2's setting: a lapse for non-payment leaves a five-day gap between versions, then cover is reinstated.
    gap_start = DAYS[20]
    v1 = lapse_pol["versions"][0]
    v1["vt"] = gap_start - timedelta(days=1)
    lapse_pol["vehicles"][0]["vt"] = v1["vt"]
    v2 = add_version(lapse_pol, gap_start + timedelta(days=5), lapse_pol["expiry"], "reinstatement", v1["premium"], gap_start + timedelta(days=5))
    tv = lapse_pol["vehicles"][0]
    add_vehicle(lapse_pol, v2, tv["reg"], v2["vf"], v2["vt"], tv["model"], tv["year"])

    # Planted 4: the same registration on a second policy (another policyholder) on overlapping dates.
    double_person = next(p for p in people if not p["quote_only"] and p is not double_a["person"] and all(x["line"] != "motor" for x in p.get("policies", [])))
    dbl_sale = DAYS[30]
    qid = next_quote_id()
    double_b = new_policy(double_person, "MOT-COMP", dbl_sale + timedelta(days=2), "direct", "", qid, dbl_sale)
    double_b["vehicles"][0].update(reg=double_a["vehicles"][-1]["reg"], model=double_a["vehicles"][-1]["model"], year=double_a["vehicles"][-1]["year"])
    double_b["device"] = None
    quotes.append(dict(id=qid, person=double_person, product="MOT-COMP", channel="direct", broker="", day=dbl_sale, converted=double_b["id"]))
    window_sales.append(double_b)
    reserved.add(double_b["id"])

    # Renewals: every policy whose renewal falls due by END + 21 days is invited 21 days before.
    renewals, ren_n = [], 0
    for pol in list(policies):
        due = pol["expiry"] + timedelta(days=1)
        if pol.get("cancelled") or not (START <= due <= END + timedelta(days=21)) or due - timedelta(days=21) > END:
            continue
        ren_n += 1
        prev = pol["versions"][-1]["premium"]
        offered = int(round(prev * (1 + rng.uniform(-0.05, 0.18)) / 100)) * 100
        r = dict(id=f"RNW-{ren_n:06d}", policy=pol, due=due, prev=prev, offered=offered, invited=L(due - timedelta(days=21)), outcome="pending",
                 new=None, decided=None)
        if due <= END:
            r["decided"] = max(r["invited"], due - timedelta(days=rng.randrange(1, 10)))
            if rng.random() < 0.75:
                r["outcome"] = "renewed"
                newpol = new_policy(pol["person"], pol["product"], due, pol["channel"], pol["broker"], "", r["decided"], renewal_of=pol["id"],
                                    template=pol, premium_p=offered)
                r["new"] = newpol
                pol["status"].append((r["decided"], "renewed", None))
            else:
                r["outcome"] = "lapsed"
                pol["status"].append((due, "expired", None))
        renewals.append(r)

    # ------------------------------------------------------------------ quotes (stream), clicks, submissions
    quote_people = [p for p in people if p["quote_only"]]
    for p in quote_people:
        for _ in range(rng.randrange(1, 4)):
            channel, broker = pick_channel()
            day = DAYS[rng.randrange(0, len(DAYS))]
            quotes.append(dict(id=next_quote_id(), person=p, product=rng.choice(["MOT-COMP", "MOT-COMP", "MOT-TPFT", "HOM-BC"]), channel=channel,
                               broker=broker, day=day, converted=None))
    for p in rng.sample([p for p in people if not p["quote_only"]], k=min(len(people) // 3, 400 * max(1, N // 2000))):
        channel, broker = pick_channel()
        quotes.append(dict(id=next_quote_id(), person=p, product=rng.choice(["MOT-COMP", "HOM-BC", "MOT-TPFT"]), channel=channel, broker=broker,
                           day=DAYS[rng.randrange(0, len(DAYS))], converted=None))
    for p in quote_people:
        p["since"] = min(q["day"] for q in quotes if q["person"] is p)
    pol_index = {pol["id"]: pol for pol in policies}
    young_quote = next(q for q in quotes if q["converted"] is None and LINE[q["product"]] == "motor")
    by_day = defaultdict(list)
    for q in quotes:
        q["hour"] = rng.randrange(7, 22)
        q["minute"] = rng.randrange(0, 60)
        p = q["person"]
        drivers = []
        if LINE[q["product"]] == "motor":
            drivers.append({"driver_no": 1, "date_of_birth": p["dob"].isoformat(), "licence_years": max(1, min(40, (q["day"] - p["dob"]).days // 365 - 17)),
                            "convictions": ([{"code": rng.choice(["SP30", "CU80", "IN10"]), "date": (q["day"] - timedelta(days=rng.randrange(200, 1400))).isoformat()}]
                                            if rng.random() < 0.1 else [])})
            if rng.random() < 0.3 or q is young_quote:
                age = 15 if q is young_quote else rng.randrange(17, 75)
                dob2 = date(q["day"].year - age - 1, (q["day"].month % 12) + 1, 10)
                if q is young_quote:
                    dob2 = date(q["day"].year - 15, 1, 15) if q["day"].month > 1 else date(q["day"].year - 16, 6, 15)
                drivers.append({"driver_no": 2, "date_of_birth": dob2.isoformat(), "licence_years": max(0, age - 17), "convictions": []})
        conv = pol_index.get(q["converted"]) if q["converted"] else None
        q["premium"] = conv["versions"][0]["premium"] if conv else premium_for(q["product"])
        q["reg"] = (conv["vehicles"][0]["reg"] if conv and conv["vehicles"] else new_reg()) if LINE[q["product"]] == "motor" else ""
        q["drivers"] = drivers
        by_day[q["day"]].append(q)
    for d in DAYS:
        recs = []
        for q in sorted(by_day[d], key=lambda x: (x["hour"], x["minute"], x["id"])):
            recs.append({"quote_id": q["id"], "policyholder_id": q["person"]["id"], "channel": q["channel"], "broker_id": q["broker"] or None,
                         "product_code": q["product"], "quoted_ts": ts(d, q["hour"], q["minute"]), "annual_premium": money(q["premium"]),
                         "vehicle_reg": q["reg"] or None, "postcode": q["person"]["postcode"], "drivers": q["drivers"],
                         "rating_factors": {"vehicle_group": rng.randrange(5, 45) if q["reg"] else None,
                                            "postcode_risk": next(x[4] for x in DISTRICTS if x[0] == q["person"]["district"]),
                                            "ncd_years": rng.randrange(0, 10), "voluntary_excess": rng.choice([0, 100, 250])}})
        if recs:
            W.jsonl(landed("policy", "quote_engine", "quote", d, f"quotes_{d.isoformat()}.jsonl", 23), recs)
    clicks = defaultdict(list)
    click_n = 0
    for q in quotes:
        if q["channel"] == "comparison":
            click_n += 1
            clicks[(q["day"], SITES[click_n % 2])].append([f"CLK-{click_n:07d}", SITES[click_n % 2], ts(q["day"], q["hour"], max(0, q["minute"] - 1)),
                                                           q["product"], q["id"], q["person"]["district"], money(rng.choice([150, 210, 275]))])
    for i, d in enumerate(DAYS):
        for _ in range(rng.randrange(0, 3)):  # click-throughs that never became a quote
            click_n += 1
            clicks[(d, SITES[click_n % 2])].append([f"CLK-{click_n:07d}", SITES[click_n % 2], ts(d, rng.randrange(8, 22), rng.randrange(0, 60)),
                                                    rng.choice(["MOT-COMP", "HOM-BC"]), "", rng.choice(DISTRICTS)[0], money(rng.choice([150, 210, 275]))])
    for (d, site), rows in sorted(clicks.items()):
        W.csv(landed("distribution", "comparison_sites", "comparison_click", d + timedelta(days=1) if d < END else d,
                     f"{site.lower()}_{d.isoformat()}.csv", 3),
              ["click_id", "site_name", "click_ts", "product_code", "quote_id", "postcode_district", "cost_per_click"], sorted(rows))
    subs = defaultdict(list)
    sub_n = 0
    for q in sorted(quotes, key=lambda x: x["id"]):
        if q["channel"] == "broker":
            sub_n += 1
            outcome = "bound" if q["converted"] else ("declined" if sub_n % 9 == 0 else "quoted")
            subs[q["day"]].append([f"SUB-{sub_n:06d}", q["broker"], q["id"], q["product"], ts(q["day"], q["hour"], q["minute"]), outcome, q["converted"] or ""])
    for d in sorted(subs):
        W.csv(landed("distribution", "broker_portal", "submission", d, f"submissions_{d.isoformat()}.csv", 22),
              ["submission_id", "broker_id", "quote_id", "product_code", "submitted_ts", "outcome", "policy_id"], subs[d])

    # ------------------------------------------------------------------ CRM extracts
    mover = next(p for p in people if not p["quote_only"] and p.get("policies") and p["since"] < START)
    move_day = DAYS[40]
    newd = next(x for x in DISTRICTS if x[0] != mover["district"])
    mover["new"] = dict(district=newd[0], town=newd[1], postcode=f"{newd[0]} 4ZZ", street="8 Harbour Row")
    erase_quote_only = next(p for p in quote_people)
    erase_quote_day = DAYS[-12]
    past = next(p for p in people if len(p.get("policies", [])) == 1 and all(r["outcome"] == "lapsed" for r in renewals if r["policy"]["person"] is p)
                and any(r["outcome"] == "lapsed" for r in renewals if r["policy"]["person"] is p) and p is not mover)
    past_lapse = max(r["due"] for r in renewals if r["policy"]["person"] is past)
    past_erase_day = min(END, past_lapse + timedelta(days=5))
    ph_rows, addr_rows, cons_rows = defaultdict(list), defaultdict(list), defaultdict(list)
    adr_n = cns_n = 0

    def ph_row(p, d, status, town=None, postcode=None, hour=7):
        return [p["id"], p["name"], p["dob"].isoformat(), p["email"], p["phone"], p["licence"], town or p["town"], postcode or p["postcode"], status,
                p["since"].isoformat(), ts(d, hour)]

    for p in people:
        first = L(p["since"])
        status = "quote_only" if p["quote_only"] else "active"
        ph_rows[first].append(ph_row(p, first, status))
        adr_n += 1
        p["adr"] = f"ADR-{adr_n:06d}"
        addr_rows[first].append([p["adr"], p["id"], p["street"], p["town"], p["postcode"], p["since"].isoformat(), "", ts(first, 7)])
        for purpose in ("marketing", "telematics", "third_party_sharing"):
            if purpose == "telematics" and not any(pol.get("device") for pol in p.get("policies", [])):
                continue
            cns_n += 1
            cons_rows[first].append([f"CNS-{cns_n:06d}", p["id"], purpose, "true" if (purpose == "telematics" or rng.random() < 0.4) else "false", ts(first, 7, 5)])
    nw = mover["new"]
    ph_rows[move_day].append(ph_row(mover, move_day, "active", nw["town"], nw["postcode"]))
    addr_rows[move_day].append([mover["adr"], mover["id"], mover["street"], mover["town"], mover["postcode"], mover["since"].isoformat(),
                                (move_day - timedelta(days=1)).isoformat(), ts(move_day, 7)])
    adr_n += 1
    addr_rows[move_day].append([f"ADR-{adr_n:06d}", mover["id"], nw["street"], nw["town"], nw["postcode"], move_day.isoformat(), "", ts(move_day, 7)])
    ph_rows[erase_quote_day].append(ph_row(erase_quote_only, erase_quote_day, "erasure_requested", hour=9))
    ph_rows[L(past_lapse)].append(ph_row(past, L(past_lapse), "lapsed", hour=8))
    ph_rows[past_erase_day].append(ph_row(past, past_erase_day, "erasure_requested", hour=9))
    # complaints
    cmp_rows = defaultdict(list)
    complaints = []
    holders = [p for p in people if p.get("policies")]
    for k in range(max(6, N // 15)):
        p = holders[(k * 13) % len(holders)]
        rec = DAYS[rng.randrange(0, len(DAYS) - 5)]
        dur = rng.choice([5, 12, 20, 30, 41, 50, 55, 60, 70, 84])
        resolved = rec + timedelta(days=dur) if rec + timedelta(days=dur) <= END else None
        if k == 0:
            rec, resolved = DAYS[4], None  # planted 11: nobody has answered it, and the 8 weeks are long gone
        c = dict(id=f"CMP-{k + 1:06d}", p=p, policy=p["policies"][0]["id"], received=rec, resolved=resolved,
                 category=rng.choice(["claims_handling", "pricing", "service", "cancellation"]), outcome=rng.choice(["upheld", "not_upheld"]))
        complaints.append(c)
        cmp_rows[rec].append([c["id"], p["id"], c["policy"], rec.isoformat(), c["category"], "open", "", "", ts(rec, 16)])
        if resolved:
            cmp_rows[resolved].append([c["id"], p["id"], c["policy"], rec.isoformat(), c["category"], "resolved", resolved.isoformat(), c["outcome"], ts(resolved, 16)])
    for d in DAYS:
        if ph_rows[d]:
            W.csv(landed("customer", "crm", "policyholder", d, f"policyholder_{d.isoformat()}.csv"),
                  ["policyholder_id", "full_name", "date_of_birth", "email", "phone", "licence_number", "town", "postcode", "status", "customer_since", "updated_at"], ph_rows[d])
        if addr_rows[d]:
            W.csv(landed("customer", "crm", "address", d, f"address_{d.isoformat()}.csv"),
                  ["address_id", "policyholder_id", "address_line1", "town", "postcode", "valid_from", "valid_to", "updated_at"], addr_rows[d])
        if cons_rows[d]:
            W.csv(landed("customer", "crm", "consent", d, f"consent_{d.isoformat()}.csv"),
                  ["consent_id", "policyholder_id", "purpose", "granted", "recorded_at"], cons_rows[d])
        if cmp_rows[d]:
            W.csv(landed("customer", "crm", "complaint", d, f"complaint_{d.isoformat()}.csv"),
                  ["complaint_id", "policyholder_id", "policy_id", "received_date", "category", "status", "resolved_date", "outcome", "updated_at"], cmp_rows[d])

    # ------------------------------------------------------------------ claims
    def live_version(pol, d):
        return next((v for v in pol["versions"] if v["vf"] <= d <= v["vt"]), None)

    clm_n = pay_n = pty_n = rec_n = 0
    claims = []

    def new_claim(pol, loss, reported, peril, district=None, note=None, estimate=None):
        nonlocal clm_n
        clm_n += 1
        lo, hi = COST[peril]
        c = dict(id=f"CLM-{clm_n:06d}", pol=pol, loss=loss, reported=reported, peril=peril, district=district or pol["person"]["district"],
                 note=note or rng.choice(NOTES[peril]).format(d=district or pol["person"]["district"]),
                 fault=(rng.choice(["fault", "non_fault", "non_fault", "split"]) if peril in ("accident", "third_party") else ("" if pol["line"] == "home" else "non_fault")),
                 injury=peril in ("accident", "third_party") and rng.random() < 0.25, estimate=estimate or rng.randrange(lo, hi) * COST_PENCE,
                 payments=[], events=[(reported, "open", None, loss)], closed=None, reopened=None, extra_estimate=0, parties=[])
        v = live_version(pol, loss)
        if v and estimate is None:  # a claim never costs more than 80% of the sum insured for its peril
            si = max((cv[4] for cv in v["covers"] if cv[3] == peril), default=None)
            if si:
                c["estimate"] = min(c["estimate"], int(si * 0.8) // 100 * 100)
        pol["claims"].append(c)
        claims.append(c)
        return c

    eligible = [pol for pol in policies if pol["id"] not in {lapse_pol["id"], double_a["id"], double_b["id"]}]
    target = cfg["claims"]
    tries = 0
    while len(claims) < target and tries < target * 50:
        tries += 1
        pol = rng.choice(eligible)
        loss = START - timedelta(days=60) + timedelta(days=rng.randrange(0, (END - START).days + 57))
        if not live_version(pol, loss):
            continue
        reported = loss + timedelta(days=rng.randrange(0, 8))
        if reported > END:
            continue
        new_claim(pol, loss, reported, rng.choice(CLAIM_PERILS[pol["product"]]))
    # storm and flood claims in the affected districts during each event
    home_by_district = defaultdict(list)
    for pol in policies:
        if pol["product"] in ("HOM-BC", "HOM-B") and pol["id"] != cancel_edge["id"]:
            home_by_district[pol["person"]["district"]].append(pol)
    for e, s, t in storm_windows:
        for dist in e["affected_districts"]:
            cands = [pol for pol in home_by_district[dist] if live_version(pol, s)]
            for pol in cands[:max(1, len(cands) // 15)]:
                loss = s + timedelta(days=rng.randrange(0, (t - s).days + 1))
                if not live_version(pol, loss):
                    continue
                new_claim(pol, loss, min(END, loss + timedelta(days=rng.randrange(1, 5))), e["event_type"], dist)
    # Planted 1: a loss six days before the policy started.
    p1_pol = next(pol for pol in window_sales if pol["inception"] >= START + timedelta(days=10) and pol["inception"] <= END - timedelta(days=10)
                  and pol["id"] not in reserved and pol["line"] == "motor")
    p1 = new_claim(p1_pol, p1_pol["inception"] - timedelta(days=6), p1_pol["inception"] + timedelta(days=3), "accident")
    # Planted 2: a loss in the lapse gap, when no version of the policy covered it.
    p2 = new_claim(lapse_pol, gap_start + timedelta(days=2), gap_start + timedelta(days=6), "accident")
    # Valid edge case: reported after cancellation, for a loss while cover was live. Must pass.
    edge = new_claim(cancel_edge, cancel_day - timedelta(days=3), cancel_day + timedelta(days=4), "escape_of_water")
    # Planted 3: a windscreen payment larger than the windscreen sum insured (1,500.00).
    p3_pol = next(pol for pol in policies if pol["product"] == "MOT-COMP" and pol["id"] not in reserved and live_version(pol, DAYS[50]))
    p3 = new_claim(p3_pol, DAYS[50], DAYS[51], "windscreen", estimate=187500)
    # Planted 8: a registration typed into the handler's notes.
    p8_pol = next(pol for pol in policies if pol["product"] == "MOT-COMP" and pol["id"] not in reserved and pol is not p3_pol and live_version(pol, DAYS[60]))
    p8_reg = new_reg()
    p8 = new_claim(p8_pol, DAYS[60], DAYS[61], "accident", note=f"third party vehicle {p8_reg} drove off after hitting the policyholder at a junction")
    p8["fault"] = "non_fault"
    special = {p1["id"], p2["id"], edge["id"], p3["id"], p8["id"]}

    # lifecycle: payments, closing, one reopening and one correction
    for c in claims:
        if c["id"] in (p1["id"], p2["id"]):
            continue  # under review: no payment, open reserve
        n_pay = 1 if c["peril"] in ("windscreen", "accidental_damage") or c is p3 else rng.randrange(1, 4)
        # Paid over months, not weeks (2026-12-23): claims still open at a month end carry a real reserve,
        # so the paid-only loss ratio differs visibly from the agreed incurred one. Same draws, so every
        # planted problem stays where it was.
        first = c["reported"] + timedelta(days=rng.randrange(3, 15) * 2)
        if first > END:
            continue
        parts, left = [], c["estimate"]
        for k in range(n_pay):
            amt = left if k == n_pay - 1 else int(round(left * rng.uniform(0.3, 0.6)))
            parts.append(amt)
            left -= amt
        day = first
        for amt in parts:
            if day > END:
                break
            c["payments"].append((day, amt))
            day += timedelta(days=rng.randrange(5, 25) * 4)
        if len(c["payments"]) == n_pay and sum(a for _, a in c["payments"]) == c["estimate"]:
            close = c["payments"][-1][0] + timedelta(days=rng.randrange(0, 6))
            if close <= END:
                c["closed"] = close
                c["events"].append((close, "closed", close, c["loss"]))
    reopen = next(c for c in claims if c["closed"] and c["closed"] <= END - timedelta(days=25) and c["closed"] >= START
                  and c["id"] not in special and c["pol"]["line"] == "home")
    reopen_day = reopen["closed"] + timedelta(days=10)
    reopen["reopened"] = reopen_day
    reopen["extra_estimate"] = 85000
    reopen["events"].append((reopen_day, "reopened", reopen["closed"], reopen["loss"]))
    reopen["payments"].append((reopen_day + timedelta(days=6), 40000))
    corrected = next(c for c in claims if c["reported"] >= START + timedelta(days=5) and c["loss"] < c["reported"] - timedelta(days=2)
                     and c["id"] not in special and c is not reopen and c["reported"] + timedelta(days=3) <= END and (not c["closed"] or c["closed"] > c["reported"] + timedelta(days=3)))
    wrong_loss = c_loss = corrected["loss"]
    wrong_loss = corrected["loss"] + timedelta(days=1)
    corrected["events"][0] = (corrected["reported"], "open", None, wrong_loss)
    corrected["events"].insert(1, (corrected["reported"] + timedelta(days=3), "open", None, c_loss))
    corrected["events"].sort(key=lambda e: e[0])

    # Claims turned down or withdrawn: closed with nothing paid. Their own random stream, so the claims above never change.
    name_n, own = clm_n, random.Random(seed + 101)
    homes = [pol for pol in policies if pol["product"] in ("HOM-BC", "HOM-B") and pol["id"] != cancel_edge["id"] and not pol.get("cancelled")]
    storm, storm_start, storm_end = next((e, s, t) for e, s, t in storm_windows if e["event_type"] == "storm")
    refused = [("storm", "declined", "wear_and_tear"), ("storm", "declined", "no_storm_recorded"), ("storm", "withdrawn", "customer_withdrew"),
               ("escape_of_water", "declined", "wear_and_tear"), ("escape_of_water", "declined", "under_excess"), ("fire", "declined", ""),
               ("storm", "declined", "under_excess"), ("escape_of_water", "withdrawn", "customer_withdrew")]
    refusals = {}
    for k in range(max(8, target // 6)):
        peril, decision, reason = refused[k] if k < 8 else refused[:5][k % 5]
        in_storm = k == 0 or k == 1  # planted 10 is k == 1: turned down for no storm, on a storm day in a storm district
        for _ in range(4000):
            pol = own.choice(homes)
            loss = storm_start if in_storm else DAYS[own.randrange(2, len(DAYS) - 24)]
            calm = not any(s <= loss <= t and pol["person"]["district"] in e["affected_districts"] for e, s, t in storm_windows)
            if live_version(pol, loss) and not pol["claims"] and (pol["person"]["district"] in storm["affected_districts"] if in_storm else calm):
                break
        else:
            raise ValueError("no home policy is free for a refused claim; use a larger scale")
        if k == 6:
            reason = "no_storm_recorded"  # must pass: no storm was recorded there that day
        c = new_claim(pol, loss, loss + timedelta(days=own.randrange(1, 5)), peril, note=own.choice(NOTES[peril]).format(d=pol["person"]["district"]),
                      estimate=own.randrange(250, 3200) * 100)
        c["closed"], c["own_rng"] = c["reported"] + timedelta(days=own.randrange(4, 16)), own
        c["events"].append((c["closed"], "closed", c["closed"], c["loss"]))
        refusals[c["id"]] = (decision, reason)
        if k == 1:
            storm_refusal = c
        if k == 5:
            no_reason = c
        if k == 6:
            calm_refusal = c

    def status_at(c, d):
        st = None
        for (day, s, cl, _) in c["events"]:
            if day <= d:
                st = s
        return st

    def estimate_at(c, d):
        return c["estimate"] + (c["extra_estimate"] if c["reopened"] and d >= c["reopened"] else 0)

    def paid_by(c, d):
        return sum(a for day, a in c["payments"] if day <= d)

    claim_rows, pay_rows, res_rows, rec_rows, party_rows = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    recoveries = []
    for c in claims:
        pol = c["pol"]
        last_pre = None
        for (day, s, cl, loss) in c["events"]:
            row = [c["id"], pol["id"], pol["ph"], loss.isoformat(), c["reported"].isoformat(), c["peril"], c["district"], c["note"], c["fault"],
                   "true" if c["injury"] else "false", s, cl.isoformat() if cl else "", ts(day, 18)]
            if day < START:
                last_pre = row
            else:
                claim_rows[day].append(row)
        if last_pre:
            claim_rows[START].append(last_pre)
        for day, amt in c["payments"]:
            pay_n += 1
            payee = "repairer" if c["peril"] in ("accident", "windscreen") else ("third_party" if c["peril"] == "third_party" else "policyholder")
            if c["injury"] and amt == c["payments"][-1][1] and c["peril"] == "third_party":
                payee = "medical"
            pay_rows[L(day)].append([f"PAY-{pay_n:07d}", c["id"], day.isoformat(), payee, money(amt), rng.choice(["bank_transfer", "bank_transfer", "cheque"])])
            c.setdefault("pay_ids", []).append(f"PAY-{pay_n:07d}")
        for me in sorted({*MONTH_ENDS, END}):  # each month end, and the position today
            if c["reported"] <= me and status_at(c, me) in ("open", "reopened"):
                paid = paid_by(c, me)
                reserve = max(0, estimate_at(c, me) - paid)
                res_rows[me].append([c["id"], me.isoformat(), money(reserve), money(paid), money(paid + reserve)])
        if c["closed"] and c["peril"] in ("accident", "third_party") and c["fault"] == "non_fault" and c["closed"] + timedelta(days=12) <= END:
            rec_n += 1
            amt = int(round(c["estimate"] * 0.8))
            recoveries.append((c, c["closed"] + timedelta(days=12), amt))
            rec_rows[c["closed"] + timedelta(days=12)].append([f"REC-{rec_n:06d}", c["id"], "third_party_insurer", money(amt), (c["closed"] + timedelta(days=12)).isoformat()])
        # parties
        ph = pol["person"]
        parts = [("policyholder", ph["name"], pol["vehicles"][0]["reg"] if pol["vehicles"] else "", "")]
        if c["peril"] in ("accident", "third_party"):
            tp_reg = p8_reg if c is p8 else new_reg()
            parts.append(("third_party", f"{FIRST[(name_n + len(parts) * 5 + int(c['id'][-3:])) % len(FIRST)]} {LAST[int(c['id'][-4:]) % len(LAST)]}", tp_reg,
                          rng.choice(INJURIES) if c["injury"] else ""))
            if int(c["id"][-2:]) % 4 == 0:
                parts.append(("witness", f"{FIRST[int(c['id'][-2:]) % len(FIRST)]} {LAST[(int(c['id'][-3:]) * 3) % len(LAST)]}", "", ""))
        for role, name, vreg, inj in parts:
            pty_n += 1
            party_rows[L(c["reported"])].append([f"PTY-{pty_n:06d}", c["id"], role, name, vreg, inj])
    # planted 29: today's reserve for one open claim arrives as text, not a number. Bronze lands it; Silver holds the
    # row; Gold keeps that claim's last month-end reserve, so the loss ratio does not lose it.
    prior_me = max(me for me in MONTH_ENDS if me < END)
    prior_ids = {r[0] for r in res_rows[prior_me]}
    text_reserve = next((r for r in res_rows[END] if r[0] in prior_ids), None)
    if text_reserve:
        text_reserve[2] = "TBC"
    for d in DAYS:
        if claim_rows[d]:
            W.csv(landed("claims", "claims_system", "claim", d, f"claims_{d.isoformat()}.csv", 20),
                  ["claim_id", "policy_id", "policyholder_id", "loss_date", "reported_date", "peril", "loss_district", "cause_description", "fault",
                   "is_injury", "status", "closed_date", "updated_at"], claim_rows[d])
        if pay_rows[d]:
            W.csv(landed("claims", "claims_system", "claim_payment", d, f"payments_{d.isoformat()}.csv", 20),
                  ["payment_id", "claim_id", "payment_date", "payee_type", "amount", "payment_method"], pay_rows[d])
        if res_rows[d]:
            W.csv(landed("claims", "claims_system", "claim_reserve", d, f"reserves_{d.isoformat()}.csv", 23),
                  ["claim_id", "snapshot_date", "reserve_amount", "paid_to_date", "incurred"], res_rows[d])
        if rec_rows[d]:
            W.csv(landed("claims", "claims_system", "recovery", d, f"recoveries_{d.isoformat()}.csv", 20),
                  ["recovery_id", "claim_id", "recovery_type", "amount", "received_date"], rec_rows[d])
        if party_rows[d]:
            W.csv(landed("claims", "claims_system", "claim_party", d, f"parties_{d.isoformat()}.csv", 20),
                  ["party_id", "claim_id", "role", "full_name", "vehicle_reg", "injury_details"], party_rows[d])

    # FNOL documents for claims reported in the window
    images_written = 0
    for c in claims:
        if c["reported"] < START:
            continue
        d = c["reported"]
        write_text_pdf(W.path(landed("claims", "fnol", "claim_form", d, f"claim_form_{c['id']}.pdf", 9)),
                       ["LakeCover - First notice of loss (SYNTHETIC)", f"Claim reference: {c['id']}", f"Policy number: {c['pol']['id']}",
                        f"Date of loss: {c['loss'].isoformat()}", f"Type of loss: {c['peril']}", f"Estimated cost: GBP {money(c['estimate'])}",
                        f"What happened: {c['note'] if c is not p8 else 'collision at a junction, the other driver left the scene'}",
                        "Declaration: signed by the policyholder"])
        if c["peril"] in ("accident", "storm", "flood", "escape_of_water", "fire"):
            n = 2 if int(c["id"][-1]) % 2 == 0 else 1
            for k in range(1, n + 1):
                rel = landed("claims", "fnol", "damage_photo", d, f"photo_{c['id']}_{k}.jpg", 9)
                full = os.path.join(out, *rel.split("/"))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                if write_photo_image(full, [f"Claim: {c['id']}", f"Taken: {c['loss'].isoformat()}", f"Photo {k} of {n}"]):
                    W.files.append(rel)
                    images_written += 1
    # repair estimates (XML, paged), for motor accident and windscreen claims
    est_versions = defaultdict(list)
    est_n = 0
    for c in claims:
        if c["peril"] not in ("accident", "windscreen") or c["id"] in (p1["id"], p2["id"]):
            continue
        est_n += 1
        labour = int(round(c["estimate"] * 0.4))
        parts_p = c["estimate"] - labour
        garage = rng.choice([("GAR-01", "Millbrook Body Repairs"), ("GAR-02", "Kingsmere Auto Glass"), ("GAR-03", "Saltmarsh Motor Works")])
        e = dict(id=f"EST-{est_n:06d}", claim=c["id"], garage=garage, labour=labour, parts=parts_p)
        for status, day in [("submitted", c["reported"] + timedelta(days=2)), ("approved", c["reported"] + timedelta(days=4)),
                            ("invoiced", c["closed"])]:
            if day and START <= day <= END:
                est_versions[day].append((e, status, day))
    for d in sorted(est_versions):
        items = est_versions[d]
        for page in range(0, len(items), 25):
            body = ['<?xml version="1.0" encoding="UTF-8"?>', f'<Estimates page="{page // 25 + 1}">']
            for e, status, day in items[page:page + 25]:
                body.append(f"<Estimate><EstimateId>{e['id']}</EstimateId><ClaimId>{e['claim']}</ClaimId><GarageId>{e['garage'][0]}</GarageId>"
                            f"<GarageName>{e['garage'][1]}</GarageName><LabourAmount>{money(e['labour'])}</LabourAmount>"
                            f"<PartsAmount>{money(e['parts'])}</PartsAmount><TotalAmount>{money(e['labour'] + e['parts'])}</TotalAmount>"
                            f"<Currency>GBP</Currency><Status>{status}</Status><SubmittedAt>{ts(day, 15)}</SubmittedAt></Estimate>")
            body.append("</Estimates>")
            W.text(landed("claims", "repair_network", "repair_estimate", d, f"estimates_{d.isoformat()}_page_{page // 25 + 1:03d}.xml", 16), "\n".join(body) + "\n")

    # ------------------------------------------------------------------ telematics (streams)
    trip_n = evt_n = 0
    trips_by_day, events_by_day = defaultdict(list), defaultdict(list)
    tele = [pol for pol in policies if pol.get("device")]
    fast_pol = tele[0] if tele else None
    fast_trip = None
    late_trip = None
    for d in DAYS:
        for pol in tele:
            if not live_version(pol, d):
                continue
            n = int(cfg["trips_per_day"] + rng.random() * 1.2) if rng.random() < 0.85 else 0
            for k in range(n):
                trip_n += 1
                h = rng.randrange(6, 22)
                dur = rng.randrange(8, 75)
                start_dt = datetime(d.year, d.month, d.day, h, rng.randrange(0, 60))
                end_dt = start_dt + timedelta(minutes=dur)
                miles = round(dur * rng.uniform(0.2, 0.75), 1)
                speed = round(rng.uniform(28, 74 if miles < 15 else 82), 1)
                tid = f"TRP-{trip_n:08d}"
                if fast_trip is None and pol is fast_pol and d >= DAYS[15]:
                    speed, fast_trip = 400.0, tid  # Planted 7: a device fault records 400 mph
                rec = {"trip_id": tid, "device_id": pol["device"], "policy_id": pol["id"], "start_ts": start_dt.isoformat(), "end_ts": end_dt.isoformat(),
                       "distance_miles": f"{miles:.1f}", "max_speed_mph": f"{speed:.1f}", "start_area": pol["person"]["district"],
                       "end_area": rng.choice(DISTRICTS)[0]}
                land = d
                if late_trip is None and d == DAYS[45] and k == 0:
                    land, late_trip = d + timedelta(days=1), tid  # out of order: the device uploads the next day
                trips_by_day[land].append(rec)
                for _ in range(rng.choice([0, 0, 0, 1, 1, 2, 3])):
                    evt_n += 1
                    et = start_dt + timedelta(minutes=rng.randrange(0, dur))
                    etype = rng.choice(["harsh_brake", "harsh_brake", "rapid_acceleration", "speeding", "phone_use"])
                    events_by_day[land].append({"event_id": f"EVT-{evt_n:09d}", "trip_id": tid, "event_ts": et.isoformat(), "event_type": etype,
                                                "speed_mph": f"{rng.uniform(20, 80):.1f}", "location_cell": f"LKG{rng.randrange(100, 999)}{rng.randrange(100, 999)}"})
    for d in sorted(trips_by_day):
        W.jsonl(landed("claims", "telematics", "trip", d, f"trips_{d.isoformat()}.jsonl", 23), trips_by_day[d])
    for d in sorted(events_by_day):
        W.jsonl(landed("claims", "telematics", "driving_event", d, f"events_{d.isoformat()}.jsonl", 23), events_by_day[d])

    # ------------------------------------------------------------------ fraud
    scores_by_day = defaultdict(list)
    score_n = 0
    referred = set()
    for c in claims:
        if c["reported"] < START:
            continue
        draw = c.get("own_rng", rng)
        for k, day in enumerate([c["reported"]] + ([c["reported"] + timedelta(days=7)] if int(c["id"][-1]) % 3 == 0 else [])):
            if day > END:
                continue
            score_n += 1
            s = draw.randrange(40, 760)
            if c is p8 or (int(c["id"][-2:]) % 11 == 0 and k == 0):
                s = draw.randrange(820, 990)
            ref = s >= 800
            if ref:
                referred.add(c["id"])
            scores_by_day[day].append({"score_id": f"SCR-{score_n:07d}", "claim_id": c["id"], "scored_ts": ts(day, 19, draw.randrange(0, 60)), "score": s,
                                       "model_version": "fs-3.2", "referred": ref,
                                       "referral_reason": (draw.choice(["early claim on a new policy", "inconsistent damage description", "linked to register entry"])
                                                           if ref else None)})
    for d in sorted(scores_by_day):
        W.jsonl(landed("fraud", "fraud_scoring", "fraud_score", d, f"scores_{d.isoformat()}.jsonl", 23), scores_by_day[d])
    for cid in sorted(referred):
        c = next(x for x in claims if x["id"] == cid)
        day = c["reported"] + timedelta(days=12)
        if day > END:
            continue
        write_docx(W.path(landed("fraud", "investigations", "investigation_report", day, f"investigation_{cid}.docx", 10)),
                   ["LakeCover Counter Fraud - Investigation report (SYNTHETIC)", f"Claim: {cid}", f"Date: {day.isoformat()}", "Investigator: Senior Claims Investigator",
                    f"Finding: {c.get('own_rng', rng).choice(['No evidence of fraud; release for payment', 'Inconsistent account; refer to solicitors', 'Claim withdrawn by the policyholder'])}",
                    "Notes: interview held by telephone; documents reviewed."])
    register = [[f"REG-{k + 1:04d}", "person" if k % 3 else "vehicle",
                 (f"{FIRST[(k * 5) % len(FIRST)]} {LAST[(k * 11) % len(LAST)]}" if k % 3 else reg(900000 + k)),
                 rng.choice(["staged collision", "exaggerated injury", "false theft report"]), (date(2024, 1, 1) + timedelta(days=k * 23)).isoformat()]
                for k in range(30)]
    withdrawn_entry, withdrawn_entry_from = register[4][0], DAYS[50]
    for d in [x for i, x in enumerate(DAYS) if i % 7 == 3]:
        W.csv(landed("fraud", "fraud_register", "register_entry", d, f"fraud_register_{d.isoformat()}.csv", 4),
              ["entry_id", "entry_type", "name_or_registration", "reason", "listed_date"],
              [r for r in register if not (r[0] == withdrawn_entry and d >= withdrawn_entry_from)])

    # ------------------------------------------------------------------ policy admin extracts and schedules
    pol_rows, ver_rows, cov_rows, veh_rows, prop_rows, ren_rows, txn_rows = (defaultdict(list) for _ in range(7))
    for pol in policies:
        for (day, status, cdate) in pol["status"]:
            pol_rows[L(day)].append([pol["id"], pol["ph"], pol["product"], pol["quote_id"], pol["channel"], pol["broker"], pol["inception"].isoformat(),
                                     pol["expiry"].isoformat(), status, cdate.isoformat() if cdate else "", pol["renewal_of"], ts(day, 21)])
        for v in pol["versions"]:
            ver_rows[L(v["recorded"])].append([pol["id"], v["no"], v["vf"].isoformat(), v["vt"].isoformat(), v["reason"], money(v["premium"]),
                                               money(v["excess"]), ts(v["recorded"], 21)])
            for cv in v["covers"]:
                cov_rows[L(v["recorded"])].append(cv[:4] + [money(cv[4]), money(cv[5])])
        if pol.get("cancelled"):  # the version's end moves to the cancellation date: resent that day
            v = pol["versions"][-1]
            ver_rows[L(pol["cancelled"])].append([pol["id"], v["no"], v["vf"].isoformat(), v["vt"].isoformat(), v["reason"], money(v["premium"]),
                                                  money(v["excess"]), ts(pol["cancelled"], 21, 30)])
        for vh in pol["vehicles"]:
            veh_rows[L(vh["recorded"])].append([vh["id"], pol["id"], vh["version"], vh["reg"], vh["model"], vh["year"], vh["vf"].isoformat(), vh["vt"].isoformat()])
        if pol["prop"]:
            prop_rows[L(pol["sale_day"])].append(pol["prop"][:6] + [money(pol["prop"][6])])
    # versions ended early by a change, a lapse or a cancellation are resent with their new end date
    for pol in policies:
        for v in pol["versions"][:-1]:
            nxt = pol["versions"][v["no"]]
            if nxt["recorded"] > v["recorded"]:
                ver_rows[L(nxt["recorded"])].append([pol["id"], v["no"], v["vf"].isoformat(), v["vt"].isoformat(), v["reason"], money(v["premium"]),
                                                     money(v["excess"]), ts(nxt["recorded"], 20, 59)])
    for t in txns:
        txn_rows[L(t["posted"])].append([t["id"], t["policy"], t["version"], t["type"], t["eff"].isoformat(), money(t["amount"]), money(t["ipt"]), t["posted"].isoformat()])
    for r in renewals:
        day = r["decided"] or r["invited"]
        ren_rows[day].append([r["id"], r["policy"]["id"], r["due"].isoformat(), money(r["prev"]), money(r["offered"]), r["outcome"],
                              r["new"]["id"] if r["new"] else "", r["decided"].isoformat() if r["decided"] else ""])
    for d in DAYS:
        for table, rows, header in [
            ("policy", pol_rows[d], ["policy_id", "policyholder_id", "product_code", "quote_id", "channel", "broker_id", "inception_date", "expiry_date",
                                     "status", "cancelled_date", "renewal_of", "updated_at"]),
            ("policy_version", ver_rows[d], ["policy_id", "version_no", "valid_from", "valid_to", "change_reason", "annual_premium", "excess", "updated_at"]),
            ("cover", cov_rows[d], ["cover_id", "policy_id", "version_no", "peril", "sum_insured", "excess"]),
            ("insured_vehicle", veh_rows[d], ["vehicle_id", "policy_id", "version_no", "registration", "vehicle_model_code", "year_of_manufacture", "valid_from", "valid_to"]),
            ("insured_property", prop_rows[d], ["property_id", "policy_id", "address_line1", "postcode", "property_type", "year_built", "rebuild_value"]),
            ("renewal", ren_rows[d], ["renewal_id", "policy_id", "renewal_due_date", "previous_premium", "offered_premium", "outcome", "new_policy_id", "decided_date"]),
            ("premium_transaction", txn_rows[d], ["transaction_id", "policy_id", "version_no", "transaction_type", "effective_date", "amount", "ipt_amount", "posted_date"])]:
            if rows:
                W.csv(landed("policy", "policy_admin", table, d, f"{table}_{d.isoformat()}.csv", 21), header, rows)
    for pol in policies:
        for v in pol["versions"]:
            if v["recorded"] < START or v["recorded"] > END:
                continue
            perils = ", ".join(c[3] for c in v["covers"])
            write_text_pdf(W.path(landed("policy", "policy_documents", "schedule", v["recorded"], f"schedule_{pol['id']}_v{v['no']}.pdf", 22)),
                           ["LakeCover - Policy schedule (SYNTHETIC)", f"Policy number: {pol['id']}", f"Version: {v['no']}", f"Issued: {v['recorded'].isoformat()}",
                            f"Period of cover: {v['vf'].isoformat()} to {v['vt'].isoformat()}", f"Annual premium: GBP {money(v['premium'])}",
                            f"Cover: {perils}", "Insurance premium tax is included in the premium."])

    # ------------------------------------------------------------------ commission and bordereaux
    com_rows = defaultdict(list)
    commissions = []
    com_n = 0
    pol_by_id = {pol["id"]: pol for pol in policies}
    for t in txns:
        pol = pol_by_id[t["policy"]]
        if pol["channel"] != "broker":
            continue
        com_n += 1
        amt = int(round(t["amount"] * RATE[pol["broker"]] / 1000))
        commissions.append((t, pol["broker"], amt))
        com_rows[L(t["posted"])].append([f"CMS-{com_n:07d}", pol["broker"], pol["id"], t["id"], f"{RATE[pol['broker']] / 1000:.3f}", money(amt), t["eff"].isoformat()])
    for d in sorted(com_rows):
        W.csv(landed("distribution", "broker_portal", "commission", d, f"commission_{d.isoformat()}.csv", 22),
              ["commission_id", "broker_id", "policy_id", "premium_transaction_id", "commission_rate", "commission_amount", "earned_date"], com_rows[d])
    bdx = {}

    def statement_months(lag):
        """The months whose file has arrived, ``lag`` days after the month began. Never fewer than two."""
        got, back = [m for m in MONTHS if date(int(m[:4]), int(m[5:]), 1) + timedelta(days=lag) <= END], START.replace(day=1)
        while len(got) < 2:
            if f"{back:%Y-%m}" not in got:
                got.insert(0, f"{back:%Y-%m}")
            back = (back - timedelta(days=1)).replace(day=1)
        return got

    ng_months, hb_months = statement_months(36), statement_months(38)
    for broker in ("BRK-001", "BRK-002"):
        for m in sorted({*MONTHS, *ng_months, *hb_months}):
            lines = [t for t in txns if pol_by_id[t["policy"]]["broker"] == broker and f"{t['eff']:%Y-%m}" == m]
            bdx[(broker, m)] = sorted(lines, key=lambda t: t["id"])
    landed_bdx = {}
    # a problem needs a file with lines in it
    renamed_month = next(m for m in (ng_months[1], *ng_months) if bdx[("BRK-001", m)])
    for m in ng_months:
        y, mo = int(m[:4]), int(m[5:])
        land = month_end(date(y, mo, 1)) + timedelta(days=5)
        header = ["bdx_period", "line_no", "policy_ref", "insured_name", "inception_date", "expiry_date", "transaction_type",
                  "gross_written_premium" if m == renamed_month else "gross_premium", "commission", "ipt"]
        rows = []
        for n, t in enumerate(bdx[("BRK-001", m)], 1):
            pol = pol_by_id[t["policy"]]
            rows.append([m, n, pol["id"], pol["person"]["name"], pol["inception"].isoformat(), pol["expiry"].isoformat(), NG_TYPE[t["type"]],
                         money(t["amount"]), money(int(round(t["amount"] * RATE["BRK-001"] / 1000))), money(t["ipt"])])
        fname = f"northgate_bordereau_{m}.csv"
        W.csv(landed("distribution", "bordereaux", "bordereau_northgate", land, fname, 9), header, rows)
        landed_bdx[("BRK-001", m)] = (fname, land, len(rows), sum(t["amount"] for t in bdx[("BRK-001", m)]))
    late_month, mismatch_month = hb_months[0], next(m for m in (hb_months[1], *hb_months) if bdx[("BRK-002", m)])
    for m in hb_months:
        y, mo = int(m[:4]), int(m[5:])
        me = month_end(date(y, mo, 1))
        land = me + timedelta(days=7)
        if m == late_month:
            land = month_end(me + timedelta(days=1)) + timedelta(days=10)
            if land > END:
                land = END
        mon = date(y, mo, 1).strftime("%b %Y")
        sheet = [[f"Harbourside Insurance Brokers - LakeCover premium bordereau - {mon}"], [],
                 ["Period", "LineNo", "PolicyNumber", "PolicyholderName", "StartDate", "EndDate", "MovementType", "GrossPremiumGBP", "CommissionGBP", "IPTGBP"]]
        tot = 0
        for n, t in enumerate(bdx[("BRK-002", m)], 1):
            pol = pol_by_id[t["policy"]]
            sheet.append([mon, str(n), pol["id"], pol["person"]["name"], pol["inception"].strftime("%d/%m/%Y"), pol["expiry"].strftime("%d/%m/%Y"),
                          HB_TYPE[t["type"]], money(t["amount"]), money(int(round(t["amount"] * RATE["BRK-002"] / 1000))), money(t["ipt"])])
            tot += t["amount"]
        sheet.append(["TOTAL", "", "", "", "", "", "", money(tot), "", ""])
        fname = f"Harbourside_Bordereau_{date(y, mo, 1):%b%Y}.xlsx"
        write_xlsx(W.path(landed("distribution", "bordereaux", "bordereau_harbourside", land, fname, 9)), sheet)
        landed_bdx[("BRK-002", m)] = (fname, land, len(bdx[("BRK-002", m)]), tot)
    ctl_rows = defaultdict(list)
    for (broker, m), (fname, land, n, tot) in sorted(landed_bdx.items()):
        declared = tot + (25000 if (broker, m) == ("BRK-002", mismatch_month) else 0)
        ctl_rows[land].append([broker, m, fname, n, money(declared), land.isoformat()])
    for d in sorted(ctl_rows):
        W.csv(landed("distribution", "bordereaux", "bordereau_control", d, f"bordereau_control_{d.isoformat()}.csv", 9),
              ["broker_id", "bdx_period", "file_name", "line_count", "total_gross_premium", "received_date"], ctl_rows[d])

    # ------------------------------------------------------------------ finance: reinsurance and the ledger
    W.csv(landed("finance", "general_ledger", "gl_account", START, "chart_of_accounts.csv", 5),
          ["gl_account_code", "gl_account_name", "account_class", "control_for"], [list(g) for g in GL])
    quarter_ends = [q for q in (month_end(date(y, mo, 1)) for y in range(START.year - 1, END.year + 1) for mo in (3, 6, 9, 12))
                    if q + timedelta(days=10) <= END]
    settled = [q for q in quarter_ends if q + timedelta(days=10) >= START] or quarter_ends[-1:]
    treaties, quota_share = [], {}
    for k, y in enumerate(range(min(START.year, settled[0].year), END.year + 1)):
        quota_share[y] = f"TRT-{2 * k + 1:03d}"
        treaties += [[quota_share[y], "Lakeshore Re (fictional)", "quota_share", "motor", "0.30", "", f"{y}-01-01", f"{y}-12-31"],
                     [f"TRT-{2 * k + 2:03d}", "Northcliff Re (fictional)", "excess_of_loss", "home", "", "25000.00", f"{y}-01-01", f"{y}-12-31"]]
    W.csv(landed("finance", "reinsurance", "treaty", START, "treaties.csv", 5),
          ["treaty_id", "reinsurer_name", "treaty_type", "line", "cession_rate", "retention_amount", "start_date", "end_date"], treaties)
    jl = defaultdict(list)  # posting date -> lines

    def journal(d, jid, src, lines, desc):
        for n, (acct, dr, cr) in enumerate(lines, 1):
            jl[d].append([jid, n, d.isoformat(), acct, money(dr), money(cr), "GBP", src, desc])

    by_post = defaultdict(list)
    for t in txns:
        by_post[t["posted"]].append(t["amount"])
    for d, amts in sorted(by_post.items()):
        written, refunds = sum(a for a in amts if a > 0), -sum(a for a in amts if a < 0)
        lines = ([("1100", written, 0), ("4000", 0, written)] if written else []) + ([("4000", refunds, 0), ("1100", 0, refunds)] if refunds else [])
        if lines:
            journal(d, f"JNL-{d:%Y%m%d}-PREM", "policy_admin", lines, "Premium written and refunded")
    pay_by_day = defaultdict(int)
    for c in claims:
        for day, amt in c["payments"]:
            pay_by_day[day] += amt
    for d, amt in sorted(pay_by_day.items()):
        journal(d, f"JNL-{d:%Y%m%d}-CLM", "claims_system", [("5000", amt, 0), ("1000", 0, amt)], "Claim payments")
    rec_by_day = defaultdict(int)
    for c, day, amt in recoveries:
        rec_by_day[day] += amt
    for d, amt in sorted(rec_by_day.items()):
        journal(d, f"JNL-{d:%Y%m%d}-REC", "claims_system", [("1000", amt, 0), ("5000", 0, amt)], "Claim recoveries")
    com_by_day = defaultdict(int)
    for t, broker, amt in commissions:
        com_by_day[t["posted"]] += amt
    for d, amt in sorted(com_by_day.items()):
        lines = [("6000", amt, 0), ("1000", 0, amt)] if amt > 0 else [("1000", -amt, 0), ("6000", 0, -amt)]
        if amt:
            journal(d, f"JNL-{d:%Y%m%d}-COM", "broker_portal", lines, "Broker commission")
    expenses = {}
    for me in MONTH_ENDS:
        if me < START:
            continue
        gwp_m = sum(t["amount"] for t in txns if t["eff"].year == me.year and t["eff"].month == me.month)
        expenses[me] = int(round(max(gwp_m, 0) * 0.14))
        journal(me, f"JNL-{me:%Y%m%d}-EXP", "manual", [("6100", expenses[me], 0), ("1000", 0, expenses[me])], "Operating expenses for the month")
    ced_rows, rir_rows = defaultdict(list), defaultdict(list)
    ri_n = 0
    forgotten = None
    for qe in settled:
        qs, post = date(qe.year, qe.month - 2, 1), qe + timedelta(days=10)
        q, treaty = f"{qe.year}-Q{(qe.month - 1) // 3 + 1}", quota_share[qe.year]
        motor_gwp = sum(t["amount"] for t in txns if pol_by_id[t["policy"]]["line"] == "motor" and qs <= t["eff"] <= qe)
        ceded = int(round(motor_gwp * 0.30))
        ced_rows[L(post)].append([f"CES-{q}-{treaty}", treaty, q, money(ceded), post.isoformat()])
        journal(post, f"JNL-{post:%Y%m%d}-RIP", "manual", [("4100", ceded, 0), ("1000", 0, ceded)], f"Quota share premium ceded {q}")
        tot_rec = 0
        shares = [(c, sum(a for day, a in c["payments"] if qs <= day <= qe)) for c in claims if c["pol"]["line"] == "motor"]
        shares = [(c, paid_q) for c, paid_q in shares if paid_q]
        if qe == settled[-1]:  # planted 24: the largest share of the quarter was never asked for
            forgotten = max(shares, key=lambda x: (x[1], x[0]["id"]))[0]
        for c, paid_q in shares:
            if qe == settled[-1] and c is forgotten:
                continue
            ri_n += 1
            amt = int(round(paid_q * 0.30))
            tot_rec += amt
            rir_rows[L(post)].append([f"RIR-{ri_n:06d}", treaty, c["id"], q, money(amt), post.isoformat()])
        if tot_rec:
            journal(post, f"JNL-{post:%Y%m%d}-RIR", "manual", [("1000", tot_rec, 0), ("5100", 0, tot_rec)], f"Quota share recoveries {q}")
    for d in sorted(ced_rows):
        W.csv(landed("finance", "reinsurance", "ceded_premium", d, f"ceded_premium_{d.isoformat()}.csv", 8),
              ["cession_id", "treaty_id", "quarter", "ceded_amount", "posted_date"], ced_rows[d])
    for d in sorted(rir_rows):
        W.csv(landed("finance", "reinsurance", "reinsurance_recovery", d, f"ri_recoveries_{d.isoformat()}.csv", 8),
              ["ri_recovery_id", "treaty_id", "claim_id", "quarter", "amount", "received_date"], rir_rows[d])
    jfiles = defaultdict(list)
    for d in sorted(jl):
        jfiles[L(d)] += jl[d]
    for d in sorted(jfiles):
        W.csv(landed("finance", "general_ledger", "journal_entry", d, f"journal_{d.isoformat()}.csv", 21),
              ["journal_id", "line_no", "posting_date", "gl_account_code", "debit", "credit", "currency", "source_system", "description"], jfiles[d])

    # ------------------------------------------------------------------ manifest: planted problems
    p4_rows = [vh["id"] for pol in (double_a, double_b) for vh in pol["vehicles"] if vh["reg"] == double_b["vehicles"][0]["reg"]]
    renamed_lines = landed_bdx[("BRK-001", renamed_month)][2]
    ok: dict = {}

    def plant(key, what, contract, action, count=1, **more):
        planted[key] = dict(what=what, contract=contract, action=action, count=count, **more)

    plant("1_claim_before_policy_start", "A claim dated six days before its policy started.", "gold_fact_claim", "quarantine",
          rule="loss_on_or_after_inception", claim_id=p1["id"], policy_id=p1_pol["id"], loss_date=p1["loss"].isoformat(),
          inception_date=p1_pol["inception"].isoformat())
    plant("2_loss_outside_every_cover_version", "A loss in the five days when cover had lapsed.", "gold_fact_claim", "quarantine",
          rule="loss_within_cover", claim_id=p2["id"], policy_id=lapse_pol["id"], loss_date=p2["loss"].isoformat(),
          versions=[[v["no"], v["vf"].isoformat(), v["vt"].isoformat()] for v in lapse_pol["versions"]])
    plant("3_payment_larger_than_sum_insured", "A windscreen payment larger than the windscreen limit.", "gold_fact_claim_payment", "quarantine",
          rule="within_sum_insured", payment_id=p3["pay_ids"][0], claim_id=p3["id"], amount=money(187500), sum_insured=money(150000), peril="windscreen")
    plant("4_vehicle_insured_twice", "Two policies cover the same vehicle on the same dates. Both stay, marked for review.", "gold_dim_vehicle_cover", "flag",
          count=len(p4_rows), catches="double_insured = true", registration=double_b["vehicles"][0]["reg"], policy_ids=[double_a["id"], double_b["id"]],
          vehicle_ids=sorted(p4_rows))
    plant("5_bordereau_column_renamed", "A broker renamed the premium column, so no line of that file has a premium.",
          "silver_bordereaux_bordereau_line_northgate", "quarantine", count=renamed_lines, rule="gross_premium_present", broker_id="BRK-001",
          bdx_period=renamed_month, file=landed_bdx[("BRK-001", renamed_month)][0], renamed=["gross_premium", "gross_written_premium"])
    plant("6_driver_aged_15", "A quoted driver aged 15.", "silver_quote_engine_quote_driver", "quarantine", rule="driver_of_driving_age",
          quote_id=young_quote["id"], driver_no=2, date_of_birth=young_quote["drivers"][1]["date_of_birth"], quote_date=young_quote["day"].isoformat())
    plant("7_trip_at_400_mph", "A device fault recorded a trip at 400 mph.", "silver_telematics_trip", "quarantine", rule="speed_plausible",
          trip_id=fast_trip, policy_id=fast_pol["id"] if fast_pol else None, max_speed_mph="400.0")
    plant("8_registration_in_claim_notes", "Another driver's registration typed into a claim note. Bronze keeps the raw extract; nothing after it does.",
          "silver_claims_system_claim", "quarantine", rule="no_registration_in_notes", claim_id=p8["id"])
    plant("9_bordereau_total_does_not_match_lines", "A broker file whose lines do not add up to its control slip.", "gold_fact_bordereau_reconciliation", "flag",
          catches="status = 'total_mismatch'", broker_id="BRK-002", bdx_period=mismatch_month,
          declared=money(landed_bdx[("BRK-002", mismatch_month)][3] + 25000), lines_total=money(landed_bdx[("BRK-002", mismatch_month)][3]), difference="-250.00")
    ok["reported_after_cancellation"] = dict(
        what="A loss while cover was live, reported after the policy was cancelled.", contract="gold_fact_claim", where=f"claim_id = '{edge['id']}'",
        expect="covered_on_loss_date", claim_id=edge["id"], policy_id=cancel_edge["id"], cancelled_date=cancel_day.isoformat(),
        loss_date=edge["loss"].isoformat(), reported_date=edge["reported"].isoformat())
    renewed = next((r for r in renewals if r["new"] and r["new"]["vehicles"]), None)
    if renewed:
        ok["same_vehicle_on_its_renewal"] = dict(
            what="A renewal carries the same registration from the next day: adjacent, so not insured twice.", contract="gold_dim_vehicle_cover",
            where=f"policy_id = '{renewed['new']['id']}'", expect="double_insured = false")
    as_of = max([START, *(c["resolved"] or c["received"] for c in complaints)])
    late_complaints = [c["id"] for c in complaints if not c["resolved"] and (as_of - c["received"]).days > 56]
    plant("11_complaint_open_past_8_weeks", "Complaints still open after 8 weeks, with no final answer.", "gold_fact_complaint", "flag",
          count=len(late_complaints), catches="open_over_8_weeks = true", complaint_ids=late_complaints)
    if text_reserve:
        plant("29_reserve_sent_as_text", "Today's reserve for one open claim sent as text (TBC), not a number. Bronze lands it as text; Silver holds it; Gold keeps the last month-end reserve.",
              "silver_claims_system_claim_reserve", "quarantine", rule="Type Mismatch: reserve_amount cannot be cast to decimal", claim_id=text_reserve[0], snapshot_date=END.isoformat())
    extended.emit(W, landed, plant, ok, rng=random.Random(seed + 202), START=START, END=END, DAYS=DAYS, MONTH_ENDS=MONTH_ENDS, policies=policies, claims=claims,
                  renewals=renewals, complaints=complaints, est_versions=est_versions, high_flood=[x[0] for x in DISTRICTS if x[2] == "high"],
                  refusals=refusals, storm_refusal=storm_refusal, no_reason=no_reason, calm_refusal=calm_refusal, forgotten=forgotten, quarter=q,
                  under_review={p1["id"], p2["id"]}, lapse_pol=lapse_pol, gap_start=gap_start, cancel_edge=cancel_edge, cancel_day=cancel_day,
                  taken={double_a["id"], double_b["id"], lapse_pol["id"], p1_pol["id"]}, hidden={p8["id"]})
    planted = dict(sorted(planted.items(), key=lambda kv: int(kv[0].split("_")[0])))
    manifest["must_pass"] = ok
    manifest["planted"] = planted
    manifest["patterns"] = {
        "full_reload": {"vehicle_model": f"{withdrawn_model} withdrawn from {withdrawn_from}", "postcode_risk": "complete file on the first of each month",
                        "register_entry": f"{withdrawn_entry} withdrawn from {withdrawn_entry_from}"},
        "change_history": {"policy_versions": "a mid-term change adds a version; the price depends on the version live",
                           "policy_id": lapse_pol["id"], "versions": len(lapse_pol["versions"]),
                           "policyholder_moves": {"policyholder_id": mover["id"], "moved_on": move_day.isoformat(), "new_town": mover["new"]["town"]}},
        "snapshots": {"claim_reserve": [me.isoformat() for me in MONTH_ENDS]},
        "late_file": {"broker_id": "BRK-002", "bdx_period": late_month, "landed": landed_bdx[("BRK-002", late_month)][1].isoformat()},
        "many_layouts_one_meaning": {"BRK-001": "CSV, snake_case, ISO dates", "BRK-002": "Excel, title row and totals row, CamelCase, UK dates"},
        "reopened_claim": {"claim_id": reopen["id"], "closed": reopen["closed"].isoformat(), "reopened": reopen_day.isoformat()},
        "corrected_claim": {"claim_id": corrected["id"], "first_loss_date": wrong_loss.isoformat(), "corrected_loss_date": c_loss.isoformat()},
        "nested_data": "each motor quote holds a list of drivers, each with a list of convictions",
        "out_of_order_event": {"trip_id": late_trip, "lands_a_day_late": True},
        "status_changes_kept": {"policy_cancelled": cancel_edge["id"], "claim_closed_and_reopened": reopen["id"]},
        "source_deletion": {"register_entry": withdrawn_entry, "missing_from": withdrawn_entry_from.isoformat()},
        "privacy_erasure_cases": {
            "quote_only": {"policyholder_id": erase_quote_only["id"], "requested_on": erase_quote_day.isoformat(),
                           "expected": "erased in full: the person and their quotes"},
            "past_policyholder": {"policyholder_id": past["id"], "requested_on": past_erase_day.isoformat(),
                                  "expected": "personal fields erased (name, date of birth, licence, email, phone, address); policy and claim records kept 7 years"}},
        "valid_edge_cases": ["a claim reported after cancellation for a loss while cover was live passes loss_within_cover",
                             "postcode districts (LK4) and claim references in notes pass no_registration_in_notes",
                             "a renewal with the same registration on adjacent dates is not double insurance",
                             "the out-of-order trip still joins its policy"],
    }

    # ------------------------------------------------------------------ expected figures, by the Gold definitions
    win = lambda d: d is not None and START <= d <= END  # noqa: E731
    as_at = max(t["posted"] for t in txns)
    earned_p = 0.0
    exposure_days = 0
    for pol in policies:
        for v in pol["versions"]:
            lo, hi = max(v["vf"], START), min(v["vt"], as_at)
            if hi >= lo:
                n = (hi - lo).days + 1
                earned_p += n * round(v["premium"] / 100 / 365, 6)
                exposure_days += n
    bad_claims = {p1["id"], p2["id"], p8["id"]}

    def incurred(c):
        st = status_at(c, END)
        paid = paid_by(c, END)
        reserve = 0 if st == "closed" else max(0, estimate_at(c, END) - paid)
        return paid + reserve

    gold_claims = [c for c in claims if c["id"] not in bad_claims]
    loss_win = [c for c in gold_claims if win(c["loss"])]
    inc_win = sum(incurred(c) for c in loss_win)
    rep_win = [c for c in gold_claims if win(c["reported"])]
    closed_win = [c for c in gold_claims if status_at(c, END) == "closed" and win(c["closed"])]
    com_win = sum(amt for t, b, amt in commissions if win(t["eff"]))
    exp_win = sum(expenses.values())
    q_win = [q for q in quotes if win(q["day"])]
    ren_dec = [r for r in renewals if win(r["due"]) and r["outcome"] in ("renewed", "lapsed")]
    res_cmp = [c for c in complaints if win(c["resolved"])]
    gwp = sum(t["amount"] for t in txns if win(t["eff"]))
    paid_gold = sum(a for c in claims for (d, a) in c["payments"] if win(d)) - 187500
    last_me = MONTH_ENDS[-1]
    reserves_end = sum(max(0, estimate_at(c, last_me) - paid_by(c, last_me)) for c in claims
                       if c["reported"] <= last_me and status_at(c, last_me) in ("open", "reopened"))
    expected = {"rows": {"policyholders": N, "policies": len(policies), "policy_versions": sum(len(p["versions"]) for p in policies),
                         "premium_transactions": len(txns), "quotes": len(quotes), "claims": len(claims),
                         "claim_payments": sum(len(c["payments"]) for c in claims), "renewals": len(renewals), "complaints": len(complaints),
                         "trips": trip_n, "driving_events": evt_n, "fraud_scores": score_n, "fraud_referrals": len(referred),
                         "commission_lines": len(commissions), "journal_lines": sum(len(v) for v in jl.values()), "damage_photos_written": images_written}}
    expected["metrics"] = {
        "Gross written premium": money(gwp),
        "Earned premium": f"{earned_p:.2f}",
        "Earned exposure": round(exposure_days / 365, 4),
        "Loss ratio": round(inc_win / 100 / earned_p, 6) if earned_p else None,
        "Combined ratio": round((inc_win + com_win + exp_win) / 100 / earned_p, 6) if earned_p else None,
        "Claims frequency": round(len(loss_win) / (exposure_days / 365), 6) if exposure_days else None,
        "Average claim cost": money(int(round(inc_win / len(loss_win)))) if loss_win else None,
        "Average settlement time": round(sum((c["closed"] - c["reported"]).days for c in closed_win) / len(closed_win), 3) if closed_win else None,
        "Quote-to-sale rate": round(sum(1 for q in q_win if q["converted"]) / len(q_win), 6) if q_win else None,
        "Renewal retention": round(sum(1 for r in ren_dec if r["outcome"] == "renewed") / len(ren_dec), 6) if ren_dec else None,
        "Fraud referral rate": round(sum(1 for c in rep_win if c["id"] in referred) / len(rep_win), 6) if rep_win else None,
        "Complaints resolved within 8 weeks": round(sum(1 for c in res_cmp if (c["resolved"] - c["received"]).days <= 56) / len(res_cmp), 6) if res_cmp else None,
        "Claims paid": money(paid_gold),
        "Broker commission": money(com_win),
        "Outstanding reserves": {"on": last_me.isoformat(), "value": money(reserves_end)},
        "_basis": ("Over the window, the way each Gold metric is defined: premium by effective date, earned premium and exposure for days in force "
                   f"from {START} to the latest posting date ({as_at}), claims by loss date (incurred = paid plus open reserve at {END}), settlement by "
                   "closed date, quotes by quote date, renewals by due date, complaints by resolved date. Claims quarantined by Silver or Gold "
                   "(planted 1, 2 and 8) are left out; Claims paid leaves out the quarantined payment (planted 3)."),
    }
    expected["reconciliation"] = {
        "premium_ledger_minus_policy_system": "0.00 on every posting day: the ledger books every premium movement",
        "bordereaux": {f"{b}/{m}": ("no_valid_lines" if (b, m) == ("BRK-001", renamed_month) else "total_mismatch" if (b, m) == ("BRK-002", mismatch_month) else "agrees")
                       for (b, m) in sorted(landed_bdx)},
        "claims_paid_within_incurred": "true at every month end",
    }
    manifest["expected"] = expected
    _write_dim_date_seed(out)
    manifest["files"] = len(W.files)
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
    return manifest


def tree_hash(out: str) -> str:
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(out)):
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(os.path.relpath(p, out).replace("\\", "/").encode())
            with open(p, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", choices=list(SCALES), default="demo")
    ap.add_argument("--out", default="data")
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--days", type=int, default=None, help="override the scale's number of days (ending --end)")
    ap.add_argument("--end", default=None,
                    help="last day of data, YYYY-MM-DD or 'today' (default 2026-11-30); LakeLogic's daily demo refresh passes today")
    a = ap.parse_args()
    if a.end:
        global END
        END = date.today() if a.end == "today" else date.fromisoformat(a.end)
    os.makedirs(a.out, exist_ok=True)
    m = generate(a.scale, a.out, a.seed, a.days)
    print(f"wrote {m['files']} files to {a.out} ({a.scale}, {m['days']} days); planted problems: {len(m['planted'])}")


if __name__ == "__main__":
    main()
