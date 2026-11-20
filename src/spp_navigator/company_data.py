"""Guide for building a company's data in the app (PLAN.md step 28). Application layer, pure.

A new dataset starts empty. The web form for each table is drawn from table_specs(): which
columns a table has, which identify a row, what each column means, the values it accepts and,
for columns that point to another table (a product's group, a supply link's site), which table to
pick from. Nothing here reads or writes data; adding and deleting rows is database.add_row and
database.delete_row.
"""

import csv
import io

from .constructor import APPROVAL, INPUT_TYPES, VULNERABILITY_TYPES
from .loaders import (
    BOOL_COLUMNS,
    DATE_COLUMNS,
    DATETIME_COLUMNS,
    FLOAT_COLUMNS,
    INT_COLUMNS,
    LINE_PROBLEM,
    TABLE_COLUMNS,
)
from .views import STEP_NAMES

# The order to fill tables in, in five stages. A later table refers to rows of earlier ones.
STAGES: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "1. Company",
        [
            (
                "legal_entities",
                "Legal entities",
                "The MAH and other companies, with the supply contact (ISPOC).",
            ),
            ("sites", "Sites", "Every plant, supplier, contract manufacturer and warehouse."),
            ("site_aliases", "Site aliases", "Other names of a site in ERP, QMS or procurement."),
            (
                "supplier_documents",
                "Supplier documents",
                "GMP/GDP certificates, quality agreements and other documents, with expiry (step 49).",
            ),
            (
                "supplier_contacts",
                "Supplier contacts",
                "Who confirms each supplier's data, and how often (step 40).",
            ),
            ("procedures", "Procedures", "SOPs that describe the management measures M-02 to M-04."),
            ("customers", "Customers", "Wholesalers, tender bodies and stockpiles you supply."),
        ],
    ),
    (
        "2. Products",
        [
            (
                "product_groups",
                "Product groups",
                "One active substance in one pharmaceutical form: one SPP each.",
            ),
            ("products", "Products", "Each medicinal product of a group, with its markets and legal status."),
            ("pack_sizes", "Pack sizes", "Pack sizes per product and country."),
            (
                "erp_material_map",
                "ERP material codes",
                "ERP codes and the product (RIM code) they belong to.",
            ),
        ],
    ),
    (
        "3. Supply chain",
        [
            (
                "supply_links",
                "Supply links",
                "Which site does which step for which material. Easier in the constructor.",
            ),
            ("key_inputs", "Key inputs", "Critical excipients and packaging and who supplies them."),
            (
                "sub_tier_sources",
                "Suppliers' sources",
                "Where your suppliers get intermediates and starting materials (sub-tier).",
            ),
            ("vulnerabilities", "Vulnerabilities", "Known weak points per site and step."),
            ("stock_positions", "Stock positions", "Stock on hand and months of cover per warehouse."),
            (
                "supply_plan",
                "Supply plan",
                "Planned production and purchase orders arriving each month (step 46).",
            ),
            (
                "risk_events",
                "Risk events",
                "Events that may disrupt supply, recorded or imported by you (step 48).",
            ),
        ],
    ),
    (
        "4. Market and history",
        [
            ("market_volumes", "Market volumes", "Your units and the total market per country and month."),
            (
                "sales_channels",
                "Sales channels",
                "Customers' shares of a country's volume and their contracts.",
            ),
            ("shortage_events", "Shortage events", "Past and current supply interruptions."),
            (
                "shortage_notifications",
                "Shortage notifications",
                "Each notification of an event to an authority.",
            ),
            (
                "deliveries",
                "Deliveries",
                "Ordered, delivered, on-time and backordered units per month (step 51).",
            ),
        ],
    ),
    (
        "5. Plan content",
        [
            ("management_measures", "Management measures", "M-01 to M-04 for each product group."),
            ("crisis_list_info", "Crisis list information", "Extra data for groups on a crisis list."),
            ("data_gaps", "Data gaps", "Data you cannot get, with a justification."),
            (
                "national_critical_lists",
                "National critical lists",
                "Entries of national lists that name your substances.",
            ),
        ],
    ),
    (
        "6. Crisis actions",
        [
            (
                "crisis_actions",
                "Crisis actions",
                "Crisis and preparedness actions of EMA or the MSSG, with the products in scope (step 53).",
            ),
            ("crisis_deadlines", "Crisis deadlines", "Deadlines the authority's request sets, in UTC."),
            (
                "crisis_submissions",
                "Crisis submissions",
                "What was sent for each deadline, by whom and when.",
            ),
        ],
    ),
    (
        "7. Notifications",
        [
            (
                "market_actions",
                "Market actions",
                "Planned cessations, suspensions and withdrawals per product and country (step 54).",
            ),
            (
                "national_notification_rules",
                "National notification rules",
                "Each country's authority and any national notice period, with its source and who verified it.",
            ),
        ],
    ),
]

# What each column holds. Columns with the same name mean the same thing in every table.
COLUMN_HELP = {
    "product_group_id": "Product group ID, e.g. G01",
    "product_id": "Product ID, e.g. P01",
    "entity_id": "Legal entity ID, e.g. E01",
    "site_id": "Site ID, e.g. S01",
    "location_site_id": "The warehouse site holding the stock",
    "supplier_site_id": "The site that supplies this input",
    "customer_id": "Customer ID, e.g. C01",
    "procedure_id": "The SOP that describes this measure (needed for M-02 to M-04 unless described)",
    "event_id": "Shortage event ID, e.g. SH01",
    "action_id": "Crisis action ID, e.g. CA01",
    "market_action_id": "Market action ID, e.g. MA01",
    "reason": "Why the product stops or pauses in that country",
    "effective_on": "Final delivery or start of the suspension (YYYY-MM-DD)",
    "authority_reference": "The authority's reference for the notification, once sent",
    "portal": "Where notifications are filed (portal or e-mail)",
    "reporting_format": "The form or format the authority asks for",
    "notice_months": "National notice period in months; empty if the EU rule applies",
    "legal_source": "The national law or guidance that sets the period",
    "verified_by": "Who in Regulatory Affairs checked this entry",
    "verified_on": "When it was checked (YYYY-MM-DD)",
    "action_type": "public health emergency, major event, MSSG-led preparedness or critical shortage of Union concern",
    "legal_basis": "The legal basis the request names, e.g. Regulation (EU) 2022/123, Article 9",
    "launched_on": "When the action was launched (YYYY-MM-DD)",
    "reporting_start_month": "First month forecasts must cover (YYYY-MM), as announced",
    "product_group_ids": "Product groups in scope, separated by '; '",
    "atc_codes": "ATC codes in scope, separated by '; ' (a code also covers its sub-codes)",
    "rehearsal": "Y for a practice action on a copy of the data",
    "closed_on": "When the action ended (YYYY-MM-DD); empty while it runs",
    "deadline_id": "Deadline ID within the action, e.g. D1",
    "what": "What is due",
    "due_utc": "When it is due, in UTC (YYYY-MM-DDTHH:MMZ), as the request says",
    "repeat_days": "Repeat every this many days (updates), as the request says; empty if once",
    "source_reference": "Where the deadline comes from (the request's reference)",
    "owner_role": "Who must act, e.g. SPP coordinator",
    "submitted_utc": "When it was sent, in UTC (YYYY-MM-DDTHH:MMZ)",
    "submitted_by": "Who sent it",
    "what_sent": "What was sent",
    "notification_id": "Notification ID, e.g. N01",
    "vulnerability_id": "Vulnerability ID, e.g. V01",
    "inn": "Active substance (INN); several separated by commas",
    "atc": "ATC code, e.g. J01CA04",
    "pharmaceutical_form": "EDQM standard term, e.g. Film-coated tablet",
    "routes": "Route(s) of administration, e.g. oral use",
    "scenario": "Free note about this group (optional)",
    "rim_product_code": "Product code in the regulatory system (RIM)",
    "trade_name": "Name of the medicinal product",
    "strength": "e.g. 500 mg",
    "therapeutic_indication": "What the product treats",
    "ma_procedure": "Marketing authorisation procedure",
    "ma_numbers": "Marketing authorisation number(s)",
    "member_states_involved": "Countries in the procedure, separated by '; '",
    "markets": "Country codes where it is sold, separated by '; ', e.g. DE; FR",
    "legal_status_by_country": "Country:status pairs separated by '; ', e.g. DE:Rx; FR:OTC (Rx = prescription-only)",
    "mah_entity_id": "The legal entity holding the marketing authorisation",
    "country": "Two-letter country code, e.g. DE",
    "pack_size": "Units per pack (whole number)",
    "unit": "e.g. tablets, vials",
    "name": "Name",
    "city": "City",
    "role": "What the site or entity does",
    "relationship": "own, CMO, supplier or 3PL",
    "gmp_status": "GMP or GDP status, e.g. GMP certificate valid",
    "alias": "The other name used for the site",
    "used_in": "Where that name is used, e.g. ERP vendor master",
    "title": "Title",
    "doc_ref": "Document reference, e.g. SOP-SC-012 v3",
    "scope": "company or portfolio",
    "type": "Kind",
    "contact_email": "Contact e-mail (fictional)",
    "email": "E-mail address the confirmation requests go to",
    "phone": "Phone number",
    "input": "What the supplier needs to make the material, e.g. 6-APA",
    "source_name": "Company the supplier buys the input from",
    "source_city": "City of that company's site",
    "source_country": "Two-letter country code of that site",
    "confirmed_on": "Date the supplier last confirmed this (YYYY-MM-DD)",
    "site_ids": "Site IDs it hits, separated by '; ' (empty: matched by city, else by country)",
    "starts_on": "When it starts or started (YYYY-MM-DD)",
    "expected_end": "When it is expected to end (YYYY-MM-DD); empty if unknown",
    "severity": "low, medium or high",
    "doc_type": "Kind of document",
    "reference": "Certificate or document number; for a crisis action, the reference of the request",
    "issued_on": "Date issued (YYYY-MM-DD)",
    "valid_until": "Expiry date (YYYY-MM-DD); empty if it does not expire",
    "issued_by": "Who issued it",
    "ordered_units": "Units customers ordered that month",
    "delivered_units": "Units delivered that month",
    "on_time_units": "Units delivered on time and in full",
    "backorder_units": "Units ordered but not delivered",
    "planned_units": "Units expected to arrive in the warehouse that month",
    "kind": "production, purchase order or transfer",
    "confirm_every_days": "Days between confirmations for this supplier; empty = the company default in config",
    "address": "Postal address",
    "ispoc_name": "Industry single point of contact (ISPOC): name",
    "ispoc_email": "ISPOC e-mail",
    "ispoc_phone": "ISPOC phone",
    "erp_material": "ERP material number (kept as text, leading zeros kept)",
    "erp_description": "ERP description",
    "step_code": "Supply chain step",
    "material": "The material made at this step, e.g. the active substance name or Finished product",
    "volume_share_pct": "Share of the step's volume at this site, in % (shares of a step add up to 100)",
    "approval_status": "approved in the marketing authorisation, or only submitted",
    "active": "Y if the site supplies now, N if registered but not used",
    "activation_time_days": "Days needed to start supplying from an inactive site",
    "input_type": "Kind of key input",
    "single_source": "Y if this is the only supplier of the input",
    "site_ref": "Site ID or one of its aliases",
    "description": "Description",
    "identified_on": "Date found (YYYY-MM-DD)",
    "mitigation": "What is done about it",
    "status": "Status",
    "as_of": "Date of the stock count (YYYY-MM-DD)",
    "on_hand_units": "Units in stock",
    "avg_monthly_demand_units": "Average monthly demand in units",
    "months_of_cover": "Stock divided by monthly demand",
    "safety_stock_target_months": "Target stock in months",
    "month": "Month as YYYY-MM",
    "own_units": "Your units sold that month",
    "total_market_units": "All companies' units sold that month",
    "restricted_supply": "Y if your supply was restricted that month (excluded from the market share)",
    "source": "Where the market figures come from",
    "share_of_country_volume_pct": "This customer's share of your volume in the country, in %",
    "contract_type": "tender, framework or open market",
    "contract_end": "Contract end date (YYYY-MM-DD)",
    "penalty_clause": "Y if the contract has a penalty for not supplying",
    "stock_obligation_months": "Months of stock the contract requires",
    "start_date": "Start date (YYYY-MM-DD)",
    "end_date": "End date (YYYY-MM-DD), empty while ongoing",
    "root_cause_code": "Root cause (ESMP code)",
    "point_in_supply_chain_code": "Where in the supply chain it happened",
    "mitigation_codes": "ESMP mitigation codes separated by '; ': AltActSubMan, AltFinProdMan, AltBatchCtrlSite, "
    "AltBatchRelSite, SupForeignLang, SupUnauthProd, RelProdQualDef, IncProdCurrentSite, OtherPresSameProd, "
    "ECMP, ResManIssues, ChangeTransport, ExpedShipment, PrioSupCritCustom, AltRawMaterial, Other",
    "notes": "Notes",
    "authority": "Authority notified, e.g. BfArM",
    "notified_on": "Date notified (YYYY-MM-DD)",
    "measure_code": "M-01 to M-04",
    "in_place": "Y if the measure is in place, N if not",
    "crisis_list": "Name of the crisis list",
    "production_capacity": "Production capacity",
    "supply_capacity": "Supply capacity to the EU/EEA",
    "alternative_fp_sites": "Other finished-product sites",
    "alternative_api_sites": "Other active substance sites",
    "minimum_stock_level": "Minimum stock level",
    "field_id": "The SPP field that cannot be filled, e.g. SC-04",
    "justification": "Why the data cannot be obtained",
    "qualitative_risk": "Your estimate of the risk instead",
    "list_name": "Name of the national list",
    "version": "Version of the list",
    "substance": "Substance as written on the list",
}

# Fixed values a column accepts. Codes the rules depend on are fixed; other codes are free text.
_YES_NO = ["Y", "N"]
CHOICES: dict[tuple[str, str], list[str]] = {
    ("supply_links", "step_code"): list(STEP_NAMES),
    ("vulnerabilities", "step_code"): list(STEP_NAMES),
    ("shortage_events", "point_in_supply_chain_code"): list(STEP_NAMES),
    ("supply_links", "approval_status"): list(APPROVAL),
    ("vulnerabilities", "type"): list(VULNERABILITY_TYPES),
    ("vulnerabilities", "status"): ["open", "mitigated"],
    ("key_inputs", "input_type"): list(INPUT_TYPES),
    ("supplier_documents", "doc_type"): [
        "GMP certificate",
        "GDP certificate",
        "quality agreement",
        "business continuity plan",
        "audit report",
        "other",
    ],
    ("market_actions", "kind"): ["permanent cessation", "temporary suspension", "withdrawal"],
    ("market_actions", "status"): ["planned", "notified", "cancelled"],
    ("crisis_actions", "action_type"): [
        "public health emergency",
        "major event",
        "MSSG-led preparedness",
        "critical shortage of Union concern",
    ],
    ("risk_events", "kind"): [
        "natural disaster",
        "regulatory action",
        "quality",
        "logistics",
        "geopolitical",
        "labour",
        "cyber",
        "other",
    ],
    ("risk_events", "severity"): ["low", "medium", "high"],
    ("risk_events", "status"): ["watching", "active", "closed"],
    ("supply_plan", "kind"): ["production", "purchase order", "transfer"],
    ("supply_plan", "status"): ["planned", "confirmed"],
    ("sub_tier_sources", "input_type"): [
        "intermediate",
        "key starting material",
        "reagent",
        "solvent",
        "excipient",
        "packaging",
        "other",
    ],
    ("management_measures", "measure_code"): ["M-01", "M-02", "M-03", "M-04"],
    ("procedures", "scope"): ["company", "portfolio"],
    ("sites", "relationship"): ["own", "CMO", "supplier", "3PL"],
    ("products", "ma_procedure"): ["national", "MRP", "DCP", "centralised"],  # section 9
    ("shortage_events", "root_cause_code"): [  # ESMP root causes, SPP_REQUIREMENTS.md section 7
        "ManufProdRel",
        "ManufPeople",
        "ManufGMPNonComp",
        "ManufCapacity",
        "QualDefProdPreventRelease",
        "QualDefProdRecall",
        "RegMaRestSus",
        "RegApprDelay",
        "UnexIncDemCoStock",
        "UnexIncDemMsStock",
        "UnexIncDemChangePresBeh",
        "UnexIncDemChangeInUse",
        "UnexIncDemUnavailOtherMah",
        "DistrAir",
        "DistrSea",
        "DistrLand",
        "DistrExport",
        "DistrImport",
        "ComPricing",
        "ComInsolvency",
        "ComPrioOtherMarkets",
        "ComBusinessStrat",
        "Other",
    ],
    ("shortage_events", "status"): ["Potential", "Actual", "Resolved", "No shortage"],  # section 7
    ("sales_channels", "contract_type"): ["tender", "framework", "open market"],
}

# Columns that point to a row of another table: (table, column) -> table to pick from.
REFERS_TO: dict[str, str] = {
    "product_group_id": "product_groups",
    "product_id": "products",
    "mah_entity_id": "legal_entities",
    "site_id": "sites",
    "location_site_id": "sites",
    "supplier_site_id": "sites",
    "customer_id": "customers",
    "procedure_id": "procedures",
    "event_id": "shortage_events",
    "action_id": "crisis_actions",
}


def table_specs(key_columns: dict[str, tuple[str, ...]]) -> list[dict]:
    """Every table in fill-in order, with the form description of each of its columns.

    key_columns: the columns that identify a row of each table (database.KEY_COLUMNS).
    """
    specs = []
    for stage, tables in STAGES:
        for table, title, purpose in tables:
            keys = key_columns.get(table, ())
            specs.append(
                {
                    "table": table,
                    "title": title,
                    "stage": stage,
                    "purpose": purpose,
                    "columns": [
                        _column_spec(table, column, column in keys, keys) for column in TABLE_COLUMNS[table]
                    ],
                }
            )
    return specs


def _column_spec(table: str, column: str, is_key: bool, keys: tuple[str, ...]) -> dict:
    """How the form shows one column."""
    refers_to = REFERS_TO.get(column)
    # A table's own identifier is new on each row; it points to nothing else.
    if refers_to == table:
        refers_to = None
    choices = CHOICES.get((table, column))
    if choices is None and column in BOOL_COLUMNS:
        choices = _YES_NO
    return {
        "name": column,
        "kind": _kind(column),
        "key": is_key,
        "help": COLUMN_HELP.get(column, ""),
        "choices": choices or [],
        "refers_to": refers_to,
    }


def _kind(column: str) -> str:
    if column in INT_COLUMNS:
        return "whole number"
    if column in FLOAT_COLUMNS:
        return "number"
    if column in DATE_COLUMNS:
        return "date"
    if column in DATETIME_COLUMNS:
        return "date and time (UTC)"
    if column in BOOL_COLUMNS:
        return "Y/N"
    return "text"


def parse_pasted_table(text: str, table: str) -> tuple[list[tuple[int, dict[str, str]]], str]:
    """Rows from text pasted from Excel (tab-separated) or a CSV file (comma or semicolon). Step 30.

    The first line must name the columns, as in the table's CSV file; columns may come in any
    order and may be left out. Returns ([(line number, {column: value})], problem); problem is
    "" when the header is usable, else no rows are returned.
    """
    lines = text.lstrip("﻿").splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        return [], "Nothing to read: paste a header line and at least one row"
    header_line = lines[0]
    # The header decides the separator: values (country lists) may contain "; " but headers do not.
    delimiter = max(("\t", ";", ","), key=header_line.count)
    reader = csv.reader(io.StringIO("\n".join(lines), newline=""), delimiter=delimiter)
    header = [h.strip() for h in next(reader)]
    known = TABLE_COLUMNS.get(table, ())
    unknown = [h for h in header if h not in known]
    if unknown:
        return [], f"Unknown column(s) for {table}: {', '.join(unknown)}. Expected: {', '.join(known)}"
    if len(set(header)) < len(header):
        return [], "A column name appears twice in the header"
    rows = []
    for line, values in enumerate(reader, start=2):
        if not any(v.strip() for v in values):
            continue  # blank line
        if len(values) > len(header):
            rows.append((line, {LINE_PROBLEM: f"{len(values)} values for {len(header)} columns"}))
            continue
        rows.append((line, dict(zip(header, values, strict=False))))
    return rows, ""
