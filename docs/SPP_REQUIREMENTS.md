# SPP Navigator: regulatory requirements

Source of truth for the rules SPP Navigator must implement. Written from EMA's 2026 Shortage Prevention Plan guidance and template, checked line by line against the original PDFs.
Version 2 · 19 November 2026.

---

## 0. Instructions for Claude Code

- Treat this file as the specification. Do not invent regulatory rules that are not written here.
- The original EMA documents are in `docs/sources/` (file names in section 1). When a rule here seems unclear, read the cited section there before coding.
- Every rule has an ID (for example `R-PI-2`). Put the ID in the code comment and the test name that implements it.
- Thresholds marked **[CONFIG]** live in one file (`config/rules.yaml`), never hard-coded. EMA may change them.
- Where EMA's text leaves a case undefined, follow the default in section 11 and set `needs_review = true` on the result. Never silently pick an answer.
- Every computed score stores the inputs that produced it, so the UI can show why (traceability).
- All company data in this project is synthetic. Never add real company names, sites or volumes.
- Paraphrase EMA's wording in the UI and show the reference next to each rule (for example "EMA/160238/2026 §2.2.1").

---

## 1. Source documents

| ID | Document | Reference | Date | File in `docs/sources/` |
| --- | --- | --- | --- | --- |
| S1 | Guidance for industry on implementing Shortage Prevention Plans (SPP), incl. Annex I template | EMA/160238/2026 | 17 Jul 2026 | `guidance-industry-implementing-shortage-prevention-plans-spp_en.pdf` |
| S2 | SPP template, "minimum set of information" (identical in content to S1 Annex I) | EMA/122659/2026 | 17 Jul 2026 | `shortage-prevention-plans-spp-template_en.pdf` |
| S3 | ESMP implementation guide for MAHs (controlled vocabularies) | – | 28 Apr 2026 | not stored; [link](https://www.ema.europa.eu/system/files/documents/other/20260428_mah-implementation-guide_for-publication-en.pdf) |
| S4 | Union list of critical medicines, version 2.1 (revision 2) | EMA/229885/2026 | 4 Nov 2026 | `union-list-critical-medicines-en.xlsx` |
| S5 | SPP and SMP pilot report | – | Dec 2025 | `shortage-prevention-plan-spp-shortage-mitigation-plan-smp-pilot-report_en.pdf` |
| S6 | Good practices for industry for the prevention of human medicinal product shortages | EMA/760980/2022 | 2023 | `good-practices-industry-prevention-human-medicinal-product-shortages_en.pdf` |
| S7 | Guidance for industry on implementing shortage mitigation plans (SMP) | EMA/183138/2024 | 10 Sep 2024 | `guidance-industry-implementing-shortage-mitigation-plans-smp_en.pdf` |
| S8 | Medicine shortage mitigation plan template | EMA/549303/2023 | 13 Jun 2024 | `medicine-shortage-mitigation-plan-template_en.pdf` |

Legal basis: Article 117(1) and Annex IV Part V of the new EU pharmaceutical Regulation (application expected from mid-2027, date not final). Crisis requests: Regulation (EU) 2022/123, Articles 9 and 10. Supply obligation: Article 56(3) of the new pharmaceutical Directive.

**Definitions**
- *Shortage*: supply does not meet demand at a national level (S6 §4, harmonised EMA-HMA definition).
- *Key input*: input material other than an active substance needed to manufacture the product, including primary packaging, excipients, solvents and reagents (S1 footnote 1, from the Critical Medicines Act).

---

## 2. Scope and general obligations

| Rule | Requirement | Source |
| --- | --- | --- |
| R-G-1 | An SPP is required for every human medicine with prescription-only status in one or more EU/EEA countries, plus products the Commission adds under Art. 126(2b). | S1 §1.2, §1.3 |
| R-G-2 | SPPs are submitted only on request: from an NCA, EMA, or the Commission in crisis preparedness. | S1 §1.2 |
| R-G-3 | After a request the MAH has **two days** to submit a copy. | S1 §1.2 |
| R-G-4 | SPPs may be grouped for medicines sharing a common supply chain, at the MAH's discretion, if the Annex I data can still be provided within two days. | S1 §1.3 |
| R-G-5 | Apply ICH Q9 and ICH Q12. The MAH's senior management should oversee development and updates. | S1 §1.3 |
| R-G-6 | The SPP may form part of the annual product quality review. | S1 §1.3 |
| R-G-7 | Update the SPP when relevant changes occur, for example MSSG recommendations, after a critical shortage, or supply chain changes. | S1 §1.2, §1.3 |
| R-G-8 | Provide information based on the MAH's knowledge, responsibilities and contractual access. Where data are unavailable, justify it clearly and add a qualitative assessment of the risks and potential supply impact. | S1 §1.3 |
| R-G-9 | Detail, effort and documentation are proportionate to the risk level. | S1 §1.1, §3.1 |
| R-G-10 | Authorities may ask for additional information. Confidentiality claims are assessed; commercially confidential information is protected. | S1 §1.3 |

---

## 3. Template structure (what the export must contain)

Follow S2 section by section, in this order. Legal references are the Annex IV Part V codes printed in the template. "Data required" notes come from S1 §2.1.

### Section 1: Product details

| Field ID | Field | Legal ref | Data required (S1 §2.1) | Likely source |
| --- | --- | --- | --- | --- |
| P-01 | Product name | 1(a) | Complete trade name | RIM |
| P-02 | Active substance(s) name | 1(b) | | RIM |
| P-03 | Active substance manufacturer(s) | 1(b) | Each site, **flagged active / non-active** | Network master |
| P-04 | Finished product manufacturer(s) | 1(c) | Each site, **flagged active / non-active** | Network master |
| P-05 | Key inputs and suppliers | none | Not required by the Regulation; part of the Critical Medicines Act and may be requested | Procurement |
| P-06 | ATC code | 1(d) | | RIM |
| P-07 | Therapeutic indication(s) | 1(e) | Authorised indications | RIM |
| P-08 | Pharmaceutical form | 1(f) | | RIM |
| P-09 | Strength(s) | 1(g) | | RIM |
| P-10 | Route(s) of administration | 1(h) | | RIM |
| P-11 | Pack size(s) | 1(i) | Marketed pack sizes **per Member State, with unit of measurement** | RIM / PMS |
| P-12 | Authorisation details | 1(j) | Procedure: national, mutual recognition, decentralised or centralised; Member States involved; MA number(s) | RIM |
| P-13 | Member States where placed on the market | 1(k) | EU/EEA countries | RIM / commercial |
| P-14 | MAH name | 3(a) | | RIM |
| P-15 | MAH address | 3(a) | | RIM |
| P-16 | Contact person name | 3(b) | Preferably the iSPOC registered in EMA's IRIS platform | RIM |
| P-17 | Contact person details | 3(b) | Email and telephone | RIM |

### Section 2(a): Patient impact

| Field ID | Field | Value |
| --- | --- | --- |
| PI-01 | Therapeutic indication and alternative marketed products | High / Medium / Low per `R-PI-1` |
| PI-02 | Estimated market share by Member State, previous 12 months | High / Medium / Low per `R-PI-2`, plus the per-country table and EU total in % |
| PI-03 | Impact considering both elements | High / Medium / Low per `R-PI-3` |

### Section 2(b): Supply chain risk assessment

| Field ID | Field | Template ref |
| --- | --- | --- |
| SC-MAP | Visual supply chain map (minimum: API and finished-product sites and their locations) | 2(b)(i) |
| SC-01 | Manufacturing sites at each step of the process | 2(b)(i) |
| SC-02 | Location of each site | 2(b)(i) |
| SC-03 | Share of production volume per site | 2(b)(i) |
| SC-04 | Vulnerabilities and dependencies per site | 2(b)(i) |
| SC-05 | Root causes of resolved shortages and mitigation measures taken | 2(b)(ii) |
| SC-CLASS | Supply chain risk classification per `R-SC-3` | S1 §2.2.2 |

### Crisis-list block (S1 §2.2.2; Reg. 2022/123)

Fill only if the product is on a public health emergency or major event critical medicines list. Otherwise leave blank.

| Field ID | Field |
| --- | --- |
| CL-01 | Information on production capacity |
| CL-02 | Information on supply capacity |
| CL-03 | Potential alternative production sites for the finished product |
| CL-04 | Potential alternative production sites for active substances |
| CL-05 | Minimum stock levels of the medicinal product |

### Section 3: Final risk classification

High / Medium / Low per `R-FC-1`, "with separate risk classification if necessary". Print the template's proportionality note.

### Section 4: Shortage management measures

| Field ID | Measure | Template ref |
| --- | --- | --- |
| M-01 | Risk control strategy in place, including strategies to minimise shortage risk and how they are implemented | 2a(a) |
| M-02 | Process for detecting and notifying supply disruptions | 2a(b) |
| M-03 | Process for checking effectiveness, reviewing and updating the SPP | 2b |
| M-04 | Methodology for establishing the demand forecast | 2c |

Reproduce the section 4 codes (2a(a), 2a(b), 2b, 2c) as printed, even though they differ from section 2's.

---

## 4. Scoring rules

All thresholds are **[CONFIG]**.

### R-PI-1 Therapeutic indication and alternatives (S1 §2.2.1a)

```
if product matches the Union list (see R-REF-1):                       HIGH
elif on the Union long list (not adopted yet) or on any EU/EEA
     critical medicines list (store the list reference):               MEDIUM
else:                                                                  LOW
```

### R-PI-2 Market share (S1 §2.2.1b, footnotes 5 and 6)

- Unit: **INN + pharmaceutical form** (footnote 5).
- Window: **previous 12 calendar months**.
- Use demand under normal supply only: exclude months with supply restrictions or controlled distribution (footnote 6).
- Store the share per Member State and the EU-level share, in %.

```
eu = EU-level share; ms_max = highest single-Member-State share
if eu > 50:            HIGH
elif 25 <= eu <= 50:   MEDIUM
elif ms_max > 50:      MEDIUM
else:                  LOW
```

### Matrix M (used for R-PI-3 and R-FC-1, S1 §2.2.1 and §3)

| Row \ Column | HIGH | MEDIUM | LOW |
| --- | --- | --- | --- |
| **HIGH** | HIGH | HIGH | MEDIUM |
| **MEDIUM** | HIGH | MEDIUM | MEDIUM |
| **LOW** | MEDIUM | MEDIUM | LOW |

### R-PI-3 Overall patient impact

`M[R-PI-1][R-PI-2]`

### R-SC-1 Structural criteria (S1 §2.2.2)

| ID | Criterion (S1 wording, paraphrased) | Default test **[CONFIG]** |
| --- | --- | --- |
| SC-C1 | A limited number of manufacturing sites at any step | fewer than 3 sites for the active substance or the finished product, counting sites approved or submitted for approval (mirrors S1's "> 2 sites" for a diversified chain) |
| SC-C2 | Sites concentrated in a single geographical location | all sites of the API step, or of the FP step, in one country |
| SC-C3 | A high share of production volume at one site | any site with >= 80% of a step's volume |
| SC-C4 | Identified vulnerabilities and dependencies | at least one vulnerability with **no appropriate mitigation** recorded (S1 footnote 8) |

`structural = SC-C1 or SC-C2 or SC-C3 or SC-C4`

### R-SC-2 Counting shortage notifications (S1 §2.2.2, footnote 10)

```
count = notifications where
    duration > 1 month                        # [CONFIG] > 30 days
    and notified at national level or to EMA, in the EU
    and within the past 3 years               # [CONFIG] rolling 36 months
Each competent authority notified counts separately: one interruption notified to 4 NCAs = 4.
```

### R-SC-3 Supply chain risk level (S1 §2.2.2)

S1 defines High as structural AND more than 5 notifications. Medium is met by any one of three alternatives: (a) a diversified chain (> 2 API/FP sites) AND fewer than 5 notifications; (b) limited identified vulnerabilities and dependencies; (c) structural AND 0–5 notifications. Low is no supply chain risk identified and no shortage notified in the past 3 years.

```
limited = any vulnerability recorded WITH a mitigation, and not structural
n = R-SC-2

if structural and n > 5:          HIGH
elif structural:                  MEDIUM                    # alternative (c), n = 0..5
elif n == 0 and not limited:      LOW
elif limited:                     MEDIUM                    # alternative (b)
elif n < 5:                       MEDIUM                    # alternative (a)
else:                             MEDIUM, needs_review      # diversified, no open vulnerabilities, n >= 5: not defined by S1 (Q2)
```

### R-FC-1 Final classification (S1 §3)

`M[R-PI-3][R-SC-3]` (row = patient impact, column = supply chain risk).

### R-MM-1 Management measures by risk level (S1 §3.1)

| Final class | Each of M-01 to M-04 |
| --- | --- |
| LOW | "In place: yes / no" |
| MEDIUM, HIGH | "In place: yes / no" plus a description |

Content expected in the descriptions:

| Measure | What to cover (S1 footnotes 11–14) | Company-wide procedure allowed? |
| --- | --- | --- |
| M-01 | Safety stocks (MAH buffer stock, national stockpile obligations, national minimum stocks); other active API, critical raw material or FP sites registered or under evaluation, and activation time for non-active sites; distribution restrictions (quantitative quota, or qualitative quota and patient prioritisation); other measures or national specifications | No: product-specific |
| M-02 | Stock monitoring; internal communication across departments and national affiliates; reporting from wholesalers and pharmacies for early detection; notification to authorities | Yes |
| M-03 | How effectiveness is checked and how the SPP is reviewed and updated | Yes |
| M-04 | How demand is calculated and monitored, and actions when demand rises or falls; seasonal variation where relevant | Yes, if it covers the whole portfolio |

Store procedures once and link them to products.

---

## 5. Worked test cases

Write these as unit tests first.

| Test | Inputs | Expected |
| --- | --- | --- |
| TC-01 | On Union list; EU share 60% | PI-1 HIGH, PI-2 HIGH, PI-3 HIGH |
| TC-02 | No list; EU 30% | PI-1 LOW, PI-2 MEDIUM, PI-3 MEDIUM |
| TC-03 | No list; EU 10%; Malta 70% | PI-2 MEDIUM, PI-3 MEDIUM |
| TC-04 | No list; EU 10%; all MS <= 50% | PI-3 LOW |
| TC-05 | EU exactly 50% / exactly 25% / 24.9% with all MS <= 50% | MEDIUM / MEDIUM / LOW |
| TC-06 | On one Member State's national critical list only | PI-1 MEDIUM, list reference stored |
| TC-07 | Amoxicillin (ATC J01CA04), oral | Union list match, PI-1 HIGH |
| TC-08 | Esomeprazole (ATC A02BC05), oral tablets | No match: the list covers intravenous use only. PI-1 LOW unless another list applies |
| TC-09 | Market share includes 2 months of controlled distribution | Those months excluded from the 12-month window |
| TC-10 | 1 FP site (SC-C1); 7 notifications | SC HIGH |
| TC-11 | 1 FP site; exactly 5 notifications | SC MEDIUM |
| TC-12 | 2 API sites, 3 FP sites, nothing else | SC-C1 true, SC MEDIUM |
| TC-13 | 3 API + 3 FP sites in 3 countries, no vulnerabilities, 0 notifications | SC LOW |
| TC-14 | Same as TC-13 but 3 notifications | SC MEDIUM (alternative a) |
| TC-15 | Same as TC-13 plus one mitigated vulnerability, 0 notifications | SC MEDIUM (alternative b) |
| TC-16 | Same as TC-13 but 6 notifications | SC MEDIUM, `needs_review = true` |
| TC-17 | One unmitigated single-source excipient; 8 notifications | SC-C4 true, SC HIGH |
| TC-18 | One 2-month interruption notified to 4 NCAs; one 3-week shortage; one shortage 4 years ago | count = 4 |
| TC-19 | PI HIGH + SC LOW / PI LOW + SC HIGH / PI MEDIUM + SC HIGH / PI LOW + SC LOW | MEDIUM / MEDIUM / HIGH / LOW |
| TC-20 | Final LOW | M-01 to M-04 accept yes/no without description; export passes |
| TC-21 | Final MEDIUM, M-02 has yes but no description and no procedure link | Export blocked with a completeness error |

---

## 6. Supply chain map and vulnerabilities

The map is required for every product. At minimum it shows API and finished-product sites and their locations (S1 footnote 7). For each step: sites, locations, volume share per site, vulnerabilities and dependencies per site.

**Manufacturing steps.** Reuse ESMP's "point in supply chain" codes (S3) so shortage history and the map share one vocabulary:

`ActSubInt` active substance intermediate · `ActSub` active substance · `SupplyRawExcPack` raw materials, excipients, packaging components · `FinProdMan` finished product manufacturing · `PriPack` primary packaging · `SecPack` secondary packaging · `BatchCtrlTest` batch control testing · `BatchRelease` batch release · `Importation` · `DistrRelProd` distribution of released products · `NotSupplyRel` not related to supply chain · `Other`

**Vulnerability types** (S1 footnotes 8 and 9):

| Code | Vulnerability |
| --- | --- |
| V-SINGLE-SUPPLIER | Single-source supplier |
| V-SINGLE-SITE | Single-site manufacturing |
| V-LEAD-TIME-PROD | Long production lead time |
| V-LEAD-TIME-RESTART | Long lead time to restart supply |
| V-BOTTLENECK | Known bottleneck |
| V-SUPPLIER-DELAY | Delays from critical suppliers, last 3 years (with details) |
| V-BATCH-REJECT | Batch rejections, last 3 years |
| V-QUALITY-DEFECT | Quality defects, last 3 years |
| V-RECALL | Recalls from the EU/EEA market, last 3 years |
| V-VULN-EVAL | Found by the vulnerability evaluation under the new legislation |
| V-OTHER | Other (free text) |

Each record: site, step, type, description, date identified, mitigation (optional text), status (`open` / `mitigated`). Only `open` records without mitigation count for SC-C4.

---

## 7. Shortage history

List shortages longer than one month notified at national level or to EMA over the past **3 calendar years**, with root causes and mitigation measures (S1 §2.2.2). Note: the scoring count in R-SC-2 says "past 3 years"; keep both windows configurable.

Use ESMP vocabularies (S3):

**Status:** `Potential` · `Actual` · `Resolved` · `No shortage`

**Root cause:**

| Code | Meaning |
| --- | --- |
| ManufProdRel | Manufacturing issues preventing production or release |
| ManufPeople | Manufacturing: restrictions on people |
| ManufGMPNonComp | Manufacturing: GMP non-compliance |
| ManufCapacity | Manufacturing: capacity issues |
| QualDefProdPreventRelease | Quality: suspected defect preventing batch release |
| QualDefProdRecall | Quality: suspected defect requiring batch recall |
| RegMaRestSus | Regulatory: MA restricted or suspended |
| RegApprDelay | Regulatory: approval delay |
| UnexIncDemCoStock | Demand: consumer stockpiling |
| UnexIncDemMsStock | Demand: Member State stockpiling |
| UnexIncDemChangePresBeh | Demand: change in prescribing behaviour |
| UnexIncDemChangeInUse | Demand: change in use (off label or MA change) |
| UnexIncDemUnavailOtherMah | Demand: other MAHs unavailable |
| DistrAir / DistrSea / DistrLand | Distribution: air / sea / land transport |
| DistrExport / DistrImport | Distribution: export / import restrictions |
| ComPricing | Commercial: pricing and reimbursement |
| ComInsolvency | Commercial: insolvency |
| ComPrioOtherMarkets | Commercial: prioritisation of other markets |
| ComBusinessStrat | Commercial: other business strategy |
| Other | Other |

**Mitigation measures:** `AltActSubMan` · `AltFinProdMan` · `AltBatchCtrlSite` · `AltBatchRelSite` · `SupForeignLang` · `SupUnauthProd` · `RelProdQualDef` · `IncProdCurrentSite` · `OtherPresSameProd` · `ECMP` · `ResManIssues` · `ChangeTransport` · `ExpedShipment` · `PrioSupCritCustom` · `AltRawMaterial` · `Other` (meanings in S3 Annex 1).

---

## 8. Reference data

### R-REF-1 Union list of critical medicines (S4)

File structure, checked on version 2.1 rev. 2:

- One sheet, `Final version`. Rows 1–13 are title rows (reference EMA/229885/2026, date 2026-11-04). **Header on row 14.**
- Columns: `ATC level 5` · `ATC description` (substance name in capitals, e.g. `AMOXICILLIN, CLAVULANIC ACID`) · `Route of administration` (comma-separated, e.g. `oral use, intravenous use`) · `Date of inclusion`.
- ATC level-4 group headings sit between entries as rows with column A empty (e.g. `A10A - Insulins and analogues`). Skip them; optionally keep as a group label.
- **299 entries**, no duplicate ATC codes. Inclusion dates: 262 on 2023-12-01, 28 on 2024-12-16, 9 on 2025-12-01.
- Two footer rows at the end hold contact text; skip rows whose ATC cell is not a 7-character code.

Matching rule: a product is on the list when its **ATC level-5 code matches AND at least one of its routes appears in that entry's routes**. A product can share the ATC code but not the route (TC-08). Store list version and inclusion date on the match.

### Other reference data

| Data | Status |
| --- | --- |
| Union "long list" | Not adopted yet ("once adopted", S1 footnote 4). Empty table. |
| National critical lists | Store list name, country, date and entries. Manual upload in v1. |
| Crisis (PHE / major event) lists | Manual flag per product in v1. |
| GMP status (EMA EudraGMDP) | Later phase. |

---

## 9. Data model (proposal)

```
Product(id, name, inn[], pharmaceutical_form, strengths[], routes[], atc, indications, ma_procedure[national|MRP|DCP|centralised], ma_numbers[], member_states_involved[], markets[], mah_id, rx_status_by_country)
PackSize(id, product_id, country, size, unit)
ProductGroup(id, inn, pharmaceutical_form, products[])            # scoring unit; also the SPP grouping unit (R-G-4)
Site(id, name, city, country, legal_entity, gmp_status)
SupplyLink(id, product_group_id, step_code, material, site_id, volume_share_pct, approval_status[approved|submitted], active: bool, activation_time_days)
                                                                  # material separates the APIs of a combination product; SC-C1/C2 apply per API
SiteAlias(site_id, alias, used_in)                                # other systems name the same site differently
KeyInput(id, product_group_id, material, input_type[excipient|primary_packaging|solvent|reagent|other], supplier_site_id, single_source: bool)
Vulnerability(id, site_id, step_code, type, description, identified_on, mitigation, status[open|mitigated])
ShortageEvent(id, product_group_id, start, end, status, root_cause_code, point_code, mitigation_codes[], notes)
ShortageNotification(id, event_id, authority, country, notified_on)   # one row per competent authority notified (R-SC-2)
MarketVolume(product_group_id, country, month, own_units, total_market_units, restricted_supply: bool, source)
                                                                  # shares are computed, never stored: EU share = sum(own) / sum(total) over EU countries,
                                                                  # including countries where the MAH sells nothing (their total still counts)
CriticalListEntry(id, list_type[union|long|national|crisis], list_name, country, version, atc, substance, routes[], included_on)
Procedure(id, title, doc_ref, scope[company|portfolio])           # for M-02..M-04
ManagementMeasure(id, product_group_id, measure_code[M-01..M-04], in_place: bool, description, procedure_id)
DataGap(id, product_group_id, field_id, justification, qualitative_risk)
Signoff(id, product_group_id, section, owner_role, user, signed_at)
SPP(id, product_group_id, version, generated_at, pi1, pi2, pi3, sc_flags_json, sc_count, sc_level, final_class, needs_review, inputs_snapshot_json)
```

---

## 10. Design implications from EMA's pilot (S5)

- Of 19 MAHs in scope, 15 took part and sent 29 SPPs. Three companies gave comprehensive replies, 6 acceptable and 6 insufficient, with many required fields blank. **Build a completeness check that blocks export until each field is filled or justified (R-G-8).**
- Eight MAHs needed extensions, with delays of two weeks to three months. Half rated the template too extensive and time-consuming. **Pre-filled, current data is the core feature: the legal deadline will be two days.**
- MAHs asked for clarification on classifying supply risk. **Show rule, inputs and result side by side.**
- One company was inconsistent across molecules. **Use one shared vocabulary and reusable company-wide procedures.**

---

## 11. Ambiguities and default decisions

| ID | Issue | Status | Default |
| --- | --- | --- | --- |
| Q1 | SC-C1 to SC-C3 have no numbers ("limited number", "single geographical location", "high share") | Open | Values in R-SC-1, [CONFIG]; show as company policy in the UI |
| Q2 | A diversified chain with no open vulnerabilities and 5 or more notifications fits none of S1's classes | Open | MEDIUM + `needs_review` |
| Q3 | Scoring count says "past 3 years"; history list says "past 3 calendar years" | Confirmed in S1, both wordings exist | Two config values: rolling 36 months for scoring, 3 calendar years for the history list |
| Q4 | Market-share window and exclusions | Resolved (S1 footnote 6) | 12 calendar months, exclude restricted or controlled-distribution months |
| Q5 | Union list file structure | Resolved | Section 8 |
| Q6 | Union long list | Not adopted | Empty table |
| Q7 | Legal application date | Not final | Show "expected mid-2027" |
| Q8 | Meaning of "diversified" | Resolved (S1: "> 2 sites for API/FP", approved or submitted) | SC-C1 default |
| Q9 | Medium alternative (b) "limited identified vulnerabilities" overlaps with SC-C4 | Open | SC-C4 counts only unmitigated vulnerabilities; mitigated ones trigger alternative (b) |
| Q10 | Union list names combinations as one entry ("AMOXICILLIN, CLAVULANIC ACID") | Open | Match on ATC code, not name; use the name only for display |
| Q11 | Scope covers EU/EEA countries, but market-share thresholds say "EU level" and "any individual EU market" | Open | Scope (R-G-1): EU + EEA. Market share (R-PI-2): EU-27 only [CONFIG]; Norway, Iceland, Liechtenstein shown but not counted |
| Q12 | Notifications to EMA (centralised products) | Open | Count each notification to EMA like one to an NCA |

---

## 12. Out of scope for version 1

- Real ERP, RIM or ESMP connections (use CSV upload).
- Shortage Mitigation Plans (S7, S8): a separate plan written when a shortage occurs. Good candidate for version 2, since it reuses the same product and site data.
- Computer system validation (mention in README only).
- Swiss, US (DSCSA) or Critical Medicines Act vulnerability assessments.
