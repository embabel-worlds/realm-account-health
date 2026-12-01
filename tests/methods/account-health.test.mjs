import { test } from "node:test";
import assert from "node:assert/strict";
import { AtRiskAccount } from "../../wasm/handlers.ts";

const of = (self) => Object.assign(new AtRiskAccount(), self);

test("every risk property that is set is a reason, in the rule file's order", async () => {
  const r = await of({ accountKey: "acme.com", name: "Acme", riskFailedPayments: 2, riskRenewsOn: "2026-07-21T23:59:59Z", riskBilledUnknownToCrm: true, riskHighPriorityCases: 0 }).assessment();
  assert.equal(r.atRisk, true);
  assert.deepEqual(r.reasons.map((x) => [x.reason, x.says]), [
    ["failed-payments", "2 invoices failed collection"],
    ["renewal-with-case-open", "renews on 2026-07-21 with a support case open"],
    ["billed-unknown-to-crm", "billing has them as a customer and the CRM has no record of them"],
  ]);
  assert.equal(r.accountKey, "acme.com");
});

test("an object carrying no risk property has no reasons", async () => {
  assert.deepEqual((await of({ accountKey: "x.com" }).assessment()).reasons, []);
});
