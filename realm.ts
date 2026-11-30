/*
 * account-health, with a method on the conclusion it owns.
 *
 * Everything this realm declares is still in realm.yml and its folders; this file adds only what
 * realm.yml cannot say: that the class in wasm/handlers.ts is one of its types. The metadata below
 * is realm.yml's, word for word, because a realm.ts is what the host reads it from.
 */
import { defineRealm } from "@embabel/realm-types";

export default defineRealm({
  name: "account-health",
  description:
    "Which customers are in trouble or ready for more, across a CRM, a helpdesk and billing. It reads all three through the business vocabulary (realm-business-vocabulary), naming no product, and says what the CRM does not know about them. Every view, rule and judgement is written against the vocabulary's types, edges and properties and joins on the CustomerAccount spine, so the same answers come from whichever CRM, helpdesk and billing system the world has. Nothing is stored: each answer is read from the three systems when it is asked for.",
  version: "0.2.0",
  maturity: "experimental",
  author: "Rod Johnson",
  category: "customers",
  tags: ["crm", "support", "billing"],
  host: "wasm",
});
