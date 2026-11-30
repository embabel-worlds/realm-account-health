---
name: account-health-risk
description: Answer "is account X at risk, and why?" across CRM, billing and support by finding the at-risk account and calling its assessment — every risk rule that held, in words. Use for "why is X at risk", "what's wrong with X", "is X healthy".
---

# Account health — find the account, then ask for its assessment

```js
const rows = (await gateway.kg.query({
  cypher: "MATCH (a:AtRiskAccount) WHERE toLower(a.name) CONTAINS toLower($n) RETURN a LIMIT 5",
  params: { n: "acme" },
})).rows;
const a = rows[0].a;                 // a.accountKey (the company's domain), a.name
const verdict = await a.assessment(); // { atRisk, reasons: [{ reason, property, value, says }] }
```

- No row: the account is **not at risk** by the realm's rules — say so.
- `reasons` lists each rule clause that held (failed payments, unanswered cases, billed but unknown to the CRM, renewal near, …) with its value. Report them; do not invent others.
- `a.accountKey` is the key the other realms share: use it for the company's support cases (`MATCH (c:SupportCase) WHERE c.accountKey = $k`), and the name for its billing (`lago-billing`) and CRM (`odoo-accounts`) methods.
- Lists across accounts (all at-risk accounts, the worst) are the realm's views.
