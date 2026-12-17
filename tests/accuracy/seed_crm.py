#!/usr/bin/env python3
"""Writes into a DISPOSABLE Odoo the companies whose other halves stub_books.py serves: two CRM records of one
domain, one with no website, one archived (and an archived person, follow-up and meeting), one on a subdomain, one billed under another name, one whose near-named
neighbour is billed instead. A tidy book joins every company in every system, so it cannot show what a join loses.

  ODOO=http://127.0.0.1:8079 ODOO_KEY=... python3 tests/accuracy/seed_crm.py --yes"""
import datetime, json, os, sys, urllib.error, urllib.request

ODOO, KEY = os.environ["ODOO"].rstrip("/"), os.environ["ODOO_KEY"]
if "--yes" not in sys.argv:
    sys.exit(f"This writes test records into {ODOO}, which must be disposable. Re-run with --yes.")


def call(model, method, **body):
    req = urllib.request.Request(f"{ODOO}/json/2/{model}/{method}", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"{model}.{method}: HTTP {e.code} {e.read().decode()[:600]}")


def create(model, **vals):
    got = call(model, "create", vals_list=[vals])
    return got[0] if isinstance(got, list) else got


def write(model, rid, **vals):
    call(model, "write", ids=[rid], vals=vals)


def ident(model, domain):
    rows = call(model, "search_read", domain=domain, fields=["id"], limit=1, context={"active_test": False})
    return rows[0]["id"] if rows else None


day = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
company = lambda name, site=False, **v: create("res.partner", name=name, is_company=True, website=site, **v)
new, won_stage = ident("crm.stage", [["name", "=", "New"]]), ident("crm.stage", [["name", "=", "Won"]])


def deal(name, partner, revenue, won=False, kind="opportunity", **v):
    lid = create("crm.lead", name=name, type=kind, partner_id=partner, expected_revenue=revenue, stage_id=new, **v)
    write("crm.lead", lid, **({"stage_id": won_stage, "probability": 100} if won else {"probability": 40}))
    return lid


def note(model, rid, body, kind="comment"):
    call("mail.message", "create", vals_list=[{"model": model, "res_id": rid, "message_type": kind, "body": body}])


def follow_up(model, rid, summary):
    create("mail.activity", res_model_id=ident("ir.model", [["model", "=", model]]), res_id=rid, summary=summary, date_deadline=day(5),
           activity_type_id=ident("mail.activity.type", [["name", "=", "To-Do"]]))


if not ident("res.partner", [["name", "=", "Edge Pair"]]):
    pair = company("Edge Pair", "https://www.edge-pair.example")
    branch = company("Edge Pair Branch", "http://edge-pair.example/branch")
    nosite = company("Edge Nosite")
    sub = company("Edge Sub", "https://shop.edge-sub.example")
    names = company("Edge Names", "edge-names.example")
    similar = company("Edge Similar", "https://edge-similar.example")
    quiet = company("Edge Quiet", "https://edge-quiet.example")
    mail = company("Edge Mail", "https://gmail.com")
    alpha = ident("res.partner", [["name", "=", "Edge Alpha"]])
    gone = ident("res.partner", [["name", "=", "Edge Gone"]])
    write("res.partner", gone, website="https://edge-gone.example")
    euro = ident("res.company", [["name", "=", "Edge Europe Branch"]])

    deal("Edge pair deal", pair, 100); deal("Edge pair branch deal", branch, 200); deal("Edge pair euro deal", branch, 300, company_id=euro)
    deal("Edge nosite deal", nosite, 5000); deal("Edge sub deal", sub, 700); deal("Edge names deal", names, 800)
    deal("Edge similar win", similar, 900, won=True); deal("Edge quiet lead", quiet, 111, kind="lead"); deal("Edge mail deal", mail, 222)
    deal("Edge names win", names, 950, won=True)
    first = ident("crm.lead", [["name", "=", "Edge pair deal"]])
    note("res.partner", pair, "They asked about exports."); note("crm.lead", first, "Waiting on legal."); note("res.partner", nosite, "Nobody will find this one.")
    note("crm.lead", first, "Stage changed", "notification")
    person = create("res.partner", name="Edge Pair Person", is_company=False, parent_id=pair, email="person@edge-pair.example")
    note("res.partner", person, "Prefers the phone.")
    follow_up("res.partner", names, "Ring them"); follow_up("crm.lead", first, "A to-do on a deal, not the company")
    start = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S")
    for title, guests in (("Edge names call", [names]), ("Edge pair person call", [person])):
        create("calendar.event", name=title, start=start, stop=start, partner_ids=[[6, 0, guests]])

# Records the CRM has put away: each would change an answer if a view read it as live.
if not ident("res.partner", [["name", "=", "Edge Pair Leaver"]]):
    company_named = lambda n: ident("res.partner", [["name", "=", n], ["is_company", "=", True]])
    leaver = create("res.partner", name="Edge Pair Leaver", is_company=False, parent_id=company_named("Edge Pair"), email="leaver@edge-pair.example")
    note("res.partner", leaver, "Left the company in the spring.")
    write("res.partner", leaver, active=False)
    follow_up("res.partner", company_named("Edge Similar"), "Done long ago")
    write("mail.activity", ident("mail.activity", [["summary", "=", "Done long ago"]]), active=False)
    soon = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    off = create("calendar.event", name="Edge quiet call, called off", start=soon, stop=soon, partner_ids=[[6, 0, [company_named("Edge Quiet")]]])
    write("calendar.event", off, active=False)
# A follow-up done long ago on an account at risk that nobody is following up now: read as live, it would
# acknowledge the account.
if not ident("mail.activity", [["summary", "=", "Called them last year"], ["active", "in", [True, False]]]):
    follow_up("res.partner", ident("res.partner", [["name", "=", "Edge Pair"], ["is_company", "=", True]]), "Called them last year")
    write("mail.activity", ident("mail.activity", [["summary", "=", "Called them last year"]]), active=False)
print("seeded")
