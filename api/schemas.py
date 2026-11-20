"""Request and response models. FastAPI turns these into the OpenAPI schema the web front end uses."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class Dataset(BaseModel):
    id: int
    name: str
    imported_at: datetime
    imported_by: str


class Summary(BaseModel):
    groups: int
    in_scope: int
    out_of_scope: int
    HIGH: int
    MEDIUM: int
    LOW: int
    needs_review: int
    export_blocked: int


class PortfolioRow(BaseModel):
    group: str
    inn: str
    form: str
    products: str
    markets: list[str]
    in_scope: bool
    patient_impact: str
    supply_risk: str
    final_class: str
    needs_review: bool  # a review is open (no valid reviewer decision yet)
    review_status: str | None = None  # None, open, decided, reopened (Q2, step 12)
    eu_share_pct: float | None
    notifications: int | None
    completeness_issues: int
    completeness_pct: int | None = None  # share of required plan fields filled or justified (step 13)
    near_threshold: bool = False  # a small change would move one of its scores (step 14)
    near_reasons: list[str] = []  # those small changes, in words
    share_by_country: dict[str, float] = {}  # R-PI-2 share per EU country, in %
    data_gaps: int
    scope_reason: str
    crisis: bool = False  # in an active crisis action (step 53)


class Portfolio(BaseModel):
    dataset_id: int
    dataset_name: str
    as_of: date
    summary: Summary
    countries: list[str]
    rows: list[PortfolioRow]


class WhyEntry(BaseModel):
    rule: str
    name: str = ""  # the rule's plain name, for people
    source: str
    summary: str
    inputs: dict[str, Any]


class GroupResult(BaseModel):
    product_group_id: str
    inn: str
    pharmaceutical_form: str
    atc: str
    routes: list[str]
    product_ids: list[str]
    crisis_actions: list[str] = []  # active crisis actions covering it (step 53)
    in_scope: bool
    scope_reason: str
    rx_countries: list[str]
    union_list_match: bool | None = None
    pi1: str | None = None
    pi2: str | None = None
    pi3: str | None = None
    eu_share_pct: float | None = None
    max_country: str | None = None
    max_country_share_pct: float | None = None
    market_share_by_country: dict[str, float] = Field(default_factory=dict)
    sc_c1: bool | None = None
    sc_c2: bool | None = None
    sc_c3: bool | None = None
    sc_c4: bool | None = None
    structural: bool | None = None
    limited_vulnerabilities: bool | None = None
    notification_count: int | None = None
    sc_level: str | None = None
    needs_review: bool = False
    final_class: str | None = None
    sc_level_computed: str | None = None  # what the rules gave, before any reviewer decision
    final_class_computed: str | None = None
    review_status: str | None = None
    review_decision: dict[str, Any] | None = None
    on_crisis_list: bool = False
    completeness_issues: list[str] = Field(default_factory=list)
    data_gaps: list[dict[str, Any]] = Field(default_factory=list)
    why: dict[str, WhyEntry]


class ProductDetails(BaseModel):
    group: dict[str, Any]
    products: list[dict[str, Any]]


class Vulnerability(BaseModel):
    vulnerability_id: str
    type: str
    description: str
    mitigation: str
    status: str


class MapSite(BaseModel):
    site_id: str
    name: str
    city: str
    country: str
    material: str
    volume_share_pct: float | None
    approval_status: str
    active: bool | None
    activation_time_days: int | None
    single_source: bool | None = None
    vulnerable: bool
    vulnerabilities: list[Vulnerability]


class MapStep(BaseModel):
    step_code: str
    step_name: str
    sites: list[MapSite]


class SupplyMap(BaseModel):
    steps: list[MapStep]
    unplaced_vulnerabilities: list[dict[str, Any]]


class HistoryNotification(BaseModel):
    country: str
    counted: bool
    reason: str


class HistoryEvent(BaseModel):
    event_id: str
    start_date: date | None
    end_date: date | None
    status: str
    root_cause_code: str
    point_in_supply_chain_code: str
    mitigation_codes: str
    notes: str
    duration_days: int | None
    notifications: list[HistoryNotification]
    counted_notifications: int
    in_history_window: bool


class SignoffStatus(BaseModel):
    section: str
    owner_role: str
    signed: bool
    user: str
    signed_at: date | None


class Blocker(BaseModel):
    group: str
    inn: str
    final_class: str
    missing: str


class DataQuality(BaseModel):
    load_issues: list[str]
    export_blockers: list[Blocker]
    data_gaps: list[dict[str, Any]]
    signoffs: list[dict[str, Any]]


class ExportCheck(BaseModel):
    group_ids: list[str]
    blockers: list[str]
    shareable_groups: list[str]


class ExportRequest(BaseModel):
    group_ids: list[str]
    format: Literal["docx", "pdf"] = "pdf"


class WhatIfRequest(BaseModel):
    """One scenario: one site, several sites, a whole country, a demand surge, or a mix (step 16)."""

    site_id: str | None = None
    site_ids: list[str] = Field(default_factory=list)
    country: str | None = None  # every site in this country stops
    demand_increase_pct: float = Field(default=0, ge=0, le=500)
    demand_groups: list[str] | None = None  # None = every in-scope group
    months: float = Field(gt=0, le=60)


class AffectedGroup(BaseModel):
    group_id: str
    inn: str
    lost_share_pct: float
    steps: list[str]
    on_hand_units: int | None
    monthly_demand_units: int | None
    cover_months: float | None
    gap_months: float
    shortage_expected: bool
    countries: list[str]
    class_before: str
    class_after: str
    supply_before: str
    supply_after: str
    demand_increase_pct: float = 0


class WhatIfResponse(BaseModel):
    site_id: str
    site_name: str
    months: float
    affected: list[AffectedGroup]
    registered_only: list[str]
    countries_at_risk: list[str]
    tenders_at_risk: list[dict[str, Any]]
    stopped_sites: list[str] = Field(default_factory=list)
    demand_increase_pct: float = 0


class Trigger(BaseModel):
    group_id: str
    code: str
    message: str


class ReviewResponse(BaseModel):
    compared_with: str
    triggers: list[Trigger]


class SignoffRequest(BaseModel):
    group_id: str
    section: str
    user: str


class NewDatasetRequest(BaseModel):
    name: str
    user: str


class ImportDatasetRequest(BaseModel):
    name: str
    user: str
    files: dict[str, str]  # {file name: CSV text}, as in data/alpenrose


class ColumnSpec(BaseModel):
    name: str
    kind: str  # text, number, whole number, date, Y/N
    key: bool  # identifies the row: required, and cannot be edited later
    help: str
    choices: list[str]  # fixed values; empty means free entry
    refers_to: str | None  # table whose rows this column picks from


class TableSpec(BaseModel):
    table: str
    title: str
    stage: str
    purpose: str
    columns: list[ColumnSpec]


class AddRowRequest(BaseModel):
    values: dict[str, str]
    user: str


class AddRowResponse(BaseModel):
    row_key: str
    cleared_signoffs: list[dict[str, Any]]


class BulkRequest(BaseModel):
    text: str  # pasted from Excel (tab-separated) or a CSV file's content, header line first
    user: str = ""
    apply: bool = False  # False: only check and report; True: add the rows without problems


class BulkRow(BaseModel):
    line: int
    row_key: str
    problem: str  # empty when the row is fine


class BulkResponse(BaseModel):
    rows: list[BulkRow]
    added: int
    cleared_signoffs: list[dict[str, Any]]


class EditRowRequest(BaseModel):
    row_key: str
    values: dict[str, str]
    user: str


class FieldChange(BaseModel):
    field: str
    old: str
    new: str


class EditRowResponse(BaseModel):
    changed: list[FieldChange]
    cleared_signoffs: list[dict[str, Any]]


class DeleteRowResponse(BaseModel):
    cleared_signoffs: list[dict[str, Any]]


class EditRequest(BaseModel):
    table: str
    row_key: str
    field: str
    value: str
    user: str


class EditResponse(BaseModel):
    old_value: str
    new_value: str
    cleared_signoffs: list[dict[str, Any]]


class Change(BaseModel):
    id: int
    when: datetime
    user: str
    action: str
    table: str
    row: str
    field: str
    old: str
    new: str
    detail: str
    undone: bool  # a later "undo" reversed it
    can_undo: bool  # this kind of change can be reversed and has not been yet


class UndoRequest(BaseModel):
    user: str


class Explanation(BaseModel):
    title: str
    text: str  # full explanation (compendium page)
    source: str  # rule ID and EMA reference
    short: str  # one or two sentences for the "i" hover
    based_on: str  # the source in words (compendium page)


class ReviewDecisionRequest(BaseModel):
    decided_level: Literal["HIGH", "MEDIUM", "LOW"]
    reason: str
    user: str


class PlanEdit(BaseModel):
    table: str
    row_key: str
    column: str
    label: str
    value: str


class PlanField(BaseModel):
    field_id: str
    label: str
    status: Literal["filled", "justified", "missing", "not required"]
    edits: list[PlanEdit]
    note: str


class PlanSection(BaseModel):
    section: str
    owner_role: str
    required: int
    done: int
    fields: list[PlanField]


class PlanSections(BaseModel):
    group_id: str
    percent: int
    sections: list[PlanSection]


class DataGapRequest(BaseModel):
    field_id: str
    justification: str
    qualitative_risk: str
    user: str


class SensitivityChange(BaseModel):
    driver: str
    description: str
    score: str
    score_before: str
    score_after: str
    final_before: str
    final_after: str
    near: bool
    changes_final: bool


class SiteDependency(BaseModel):
    group_id: str
    final_class: str
    step_code: str
    material: str
    volume_share_pct: float | None
    alternatives: list[str]
    single_point: bool


class SiteDependencies(BaseModel):
    site_id: str
    name: str
    city: str
    country: str
    groups: list[str]
    single_point_groups: list[str]
    high_single_point_groups: list[str]
    dependencies: list[SiteDependency]


class StockWarning(BaseModel):
    group_id: str
    inn: str
    final_class: str
    on_hand_units: int
    monthly_demand_units: int
    cover_months: float
    target_months: float
    level: Literal["red", "amber", "ok"]
    seasonal_cover_months: float | None
    seasonal_factors: dict[str, float]


class TenderContract(BaseModel):
    group_id: str
    country: str
    customer_id: str
    customer_name: str
    share_of_country_volume_pct: float
    contract_end: date | None
    penalty_clause: bool
    stock_obligation_months: float
    cover_months: float | None
    meets_stock_obligation: bool | None
    renews_within_12_months: bool


class EarlyWarning(BaseModel):
    stock: list[StockWarning]
    tenders: list[TenderContract]


class RecoveryOption(BaseModel):
    kind: str
    site_id: str
    name: str
    country: str
    step_code: str
    material: str
    activation_days: int | None
    source: str


class PastMitigation(BaseModel):
    code: str
    events: list[str]
    average_duration_days: float | None


class Recovery(BaseModel):
    group_id: str
    options: list[RecoveryOption]
    past_mitigations: list[PastMitigation]


class CountryProduct(BaseModel):
    group_id: str
    inn: str
    form: str
    in_scope: bool
    final_class: str
    legal_status: str
    local_share_pct: float | None
    local_share_above_threshold: bool
    national_lists: list[str]
    cover_months: float | None


class CountryShortage(BaseModel):
    event_id: str
    group_id: str
    start_date: date | None
    end_date: date | None
    status: str
    authority: str
    notified_on: date | None
    open: bool


class CountryView(BaseModel):
    country: str
    in_eu: bool
    in_scope_area: bool
    products: list[CountryProduct]
    national_lists: list[dict[str, Any]]
    tenders: list[TenderContract]
    shortages: list[CountryShortage]


class ProcedureCitation(BaseModel):
    group_id: str
    measure_code: str


class ProcedureOut(BaseModel):
    procedure_id: str
    title: str
    doc_ref: str
    version: str
    scope: str
    cited_by: list[ProcedureCitation]
    last_changed: datetime | None = None
    last_changed_by: str | None = None


class NewVersionRequest(BaseModel):
    user: str
    doc_ref: str | None = None  # default: the current reference with the version number raised by one


class NewVersionResponse(BaseModel):
    old_doc_ref: str
    new_doc_ref: str
    groups_to_review: list[str]
    cleared_signoffs: list[dict[str, Any]]


class SavePlanRequest(BaseModel):
    group_ids: list[str]
    reason: Literal["request", "review", "change", "other"] = "review"
    user: str


class PlanVersion(BaseModel):
    id: int
    group_ids: list[str]
    created_at: datetime
    user: str
    reason: str
    as_of: date


class PlanDifference(BaseModel):
    group_id: str
    area: str
    item: str
    before: str
    after: str


class CalendarEntry(BaseModel):
    group_id: str
    inn: str
    final_class: str
    last_plan_id: int | None
    last_plan_on: date | None
    next_review: date | None
    status: str
    changes: int


class NewRequest(BaseModel):
    authority: str
    country: str
    group_ids: list[str]
    user: str
    received_at: datetime | None = None  # default: now


class ChecklistItem(BaseModel):
    group_id: str
    kind: Literal["blocker", "review", "sign-off"]
    text: str
    owner_role: str
    blocking: bool


class RequestOut(BaseModel):
    id: int
    authority: str
    country: str
    group_ids: list[str]
    received_at: datetime
    deadline: datetime
    hours_left: float
    status: Literal["open", "overdue", "submitted", "submitted late"]
    logged_by: str
    submitted_at: datetime | None
    submitted_by: str | None
    plan_version_id: int | None
    blockers: int
    todos: int
    checklist: list[ChecklistItem]


class ChecklistStep(BaseModel):
    step: str
    status: Literal["done", "to do", "not needed"]
    detail: str
    link: str


class SearchHit(BaseModel):
    kind: str
    id: str
    label: str
    detail: str
    link: str


class Task(BaseModel):
    priority: Literal["urgent", "soon", "to do"]
    kind: str
    group_id: str
    title: str
    detail: str
    owner_role: str
    link: str


class TaskList(BaseModel):
    roles: list[str]
    tasks: list[Task]


class SubmitRequest(BaseModel):
    user: str


class UnionListVersion(BaseModel):
    id: int
    reference: str
    title: str
    published_on: date | None
    entries: int
    uploaded_at: datetime
    uploaded_by: str
    active: bool


class UnionListChanges(BaseModel):
    added: list[str]
    removed: list[str]
    routes_changed: list[dict[str, Any]]


class GroupImpact(BaseModel):
    group_id: str
    inn: str
    pi1_before: str
    pi1_after: str
    final_before: str
    final_after: str


class UnionListImpact(BaseModel):
    changes: UnionListChanges
    groups: list[GroupImpact]
    triggers: list[Trigger]


class BatchRequest(BaseModel):
    group_ids: list[str] = Field(default_factory=list)  # empty: use the filters below
    country: str | None = None
    final_class: Literal["HIGH", "MEDIUM", "LOW"] | None = None


class ChainLink(BaseModel):
    step_code: str
    material: str
    site_id: str
    volume_share_pct: float = 0
    approval_status: Literal["approved", "submitted"] = "approved"
    active: bool = True
    activation_time_days: int | None = None


class ChainKeyInput(BaseModel):
    material: str
    input_type: str
    supplier_site_id: str
    single_source: bool = False


class ChainVulnerability(BaseModel):
    vulnerability_id: str
    site_id: str
    step_code: str
    type: str
    description: str = ""
    identified_on: str | None = None
    mitigation: str = ""
    status: Literal["open", "mitigated"] = "open"


class ChainSite(BaseModel):
    site_id: str
    name: str
    city: str = ""
    country: str = ""
    role: str = ""
    relationship: str = ""
    gmp_status: str = ""


class Chain(BaseModel):
    group_id: str
    links: list[ChainLink]
    key_inputs: list[ChainKeyInput] = Field(default_factory=list)
    vulnerabilities: list[ChainVulnerability] = Field(default_factory=list)
    new_sites: list[ChainSite] = Field(default_factory=list)


class ChainScores(BaseModel):
    sc_c1: bool
    sc_c2: bool
    sc_c3: bool
    sc_c4: bool
    limited: bool
    structural: bool
    notification_count: int
    needs_review: bool
    sc_level: str
    pi3: str
    final_class: str
    reasons: list[str]
    sc_reason: str


class SiteAvailability(BaseModel):
    step_code: str
    material: str
    site_id: str
    kind: str  # registered switched off, submitted for approval, new site
    months: float
    available_from: date
    basis: str


class ChainEvaluation(BaseModel):
    group_id: str
    before: ChainScores
    after: ChainScores
    errors: list[str]
    warnings: list[str]
    single_points: list[dict[str, str]]
    map: SupplyMap
    changes: list[str]
    step_totals: list[dict[str, Any]]
    timeline: list["SiteAvailability"] = []


class CatalogSite(BaseModel):
    site_id: str
    name: str
    city: str
    country: str


class CatalogStep(BaseModel):
    code: str
    name: str


class Catalog(BaseModel):
    sites: list[CatalogSite]
    steps: list[CatalogStep]
    vulnerability_types: list[str]
    input_types: list[str]


class ConstructorStart(BaseModel):
    chain: Chain
    catalog: Catalog
    evaluation: ChainEvaluation


class EvaluateRequest(BaseModel):
    chain: Chain


class RebalanceRequest(BaseModel):
    chain: Chain
    step_code: str
    material: str
    mode: Literal["proportional", "even"] = "proportional"


class ChainWhatIfRequest(BaseModel):
    chain: Chain
    site_ids: list[str]
    months: float = Field(gt=0, le=60)


class SaveDraftRequest(BaseModel):
    name: str
    chain: Chain
    user: str


class ChainDraft(BaseModel):
    id: int
    group_id: str
    name: str
    chain: Chain
    saved_by: str
    saved_at: datetime
    applied_at: datetime | None


class ApplyChainRequest(BaseModel):
    chain: Chain
    user: str
    draft_id: int | None = None


class ApplyChainResponse(BaseModel):
    changes: list[str]
    cleared_signoffs: list[dict[str, Any]]


class ComparedGroup(BaseModel):
    group: str
    inn: str
    in_a: bool
    in_b: bool
    a_in_scope: bool | None
    a_patient_impact: str | None
    a_supply_risk: str | None
    a_final_class: str | None
    b_in_scope: bool | None
    b_patient_impact: str | None
    b_supply_risk: str | None
    b_final_class: str | None
    class_changed: bool
    differences: int


class Comparison(BaseModel):
    a: Dataset
    b: Dataset
    as_of: date
    groups: list[ComparedGroup]
    differences: list[PlanDifference]


# ---- supplier confirmations (step 40) -------------------------------------------------------------


class OpenRequestOut(BaseModel):
    id: int
    due_on: date
    reminders_sent: int
    link: str


class SupplierSiteOut(BaseModel):
    site_id: str
    name: str
    country: str
    relationship: str
    contact_name: str
    contact_email: str
    last_confirmed: date | None
    next_due: date | None
    status: str  # no contact, never confirmed, waiting for answer, overdue, due, confirmed
    open_request: OpenRequestOut | None
    open_proposals: int = 0  # changes from this supplier's answers waiting for review


class SupplierOverview(BaseModel):
    enabled: bool
    sending_enabled: bool  # a mail server is configured; otherwise e-mails stay in the outbox
    settings: dict[str, int]
    sites: list[SupplierSiteOut]
    open_proposals: int


class ProgrammeRequest(BaseModel):
    enabled: bool
    user: str


class SentRequest(BaseModel):
    id: int
    due_on: date
    link: str


class SupplierProposal(BaseModel):
    id: int
    request_id: int
    site_id: str
    answered_by: str
    answered_at: datetime | None
    kind: str
    table_name: str
    row_key: str
    field: str
    old_value: str
    new_value: str
    label: str
    status: str
    decided_by: str
    decided_at: datetime | None
    problem: str


class ProposalDecision(BaseModel):
    accept: bool
    user: str


class OutboxMessage(BaseModel):
    id: int
    created_at: datetime
    to_name: str
    to_address: str
    subject: str
    body: str
    kind: str
    request_id: int | None
    delivery: str


class FormSite(BaseModel):
    site_id: str
    name: str
    city: str
    country: str
    gmp_status: str


class FormMaterial(BaseModel):
    row_key: str
    group_id: str
    product: str
    step_code: str
    step: str
    material: str
    active: str
    activation_time_days: str


class FormKeyInput(BaseModel):
    group_id: str
    material: str
    input_type: str


class FormIssue(BaseModel):
    vulnerability_id: str
    type: str
    description: str
    mitigation: str
    status: str


class FormContact(BaseModel):
    name: str
    email: str
    phone: str


class FormDocument(BaseModel):
    row_key: str
    doc_type: str
    reference: str
    issued_on: str
    valid_until: str


class FormSubTier(BaseModel):
    row_key: str
    material: str
    input: str
    input_type: str
    source_name: str
    source_city: str
    source_country: str
    single_source: str  # Y or N


class SupplierFormOut(BaseModel):
    status: str  # open, answered, expired
    company: str
    due_on: date
    answered_at: datetime | None
    site: FormSite
    materials: list[FormMaterial]
    key_inputs: list[FormKeyInput]
    issues: list[FormIssue]
    contact: FormContact
    vulnerability_types: list[str]
    root_causes: list[str]
    sub_tier: list["FormSubTier"] = []
    sub_tier_materials: list[str] = []
    input_types: list[str] = []
    documents: list["FormDocument"] = []
    doc_types: list[str] = []


class MaterialAnswer(BaseModel):
    active: str
    activation_time_days: str = ""


class IssueAnswer(BaseModel):
    status: str
    mitigation: str = ""


class NewIssue(BaseModel):
    description: str = ""
    type: str = "V-OTHER"
    step_code: str = ""


class Interruption(BaseModel):
    from_: str = Field("", alias="from")
    to: str = ""
    root_cause_code: str = "Other"
    note: str = ""

    model_config = {"populate_by_name": True}


class SubTierAnswer(BaseModel):
    input_type: str = ""
    source_city: str = ""
    source_country: str = ""
    single_source: str = ""
    remove: bool = False


class NewSubTier(BaseModel):
    material: str = ""
    input: str = ""
    input_type: str = "other"
    source_name: str = ""
    source_city: str = ""
    source_country: str = ""
    single_source: str = "N"


class NewDocument(BaseModel):
    doc_type: str = ""
    reference: str = ""
    issued_on: str = ""
    valid_until: str = ""
    issued_by: str = ""
    file_name: str = ""
    file_base64: str = ""  # the file's content, base64-encoded; optional


class AnswerBody(BaseModel):
    site: dict[str, str] = {}
    materials: dict[str, MaterialAnswer] = {}
    issues: dict[str, IssueAnswer] = {}
    new_issue: NewIssue | None = None
    interruption: Interruption | None = None
    contact: dict[str, str] = {}
    sub_tier: dict[str, SubTierAnswer] = {}
    new_sub_tier: list[NewSubTier] = []
    new_documents: list[NewDocument] = []


class SupplierAnswer(BaseModel):
    answered_by: str
    answer: AnswerBody


class SupplierAnswerResult(BaseModel):
    proposals: int
    status: str


# ---- suppliers' own sources (step 44) ----------------------------------------------------------


class SubTierFinding(BaseModel):
    group_id: str
    final_class: str
    step_code: str
    material: str
    input: str
    source: str
    country: str
    kind: str  # hidden single source, shared source
    sites_using: list[str]
    sites_total: int


class SubSupplierOut(BaseModel):
    source: str
    country: str
    inputs: list[str]
    via_sites: list[str]
    groups: list[str]
    high_groups: list[str]


class SubTierCoverage(BaseModel):
    group_id: str
    sites_external: int
    sites_mapped: int
    unmapped: list[str]


class SubTierView(BaseModel):
    findings: list[SubTierFinding]
    sub_suppliers: list[SubSupplierOut]
    coverage: list[SubTierCoverage]


# ---- stock projection and stress test (step 46) ----------------------------------------------


class ProjectionMonth(BaseModel):
    month: str
    start_units: int
    receipts: int
    demand: int
    end_units: int
    short_units: int
    cover_months: float | None
    below_target: bool


class ProjectionOut(BaseModel):
    group_id: str
    on_hand: int
    monthly_demand: int
    target_months: float
    months: list[ProjectionMonth]
    first_below_target: str | None
    first_stockout: str | None
    short_units: int


class ExposureOut(BaseModel):
    site_id: str
    group_id: str
    final_class: str
    lost_share_pct: float
    survive_months: float | None
    recover_months: float
    recovery_route: str
    gap_months: float
    short_units: int


class SiteStressOut(BaseModel):
    site_id: str
    name: str
    country: str
    groups: int
    groups_short: list[str]
    high_short: list[str]
    worst_gap_months: float
    short_units: int


class StressTestOut(BaseModel):
    sites: list[SiteStressOut]
    exposures: list[ExposureOut]
    horizon_months: int


# ---- import inbox (step 47) --------------------------------------------------------------------


class ImportTemplates(BaseModel):
    templates: dict[str, dict[str, Any]]
    lookups: dict[str, str]


class ImportProfileOut(BaseModel):
    id: int
    name: str
    table: str
    file_prefix: str = ""
    mode: str = "update"  # update: add and change rows; mirror: also remove rows the file no longer has
    mapping: dict[str, dict[str, str]]
    created_by: str


class ImportProfileIn(BaseModel):
    name: str = ""
    user: str
    template: str = ""
    profile: dict[str, Any] | None = None


class ImportUpload(BaseModel):
    profile_id: int
    file_name: str
    text: str


class ImportEntry(BaseModel):
    line: str
    key: str
    action: str  # add, change, same, remove, problem
    values: dict[str, str]
    changes: list[dict[str, str]]
    problem: str


class ImportBatchOut(BaseModel):
    id: int
    profile_id: int
    profile_name: str
    table: str
    file_name: str
    received_at: datetime
    received_via: str
    status: str
    decided_by: str
    decided_at: datetime | None
    summary: str
    problems: list[str]
    counts: dict[str, int]
    entries: list[ImportEntry]


# ---- risk events (step 48) ----------------------------------------------------------------------


class EventImpactOut(BaseModel):
    group_id: str
    final_class: str
    site_id: str
    lost_share_pct: float
    survive_months: float | None
    back_after_months: float
    how_back: str
    gap_months: float
    short_units: int


class EventViewOut(BaseModel):
    event_id: str
    title: str
    kind: str
    severity: str
    status: str
    starts_on: date | None
    expected_end: date | None
    months: float
    matched_by: str
    sites: list[str]
    impacts: list[EventImpactOut]
    expected_shortage: bool


# ---- supplier documents (step 49) --------------------------------------------------------------


class RequirementOut(BaseModel):
    doc_type: str
    status: str  # valid, expiring, expired, missing
    reference: str
    valid_until: date | None


class SiteDocumentsOut(BaseModel):
    site_id: str
    name: str
    relationship: str
    worst: str
    requirements: list[RequirementOut]


class DocumentOut(BaseModel):
    row_key: str
    site_id: str
    doc_type: str
    reference: str
    issued_on: date | None
    valid_until: date | None
    issued_by: str
    has_file: bool


class SupplierDocumentsOut(BaseModel):
    sites: list[SiteDocumentsOut]
    documents: list[DocumentOut]
    expiring_within_days: int


class DocumentUpload(NewDocument):
    site_id: str
    user: str


# ---- alerts and watchlists (step 50) -----------------------------------------------------------


class WatcherIn(BaseModel):
    name: str
    email: str
    user: str
    role: str = ""  # their sign-offs plus tasks for anyone; empty = every role
    products: list[str] = []
    kinds: list[str] = []
    min_priority: Literal["urgent", "soon", "to do"] = "soon"
    frequency: Literal["daily", "weekly"] = "daily"


class WatcherOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    products: list[str]
    kinds: list[str]
    min_priority: str
    frequency: str
    last_sent_at: datetime | None
    created_by: str


class DigestPreview(BaseModel):
    new: list[Task]
    matching: int
    due: bool


class AlertRun(BaseModel):
    user: str = ""
    watcher_id: int | None = None  # send this person's digest now; without it, all that are due


# ---- trends (step 51) ------------------------------------------------------------------------------


class MonthKpiOut(BaseModel):
    month: str
    ordered: int
    delivered: int
    on_time: int
    backorders: int
    fill_rate_pct: float | None
    otif_pct: float | None


class GroupKpiOut(BaseModel):
    group_id: str
    inn: str
    fill_rate_last3: float | None
    fill_rate_prev3: float | None
    otif_last3: float | None
    backorders_last3: int


class ClassMonthOut(BaseModel):
    month: str
    counts: dict[str, int]


class TrendsOut(BaseModel):
    delivery_months: list[MonthKpiOut]
    delivery_groups: list[GroupKpiOut]
    class_months: list[ClassMonthOut]
    class_changes: list[dict[str, str]]


# ---- people, roles and oversight (step 52) --------------------------------------------------------


class RoleOut(BaseModel):
    role: str
    text: str


class PersonOut(BaseModel):
    id: int
    name: str
    email: str
    roles: list[str]
    active: bool


class PersonIn(BaseModel):
    name: str
    email: str = ""
    roles: list[str]
    user: str


class MeOut(BaseModel):
    name: str
    roles: list[str]
    signed_in: bool


class OversightOut(BaseModel):
    last_by: str
    last_on: date | None
    due: bool
    every_months: int
    products_in_scope: int
    classes: dict[str, int]
    open_reviews: int
    plans_to_review: int
    exports_blocked: int
    urgent_tasks: int
    shortages_12_months: int


# ---- crisis actions and deadlines (step 53) ------------------------------------------------------


class CrisisActionIn(BaseModel):
    action_id: str = ""
    name: str
    action_type: str
    legal_basis: str
    reference: str
    launched_on: date
    reporting_start_month: str = ""
    product_group_ids: list[str] = []
    atc_codes: list[str] = []
    routes: str = ""
    rehearsal: bool = False
    user: str


class CrisisDeadlineIn(BaseModel):
    deadline_id: str = ""
    what: str
    due_local: str  # Brussels time, YYYY-MM-DDTHH:MM
    repeat_days: int | None = None
    source_reference: str
    owner_role: str = "SPP coordinator"
    user: str


class CrisisSubmitIn(BaseModel):
    what_sent: str
    user: str


class CrisisSubmissionOut(BaseModel):
    submitted_utc: datetime
    submitted_local: str
    submitted_by: str
    what_sent: str
    for_due_utc: datetime
    for_due_local: str
    on_time: bool


class CrisisDeadlineOut(BaseModel):
    action_id: str
    deadline_id: str
    what: str
    due_utc: datetime
    due_local: str
    fixed: bool
    source: str
    owner_role: str
    repeat_days: int | None
    status: str
    hours_left: float
    submissions: list[CrisisSubmissionOut]


class CrisisImmediate(BaseModel):
    group_id: str
    why: str


class CrisisActionOut(BaseModel):
    action_id: str
    name: str
    action_type: str
    legal_basis: str
    reference: str
    launched_on: date | None
    active: bool
    rehearsal: bool
    groups: list[str]
    forecast_months: list[str]
    deadlines: list[CrisisDeadlineOut]
    needs_review: bool
    review_reason: str
    immediate: list[CrisisImmediate]


class CrisisProduct(BaseModel):
    group_id: str
    inn: str
    final_class: str | None
    actions: list[str]
    missing: list[str]


class CrisisBoard(BaseModel):
    now_local: str
    actions: list[CrisisActionOut]
    products: list[CrisisProduct]


# ---- notification assistant (step 54) -----------------------------------------------------------


class ClockOut(BaseModel):
    months: int
    source: str
    regime: str
    warning: str


class MarketActionOut(BaseModel):
    market_action_id: str
    product_id: str
    group_id: str
    trade_name: str
    country: str
    authority: str
    kind: str
    effective_on: date | None
    notify_by: date | None
    clock: ClockOut
    status: str
    days_left: int | None
    before_notifying: list[str]


class MissingAuthority(BaseModel):
    country: str
    authority: str


class EventGapOut(BaseModel):
    event_id: str
    group_id: str
    status: str
    start_date: date | None
    missing: list[MissingAuthority]
    notified: list[str]
    crisis: bool


class FollowUpOut(BaseModel):
    event_id: str
    group_id: str
    kind: str
    text: str


class NationalRuleOut(BaseModel):
    country: str
    authority: str
    portal: str
    notice_months: float | None
    legal_source: str
    verified_by: str
    verified_on: date | None
    national_period_used: bool
    warning: str


class EventChoice(BaseModel):
    event_id: str
    group_id: str
    status: str


class NotificationsOut(BaseModel):
    regime: str
    regime_source: str
    new_regulation_applies_from: str
    market_actions: list[MarketActionOut]
    gaps: list[EventGapOut]
    follow_ups: list[FollowUpOut]
    stock_checks: list[str]
    national_rules: list[NationalRuleOut]
    events: list[EventChoice]


class DraftIn(BaseModel):
    event_id: str
    country: str
    not_yet_known: list[str] = []
    alternatives: str = ""


class DraftFieldOut(BaseModel):
    label: str
    value: str
    minimum: bool
    source: str


class DraftOut(BaseModel):
    event_id: str
    group_id: str
    country: str
    authority: str
    fields: list[DraftFieldOut]
    missing_minimum: list[str]
    ready: bool


class RecordNotificationIn(BaseModel):
    event_id: str
    country: str
    authority: str
    notified_on: date
    authority_reference: str = ""
    user: str


class MarketActionNotifiedIn(BaseModel):
    notified_on: date
    authority_reference: str = ""
    user: str
