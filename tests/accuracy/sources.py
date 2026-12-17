"""What the three systems hold, read whole from their own listings, one request at a time. No view is read here.

The only file of this realm that names a product. TRUTH=<file> keeps what was read for an hour."""
import json, os, time, urllib.request

FREEMAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "aol.com", "proton.me", "protonmail.com", "live.com", "msn.com", "gmx.com"}


def key(site):
    """The account a website or domain belongs to, by the vocabulary's words: the host, lower case, without www."""
    if not site:
        return None
    host = site.strip().lower().split("://")[-1].split("/")[0].split("@")[-1].split(":")[0].removeprefix("www.").rstrip(".")
    return host if "." in host and host not in FREEMAIL else None


def ask(url, headers, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    return json.load(urllib.request.urlopen(req, timeout=300))


def crm():
    def rows(model, fields, archived=True, domain=()):
        out, every = [], [["active", "in", [True, False]]] if archived else []
        while True:
            page = ask(f"{os.environ['ODOO'].rstrip('/')}/json/2/{model}/search_read", {"Authorization": "Bearer " + os.environ["ODOO_KEY"]},
                       {"domain": every + list(domain), "fields": fields, "order": "id", "limit": 2000, "offset": len(out)})
            out += page
            if len(page) < 2000:
                return out
    one = lambda v: v[0] if v else None
    partners = {p["id"]: p for p in rows("res.partner", ["name", "website", "is_company", "active", "parent_id"])}
    companies = [{"id": p["id"], "name": p["name"], "website": p["website"] or None, "active": p["active"]} for p in partners.values() if p["is_company"]]
    status = lambda l: l["won_status"] if l["won_status"] != "pending" else "open" if l["active"] else "archived"
    deals = [{"id": l["id"], "title": l["name"], "company": one(l["partner_id"]), "status": status(l), "qualified": l["type"] == "opportunity", "amount": l["expected_revenue"],
              "currency": l["company_currency"][1], "closeOn": (l["date_deadline"] if l["won_status"] == "pending" else (l["date_closed"] or "")[:10]) or None, "stage": l["stage_id"][1],
              "probability": l["probability"] / 100}
             for l in rows("crm.lead", ["name", "partner_id", "type", "active", "won_status", "probability", "expected_revenue", "company_currency", "date_deadline", "date_closed", "stage_id"])]
    # What a person wrote is a note; what the CRM logged itself is counted, so a view must say it leaves it out.
    notes = [{"model": n["model"], "on": n["res_id"], "body": n["body"], "day": n["date"][:10]}
             for n in rows("mail.message", ["model", "res_id", "body", "date"], False, [["model", "in", ["res.partner", "crm.lead"]], ["message_type", "in", ["comment", "email"]]])]
    count = lambda model, domain: ask(f"{os.environ['ODOO'].rstrip('/')}/json/2/{model}/search_count", {"Authorization": "Bearer " + os.environ["ODOO_KEY"]}, {"domain": domain})
    logged = count("mail.message", [["model", "in", ["res.partner", "crm.lead"]], ["message_type", "not in", ["comment", "email"]]])
    return {"companies": companies, "people": {str(p["id"]): {"name": p["name"], "company": one(p["parent_id"])} for p in partners.values() if not p["is_company"] and p["active"]},
            "deals": deals, "notes": notes, "logged": logged,
            # Put away by the CRM, and still on record: counted, so a view must say it leaves them out.
            "archived": {"people": sum(not p["is_company"] and not p["active"] for p in partners.values()),
                         "followUps": count("mail.activity", [["active", "=", False]]), "meetings": count("calendar.event", [["active", "=", False]])},
            "followUps": [a["res_id"] for a in rows("mail.activity", ["res_model", "res_id"], False) if a["res_model"] == "res.partner"],
            "meetings": [{"start": m["start"][:10], "with": m["partner_ids"]} for m in rows("calendar.event", ["start", "partner_ids"], False)]}


def billing():
    def rows(path, query=""):
        out, page = [], 1
        while page:
            got = ask(f"{os.environ['LAGO'].rstrip('/')}/api/v1/{path}?per_page=200&page={page}{query}", {"Authorization": "Bearer " + os.environ["LAGO_API_KEY"]})
            out, page = out + got[path], got["meta"]["next_page"]
        return out
    interval = {p["code"]: p["interval"] for p in rows("plans")}
    # Every status, so what a view must leave out is counted: an issued bill is finalized, a subscription billing now is active.
    subs, invoices = rows("subscriptions", "".join("&status[]=" + s for s in ("active", "pending", "canceled", "terminated"))), rows("invoices")
    return {"customers": [{"id": c["external_id"], "name": c["name"], "website": c["url"], "email": c["email"], "since": c["created_at"], "currency": c["currency"]} for c in rows("customers")],
            "subscriptions": [{"customer": s["external_customer_id"], "product": s["name"], "amount": s["plan_amount_cents"] / 100, "currency": s["plan_amount_currency"],
                               "interval": interval.get(s["plan_code"]), "ends": s["current_billing_period_ending_at"]} for s in subs if s["status"] == "active"],
            "otherSubscriptions": sum(s["status"] != "active" for s in subs), "otherInvoices": sum(i["status"] != "finalized" for i in invoices),
            "invoices": [{"customer": i["customer"]["external_id"], "number": i["number"], "pay": i["payment_status"], "currency": i["currency"], "due": i["payment_due_date"], "issued": i["issuing_date"],
                          "amount": i["total_amount_cents"] / 100, "owed": 0 if i["payment_status"] == "succeeded" else (i["total_amount_cents"] - i["total_paid_amount_cents"]) / 100}
                         for i in invoices if i["status"] == "finalized"]}


def support():
    out, page = [], 1
    base = f"{os.environ['CHATWOOT'].rstrip('/')}/api/v1/accounts/1"
    headers = {"api_access_token": os.environ["CHATWOOT_API_TOKEN"]}
    while True:
        got = ask(f"{base}/conversations?status=all&assignee_type=all&sort_by=created_at_asc&page={page}", headers)["data"]["payload"]
        if not got:
            break
        out, page = out + got, page + 1
    at = lambda c, k: c["custom_attributes"].get(k)
    cases = [{"id": c["id"], "domain": at(c, "account_key"), "status": "pending" if c["status"] == "snoozed" else c["status"], "priority": c["priority"], "subject": at(c, "subject"),
              "opened": at(c, "opened_on"), "closed": at(c, "closed_on"), "replies": at(c, "reply_count"), "tags": c["labels"],
              "company": (c["meta"]["sender"].get("additional_attributes") or {}).get("company_name")} for c in out]
    if os.environ.get("THREADS"):
        for c in cases:
            c["said"] = [m["content"] for m in ask(f"{base}/conversations/{c['id']}/messages?after=0&before=2147483648", headers)["payload"] if m["message_type"] == 0 and not m["private"]]
    return {"cases": cases}


def truth():
    path = os.environ.get("TRUTH")
    if path and os.path.exists(path) and time.time() - os.path.getmtime(path) < 3600:
        return json.load(open(path))
    got = json.loads(json.dumps({"crm": crm(), "billing": billing(), "support": support()}))
    if path:
        json.dump(got, open(path, "w"))
    return got
