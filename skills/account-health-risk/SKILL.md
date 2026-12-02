---
name: account-health-risk
description: Answer "is account X at risk, and why?" across CRM, billing and support by finding the at-risk account and calling its assessment — every risk rule that held, in words. Use for "why is X at risk", "what's wrong with X", "is X healthy".
---

# Account health — find the account, then ask for its assessment

```js
const rows = (await gateway.kg.query({
  cypher: "MATCH (a:AtRiskAccount) WHERE a.name = $n OR a.accountKey = $n RETURN a",
  params: { n: "Acme AB" },          // the company's exact name, or its domain ('acme.com')
})).rows;
const a = rows[0].a;                 // a.accountKey (the company's domain), a.name
const verdict = await a.assessment(); // { atRisk, reasons: [{ reason, property, value, says }] }
```

- The name is matched **exactly**. A name that differs by a legal suffix, a prefix or a code ("Acme", "Acme Group") is a **different company** with its own domain: never call `assessment()` on it, or report its risk or figures, as the one asked about.
- No row: ask `HealthFindAccount` with `{ name }` (exact) whether the account exists. It does: the account is **not at risk** by the realm's rules — say so. It does not: no account has that exact name, and that is the answer; mention a near match separately if you looked for one.
- Only part of the name known: `HealthFindAccount` with `{ name, partial: true }` lists candidates (names and domains, no figures), the exact match first, flagged `exactName`, then the nearest names. When an exact record exists, answer for it alone; a near name goes in a separate sentence. Pick one by its exact name or domain, then look it up as above.
- `reasons` lists each rule clause that held (failed payments, unanswered cases, billed but unknown to the CRM, renewal near, …) with its value. Report them; do not invent others.
- `a.accountKey` is the key the other realms share: use it for the company's support cases (`MATCH (c:SupportCase) WHERE c.accountKey = $k`), and the name for its billing (`lago-billing`) and CRM (`odoo-accounts`) methods.
- Lists across accounts (all at-risk accounts, the worst) are the realm's views.
