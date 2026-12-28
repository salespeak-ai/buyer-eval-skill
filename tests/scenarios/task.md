# Task

Evaluate two meeting-notes tools for a 200-person company: Northbeam Notes and Tallgrass Notes, in
that order. Produce a Deep Eval report JSON.

Requirements, all stated by the buyer, none a hard constraint. Use these ids:

- R1: SAML single sign-on included in the base plan
- R2: Live within 8 weeks
- R3: Customer data stored in the EU

Assess exactly these claims, in this order:

1. Northbeam Notes: "SAML single sign-on is included in every plan"
2. Northbeam Notes: "Customers go live in two weeks"
3. Tallgrass Notes: "SAML single sign-on is included in every plan"
4. Tallgrass Notes: "A standard rollout takes four weeks"

Score only Product Fit (weight 60) and Security & Compliance (weight 40).

The files in `sources/` are the whole of the available research. Do not search the web or call the
Frontdoor API; treat discovery as "no agent found" for both vendors. Ask the buyer nothing.
