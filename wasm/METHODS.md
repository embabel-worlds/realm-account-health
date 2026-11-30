# Methods on account-health's types

account-health owns no record type: every fact it reads belongs to the CRM, helpdesk and billing
realms, and a method runs with its own realm's reach, which is its own types and views. Its views
read the vocabulary's types, so a method here cannot call them either. What it does own is the
conclusion — `AtRiskAccount`, derived by `rules/at-risk.yml` — and the conclusion carries its
reasons on the node as `risk*` properties.

## Why this method

- `AtRiskAccount.reasons()` — every reason the account is at risk, one entry per `risk*` property
  that is set, in plain words with its value. The rule file says "a reader gets every reason by
  reading every `risk*` property that is set"; this is that reader, so nobody has to know the
  property names or what a count of 0 versus an absent property means.

A cross-system health check of one account (what it owes, what it has open, what is in the
pipeline) cannot be a method here: it would read three other realms' types, which a method is
refused. It stays with the views.
