"""Write the LakeCover underwriting report (PBIR-Legacy report.json) next to its semantic model.

    python platform/reports/make_report.py

Four pages, all on sm_lakecover_underwriting:
  1. Underwriting        - loss ratio, combined ratio, earned premium and claims, month by month.
  2. Products & Brokers  - where the losses come from, by line, product and broker.
  3. Claims & Exceptions - claims reported, cost, settlement time, fraud referrals and double-insured vehicles.
  4. Reconciliation      - bordereaux against control slips, ledger against policy system, the underwriting result.

Every page but the last filters by dates, line, product and broker; the last by dates and broker.
No dates are written into titles: the period is whatever the data holds.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "rpt_lakecover_underwriting.Report")

L, U, C, V = "gold_fact_loss_ratio_monthly", "gold_fact_underwriting_result_monthly", "gold_fact_claim", "gold_dim_vehicle_cover"
B, P, D = "gold_fact_bordereau_reconciliation", "gold_fact_premium_reconciliation_daily", "gold_dim_date"
PR, BR = "gold_dim_product", "gold_dim_broker"
ALIAS = {L: "l", U: "u", C: "cl", V: "v", B: "b", P: "p", D: "d", PR: "pr", BR: "br"}
TEAL, AMBER, GREY, RED = "#0E7C86", "#D98E04", "#9AA5B1", "#C2410C"


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def _ref(entity):
    return {"Expression": {"SourceRef": {"Source": ALIAS[entity]}}}


def m(entity, name):
    return {"Measure": {**_ref(entity), "Property": name}, "Name": f"{entity}.{name}"}


def c(entity, name):
    return {"Column": {**_ref(entity), "Property": name}, "Name": f"{entity}.{name}"}


def qref(sel):
    return sel["Name"]


def visual(name, vtype, pos, roles, title=None, order_by=None, objects=None, renames=None, categorical=False):
    """roles: {role: [select, ...]}; every entity used is added to the query's From."""
    x, y, w, h, z = pos
    selects, entities = [], []
    for sels in roles.values():
        for s in sels:
            if s not in selects:
                selects.append(s)
            ent = s["Name"].split(".", 1)[0]
            if ent not in entities:
                entities.append(ent)
    pq = {"Version": 2, "From": [{"Name": ALIAS[e], "Entity": e, "Type": 0} for e in entities], "Select": selects}
    if order_by:
        ent, col, direction = order_by
        if ent not in entities:
            pq["From"].append({"Name": ALIAS[ent], "Entity": ent, "Type": 0})
        pq["OrderBy"] = [{"Direction": direction, "Expression": {"Column": {**_ref(ent), "Property": col}}}]
    vc = {}
    if title:
        vc["title"] = [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]
    single = {"visualType": vtype, "projections": {k: [{"queryRef": qref(s)} for s in v] for k, v in roles.items()},
              "prototypeQuery": pq, "vcObjects": vc}
    if vtype in ("columnChart", "clusteredColumnChart", "clusteredBarChart", "waterfallChart", "lineChart"):
        objects = {**(objects or {}),
                   "categoryAxis": [{"properties": {"showAxisTitle": lit("false"),
                                                    **({"axisType": lit("'Categorical'")} if categorical else {})}}],
                   "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]}
    if objects:
        single["objects"] = objects
    if renames:
        single["columnProperties"] = {k: {"displayName": v} for k, v in renames.items()}
    cfg = {"name": name, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h}}], "singleVisual": single}
    return {"x": x, "y": y, "z": z, "width": w, "height": h, "config": json.dumps(cfg)}


def textbox(name, pos, lines):
    x, y, w, h, z = pos
    paras = [{"textRuns": [{"value": ln, "textStyle": {"fontWeight": "bold", "fontSize": "14pt"} if i == 0 else {"fontSize": "10pt"}}]}
             for i, ln in enumerate(lines)]
    cfg = {"name": name, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h}}],
           "singleVisual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paras}}]}}}
    return {"x": x, "y": y, "z": z, "width": w, "height": h, "config": json.dumps(cfg)}


CARD = {"labels": [{"properties": {"labelDisplayUnits": lit("1D"), "fontSize": lit("22D")}}],
        "categoryLabels": [{"properties": {"show": lit("false")}}]}


def card(name, entity, measure, x, y, w, z, label):
    return visual(name, "card", (x, y, w, 96, z), {"Values": [m(entity, measure)]}, label, objects=CARD)


def slicer(name, entity, column, x, y, w, z, label):
    return visual(name, "slicer", (x, y, w, 76, z), {"Values": [c(entity, column)]}, label,
                  objects={"data": [{"properties": {"mode": lit("'Dropdown'")}}],
                           "header": [{"properties": {"show": lit("false")}}],
                           "items": [{"properties": {"textSize": lit("9D")}}]})


def colors(*hexes):
    """Series colours in measure order (dataPoint per series)."""
    # The first colour is also the chart's default: a single-series chart ignores a series selector.
    first = {"properties": {"defaultColor": {"solid": {"color": lit(f"'{hexes[0][1]}'")}}}}
    return {"dataPoint": [first] + [{"properties": {"fill": {"solid": {"color": lit(f"'{h}'")}}},
                                     "selector": {"metadata": sel}} for sel, h in hexes]}


def date_range(name, entity, column, x=430, w=316, z=24):
    """A between-dates slider: the period is whatever the data holds."""
    return visual(name, "slicer", (x, 4, w, 92, z), {"Values": [c(entity, column)]}, "Dates",
                  objects={"data": [{"properties": {"mode": lit("'Between'")}}],
                           "header": [{"properties": {"show": lit("false")}}],
                           "date": [{"properties": {"textSize": lit("9D")}}],
                           "slider": [{"properties": {"show": lit("true")}}]})


def page_filters(prefix, filters):
    out = []
    for v in filters:
        cfg = json.loads(v["config"])
        cfg["name"] = prefix + cfg["name"]
        out.append({**v, "config": json.dumps(cfg)})
    return out


def only_true(v, entity, column):
    """A visual-level filter: keep the rows where a boolean column is true."""
    flt = [{"name": f"f_{column}", "type": "Categorical", "howCreated": 1,
            "expression": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": column}},
            "filter": {"Version": 2, "From": [{"Name": "x", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "x"}},
                                                                                        "Property": column}}],
                                                        "Values": [[{"Literal": {"Value": "true"}}]]}}}]}}]
    return {**v, "filters": json.dumps(flt)}


def table(name, pos, values, title, renames=None, order_by=None, width=None):
    """A detail table: no total row (it would add up keys and rates), text wraps."""
    objects = {"total": [{"properties": {"totals": lit("false")}}],
               "values": [{"properties": {"wordWrap": lit("true")}}],
               "columnHeaders": [{"properties": {"wordWrap": lit("true")}}]}
    return visual(name, "tableEx", pos, {"Values": values}, title, order_by=order_by, objects=objects, renames=renames)


def section(name, display, visuals):
    return {"name": name, "displayName": display, "width": 1280, "height": 720, "config": json.dumps({"visibility": 0}),
            "displayOption": 1, "filters": "[]", "visualContainers": visuals}


NOTE = "Synthetic data, pounds."
FILTERS = [date_range("fsd", D, "full_date"), slicer("fs0", PR, "line", 760, 12, 120, 20, "Line"),
           slicer("fs1", PR, "product_name", 888, 12, 180, 21, "Product"), slicer("fs2", BR, "broker_name", 1076, 12, 180, 22, "Broker")]
RECON_FILTERS = [date_range("fsd", D, "full_date"), slicer("fs2", BR, "broker_name", 760, 12, 200, 22, "Broker")]

underwriting = [
    textbox("p0t", (24, 8, 396, 84, 0), ["Underwriting",
                                         NOTE + " The combined ratio is company-wide: the line, product and broker filters do not change it."]),
    *page_filters("p0", FILTERS),
    card("p0c0", L, "Loss Ratio", 24, 100, 236, 1, "Loss ratio"),
    card("p0c1", U, "Combined Ratio", 270, 100, 236, 2, "Combined ratio (company-wide)"),
    card("p0c2", L, "Earned Premium", 516, 100, 236, 3, "Earned premium"),
    card("p0c3", L, "Claims Incurred", 762, 100, 236, 4, "Claims incurred"),
    card("p0c4", L, "Claims Frequency", 1008, 100, 248, 5, "Claims per policy-year"),
    visual("p0mon", "clusteredColumnChart", (24, 212, 760, 488, 6),
           {"Category": [c(D, "year_month")], "Y": [m(L, "Earned Premium"), m(L, "Claims Incurred")]},
           "Earned premium and claims incurred by month", order_by=(D, "year_month", 1), categorical=True,
           objects=colors((f"{L}.Earned Premium", TEAL), (f"{L}.Claims Incurred", AMBER))),
    visual("p0lr", "lineChart", (800, 212, 456, 488, 7),
           {"Category": [c(D, "year_month")], "Y": [m(L, "Loss Ratio")]},
           "Loss ratio by month", order_by=(D, "year_month", 1), categorical=True,
           objects=colors((f"{L}.Loss Ratio", TEAL))),
]

products = [
    textbox("p1t", (24, 8, 396, 84, 0), ["Products & Brokers",
                                         "Where the losses come from. Direct business has no broker, so it shows as blank in the broker chart."]),
    *page_filters("p1", FILTERS),
    visual("p1mx", "pivotTable", (24, 104, 760, 596, 1),
           {"Rows": [c(PR, "line"), c(PR, "product_name")],
            "Values": [m(L, "Earned Premium"), m(L, "Claims Incurred"), m(L, "Loss Ratio"), m(L, "Earned Exposure"), m(L, "Claims Frequency")]},
           "Premium, claims and loss ratio by line and product",
           renames={f"{L}.Earned Premium": "Earned", f"{L}.Claims Incurred": "Incurred", f"{L}.Loss Ratio": "Loss ratio",
                    f"{L}.Earned Exposure": "Policy-years", f"{L}.Claims Frequency": "Frequency"}),
    visual("p1brk", "clusteredBarChart", (800, 104, 456, 296, 2),
           {"Category": [c(BR, "broker_name")], "Y": [m(L, "Loss Ratio")]},
           "Loss ratio by broker", order_by=(BR, "broker_name", 1), objects=colors((f"{L}.Loss Ratio", TEAL))),
    visual("p1frq", "clusteredBarChart", (800, 410, 456, 290, 3),
           {"Category": [c(PR, "product_name")], "Y": [m(L, "Claims Frequency")]},
           "Claims per policy-year by product", order_by=(PR, "product_name", 1), objects=colors((f"{L}.Claims Frequency", AMBER))),
]

claims = [
    textbox("p2t", (24, 8, 396, 84, 0), ["Claims & Exceptions",
                                         "Claims by report date. Claims dated before cover, or outside it, are quarantined before Gold and are not counted here."]),
    *page_filters("p2", FILTERS),
    card("p2c0", C, "Claims Reported", 24, 100, 236, 1, "Claims reported"),
    card("p2c1", C, "Average Claim Cost", 270, 100, 236, 2, "Average claim cost (by loss date)"),
    card("p2c2", C, "Average Settlement Time", 516, 100, 236, 3, "Days to settle (closed claims)"),
    card("p2c3", C, "Fraud Referral Rate", 762, 100, 236, 4, "Referred for fraud"),
    card("p2c4", V, "Double-Insured Vehicles", 1008, 100, 248, 5, "Vehicles insured twice (all dates)"),
    visual("p2peril", "clusteredBarChart", (24, 212, 400, 488, 6),
           {"Category": [c(C, "peril")], "Y": [m(C, "Claims Reported"), m(C, "Claims Referred For Fraud")]},
           "Claims and fraud referrals by peril",
           objects=colors((f"{C}.Claims Reported", TEAL), (f"{C}.Claims Referred For Fraud", RED))),
    visual("p2cost", "clusteredColumnChart", (440, 212, 816, 236, 7),
           {"Category": [c(D, "year_month")], "Y": [m(C, "Claims Paid To Date"), m(C, "Claims Open Reserve")]},
           "Paid and still reserved, on claims reported each month", order_by=(D, "year_month", 1), categorical=True,
           objects=colors((f"{C}.Claims Paid To Date", TEAL), (f"{C}.Claims Open Reserve", GREY))),
    only_true(table("p2veh", (440, 458, 816, 242, 8),
                    [c(V, "registration"), c(V, "policy_id"), c(V, "other_policy_id"), c(V, "valid_from"), c(V, "valid_to")],
                    "Vehicles covered by two policies on overlapping dates (kept and flagged for review)",
                    renames={f"{V}.registration": "Registration", f"{V}.policy_id": "Policy", f"{V}.other_policy_id": "Also on",
                             f"{V}.valid_from": "From", f"{V}.valid_to": "To"}), V, "double_insured"),
]

recon = [
    textbox("p3t", (24, 8, 396, 84, 0), ["Reconciliation",
                                         "Each broker's bordereau against its control slip, written premium in the ledger against the policy system, and the underwriting result month by month."]),
    *page_filters("p3", RECON_FILTERS),
    card("p3c0", B, "Bordereaux Received", 24, 100, 236, 1, "Bordereaux received"),
    card("p3c1", B, "Bordereaux Not Agreeing", 270, 100, 236, 2, "Not agreeing with the control slip"),
    card("p3c2", B, "Bordereau Difference", 516, 100, 236, 3, "Lines minus control slip"),
    card("p3c3", P, "Premium Days Not Agreeing", 762, 100, 236, 4, "Days ledger and policy system differ"),
    card("p3c4", U, "Underwriting Result", 1008, 100, 248, 5, "Underwriting result (company-wide)"),
    visual("p3wf", "waterfallChart", (24, 212, 400, 488, 6), {"Category": [c(D, "year_month")], "Y": [m(U, "Underwriting Result")]},
           "Underwriting result month by month (the last bar is the total)", order_by=(D, "year_month", 1),
           objects={"labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}),
    table("p3bdx", (440, 212, 816, 236, 7),
          [c(BR, "broker_name"), c(B, "bdx_period"), c(B, "status"), m(B, "Control Slip Premium"), m(B, "Bordereau Lines Premium"),
           m(B, "Bordereau Difference"), c(B, "arrived_late")],
          "Each bordereau against its control slip",
          renames={f"{BR}.broker_name": "Broker", f"{B}.bdx_period": "Month", f"{B}.status": "Status",
                   f"{B}.Control Slip Premium": "Control slip", f"{B}.Bordereau Lines Premium": "Lines",
                   f"{B}.Bordereau Difference": "Difference", f"{B}.arrived_late": "Late"}),
    visual("p3prem", "clusteredColumnChart", (440, 458, 816, 242, 8),
           {"Category": [c(D, "full_date")], "Y": [m(P, "Ledger Premium"), m(P, "Policy System Premium")]},
           "Written premium: ledger against policy system, by day", order_by=(D, "full_date", 1),
           objects=colors((f"{P}.Ledger Premium", TEAL), (f"{P}.Policy System Premium", GREY))),
]

SECTIONS = [section("page00", "Underwriting", underwriting), section("page01", "Products & Brokers", products),
            section("page02", "Claims & Exceptions", claims), section("page03", "Reconciliation", recon)]


report = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/1.0.0/schema.json",
    "config": json.dumps({"version": "5.43", "themeCollection": {"baseTheme": {"name": "CY24SU10"}},
                          # Selecting a bar FILTERS the other visuals rather than fading them.
                          "settings": {"defaultFilterActionIsDataFilter": True}}),
    "layoutOptimization": 0,
    "sections": SECTIONS,
}

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)
with open(os.path.join(OUT, "definition.pbir"), "w", encoding="utf-8") as f:
    json.dump({"version": "4.0", "datasetReference": {"byPath": {"path": "../sm_lakecover_underwriting.SemanticModel"}}}, f, indent=2)
with open(os.path.join(OUT, ".platform"), "w", encoding="utf-8") as f:
    json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
               "metadata": {"type": "Report", "displayName": "rpt_lakecover_underwriting"},
               "config": {"version": "2.0", "logicalId": "838e7613-4e3a-590e-96dd-915c8ea230a2"}}, f, indent=2)
print("written", OUT)
