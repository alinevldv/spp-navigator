# Alpenrose Pharma: synthetic test company for SPP Navigator

A fictional mid-sized pharma company with 21 product families, 32 manufacturing and supplier sites, 50 customers in 16 countries, and three years of shortage history. Each product is built to exercise one or more rules in `SPP_REQUIREMENTS.md`, and `expected_results.csv` holds the correct answer for every product.

All company, site, supplier, customer and person names are invented. Any resemblance to real organisations is coincidental. Active substances, ATC codes and regulators are real, so the tool can be tested against EMA's rules and the real Union list of critical medicines.

**As-of date for every calculation: 19 November 2026.**

---

## The company

Alpenrose Pharma AG is headquartered in Zug, Switzerland. It sells generics, a few hospital injectables and two biosimilars in 15 EU/EEA countries plus Switzerland.

- **EU marketing authorisation holder:** Alpenrose Pharma Europe B.V., Amsterdam. Its iSPOC is Dr. Lena Brunner.
- **Affiliates:** ten sales companies covering DE, FR, IT, ES, PL, Nordics, Benelux, CEE, Ireland/Malta and PT.
- **Own plants:**
  - Brno (CZ), oral solids
  - Cork (IE), sterile injectables
  - Visp (CH), non-EU plant
  - Venlo (NL), importation and EU batch release
- **Contract manufacturers:** six CMOs in IT, ES, DE (two), PT and SK.
- **Suppliers:** API suppliers in China, India and Europe. Key-input suppliers for vials, stoppers, propellant, coating and capsule shells. One contract test lab and one central EU warehouse in Vienna.
- **Customers per country:** a wholesaler, a hospital tender body and a pharmacy chain. FR and DE also have a national stockpile agency.

---

## Portfolio and expected results

EU share and highest single-country share are over the previous 12 calendar months (Nov 2025 – Oct 2026), excluding restricted-supply months. n = counted shortage notifications.

| Group | Product | Impact | Supply | n | Final | What it tests |
| --- | --- | --- | --- | --- | --- | --- |
| G01 | Amoxicillin 500 mg capsules | HIGH | HIGH | 7 | **HIGH** | Union list; single API source in China; notification counting traps (TC-18) |
| G02 | Amoxicillin/clavulanic acid tablets | HIGH | MEDIUM | 2 | **HIGH** | Combination product: each API needs 3 sites; diversified chain, alternative (a); data gap |
| G03 | Esomeprazole 40 mg tablets (oral) | LOW | LOW | 0 | **LOW** | Same ATC as G04, but oral is **not** a listed route (TC-08) |
| G04 | Esomeprazole 40 mg injection (IV) | MEDIUM | MEDIUM | 4 | **MEDIUM** | IV route **is** listed; site alias in vulnerability; M-02 incomplete, export must be blocked (TC-21) |
| G05 | Metoclopramide injection | HIGH | MEDIUM | 5 | **HIGH** | EU share above 50%; exactly 5 notifications (TC-11) |
| G06 | Insulin human (centralised) | MEDIUM | MEDIUM | 0 | **MEDIUM** | Open 9-month restart vulnerability; a *potential* shortage notified to EMA must not count |
| G07 | Bevacizumab biosimilar (centralised) | MEDIUM | MEDIUM | 0 | **MEDIUM** | National critical list only (TC-06); CMO data gap with justification |
| G08 | Rosuvastatin 10 mg | MEDIUM | MEDIUM | 0 | **MEDIUM** | EU share exactly 50.0% (TC-05); mitigated vulnerability, alternative (b) (TC-15) |
| G09 | Salbutamol inhaler | HIGH | MEDIUM | 1 | **HIGH** | Restricted-supply months must be excluded (TC-09); single-source propellant |
| G10 | Levothyroxine 50 µg | MEDIUM | LOW | 0 | **MEDIUM** | 0.8% EU share but 70% in Malta (TC-03) |
| G11 | Ibuprofen 600 mg | LOW | MEDIUM | 6 | **MEDIUM** | Prescription-only in DE and AT only; diversified with 6 notifications: `needs_review = Y` (TC-16) |
| G12 | Vancomycin 1 g | MEDIUM | HIGH | 8 | **HIGH** | Both API sites in China; single-source vials (TC-17) |
| G13 | Ceftriaxone 1 g and 2 g | HIGH | LOW | 0 | **MEDIUM** | Two strengths in one group; third site only *submitted* and must count (ignoring it wrongly gives HIGH) |
| G14 | Morphine injection | MEDIUM | MEDIUM | 2 | **MEDIUM** | 90% volume at one site; inactive backup site with 270-day activation |
| G15 | Paracetamol IV | HIGH | MEDIUM | 3 | **HIGH** | On a crisis list: capacity fields required; minimum stock missing |
| G16 | Heparin injection | HIGH | MEDIUM | 3 | **HIGH** | 51% share in Ireland only; both API sites in China |
| G17 | Cetirizine 10 mg | – | – | – | **out of scope** | Non-prescription everywhere (R-G-1) |
| G18 | Mefenamic acid 500 mg | – | – | – | **out of scope** | Authorised only in Switzerland |
| G19 | Norepinephrine infusion | HIGH | MEDIUM | 0 | **HIGH** | Made only in the Swiss plant; imported and released in NL |
| G20 | Lisinopril 10 mg | LOW | LOW | 0 | **LOW** | Plain low product: yes/no answers only (TC-20); ERP code without RIM code |
| G21 | Amlodipine 5 mg | LOW | LOW | 0 | **LOW** | ERP code pointing to a retired RIM code |

Totals: 8 HIGH, 8 MEDIUM, 3 LOW, 2 out of scope. The full answer key, with each structural flag (C1–C4), the EU share and the highest single-country share, is in `expected_results.csv`.

---

## Files

| File | Rows | Contents |
| --- | --- | --- |
| `legal_entities.csv` | 12 | HQ, EU MAH (with iSPOC contact), affiliates |
| `product_groups.csv` | 21 | INN + pharmaceutical form, ATC, routes, scenario description |
| `products.csv` | 22 | Trade name, strength, MA procedure and numbers, legal status per country (`DE:Rx; IT:OTC`) |
| `pack_sizes.csv` | 231 | Pack size and unit per product and country |
| `sites.csv` | 32 | Own plants, CMOs, API and key-input suppliers, lab, 3PL, with GMP status |
| `site_aliases.csv` | 6 | Other names the same sites carry in QMS, ERP and procurement |
| `supply_links.csv` | 130 | Product group × step × material × site, volume share, approved/submitted, active, activation days |
| `key_inputs.csv` | 15 | Excipients and primary packaging, supplier, single-source flag |
| `vulnerabilities.csv` | 11 | Typed vulnerabilities, open or mitigated |
| `shortage_events.csv` | 19 | Start, end, status, ESMP root-cause and supply-chain-point codes, mitigation codes |
| `shortage_notifications.csv` | 45 | One row per authority notified |
| `market_volumes.csv` | 4,074 | Monthly own units and total market units per country, Sep 2025 – Oct 2026, restricted flag |
| `national_critical_lists.csv` | 2 | Fictional test entries on national lists |
| `crisis_list_info.csv` | 1 | Capacity and alternative sites for the crisis-list product |
| `procedures.csv` | 3 | Company-wide SOPs for M-02 to M-04 |
| `management_measures.csv` | 76 | M-01 to M-04 per product group |
| `data_gaps.csv` | 2 | Missing data with justification and qualitative risk |
| `signoffs.csv` | 6 | Which teams have certified which sections (most have not) |
| `customers.csv` | 50 | Wholesalers, hospital tender bodies, pharmacy chains, stockpile agencies |
| `sales_channels.csv` | 317 | Product × country × customer, share of volume, contract type, penalty clause, stock obligation |
| `stock_positions.csv` | 19 | Stock on hand, demand, months of cover and safety-stock target |
| `erp_material_map.csv` | 9 | ERP material codes to RIM product codes, with planted errors |
| `expected_results.csv` | 21 | The answer key |

`alpenrose_dataset.xlsx` holds the same tables, one sheet each, for browsing. `generate_dataset.py` rebuilds everything:

```
python data/alpenrose/generate_dataset.py --union-list docs/sources/union-list-critical-medicines-en.xlsx   # run from the project root
```

The script recalculates the answer key from the data and stops if any product misses its intended class.

---

## Planted traps

The tool should handle each of these correctly. They are the mistakes a real company's data would contain.

1. **Site aliases.** `vulnerabilities.csv` refers to some sites by the name another system uses ("LSB Bergamo", "ASO Cork", "Huaxin Zibo API"). Resolve them through `site_aliases.csv`.
2. **Non-EU notifications.** Shortage SH02 was also notified to Swissmedic. That notification does not count.
3. **Short and old shortages.** SH03 lasted 18 days and SH04 started in 2022. Neither counts.
4. **Potential shortage.** SH19 (G06) was notified to EMA but has not started and has no end date. It does not count.
5. **One event, several authorities.** SH01 was notified to 4 NCAs, so it counts as 4.
6. **Extra months.** Market data starts in September 2025. Only November 2025 to October 2026 is in the window.
7. **Restricted months.** G09's March and April 2026 rows are flagged `restricted_supply = Y` and must be excluded.
8. **The denominator.** `market_volumes.csv` includes countries where Alpenrose sells nothing (own units 0, total market above 0). The EU share must include them. G11 sells only in DE and AT, so its EU share is 4.8%, not about 20%.
9. **Non-EU markets.** Swiss and Norwegian volumes are present but excluded from the EU share (see Q11).
10. **Combination products.** G02 has two APIs. Each needs three sites for the chain to count as diversified.
11. **Submitted and inactive sites.** G13's third site is submitted for approval and counts. G14's backup site is approved but inactive, with 0% volume.
12. **Mixed legal status.** G11 is prescription-only in DE and AT but OTC in IT and ES. It is in scope.
13. **Incomplete plans.** G04's M-02 has neither a description nor a procedure. G15's crisis block lacks the minimum stock level. Export must be blocked for both.
14. **Broken identifiers.** In `erp_material_map.csv`, one ERP code points to a retired RIM code (`RIM-P21-OLD`) and one has no RIM code at all.
15. **Seasonality.** Winter months are about 15% higher for the antibiotics, salbutamol and paracetamol. This is useful for demand-forecast features later.

---

## Settings the answer key assumes

These match the defaults in `SPP_REQUIREMENTS.md` v2:

- Market window: 12 calendar months before the as-of month. EU share uses EU-27 countries only.
- Notification count: rolling 36 months before 19 Nov 2026, duration over 30 days, EU/EEA authorities and EMA only.
- SC-C1: fewer than 3 approved or submitted sites for any API or the finished product.
- SC-C2: all sites of an API, or of the finished product, in one country.
- SC-C3: any site with 80% or more of a step's volume.
- SC-C4: an open vulnerability without mitigation.

If you change a setting in the tool, regenerate the answer key with the same setting before comparing.
