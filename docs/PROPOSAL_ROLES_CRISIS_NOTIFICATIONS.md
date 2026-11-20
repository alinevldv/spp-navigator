# Proposal: roles, crisis deadlines and a notification assistant

Status: **proposal for the owner's decision** (20 November 2026). Nothing here is built yet, and
`SPP_REQUIREMENTS.md` is unchanged. Once you approve it (with or without changes), the rules marked
R-RO, R-CR and R-NT can be added to the requirements and built as plan steps 47 to 49 (steps 40 to 46 became supplier confirmations, the sign-in window, the dashboard, plain wording, sub-tier mapping, regulatory lead times and the stock projection with stress test).

How to read it: each rule says where it comes from. **Law** and **EMA guidance** are cited and
must not be changed by the tool. **Company policy** is our choice and lives in `config/rules.yaml`, like
the SC-C1 to SC-C3 thresholds today. Where the law leaves a number to the authority, the tool asks
for it instead of guessing.

---

## 1. Sources used

| ID | Source | What it settles |
| --- | --- | --- |
| L1 | Directive 2001/83/EC, Art. 23a (2nd paragraph), and Art. 81 | Today's rule: notify the NCA of a temporary or permanent cessation of marketing **no less than 2 months before**, except in exceptional circumstances. Continuous supply obligation. |
| L2 | Regulation (EC) No 726/2004, Art. 13(4) | The same notice to EMA for centrally authorised products (CAPs). |
| L3 | Regulation (EU) 2022/123, Arts. 3, 9, 10 | MSSG; crisis lists of critical medicines for a public health emergency (PHE) or major event; on request, MAHs submit information **by the deadline set by the Agency**, through their single point of contact; they give updates; they report an actual or potential shortage immediately. The SPP may be requested for crisis-list products (Art. 9(2)(c), 9(3)(k)). |
| L4 | New pharmaceutical Regulation, Council-adopted text (28 Sep 2026; Parliament's final vote pending). Article numbers from the compromise text: notification Art. 120, SPP Art. 121, mitigation plan Art. 122 | Permanent cessation or withdrawal: notify **at least 12 months** before the final delivery. Temporary suspension: **at least 6 months** before. Expected temporary disruption longer than **2 weeks**: as early as possible and at least 6 months before, or as soon as the MAH becomes aware in exceptional circumstances. SPP to be provided **within two days** on request. For critical products: a public statement offering transfer of the MA or a letter of access before cessation. Article numbers and dates must be checked against the Official Journal text. |
| G1 | EMA/HMA *Guidance on detection and notification of shortages for MAHs in the Union (EEA)*, EMA/674304/2018, 1 Jul 2019 | Notify as early as possible once a shortage is confirmed, even with limited information, and complete it later. Send to every impacted NCA, plus EMA for CAPs. Follow national timeframes too. Annex 1 is the notification template, with the minimum fields marked. |
| G2 | ESMP Implementation Guide for MAHs, v1.5, 28 Apr 2026 (S3 in the requirements) | Routine reporting in ESMP covers CAPs: report a potential or actual shortage when aware and keep it up to date. Crisis and MSSG-led preparedness reporting covers CAPs and NAPs: marketing status, availability, manufacturing information, alternative therapies. Master data in PMS must be correct **within 2 weeks** of the monitoring action's launch. Forecasts cover **6 months**, from a start month set by the MSSG. |
| G3 | SPP guidance EMA/160238/2026 (S1) | Two days to submit the SPP; senior management oversight of SPPs; ICH Q9 and Q12 apply. |
| G4 | Good practices for industry, EMA/760980/2022 (S6) | Notify early; report updates and resumption of supply; notification content must be accurate. The availability of alternatives should not stop a notification. |
| G5 | EU GMP Annex 11 (computerised systems) and PIC/S PI 041 (data integrity) | Access limited to authorised people, audit trail, electronic signatures linked to a person. Used as a design reference only; this tool is not a validated GxP system. |

Online sources checked for L4 (secondary, law-firm summaries; the final text decides):
[CMS](https://cms.law/en/bel/legal-updates/avoiding-supply-shortages-under-the-eu-pharma-package),
[Faus Moliner](https://faus-moliner.com/en/obligaciones-de-suministro-y-prevencion-de-desabastecimientos-en-la-nueva-legislacion-farmaceutica-europea/),
[Sidley](https://goodlifesci.sidley.com/2026/05/18/eu-pharma-package-compromise-text-published-best-efforts-required-part-2/),
[Council press release, 28 Sep 2026](https://www.consilium.europa.eu/en/press/press-releases/2026/09/28/pharma-package-council-adopts-new-rules-for-a-fairer-and-more-competitive-eu-pharmaceutical-sector/).
L3: [Regulation (EU) 2022/123, consolidated](https://eur-lex.europa.eu/eli/reg/2022/123/2025-01-01).
G1: [EMA/674304/2018](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/guidance-detection-and-notification-shortages-medicinal-products-marketing-authorisation-holders-mahs-union-eea_en.pdf).
G2: [ESMP MAH implementation guide](https://www.ema.europa.eu/system/files/documents/other/20260428_mah-implementation-guide_for-publication-en.pdf).

---

## 2. Roles and sign-in

### What the sources require

Neither EMA nor the law defines roles for an SPP tool. Three requirements apply:

- The MAH's senior management oversees SPP development and updates (G3).
- Every MAH registers an industry single point of contact (i-SPOC) in IRIS, who handles supply and availability matters with EMA (L3).
- The data must be trustworthy: who changed what and when, and who approved it (G5).

Everything else below is **company policy**, kept in `config/rules.yaml`.

### Proposed roles

| Role | Who in a company | Can do |
| --- | --- | --- |
| **Viewer** | Affiliates, management, anyone interested | See everything, export nothing that is not final |
| **Data editor** (per data area) | Specialists in Regulatory Affairs, Commercial, Supply Chain, Quality | Add, edit, delete and undo rows **only in the tables of their area** (the same table lists the sign-offs already use) |
| **Section owner** | Head of each area, the `owner_role` of today's sign-offs | Everything a data editor of the area can do, plus **sign off** that section |
| **Reviewer** | SPP lead or Head of QA | Decide the cases the rules leave open (Q2, "needs review") |
| **SPP coordinator / i-SPOC** | The person registered in IRIS, and deputies | Log authority requests and crisis actions, export and submit plans, run the notification assistant, record notifications sent |
| **Senior management** | Site or country head, supply director | See everything; **acknowledge the yearly SPP oversight report** (G3) |
| **Administrator** | IT or tool owner | Users and roles, datasets, Union list versions, settings. **Cannot edit company data or sign off** (separation of duties) |

A person can hold several roles; the viewer role is always included.

### Rules (proposed)

| Rule | Requirement | Basis |
| --- | --- | --- |
| R-RO-1 | Every action needs a signed-in person; the name in the change history comes from sign-in, not from a typed field. | G5 (attributable) |
| R-RO-2 | A data editor changes only the tables of their area. The area-to-table map is the existing `signoffs` table list, plus shortage events and notifications for the SPP coordinator. | Company policy |
| R-RO-3 | Only the section's `owner_role` signs off a section. | Company policy (already the model) |
| R-RO-4 | **Four eyes**: the person who signs off a section must not be the only person who changed its data since the last sign-off. Default on; can be switched off. | Company policy, G5 |
| R-RO-5 | Only a reviewer decides "needs review" cases; the reason stays required (step 12). | Company policy |
| R-RO-6 | Only the SPP coordinator records that a plan or a notification was sent to an authority. | Company policy, L3 (i-SPOC) |
| R-RO-7 | The administrator manages users and settings but has no data-editing or sign-off rights. | G5 (segregation of duties) |
| R-RO-8 | Every permission refusal is shown in plain words ("Only Supply Chain can sign off the supply chain map"). Role changes are logged like data changes. | G5 |
| R-RO-9 | Senior management receives a yearly oversight summary (classes, open reviews, overdue plans, shortages, notifications) and acknowledges it in the tool. | G3 |

### Sign-in (technical, needs a decision)

- **Option A (recommended):** company single sign-on through OpenID Connect (for example Microsoft Entra ID), with roles taken from company groups. There are no passwords in the tool, and leavers lose access automatically.
- **Option B:** the tool's own accounts and passwords. Simplest for a demo; weak for real use.
- **Option C (demo only):** a "sign in as" selector with fictional people per role, to show the rules without real sign-in.

For this portfolio project: **C now, built so A can replace it** without changing the rules.

Not proposed: electronic signatures in the strict GMP sense (G5, Annex 11 §14). Sign-offs stay approvals with name and time, not legally binding signatures, unless you decide otherwise.

---

## 3. Crisis deadline system

### What the sources fix, and what they leave to the request

| Clock | Length | Fixed by |
| --- | --- | --- |
| SPP on request (NCA, EMA, Commission) | 2 days | G3; L4 Art. 121 (already built as R-G-3) |
| PMS master data correct for products in a crisis or MSSG-led preparedness action | 2 weeks from the action's launch | G2 §3.1 |
| Crisis and preparedness submissions (marketing status, availability, manufacturing, alternatives) | **Set by EMA in each request** | L3 Art. 10 |
| Updates to those submissions | As often as the request says | L3 Art. 10, G2 |
| Demand and supply forecast window | 6 months, from the start month the MSSG announces | G2 §3.4.5 |
| Actual or potential shortage of a crisis-list product | Immediately | L3 Art. 10 |
| Critical shortage of Union concern: information on request, report on measures taken, end of the shortage | Set in the request; end "without undue delay" | L4 (once it applies) |

So the system **must not invent** EMA's deadlines. It records them from the request and counts down from there.

### Proposed design

- **Crisis action** (new record): name, type (PHE, major event, MSSG-led preparedness, critical shortage of Union concern), legal basis, reference of the EMA/MSSG communication, launch date, list of products in scope (entered, or matched by ATC code and route like the Union list), and the reporting start month.
- **Deadlines per action**, each with: what is due, due date and time (CET), source (the request's reference), repeat interval if any, who must act (SPP coordinator by default), and status. Fixed clocks (2 weeks for PMS data, 2 days for an SPP) are filled in automatically; the others must be entered from the request.
- **Products in scope** get a "crisis" badge everywhere. Their crisis-list block (CL-01 to CL-05) becomes required, and its completeness counts towards the 2-day SPP clock.
- **Crisis board** (a sub-tab): one countdown per deadline, red when under 24 hours or overdue, and what each product still lacks for its submission. Deadlines also appear in **My tasks** as urgent.
- **Rehearsal mode:** start a fictional crisis action on a dataset copy to practise. This tests R-G-3 in a realistic way.

### Rules (proposed)

| Rule | Requirement | Basis |
| --- | --- | --- |
| R-CR-1 | A crisis action records its type, legal basis, the authority's reference and launch date; products in scope are listed or matched by ATC code and route. | L3 Art. 9; G2 |
| R-CR-2 | The PMS master data task is due 2 weeks after launch. | G2 §3.1 |
| R-CR-3 | Submission deadlines and update intervals come only from the request. If a request has no deadline entered, the action is flagged "deadline not recorded" (`needs_review`), never given a default. | L3 Art. 10; requirements rule "never silently choose" |
| R-CR-4 | For products in scope, the crisis-list block CL-01 to CL-05 is required for export. | S1 §2.2.2; L3 Art. 9 |
| R-CR-5 | The forecast window is 6 months from the announced start month; the tool shows which months each forecast must cover. | G2 §3.4.5 |
| R-CR-6 | A stock warning or a new shortage event on an in-scope product creates an "immediate report" task. | L3 Art. 10 |
| R-CR-7 | Every deadline met or missed is kept, with who submitted what and when, for the evidence pack. | G5; step 37 |
| R-CR-8 | Times are stored in UTC and shown in Brussels time; the 2-day SPP clock stays in **calendar days** (as built), unless the owner decides otherwise. | Company policy; S1 says "two days" without defining them |

---

## 4. Notification assistant

### What it is, and what it is not

It **prepares**: it works out when each authority must be told, drafts the notification from data the tool already holds, shows what is missing, and reminds about updates. A person **sends** it, through the national portal or ESMP, and records the reference. The assistant never sends anything, and it never advises against notifying: the availability of alternatives does not change the duty to notify (G4).

### Clocks it computes

| Situation | Today (until the new Regulation applies) | Under the new Regulation (L4, from its application date) |
| --- | --- | --- |
| Permanent cessation of marketing in a country, or MA withdrawal | ≥ 2 months before (L1, L2) | ≥ 12 months before the final delivery |
| Temporary suspension of marketing | ≥ 2 months before (L1) | ≥ 6 months before |
| Expected supply disruption (shortage) | As early as possible once confirmed (G1); national timeframes apply too | As early as possible, ≥ 6 months before if expected to last > 2 weeks |
| Unforeseen disruption (exceptional circumstances) | As soon as aware (L1, G1) | As soon as aware |
| Crisis-list product (L3) | Immediately, to EMA | Immediately |
| Updates and resumption of supply | Report as they happen (G1, G4) | Same |

The switch from "today" to "new Regulation" is a dated setting (`notifications.new_regulation_applies_from`), left empty until the date is published in the Official Journal.

**National rules** differ and change. Germany, France, Italy and Spain each have their own scope and timing; for example, one source reports Italy shortened its notice from 4 to 2 months for listed packs. The tool will keep a **country table**: authority, portal, reporting format, any national notice period, and its legal source. Each entry carries a "verified by / on" field, and a country without a verified entry falls back to the EU rule with a warning. **No national period ships without a cited source and a person's verification.**

### What it drafts

Fields follow G1 Annex 1 (minimum fields marked) and, for CAPs, the ESMP routine reporting data elements (G2 chapter 2):

| Notification field | Filled from |
| --- | --- |
| Product name, procedure type, MA number, ATC, substance, form, strength, routes, pack sizes | `products`, `pack_sizes` |
| Start date (may be anticipated), expected end date, status (Potential/Actual/Resolved, ESMP) | `shortage_events`, or the what-if or constructor scenario that raised it |
| Reason (ESMP root-cause code), point in the supply chain | `shortage_events` (codes already validated, section 7 of the requirements) |
| Impacted countries | the product's markets, minus countries already notified |
| Other authorities notified | `shortage_notifications` |
| Risk assessment of impact, market share, sales volume, stock in the supply chain | R-PI-2 market share, `market_volumes`, `stock_positions`, early-warning months of cover |
| Proposed mitigation | M-01 measures, alternative sites from the supply chain map, ESMP mitigation codes |
| Alternatives | entered by a person (the tool does not judge therapeutic alternatives) |
| Contact | the i-SPOC from the MAH's legal entity (P-16, P-17) |

Output: one draft per authority (PDF and Word), plus an ESMP-ready field list for CAPs. Anything missing from the minimum set is listed before the draft can be marked "ready".

### Triggers (the assistant suggests; a person confirms)

1. A **planned market action** is entered: cessation, suspension or withdrawal for a product and country, with a date. The latest notification date is computed, and the action is flagged if that date has already passed.
2. A **shortage event** is Potential or Actual, but not every impacted country has a notification recorded.
3. The **stock early warning** turns red (< 1 month of cover): "is this a shortage to notify?"
4. A **what-if or constructor change** is applied that removes the only active site of a step.
5. A **crisis-list product** shows any of the above (immediate, R-CR-6).
6. An **open notification** has newer information (dates, root cause) or supply has resumed: "send an update / resumption notice".

### Rules (proposed)

| Rule | Requirement | Basis |
| --- | --- | --- |
| R-NT-1 | Notice periods come from config, each with its legal source and the date the rule applies from; today: L1/L2; later: L4. | L1, L2, L4 |
| R-NT-2 | Every impacted country's NCA is notified; CAPs also go to EMA (ESMP). The assistant shows which are still missing. | G1 §6; G2 |
| R-NT-3 | National periods are used only when a country entry has a source and a verification by a named person; otherwise the EU rule applies with a warning. | Company policy; G1 §5 |
| R-NT-4 | A draft follows G1 Annex 1; the minimum fields must be filled or marked "not yet known" before it is ready. | G1 §7 |
| R-NT-5 | The assistant never sends. A person records the sending date and the authority's reference; that creates a `shortage_notifications` row, which then counts in R-SC-2 as usual. | Company policy; R-SC-2 |
| R-NT-6 | The assistant never discourages a notification because alternatives exist or because notifications raise the supply risk class. | G4 |
| R-NT-7 | Updates and resumption of supply create follow-up tasks until the event is closed. | G1, G4 |
| R-NT-8 | Under the new Regulation, a cessation of a critical product adds the "public statement on MA transfer or letter of access" task before notification. | L4 |

---

## 5. Decisions for you

| # | Question | Options | Recommendation |
| --- | --- | --- | --- |
| D1 | Sign-in | A company SSO · B own accounts · C demo "sign in as" | C now, built for A |
| D2 | Four-eyes on sign-off (R-RO-4) | on · off · on for HIGH products only | On |
| D3 | Electronic signatures in the GMP sense | no (approval with name and time) · yes | No, for a portfolio project |
| D4 | "Two days" for the SPP | calendar days (as built) · working days | Calendar days: the stricter reading |
| D5 | New Regulation notice periods | add now, switched off until a date is set · wait for the Official Journal | Add now, switched off |
| D6 | National rules | none, EU rule only · RA fills the country table · I research a first draft for 4–5 countries for RA to verify | RA fills it; I can draft entries with sources, marked unverified |
| D7 | Planned market actions (cessation, suspension) | new table and form · out of scope | New table: it is the main trigger of the 12-month and 6-month clocks |
| D8 | Crisis rehearsal mode | yes · no | Yes, on a dataset copy |

## 6. Build plan once approved

| Step | Content | Done when |
| --- | --- | --- |
| 47 | Roles: sign-in (per D1), role checks on every API action, four-eyes, admin separation, oversight summary | Tests show each role allowed or refused per the matrix, sign-off refused for the only editor, history names the signed-in person; browser tests sign in as each demo person |
| 48 | Crisis actions and deadline board, rehearsal mode, crisis badges, CL-01 to CL-05 required | Tests: 2-week PMS clock, deadline missing → flagged not defaulted, in-scope product requires CL block, overdue shown; a rehearsal on a copy passes end to end |
| 49 | Notification assistant: market actions, clocks, country table, drafts (PDF/Word/ESMP fields), triggers, follow-ups | Tests: 2-month and (when switched on) 12/6-month clocks, missing countries listed, draft minimum fields checked, recording a notification adds an R-SC-2 count; a browser test drafts and records one |

All three keep the project's rules: thresholds and periods in config with their source, no invented
EMA rules, open points flagged `needs_review`, and fictional data only.
