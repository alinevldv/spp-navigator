"""Load a company dataset (a folder of CSVs) and report data problems."""

import csv
import io
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

# Files in a dataset folder that are not company data.
NOT_DATA = {"expected_results"}  # the answer key: only tests read it

# The columns of every table, in file order. A new, empty dataset starts with these headers
# (PLAN.md step 28); tests check they match the Alpenrose files.
TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "crisis_list_info": (
        "product_group_id",
        "crisis_list",
        "production_capacity",
        "supply_capacity",
        "alternative_fp_sites",
        "alternative_api_sites",
        "minimum_stock_level",
    ),
    "customers": (
        "customer_id",
        "name",
        "type",
        "country",
        "contact_email",
    ),
    "data_gaps": (
        "product_group_id",
        "field_id",
        "justification",
        "qualitative_risk",
    ),
    "erp_material_map": (
        "erp_material",
        "erp_description",
        "rim_product_code",
    ),
    "key_inputs": (
        "product_group_id",
        "material",
        "input_type",
        "supplier_site_id",
        "single_source",
    ),
    "legal_entities": (
        "entity_id",
        "name",
        "role",
        "country",
        "address",
        "ispoc_name",
        "ispoc_email",
        "ispoc_phone",
    ),
    "management_measures": (
        "product_group_id",
        "measure_code",
        "in_place",
        "description",
        "procedure_id",
    ),
    "market_volumes": (
        "product_group_id",
        "country",
        "month",
        "own_units",
        "total_market_units",
        "restricted_supply",
        "source",
    ),
    "national_critical_lists": (
        "list_name",
        "country",
        "version",
        "atc",
        "substance",
        "routes",
    ),
    "pack_sizes": (
        "product_id",
        "country",
        "pack_size",
        "unit",
    ),
    "procedures": (
        "procedure_id",
        "title",
        "doc_ref",
        "scope",
    ),
    "product_groups": (
        "product_group_id",
        "inn",
        "pharmaceutical_form",
        "atc",
        "routes",
        "scenario",
    ),
    "products": (
        "product_id",
        "product_group_id",
        "rim_product_code",
        "trade_name",
        "inn",
        "atc",
        "pharmaceutical_form",
        "strength",
        "routes",
        "therapeutic_indication",
        "ma_procedure",
        "ma_numbers",
        "member_states_involved",
        "markets",
        "legal_status_by_country",
        "mah_entity_id",
    ),
    "sales_channels": (
        "product_group_id",
        "country",
        "customer_id",
        "share_of_country_volume_pct",
        "contract_type",
        "contract_end",
        "penalty_clause",
        "stock_obligation_months",
    ),
    "shortage_events": (
        "event_id",
        "product_group_id",
        "start_date",
        "end_date",
        "status",
        "root_cause_code",
        "point_in_supply_chain_code",
        "mitigation_codes",
        "notes",
    ),
    "shortage_notifications": (
        "notification_id",
        "event_id",
        "authority",
        "country",
        "notified_on",
        "authority_reference",  # step 54: the authority's reference, recorded when sent
    ),
    "market_actions": (  # step 54 (D7): planned cessations, suspensions and withdrawals
        "market_action_id",
        "product_id",
        "country",
        "kind",
        "effective_on",
        "reason",
        "status",
        "notified_on",
        "authority_reference",
        "notes",
    ),
    "national_notification_rules": (  # step 54 (D6, R-NT-3): filled and verified by Regulatory Affairs
        "country",
        "authority",
        "portal",
        "reporting_format",
        "notice_months",
        "legal_source",
        "verified_by",
        "verified_on",
        "notes",
    ),
    "signoffs": (
        "product_group_id",
        "section",
        "owner_role",
        "user",
        "signed_at",
    ),
    "site_aliases": (
        "site_id",
        "alias",
        "used_in",
    ),
    "sites": (
        "site_id",
        "name",
        "city",
        "country",
        "role",
        "relationship",
        "gmp_status",
    ),
    "stock_positions": (
        "product_group_id",
        "location_site_id",
        "as_of",
        "on_hand_units",
        "avg_monthly_demand_units",
        "months_of_cover",
        "safety_stock_target_months",
    ),
    "sub_tier_sources": (
        "site_id",
        "material",
        "input",
        "input_type",
        "source_name",
        "source_city",
        "source_country",
        "single_source",
        "confirmed_on",
    ),
    "supplier_contacts": ("site_id", "name", "email", "phone", "confirm_every_days"),
    "supplier_documents": (
        "site_id",
        "doc_type",
        "reference",
        "issued_on",
        "valid_until",
        "issued_by",
        "note",
    ),
    "supply_plan": ("product_group_id", "month", "planned_units", "kind", "status", "note"),
    "deliveries": (
        "product_group_id",
        "country",
        "month",
        "ordered_units",
        "delivered_units",
        "on_time_units",
        "backorder_units",
    ),
    "crisis_actions": (  # step 53: crisis and preparedness actions (R-CR-1)
        "action_id",
        "name",
        "action_type",
        "legal_basis",
        "reference",
        "launched_on",
        "reporting_start_month",
        "product_group_ids",
        "atc_codes",
        "routes",
        "rehearsal",
        "closed_on",
    ),
    "crisis_deadlines": (  # deadlines from the authority's request (R-CR-3)
        "action_id",
        "deadline_id",
        "what",
        "due_utc",
        "repeat_days",
        "source_reference",
        "owner_role",
    ),
    "crisis_submissions": (  # what was sent for a deadline, by whom and when (R-CR-7)
        "action_id",
        "deadline_id",
        "submitted_utc",
        "submitted_by",
        "what_sent",
    ),
    "risk_events": (
        "event_id",
        "title",
        "kind",
        "country",
        "city",
        "site_ids",
        "starts_on",
        "expected_end",
        "severity",
        "source",
        "status",
        "notes",
    ),
    "supply_links": (
        "product_group_id",
        "step_code",
        "material",
        "site_id",
        "volume_share_pct",
        "approval_status",
        "active",
        "activation_time_days",
    ),
    "vulnerabilities": (
        "vulnerability_id",
        "product_group_id",
        "site_ref",
        "step_code",
        "type",
        "description",
        "identified_on",
        "mitigation",
        "status",
    ),
}

# A pasted line that cannot be read carries its problem under this name instead of values (step 30).
LINE_PROBLEM = "__problem__"

# Column types. Every CSV uses the same column names for the same kind of value, so one map
# covers all files. Columns not listed stay text (IDs, codes, names, 'YYYY-MM' months,
# semicolon-separated lists). Codes such as ERP material numbers stay text on purpose so
# leading zeros survive.
INT_COLUMNS = {
    "own_units",
    "total_market_units",
    "pack_size",
    "on_hand_units",
    "avg_monthly_demand_units",
    "activation_time_days",
    "confirm_every_days",
    "planned_units",
    "ordered_units",
    "delivered_units",
    "on_time_units",
    "backorder_units",
    "repeat_days",
}
FLOAT_COLUMNS = {
    "volume_share_pct",
    "share_of_country_volume_pct",
    "months_of_cover",
    "safety_stock_target_months",
    "stock_obligation_months",
    "notice_months",
}
DATE_COLUMNS = {
    "start_date",
    "end_date",
    "notified_on",
    "identified_on",
    "signed_at",
    "as_of",
    "contract_end",
    "confirmed_on",
    "starts_on",
    "expected_end",
    "issued_on",
    "valid_until",
    "launched_on",
    "closed_on",
    "effective_on",
    "verified_on",
}
# Moments in time (step 53, R-CR-8): stored in UTC, written YYYY-MM-DDTHH:MMZ.
DATETIME_COLUMNS = {"due_utc", "submitted_utc"}
BOOL_COLUMNS = {  # Y / N
    "active",
    "restricted_supply",
    "single_source",
    "in_place",
    "penalty_clause",
    "rehearsal",
}


@dataclass
class Dataset:
    """All tables as lists of dicts with converted types (int, float, date, bool for Y/N).

    One attribute per CSV file, named after it (products, supply_links, vulnerabilities, ...).
    vulnerabilities rows get an added 'site_id' resolved from 'site_ref' via site_aliases.
    issues: data problems found while loading (unknown site refs, ERP codes with no or retired
    RIM code, ...). Loading never stops on a data problem; it records it here.
    """

    tables: dict[str, list[dict]] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    def rows_for_group(self, table: str, gid: str) -> list[dict]:
        """The rows of a table that belong to one product group, in table order (PLAN.md step 39).

        Indexed on first use, so scoring 500 groups does not read the whole market-volume table 500
        times. The index is rebuilt when the table is replaced or grows or shrinks (what-if and the
        constructor work on changed copies). Returns a new list: callers may change it freely.
        """
        rows = self.tables.get(table, [])
        cache = self.__dict__.setdefault("_group_index", {})
        entry = cache.get(table)
        if entry is None or entry[0] is not rows or entry[1] != len(rows):
            index: dict[str, list[dict]] = {}
            for r in rows:
                index.setdefault(r.get("product_group_id"), []).append(r)
            entry = (rows, len(rows), index)
            cache[table] = entry
        return list(entry[2].get(gid, []))

    def __getattr__(self, name: str) -> list[dict]:
        # Python looks up special names (and 'tables' itself while copying an object) before the
        # object is filled in; those must fail normally instead of looping back here.
        if name.startswith("__") or name in ("tables", "_group_index"):
            raise AttributeError(name)
        try:
            return self.tables[name]
        except KeyError as e:
            raise AttributeError(name) from e


def load_dataset(data_dir: str | Path) -> Dataset:
    """Read every CSV in data_dir (except expected_results.csv). PLAN.md step 1.

    Converts types (see the *_COLUMNS sets above), resolves vulnerability site references,
    and records data problems in Dataset.issues instead of raising. A missing folder is not a
    data problem, so it raises FileNotFoundError.
    """
    folder = Path(data_dir)
    if not folder.is_dir():
        raise FileNotFoundError(f"Dataset folder not found: {folder}")

    # utf-8-sig also accepts files saved by Excel, which start with an invisible marker (BOM).
    files = {path.name: path.read_text(encoding="utf-8-sig") for path in sorted(folder.glob("*.csv"))}
    return load_dataset_from_texts(files)


def load_dataset_from_texts(files: dict[str, str]) -> Dataset:
    """Same as load_dataset, for CSV files already read into memory: {file name: CSV text}.

    Used by the interface when someone uploads a dataset instead of pointing to a folder.
    """
    raw = {
        Path(name).stem: read_csv_text(files[name])
        for name in sorted(files)
        if name.lower().endswith(".csv") and Path(name).stem not in NOT_DATA
    }
    return dataset_from_raw(raw)


def read_csv_text(text: str) -> list[dict[str, str]]:
    """Parse CSV text into rows of plain text values (no type conversion)."""
    return list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline="")))


def dataset_from_raw(raw: dict[str, list[dict[str, str]]]) -> Dataset:
    """Build a Dataset from rows of text values, as read from CSV files or from the database.

    Converts types, resolves vulnerability sites and records data problems, exactly as load_dataset.
    """
    ds = Dataset()
    # A table with no rows yet (a new dataset, or a file not supplied) is an empty list, so the
    # rules see "nothing recorded" instead of failing on a missing table.
    raw = {**{t: [] for t in TABLE_COLUMNS}, **raw}
    for table, rows in raw.items():
        # A file may leave columns out (step 32 imports): they count as empty, so no check fails on them.
        blank = dict.fromkeys(TABLE_COLUMNS.get(table, ()), "")
        # Line 1 is the header, so the first data row is line 2.
        ds.tables[table] = [
            _convert_row({**blank, **row}, f"{table}.csv line {line}", ds.issues)
            for line, row in enumerate(rows, start=2)
        ]

    _resolve_vulnerability_sites(ds)
    _check_erp_codes(ds)
    _check_supply_link_sites(ds)
    _check_product_groups(ds)
    _check_supplier_contacts(ds)
    _check_sub_tier_sites(ds)
    return ds


# --- reading and type conversion -------------------------------------------------------------


def _convert_row(row: dict, where: str, issues: list[str]) -> dict:
    """Convert every value in one row; record a problem for any value that cannot be converted."""
    converted = {}
    for column, raw in row.items():
        value = (raw or "").strip()
        try:
            converted[column] = convert_value(column, value)
        except ValueError:
            issues.append(f"{where}: {column} '{value}' is not a valid {type_name(column)}; left empty")
            converted[column] = None
    return converted


def convert_value(column: str, value: str) -> int | float | date | bool | str | None:
    """Convert one text value by its column's type. Empty → None for typed columns."""
    if column in INT_COLUMNS:
        return int(value) if value else None
    if column in FLOAT_COLUMNS:
        return float(value) if value else None
    if column in DATE_COLUMNS:
        return date.fromisoformat(value) if value else None
    if column in DATETIME_COLUMNS:
        return _utc(value) if value else None
    if column in BOOL_COLUMNS:
        return _yes_no(value)
    return value  # text stays text; empty text stays ""


def _utc(value: str) -> datetime:
    """A moment in UTC (R-CR-8). Without a time zone, UTC is assumed; with one, it is converted."""
    moment = datetime.fromisoformat(value.replace("Z", "+00:00").replace(" ", "T"))
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def _yes_no(value: str) -> bool | None:
    """'Y' → True, 'N' → False, empty → None (not answered). Anything else is invalid."""
    flag = value.upper()
    if flag == "Y":
        return True
    if flag == "N":
        return False
    if flag == "":
        return None
    raise ValueError(value)


def type_name(column: str) -> str:
    """Human-readable expected type for a column, used in issue messages."""
    if column in INT_COLUMNS:
        return "whole number"
    if column in FLOAT_COLUMNS:
        return "number"
    if column in DATE_COLUMNS:
        return "date (YYYY-MM-DD)"
    if column in DATETIME_COLUMNS:
        return "date and time in UTC (YYYY-MM-DDTHH:MMZ)"
    return "Y/N value"


# --- cross-table checks ----------------------------------------------------------------------


def _resolve_vulnerability_sites(ds: Dataset) -> None:
    """Add 'site_id' to each vulnerability, looking 'site_ref' up as a site ID or an alias.

    Other company systems (QMS, ERP, procurement) name the same site differently, so a
    vulnerability may say "LSB Bergamo" where sites.csv says S05 (dataset trap 1).
    """
    site_ids = {s["site_id"] for s in ds.tables.get("sites", [])}
    lookup = {sid: sid for sid in site_ids}
    for alias in ds.tables.get("site_aliases", []):
        lookup[alias["alias"]] = alias["site_id"]

    for v in ds.tables.get("vulnerabilities", []):
        v["site_id"] = lookup.get(v["site_ref"])
        if v["site_id"] is None:
            ds.issues.append(
                f"vulnerabilities.csv: {v['vulnerability_id']} refers to site '{v['site_ref']}', "
                "which is neither a site ID in sites.csv nor an alias in site_aliases.csv"
            )


def _check_erp_codes(ds: Dataset) -> None:
    """Report ERP material codes with no RIM product code, or one that no product has (trap 14)."""
    rim_codes = {p["rim_product_code"] for p in ds.tables.get("products", [])}
    for m in ds.tables.get("erp_material_map", []):
        erp, rim, desc = m["erp_material"], m["rim_product_code"], m["erp_description"]
        if not rim:
            ds.issues.append(f"erp_material_map.csv: ERP code {erp} ({desc}) has no RIM product code")
        elif rim not in rim_codes:
            ds.issues.append(
                f"erp_material_map.csv: ERP code {erp} ({desc}) points to RIM code {rim}, "
                "which no product in products.csv has (retired or mistyped)"
            )


def _check_supply_link_sites(ds: Dataset) -> None:
    """Report supply links that point to a site not in sites.csv."""
    site_ids = {s["site_id"] for s in ds.tables.get("sites", [])}
    for link in ds.tables.get("supply_links", []):
        if link["site_id"] not in site_ids:
            ds.issues.append(
                f"supply_links.csv: {link['product_group_id']} {link['step_code']} ({link['material']}) "
                f"uses site '{link['site_id']}', which is not in sites.csv"
            )


def _check_product_groups(ds: Dataset) -> None:
    """Report products whose product group is not in product_groups.csv."""
    group_ids = {g["product_group_id"] for g in ds.tables.get("product_groups", [])}
    for p in ds.tables.get("products", []):
        if p["product_group_id"] not in group_ids:
            ds.issues.append(
                f"products.csv: product {p['product_id']} belongs to group '{p['product_group_id']}', "
                "which is not in product_groups.csv"
            )


def _check_supplier_contacts(ds: Dataset) -> None:
    """Report supplier contacts for a site that is not in sites.csv (step 40)."""
    site_ids = {s["site_id"] for s in ds.tables.get("sites", [])}
    for c in ds.tables.get("supplier_contacts", []):
        if c["site_id"] not in site_ids:
            ds.issues.append(
                f"supplier_contacts.csv: contact {c['name']} is for site '{c['site_id']}', "
                "which is not in sites.csv"
            )


def _check_sub_tier_sites(ds: Dataset) -> None:
    """Report suppliers' sources recorded for a site that is not in sites.csv (step 44)."""
    site_ids = {s["site_id"] for s in ds.tables.get("sites", [])}
    for r in ds.tables.get("sub_tier_sources", []):
        if r["site_id"] not in site_ids:
            ds.issues.append(
                f"sub_tier_sources.csv: source {r['source_name']} is listed for unknown site '{r['site_id']}'"
            )
