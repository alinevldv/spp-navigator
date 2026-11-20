"""Plain-language explanations for every flag, class and term the interfaces show (the "i" icons).

One source for both interfaces: Streamlit reads this module directly, the web front end gets the
same texts from the API (/explanations). The texts paraphrase docs/SPP_REQUIREMENTS.md and cite the
rule ID and EMA reference. Numbers come from config/rules.yaml, so the explanation always matches
the rule that was applied.
"""

from dataclasses import dataclass

S1 = "EMA/160238/2026"  # SPP guidance
S2 = "EMA/122659/2026"  # SPP template


@dataclass(frozen=True)
class Explanation:
    title: str
    text: str
    source: str  # rule ID and EMA reference, or "Company policy" / "SPP Navigator"


def explanations(cfg: dict) -> dict[str, Explanation]:
    """Every explanation, keyed by a short name the interfaces use (for example 'final_class')."""
    ms, sc, nt = cfg["market_share"], cfg["supply_chain"], cfg["notifications"]
    high_n = nt["high_above"]
    min_sites = sc["min_sites"]
    shift = cfg.get("review_triggers", {}).get("volume_shift_pct", 10)
    e = Explanation
    return {
        # ---- the levels and the overall classes
        "levels": e(
            "HIGH, MEDIUM, LOW",
            "Every score uses three levels. The higher the level, the more detail EMA expects in the plan: "
            "for a LOW final class a yes/no per management measure is enough, for MEDIUM and HIGH each "
            "measure also needs a description.",
            f"R-MM-1, {S1} §3.1",
        ),
        "patient_impact": e(
            "Patient impact",
            "How much patients would suffer if supply stopped. Combines the therapeutic indication score "
            "(critical lists) with the market share score using EMA's combination matrix.",
            f"R-PI-3, {S1} §2.2.1",
        ),
        "pi1": e(
            "Therapeutic indication and alternatives",
            "HIGH if the product is on the Union list of critical medicines: same ATC code AND at least one "
            "of its routes listed for that code. MEDIUM if it is on a national critical medicines list of an "
            "EU/EEA country (the Union 'long list' is not adopted yet). Otherwise LOW.",
            f"R-PI-1, {S1} §2.2.1(a)",
        ),
        "pi2": e(
            "Market share",
            f"The company's share of the market for this active substance and form over the previous "
            f"{ms['window_months']} calendar months"
            + (
                ", leaving out months with restricted supply or controlled distribution"
                if ms["exclude_restricted_months"]
                else ""
            )
            + f". HIGH if the EU share is above {ms['high_above_pct']}%. MEDIUM if it is between "
            f"{ms['medium_from_pct']}% and {ms['high_above_pct']}%, or if the share in any single EU country is "
            f"above {ms['single_country_above_pct']}%. Otherwise LOW.",
            f"R-PI-2, {S1} §2.2.1(b), footnotes 5-6",
        ),
        "eu_share": e(
            "EU share",
            "Own units divided by total market units, summed over EU-27 countries in the window. Countries "
            "where the company sells nothing still count in the total. Norway, Iceland and Liechtenstein are "
            "shown but not counted (default for open question Q11).",
            f"R-PI-2, {S1} footnote 6",
        ),
        "max_country_share": e(
            "Highest single-country share",
            f"The company's share in the EU country where it is highest. Above {ms['single_country_above_pct']}% "
            "this alone makes the market share score at least MEDIUM, even with a small EU share.",
            f"R-PI-2, {S1} §2.2.1(b)",
        ),
        "supply_risk": e(
            "Supply chain risk",
            f"How likely a supply disruption is. HIGH: a structural weakness AND more than {high_n} counted "
            "shortage notifications. MEDIUM: (a) a diversified chain with fewer than "
            f"{high_n} notifications, (b) only limited, mitigated vulnerabilities, or (c) a structural weakness "
            f"with 0 to {high_n} notifications. LOW: no supply chain risk and no notified shortage.",
            f"R-SC-3, {S1} §2.2.2",
        ),
        "final_class": e(
            "Final risk classification",
            "Patient impact combined with supply chain risk in EMA's combination matrix. It sets how detailed "
            "the plan must be and is printed in section 3 of the SPP.",
            f"R-FC-1, {S1} §3",
        ),
        "matrix": e(
            "Combination matrix",
            "HIGH with HIGH or MEDIUM gives HIGH; MEDIUM with MEDIUM gives MEDIUM; LOW with LOW gives LOW; "
            "every other mix gives MEDIUM. The same matrix combines the two patient impact scores and then "
            "patient impact with supply chain risk.",
            f"Matrix M, {S1} §2.2.1 and §3",
        ),
        "risk_matrix": e(
            "Risk matrix",
            "Every in-scope product placed by patient impact (rows) and supply chain risk (columns). The colour "
            "of a cell is the final class EMA's combination matrix gives for that pair.",
            f"Matrix M, {S1} §3",
        ),
        "near_threshold": e(
            "Near the threshold",
            f"A small change would move one of this product's scores: a market share within "
            f"{cfg.get('sensitivity', {}).get('market_share_points', 3)} points of a boundary, one notification "
            "more or fewer, or its only structural criterion being resolved. The tool reruns EMA's rules on the "
            "changed numbers; it adds no rule of its own.",
            "R-PI-2, R-SC-3 rerun on changed inputs; company policy",
        ),
        "out_of_scope": e(
            "Out of scope",
            "An SPP is needed only for medicines that are prescription-only in at least one EU/EEA country. "
            "Medicines sold only without prescription, or only outside the EU/EEA, need no plan.",
            f"R-G-1, {S1} §1.2-1.3",
        ),
        "in_scope": e(
            "In scope",
            "Prescription-only in at least one EU/EEA country, so an SPP must be ready to send within two days "
            "of a request.",
            f"R-G-1, R-G-3, {S1} §1.2",
        ),
        "needs_review": e(
            "Needs review",
            f"EMA's text does not cover this case: a diversified supply chain with no open vulnerabilities but "
            f"{high_n} or more counted notifications. The tool applied the documented default (MEDIUM); a person "
            "should confirm it.",
            "Open question Q2, SPP_REQUIREMENTS.md §11",
        ),
        "review_decision": e(
            "Reviewer decision",
            "For a case EMA's text does not define, a named reviewer records the supply chain risk level and why. "
            "The final class is then recomputed with EMA's matrix. The level the rules gave stays visible, and the "
            "decision reopens automatically if the data behind it changes.",
            "Open question Q2, SPP_REQUIREMENTS.md §11; company policy",
        ),
        "export_blocked": e(
            "Export blocked",
            "The plan cannot be exported while a required field is empty and not justified. EMA's pilot found "
            "many plans with blank fields, so the tool lists exactly what is missing.",
            f"R-G-8, R-MM-1, {S1} §1.3",
        ),
        "completeness_issues": e(
            "Completeness issues",
            "Required information that is missing: a management measure without the needed description or "
            "procedure, or a crisis-list field left empty.",
            f"R-MM-1, R-G-8, {S1} §1.3, §3.1",
        ),
        "completeness_meter": e(
            "Plan completeness",
            "The share of the plan's required fields that are filled in or justified, section by section. A "
            "required field that is empty and not justified blocks the export. What counts as required depends "
            "on the final class: for LOW, a yes/no per management measure is enough.",
            f"R-G-8, R-MM-1, {S1} §1.3, §3.1",
        ),
        "field_status": e(
            "Field status",
            "Filled: the information is there. Justified: the company cannot provide it and says why, with a "
            "qualitative risk assessment. Missing: empty and not justified, so it blocks the export. Not "
            "required: optional for this plan (for example key inputs).",
            f"R-G-8, {S1} §1.3",
        ),
        "data_gaps": e(
            "Data gaps",
            "Information the company cannot provide (for example a supplier that will not disclose its "
            "source). Allowed if the plan says why and gives a qualitative assessment of the risk; a justified "
            "gap does not block export.",
            f"R-G-8, {S1} §1.3",
        ),
        # ---- structural criteria
        "structural": e(
            "Structural supply chain risk",
            "At least one of the four structural criteria (SC-C1 to SC-C4) is met. EMA does not give numbers "
            "for them; the thresholds used are company policy in the settings file.",
            f"R-SC-1, {S1} §2.2.2; open question Q1",
        ),
        "sc_c1": e(
            "SC-C1 Few manufacturing sites",
            f"Fewer than {min_sites} sites for any active substance, or for the finished product. Sites count if "
            "they are approved or submitted for approval, even when not active. A combination product is "
            "checked per active substance.",
            f"R-SC-1, {S1} §2.2.2 ('more than 2 sites' = diversified)",
        ),
        "sc_c2": e(
            "SC-C2 One location",
            "All sites of an active substance, or all finished-product sites, are in the same country.",
            f"R-SC-1, {S1} §2.2.2",
        ),
        "sc_c3": e(
            "SC-C3 High volume at one site",
            f"One site makes {sc['high_share_pct']}% or more of a step's production volume.",
            f"R-SC-1, {S1} §2.2.2",
        ),
        "sc_c4": e(
            "SC-C4 Open vulnerability",
            "A vulnerability or dependency is recorded as open and has no mitigation (for example a "
            "single-source supplier with no second source).",
            f"R-SC-1, {S1} §2.2.2, footnote 8",
        ),
        "limited": e(
            "Limited vulnerabilities",
            "Vulnerabilities exist but all have a mitigation, and no structural criterion is met. This is "
            "alternative (b) for a MEDIUM supply chain risk.",
            f"R-SC-3, {S1} §2.2.2; open question Q9",
        ),
        "notifications": e(
            "Counted shortage notifications",
            f"Shortages that lasted more than {nt['min_duration_days']} days and started in the last "
            f"{nt['lookback_months']} months, notified to an EU/EEA authority or to EMA. Each authority counts "
            "separately: one shortage notified to 4 authorities counts 4 times. Potential shortages without an "
            "end date, and notifications to authorities outside the EU/EEA, do not count.",
            f"R-SC-2, {S1} §2.2.2, footnote 10",
        ),
        "shortage_history": e(
            "Shortage history",
            f"Shortages over {nt['min_duration_days']} days in the past {nt['history_calendar_years']} calendar "
            "years, with root causes and mitigation, as the SPP must list them. Scoring uses a rolling "
            f"{nt['lookback_months']}-month window instead, so the two lists can differ.",
            f"{S1} §2.2.2; open question Q3",
        ),
        "in_history_window": e(
            "In SPP history",
            "Whether this shortage goes into the shortage history section of the exported plan.",
            f"{S1} §2.2.2",
        ),
        # ---- lists
        "union_list": e(
            "Union list of critical medicines",
            "EMA's list of medicines whose shortage would be most serious in the EU. A product matches when its "
            "ATC code is listed AND at least one of its routes is listed for that code: oral esomeprazole does "
            "not match an entry for intravenous use.",
            "R-REF-1, EMA/229885/2026",
        ),
        "national_list": e(
            "National critical medicines list",
            "A list kept by one EU/EEA country. Being on one gives a MEDIUM therapeutic indication score.",
            f"R-PI-1, {S1} §2.2.1(a)",
        ),
        "crisis_list": e(
            "Crisis-list block",
            "Only for medicines on a public health emergency or major event critical medicines list: production "
            "and supply capacity, alternative sites and minimum stock levels. Left blank otherwise.",
            f"{S1} §2.2.2; Regulation (EU) 2022/123",
        ),
        # ---- supply chain map
        "supply_map": e(
            "Supply chain map",
            "Required for every product: the sites at each manufacturing step, where they are, their share of "
            "production volume, and the vulnerabilities and dependencies of each site.",
            f"SC-MAP, {S2} 2(b)(i)",
        ),
        "single_point": e(
            "Single point of failure",
            "If this site stops, the product loses that step completely: there is no other approved or submitted "
            "site for the same step and material (an inactive backup counts as an alternative, as in SC-C1), or "
            "the site is the only qualified supplier of a key input.",
            "R-SC-1 site counting; company analysis",
        ),
        "dependency_rank": e(
            "Dependency ranking",
            "Sites ordered by the number of HIGH products for which they are a single point of failure, then by "
            "all products for which they are one, then by how many products they serve. The top sites are where "
            "a disruption would hurt most.",
            "Company analysis (no EMA rule)",
        ),
        "map_vulnerable": e(
            "Red border",
            "The site has an open vulnerability without mitigation (SC-C4).",
            "R-SC-1",
        ),
        "map_inactive": e(
            "Dashed border",
            "The site is not active or only submitted for approval. It still counts as a site for SC-C1.",
            "R-SC-1",
        ),
        "volume_share": e(
            "Volume share",
            "The share of this step's production volume made at this site.",
            f"SC-03, {S2} 2(b)(i)",
        ),
        "single_source": e(
            "Single source",
            "Only one supplier is qualified for this key input (an excipient or packaging component).",
            f"{S1} footnotes 8-9",
        ),
        # ---- management measures and sign-off
        "measures": e(
            "Shortage management measures",
            "M-01 risk control strategy (product-specific), M-02 detecting and notifying supply disruptions, "
            "M-03 checking effectiveness and updating the plan, M-04 demand forecasting. LOW: yes/no is enough. "
            "MEDIUM and HIGH: each needs a description; M-02 to M-04 may point to a company-wide procedure.",
            f"R-MM-1, {S1} §3.1",
        ),
        "signoff": e(
            "Sign-off",
            "A named owner certifies a section of the plan. Editing data that feeds the section clears the "
            "sign-off, so it must be checked again. Which team owns which section is company policy.",
            "Company policy (config/rules.yaml 'signoffs')",
        ),
        # ---- export, review, what-if
        "export": e(
            "SPP export",
            "Builds the plan in the order of EMA's template (sections 1 to 4, legal references as printed). "
            "After a request the company has two days to send it.",
            f"R-G-3, {S2}",
        ),
        "grouping": e(
            "Sharing one plan",
            "Several medicines may share one SPP if they share a supply chain. Company rule: the same "
            "finished-product sites. Each medicine keeps its own risk classification.",
            f"R-G-4, {S1} §1.3",
        ),
        "review_triggers": e(
            "Review triggers",
            "The plan must be updated when something relevant changes. Flagged: a new or removed site, a volume "
            f"shift of {shift} percentage points or more, a new shortage, a change to a critical list, or a market "
            "share crossing a classification threshold.",
            f"R-G-7, {S1} §1.2-1.3",
        ),
        "what_if": e(
            "What-if: a site stops",
            "Assumes the site stays registered but makes nothing, and the other sites keep their current "
            "capacity. Supply lost is the site's largest share at any step. Stock lasts on-hand stock divided by "
            "(lost share x monthly demand).",
            "SPP Navigator scenario model",
        ),
        "scenario_country": e(
            "A whole country stops",
            "Every site in the chosen country supplies nothing for the period, for example an export ban or a "
            "regional disaster. This tests the 'all sites in one country' weakness (SC-C2) across the portfolio.",
            "SPP Navigator scenario model; R-SC-1 SC-C2",
        ),
        "scenario_demand": e(
            "Demand surge",
            "Demand rises by the chosen percentage for the period, for example when a competitor withdraws or "
            "in a bad winter. Classes and market shares stay as they are; stock simply runs down faster. "
            "Stock lasts on-hand stock divided by (normal demand x (lost share + increase)).",
            "SPP Navigator scenario model",
        ),
        "gap_months": e(
            "Gap (months)",
            "Months of the stop that stock cannot cover. Above 0, a shortage is expected in every country the "
            "product is sold in.",
            "SPP Navigator scenario model",
        ),
        "tenders_at_risk": e(
            "Tender contracts at risk",
            "Hospital tender contracts for products where a shortage is expected. Contracts with penalty "
            "clauses are listed first.",
            "SPP Navigator scenario model",
        ),
        "stock_warning": e(
            "Stock warning",
            f"Red: less than {cfg.get('early_warning', {}).get('red_below_months', 1)} month of stock cover. Amber: "
            "below the product's own safety-stock target. Early detection of supply problems is what measure M-02 "
            "asks for.",
            f"Company policy; supports M-02, {S1} §3.1",
        ),
        "seasonal_outlook": e(
            "Seasonal outlook",
            "How long stock lasts if demand follows the usual pattern of the coming months (for example winter "
            "peaks for antibiotics). Each month's factor is that calendar month's sales relative to the average "
            "month in the market data. It is an average, not a forecast model.",
            "Company analysis; relates to M-04 (demand forecast)",
        ),
        "stock_obligation": e(
            "Stock obligation",
            "Some tender contracts require the company to hold a minimum number of months of stock. 'Short' "
            "means current cover is below what the contract requires.",
            "Contract terms (sales_channels)",
        ),
        "recovery_options": e(
            "Recovery options",
            "Ways to restore supply after a disruption, fastest known first: registered sites that are not active "
            "yet and sites submitted for approval (with their activation time), sites the company itself names as "
            "alternatives (in its risk strategy, mitigations or crisis-list block), and the measures that ended "
            "past shortages. This is the information M-01 asks for on non-active sites and their activation time.",
            f"M-01, {S1} §3.1 (footnote 11)",
        ),
        "country_view": e(
            "Country view",
            "Everything about one country in one place, because authorities make their requests per country: "
            "products marketed there and their classes, the local market share, national critical lists, tenders, "
            "shortages notified to its authority and stock cover.",
            f"R-G-2, {S1} §1.2",
        ),
        "local_share": e(
            "Local market share",
            f"The company's share of this country's market over the R-PI-2 window. Above "
            f"{cfg['market_share']['single_country_above_pct']}% in any EU country, the market share score is at "
            "least MEDIUM. Not computed outside the EU-27 (open question Q11).",
            f"R-PI-2, {S1} §2.2.1(b)",
        ),
        "procedure_library": e(
            "Procedure library",
            "Company procedures (SOPs) that measures M-02 to M-04 may point to instead of a product-specific text. "
            "Each is stored once and linked to the plans that cite it. A new version clears the 'Management "
            "measures' sign-off of every citing plan and flags those plans for review.",
            f"R-MM-1 ('Store procedures once and link them to products'), R-G-7, {S1} §3.1",
        ),
        "plan_versions": e(
            "Plan versions",
            "Every saved plan is kept with its PDF and Word files and a snapshot of the inputs behind it (scores, "
            "sites, measures, shortages, procedures). Comparing two versions, or a version with today's data, "
            "shows exactly what changed.",
            "Company record-keeping; supports R-G-7",
        ),
        "review_calendar": e(
            "Review calendar",
            f"Each plan is reviewed at least every {cfg.get('review_calendar', {}).get('interval_months', 12)} months, "
            "in step with the annual product quality review. If anything the plan rests on changes, the review "
            "is due now.",
            f"R-G-6, R-G-7, {S1} §1.3; interval is company policy",
        ),
        "requests": e(
            "Authority requests",
            "An SPP is sent only when an authority asks (a national authority, EMA or the Commission). From the "
            f"moment a request is received the company has {cfg.get('requests', {}).get('deadline_days', 2)} days. "
            "The checklist shows what blocks the export and what each team still has to do.",
            f"R-G-2, R-G-3, {S1} §1.2",
        ),
        "checklist": e(
            "Request checklist",
            "Blockers (red) stop the plan from being exported: required information that is missing and not "
            "justified. To-dos (amber) are open reviews and missing sign-offs: the plan can still go out on time, "
            "and they are recorded with it. Each item names the team that owns it.",
            "R-G-8, R-MM-1; company policy for to-dos",
        ),
        "union_list_update": e(
            "New Union list version",
            "EMA updates the Union list from time to time. An uploaded version is kept next to the current one; "
            "before it is used, the tool shows which entries changed and which products' therapeutic indication "
            "score and final class would move, with the plans that then need review.",
            "R-REF-1, R-PI-1, R-G-7",
        ),
        "batch_export": e(
            "Batch export",
            "One zip file with a plan (PDF and Word) for each selected product. Products the completeness check "
            "blocks are not exported; the zip's index lists them with what is missing.",
            f"R-G-8; R-G-3 (two days to answer a request), {S1} §1.2-1.3",
        ),
        "suppliers": e(
            "Supplier confirmations",
            "Each contract manufacturer, supplier and logistics partner confirms the supply data that concerns it: its "
            "site details and GMP status, what it supplies and whether it supplies it now, days to restart, planned "
            "interruptions, the open issues at its site, and its contact details. It gets a personal link by e-mail, no "
            "sign-in, at least every 90 days, with reminders (company policy, in the settings). Its answers do not "
            "change your data: each difference waits here until someone accepts or rejects it. Accepted changes are "
            "logged under your name, noting the supplier, and clear the sign-offs of the sections they touch. A planned "
            "interruption becomes a 'Potential' shortage event, which can lead to a notification. In this demo the "
            "e-mails stay in the Outbox: no mail server is set up, and no data leaves the tool.",
            "Company tool (PLAN.md step 40); S1 §2.2.2, S6 recommendation 1",
        ),
        "compare": e(
            "Compare datasets",
            "Two datasets side by side, for example the company's data and a copy changed as a scenario (a site "
            "dropped, a second source added). For each product group: the final class and supply risk in A and in B, "
            "and every difference in what the plan says and rests on: scores and criteria, market share, sites, "
            "management measures, procedures and shortages. The same comparison is used for stored plan versions.",
            "Company tool (PLAN.md step 38)",
        ),
        "evidence_pack": e(
            "Evidence pack",
            "One zip file for an inspection or audit of one product group: the current plan in EMA's template (or, if "
            "it cannot be exported yet, what blocks it), every score with the rule, its source and the inputs used, "
            "who signed which section and when, reviewer decisions with their reasons, the changes to the data the plan "
            "uses (the group, its products, sites, MAH and procedures), the stored plan versions and the authority "
            "requests that included it.",
            "Company tool (PLAN.md step 37); R-G-8",
        ),
        "plan_checklist": e(
            "Checklist",
            "For one product group, the steps from a new product to a plan that can be exported, in the order to do "
            "them: products and scope (R-G-1), the MAH, finished-product and active substance sites, market volumes "
            "(for the EU share, R-PI-2), the plan's sections (the same check as the completeness meter), an open "
            "review case if the rules leave one, sign-offs, and whatever still blocks the export (R-G-8, R-MM-1). The "
            "first step still to do is marked 'next'; each step links to where it is done.",
            "Company tool (PLAN.md step 36)",
        ),
        "undo": e(
            "Undo a change",
            "Undo reverses one change by making the opposite change, which is logged with your name like any other. "
            "It works for edited values, added and deleted rows, rows added together from a paste, and renamed "
            "datasets. It is refused when the value has changed again since (undo the later change first) or when a "
            "row to remove is still used elsewhere. Imports, sign-offs, review decisions and applied supply chain "
            "drafts cannot be undone here. Sign-offs cleared by the original change stay cleared: the section must be "
            "checked and signed again.",
            "Company tool (PLAN.md step 35)",
        ),
        "datasets": e(
            "Datasets",
            "A dataset is one company's data. Create an empty one, import CSV files (one per table, as downloaded "
            "here), rename, copy or delete one, or download it as CSV files for a backup or to move it elsewhere. A "
            "copy keeps the data, sign-offs and review decisions, so it can be changed as a scenario and compared with "
            "the original; history and stored plans stay with the original. Deleting removes everything stored with "
            "the dataset and cannot be undone. The Alpenrose demo is imported again when the tool starts if no dataset "
            "has its name.",
            "Company tool (PLAN.md step 32)",
        ),
        "tasks": e(
            "My tasks",
            "Everything that needs someone's action, most urgent first. Urgent: an authority request waiting to be "
            "answered (two days, R-G-3) and stock below one month. Soon: stock below its target, an open review "
            "decision, and plans to review because they are overdue or the data changed (R-G-6, R-G-7). To do: plans "
            "whose export is blocked and missing sign-offs. Choose your role to see your sign-offs; the other tasks "
            "are for anyone. Each task links to the page where it is done.",
            "Company tool (PLAN.md step 31)",
        ),
        "company_data": e(
            "Company data",
            "Build a company's data in the app. Create an empty dataset, then fill the tables in the order shown: the "
            "company and its sites, then product groups and products, then supply chains (the constructor is easier), "
            "market data, shortage history and the plan's management measures. Each row is checked when you add it "
            "and logged in the change history; adding or deleting a row clears the sign-offs of the sections that use "
            "it. To add many rows at once, paste them from Excel or choose a CSV file under 'Add many rows': each line "
            "is checked first and only lines without problems are added. 'Edit' opens all of a row's fields; every "
            "change is checked before any is saved. A row that other rows still point to (a site "
            "used in a supply chain) cannot be deleted. Scores update "
            "as soon as a group has products with a legal status.",
            "Company tool (PLAN.md step 28)",
        ),
        "constructor": e(
            "Supply chain constructor",
            "Model a product's supply chain in a draft: add or remove sites, switch them on or off, change volume "
            "shares, key-input suppliers and vulnerabilities. Every change is scored at once with the same rules as "
            "the real data. Nothing changes until you click Apply, which is logged and clears the 'Supply chain map' "
            "sign-off.",
            f"R-SC-1, R-SC-3, R-FC-1, {S1} §2.2.2; company tool",
        ),
        "chain_warnings": e(
            "Draft checks",
            "Errors stop Apply: no finished-product site, an unknown site, a site listed twice, a share outside "
            f"0-100. Warnings do not: a step's shares not adding up to 100% (within "
            f"{cfg.get('constructor', {}).get('share_tolerance_pct', 0.5)} points), or volume on a site that is "
            "switched off or only submitted for approval.",
            "Company policy (config constructor)",
        ),
        "active_vs_registered": e(
            "Switched off is not removed",
            "A registered site that is switched off still counts for SC-C1 (EMA counts sites approved or "
            "submitted, not sites in use). Removing a site from the step is what reduces the site count.",
            f"R-SC-1, {S1} §2.2.2",
        ),
        "load_issues": e(
            "Problems found while loading",
            "Data that could not be read or does not link up, for example a site name no system recognises or "
            "an ERP code without a product code. Loading continues; these need fixing at the source.",
            "SPP Navigator data checks",
        ),
    }


def explain(cfg: dict, key: str) -> Explanation:
    """One explanation; raises KeyError for an unknown key so a typo in the interface is caught by tests."""
    return explanations(cfg)[key]
