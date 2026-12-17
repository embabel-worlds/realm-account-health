#!/usr/bin/env python3
"""A stand-in Lago and Chatwoot in one small server: the billing and support halves of seed_crm.py's companies.

Every company here is one a join can get wrong: billed with no website, two customers of one domain in two
currencies, one company on two subdomains, a freemail address, a name one letter group away from a CRM company's,
a case with no company at all. It answers the listings the product realms read, filters as those products apply
them, GET and Chatwoot's conversation filter only.

  python3 tests/accuracy/stub_books.py 8074"""
import datetime, http.server, json, re, sys, time, urllib.parse

day = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
stamp = lambda n: day(n) + "T00:00:00Z"
PLANS = [dict(lago_id=f"p-{c}", code=c, name=n, interval=i, description=None, amount_cents=a, amount_currency=m, trial_period=None, pay_in_advance=True, created_at=stamp(-400))
         for c, n, i, a, m in (("mon", "Monthly", "monthly", 1000, "USD"), ("year", "Yearly", "yearly", 12000, "USD"), ("eur", "Monthly euro", "monthly", 900, "EUR"))]
CUSTOMERS, SUBS, INVOICES, CASES = [], [], [], []


def customer(key, name, url, currency="USD"):
    CUSTOMERS.append(dict(lago_id=f"l-{key}", external_id=key, name=name, legal_name=None, customer_type=None, email=f"ap@{key}.example", url=url, currency=currency,
                          country=None, applicable_timezone="UTC", net_payment_term=30, created_at=stamp(-300), slug=key.upper()))
    return CUSTOMERS[-1]


def sub(c, plan, status="active", ends=20):
    p = next(p for p in PLANS if p["code"] == plan)
    SUBS.append(dict(lago_id=f"s-{len(SUBS)}", external_id=f"sub-{len(SUBS)}", external_customer_id=c["external_id"], name=f"{p['name']} for {c['name']}", plan_code=plan,
                     next_plan_code=None, status=status, billing_time="anniversary", plan_amount_cents=p["amount_cents"], plan_amount_currency=p["amount_currency"],
                     subscription_at=stamp(-200), started_at=stamp(-200), current_billing_period_started_at=stamp(ends - 30),
                     current_billing_period_ending_at=day(ends) + "T23:59:59Z", ending_at=None, canceled_at=None, cancellation_reason=None,
                     terminated_at=stamp(-5) if status == "terminated" else None, created_at=stamp(-200)))


def invoice(c, cents, pay="pending", due=10, status="finalized", currency=None):
    n = len(INVOICES) + 1
    INVOICES.append(dict(lago_id=f"i-{n}", number=f"EDGE-{n:03}", customer=c, payment_status=pay, payment_overdue=pay != "succeeded" and due is not None and due < 0,
                         payment_dispute_lost_at=None, total_amount_cents=cents, total_paid_amount_cents=0, total_due_amount_cents=cents, taxes_amount_cents=0,
                         currency=currency or c["currency"], issuing_date=day((due or 0) - 30), payment_due_date=day(due) if due is not None else None, net_payment_term=30,
                         created_at=stamp(-40), invoice_type="one_off", web_url=f"http://lago/i-{n}", status=status, metadata=[]))


alpha = customer("alpha", "Edge Alpha", "https://www.edge-alpha.example/"); alpha_eur = customer("alpha-eur", "Edge Alpha", "edge-alpha.example", "EUR")
pair = customer("pair", "Edge Pair", "https://edge-pair.example"); nosite = customer("nosite", "Edge Nosite", "https://edge-nosite.example")
nourl = customer("nourl", "Edge NoUrl", None); gone = customer("gone", "Edge Gone", "https://edge-gone.example")
similar = customer("similar", "Edge Similar Ltd", "https://edge-similar-ltd.example"); names = customer("names", "EN Holdings", "https://edge-names.example")
apex = customer("sub", "Edge Sub", "https://edge-sub.example"); mail = customer("mail", "Edge Mail", "https://gmail.com")
bill = customer("billonly", "Edge Billonly", "https://edge-billonly.example"); noinv = customer("noinv", "Edge Quiet", "https://edge-quiet.example")
sub(alpha, "mon", ends=20); sub(alpha, "year", ends=200); sub(alpha, "mon", "terminated"); sub(alpha_eur, "eur", ends=40); sub(nourl, "mon"); sub(gone, "mon", ends=50)
sub(noinv, "year", ends=90); sub(names, "mon", "terminated"); sub(nosite, "mon", ends=30); sub(pair, "mon", "pending")
for c, *a in ((alpha, 10000), (alpha, 5000, "failed", -20), (alpha, 7000, "succeeded"), (alpha_eur, 7000, "pending", -40), (pair, 2500, "pending", -30), (nosite, 4000, "pending", -25),
              (nourl, 33300, "pending", -50), (nourl, 1100, "failed", -3), (gone, 900, "pending", 5), (similar, 12300, "failed", -16), (names, 8800, "pending", -15), (apex, 600),
              (mail, 4400, "failed", -60), (bill, 1500), (bill, 2500, "succeeded"), (names, 100, "pending", None)):
    invoice(c, *a)
invoice(alpha, 999900, status="draft"); invoice(alpha, 888800, "failed", -30, status="voided"); invoice(bill, 777, currency="EUR")


def case(key, subject, status="open", priority=None, opened=-10, replies=0, tags=(), said=(), closed=None, company="Edge Co"):
    attrs = dict(subject=subject, kind="bug", opened_on=day(opened), updated_on=day(opened), reply_count=replies)
    if key: attrs["account_key"] = key
    if closed is not None: attrs["closed_on"] = day(closed)
    CASES.append(dict(id=len(CASES) + 1, status=status, priority=priority, custom_attributes=attrs, labels=list(tags), waiting_since=0, created_at=1790000000, last_activity_at=1790000000 + len(CASES),
                      meta=dict(sender=dict(name="Edge Person", email=f"who@{key or 'nowhere.example'}", additional_attributes=dict(company_name=company))), said=list(said)))


C, A = 0, 1
case("edge-alpha.example", "Export fails", priority="urgent", opened=-90, replies=20, tags=("area-export",), said=((C, "It broke."), (A, "Looking."), (C, "Still broken, escalate.")), company="Edge Alpha")
case("edge-alpha.example", "Colour is off", priority="low", opened=-2, replies=3, said=((A, "How can we help?"),), company="Edge Alpha")
case("edge-alpha.example", "Waiting on them", "pending", company="Edge Alpha"); case("edge-alpha.example", "Put off", "snoozed", "high", company="Edge Alpha")
case("edge-alpha.example", "Fixed one", "resolved", closed=-1, company="Edge Alpha")
case("edge-pair.example", "Export slow", priority="high", opened=-60, replies=16, tags=("area-export", "area-login"), said=((C, "Slow."),), company="Edge Pair")
case("edge-nosite.example", "Cannot log in", opened=-70, replies=5, tags=("area-login",), said=((C, "No."),), company="Edge Nosite")
case("edge-caseonly.example", "Who are they", priority="high", replies=2, tags=("area-login",), company="Edge Caseonly")
case(None, "Nobody's case", priority="urgent", replies=30, tags=("area-login",), said=((C, "Hello?"),)); case("gmail.com", "From a free address", replies=1)
case("EDGE-NAMES.example", "Shouted domain", priority="medium", replies=4, company="Edge Names")
case("shop.edge-sub.example", "On the shop's domain", opened=-80, replies=0, company="Edge Sub"); case("edge-gone.example", "Old friend", opened=-20, replies=1, company="Edge Gone")
case("edge-quiet.example", "Only a lead", opened=-5, company="Edge Quiet"); case("edge-similar.example", "Named alike", opened=-100, company="Edge Similar")
case(None, "Nobody's fixed case", "resolved", closed=-3)


def lago(path, q):
    one = lambda k: q.get(k, [None])[0]
    term = (one("search_term") or "").lower()
    if path == "/customers":
        return "customers", [c for c in CUSTOMERS if one("external_id") in (None, c["external_id"]) and (not term or any(term in (c[f] or "").lower() for f in ("name", "external_id", "email", "url")))]
    if path == "/plans": return "plans", PLANS
    if path == "/subscriptions":
        want = q.get("status[]") or ["active"]
        return "subscriptions", [s for s in SUBS if s["status"] in want and one("external_customer_id") in (None, s["external_customer_id"]) and one("plan_code") in (None, s["plan_code"])
                                 and one("currency") in (None, s["plan_amount_currency"]) and one("external_id") in (None, s["external_id"])]
    if path == "/invoices":
        return "invoices", [i for i in INVOICES if one("status") in (None, i["status"]) and one("payment_status") in (None, i["payment_status"]) and one("currency") in (None, i["currency"])
                            and one("external_customer_id") in (None, i["customer"]["external_id"]) and one("invoice_type") in (None, i["invoice_type"])
                            and (one("issuing_date_from") or "") <= i["issuing_date"] <= (one("issuing_date_to") or "9")
                            and (one("payment_overdue") is None or i["payment_overdue"] == (one("payment_overdue") == "true")) and (not term or term in i["number"].lower() or term in i["customer"]["name"].lower())]
    return None, None


def holds(c, f):
    field = {"account_key": "account_key", "opened_on": "opened_on", "updated_on": "updated_on", "closed_on": "closed_on"}.get(f["attribute_key"])
    v = c["custom_attributes"].get(field) if field else c[f["attribute_key"]]
    want = f["values"] if isinstance(f["values"], list) else [f["values"]]
    if f["filter_operator"] == "equal_to":
        return f["attribute_key"] == "status" and want == ["all"] or str(v or "").lower() in [str(w).lower() for w in want]
    return v is not None and (v > want[0] if f["filter_operator"] == "is_greater_than" else v < want[0])


class Stub(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    log_message = lambda *_: None

    def reply(self, body, code=200):
        raw = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path); q = urllib.parse.parse_qs(url.query); path = url.path.removeprefix("/api/v1")
        page = int(q.get("page", ["1"])[0])
        if m := re.fullmatch(r"/accounts/1/conversations/(\d+)/messages", path):
            c = CASES[int(m[1]) - 1]
            return self.reply({"payload": [dict(id=c["id"] * 100 + n, content=text, message_type=who, private=False, created_at=1790000000 + n) for n, (who, text) in enumerate(c["said"])]})
        if path == "/accounts/1/conversations":
            return self.reply({"data": {"meta": {"all_count": len(CASES)}, "payload": CASES[(page - 1) * 25: page * 25]}})
        key, found = lago(path, q)
        if path.startswith("/plans/"):
            return self.reply({"plan": next(p for p in PLANS if p["code"] == path[7:])})
        if not key: return self.reply({"error": "not found"}, 404)
        size = int(q.get("per_page", ["20"])[0]); last = -(-len(found) // size)
        self.reply({key: found[(page - 1) * size: page * size], "meta": {"current_page": page, "next_page": page + 1 if page < last else None, "total_pages": last, "total_count": len(found)}})

    def do_POST(self):
        url = urllib.parse.urlsplit(self.path); page = int(urllib.parse.parse_qs(url.query).get("page", ["1"])[0])
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not url.path.endswith("/conversations/filter"): return self.reply({"error": "read only"}, 403)
        found = [c for c in CASES if all(holds(c, f) for f in body["payload"])]
        self.reply({"meta": {"all_count": len(found)}, "payload": found[(page - 1) * 25: page * 25]})


print(f"stub books on {sys.argv[1]}: {len(CUSTOMERS)} customers, {len(SUBS)} subscriptions, {len(INVOICES)} invoices, {len(CASES)} cases", flush=True)
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Stub).serve_forever()
