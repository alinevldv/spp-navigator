"""Plain-language explanations for every flag, class and term the interfaces show (the "i" icons).

One source for both interfaces: Streamlit reads this module directly, the web front end gets the
same texts from the API (/explanations). The texts paraphrase docs/SPP_REQUIREMENTS.md and cite the
rule ID and EMA reference. Numbers come from config/rules.yaml, so the explanation always matches
the rule that was applied.
"""

from dataclasses import dataclass, replace

from .rule_names import readable_source

S1 = "EMA/160238/2026"  # SPP guidance
S2 = "EMA/122659/2026"  # SPP template


@dataclass(frozen=True)
class Explanation:
    title: str
    text: str  # the full explanation, shown on the compendium page ("Learn more")
    source: str  # rule ID and EMA reference, or "Company policy" / "SPP Navigator"
    short: str = ""  # one or two sentences for the "i" hover: what someone needs while working
    based_on: str = ""  # the source in words, for the compendium page


def explanations(cfg: dict) -> dict[str, Explanation]:
    """Every explanation, keyed by a short name the interfaces use (for example 'final_class').

    Each has a short text for the "i" hover and the full text for the compendium page.
    """
    shorts = _shorts(cfg)
    return {k: replace(e, short=shorts[k], based_on=readable_source(e.source)) for k, e in _full(cfg).items()}


def _full(cfg: dict) -> dict[str, Explanation]:
    """The full texts and their sources."""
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
            "shown but not counted (our reading of a point EMA's text leaves open).",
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
            "At least one of the four structural weaknesses is met: few sites, all sites in one country, one site with most of the volume, or an open vulnerability. EMA does not give numbers "
            "for them; the thresholds used are company policy in the settings file.",
            f"R-SC-1, {S1} §2.2.2; open question Q1",
        ),
        "sc_c1": e(
            "Few manufacturing sites",
            f"Fewer than {min_sites} sites for any active substance, or for the finished product. Sites count if "
            "they are approved or submitted for approval, even when not active. A combination product is "
            "checked per active substance.",
            f"R-SC-1, {S1} §2.2.2 ('more than 2 sites' = diversified)",
        ),
        "sc_c2": e(
            "All sites in one country",
            "All sites of an active substance, or all finished-product sites, are in the same country.",
            f"R-SC-1, {S1} §2.2.2",
        ),
        "sc_c3": e(
            "High volume at one site",
            f"One site makes {sc['high_share_pct']}% or more of a step's production volume.",
            f"R-SC-1, {S1} §2.2.2",
        ),
        "sc_c4": e(
            "Open vulnerability",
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
            "site for the same step and material (an inactive backup counts as an alternative, as in the site count), or "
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
            "The site has an open vulnerability without mitigation.",
            "R-SC-1",
        ),
        "map_inactive": e(
            "Dashed border",
            "The site is not active or only submitted for approval. It still counts in the number of sites.",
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
            "regional disaster. This tests the 'all sites in one country' weakness across the portfolio.",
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
            f"The company's share of this country's market over the market share window. Above "
            f"{cfg['market_share']['single_country_above_pct']}% in any EU country, the market share score is at "
            "least MEDIUM. Not computed outside the EU-27 (our reading of a point EMA's text leaves open).",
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
        "trends": e(
            "Trends",
            "Delivery performance from your deliveries data: fill rate (units delivered divided by units ordered), on "
            "time in full (units delivered on time and complete divided by units ordered) and backorders (units "
            "ordered but not delivered), per month and per product, the last 3 months against the 3 before. The class "
            "history reruns EMA's rules with each past month-end as the assessment date, so a class moves when the "
            "data's windows move (notifications, market share); reviewer decisions are not applied to past months.",
            "A company tool in SPP Navigator, not an EMA rule; the class history reruns EMA's rules",
        ),
        "alerts": e(
            "Alerts",
            "A watchlist per person: a role (their sign-offs plus the tasks for anyone, as in My tasks), optionally "
            "certain products and kinds of task, the lowest priority to hear about, and daily or weekly. The server "
            "sends a digest with only what is new since the last one, each item with a link to where it is done. "
            "Digests go to the outbox (Supply chain → Suppliers → Outbox); a company mail server, if set up, also "
            "sends them. Nothing is sent when nothing is new.",
            "A company tool in SPP Navigator, not an EMA rule",
        ),
        "crisis_board": e(
            "Crisis board",
            "Crisis and preparedness actions of EMA or the MSSG under the crisis-preparedness Regulation, with a "
            "countdown for every deadline. PMS master data must be correct within 2 weeks of launch and forecasts "
            "cover 6 months from the announced start month; every other deadline and update interval comes only "
            "from the request, so an action without one is flagged instead of given a default. Products in scope "
            "need the crisis-list information (capacities, alternative sites, minimum stock) before a plan can be "
            "exported, and a stock warning or ongoing shortage of one must be reported to EMA immediately. Each "
            "submission is kept with who sent what and when. Times are stored in UTC and shown in Brussels time. "
            "A rehearsal practises all this on a copy of the data with a fictional action.",
            "Regulation (EU) 2022/123, Articles 9 and 10; ESMP implementation guide for marketing authorisation "
            "holders, sections 3.1 and 3.4.5; approved company policy for what the guidance leaves open",
        ),
        "notification_assistant": e(
            "Notification assistant",
            "It prepares shortage and market notifications; a person sends them through the authority's channel and "
            "records the date and reference. A planned cessation, suspension or withdrawal must be notified at least "
            "2 months ahead today; under the new Regulation, once its date is set, 12 months for a cessation or "
            "withdrawal and 6 for a suspension. A national period counts only when its source and who verified it are "
            "recorded; otherwise the EU rule applies. Every impacted country's authority is notified, and EMA too for "
            "centrally authorised products, whatever alternatives exist. A draft is ready when its minimum fields are "
            "filled or marked 'not yet known'. Open shortages need updates, and a resumption notice once supply is back.",
            "Directive 2001/83/EC, Article 23a; Regulation (EC) No 726/2004, Article 13(4); EMA/HMA guidance on "
            "detection and notification of shortages (EMA/674304/2018); approved company policy",
        ),
        "people_roles": e(
            "People and roles",
            "Each person holds one or more roles, and the roles decide what they may change: an area role "
            "(Regulatory Affairs, Commercial Excellence, Supply Chain, Quality Assurance) changes its own data and "
            "signs off its own section; the Reviewer decides the cases EMA's rules leave open; the SPP coordinator "
            "logs authority requests and records plans as sent; Senior management acknowledges the yearly oversight "
            "summary; the Administrator manages people and datasets but changes no company data; a Viewer only looks. "
            "Four eyes: nobody signs off a section when they alone changed its data since the last sign-off. Every "
            "change of roles is logged. In this demo the people are fictional and signing in needs no password; real "
            "use would take people and roles from company sign-in.",
            "Company policy in SPP Navigator, not an EMA rule",
        ),
        "oversight": e(
            "Oversight summary",
            "Once a year senior management looks at where the plans stand: products in scope by class, cases waiting "
            "for a decision, plans due for review, exports still blocked, urgent tasks and shortages in the last 12 "
            "months. They confirm they have reviewed it; the confirmation is logged, and a task appears when the last "
            "one is more than 12 months old.",
            "Company policy in SPP Navigator, not an EMA rule",
        ),
        "supplier_documents": e(
            "Supplier documents",
            "The certificates and agreements each external site must hold, by its relationship: GMP certificate and "
            "quality agreement for contract manufacturers and suppliers, GDP certificate and quality agreement for "
            "logistics partners (company policy in the settings). Each is valid, expiring (within 60 days), expired or "
            "missing; a renewal replaces the old one. Suppliers can send new documents through their confirmation link "
            "and you accept them like any other change; you can also add them here. Problems become tasks for Quality "
            "Assurance.",
            "A company tool in SPP Navigator, not an EMA rule; company policy in the settings",
        ),
        "risk_events": e(
            "Risk events",
            "Events that may disrupt supply, such as a natural disaster, an authority's action against a site, a "
            "quality problem or port congestion, recorded or imported by you (Company data → Risk events). An event "
            "hits the sites it names; if it names none, the sites in its city; if it gives no city, every site in "
            "its country. For each product a hit site supplies, the stress test gives the share lost, how long stock "
            "lasts and how long a backup takes. Supply is back when the event ends or the backup is ready, whichever "
            "comes first; a shortage is expected if stock runs out before that or the stock outlook cannot meet "
            "demand meanwhile. Such events become tasks: urgent when active, soon when watched.",
            "A company tool in SPP Navigator, not an EMA rule; a local stand-in for live risk feeds",
        ),
        "import_inbox": e(
            "Import inbox",
            "Regular exports from other systems, such as the ERP stock report or the regulatory system's product list, "
            "brought in without retyping. A profile says which table a file fills and where each column comes from, "
            "with lookups for ERP material codes and the other names of sites. Files are uploaded here or, if the "
            "server has a watched folder, dropped into it. Each file waits with a preview: rows to add, values that "
            "change, rows that are the same and rows with a problem (for example an ERP code with no product). Nothing "
            "changes until someone applies it; then every change is logged under their name and can be undone. Rows "
            "with problems are left out. Two ERP materials of one product are added up; targets are not.",
            "A company tool in SPP Navigator, not an EMA rule; a local stand-in for live system connections",
        ),
        "projection": e(
            "Stock outlook",
            "Stock month by month: stock at the start, planned receipts from the supply plan, demand (the average "
            "monthly demand shaped by the product's usual seasonal pattern), stock at the end and months of cover. "
            "Demand that cannot be met is shown as units short and is not carried forward. A month below the "
            "safety-stock target is flagged; a projected stock-out becomes a task, urgent when it is within 3 months. "
            "This is company planning on your own data, not an EMA rule.",
            "A company tool in SPP Navigator, not an EMA rule; supports measure M-02 (detecting supply disruptions)",
        ),
        "stress_test": e(
            "Stress test",
            "Every site that supplies a product now is stopped in turn. Time to survive: how many months the "
            "product's stock lasts with the planned receipts cut by that site's share. Time to recover: how long "
            "until the lost volume can come from elsewhere: the fastest registered site that is switched off or "
            "submitted for approval, else a new site (company estimates for lead times). Other active sites are "
            "assumed to keep their current volume. When recovery takes longer than survival, a shortage is expected "
            "for the difference; units short is what the projection cannot supply in the next 12 months. Sites are "
            "ranked by the HIGH products, then all products, they would leave short. No prices are used, so the "
            "result is in units, not revenue.",
            "A company tool in SPP Navigator, not an EMA rule; uses the what-if model and the regulatory lead times",
        ),
        "lead_times": e(
            "Time until a site can supply",
            "A site helps only once it may supply. A registered site that is switched off needs its activation time. "
            "A site submitted for approval needs the rest of the assessment. A site not yet in the marketing "
            "authorisation needs qualification, stability data and a variation first. EMA's site count includes "
            "submitted sites straight away, so a change can improve a score long before the new site delivers. The "
            "times for new and submitted sites are company estimates in the settings; adjust them to your own "
            "experience.",
            "A company tool in SPP Navigator, not an EMA rule; company estimates in the settings",
        ),
        "sub_tier": e(
            "Suppliers' sources (sub-tier)",
            "Where your suppliers get the intermediates and starting materials for what they supply you. Suppliers "
            "enter them through their confirmation link, and you review each change. A hidden single source means "
            "every site of a material depends on the same company for an input, so a first tier that looks "
            "diversified still has one point of failure. A shared source means two or more sites, but not all, "
            "depend on it. Mapped shows for how many of your active substance supplies you know the sources. EMA's "
            "risk scores count your direct sites only, so this analysis never changes a score; use it to decide "
            "where a second source or a data gap justification is needed.",
            "A company tool in SPP Navigator, not an EMA rule; supports EMA/160238/2026 §2.2.2 (supply chain map, intermediate step)",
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
            "them: products and scope, the MAH, finished-product and active substance sites, market volumes "
            "(for the EU share), the plan's sections (the same check as the completeness meter), an open "
            "review case if the rules leave one, sign-offs, and whatever still blocks the export. The "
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
            "answered (two days) and stock below one month. Soon: stock below its target, an open review "
            "decision, and plans to review because they are overdue or the data changed. To do: plans "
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
            "A registered site that is switched off still counts in the number of sites (EMA counts sites approved or "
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


def _shorts(cfg: dict) -> dict[str, str]:
    """The "i" hover texts: one or two sentences with everything needed while working.

    Same numbers as the full texts (from config), so both always agree.
    """
    ms, sc, nt = cfg["market_share"], cfg["supply_chain"], cfg["notifications"]
    high_n, single = nt["high_above"], ms["single_country_above_pct"]
    shift = cfg.get("review_triggers", {}).get("volume_shift_pct", 10)
    red = cfg.get("early_warning", {}).get("red_below_months", 1)
    review_months = cfg.get("review_calendar", {}).get("interval_months", 12)
    supplier_days = cfg.get("supplier_confirmations", {}).get("interval_days", 90)
    days = cfg.get("requests", {}).get("deadline_days", 2)
    return {
        "levels": "Three levels. LOW plans need a yes/no per measure; MEDIUM and HIGH plans need a description of each.",
        "patient_impact": "How much patients would suffer if supply stopped: the critical-list score and the market share score, combined.",
        "pi1": "HIGH if on the EU Union list of critical medicines (same ATC code and route); MEDIUM if on a national critical list; otherwise LOW.",
        "pi2": f"Your share of this medicine's market over {ms['window_months']} months. HIGH above {ms['high_above_pct']}% EU-wide; "
        f"MEDIUM from {ms['medium_from_pct']}%, or above {single}% in any one EU country; otherwise LOW.",
        "eu_share": f"Your units divided by all units sold in the 27 EU countries over {ms['window_months']} months.",
        "max_country_share": f"Your share in the EU country where it is highest. Above {single}% it makes the market share at least MEDIUM.",
        "supply_risk": f"How likely supply breaks. HIGH: a structural weakness and over {high_n} shortage notifications. LOW: neither. Anything else: MEDIUM.",
        "final_class": "Patient impact combined with supply chain risk. It decides how detailed the plan must be.",
        "matrix": "HIGH with HIGH or MEDIUM gives HIGH; LOW with LOW gives LOW; any other pair gives MEDIUM.",
        "risk_matrix": "Products by patient impact (rows) and supply risk (columns): the number is how many, the colour the final class. Click to filter.",
        "near_threshold": f"A small change (share ±{cfg.get('sensitivity', {}).get('market_share_points', 3)} points, one notification more or less) would move a score.",
        "out_of_scope": "Not prescription-only in any EU/EEA country, so no Shortage Prevention Plan is needed.",
        "in_scope": f"Prescription-only in at least one EU/EEA country: a plan must be ready within {days} days of a request.",
        "needs_review": "EMA's rules don't cover this case. The tool used the documented default; a reviewer must confirm or change it.",
        "review_decision": "A named reviewer sets the supply risk for a case the rules leave open, with a reason. It reopens if the data changes.",
        "export_blocked": "The plan can't be exported while a required field is empty and not justified. The list says what is missing.",
        "completeness_issues": "Required plan content that is missing, such as a management measure without its description or procedure.",
        "completeness_meter": "Share of required fields filled in or justified. What is required depends on the final class.",
        "field_status": "Filled · Justified (can't be provided, with a reason) · Missing (blocks the export) · Not required.",
        "data_gaps": "Information you can't get, with a reason and a risk estimate. A justified gap doesn't block the export.",
        "structural": "Any of four weaknesses: few sites, all sites in one country, one site with most of the volume, or an open vulnerability.",
        "sc_c1": f"Fewer than {sc['min_sites']} approved or submitted sites for an active substance or the finished product. Inactive sites count.",
        "sc_c2": "All sites of an active substance, or of the finished product, are in one country.",
        "sc_c3": f"One site makes {sc['high_share_pct']}% or more of a step's volume.",
        "sc_c4": "A recorded vulnerability is open and has no mitigation, for example a single supplier with no backup.",
        "limited": "Vulnerabilities exist but all are mitigated, and there is no structural weakness: supply risk is MEDIUM.",
        "notifications": f"Shortages over {nt['min_duration_days']} days in the last {nt['lookback_months']} months, notified in the EU/EEA. "
        "Each authority notified counts once.",
        "shortage_history": f"Shortages over {nt['min_duration_days']} days in the last {nt['history_calendar_years']} calendar years, with causes and fixes.",
        "in_history_window": "Whether this shortage appears in the plan's shortage history.",
        "union_list": "EMA's list of medicines whose shortage would hurt most in the EU. A match needs the same ATC code and route.",
        "national_list": "A critical medicines list of one EU/EEA country. Being on one gives a MEDIUM indication score.",
        "crisis_list": "Only for medicines on an emergency critical list: capacities, alternative sites and minimum stock.",
        "supply_map": "Every site per manufacturing step, its country, its share of the volume and its weak points. Required in every plan.",
        "single_point": "If this site stops, a step or a key input has no other approved or submitted source.",
        "dependency_rank": "Sites ranked by how many HIGH products, then all products, would lose a step if they stopped.",
        "map_vulnerable": "Red border: the site has an open vulnerability with no mitigation.",
        "map_inactive": "Dashed border: inactive or only submitted for approval. It still counts as a site.",
        "volume_share": "The share of this step's production made at this site.",
        "single_source": "Only one qualified supplier for this excipient or packaging component.",
        "measures": "M-01 risk strategy, M-02 detecting and notifying disruptions, M-03 reviewing the plan, M-04 demand forecast. "
        "MEDIUM and HIGH need a description of each.",
        "signoff": "A named owner certifies a section. Changing its data clears the sign-off.",
        "export": f"Builds the plan in EMA's template, as Word or PDF. After a request you have {days} days to send it.",
        "grouping": "Medicines made at the same finished-product sites can share one plan; each keeps its own class.",
        "review_triggers": f"Changes that mean the plan needs updating: a site added or removed, a volume shift of {shift} points or more, "
        "a new shortage, a list change.",
        "what_if": "What happens if one site makes nothing for a while: which products lose supply and how long stock lasts.",
        "scenario_country": "Every site in one country stops (an export ban, a disaster): which products are hit.",
        "scenario_demand": "Demand rises by the chosen percentage: how much sooner stock runs out.",
        "gap_months": "Months of the stop that stock can't cover. Above 0, a shortage is expected.",
        "tenders_at_risk": "Hospital tenders for products expected to run short; those with penalty clauses first.",
        "stock_warning": f"Red: under {red} month of stock. Amber: below the product's safety-stock target.",
        "seasonal_outlook": "How long stock lasts if demand follows the usual pattern of the coming months.",
        "stock_obligation": "Months of stock a tender contract requires; 'short' means you hold less.",
        "recovery_options": "Ways to restore supply, fastest first: backup sites and their start-up time, named alternatives, what ended past shortages.",
        "country_view": "One country at a glance: products and classes, local share, national lists, tenders, shortages and stock.",
        "local_share": f"Your share of this country's market. Above {single}% the market share is at least MEDIUM. EU countries only.",
        "procedure_library": "Company procedures that measures M-02 to M-04 can cite. A new version flags every plan that cites it.",
        "plan_versions": "Every saved plan with its files and the data behind it, so you can see what changed.",
        "review_calendar": f"Each plan is reviewed at least every {review_months} months, or at once when its data changes.",
        "requests": f"An authority asks for a plan; you have {days} days. The checklist shows what blocks it and who must act.",
        "checklist": "Red blockers stop the export. Amber to-dos (reviews, sign-offs) don't, but are recorded with the plan.",
        "union_list_update": "Upload a new Union list version and see which products would change class before using it.",
        "batch_export": "One zip with a plan for each selected product. Blocked ones are listed with what is missing.",
        "trends": "Fill rate, on time in full and backorders by month, and how risk classes moved over 12 months.",
        "alerts": "Each person chooses what to hear about and how often; a digest lists only what is new.",
        "crisis_board": "Countdowns for each crisis action. Deadlines come from the request; PMS data within 2 weeks, forecasts for 6 months.",
        "notification_assistant": "Works out when each authority must be told and drafts the notification. A person sends it and records the reference.",
        "people_roles": "Roles decide what each person may change. Nobody signs off a section only they changed (four eyes).",
        "oversight": "A yearly summary for senior management: where the plans stand. Their review is logged.",
        "supplier_documents": "Certificates and agreements each supplier must hold: valid, expiring within 60 days, expired or missing.",
        "risk_events": "Events you record that may disrupt supply, matched to your sites, with the products that would run short.",
        "import_inbox": "Exports from ERP or the regulatory system, mapped to tables and previewed. Nothing changes until you apply.",
        "projection": "Stock month by month from planned receipts and seasonal demand. Red: stock runs out; amber: below target.",
        "stress_test": "Each site stopped in turn: how long stock lasts (survive) against how long until supply is back (recover).",
        "lead_times": "When a site could really supply: activation time, the rest of an approval, or about a year for a new site (company estimates).",
        "sub_tier": "Where your suppliers get their inputs. A hidden single source: all sites of a material rely on one company. Scores are unchanged.",
        "suppliers": f"Suppliers confirm their data through a personal e-mail link, about every {supplier_days} days. Their changes wait for your review.",
        "compare": "Two datasets side by side: classes per product and every difference in what the plans rest on.",
        "evidence_pack": "One zip for an audit: the plan, the reasons for each score, sign-offs, decisions and related changes.",
        "plan_checklist": "The steps from a new product to a plan you can export, in order. The first open one is marked 'next'.",
        "undo": "Reverses one change with an opposite change, also logged. Refused if the value has changed again since.",
        "datasets": "Each company's data. Create, import, copy, rename, download or delete one here.",
        "tasks": "Everything that needs action, most urgent first. Choose your role to see your sign-offs.",
        "company_data": "Enter a company's data table by table, one row or many at once. Every change is checked and logged.",
        "constructor": "Model a supply chain in a draft and see the new scores at once. Nothing changes until you click Apply.",
        "chain_warnings": "Errors (for example no finished-product site) stop Apply; warnings (shares not adding up to 100%) don't.",
        "active_vs_registered": "A switched-off site still counts as a site; only removing it lowers the count.",
        "load_issues": "Data that couldn't be read or doesn't link up. Loading continues; fix it at the source.",
    }
