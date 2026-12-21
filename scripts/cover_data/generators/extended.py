"""The systems around the policy and the claim: renewal pricing, the national vehicle database, monthly payments,
claim decisions, suppliers and hire cars, customer care, broker authority, reserving and flood reinsurance.

Every record hangs off something the main generator made: a price check belongs to a real renewal, a job to a real
claim, a missed payment to the policy that lapsed because of it. It uses its own random stream, so adding to it never
changes the files the main generator writes.
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta

SUPPLIERS = [("GAR-01", "Millbrook Body Repairs", "vehicle_repair", 21), ("GAR-02", "Kingsmere Auto Glass", "vehicle_repair", 21),
             ("GAR-03", "Saltmarsh Motor Works", "vehicle_repair", 21), ("SUP-01", "Elmstead Drying Services", "drying", 45),
             ("SUP-02", "Ashbourne Vale Builders", "building", 60), ("SUP-03", "Lakeford Home Replacements", "contents", 14)]
HOME_TRADE = {"escape_of_water": ("SUP-01", (18, 42)), "flood": ("SUP-01", (25, 55)), "storm": ("SUP-02", (12, 55)), "fire": ("SUP-02", (30, 70)),
              "theft": ("SUP-03", (3, 16)), "accidental_damage": ("SUP-03", (3, 16))}
SUFFIX = {"csv": "csv", "ndjson": "jsonl"}


def iso(t) -> str:
    return t.isoformat() if t else ""


def at(d: date, h: int, m: int = 0) -> str:
    return (datetime(d.year, d.month, d.day) + timedelta(hours=h, minutes=m)).isoformat()


def gbp(p: int) -> str:
    return f"{'-' if p < 0 else ''}{abs(p) // 100}.{abs(p) % 100:02d}"


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def month_of(d: date) -> date:
    return d.replace(day=1)


def emit(W, landed, plant, ok, *, rng, START, END, DAYS, MONTH_ENDS, policies, claims, renewals, complaints, est_versions, high_flood, refusals,
         storm_refusal, no_reason, calm_refusal, forgotten, quarter, under_review, lapse_pol, gap_start, cancel_edge, cancel_day, taken, hidden):
    def day(n):
        return timedelta(days=n)

    def land(home, table, d, rows, header, kind="csv", hour=6):
        domain, system = home.split("/")
        rel = landed(domain, system, table, d, f"{table}_{d.isoformat()}.{SUFFIX[kind]}", hour=hour)
        header = header.split()
        if kind == "csv":
            W.csv(rel, header, rows)
        else:
            W.jsonl(rel, [{k: (None if v == "" else v) for k, v in zip(header, r)} for r in rows])

    def spread(home, table, rows, header, col, kind="csv"):
        """Land each row on the day named in ``col``; history lands in the first file."""
        i, split = header.split().index(col), defaultdict(list)
        for r in rows:
            split[max(START, min(END, date.fromisoformat(str(r[i])[:10])))].append(r)
        for d in sorted(split):
            land(home, table, d, sorted(split[d], key=lambda r: str(r[i])), header, kind)

    def live_version(pol, d):
        return next((v for v in pol["versions"] if v["vf"] <= d <= v["vt"]), None)

    # ---- policy: the renewal price against the new business price
    rows, over, same = [], renewals[len(renewals) // 2], renewals[0]
    for r in renewals:
        pol, first = r["policy"], r["policy"]
        years = 1 + (int(first["ph"][-2:]) % 6)
        fresh = r["offered"] + rng.randrange(0, 60) * 100
        if r is over:
            fresh = r["offered"] - 6400
        if r is same:
            fresh = r["offered"]
        rows.append([r["id"], pol["id"], pol["channel"], years, gbp(r["offered"]), gbp(fresh), at(r["invited"], 4, 30)])
    spread("policy/renewal_pricing", "renewal_price", rows, "renewal_id policy_id channel years_held renewal_price new_business_price priced_at", "priced_at")
    plant("12_renewal_above_new_business_price", "A loyal customer invited to renew at 64 pounds more than a new customer would pay.",
          "gold_fact_renewal_price_check", "flag", catches="price_result = 'above_new_business_price'", renewal_id=over["id"])
    if same is not over:
        ok["renewal_at_exactly_the_new_business_price"] = dict(what="A renewal priced at exactly the new business price.", contract="gold_fact_renewal_price_check",
                                                              where=f"renewal_id = '{same['id']}'", expect="price_result = 'within'")

    # ---- policy: the national database of insured vehicles
    cars = [(pol, v) for pol in policies for v in pol["vehicles"]]
    plain = [(pol, v) for pol, v in cars if pol["id"] not in taken and not pol.get("cancelled") and v["recorded"] >= START and v["vt"] > END]
    missing, late, retry = (plain[k][1] for k in (len(plain) // 4, len(plain) // 2, 3 * len(plain) // 4))
    if not missing["vf"] <= END - day(12):
        missing = next(v for _, v in plain if v["vf"] <= END - day(12))
    if late is missing or not late["vf"] <= END - day(12):
        late = next(v for _, v in plain if v is not missing and v["vf"] <= END - day(12))
    if retry in (missing, late):
        retry = next(v for _, v in plain if v is not missing and v is not late)
    ended = [(pol, v) for pol, v in cars if v["vt"] < pol["expiry"] and START <= v["vt"] < END - day(3) and pol["id"] not in taken]
    shown = ended[0][1]
    subs = []

    def send(v, pol, action, to, d, answer="accepted", why="", hour=22):
        subs.append([v["id"], pol["id"], v["reg"], action, iso(v["vf"]), iso(to), at(d, hour), answer, why])

    for pol, v in cars:
        first_to, sent = pol["expiry"], v["recorded"]
        if v is missing:
            send(v, pol, "add", first_to, sent, "rejected", "registration not recognised")
            continue
        if v is late:
            sent = v["vf"] + day(11)
        if v is retry:
            send(v, pol, "add", first_to, sent, "rejected", "cover dates overlap an existing record")
            send(v, pol, "add", first_to, sent, hour=23)
        else:
            send(v, pol, "add", first_to, sent)
        if v["vt"] < pol["expiry"] and v is not shown:
            changed = pol.get("cancelled") if pol.get("cancelled") == v["vt"] else v["vt"] + day(1)
            send(v, pol, "amend", v["vt"], max(sent, min(END, changed)), hour=23)
    subs.sort(key=lambda r: r[6])
    subs = [[f"VDS-{k + 1:07d}", *r] for k, r in enumerate(subs)]
    spread("policy/insured_vehicle_database", "vehicle_submission", subs,
           "submission_id vehicle_id policy_id registration action cover_from cover_to submitted_at answer reject_reason", "submitted_at", "ndjson")
    what = "gold_vehicle_database_check"
    plant("13_vehicle_missing_from_database", "An insured vehicle the national database rejected, and nobody sent again. Its driver can be stopped.", what, "flag",
          catches="database_result = 'missing'", vehicle_id=missing["id"])
    plant("14_vehicle_loaded_late", "A vehicle that reached the national database 11 days after cover began.", what, "flag",
          catches="database_result = 'late'", vehicle_id=late["id"])
    plant("15_vehicle_still_shown", "A vehicle whose cover ended early, still shown as insured.", what, "flag",
          catches="database_result = 'still_shown'", vehicle_id=shown["id"])
    ok["rejected_then_corrected_the_same_day"] = dict(what="A record rejected, corrected and accepted the same evening.", contract=what,
                                                      where=f"vehicle_id = '{retry['id']}'", expect="database_result = 'correct' AND rejections = 1")

    # ---- finance: monthly payments
    plans, pays, msgs, n = [], [], [], 0
    missed_at = gap_start - day(3)
    monthly = [pol for pol in policies if pol is lapse_pol or pol is cancel_edge
               or (pol["id"] not in taken and pol["inception"] > START - day(240) and pol["inception"] <= END - day(20) and rng.random() < 0.4)]
    silent = next(pol for pol in monthly if pol not in (lapse_pol, cancel_edge) and not pol.get("cancelled")
                  and START - day(150) < pol["inception"] < START - day(5) and pol["expiry"] > END)
    for pol in monthly:
        n += 1
        pid, count = f"PLN-{n:06d}", 12 if pol["line"] == "motor" else 10
        apr = 0 if n % 6 == 0 else rng.choice([12.9, 16.9, 19.9])
        money = pol["versions"][0]["premium"]
        charge = int(round(money * apr / 100 * 0.52))
        each = (money + charge) // count
        stop = gap_start if pol is lapse_pol else cancel_day if pol is cancel_edge else None
        anchor = missed_at if pol is lapse_pol else cancel_day - day(20) if pol is cancel_edge else pol["inception"] + day(rng.randrange(3, 15))
        back = 0
        while add_months(anchor, -back - 1) >= pol["inception"]:
            back += 1
        due = [add_months(anchor, k - back) for k in range(count)]
        end = min(END, pol.get("cancelled") or END, pol["expiry"])
        head = [pid, pol["id"], pol["ph"], gbp(money), gbp(charge), f"{apr:.2f}", count, iso(due[0])]
        plans.append([*head, "active", "", at(pol["sale_day"], 21)])
        if stop:
            plans.append([*head, "stopped", iso(stop), at(stop, 21)])
        elif due[-1] <= end:
            plans.append([*head, "completed", "", at(due[-1], 21)])
        recent = [k for k, d in enumerate(due) if d <= end][-2:]
        for k, d in enumerate(due):
            if d > end:
                break
            iid, amount = f"{pid}-{k + 1:02d}", money + charge - each * (count - 1) if k == count - 1 else each
            fail = d == anchor if stop else k in recent if pol is silent else rng.random() < 0.05
            pays.append([iid, pid, iso(d), gbp(amount), "failed" if fail else "collected", "not enough money in the account" if fail else "", at(d, 6)])
            if fail and not stop and pol is not silent:
                msgs.append([pid, "reminder", d + day(1)])
                again = d + day(8)
                if again <= END:
                    pays.append([iid, pid, iso(d), gbp(amount), "collected", "", at(again, 6)])
                else:
                    msgs.append([pid, "payment_help", min(END, d + day(3))])
        if pol is lapse_pol:
            msgs.append([pid, "cancellation_notice", missed_at])
            hasty = pid
        if pol is cancel_edge:
            msgs += [[pid, "reminder", anchor + day(1)], [pid, "payment_help", anchor + day(3)], [pid, "cancellation_notice", anchor + day(6)]]
            fair = pid
        if pol is silent:
            unheard = pid
    msgs = [[f"PCN-{k + 1:06d}", *m[:2], iso(m[2])] for k, m in enumerate(sorted(msgs, key=lambda m: m[2]))]
    spread("finance/instalments", "instalment_plan", plans,
           "plan_id policy_id policyholder_id amount_financed credit_charge apr instalment_count first_due_on status cover_stopped_on updated_at", "updated_at")
    spread("finance/instalments", "instalment", pays, "instalment_id plan_id due_on amount status fail_reason updated_at", "updated_at")
    spread("finance/instalments", "payment_contact", msgs, "contact_id plan_id contact_type sent_on", "sent_on", "ndjson")
    plant("16_cover_stopped_without_help", "Cover stopped three days after a missed payment, with no help offered. The loss in planted problem 2 fell in that gap.",
          "gold_fact_instalment_plan", "flag", catches="plan_result = 'stopped_without_help'", plan_id=hasty, policy_id=lapse_pol["id"])
    plant("17_missed_payments_no_contact", "Two payments missed in a row, and nobody contacted the customer.", "gold_fact_instalment_plan", "flag",
          catches="plan_result = 'missed_no_contact'", plan_id=unheard)
    ok["cover_stopped_after_help"] = dict(what="Cover stopped after a reminder, an offer of help and 14 days of notice.", contract="gold_fact_instalment_plan",
                                          where=f"plan_id = '{fair}'", expect="plan_result = 'stopped_after_help'")
    ok["interest_free_plans"] = dict(what="Plans with no interest and no charge.", contract="gold_fact_instalment_plan", where="apr = 0", expect="credit_charge = 0")

    # ---- claims: decisions
    decided, rows = {}, []
    for c in claims:
        if c["reported"] < START or c["id"] in under_review:
            continue
        home = c["pol"]["line"] == "home"
        outsourced = "outsourced_handler" if home and int(c["id"][-2:]) % 3 == 0 else "own_team"
        if c["id"] in refusals:
            decision, reason = refusals[c["id"]]
            d, agreed, how = c["closed"], 0, ""
            claimed, evidence = c["estimate"], "site_visit" if reason == "wear_and_tear" else "customer_account"
        else:
            if not c["payments"]:
                continue
            d, agreed = c["payments"][0][0] - day(2), c["estimate"] + c["extra_estimate"]
            part = home and rng.random() < 0.3
            decision, reason = ("partly_accepted", "wear_and_tear" if c["peril"] in ("storm", "escape_of_water") else "not_covered") if part else ("accepted", "")
            claimed = int(agreed * 1.2) if part else agreed
            how = ("repair" if c["peril"] in ("accident", "windscreen", "storm", "fire", "flood", "escape_of_water") else
                   "cash" if rng.random() < 0.5 or c["peril"] == "third_party" else "replacement")
            evidence = "engineer_report" if not home else rng.choice(["site_visit", "photos"])
            decided[c["id"]] = d
        told = d + day(rng.randrange(0, 3))
        rows.append([c["id"], decision, reason, gbp(claimed), gbp(agreed), how, evidence, outsourced, iso(d), iso(told) if told <= END else "", at(min(told, END), 17)])
    spread("claims/claim_decisions", "claim_decision", rows,
           "claim_id decision reason claimed_amount agreed_amount settlement evidence decided_by decided_on customer_told_on updated_at", "updated_at")
    plant("10_storm_claim_refused_wrongly", "A storm claim turned down because no storm was recorded, on a day the weather service recorded one there.",
          "gold_fact_claim_decision", "flag", catches="decision_check = 'storm_was_recorded'", claim_id=storm_refusal["id"])
    plant("18_refusal_without_reason", "A claim turned down with no reason written down.", "silver_claim_decisions_claim_decision", "quarantine",
          rule="refusal_has_reason", claim_id=no_reason["id"])
    ok["storm_claim_refused_on_a_calm_day"] = dict(what="A storm claim turned down on a day with no storm in that district.", contract="gold_fact_claim_decision",
                                                   where=f"claim_id = '{calm_refusal['id']}'", expect="decision_check = 'supported' AND storm_recorded = false")

    # ---- claims: suppliers, jobs, invoices and replacement vehicles
    garage = {e["claim"]: e["garage"][0] for items in est_versions.values() for e, _, _ in items}
    jobs = []
    for c in claims:
        if c["id"] not in decided:
            continue
        if c["id"] in garage:
            who, span = garage[c["id"]], (2, 6) if c["peril"] == "windscreen" else (8, 24)
        elif c["pol"]["line"] == "home":
            who, span = HOME_TRADE[c["peril"]]
        else:
            continue
        told = decided[c["id"]]
        begun = told + day(rng.randrange(1, 9) if span[0] > 2 else 1)
        jobs.append(dict(claim=c, who=who, told=told, begun=begun, done=max(begun, told + day(rng.randrange(*span))), amount=c["estimate"] + c["extra_estimate"]))
    wet = [j for j in jobs if j["who"] == "SUP-01" and j["told"] <= END - day(20)] or [j for j in jobs if j["who"].startswith("SUP") and j["told"] <= END - day(20)]
    stuck = next((j for j in reversed(wet) if not j["claim"]["closed"]), wet[-1])
    stuck["begun"] = stuck["done"] = None
    twice = next(j for j in jobs if j is not stuck and j["done"] and j["done"] <= END - day(14))
    job_rows, bills = [], []
    for k, j in enumerate(sorted(jobs, key=lambda j: (j["told"], j["claim"]["id"]))):
        j["id"] = f"JOB-{k + 1:06d}"
        head = [j["id"], j["claim"]["id"], j["who"], gbp(j["amount"]), iso(j["told"])]
        job_rows.append([*head, "", "", "instructed", at(j["told"], 10)])
        if j["begun"] and j["begun"] <= END:
            job_rows.append([*head, iso(j["begun"]), "", "started", at(j["begun"], 11)])
        if j["done"] and j["done"] <= END:
            job_rows.append([*head, iso(j["begun"]), iso(j["done"]), "completed", at(j["done"], 16)])
            if j["done"] + day(3) <= END:
                amount = j["amount"] - (rng.randrange(0, j["amount"] // 12) if rng.random() < 0.4 else 0)
                bills.append([f"{j['who']}-{4000 + k}", j["id"], j["who"], gbp(amount), iso(j["done"] + day(3))])
                if j is twice:
                    bills.append([f"{j['who']}-{4000 + k}A", j["id"], j["who"], gbp(amount), iso(j["done"] + day(11))])
    for d in DAYS:
        land("claims/supplier_network", "supplier", d, [[*s, at(d, 2)] for s in SUPPLIERS], "supplier_id supplier_name trade target_days updated_at", hour=2)
    spread("claims/supplier_network", "supplier_job", job_rows,
           "job_id claim_id supplier_id authorised_amount instructed_on started_on completed_on status updated_at", "updated_at")
    spread("claims/supplier_network", "supplier_invoice", bills, "invoice_id job_id supplier_id amount invoiced_on", "invoiced_on")
    plant("19_repair_never_started", "A job given to a supplier weeks ago that nobody has started. The customer is still waiting.", "gold_fact_supplier_job", "flag",
          catches="job_result = 'not_started'", job_id=stuck["id"], claim_id=stuck["claim"]["id"])
    plant("20_job_invoiced_twice", "The same job invoiced twice, under two invoice numbers.", "gold_fact_supplier_job", "flag",
          catches="invoice_result = 'invoiced_twice'", job_id=twice["id"])
    hires, bodywork = [], [j for j in jobs if j["claim"]["peril"] == "accident"]
    overrun = next((j for j in bodywork if j["done"] and j["done"] <= END - day(18)), None) or next(j for j in bodywork if j["done"] <= END)
    for k, j in enumerate(sorted(bodywork, key=lambda j: j["told"])):
        kind, rate = ("credit_hire", 6400) if j["claim"]["fault"] in ("fault", "split") else ("courtesy_car", 2700)
        if j is overrun:
            kind, rate, long_hire = "credit_hire", 6400, f"HIR-{k + 1:06d}"
        stop = min(END, j["done"] + day(17)) if j is overrun else j["done"] + day(rng.randrange(0, 2))
        head = [f"HIR-{k + 1:06d}", j["claim"]["id"], kind, gbp(rate), iso(j["told"])]
        hires.append([*head, "", at(j["told"], 12)])
        if stop <= END and j["done"] <= END:
            hires.append([*head, iso(stop), at(stop, 13)])
    spread("claims/supplier_network", "hire_vehicle", hires, "hire_id claim_id hire_type daily_rate started_on ended_on updated_at", "updated_at", "ndjson")
    plant("21_hire_car_ran_on", "A hire car paid for long after the repair was finished.", "gold_fact_hire_vehicle", "flag",
          catches="hire_result = 'ran_on'", hire_id=long_hire)

    # ---- customer: support needs and contacts
    people = []
    for c in claims:
        if c["reported"] >= START and c["id"] not in hidden and c["pol"]["person"] not in people:
            people.append(c["pol"]["person"])
    needy, need_rows, need_on = people[::4], [], {}
    for k, p in enumerate(needy):
        on = START - day(rng.randrange(5, 200))
        need_on[p["id"]] = on
        need_rows.append([f"NEED-{k + 1:04d}", p["id"], rng.choice(["health", "life_event", "resilience", "capability"]),
                          rng.choice(["phone_only", "large_print", "named_helper", "extra_time"]) if k else "phone_only", iso(on), "active", at(on, 15)])
    spread("customer/customer_care", "support_need", need_rows, "need_id policyholder_id need_type adjustment recorded_on status updated_at", "updated_at")
    talks = []
    for c in claims:
        if c["reported"] < START:
            continue
        ph = c["pol"]["ph"]
        for k, gap in enumerate((1, 6, 15)[:rng.randrange(1, 4)]):
            d = c["reported"] + day(gap)
            if d > END:
                break
            ours = k != 1
            how = "phone" if ph in need_on or not ours else rng.choice(["phone", "email", "email", "post"])
            talks.append([ph, c["id"], "to_customer" if ours else "from_customer", how, "claim_update" if ours else "chasing_claim",
                          at(d, rng.randrange(9, 18), rng.randrange(60)), "" if ours else rng.randrange(1, 28), True if ph in need_on else ""])
    for c in complaints:
        ph, d = c["p"]["id"], c["received"]
        talks.append([ph, "", "from_customer", "phone", "complaint", at(d, 10, rng.randrange(60)), rng.randrange(1, 28), True if ph in need_on else ""])
    ignored = next(t for t in talks if t[0] == needy[0]["id"] and t[2] == "to_customer")
    ignored[3], ignored[7] = "email", False
    talks = [[f"CON-{k + 1:06d}", *t] for k, t in enumerate(sorted(talks, key=lambda t: (t[5], t[0])))]
    spread("customer/customer_care", "customer_contact", talks,
           "contact_id policyholder_id claim_id direction channel topic contacted_at wait_minutes adjustment_used", "contacted_at", "ndjson")
    plant("22_support_need_ignored", "A customer who asked for phone calls only was sent an email about their claim.", "gold_support_need_check", "flag",
          catches="support_result = 'not_followed'", need_id="NEED-0001")

    # ---- distribution: what each broker may agree, and our reviews of them
    began, ends, limits = START - day(420), END + day(120), []
    k, worst = 0, None
    for broker in ("BRK-001", "BRK-002", "BRK-003"):
        for line in ("motor", "home"):
            k += 1
            risks = sorted(((max(cv[4] for cv in pol["versions"][0]["covers"] if cv[3] == "fire"), pol["id"]) for pol in policies
                            if pol["broker"] == broker and pol["line"] == line), reverse=True)
            largest = 4000000 if line == "motor" else 50000000
            if broker == "BRK-002" and line == "home":
                top = sorted({r[0] for r in risks}, reverse=True)
                largest, worst = top[1], [r[1] for r in risks if r[0] > top[1]]  # planted 23: one risk above the limit
                at_limit = next(r[1] for r in risks if r[0] == top[1])
            limits.append([f"BND-{k:03d}", broker, line, gbp(largest), gbp(6000000 if line == "motor" else 3000000), iso(began), iso(ends)])
    for d in DAYS:
        land("distribution/delegated_authority", "binding_agreement", d, [[*r, at(d, 2)] for r in limits],
             "agreement_id broker_id line largest_risk premium_limit starts_on ends_on updated_at", hour=2)
    reviews = []
    for j, (broker, done, due, findings) in enumerate((("BRK-001", START + day(21), END + day(90), 1), ("BRK-002", START - day(330), END - day(26), 3),
                                                       ("BRK-003", START + day(48), END + day(140), 0))):
        reviews.append([f"RVW-{j * 2 + 1:03d}", broker, "file_review", iso(done - day(5)), iso(done), findings, at(done, 17)])
        reviews.append([f"RVW-{j * 2 + 2:03d}", broker, "customer_outcomes", iso(due), "", 0, at(done, 17, 5)])
    spread("distribution/delegated_authority", "broker_review", reviews, "review_id broker_id review_type due_on completed_on open_findings updated_at", "updated_at")
    plant("23_broker_exceeded_authority", "A broker agreed a home worth more than its agreement allows.", "gold_fact_authority_check", "flag", count=len(worst),
          catches="authority_result = 'risk_too_large'", policy_ids=worst)
    ok["risk_exactly_at_the_limit"] = dict(what="A home worth exactly the most the broker may agree.", contract="gold_fact_authority_check",
                                           where=f"policy_id = '{at_limit}'", expect="authority_result = 'within_authority'")
    plant("25_broker_review_overdue", "A broker whose review is 26 days overdue, with three findings still open.", "gold_broker_oversight", "flag",
          catches="oversight_result = 'review_overdue'", broker_id="BRK-002")

    # ---- finance: the reserving extract, a share never claimed, and the flood scheme
    rows, short = [], None
    settled = [c for c in claims if c["id"] not in hidden]  # a claim Silver holds back is in neither side
    for v in [m for m in MONTH_ENDS if m >= START]:
        paid, cost = defaultdict(int), defaultdict(int)
        for c in settled:
            key = (c["pol"]["line"], month_of(c["loss"]))
            if c["reported"] <= v:
                cost[key] += c["estimate"] if c["id"] not in refusals else 0
                paid[key] += sum(a for d, a in c["payments"] if d <= v)
        for (line, m), p in sorted(paid.items()):
            left = p
            if v == MONTH_ENDS[-1] and short is None:
                one = next(((c, a) for c in settled for d, a in c["payments"] if (c["pol"]["line"], month_of(c["loss"])) == (line, m) and d <= v), None)
                if one:
                    left, short = p - one[1], (line, m, one[1])
            young = (v.year - m.year) * 12 + v.month - m.month < 1
            rows.append([iso(v), line, iso(m), gbp(left), gbp(max(p, int(cost[(line, m)] * (1.35 if young else 1.08)))), "expected_loss_ratio" if young else "chain_ladder"])
    spread("finance/reserving", "reserve_projection", rows, "valued_on line loss_month paid_in_extract final_cost method", "valued_on")
    plant("26_reserving_extract_incomplete", "The actuaries' extract left out a claim payment, so the estimate rests on incomplete data.", "gold_reserving_data_check",
          "flag", catches="extract_result = 'incomplete'", line=short[0], loss_month=iso(short[1]), left_out=gbp(short[2]))
    plant("24_reinsurance_never_claimed", "Our share of a claim was never asked for from the reinsurer.", "gold_reinsurance_recovery_check", "flag",
          catches="recovery_result = 'not_recovered'", claim_id=forgotten["id"], quarter=quarter)
    homes = [pol for pol in policies if pol["prop"] and pol["product"] in ("HOM-BC", "HOM-B") and pol["status"][-1][1] == "live"]
    at_risk = [pol for pol in homes if pol["person"]["district"] in high_flood]
    old = [pol for pol in at_risk if int(pol["prop"][5]) < 2009]
    new = next((pol for pol in [*at_risk, *homes] if int(pol["prop"][5]) >= 2009))
    skipped, rows = old[len(old) // 2], []
    for pol in [p for p in old if p is not skipped] + [new]:
        band = rng.choice("ABBCCCDDEEFGH")
        rows.append([f"FLD-{len(rows) + 1:06d}", pol["id"], band, gbp(21000 + 4200 * "ABCDEFGH".index(band)), iso(pol["sale_day"] + day(1) if pol["sale_day"] < END else END)])
    spread("finance/reinsurance_desk", "flood_cession", rows, "cession_ref policy_id council_tax_band ceded_premium ceded_on", "ceded_on")
    plant("27_new_home_passed_to_flood_scheme", "A home built after 2008 passed to the flood scheme, which only takes older ones.", "gold_flood_cession_check", "flag",
          catches="flood_result = 'ceded_not_eligible'", policy_id=new["id"])
    plant("28_flood_home_not_passed_on", "An older home in a high flood risk area that could have been passed to the scheme and was not.", "gold_flood_cession_check",
          "flag", catches="flood_result = 'eligible_not_ceded'", policy_id=skipped["id"])
