#!/usr/bin/env python3
"""Does every view say what it covers, and cover what it says, across three systems?

  ROWS    Are its rows what the CRM, the helpdesk and billing hold? Each system's records are read whole from its own
          listings (sources.py) and the rows each view's DESCRIPTION promises are worked out here: never from the
          view's Cypher, nor from another view. Companies are joined on their domain and on nothing else.
  SAID    What does it leave out, how many records is that in this book, and does its description say so, early and
          without claiming to be the answer?
  LOST    Which records join to no account, by which key, and is each one in the view or told to its reader?

  APPLIANCE=... AUTH=user:pass ODOO=... ODOO_KEY=... LAGO=... LAGO_API_KEY=... CHATWOOT=... CHATWOOT_API_TOKEN=... \\
    python3 tests/accuracy/verify_accuracy.py [--view Name] [--json out.json]

It only reads, and calls no model: of the views that do, the statement is run up to the model call, so what the
model would be shown is checked and what it says is not. A tidy book joins every company in every system and proves
little: run it on seed_crm.py's companies and stub_books.py's books too. REALM_DIR is the realm whose files are read.
TRUTH=<file> keeps the systems' records for an hour; THREADS=1 reads the support threads as well."""
import base64, collections, datetime, json, os, re, sys, urllib.error, urllib.request
import yaml
import sources
from sources import key

HERE = os.path.dirname(os.path.abspath(__file__))
REALM = os.environ.get("REALM_DIR", os.path.join(HERE, "..", ".."))
APPLIANCE = os.environ.get("APPLIANCE", "http://127.0.0.1:11043").rstrip("/")
AUTH = "Bearer " + os.environ["TOKEN"] if os.environ.get("TOKEN") else "Basic " + base64.b64encode(os.environ["AUTH"].encode()).decode()
exec(open(os.path.join(HERE, "..", "lib", "short.py")).read())
TODAY = datetime.date.today()
plus = lambda d, n: (datetime.date.fromisoformat(d[:10]) + datetime.timedelta(days=n)).isoformat()


def post(path, body):
    req = urllib.request.Request(APPLIANCE + path, data=json.dumps(body).encode(), headers={"Authorization": AUTH, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read().decode(), strict=False)
    except urllib.error.HTTPError as e:
        return {"status": "REFUSED", "error": e.read().decode()[:300]}


class Any(frozenset):
    """A value the sources leave open: the account's name, where two systems or two records give it different ones."""


# ── The systems' records, and the one join there is ─────────────────────────────────────────────────────────
T = sources.truth()
COMPANY = {c["id"]: c for c in T["crm"]["companies"]}
LISTED = [c for c in T["crm"]["companies"] if c["active"]]
DEALS = [d for d in T["crm"]["deals"] if d["qualified"]]
CUSTOMER = {c["id"]: c for c in T["billing"]["customers"]}
INVOICES, SUBS, CASES = T["billing"]["invoices"], T["billing"]["subscriptions"], T["support"]["cases"]
OPEN = [c for c in CASES if c["status"] == "open"]
UNPAID = [i for i in INVOICES if i["pay"] != "succeeded"]


def by(rows, f):
    out = collections.OrderedDict()
    for r in rows:
        out.setdefault(f(r), []).append(r)
    return out


crm_key = lambda cid: key(COMPANY[cid]["website"]) if cid in COMPANY and COMPANY[cid]["active"] else None
bill_key = lambda r: key(CUSTOMER[r["customer"]]["website"])
PUT_AWAY = {key(c["website"]) for c in T["crm"]["companies"] if not c["active"]} - {None}
CRM_OF = by([c for c in LISTED if key(c["website"])], lambda c: key(c["website"]))
BILL_OF = by([c for c in CUSTOMER.values() if key(c["website"])], lambda c: key(c["website"]))
CASES_OF = by([c for c in CASES if key(c["domain"])], lambda c: key(c["domain"]))
OPEN_OF = by([c for c in OPEN if key(c["domain"])], lambda c: key(c["domain"]))
ACCOUNTS = set(CRM_OF) | set(BILL_OF) | set(CASES_OF)


def named(k):
    """What an account may be called: the CRM's name when it has one, else whatever billing or the helpdesk call it."""
    return Any(c["name"] for c in CRM_OF[k]) if k in CRM_OF else Any([c["name"] for c in BILL_OF.get(k, [])] + [c["company"] for c in CASES_OF.get(k, [])])


total = lambda xs: round(sum(xs), 2)
NO_SITE, NO_DOMAIN = "billing holds no company website for it", "the case carries no company domain"
case_why = lambda c: NO_DOMAIN if not c["domain"] else "a free mail or malformed domain: " + c["domain"]


def deal_why(d):
    c = COMPANY.get(d["company"])
    if not c or not c["active"]:
        return None, "the deal is filed on no company the CRM lists"
    return c["name"], "the CRM holds no website for it" if not c["website"] else "its website is not a company domain: " + c["website"]


# ── What each description promises ──────────────────────────────────────────────────────────────────────────
def known():
    n = lambda f: sum(f(k) for k in ACCOUNTS)
    return [{"crmCompanies": len(LISTED), "billingCustomers": len(CUSTOMER), "supportCases": len(CASES), "accounts": len(ACCOUNTS),
             "crmCompaniesWithNoAccount": sum(not key(c["website"]) for c in LISTED), "billingCustomersWithNoAccount": sum(not key(c["website"]) for c in CUSTOMER.values()),
             "supportCasesWithNoAccount": sum(not key(c["domain"]) for c in CASES), "accountsInCrm": len(CRM_OF), "accountsInBilling": len(BILL_OF), "accountsInSupport": len(CASES_OF),
             "accountsInAllThree": n(lambda k: k in CRM_OF and k in BILL_OF and k in CASES_OF)}]


def systems(missingFrom=""):
    lacking = {"crm": CRM_OF, "billing": BILL_OF, "helpdesk": CASES_OF}
    names = lambda rows: sorted({r["name"] for r in rows})
    return [{"accountKey": k, "inCrm": k in CRM_OF, "inBilling": k in BILL_OF, "inSupport": k in CASES_OF, "crmNames": names(CRM_OF.get(k, [])), "billingNames": names(BILL_OF.get(k, [])),
             "supportCases": len(CASES_OF.get(k, [])), "namesDiffer": k in CRM_OF and k in BILL_OF and not set(names(BILL_OF[k])) <= set(names(CRM_OF[k]))}
            for k in sorted(ACCOUNTS) if not missingFrom or k not in lacking[missingFrom]]


def unmatched():
    same = lambda n: sorted([key(c["website"]) for c in LISTED + list(CUSTOMER.values()) if key(c["website"]) and c["name"] == n])
    why = lambda c: "no website" if not c["website"] else "its website is not a company domain: " + c["website"]
    return ([{"system": "CRM", "record": c["name"], "reason": why(c), "sameNameAccounts": same(c["name"])} for c in LISTED if not key(c["website"])]
            + [{"system": "billing", "record": c["name"], "reason": "no company website", "sameNameAccounts": same(c["name"])} for c in CUSTOMER.values() if not key(c["website"])]
            + [{"system": "helpdesk", "record": c["subject"], "reason": "no company domain" if not c["domain"] else "a free mail or malformed domain: " + c["domain"], "sameNameAccounts": []}
               for c in CASES if not key(c["domain"])])


def by_case(rows, columns):
    out = []
    for (k, why), g in by(rows, lambda c: (key(c["domain"]), None if key(c["domain"]) else case_why(c))).items():
        out.append({"accountKey": k, "account": named(k) if k else None, **columns(sorted(g, key=lambda c: c["id"])), "noAccountBecause": why})
    return out


high = lambda g: sum(c["priority"] in ("urgent", "high") for c in g)
longest = lambda g: max((c["replies"] or 0) for c in g)
first_open = lambda g: min((c["opened"] for c in g if c["opened"]), default=None)
open_counts = lambda: by_case(OPEN, lambda g: {"openCases": len(g), "longestThread": longest(g), "firstOpened": first_open(g)})
high_counts = lambda: by_case([c for c in OPEN if c["priority"] in ("urgent", "high")], lambda g: {
    "highPriorityCases": len(g), "urgentCases": sum(c["priority"] == "urgent" for c in g), "highCases": sum(c["priority"] == "high" for c in g)})
open_cases = lambda: by_case(OPEN, lambda g: {"openCases": len(g), "highPriority": high(g), "longestThread": longest(g), "firstOpened": first_open(g),
                                              "subjects": [c["subject"] for c in g], "caseIds": [c["id"] for c in g]})
resolved = lambda: by_case([c for c in CASES if c["status"] == "resolved"], lambda g: {
    "resolvedCases": len(g), "lastResolved": max((c["closed"] for c in g if c["closed"]), default=None), "subjects": [c["subject"] for c in g]})


DOMAIN_SHAPED = re.compile(r"[^\s./@:,]+(\.[^\s./@:,]+)+")
NOT_A_KEY = lambda k: f'NOT AN ACCOUNT KEY: nothing can be concluded about "{k}" from it. Find the account first with HealthFindAccount, by the company full name, then ask again with the accountKey it returns'
UNKNOWN_KEY = lambda k: f'UNKNOWN ACCOUNT KEY: no account is held under "{k}", so nothing can be concluded about a company from this. Check its domain with HealthFindAccount, by the company full name'


def refused(k):
    """What a view says INSTEAD of an answer about the company: the argument is no domain, or no account is held under it. None for a key an account holds."""
    return None if k in ACCOUNTS else UNKNOWN_KEY(k) if DOMAIN_SHAPED.fullmatch(k) else NOT_A_KEY(k)


def cases_for(accountKey, status=""):
    rows = [c for c in CASES if c["domain"] == accountKey and status in ("", c["status"])]
    return [{"accountKey": accountKey, "casesFound": len(rows), "answer": "found" if rows else refused(accountKey) or "THE HELPDESK HAS NO SUCH CASE UNDER THIS DOMAIN", "caseId": c and c["id"],
             "status": c and c["status"], "subject": c and c["subject"], "priority": c and c["priority"], "openedOn": c and c["opened"], "closedOn": c and c["closed"], "replies": c and c["replies"]}
            for c in rows or [None]]


def by_bill(rows, more, columns):
    """One row per account, or per customer no account could be made from, split by what may never be added."""
    out = []
    for (k, name, *split), g in by(rows, lambda r: (bill_key(r), None if bill_key(r) else CUSTOMER[r["customer"]]["name"], *[r[m] for m in more])).items():
        out.append({"accountKey": k, "account": named(k) if k else name, "billedAs": sorted({CUSTOMER[r["customer"]]["name"] for r in g}), **dict(zip(more, split)),
                    **columns(g), "noAccountBecause": None if k else NO_SITE})
    return out


receivables = lambda: by_bill(UNPAID, ["currency"], lambda g: {"unpaidInvoices": len(g), "failedInvoices": sum(i["pay"] == "failed" for i in g), "owed": total(i["owed"] for i in g),
                                                             "invoices": sorted(i["number"] for i in g)})


def billed():
    never = [{"customer": c["id"], "currency": c["currency"], "number": None, "pay": None} for c in CUSTOMER.values() if c["id"] not in {i["customer"] for i in INVOICES}]
    return by_bill(INVOICES + never, ["currency"], lambda g: {"invoices": sum(i["number"] is not None for i in g), "paidInvoices": sum(i["pay"] == "succeeded" for i in g)})


recurring = lambda: by_bill(SUBS, ["currency", "interval"], lambda g: {"activeSubscriptions": len(g), "perPeriod": total(s["amount"] for s in g),
                                                                       "nextRenewal": min(plus(s["ends"], 1) for s in g), "products": sorted(s["product"] for s in g)})


def pipeline():
    out = []
    for (k, name, why, cur), g in by(DEALS, lambda d: (crm_key(d["company"]), *((None, None) if crm_key(d["company"]) else deal_why(d)), d["currency"])).items():
        of = lambda s: [d for d in g if d["status"] == s]
        out.append({"accountKey": k, "account": named(k) if k else name, "currency": cur, "openPipeline": total(d["amount"] for d in of("open")),
                    **{f"{s}Deals": len(of(s)) for s in ("open", "won", "lost", "archived")}, "openDealNames": sorted(d["title"] for d in of("open")),
                    "nextClose": min((d["closeOn"] for d in of("open") if d["closeOn"]), default=None),
                    "crmRecords": len({d["company"] for d in g if d["company"] in COMPANY and COMPANY[d["company"]]["active"]}), "noAccountBecause": why})
    return out


def crm_records():
    why = lambda c: None if key(c["website"]) else "the CRM holds no website for it" if not c["website"] else "its website is not a company domain: " + c["website"]
    return [{"accountKey": key(c["website"]), "account": named(key(c["website"])) if key(c["website"]) else None, "crmName": c["name"], "noAccountBecause": why(c)} for c in LISTED]


def notes(where):
    out = []
    for n in T["crm"]["notes"]:
        person = T["crm"]["people"].get(str(n["on"]))
        deal = next((d for d in T["crm"]["deals"] if d["id"] == n["on"]), None) if n["model"] == "crm.lead" and where == "a deal" else None
        cid, subject = {"the company": (n["on"], COMPANY.get(n["on"], {}).get("name")), "a contact": (person and person["company"], person and person["name"]),
                        "a deal": (deal and deal["company"], deal and deal["title"])}[where]
        if (n["model"] == "crm.lead") == (where == "a deal") and subject and crm_key(cid) in OPEN_OF:
            out.append({"accountKey": crm_key(cid), "writtenOn": where, "subject": subject, "date": n["day"], "body": n["body"]})
    return out


def selling():
    out = []
    for (k, cur), g in by([d for d in DEALS if d["status"] == "open" and crm_key(d["company"]) in OPEN_OF], lambda d: (crm_key(d["company"]), d["currency"])).items():
        out.append({"accountKey": k, "account": named(k), "openCases": len(OPEN_OF[k]), "longestThread": longest(OPEN_OF[k]), "subjects": [c["subject"] for c in sorted(OPEN_OF[k], key=lambda c: c["id"])],
                    "openPipeline": total(d["amount"] for d in g), "currency": cur, "deals": sorted(d["title"] for d in g)})
    return out


owing = lambda: [{"accountKey": k, "account": named(k), "unpaidInvoices": len(g), "owed": total(i["owed"] for i in g), "currency": cur, "openCases": len(OPEN_OF[k]),
                  "subjects": [c["subject"] for c in sorted(OPEN_OF[k], key=lambda c: c["id"])]}
                 for (k, cur), g in by([i for i in UNPAID if bill_key(i) in OPEN_OF], lambda i: (bill_key(i), i["currency"])).items()]
revenue = lambda: [{"accountKey": k, "account": named(k), "openCases": len(OPEN_OF[k]), "highPriority": high(OPEN_OF[k]), "longestThread": longest(OPEN_OF[k]), "perPeriod": total(s["amount"] for s in g),
                    "currency": cur, "interval": iv, "nextRenewal": min(plus(s["ends"], 1) for s in g)}
                   for (k, cur, iv), g in by([s for s in SUBS if bill_key(s) in OPEN_OF], lambda s: (bill_key(s), s["currency"], s["interval"])).items()]


def unknown():
    return [{"accountKey": key(c["website"]), "account": named(key(c["website"])), "billedAs": c["name"], "billingEmail": c["email"], "billedSince": c["since"][:10],
             "crmRecord": "archived" if key(c["website"]) in PUT_AWAY else "none",
             "crmCompaniesOfThisName": sorted(f"{x['name']} ({x['website'] or 'no website'}{'' if x['active'] else ', archived'})" for x in T["crm"]["companies"] if x["name"] == c["name"])}
            for c in CUSTOMER.values() if key(c["website"]) and key(c["website"]) not in CRM_OF]


def find(name, partial=False):
    called = {k: sorted(named(k))[0] if named(k) else None for k in ACCOUNTS}  # only asked of names one system gives
    near = sorted((k for k in ACCOUNTS if name.lower() in (called[k] or "").lower() or name.lower() in k), key=lambda k: (abs(len(called[k] or k) - len(name)), k))
    exact = [k for k in near if called[k] == name or k == name]
    row = lambda k: {"match": "exact" if k in exact else "a different company", "accountKey": k, "account": called[k], "exactName": k in exact, "otherAccounts": [] if partial or exact else None}
    rows = near if partial and near else exact
    return [row(k) for k in rows] or [{"match": "NO ACCOUNT HAS THIS EXACT NAME", "accountKey": None, "account": None, "exactName": False,
                                       "otherAccounts": [] if partial else [f"{called[k] or ''} ({k})" for k in near[:5]]}]


def receivables_for(accountKey):
    customers = sorted(c["name"] for c in BILL_OF.get(accountKey, []))
    rows = [i for i in UNPAID if bill_key(i) == accountKey]
    return [{"accountKey": accountKey, "answer": refused(accountKey) or "NOT A BILLING CUSTOMER UNDER THIS DOMAIN" if not customers else "owed" if i else "nothing owed", "invoice": i and i["number"],
             "paymentStatus": i and i["pay"], "owed": i and i["owed"], "currency": i and i["currency"], "dueOn": i and i["due"], "billedAs": sorted(set(customers))} for i in rows or [None]]


def pipeline_for(accountKey):
    companies = sorted({c["name"] for c in CRM_OF.get(accountKey, [])})
    rows = [d for d in DEALS if crm_key(d["company"]) == accountKey]
    return [{"accountKey": accountKey, "answer": refused(accountKey) or "NO CRM RECORD UNDER THIS DOMAIN" if not companies else "deals" if d else "no deals", "deal": d and d["title"], "status": d and d["status"],
             "stage": d and d["stage"], "amount": d and d["amount"], "currency": d and d["currency"], "probability": d and d["probability"], "closeOn": d and d["closeOn"], "crmCompanies": companies} for d in rows or [None]]


def recurring_for(accountKey):
    customers = sorted({c["name"] for c in BILL_OF.get(accountKey, [])})
    rows = [s for s in SUBS if bill_key(s) == accountKey]
    return [{"accountKey": accountKey, "answer": refused(accountKey) or "NOT A BILLING CUSTOMER UNDER THIS DOMAIN" if not customers else "active" if s else "no active subscription", "product": s and s["product"],
             "amount": s and s["amount"], "currency": s and s["currency"], "interval": s and s["interval"], "renewsOn": s and plus(s["ends"], 1), "billedAs": customers} for s in rows or [None]]


def risk():
    out = {}
    for k in ACCOUNTS:
        cases, unpaid = OPEN_OF.get(k, []), [i for i in UNPAID if bill_key(i) == k]
        renewals = [r for r in (plus(s["ends"], 1) for s in SUBS if bill_key(s) == k) if TODAY.isoformat() <= r <= plus(TODAY.isoformat(), 120)]
        long = [c["replies"] for c in cases if (c["replies"] or 0) >= 15]
        out[k] = {"unpaidWhileWaiting": len(unpaid) if cases else 0, "openDealsWhileWaiting": sum(crm_key(d["company"]) == k and d["status"] == "open" and d["amount"] > 0 for d in DEALS) if cases else 0,
                  "failedPayments": sum(i["pay"] == "failed" for i in unpaid), "renewsOn": min(renewals, default=None) if cases else None, "longestThread": max(long, default=None),
                  "highPriorityCases": high(cases), "unknown": k in BILL_OF and k not in CRM_OF}
    return {k: {a: v or None for a, v in r.items()} for k, r in out.items() if any(r.values())}


RISK = risk()
BUSY = {crm_key(p) for p in T["crm"]["followUps"]} - {None}
MEET = {crm_key(p) for m in T["crm"]["meetings"] if m["start"] >= TODAY.isoformat() for p in m["with"]} - {None}


def at_risk(account=""):
    return [{"accountKey": k, "account": named(k), **{a: v for a, v in r.items() if a != "unknown"}, "billedButUnknownToCrm": r["unknown"], "reasons": sum(v is not None for v in r.values())}
            for k, r in RISK.items() if account in ("", k)]


steward = lambda: [{"accountKey": k, "account": named(k), **{a: v for a, v in r.items() if a != "unknown"}, "unknownToCrm": r["unknown"]} for k, r in RISK.items() if k not in BUSY]
no_call = lambda: [{"accountKey": k, "account": named(k), "renewsOn": r["renewsOn"]} for k, r in RISK.items() if r["renewsOn"] and r["renewsOn"] <= plus(TODAY.isoformat(), 60) and k not in MEET]


def invoice_row(i, *more):
    k, name = bill_key(i), CUSTOMER[i["customer"]]["name"]
    return {"accountKey": k, "account": named(k) if k else name, "billedAs": name, "invoice": i["number"], "owed": i["owed"], "currency": i["currency"], **{m: i[f] for m, f in more}, "noAccountBecause": None if k else NO_SITE}


unchased = lambda: [invoice_row(i, ("dueOn", "due"), ("paymentStatus", "pay")) for i in UNPAID if i["due"] and i["due"] < plus(TODAY.isoformat(), -14) and bill_key(i) not in BUSY]
failed = lambda: [invoice_row(i) for i in UNPAID if i["pay"] == "failed"]


def won_unbilled():
    active, out = {bill_key(s) for s in SUBS}, []
    for (k, name, why, cur), g in by([d for d in T["crm"]["deals"] if d["status"] == "won"], lambda d: (crm_key(d["company"]), *((None, None) if crm_key(d["company"]) else deal_why(d)), d["currency"])).items():
        if k is None or k not in active:
            out.append({"accountKey": k, "account": named(k) if k else name, "currency": cur, "wonDeals": sorted(d["title"] for d in g), "wonValue": total(d["amount"] for d in g),
                        "inBilling": k in BILL_OF if k else None, "noAccountBecause": why})
    return out


AREAS = by([(t, c) for c in OPEN if key(c["domain"]) for t in c["tags"] if t.startswith("area-")], lambda x: x[0])
shared = lambda: [{"area": a, "accounts": len(ks), "openCases": len(g), "accountKeys": sorted(ks)} for a, g in AREAS.items() for ks in [{key(c["domain"]) for _, c in g}] if len(ks) >= 2]


def shared_for(accountKey):
    mine, others = {a for a, g in AREAS.items() if accountKey in {key(c["domain"]) for _, c in g}}, collections.defaultdict(set)
    for a in mine:
        for _, c in AREAS[a]:
            others[key(c["domain"])].add(a)
    return [{"accountKey": accountKey, "answer": "shared", "otherKey": k, "otherAccount": named(k), "shared": len(v), "areas": sorted(v)} for k, v in others.items() if k != accountKey] or [
        {"accountKey": accountKey, "answer": "nobody else" if mine else refused(accountKey) or "THIS ACCOUNT HAS NO OPEN CASE WITH AN AREA", "otherKey": None, "otherAccount": None, "shared": 0, "areas": []}]


withheld = lambda: [{"accountKey": k, "customer": named(k), "invoice": i["number"], "owed": i["owed"], "currency": i["currency"], "dueOn": i["due"], "caseSubject": c["subject"], "caseOpenedOn": c["opened"], "caseId": c["id"]}
                    for i in UNPAID for k in [bill_key(i)] if k and i["due"] for c in OPEN_OF.get(k, []) if c["opened"] and c["opened"] <= i["due"]]


def triage():
    """What the judge is shown: which cases, and how much of each the customer wrote."""
    top = sorted(OPEN, key=lambda c: (-(c["replies"] or 0), c["id"]))[:150]
    return [{"accountKey": key(c["domain"]), "caseId": c["id"], "subject": c["subject"], "customerMessages": len(c["said"]), "impact": "".join(" | " + s for s in c["said"][:1] + c["said"][1:][-7:]),
             "mood": "".join(" | " + s for s in c["said"][-3:]), "openCasesInAll": len(OPEN)} for c in top if c["said"]] if os.environ.get("THREADS") else None


def awareness():
    top = sorted(OPEN_OF, key=lambda k: (-longest(OPEN_OF[k]), k))[:150]
    body = collections.defaultdict(set)
    for where in ("the company", "a deal", "a contact"):
        for n in notes(where):
            body[n["accountKey"], where].add(n["body"])
    count = lambda k: sum(len(body[k, w]) for w in ("the company", "a deal", "a contact"))
    return [{"accountKey": k, "account": named(k), "openCases": len(OPEN_OF[k]), "noteCount": count(k), "subjects": sorted(c["subject"] for c in OPEN_OF[k]), "accountsInAll": len(OPEN_OF)} for k in top if k in CRM_OF]


# ── The arguments, chosen from the book by what they test ───────────────────────────────────────────────────
first = lambda ks: next(iter(sorted(ks)), None)
KEYS = list(dict.fromkeys(k for k in [first(set(CRM_OF) & set(BILL_OF) & set(OPEN_OF)), first(set(BILL_OF) - set(CRM_OF)), first(set(CASES_OF) - set(CRM_OF) - set(BILL_OF)), first(set(CRM_OF) - set(BILL_OF) - set(CASES_OF)),
                                      next((k for k in sorted(BILL_OF) if len(BILL_OF[k]) > 1), None), next((k for k in sorted(CRM_OF) if len(CRM_OF[k]) > 1), None),
                                      first({bill_key(i) for i in INVOICES if bill_key(i)} - {bill_key(i) for i in UNPAID}), "no-such-company.example"] if k))
ONE_NAME = {k: next(iter(named(k))) for k in ACCOUNTS if len(named(k)) == 1 and next(iter(named(k)))}
COUNT = collections.Counter(ONE_NAME.values())
FOUND = [n for n in [first(n for n in COUNT if COUNT[n] == 1 and not any(n.lower() in o.lower() for o in COUNT if o != n)), first(n for n in COUNT if COUNT[n] > 1)] if n]
# What a client has been seen to pass where a domain belongs: a company's display name, a name with spaces and a legal suffix, a word, a URL.
BAD_KEYS = FOUND[:1] + ["No Such Company Ltd.", "acmecorp", "https://no-such-company.example/"]
ASKINGS = [{"accountKey": k} for k in KEYS + BAD_KEYS]
left = lambda rows: len(rows)
STATUS = lambda *s: sum(c["status"] in s for c in CASES)
NOT_OPEN = ("pending and resolved cases", STATUS("pending", "resolved"), r"pending and resolved|pending cases|resolved")
NO_CASE_KEY = ("cases with no account", sum(not key(c["domain"]) for c in CASES), r"no account|no domain|none at all|not hold under one domain")
NO_BILL_KEY = ("billing customers with no account", sum(not key(c["website"]) for c in CUSTOMER.values()), r"no account|no domain|no company website|or none")
NO_CRM_KEY = ("CRM companies with no account", sum(not key(c["website"]) for c in LISTED), r"no account|no domain|no website|or none|under its domain|under their domain")
LEADS = ("leads not yet qualified", sum(not d["qualified"] for d in T["crm"]["deals"]), r"not yet qualified|unqualified")
GONE = ("companies archived in the CRM", sum(not c["active"] for c in T["crm"]["companies"]), r"archived in the CRM|the CRM has archived")
PAID = ("paid invoices", len(INVOICES) - len(UNPAID), r"paid")
DRAFT = ("invoices that are not bills: drafts, voided", T["billing"].get("otherInvoices", "-"), r"draft")
TWO = [NO_CASE_KEY, NOT_OPEN]
AWAY = lambda what, said: (f"{what} the CRM has archived", T["crm"].get("archived", {}).get({"people": "people", "follow-ups": "followUps", "meetings": "meetings"}[what], "-"), said)
LOGGED = ("entries the CRM logged itself", T["crm"].get("logged", "-"), r"system|logged")
CUR = ("more than one currency", len({i["currency"] for i in INVOICES}), r"currenc")
IVS = ("more than one billing interval", len({s["interval"] for s in SUBS}), r"interval|month")
INACTIVE = ("subscriptions not active: ended, or yet to start", T["billing"].get("otherSubscriptions", "-"), r"not active|ended|no active")
VIEWS = {
    "HealthKnownAccounts": (known, [{}], [NO_CASE_KEY, NO_BILL_KEY, NO_CRM_KEY, GONE], None),
    "HealthAccountSystems": (systems, [{}, {"missingFrom": "crm"}, {"missingFrom": "billing"}, {"missingFrom": "helpdesk"}], [NO_CASE_KEY, GONE], None),
    "HealthUnmatchedRecords": (unmatched, [{}], [GONE], None),
    "HealthOpenCaseCountsByAccount": (open_counts, [{}], TWO, lambda r: -r["openCases"]),
    "HealthHighPriorityCaseCountsByAccount": (high_counts, [{}], TWO + [("open cases of lower priority", sum(c["priority"] not in ("urgent", "high") for c in OPEN), r"medium")], lambda r: -r["highPriorityCases"]),
    "HealthOpenCasesByAccount": (open_cases, [{}], TWO, lambda r: -r["openCases"]),
    "HealthResolvedCasesByAccount": (resolved, [{}], [NO_CASE_KEY, ("open and pending cases", STATUS("open", "pending"), r"open and pending")], None),
    "HealthCasesForAccount": (cases_for, ASKINGS + [{"accountKey": KEYS[0], "status": s} for s in ("open", "pending", "resolved")], [NO_CASE_KEY], None),
    "HealthReceivablesByAccount": (receivables, [{}], [PAID, DRAFT, NO_BILL_KEY, CUR], lambda r: -r["owed"]),
    "HealthBillingByAccount": (billed, [{}], [DRAFT, NO_BILL_KEY], lambda r: -r["invoices"]),
    "HealthRecurringByAccount": (recurring, [{}], [INACTIVE, NO_BILL_KEY, CUR, IVS], lambda r: -r["perPeriod"]),
    "HealthPipelineByAccount": (pipeline, [{}], [LEADS, NO_CRM_KEY, GONE, CUR], lambda r: -r["openPipeline"]),
    "HealthCrmRecordByAccount": (crm_records, [{}], [NO_CRM_KEY, GONE], None),
    "HealthCompanyNotesForOpenCases": (lambda: notes("the company"), [{}], [NO_CRM_KEY, GONE, LOGGED, ("accounts with no open case", len(ACCOUNTS) - len(OPEN_OF), r"no open case")], None),
    "HealthDealNotesForOpenCases": (lambda: notes("a deal"), [{}], [NO_CRM_KEY, GONE, LOGGED, ("accounts with no open case", len(ACCOUNTS) - len(OPEN_OF), r"no open case")], None),
    "HealthContactNotesForOpenCases": (lambda: notes("a contact"), [{}], [NO_CRM_KEY, GONE, LOGGED, AWAY("people", r"archived people"), ("accounts with no open case", len(ACCOUNTS) - len(OPEN_OF), r"no open case")], None),
    "HealthSellingIntoTrouble": (selling, [{}], TWO + [GONE, LEADS, NO_CRM_KEY, CUR], lambda r: -r["openPipeline"]),
    "HealthOwingAndWaiting": (owing, [{}], TWO + [PAID, DRAFT, NO_BILL_KEY, CUR], lambda r: -r["owed"]),
    "HealthRevenueBehindCases": (revenue, [{}], TWO + [INACTIVE, NO_BILL_KEY, CUR, IVS], lambda r: -r["perPeriod"]),
    "HealthBilledButUnknownToCrm": (unknown, [{}], [NO_BILL_KEY, GONE, NO_CRM_KEY], None),
    "HealthFindAccount": (find, [{"name": n} for n in FOUND + [KEYS[0], "No such company at all"] + [n[:-1] for n in FOUND[:1]]] + [{"name": n[:-1], "partial": True} for n in FOUND[:1]], [("accounts of one name", sum(c > 1 for c in COUNT.values()), r"share a name")], None),
    "HealthReceivablesForAccount": (receivables_for, ASKINGS, [PAID, DRAFT, NO_BILL_KEY, CUR], lambda r: r["dueOn"] or "9999"),
    "HealthPipelineForAccount": (pipeline_for, ASKINGS, [LEADS, GONE, NO_CRM_KEY], None),
    "HealthRecurringForAccount": (recurring_for, ASKINGS, [INACTIVE, NO_BILL_KEY, CUR, IVS], None),
    "HealthAtRiskAccounts": (at_risk, [{}, {"account": first(RISK)}], [NO_CASE_KEY, LEADS, ("accounts not at risk", len(ACCOUNTS) - len(RISK), r"none of seven")], lambda r: -r["reasons"]),
    "HealthSharedIssues": (shared, [{}], TWO, lambda r: -r["accounts"]),
    "HealthSharedIssuesForAccount": (shared_for, ASKINGS, TWO, lambda r: -r["shared"]),
    "HealthPossiblyWithheld": (withheld, [{}], [NOT_OPEN, PAID, DRAFT, NO_CASE_KEY, ("unpaid invoices with no due date", sum(not i["due"] for i in UNPAID), r"no due date")], lambda r: -r["owed"]),
    "HealthCaseTriage": (triage, [{}], TWO + [("open cases past the limit", max(0, len(OPEN) - 150), r"150"), ("open cases the customer wrote nothing on", sum(not c.get("said") for c in OPEN) if os.environ.get("THREADS") else "-", r"written nothing")], None),
    "HealthCrmAwareness": (awareness, [{}], TWO + [NO_CRM_KEY, GONE, LOGGED, AWAY("people", r"archived people"), ("accounts past the limit", max(0, len(OPEN_OF) - 150), r"150")], None),
    "HealthWhatThisEmailRaises": (None, [], [NOT_OPEN, PAID, DRAFT, CUR, ("senders no account is found for", "-", r"could not be matched")], None),
    "HealthLinkIssuesToCases": (None, [], [NOT_OPEN], None),
    "StewardUnacknowledgedRisk": (steward, [{}], [GONE, ("at-risk accounts followed up", len(set(RISK) & BUSY), r"ANY follow-up"), NO_CRM_KEY, AWAY("follow-ups", r"done|archived follow")], None),
    "StewardRenewalsWithoutCall": (no_call, [{}], [GONE, ("meetings with a person only", "-", r"only with a person"), AWAY("meetings", r"archived meeting|called off"), ("at-risk renewals later than 60 days", sum((r["renewsOn"] or "") > plus(TODAY.isoformat(), 60) for r in RISK.values()), r"later than 60")], lambda r: r["renewsOn"]),
    "ChaserUnchasedOverdue": (unchased, [{}], [GONE, NO_BILL_KEY, PAID, DRAFT, CUR, ("unpaid invoices with no due date", sum(not i["due"] for i in UNPAID), r"no due date"), AWAY("follow-ups", r"done|archived follow")], lambda r: -r["owed"]),
    "ChaserWonWithoutSubscription": (won_unbilled, [{}], [NO_CRM_KEY, GONE, ("open, lost and archived deals", sum(d["status"] != "won" for d in DEALS), r"open, lost and archived")], lambda r: -r["wonValue"]),
    "ChaserFailedPayments": (failed, [{}], [NO_BILL_KEY, DRAFT, CUR, ("unpaid, not yet tried", sum(i["pay"] == "pending" for i in UNPAID), r"not yet tried|pending")], None),
}
SPECS = {v["name"]: v for f in sorted(os.listdir(os.path.join(REALM, "views"))) for v in yaml.safe_load(open(os.path.join(REALM, "views", f)))}


def without_model(cypher):
    """The view's own statement with each model call replaced by the text it would have judged."""
    while m := re.search(r"\b(?:synthesize|classify)\(", cypher):
        depth, quote, cuts, i = 1, False, [], m.end()
        while depth:
            c = cypher[i]
            if c == "'":
                quote = not quote
            elif not quote:
                depth += (c in "([{") - (c in ")]}")
                if c == "," and depth == 1:
                    cuts.append(i)
            i += 1
        cypher = cypher[:m.start()] + "(" + cypher[m.end():cuts[0]] + ")" + cypher[i:]
    return cypher


def ask(view, args):
    if "classify(" in SPECS[view]["cypher"]:
        d = post("/api/v1/admin/kg/execute", {"cypher": without_model(SPECS[view]["cypher"])})
        return d, d.get("rows") or [], d.get("apiCalls"), d.get("durationMs")
    d = post(f"/api/v1/views/{view}/invoke", {"args": args})
    m = d.get("metrics") or {}
    return d, d.get("data") or [], m.get("externalCalls"), m.get("durationMs")


def plain(v, unordered=True):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    if isinstance(v, (list, tuple)):
        return sorted((plain(x) for x in v if x is not None), key=str)
    return v


def difference(want, got, order):
    """None when the rows are the same; else what is wrong, counted, with an example. Names two systems give differently may be either."""
    columns = list(want[0]) if want else list(got[0]) if got else []
    absent = [c for c in columns if got and c not in got[0]]
    cols = [c for c in columns if c not in absent]
    notes_ = [f"has no column {', '.join(absent)}"] if absent else []
    rest, missing = [[plain(r.get(c)) for c in cols] for r in got], []
    pool = collections.defaultdict(list)
    for r in rest:
        pool[json.dumps(r[0], default=str)].append(r)
    fits = lambda w, g: all(gv in wv if isinstance(wv, Any) else plain(wv) == gv for wv, gv in zip(w, g))
    for r in want:
        w = [r[c] for c in cols]
        near = pool[json.dumps(plain(w[0]), default=str)]
        hit = next((g for g in near if fits(w, g)), None)
        missing.append(w) if hit is None else near.remove(hit)
    extra = [g for rows in pool.values() for g in rows]
    if missing or extra:
        shown = lambda rows: json.dumps([sorted(v) if isinstance(v, Any) else v for v in rows[0]], default=str)[:230] if rows else "none"
        notes_.append(f"{len(want)} rows expected, {len(got)} given; {len(missing)} expected and not given, e.g. {shown(missing)}; {len(extra)} given and not expected, e.g. {shown(extra)}")
    elif order and not absent and [order(r) for r in got] != sorted(order(r) for r in got):
        notes_.append("the right rows out of order")
    return "; ".join(notes_) or None


CLAIMS = re.compile(r"\bTHE (answer|first|one|only|question|place|way)\b|(?i:\bthe answer (for|to)\b)")
NARROW = {"HAS_OPEN_LEAD", "HAS_DECIDED_LEAD", "HAS_UNPAID_INVOICE", "HAS_CUSTOMER", "HAS_PARTNER"}


def said_wrong(view, leaves):
    spec = SPECS[view]
    said = " ".join(spec["description"].split())
    if claim := CLAIMS.search(said):
        yield f"the description claims too much: '{claim.group()}'"
    if not 0 <= said.find("Leaves out") <= 320:
        yield "the description has no 'Leaves out' in its first 320 characters"
    if "E.g. " not in said:
        yield "the description gives no example question (E.g. \"...\")"
    for p, declared in spec.get("params", {}).items():
        if declared.get("default") not in (None, "", 0, False) and not re.search(r"\b" + p + r"\b", said):
            yield f"{p} is {json.dumps(declared['default'])} unless asked, and the description does not name it"
    if "accountKey" in spec.get("params", {}) and "HealthFindAccount" not in said:
        yield "takes an accountKey and does not send a company's name to HealthFindAccount"
    for label, n, pattern in leaves:
        if not re.search(pattern, said, re.I):
            yield f"not told to the reader: {label} ({n} in this book)"
    if re.search(r"accountKey: *(c\.accountKey|domain|other)\b", spec["cypher"]):
        yield "joins on the property, not the spine's edge: a record with no domain, or one in capitals, refuses or loses the row"


def main():
    only = sys.argv[sys.argv.index("--view") + 1] if "--view" in sys.argv else None
    print(f"CRM {len(LISTED)} companies listed ({sum(not key(c['website']) for c in LISTED)} with no domain) and {sum(not c['active'] for c in T['crm']['companies'])} archived, {len(DEALS)} deals, "
          f"{len(T['crm']['deals']) - len(DEALS)} leads; billing {len(CUSTOMER)} customers ({sum(not key(c['website']) for c in CUSTOMER.values())} with no domain), {len(INVOICES)} invoices, {len(SUBS)} active subscriptions; "
          f"helpdesk {len(CASES)} cases ({sum(not key(c['domain']) for c in CASES)} with no domain)")
    a, b, c = set(CRM_OF), set(BILL_OF), set(CASES_OF)
    print(f"      {len(ACCOUNTS)} accounts: {len(a & b & c)} in all three; not in the CRM {len((b | c) - a)}; not in billing {len((a | c) - b)}; no case {len((a | b) - c)}; billed but not in the CRM {len(b - a)}")
    stray = sorted(set(SPECS) ^ set(VIEWS))
    bad, results = len(stray), {}
    if stray:
        print(f"  FAIL views in the realm or here, but not both: {stray}")
    post("/api/v1/views/HealthKnownAccounts/invoke", {"args": {}})
    for view, (promise, cases, leaves, order) in VIEWS.items():
        if only and view != only or view not in SPECS:
            continue
        log, red = [], []
        for args in cases:
            want = promise(**args)
            if want is None:
                continue
            d, rows, calls, ms = ask(view, args)
            why = None if d.get("status", "SUCCEEDED") == "SUCCEEDED" and not d.get("error") else f"not answered: {json.dumps(d.get('error'))[:200]}"
            if "classify(" in SPECS[view]["cypher"]:
                rows = [{**r, "crmAwareness": None} for r in rows]
            why = why or short(d, len(rows)) or difference(want, rows, order)
            log.append({"args": args, "ok": not why, "why": why, "rows": len(rows), "calls": calls, "ms": ms})
            if why:
                red.append(f"ROWS   {json.dumps(args)}: {why}")
        red += [f"SAID   {s}" for s in said_wrong(view, leaves)]
        bad += bool(red)
        results[view] = {"cases": log, "leavesOut": {k: n for k, n, _ in leaves}, "red": red}
        print(f"  {'FAIL' if red else 'ok  '} {view}: {sum(x['ok'] for x in log)} of {len(log)} askings exact; " + ", ".join(f"{n} {k}" for k, n, _ in leaves))
        for r in red:
            print("         " + r)
    if "--json" in sys.argv:
        json.dump(results, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    print(f"{len(results) - sum(bool(r['red']) for r in results.values())} of {len(results)} views say what they cover and cover what they say")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
