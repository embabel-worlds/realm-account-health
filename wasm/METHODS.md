# Methods on account-health's types

account-health owns no record type. Every fact it reads belongs to the CRM, helpdesk and billing
realms, and a method runs with its own realm's reach, which is its own types and views. Its views
read the vocabulary's types, so a method here cannot call them either. What it does own is the
conclusion, `AtRiskAccount`, which `rules/at-risk.yml` derives. The conclusion carries its reasons
on the node as `risk*` properties.

## Design: the conclusion explains itself

- `assessment()` gives the account's risk assessment: that it is at risk, and why. That is one
  reason per rule clause that held, in the rule file's order, each with the property it came from,
  its value (a count, a renewal day or a flag, never money) and the clause stated in words. The
  rule file says "a reader gets every reason by reading every `risk*` property that is set". This
  method is that reader, so nobody has to know the property names. It also keeps the clauses'
  meaning beside the rules, instead of leaving each caller to restate them.

A health check of one account across systems (what it owes, what it has open, what is in the
pipeline) cannot be a method here, because it would read three other realms' types and a method
is refused that. It stays with the views.
