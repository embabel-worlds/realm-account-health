/*
 * The conclusion account-health owns, as an object that can explain itself.
 *
 *   MATCH (a:AtRiskAccount) RETURN a      then      a.assessment()
 *
 * AtRiskAccount is derived by rules/at-risk.yml, and each clause that holds stamps its own `risk*`
 * property on the account (the rule file says why: two clauses writing one property would keep
 * only the last). So the reasons are on the node already; this reads them off it and says each in
 * words, which is all a method here can do. Every fact behind them lives in the CRM, helpdesk and
 * billing realms, and a method reaches only its own realm's types and views.
 */
import { Entity } from "@embabel/realm-types";

interface Reason {
  reason: string;
  property: string;
  value: number | string | boolean;
  says: string;
}

const count = (v: unknown): number | null => (v === null || v === undefined || v === "" || !Number.isFinite(Number(v)) ? null : Number(v));
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/* Each clause of rules/at-risk.yml, by the property it stamps, in the rule file's order. */
const CLAUSES: { property: string; reason: string; says: (v: unknown) => string | null }[] = [
  {
    property: "riskUnpaidWhileWaiting", reason: "unpaid-while-waiting",
    says: (v) => { const n = count(v); return n === null || n <= 0 ? null : `${plural(n, "invoice is", "invoices are")} unpaid while a support case is open`; },
  },
  {
    property: "riskOpenDealsWhileWaiting", reason: "selling-while-waiting",
    says: (v) => { const n = count(v); return n === null || n <= 0 ? null : `${plural(n, "open deal is", "open deals are")} in play while a support case is open`; },
  },
  {
    property: "riskFailedPayments", reason: "failed-payments",
    says: (v) => { const n = count(v); return n === null || n <= 0 ? null : `${plural(n, "invoice", "invoices")} failed collection`; },
  },
  {
    property: "riskRenewsOn", reason: "renewal-with-case-open",
    says: (v) => (v === null || v === undefined || String(v).trim() === "" ? null : `renews on ${String(v).slice(0, 10)} with a support case open`),
  },
  {
    property: "riskLongestThread", reason: "long-thread",
    says: (v) => { const n = count(v); return n === null || n <= 0 ? null : `an open case has run to ${plural(n, "reply", "replies")}`; },
  },
  {
    property: "riskHighPriorityCases", reason: "high-priority-cases",
    says: (v) => { const n = count(v); return n === null || n <= 0 ? null : `${plural(n, "open case is", "open cases are")} urgent or high priority`; },
  },
  {
    property: "riskBilledUnknownToCrm", reason: "billed-unknown-to-crm",
    says: (v) => (v === true || v === "true" ? "billing has them as a customer and the CRM has no record of them" : null),
  },
];

/**
 * A customer account the at-risk rules concluded is in trouble. Find them with
 * `MATCH (a:AtRiskAccount) RETURN a`; each carries the risk* properties of the clauses that held.
 */
export class AtRiskAccount extends Entity {
  declare accountKey: string;
  declare name: string;

  /**
   * This account's risk assessment, as rules/at-risk.yml concluded it: atRisk, and the reasons,
   * one per rule clause that held, in the rule file's order, each with a short reason code, the
   * risk* property it came from, its value (a count, a renewal day or a flag, never money) and
   * the clause in words. The rule file's own instruction is that "a reader gets every reason by
   * reading every risk* property that is set". No reasons means the object carries no risk*
   * property, so it was not read from an AtRiskAccount. Amounts owed and pipeline per currency are
   * the account's fact views (HealthReceivablesByAccount, HealthPipelineByAccount).
   */
  async assessment(): Promise<{ accountKey: string | null; name: string | null; atRisk: boolean; reasons: Reason[] }> {
    const fields = this as unknown as Record<string, unknown>;
    const reasons: Reason[] = [];
    for (const clause of CLAUSES) {
      const value = fields[clause.property];
      const says = clause.says(value);
      if (says === null) continue;
      reasons.push({ reason: clause.reason, property: clause.property, value: value as number | string | boolean, says });
    }
    const text = (v: unknown) => (v === null || v === undefined || String(v).trim() === "" ? null : String(v));
    return { accountKey: text(this.accountKey), name: text(this.name), atRisk: reasons.length > 0, reasons };
  }
}
