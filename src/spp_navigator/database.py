"""Saving datasets, sign-offs and change history in a database (PLAN.md step 7). Data layer.

SQLite through SQLAlchemy; pass a PostgreSQL URL to connect() to switch databases.

Design: every CSV row is stored as text in one generic 'records' table, keyed by its natural
identifier (KEY_COLUMNS). Reading builds a Dataset with the same loader as CSV files, so types and
data checks stay in one place and a new CSV column needs no database change. Sign-offs and the
change history have their own tables.
"""

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    delete,
    func,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool

from .loaders import (
    LINE_PROBLEM,
    NOT_DATA,
    TABLE_COLUMNS,
    Dataset,
    convert_value,
    dataset_from_raw,
    read_csv_text,
    type_name,
)

# The columns that identify a row in each table. Tables not listed use the row position.
KEY_COLUMNS = {
    "product_groups": ("product_group_id",),
    "products": ("product_id",),
    "pack_sizes": ("product_id", "country", "pack_size", "unit"),
    "legal_entities": ("entity_id",),
    "sites": ("site_id",),
    "site_aliases": ("alias",),
    "supplier_contacts": ("site_id",),
    "supplier_documents": ("site_id", "doc_type", "reference"),
    "supply_plan": ("product_group_id", "month", "kind"),
    "risk_events": ("event_id",),
    "crisis_actions": ("action_id",),
    "market_actions": ("market_action_id",),
    "national_notification_rules": ("country",),
    "crisis_deadlines": ("action_id", "deadline_id"),
    "crisis_submissions": ("action_id", "deadline_id", "submitted_utc"),
    "deliveries": ("product_group_id", "country", "month"),
    "sub_tier_sources": ("site_id", "material", "input", "source_name"),
    "supply_links": ("product_group_id", "step_code", "material", "site_id"),
    "key_inputs": ("product_group_id", "material", "supplier_site_id"),
    "vulnerabilities": ("vulnerability_id",),
    "shortage_events": ("event_id",),
    "shortage_notifications": ("notification_id",),
    "market_volumes": ("product_group_id", "country", "month"),
    "management_measures": ("product_group_id", "measure_code"),
    "procedures": ("procedure_id",),
    "crisis_list_info": ("product_group_id",),
    "data_gaps": ("product_group_id", "field_id"),
    "customers": ("customer_id",),
    "sales_channels": ("product_group_id", "country", "customer_id"),
    "stock_positions": ("product_group_id", "location_site_id"),
    "erp_material_map": ("erp_material",),
    "national_critical_lists": ("list_name", "atc"),
}
SIGNOFF_TABLE = "signoffs"  # stored in its own table, not as records

# Rows other rows point to: (table, column) pairs that must not be left pointing at nothing when a
# row is deleted. A product group is referred to by every table with a product_group_id column.
REFERENCES = {
    "product_groups": [
        (t, "product_group_id")
        for t, cols in TABLE_COLUMNS.items()
        if "product_group_id" in cols and t not in ("product_groups", SIGNOFF_TABLE)
    ],
    "products": [("pack_sizes", "product_id"), ("market_actions", "product_id")],
    "sites": [
        ("supply_links", "site_id"),
        ("key_inputs", "supplier_site_id"),
        ("site_aliases", "site_id"),
        ("stock_positions", "location_site_id"),
        ("supplier_contacts", "site_id"),
        ("supplier_documents", "site_id"),
        ("sub_tier_sources", "site_id"),
    ],
    "legal_entities": [("products", "mah_entity_id")],
    "procedures": [("management_measures", "procedure_id")],
    "customers": [("sales_channels", "customer_id")],
    "shortage_events": [("shortage_notifications", "event_id")],
    "crisis_actions": [("crisis_deadlines", "action_id"), ("crisis_submissions", "action_id")],
}


class Base(DeclarativeBase):
    pass


class DatasetRecord(Base):
    __tablename__ = "datasets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime)
    imported_by: Mapped[str] = mapped_column(String(200))


class Record(Base):
    __tablename__ = "records"
    __table_args__ = (UniqueConstraint("dataset_id", "table_name", "row_key"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    table_name: Mapped[str] = mapped_column(String(100), index=True)
    row_key: Mapped[str] = mapped_column(String(500))
    position: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)  # {column: text value}, exactly as in the CSV


class SignOffRecord(Base):
    __tablename__ = "signoffs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    product_group_id: Mapped[str] = mapped_column(String(50))
    section: Mapped[str] = mapped_column(String(100))
    owner_role: Mapped[str] = mapped_column(String(100))
    user: Mapped[str] = mapped_column(String(200))
    signed_at: Mapped[date] = mapped_column(Date)


class ChangeRecord(Base):
    __tablename__ = "changes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    user: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(String(50))  # import, edit, sign_off, signoff_cleared
    table_name: Mapped[str] = mapped_column(String(100), default="")
    row_key: Mapped[str] = mapped_column(String(500), default="")
    field: Mapped[str] = mapped_column(String(100), default="")
    old_value: Mapped[str] = mapped_column(Text, default="")
    new_value: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[str] = mapped_column(Text, default="")


class ReviewDecisionRecord(Base):
    """A reviewer's decision on a 'needs review' case (Q2). Every decision is kept; the latest counts."""

    __tablename__ = "review_decisions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    product_group_id: Mapped[str] = mapped_column(String(50))
    computed_level: Mapped[str] = mapped_column(String(10))
    fingerprint: Mapped[str] = mapped_column(String(200))  # the computed inputs the decision was made on
    decided_level: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(Text)
    user: Mapped[str] = mapped_column(String(200))
    decided_at: Mapped[datetime] = mapped_column(DateTime)


class PlanVersionRecord(Base):
    """An exported plan, kept with the inputs behind it (step 21)."""

    __tablename__ = "plan_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    group_ids: Mapped[str] = mapped_column(String(500))  # comma-separated
    created_at: Mapped[datetime] = mapped_column(DateTime)
    user: Mapped[str] = mapped_column(String(200))
    reason: Mapped[str] = mapped_column(String(200))  # request, review, change, other
    as_of: Mapped[date] = mapped_column(Date)
    snapshot: Mapped[dict] = mapped_column(JSON)
    pdf: Mapped[bytes] = mapped_column(LargeBinary)
    docx: Mapped[bytes] = mapped_column(LargeBinary)


class RequestRecord(Base):
    """An authority's request for an SPP (R-G-2) and what happened to it (step 22)."""

    __tablename__ = "requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    authority: Mapped[str] = mapped_column(String(200))
    country: Mapped[str] = mapped_column(String(10))
    group_ids: Mapped[str] = mapped_column(String(500))
    received_at: Mapped[datetime] = mapped_column(DateTime)
    logged_by: Mapped[str] = mapped_column(String(200))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    submitted_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    plan_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class UnionListRecord(Base):
    """An uploaded version of EMA's Union list (R-REF-1, step 23). At most one is active."""

    __tablename__ = "union_lists"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(300))
    published_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    entries: Mapped[int] = mapped_column(Integer)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)
    uploaded_by: Mapped[str] = mapped_column(String(200))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    active: Mapped[bool] = mapped_column(default=False)


class ChainDraftRecord(Base):
    """A named draft of one product's supply chain (step 27). Kept until deleted; applied drafts stay."""

    __tablename__ = "chain_drafts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    group_id: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    chain: Mapped[dict] = mapped_column(JSON)
    saved_by: Mapped[str] = mapped_column(String(200))
    saved_at: Mapped[datetime] = mapped_column(DateTime)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SupplierProgrammeRecord(Base):
    """Whether automatic supplier confirmation requests are on for a dataset (step 40)."""

    __tablename__ = "supplier_programmes"
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False)
    changed_by: Mapped[str] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime)


class SupplierRequestRecord(Base):
    """One request to a supplier to confirm its data, reached through a personal link (step 40)."""

    __tablename__ = "supplier_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    site_id: Mapped[str] = mapped_column(String(50))
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    created_by: Mapped[str] = mapped_column(String(200))
    due_on: Mapped[date] = mapped_column(Date)
    contact_name: Mapped[str] = mapped_column(String(200))
    contact_email: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20))  # open, answered, expired
    reminders_sent: Mapped[int] = mapped_column(Integer, default=0)
    last_reminder_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    answered_by: Mapped[str] = mapped_column(String(200), default="")
    answer: Mapped[dict] = mapped_column(JSON, default=dict)


class SupplierProposalRecord(Base):
    """A change proposed by a supplier's answer, waiting for a person at the company (step 40)."""

    __tablename__ = "supplier_proposals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    request_id: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(20))  # edit, add_row, signal
    table_name: Mapped[str] = mapped_column(String(100))
    row_key: Mapped[str] = mapped_column(String(500))
    field: Mapped[str] = mapped_column(String(100), default="")
    old_value: Mapped[str] = mapped_column(Text, default="")
    new_value: Mapped[str] = mapped_column(Text, default="")
    row: Mapped[dict] = mapped_column(JSON, default=dict)
    label: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")  # open, accepted, rejected
    decided_by: Mapped[str] = mapped_column(String(200), default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    problem: Mapped[str] = mapped_column(Text, default="")  # why accepting failed, if it did


class OutboxRecord(Base):
    """Every e-mail the tool wrote, and whether it was delivered (step 40)."""

    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    to_name: Mapped[str] = mapped_column(String(200))
    to_address: Mapped[str] = mapped_column(String(300))
    subject: Mapped[str] = mapped_column(String(500))
    body: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(20))  # request, reminder
    request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    delivery: Mapped[str] = mapped_column(String(300))  # "kept in outbox" or what the mail server said


class ImportProfileRecord(Base):
    """How a regular export from another system maps onto a table (step 47)."""

    __tablename__ = "import_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    profile: Mapped[dict] = mapped_column(JSON)  # table, file_prefix, mode, mapping
    created_by: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime)


class ImportBatchRecord(Base):
    """One received export file, waiting for approval, applied or discarded (step 47)."""

    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[int] = mapped_column(Integer)
    file_name: Mapped[str] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime)
    received_via: Mapped[str] = mapped_column(String(50))  # upload, folder
    status: Mapped[str] = mapped_column(String(20))  # pending, applied, discarded
    decided_by: Mapped[str] = mapped_column(String(200), default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")


class DocumentFileRecord(Base):
    """The file behind a supplier document row (step 49), e.g. a scanned certificate."""

    __tablename__ = "document_files"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    row_key: Mapped[str] = mapped_column(String(500), index=True)  # supplier_documents row it belongs to
    file_name: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    uploaded_by: Mapped[str] = mapped_column(String(200))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)


class WatcherRecord(Base):
    """A person's watchlist for alert digests (step 50)."""

    __tablename__ = "watchers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(300))
    settings: Mapped[dict] = mapped_column(JSON)  # role, products, kinds, min_priority, frequency
    seen: Mapped[list] = mapped_column(JSON, default=list)  # task keys already reported
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(200))


class PersonRecord(Base):
    """A person who may sign in to a dataset (company), with their roles (step 52)."""

    __tablename__ = "people"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(300))
    roles: Mapped[list] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(default=True)


@dataclass
class EditResult:
    old_value: str
    new_value: str
    cleared_signoffs: list[dict]  # sign-offs removed because their section's data changed


# ---- connecting and importing -----------------------------------------------------------------


def connect(url: str = "sqlite:///spp_navigator.sqlite") -> Engine:
    """Open (and create if needed) the database. Use 'sqlite://' for a throwaway in-memory one."""
    if url in ("sqlite://", "sqlite:///:memory:"):
        # One shared connection, so every thread (the web app uses several) sees the same in-memory data.
        engine = create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    else:
        engine = create_engine(url)
    Base.metadata.create_all(engine)
    return engine


def import_csv_folder(engine: Engine, name: str, folder: str | Path, user: str) -> int:
    """Import every CSV of a dataset folder (except the answer key) as a new dataset. Returns its id."""
    files = {p.name: p.read_text(encoding="utf-8-sig") for p in sorted(Path(folder).glob("*.csv"))}
    return import_csv_texts(engine, name, files, user)


def import_csv_texts(engine: Engine, name: str, files: dict[str, str], user: str) -> int:
    """Import CSV files given as {file name: text} as a new dataset named name. Returns its id."""
    now = datetime.now()
    with Session(engine) as s, s.begin():
        if s.scalar(select(DatasetRecord).where(DatasetRecord.name == name)):
            raise ValueError(f"A dataset named '{name}' already exists")
        dataset = DatasetRecord(name=name, imported_at=now, imported_by=user)
        s.add(dataset)
        s.flush()
        counts = []
        for file_name, text in sorted(files.items()):
            table = Path(file_name).stem
            if not file_name.lower().endswith(".csv") or table in NOT_DATA:
                continue
            rows = read_csv_text(text)
            counts.append(f"{table}: {len(rows)}")
            if table == SIGNOFF_TABLE:
                for r in rows:
                    s.add(
                        SignOffRecord(
                            dataset_id=dataset.id,
                            product_group_id=r["product_group_id"],
                            section=r["section"],
                            owner_role=r["owner_role"],
                            user=r["user"],
                            signed_at=date.fromisoformat(r["signed_at"]),
                        )
                    )
                continue
            seen: dict[str, int] = {}
            for position, r in enumerate(rows):
                key = _row_key(table, r, position)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > 1:  # duplicate identifier: keep both rows, the loader reports nothing lost
                    key = f"{key}#{seen[key]}"
                s.add(Record(dataset_id=dataset.id, table_name=table, row_key=key, position=position, data=r))
        s.add(
            ChangeRecord(
                dataset_id=dataset.id, changed_at=now, user=user, action="import", detail="; ".join(counts)
            )
        )
        return dataset.id


# ---- managing datasets (PLAN.md step 32) -------------------------------------------------------

# Everything stored per dataset, deleted with it. Union list versions are shared by all datasets.
_PER_DATASET = (
    Record,
    SignOffRecord,
    ChangeRecord,
    ReviewDecisionRecord,
    PlanVersionRecord,
    RequestRecord,
    ChainDraftRecord,
    SupplierProgrammeRecord,
    SupplierRequestRecord,
    SupplierProposalRecord,
    OutboxRecord,
    ImportProfileRecord,
    ImportBatchRecord,
    DocumentFileRecord,
    WatcherRecord,
    PersonRecord,
)


def rename_dataset(engine: Engine, dataset_id: int, name: str, user: str) -> None:
    """Give a dataset a new name (unique), logged."""
    name = name.strip()
    if not name:
        raise ValueError("Give the dataset a name")
    if not user.strip():
        raise ValueError("Say who is renaming the dataset")
    with Session(engine) as s, s.begin():
        dataset = s.get(DatasetRecord, dataset_id)
        if dataset is None:
            raise KeyError(f"Dataset {dataset_id} not found")
        if name == dataset.name:
            return
        if s.scalar(select(DatasetRecord).where(DatasetRecord.name == name)):
            raise ValueError(f"A dataset named '{name}' already exists")
        old, dataset.name = dataset.name, name
        s.add(ChangeRecord(dataset_id=dataset_id, changed_at=datetime.now(), user=user, action="rename",
                           old_value=old, new_value=name))  # fmt: skip


def copy_dataset(engine: Engine, dataset_id: int, name: str, user: str) -> int:
    """A new dataset with the same data, sign-offs and review decisions (for a scenario). Returns its id.

    The change history, stored plans, requests and supply chain drafts stay with the original.
    """
    with Session(engine) as s:
        if s.get(DatasetRecord, dataset_id) is None:
            raise KeyError(f"Dataset {dataset_id} not found")
    new_id = create_empty_dataset(engine, name, user)
    with Session(engine) as s, s.begin():
        source = s.get(DatasetRecord, dataset_id)
        for model in (Record, SignOffRecord, ReviewDecisionRecord):
            for item in s.scalars(select(model).where(model.dataset_id == dataset_id)):
                values = {c.name: getattr(item, c.name) for c in model.__table__.columns if c.name != "id"}
                s.add(model(**{**values, "dataset_id": new_id}))
        s.add(ChangeRecord(dataset_id=new_id, changed_at=datetime.now(), user=user, action="copy",
                           detail=f"copied from '{source.name}'"))  # fmt: skip
    return new_id


def delete_dataset(engine: Engine, dataset_id: int) -> None:
    """Delete a dataset and everything stored with it. Cannot be undone."""
    with Session(engine) as s, s.begin():
        dataset = s.get(DatasetRecord, dataset_id)
        if dataset is None:
            raise KeyError(f"Dataset {dataset_id} not found")
        for model in _PER_DATASET:
            s.execute(delete(model).where(model.dataset_id == dataset_id))
        s.delete(dataset)


def dataset_csv_files(engine: Engine, dataset_id: int) -> dict[str, str]:
    """The dataset as CSV files, {file name: text}, in the same layout as data/alpenrose.

    Every table is written, empty ones with their header only, so the files can be imported again.
    """
    import csv
    import io

    ds_raw: dict[str, list[dict]] = {t: [] for t in TABLE_COLUMNS}
    with Session(engine) as s:
        if s.get(DatasetRecord, dataset_id) is None:
            raise KeyError(f"Dataset {dataset_id} not found")
        for r in s.scalars(
            select(Record).where(Record.dataset_id == dataset_id).order_by(Record.table_name, Record.position)
        ):
            ds_raw.setdefault(r.table_name, []).append(r.data)
        ds_raw[SIGNOFF_TABLE] = [
            {
                "product_group_id": so.product_group_id,
                "section": so.section,
                "owner_role": so.owner_role,
                "user": so.user,
                "signed_at": so.signed_at.isoformat(),
            }  # fmt: skip
            for so in s.scalars(select(SignOffRecord).where(SignOffRecord.dataset_id == dataset_id))
        ]
    files = {}
    for table, rows in sorted(ds_raw.items()):
        columns = list(TABLE_COLUMNS.get(table) or (rows[0].keys() if rows else []))
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        files[f"{table}.csv"] = out.getvalue()
    return files


def list_datasets(engine: Engine) -> list[dict]:
    """Every stored dataset: id, name, when and by whom it was imported."""
    with Session(engine) as s:
        return [
            {"id": d.id, "name": d.name, "imported_at": d.imported_at, "imported_by": d.imported_by}
            for d in s.scalars(select(DatasetRecord).order_by(DatasetRecord.id))
        ]


def dataset_id_by_name(engine: Engine, name: str) -> int | None:
    with Session(engine) as s:
        return s.scalar(select(DatasetRecord.id).where(DatasetRecord.name == name))


def dataset_version(engine: Engine, dataset_id: int) -> int:
    """A number that grows with every change; use it to know when cached results are out of date."""
    with Session(engine) as s:
        return s.scalar(select(func.max(ChangeRecord.id)).where(ChangeRecord.dataset_id == dataset_id)) or 0


# ---- reading ----------------------------------------------------------------------------------


def load_from_db(engine: Engine, dataset_id: int) -> Dataset:
    """The stored dataset as a Dataset, converted and checked exactly like a CSV folder."""
    with Session(engine) as s:
        raw: dict[str, list[dict]] = {}
        records = s.scalars(
            select(Record).where(Record.dataset_id == dataset_id).order_by(Record.table_name, Record.position)
        )
        for r in records:
            raw.setdefault(r.table_name, []).append(dict(r.data))
        raw[SIGNOFF_TABLE] = [
            {
                "product_group_id": so.product_group_id,
                "section": so.section,
                "owner_role": so.owner_role,
                "user": so.user,
                "signed_at": so.signed_at.isoformat(),
            }
            for so in s.scalars(select(SignOffRecord).where(SignOffRecord.dataset_id == dataset_id))
        ]
    return dataset_from_raw(raw)


def rows_for_editing(engine: Engine, dataset_id: int, table: str, group_id: str | None = None) -> list[dict]:
    """Rows of one table as {'row_key': ..., **text values}, optionally only one product group's."""
    with Session(engine) as s:
        records = s.scalars(
            select(Record)
            .where(Record.dataset_id == dataset_id, Record.table_name == table)
            .order_by(Record.position)
        )
        rows = [{"row_key": r.row_key, **r.data} for r in records]
    if group_id and rows and "product_group_id" in rows[0]:
        rows = [r for r in rows if r["product_group_id"] == group_id]
    return rows


def stored_tables(engine: Engine, dataset_id: int) -> list[str]:
    with Session(engine) as s:
        return sorted(s.scalars(select(Record.table_name).where(Record.dataset_id == dataset_id).distinct()))


def change_history(engine: Engine, dataset_id: int, limit: int = 200) -> list[dict]:
    """The most recent changes first: who, what, when, and whether the change can be undone (step 35)."""
    with Session(engine) as s:
        undone = set(
            s.scalars(
                select(ChangeRecord.row_key).where(
                    ChangeRecord.dataset_id == dataset_id, ChangeRecord.action == "undo"
                )
            )
        )
        changes = s.scalars(
            select(ChangeRecord)
            .where(ChangeRecord.dataset_id == dataset_id)
            .order_by(ChangeRecord.id.desc())
            .limit(limit)
        )
        return [
            {
                "id": c.id,
                "when": c.changed_at,
                "user": c.user,
                "action": c.action,
                "table": c.table_name,
                "row": c.row_key,
                "field": c.field,
                "old": c.old_value,
                "new": c.new_value,
                "detail": c.detail,
                "undone": str(c.id) in undone,
                "can_undo": _undoable(c) and str(c.id) not in undone,
            }
            for c in changes
        ]


# ---- editing and signing off ------------------------------------------------------------------


def update_value(
    engine: Engine,
    dataset_id: int,
    table: str,
    row_key: str,
    field: str,
    new_value: str,
    user: str,
    cfg: dict,
    now: datetime | None = None,
) -> EditResult:
    """Change one value, log it, and clear the sign-offs of every section that uses this data.

    The value must be valid for its column (a number, a YYYY-MM-DD date or Y/N where required).
    Identifier columns cannot be edited: that would be a different row.
    """
    if not user.strip():
        raise ValueError("Say who is making the change")
    if field in KEY_COLUMNS.get(table, ()):
        raise ValueError(f"{field} identifies the row and cannot be edited")
    value = str(new_value).strip()
    try:
        convert_value(field, value)
    except ValueError as e:
        raise ValueError(f"'{value}' is not a valid {type_name(field)} for {field}") from e

    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        record = s.scalar(
            select(Record).where(
                Record.dataset_id == dataset_id, Record.table_name == table, Record.row_key == row_key
            )
        )
        if record is None:
            raise KeyError(f"{table} row {row_key} not found")
        if field not in record.data:
            raise KeyError(f"{table} has no column {field}")
        old = record.data[field]
        if old == value:
            return EditResult(old, value, [])
        record.data = {**record.data, field: value}  # a new dict, so SQLAlchemy sees the change
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="edit",
                table_name=table,
                row_key=row_key,
                field=field,
                old_value=old,
                new_value=value,
            )
        )
        cleared = _clear_signoffs(s, dataset_id, table, record.data, cfg, user, now)
    return EditResult(old, value, cleared)


# ---- building a dataset in the app (PLAN.md step 28) ------------------------------------------


def create_empty_dataset(engine: Engine, name: str, user: str) -> int:
    """Create a new dataset with no rows, to be filled in the app. Returns its id."""
    name = name.strip()
    if not name:
        raise ValueError("Give the dataset a name")
    if not user.strip():
        raise ValueError("Say who is creating the dataset")
    with Session(engine) as s, s.begin():
        if s.scalar(select(DatasetRecord).where(DatasetRecord.name == name)):
            raise ValueError(f"A dataset named '{name}' already exists")
        now = datetime.now()
        dataset = DatasetRecord(name=name, imported_at=now, imported_by=user)
        s.add(dataset)
        s.flush()
        s.add(ChangeRecord(dataset_id=dataset.id, changed_at=now, user=user, action="create", detail="empty"))
        return dataset.id


def add_row(
    engine: Engine,
    dataset_id: int,
    table: str,
    values: dict[str, str],
    user: str,
    cfg: dict,
    now: datetime | None = None,
) -> tuple[str, list[dict]]:
    """Add one row to a table, log it and clear the sign-offs of the sections that use it.

    Every value must be valid for its column (as in update_value); the identifying columns must be
    filled in and must not repeat an existing row. Columns left out are stored empty.
    Returns the new row's key and the sign-offs that were cleared.
    """
    if not user.strip():
        raise ValueError("Say who is making the change")
    row = checked_row(table, values)
    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        if s.get(DatasetRecord, dataset_id) is None:
            raise KeyError(f"Dataset {dataset_id} not found")
        existing = s.scalars(
            select(Record).where(Record.dataset_id == dataset_id, Record.table_name == table)
        ).all()
        position = max((r.position for r in existing), default=-1) + 1
        key = _row_key(table, row, position)
        if any(r.row_key == key for r in existing):
            raise ValueError(f"{table} already has a row {key}")
        s.add(Record(dataset_id=dataset_id, table_name=table, row_key=key, position=position, data=row))
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="add_row",
                table_name=table,
                row_key=key,
                new_value=json.dumps(row),  # the whole row, so the change can be undone
                detail=_describe(row),
            )
        )
        s.flush()
        cleared = _clear_signoffs(s, dataset_id, table, row, cfg, user, now)
    return key, cleared


def checked_row(table: str, values: dict[str, str]) -> dict[str, str]:
    """A complete row of text values for table, or an error saying what is wrong with it.

    Raises KeyError for an unknown table or column, ValueError for a value of the wrong type or an
    empty identifying column.
    """
    if table not in TABLE_COLUMNS or table == SIGNOFF_TABLE:
        raise KeyError(f"Unknown table '{table}'")
    columns = TABLE_COLUMNS[table]
    unknown = sorted(set(values) - set(columns))
    if unknown:
        raise KeyError(f"{table} has no column {', '.join(unknown)}")
    row = {c: str(values.get(c, "") or "").strip() for c in columns}
    for c, value in row.items():
        try:
            convert_value(c, value)
        except ValueError as e:
            raise ValueError(f"'{value}' is not a valid {type_name(c)} for {c}") from e
    missing = [c for c in KEY_COLUMNS.get(table, ()) if not row[c]]
    if missing:
        raise ValueError(f"Fill in {', '.join(missing)}: it identifies the row")
    return row


@dataclass
class BulkResult:
    rows: list[dict]  # one per input row: {line, row_key, problem}; problem is "" when the row is fine
    added: int  # rows written (0 for a preview)
    cleared_signoffs: list[dict]


def add_rows(
    engine: Engine,
    dataset_id: int,
    table: str,
    rows: list[tuple[int, dict[str, str]]],
    user: str,
    cfg: dict,
    apply: bool,
    now: datetime | None = None,
) -> BulkResult:
    """Check many rows for one table (PLAN.md step 30) and, if apply, add the ones without problems.

    rows: (line number in the pasted text or file, values). Each row gets the same checks as
    add_row, and may not repeat a row already stored or an earlier row of the same paste.
    All added rows are logged as one change, which can be undone as a whole.
    """
    if apply and not user.strip():
        raise ValueError("Say who is making the change")
    if table not in TABLE_COLUMNS or table == SIGNOFF_TABLE:
        raise KeyError(f"Unknown table '{table}'")
    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        if s.get(DatasetRecord, dataset_id) is None:
            raise KeyError(f"Dataset {dataset_id} not found")
        existing = s.scalars(
            select(Record).where(Record.dataset_id == dataset_id, Record.table_name == table)
        ).all()
        taken = {r.row_key for r in existing}
        position = max((r.position for r in existing), default=-1) + 1
        report, good = [], []
        for line, values in rows:
            if LINE_PROBLEM in values:  # the line could not be read (company_data.parse_pasted_table)
                report.append({"line": line, "row_key": "", "problem": values[LINE_PROBLEM]})
                continue
            try:
                row = checked_row(table, values)
                key = _row_key(table, row, position + len(good))
                if key in taken:
                    raise ValueError(f"{table} already has a row {key}")
            except (KeyError, ValueError) as e:
                report.append({"line": line, "row_key": "", "problem": str(e.args[0])})
                continue
            taken.add(key)
            good.append((key, row))
            report.append({"line": line, "row_key": key, "problem": ""})
        if not apply or not good:
            return BulkResult(report, 0, [])
        for i, (key, row) in enumerate(good):
            s.add(
                Record(dataset_id=dataset_id, table_name=table, row_key=key, position=position + i, data=row)
            )
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="add_rows",
                table_name=table,
                new_value=json.dumps([key for key, _ in good]),  # so the whole paste can be undone
                detail=f"{len(good)} rows added to {table}",
            )
        )
        s.flush()
        cleared: list[dict] = []
        seen_groups: set[tuple] = set()
        for _, row in good:
            marker = tuple(row.get(c, "") for c in ("product_group_id", "product_id", "site_id", "entity_id"))
            if marker in seen_groups:
                continue
            seen_groups.add(marker)
            cleared += _clear_signoffs(s, dataset_id, table, row, cfg, user, now)
    return BulkResult(report, len(good), cleared)


def delete_row(
    engine: Engine,
    dataset_id: int,
    table: str,
    row_key: str,
    user: str,
    cfg: dict,
    now: datetime | None = None,
) -> list[dict]:
    """Delete one row, log what it held and clear the sign-offs of the sections that used it.

    Refused while other rows still point to it (a site used in a supply chain, a group with
    products, ...), so the data never refers to something that is gone. Returns cleared sign-offs.
    """
    if not user.strip():
        raise ValueError("Say who is making the change")
    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        record = s.scalar(
            select(Record).where(
                Record.dataset_id == dataset_id, Record.table_name == table, Record.row_key == row_key
            )
        )
        if record is None:
            raise KeyError(f"{table} row {row_key} not found")
        users = _rows_pointing_to(s, dataset_id, table, record.data)
        if users:
            raise ValueError(f"{row_key} is still used in {', '.join(users)}; remove those rows first")
        cleared = _clear_signoffs(s, dataset_id, table, dict(record.data), cfg, user, now)
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="delete_row",
                table_name=table,
                row_key=row_key,
                old_value=json.dumps(record.data),  # the whole row, so the change can be undone
                detail=_describe(record.data),
            )
        )
        s.delete(record)
    return cleared


def _rows_pointing_to(s: Session, dataset_id: int, table: str, row: dict) -> list[str]:
    """'table (n rows)' for every table with rows that refer to this row."""
    column = KEY_COLUMNS.get(table, ("",))[0]
    target = row.get(column)
    found = []
    for other, other_column in REFERENCES.get(table, []):
        n = sum(
            1
            for r in s.scalars(
                select(Record).where(Record.dataset_id == dataset_id, Record.table_name == other)
            )
            if r.data.get(other_column) == target
        )
        if n:
            found.append(f"{other} ({n} row{'s' if n > 1 else ''})")
    return found


def _describe(row: dict) -> str:
    """A short text of a row's filled-in values, for the change history."""
    return "; ".join(f"{k}={v}" for k, v in row.items() if v)[:500]


def update_values(
    engine: Engine,
    dataset_id: int,
    table: str,
    row_key: str,
    values: dict[str, str],
    user: str,
    cfg: dict,
) -> tuple[list[dict], list[dict]]:
    """Change several values of one row (PLAN.md step 34): all are checked before any is saved.

    Each changed value is logged on its own (as update_value does), so each can be undone.
    Returns ([{field, old, new}], cleared sign-offs).
    """
    if not user.strip():
        raise ValueError("Say who is making the change")
    with Session(engine) as s:
        record = s.scalar(
            select(Record).where(
                Record.dataset_id == dataset_id, Record.table_name == table, Record.row_key == row_key
            )
        )
        if record is None:
            raise KeyError(f"{table} row {row_key} not found")
        current = dict(record.data)
    changed = {}
    for field, raw in values.items():
        value = str(raw).strip()
        if field not in current:
            raise KeyError(f"{table} has no column {field}")
        if current[field] == value:
            continue
        if field in KEY_COLUMNS.get(table, ()):
            raise ValueError(f"{field} identifies the row and cannot be edited")
        try:
            convert_value(field, value)
        except ValueError as e:
            raise ValueError(f"'{value}' is not a valid {type_name(field)} for {field}") from e
        changed[field] = value
    done, cleared = [], []
    for field, value in changed.items():
        result = update_value(engine, dataset_id, table, row_key, field, value, user, cfg)
        done.append({"field": field, "old": result.old_value, "new": result.new_value})
        cleared += result.cleared_signoffs
    return done, cleared


# ---- undoing a change (PLAN.md step 35) --------------------------------------------------------

UNDOABLE = ("edit", "add_row", "add_rows", "delete_row", "rename")


def _undoable(c: "ChangeRecord") -> bool:
    """Whether this kind of change holds what is needed to reverse it."""
    if c.action == "delete_row":
        return c.old_value.startswith("{")  # the deleted row was kept (from step 30 on)
    return c.action in UNDOABLE


def undo_change(engine: Engine, dataset_id: int, change_id: int, user: str, cfg: dict) -> str:
    """Reverse one logged change by making the opposite change, itself logged. Returns what was done.

    Refused when the data has changed again since (undo the later change first), when the change
    was already undone, or for kinds of change that cannot be reversed here (imports, sign-offs,
    applied supply chain drafts, review decisions).
    """
    if not user.strip():
        raise ValueError("Say who is undoing the change")
    with Session(engine) as s:
        c = s.get(ChangeRecord, change_id)
        if c is None or c.dataset_id != dataset_id:
            raise KeyError(f"Change {change_id} not found")
        if s.scalar(
            select(ChangeRecord.id).where(
                ChangeRecord.dataset_id == dataset_id,
                ChangeRecord.action == "undo",
                ChangeRecord.row_key == str(change_id),
            )
        ):
            raise ValueError("This change was already undone")
        if not _undoable(c):
            raise ValueError(f"A '{c.action}' change cannot be undone here")
        action, table, row_key, field = c.action, c.table_name, c.row_key, c.field
        old, new = c.old_value, c.new_value
        current = None
        if action == "edit":
            record = s.scalar(
                select(Record).where(
                    Record.dataset_id == dataset_id, Record.table_name == table, Record.row_key == row_key
                )
            )
            if record is None:
                raise ValueError(f"{table} row {row_key} no longer exists")
            current = record.data.get(field)

    if action == "edit":
        if current != new:
            raise ValueError(
                f"{field} has changed again since (now '{current}'); undo the later change first"
            )
        update_value(engine, dataset_id, table, row_key, field, old, user, cfg)
        done = f"{table} {row_key} {field} set back to '{old}'"
    elif action == "add_row":
        delete_row(engine, dataset_id, table, row_key, user, cfg)
        done = f"{table} row {row_key} removed again"
    elif action == "add_rows":
        keys = json.loads(new)
        _check_can_delete(engine, dataset_id, table, keys)
        for key in keys:
            delete_row(engine, dataset_id, table, key, user, cfg)
        done = f"{len(keys)} rows removed again from {table}"
    elif action == "delete_row":
        add_row(engine, dataset_id, table, json.loads(old), user, cfg)
        done = f"{table} row {row_key} restored"
    else:  # rename
        if next(d["name"] for d in list_datasets(engine) if d["id"] == dataset_id) != new:
            raise ValueError("The dataset was renamed again since; undo the later change first")
        rename_dataset(engine, dataset_id, old, user)
        done = f"dataset name set back to '{old}'"
    with Session(engine) as s, s.begin():
        s.add(ChangeRecord(dataset_id=dataset_id, changed_at=datetime.now(), user=user, action="undo",
                           table_name="changes", row_key=str(change_id), detail=done))  # fmt: skip
    return done


def _check_can_delete(engine: Engine, dataset_id: int, table: str, keys: list[str]) -> None:
    """Raise if any of these rows is gone or still used, before deleting any of them."""
    with Session(engine) as s:
        for key in keys:
            record = s.scalar(
                select(Record).where(
                    Record.dataset_id == dataset_id, Record.table_name == table, Record.row_key == key
                )
            )
            if record is None:
                raise ValueError(f"{table} row {key} no longer exists")
            users = _rows_pointing_to(s, dataset_id, table, record.data)
            if users:
                raise ValueError(f"{key} is still used in {', '.join(users)}; remove those rows first")


def sign_off(
    engine: Engine, dataset_id: int, group_id: str, section: str, user: str, cfg: dict, on: date | None = None
) -> None:
    """Record that the section's owner role certified a section of one group's SPP (replaces an older one)."""
    required = {r["section"]: r["owner_role"] for r in cfg.get("signoffs", [])}
    if section not in required:
        raise ValueError(f"Unknown section '{section}'")
    if not user.strip():
        raise ValueError("Say who is signing")
    on = on or date.today()
    with Session(engine) as s, s.begin():
        s.execute(
            delete(SignOffRecord).where(
                SignOffRecord.dataset_id == dataset_id,
                SignOffRecord.product_group_id == group_id,
                SignOffRecord.section == section,
            )
        )
        s.add(
            SignOffRecord(
                dataset_id=dataset_id,
                product_group_id=group_id,
                section=section,
                owner_role=required[section],
                user=user,
                signed_at=on,
            )
        )
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=datetime.now(),
                user=user,
                action="sign_off",
                detail=f"{group_id} {section} ({required[section]})",
            )
        )


def _clear_signoffs(
    s: Session, dataset_id: int, table: str, row: dict, cfg: dict, user: str, now: datetime
) -> list[dict]:
    """Remove sign-offs of the sections fed by this table, for the groups this row belongs to."""
    sections = [r["section"] for r in cfg.get("signoffs", []) if table in r.get("tables", [])]
    if not sections:
        return []
    groups = _groups_of_row(s, dataset_id, table, row)
    cleared = []
    for so in s.scalars(
        select(SignOffRecord).where(
            SignOffRecord.dataset_id == dataset_id,
            SignOffRecord.section.in_(sections),
            SignOffRecord.product_group_id.in_(groups),
        )
    ):
        cleared.append({"product_group_id": so.product_group_id, "section": so.section, "user": so.user})
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="signoff_cleared",
                detail=f"{so.product_group_id} {so.section} (signed by {so.user}) cleared: {table} edited",
            )
        )
        s.delete(so)
    return cleared


def _groups_of_row(s: Session, dataset_id: int, table: str, row: dict) -> list[str]:
    """Product groups whose SPP uses this row (directly, or through a shared site, product, MAH or SOP)."""
    if row.get("product_group_id"):
        return [row["product_group_id"]]

    def rows_of(name: str) -> list[dict]:
        return [
            r.data
            for r in s.scalars(
                select(Record).where(Record.dataset_id == dataset_id, Record.table_name == name)
            )
        ]

    if table == "pack_sizes":
        return [
            p["product_group_id"] for p in rows_of("products") if p["product_id"] == row.get("product_id")
        ]
    if table in ("sites", "site_aliases"):
        site = row.get("site_id")
        return sorted(
            {lk["product_group_id"] for lk in rows_of("supply_links") if lk["site_id"] == site}
            | {k["product_group_id"] for k in rows_of("key_inputs") if k["supplier_site_id"] == site}
        )
    if table == "legal_entities":
        return sorted(
            {p["product_group_id"] for p in rows_of("products") if p["mah_entity_id"] == row.get("entity_id")}
        )
    if table == "procedures":
        return sorted(
            {
                m["product_group_id"]
                for m in rows_of("management_measures")
                if m["procedure_id"] == row.get("procedure_id")
            }
        )
    return []


def _row_key(table: str, row: dict, position: int) -> str:
    columns = KEY_COLUMNS.get(table)
    if not columns or any(c not in row for c in columns):
        return f"row {position + 1}"
    return " | ".join(str(row[c]) for c in columns)


# ---- reviewer decisions (Q2) ------------------------------------------------------------------


def record_review_decision(
    engine: Engine,
    dataset_id: int,
    group_id: str,
    computed_level: str,
    fingerprint: str,
    decided_level: str,
    reason: str,
    user: str,
    now: datetime | None = None,
) -> None:
    """Store a reviewer decision and log it. Validate first with decisions.decision_problems."""
    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        s.add(
            ReviewDecisionRecord(
                dataset_id=dataset_id,
                product_group_id=group_id,
                computed_level=computed_level,
                fingerprint=fingerprint,
                decided_level=decided_level,
                reason=reason.strip(),
                user=user.strip(),
                decided_at=now,
            )
        )
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user.strip(),
                action="review_decision",
                detail=f"{group_id} supply chain risk {decided_level} "
                f"(computed {computed_level}): {reason.strip()}",
            )
        )


def latest_review_decisions(engine: Engine, dataset_id: int) -> list[dict]:
    """The most recent decision per product group."""
    with Session(engine) as s:
        rows = s.scalars(
            select(ReviewDecisionRecord)
            .where(ReviewDecisionRecord.dataset_id == dataset_id)
            .order_by(ReviewDecisionRecord.id)
        )
        latest = {
            r.product_group_id: {
                "product_group_id": r.product_group_id,
                "computed_level": r.computed_level,
                "fingerprint": r.fingerprint,
                "decided_level": r.decided_level,
                "reason": r.reason,
                "user": r.user,
                "decided_at": r.decided_at,
            }
            for r in rows
        }
    return list(latest.values())


def review_decision_history(engine: Engine, dataset_id: int, group_id: str) -> list[dict]:
    """Every decision ever made on one group's review case, oldest first (for the evidence pack)."""
    with Session(engine) as s:
        rows = s.scalars(
            select(ReviewDecisionRecord)
            .where(
                ReviewDecisionRecord.dataset_id == dataset_id,
                ReviewDecisionRecord.product_group_id == group_id,
            )
            .order_by(ReviewDecisionRecord.id)
        )
        return [
            {
                "decided_at": r.decided_at,
                "user": r.user,
                "computed_level": r.computed_level,
                "decided_level": r.decided_level,
                "reason": r.reason,
                "fingerprint": r.fingerprint,
            }
            for r in rows
        ]


# ---- data-gap justifications (R-G-8) ------------------------------------------------------------


def save_data_gap(
    engine: Engine,
    dataset_id: int,
    group_id: str,
    field_id: str,
    justification: str,
    qualitative_risk: str,
    user: str,
    now: datetime | None = None,
) -> str:
    """Add a data gap, or update the one already recorded for this group and field. Returns 'added'
    or 'updated'. Validate first with completeness.data_gap_problems."""
    now = now or datetime.now()
    key = f"{group_id} | {field_id}"
    with Session(engine) as s, s.begin():
        record = s.scalar(
            select(Record).where(
                Record.dataset_id == dataset_id, Record.table_name == "data_gaps", Record.row_key == key
            )
        )
        new = {
            "product_group_id": group_id,
            "field_id": field_id,
            "justification": justification.strip(),
            "qualitative_risk": qualitative_risk.strip(),
        }
        if record is None:
            position = s.scalar(
                select(func.count()).where(Record.dataset_id == dataset_id, Record.table_name == "data_gaps")
            )
            s.add(
                Record(
                    dataset_id=dataset_id, table_name="data_gaps", row_key=key, position=position, data=new
                )
            )
            action = "added"
        else:
            record.data = {**record.data, **new}
            action = "updated"
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user.strip(),
                action=f"data_gap_{action}",
                table_name="data_gaps",
                row_key=key,
                new_value=justification.strip(),
                detail=f"Qualitative risk: {qualitative_risk.strip()}",
            )
        )
    return action


# ---- plan versions (step 21) ---------------------------------------------------------------------


def save_plan_version(
    engine: Engine,
    dataset_id: int,
    group_ids: list[str],
    user: str,
    reason: str,
    as_of: date,
    snapshot: dict,
    pdf: bytes,
    docx: bytes,
    now: datetime | None = None,
) -> int:
    """Store an exported plan with its snapshot and files; logged. Returns the version id."""
    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        record = PlanVersionRecord(
            dataset_id=dataset_id,
            group_ids=",".join(group_ids),
            created_at=now,
            user=user.strip(),
            reason=reason,
            as_of=as_of,
            snapshot=snapshot,
            pdf=pdf,
            docx=docx,
        )
        s.add(record)
        s.flush()
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user.strip(),
                action="plan_version",
                detail=f"plan {record.id} for {', '.join(group_ids)} ({reason})",
            )
        )
        return record.id


def list_plan_versions(engine: Engine, dataset_id: int, group_id: str | None = None) -> list[dict]:
    """Stored plans, newest first, without the files."""
    with Session(engine) as s:
        rows = s.scalars(
            select(PlanVersionRecord)
            .where(PlanVersionRecord.dataset_id == dataset_id)
            .order_by(PlanVersionRecord.id.desc())
        )
        out = [
            {
                "id": r.id,
                "group_ids": r.group_ids.split(","),
                "created_at": r.created_at,
                "user": r.user,
                "reason": r.reason,
                "as_of": r.as_of,
                "snapshot": r.snapshot,
            }
            for r in rows
        ]
    return [v for v in out if group_id is None or group_id in v["group_ids"]]


def plan_version_file(engine: Engine, version_id: int, fmt: str) -> tuple[bytes, str] | None:
    """(file bytes, file stem) of a stored plan, or None if it does not exist."""
    with Session(engine) as s:
        r = s.get(PlanVersionRecord, version_id)
        if r is None:
            return None
        stem = f"SPP_{r.group_ids.replace(',', '_')}_v{r.id}_{r.created_at.date().isoformat()}"
        return (r.pdf if fmt == "pdf" else r.docx), stem


# ---- authority requests (step 22) ---------------------------------------------------------------


def create_request(
    engine: Engine,
    dataset_id: int,
    authority: str,
    country: str,
    group_ids: list[str],
    received_at: datetime,
    user: str,
) -> int:
    """Log an authority's request for an SPP (R-G-2). Returns its id."""
    with Session(engine) as s, s.begin():
        r = RequestRecord(
            dataset_id=dataset_id,
            authority=authority.strip(),
            country=country.strip().upper(),
            group_ids=",".join(group_ids),
            received_at=received_at,
            logged_by=user.strip(),
        )
        s.add(r)
        s.flush()
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=datetime.now(),
                user=user.strip(),
                action="request_logged",
                detail=f"request {r.id} from {authority} ({country}) for {', '.join(group_ids)}",
            )
        )
        return r.id


def list_requests(engine: Engine, dataset_id: int) -> list[dict]:
    """All requests, newest first."""
    with Session(engine) as s:
        rows = s.scalars(
            select(RequestRecord)
            .where(RequestRecord.dataset_id == dataset_id)
            .order_by(RequestRecord.id.desc())
        )
        return [
            {
                "id": r.id,
                "authority": r.authority,
                "country": r.country,
                "group_ids": r.group_ids.split(","),
                "received_at": r.received_at,
                "logged_by": r.logged_by,
                "submitted_at": r.submitted_at,
                "submitted_by": r.submitted_by,
                "plan_version_id": r.plan_version_id,
            }
            for r in rows
        ]


def mark_submitted(
    engine: Engine,
    dataset_id: int,
    request_id: int,
    plan_version_id: int,
    user: str,
    now: datetime | None = None,
) -> None:
    """Record that the plan for a request was sent, linked to the stored plan version."""
    now = now or datetime.now()
    with Session(engine) as s, s.begin():
        r = s.get(RequestRecord, request_id)
        if r is None or r.dataset_id != dataset_id:
            raise KeyError(f"Request {request_id} not found")
        r.submitted_at, r.submitted_by, r.plan_version_id = now, user.strip(), plan_version_id
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user.strip(),
                action="request_submitted",
                detail=f"request {request_id} answered with plan version {plan_version_id}",
            )
        )


# ---- Union list versions (step 23) -------------------------------------------------------------


def save_union_list(
    engine: Engine,
    content: bytes,
    reference: str,
    title: str,
    published_on: date | None,
    entries: int,
    user: str,
) -> int:
    """Keep an uploaded Union list version (not active until activated). Returns its id."""
    with Session(engine) as s, s.begin():
        r = UnionListRecord(
            reference=reference,
            title=title,
            published_on=published_on,
            entries=entries,
            uploaded_at=datetime.now(),
            uploaded_by=user.strip(),
            content=content,
            active=False,
        )
        s.add(r)
        s.flush()
        return r.id


def list_union_lists(engine: Engine) -> list[dict]:
    """Uploaded versions, newest first, without the file contents."""
    with Session(engine) as s:
        return [
            {
                "id": r.id,
                "reference": r.reference,
                "title": r.title,
                "published_on": r.published_on,
                "entries": r.entries,
                "uploaded_at": r.uploaded_at,
                "uploaded_by": r.uploaded_by,
                "active": r.active,
            }
            for r in s.scalars(select(UnionListRecord).order_by(UnionListRecord.id.desc()))
        ]


def union_list_content(engine: Engine, union_list_id: int) -> bytes | None:
    with Session(engine) as s:
        r = s.get(UnionListRecord, union_list_id)
        return r.content if r else None


def active_union_list_id(engine: Engine) -> int | None:
    """The activated uploaded version, or None to use the built-in file."""
    with Session(engine) as s:
        return s.scalar(select(UnionListRecord.id).where(UnionListRecord.active.is_(True)))


def activate_union_list(engine: Engine, union_list_id: int | None, user: str) -> None:
    """Make one uploaded version the list used for scoring (None: back to the built-in file).

    Logged in every dataset's history, because every assessment changes with it."""
    with Session(engine) as s, s.begin():
        if union_list_id is not None and s.get(UnionListRecord, union_list_id) is None:
            raise KeyError(f"Union list version {union_list_id} not found")
        for r in s.scalars(select(UnionListRecord)):
            r.active = r.id == union_list_id
        for d in s.scalars(select(DatasetRecord)):
            s.add(
                ChangeRecord(
                    dataset_id=d.id,
                    changed_at=datetime.now(),
                    user=user.strip(),
                    action="union_list_activated",
                    detail=f"Union list version {union_list_id or 'built-in file'} now used for scoring",
                )
            )


# ---- supply chain drafts and applying them (step 27) -------------------------------------------


def save_chain_draft(engine: Engine, dataset_id: int, name: str, chain: dict, user: str) -> int:
    """Save a draft under a name for its product group (same name: replaced). Returns its id."""
    if not name.strip() or not user.strip():
        raise ValueError("Give the draft a name and say who is saving it")
    with Session(engine) as s, s.begin():
        r = s.scalar(
            select(ChainDraftRecord).where(
                ChainDraftRecord.dataset_id == dataset_id,
                ChainDraftRecord.group_id == chain["group_id"],
                ChainDraftRecord.name == name.strip(),
            )
        )
        if r is None:
            r = ChainDraftRecord(
                dataset_id=dataset_id,
                group_id=chain["group_id"],
                name=name.strip(),
                chain=chain,
                saved_by=user.strip(),
                saved_at=datetime.now(),
            )
            s.add(r)
        else:
            r.chain, r.saved_by, r.saved_at, r.applied_at = chain, user.strip(), datetime.now(), None
        s.flush()
        return r.id


def list_chain_drafts(engine: Engine, dataset_id: int, group_id: str) -> list[dict]:
    with Session(engine) as s:
        return [
            {
                "id": r.id,
                "group_id": r.group_id,
                "name": r.name,
                "chain": r.chain,
                "saved_by": r.saved_by,
                "saved_at": r.saved_at,
                "applied_at": r.applied_at,
            }
            for r in s.scalars(
                select(ChainDraftRecord)
                .where(ChainDraftRecord.dataset_id == dataset_id, ChainDraftRecord.group_id == group_id)
                .order_by(ChainDraftRecord.saved_at.desc())
            )
        ]


def delete_chain_draft(engine: Engine, dataset_id: int, draft_id: int) -> None:
    with Session(engine) as s, s.begin():
        r = s.get(ChainDraftRecord, draft_id)
        if r is None or r.dataset_id != dataset_id:
            raise KeyError(f"Draft {draft_id} not found")
        s.delete(r)


def apply_chain(
    engine: Engine,
    dataset_id: int,
    chain: dict,
    changes: list[str],
    user: str,
    cfg: dict,
    draft_id: int | None = None,
) -> list[dict]:
    """Write a draft into the data: the group's supply links, key inputs and vulnerabilities are
    replaced and new sites added. Each change is logged, and the sign-offs of the sections fed by
    these tables are cleared for the group. Validate first (constructor.validate_chain: no errors).
    Returns the cleared sign-offs."""
    if not user.strip():
        raise ValueError("Say who is applying the draft")
    gid, now = chain["group_id"], datetime.now()
    rows = {
        "supply_links": [{"product_group_id": gid, **_text_row(lk)} for lk in chain["links"]],
        "key_inputs": [{"product_group_id": gid, **_text_row(k)} for k in chain["key_inputs"]],
        "vulnerabilities": [
            {
                "vulnerability_id": v["vulnerability_id"],
                "product_group_id": gid,
                "site_ref": v["site_id"],
                **_text_row(
                    {
                        k: v.get(k)
                        for k in ("step_code", "type", "description", "identified_on", "mitigation", "status")
                    }
                ),
            }
            for v in chain["vulnerabilities"]
        ],
    }
    with Session(engine) as s, s.begin():
        for table, new_rows in rows.items():
            old = list(
                s.scalars(select(Record).where(Record.dataset_id == dataset_id, Record.table_name == table))
            )
            columns = next((list(r.data) for r in old), None)
            position = max((r.position for r in old), default=-1) + 1
            for r in old:
                if r.data.get("product_group_id") == gid:
                    s.delete(r)
            s.flush()
            for i, row in enumerate(new_rows):
                data = {c: row.get(c, "") for c in columns} if columns else row
                s.add(
                    Record(
                        dataset_id=dataset_id,
                        table_name=table,
                        row_key=_row_key(table, data, position + i),
                        position=position + i,
                        data=data,
                    )
                )
        existing_sites = list(
            s.scalars(select(Record).where(Record.dataset_id == dataset_id, Record.table_name == "sites"))
        )
        site_columns = next((list(r.data) for r in existing_sites), None)
        site_ids = {r.data["site_id"] for r in existing_sites}
        position = max((r.position for r in existing_sites), default=-1) + 1
        for i, site in enumerate(x for x in chain.get("new_sites", []) if x["site_id"] not in site_ids):
            data = {c: str(site.get(c) or "") for c in site_columns} if site_columns else _text_row(site)
            s.add(
                Record(
                    dataset_id=dataset_id,
                    table_name="sites",
                    row_key=site["site_id"],
                    position=position + i,
                    data=data,
                )
            )
        for change in changes or ["no change"]:
            s.add(
                ChangeRecord(
                    dataset_id=dataset_id,
                    changed_at=now,
                    user=user.strip(),
                    action="chain_applied",
                    table_name="supply_links",
                    row_key=gid,
                    detail=change,
                )
            )
        cleared = _clear_signoffs(s, dataset_id, "supply_links", {"product_group_id": gid}, cfg, user, now)
        if draft_id is not None:
            draft = s.get(ChainDraftRecord, draft_id)
            if draft is not None:
                draft.applied_at = now
    return cleared


def _text_row(row: dict) -> dict:
    """Values as the CSV text the records store: Y/N, plain numbers, ISO dates, '' for empty."""
    out = {}
    for k, v in row.items():
        if isinstance(v, bool):
            out[k] = "Y" if v else "N"
        elif v is None:
            out[k] = ""
        elif isinstance(v, float):
            out[k] = f"{v:g}"
        else:
            out[k] = str(v)
    return out


# ---- supplier confirmations (PLAN.md step 40) --------------------------------------------------


def supplier_programme_enabled(engine: Engine, dataset_id: int) -> bool:
    with Session(engine) as s:
        record = s.get(SupplierProgrammeRecord, dataset_id)
        return bool(record and record.enabled)


def set_supplier_programme(engine: Engine, dataset_id: int, enabled: bool, user: str) -> None:
    """Switch automatic supplier requests and reminders on or off for a dataset, logged."""
    if not user.strip():
        raise ValueError("Say who is changing the setting")
    with Session(engine) as s, s.begin():
        record = s.get(SupplierProgrammeRecord, dataset_id)
        now = datetime.now()
        if record is None:
            s.add(
                SupplierProgrammeRecord(
                    dataset_id=dataset_id, enabled=enabled, changed_by=user, changed_at=now
                )
            )
        else:
            record.enabled, record.changed_by, record.changed_at = enabled, user, now
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="supplier_programme",
                detail="automatic supplier requests " + ("on" if enabled else "off"),
            )
        )


def create_supplier_request(
    engine: Engine, dataset_id: int, site_id: str, contact: dict, due_on: date, user: str, now: datetime
) -> dict:
    """A new open request with a random personal link token. Returns it as a dict."""
    import secrets

    with Session(engine) as s, s.begin():
        r = SupplierRequestRecord(
            dataset_id=dataset_id,
            site_id=site_id,
            token=secrets.token_urlsafe(24),
            created_at=now,
            created_by=user,
            due_on=due_on,
            contact_name=contact.get("name") or "",
            contact_email=contact.get("email") or "",
            status="open",
            reminders_sent=0,
            answer={},
        )
        s.add(r)
        s.flush()
        return _request_dict(r)


def list_supplier_requests(engine: Engine, dataset_id: int) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(SupplierRequestRecord)
            .where(SupplierRequestRecord.dataset_id == dataset_id)
            .order_by(SupplierRequestRecord.id)
        )
        return [_request_dict(r) for r in rows]


def supplier_request_by_token(engine: Engine, token: str) -> dict | None:
    with Session(engine) as s:
        r = s.scalar(select(SupplierRequestRecord).where(SupplierRequestRecord.token == token))
        return _request_dict(r) if r else None


def mark_reminded(engine: Engine, request_id: int, now: datetime) -> None:
    with Session(engine) as s, s.begin():
        r = s.get(SupplierRequestRecord, request_id)
        r.reminders_sent += 1
        r.last_reminder_at = now


def expire_supplier_request(engine: Engine, request_id: int) -> None:
    with Session(engine) as s, s.begin():
        s.get(SupplierRequestRecord, request_id).status = "expired"


def save_supplier_answer(
    engine: Engine, token: str, answered_by: str, answer: dict, proposals: list[dict], now: datetime
) -> int:
    """Store a supplier's answer and the changes it proposes; the request is closed. Returns the
    number of proposals. Nothing in the company's data changes here."""
    if not answered_by.strip():
        raise ValueError("Please give your name")
    with Session(engine) as s, s.begin():
        r = s.scalar(select(SupplierRequestRecord).where(SupplierRequestRecord.token == token))
        if r is None:
            raise KeyError("This link is not valid")
        if r.status != "open":
            raise ValueError(f"This request is {r.status}; it can no longer be answered")
        r.status, r.answered_at, r.answered_by, r.answer = "answered", now, answered_by.strip(), answer
        for p in proposals:
            s.add(SupplierProposalRecord(dataset_id=r.dataset_id, request_id=r.id, status="open", **p))
        s.add(
            ChangeRecord(
                dataset_id=r.dataset_id,
                changed_at=now,
                user=f"supplier {r.site_id}: {answered_by.strip()}",
                action="supplier_answer",
                row_key=r.site_id,
                detail=f"{len(proposals)} change(s) proposed" if proposals else "confirmed, nothing changed",
            )
        )
        return len(proposals)


def list_supplier_proposals(engine: Engine, dataset_id: int) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(SupplierProposalRecord)
            .where(SupplierProposalRecord.dataset_id == dataset_id)
            .order_by(SupplierProposalRecord.id)
        )
        return [{c.name: getattr(p, c.name) for c in SupplierProposalRecord.__table__.columns} for p in rows]


def decide_supplier_proposal(
    engine: Engine, dataset_id: int, proposal_id: int, accept: bool, user: str, cfg: dict
) -> dict:
    """Accept (apply through the normal, logged path) or reject one proposal. Returns it updated.

    An accepted change is logged under the reviewer's name, noting the supplier it came from, and
    clears sign-offs as any edit does. If applying fails (the row changed meanwhile), the proposal
    stays open with the reason.
    """
    if not user.strip():
        raise ValueError("Say who is deciding")
    with Session(engine) as s:
        p = s.get(SupplierProposalRecord, proposal_id)
        if p is None or p.dataset_id != dataset_id:
            raise KeyError(f"Proposal {proposal_id} not found")
        if p.status != "open":
            raise ValueError(f"Proposal {proposal_id} was already {p.status}")
        request = s.get(SupplierRequestRecord, p.request_id)
        item = {c.name: getattr(p, c.name) for c in SupplierProposalRecord.__table__.columns}
    who = f"{user} (from supplier {request.site_id}, {request.answered_by})"
    problem = ""
    if accept:
        try:
            if item["kind"] == "edit":
                update_value(
                    engine,
                    dataset_id,
                    item["table_name"],
                    item["row_key"],
                    item["field"],
                    item["new_value"],
                    who,
                    cfg,
                )
            elif item["kind"] == "delete_row":  # a supplier no longer uses a source (step 44)
                delete_row(engine, dataset_id, item["table_name"], item["row_key"], who, cfg)
            else:
                add_row(engine, dataset_id, item["table_name"], item["row"], who, cfg)
        except (ValueError, KeyError) as e:
            problem = str(e.args[0])
    with Session(engine) as s, s.begin():
        p = s.get(SupplierProposalRecord, proposal_id)
        if problem:
            p.problem = problem
        else:
            p.status, p.decided_by, p.decided_at, p.problem = (
                ("accepted" if accept else "rejected"),
                user,
                datetime.now(),
                "",
            )
        if not accept:
            s.add(
                ChangeRecord(
                    dataset_id=dataset_id,
                    changed_at=datetime.now(),
                    user=user,
                    action="supplier_rejected",
                    table_name=p.table_name,
                    row_key=p.row_key,
                    field=p.field,
                    detail=p.label,
                )
            )
        item = {c.name: getattr(p, c.name) for c in SupplierProposalRecord.__table__.columns}
    if problem:
        raise ValueError(problem)
    return item


def add_outbox(engine: Engine, dataset_id: int, message: dict, delivery: str, now: datetime) -> int:
    with Session(engine) as s, s.begin():
        o = OutboxRecord(dataset_id=dataset_id, created_at=now, delivery=delivery, **message)
        s.add(o)
        s.flush()
        return o.id


def list_outbox(engine: Engine, dataset_id: int, limit: int = 200) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(OutboxRecord)
            .where(OutboxRecord.dataset_id == dataset_id)
            .order_by(OutboxRecord.id.desc())
            .limit(limit)
        )
        return [{c.name: getattr(o, c.name) for c in OutboxRecord.__table__.columns} for o in rows]


def _request_dict(r: "SupplierRequestRecord") -> dict:
    return {c.name: getattr(r, c.name) for c in SupplierRequestRecord.__table__.columns}


# ---- import inbox (PLAN.md step 47) -----------------------------------------------------------


def save_import_profile(engine: Engine, dataset_id: int, name: str, profile: dict, user: str) -> int:
    if not name.strip() or not user.strip():
        raise ValueError("Give the profile a name and say who saves it")
    if profile.get("table") not in TABLE_COLUMNS:
        raise ValueError(f"Unknown table '{profile.get('table')}'")
    with Session(engine) as s, s.begin():
        r = ImportProfileRecord(
            dataset_id=dataset_id,
            name=name.strip(),
            profile=profile,
            created_by=user,
            created_at=datetime.now(),
        )
        s.add(r)
        s.flush()
        return r.id


def list_import_profiles(engine: Engine, dataset_id: int) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(ImportProfileRecord)
            .where(ImportProfileRecord.dataset_id == dataset_id)
            .order_by(ImportProfileRecord.id)
        )
        return [{"id": r.id, "name": r.name, **r.profile, "created_by": r.created_by} for r in rows]


def delete_import_profile(engine: Engine, dataset_id: int, profile_id: int) -> None:
    with Session(engine) as s, s.begin():
        s.execute(
            delete(ImportProfileRecord).where(
                ImportProfileRecord.id == profile_id, ImportProfileRecord.dataset_id == dataset_id
            )
        )


def add_import_batch(
    engine: Engine, dataset_id: int, profile_id: int, file_name: str, text: str, via: str
) -> int:
    with Session(engine) as s, s.begin():
        b = ImportBatchRecord(
            dataset_id=dataset_id,
            profile_id=profile_id,
            file_name=file_name,
            text=text,
            received_at=datetime.now(),
            received_via=via,
            status="pending",
        )
        s.add(b)
        s.flush()
        return b.id


def list_import_batches(engine: Engine, dataset_id: int) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(ImportBatchRecord)
            .where(ImportBatchRecord.dataset_id == dataset_id)
            .order_by(ImportBatchRecord.id.desc())
        )
        return [{c.name: getattr(b, c.name) for c in ImportBatchRecord.__table__.columns} for b in rows]


def close_import_batch(engine: Engine, batch_id: int, status: str, user: str, summary: str = "") -> None:
    with Session(engine) as s, s.begin():
        b = s.get(ImportBatchRecord, batch_id)
        if b.status != "pending":
            raise ValueError(f"This import was already {b.status}")
        b.status, b.decided_by, b.decided_at, b.summary = status, user, datetime.now(), summary


def apply_import(
    engine: Engine, dataset_id: int, table: str, entries: list, user: str, cfg: dict
) -> dict[str, int]:
    """Write a previewed import through the normal logged paths: new rows as one block (undoable as a
    whole), each changed value on its own, removed rows one by one. Returns the counts."""
    adds = [(i, e.values) for i, e in enumerate(entries) if e.action == "add"]
    if adds:
        add_rows(engine, dataset_id, table, adds, user, cfg, apply=True)
    changed = 0
    for e in entries:
        if e.action == "change":
            update_values(
                engine, dataset_id, table, e.key, {c["field"]: c["new"] for c in e.changes}, user, cfg
            )
            changed += 1
    removed = 0
    for e in entries:
        if e.action == "remove":
            delete_row(engine, dataset_id, table, e.key, user, cfg)
            removed += 1
    return {"added": len(adds), "changed": changed, "removed": removed}


# ---- supplier document files (PLAN.md step 49) ------------------------------------------------


def save_document_file(
    engine: Engine,
    dataset_id: int,
    row_key: str,
    file_name: str,
    content_type: str,
    content: bytes,
    user: str,
) -> None:
    """Keep the file for a document row (a newer upload for the same row replaces it)."""
    with Session(engine) as s, s.begin():
        s.execute(
            delete(DocumentFileRecord).where(
                DocumentFileRecord.dataset_id == dataset_id, DocumentFileRecord.row_key == row_key
            )
        )
        s.add(
            DocumentFileRecord(
                dataset_id=dataset_id,
                row_key=row_key,
                file_name=file_name,
                content_type=content_type,
                content=content,
                uploaded_by=user,
                uploaded_at=datetime.now(),
            )
        )


def document_file(engine: Engine, dataset_id: int, row_key: str) -> tuple[bytes, str, str] | None:
    with Session(engine) as s:
        f = s.scalar(
            select(DocumentFileRecord).where(
                DocumentFileRecord.dataset_id == dataset_id, DocumentFileRecord.row_key == row_key
            )
        )
        return (f.content, f.file_name, f.content_type) if f else None


def document_files_held(engine: Engine, dataset_id: int) -> set[str]:
    with Session(engine) as s:
        return set(
            s.scalars(select(DocumentFileRecord.row_key).where(DocumentFileRecord.dataset_id == dataset_id))
        )


# ---- watchlists (PLAN.md step 50) -------------------------------------------------------------


def save_watcher(engine: Engine, dataset_id: int, name: str, email: str, settings: dict, user: str) -> int:
    if not name.strip() or "@" not in email:
        raise ValueError("Give a name and an e-mail address")
    with Session(engine) as s, s.begin():
        w = WatcherRecord(
            dataset_id=dataset_id,
            name=name.strip(),
            email=email.strip(),
            settings=settings,
            seen=[],
            created_by=user,
        )
        s.add(w)
        s.flush()
        return w.id


def list_watchers(engine: Engine, dataset_id: int) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(WatcherRecord).where(WatcherRecord.dataset_id == dataset_id).order_by(WatcherRecord.id)
        )
        return [
            {
                "id": w.id,
                "name": w.name,
                "email": w.email,
                **w.settings,
                "seen": list(w.seen or []),
                "last_sent_at": w.last_sent_at,
                "created_by": w.created_by,
            }
            for w in rows
        ]


def delete_watcher(engine: Engine, dataset_id: int, watcher_id: int) -> None:
    with Session(engine) as s, s.begin():
        s.execute(
            delete(WatcherRecord).where(
                WatcherRecord.id == watcher_id, WatcherRecord.dataset_id == dataset_id
            )
        )


def mark_watcher_sent(engine: Engine, watcher_id: int, seen: list[str], when: datetime) -> None:
    """Remember what the last digest covered (only the tasks still open, so a returning task is new)."""
    with Session(engine) as s, s.begin():
        w = s.get(WatcherRecord, watcher_id)
        w.seen, w.last_sent_at = seen, when


# ---- people and roles (PLAN.md step 52) -------------------------------------------------------


def list_people(engine: Engine, dataset_id: int) -> list[dict]:
    with Session(engine) as s:
        rows = s.scalars(
            select(PersonRecord).where(PersonRecord.dataset_id == dataset_id).order_by(PersonRecord.id)
        )
        return [
            {"id": r.id, "name": r.name, "email": r.email, "roles": list(r.roles), "active": r.active}
            for r in rows
        ]


def person(engine: Engine, person_id: int) -> dict | None:
    with Session(engine) as s:
        r = s.get(PersonRecord, person_id)
        return (
            {
                "id": r.id,
                "dataset_id": r.dataset_id,
                "name": r.name,
                "email": r.email,
                "roles": list(r.roles),
                "active": r.active,
            }
            if r
            else None
        )


def ensure_demo_people(engine: Engine, dataset_id: int, people: list[tuple[str, str, list[str]]]) -> None:
    """Give a dataset its fictional demo people the first time someone signs in to it."""
    with Session(engine) as s, s.begin():
        if s.scalar(select(PersonRecord.id).where(PersonRecord.dataset_id == dataset_id)):
            return
        for name, email, roles in people:
            s.add(PersonRecord(dataset_id=dataset_id, name=name, email=email, roles=roles, active=True))


def save_person(
    engine: Engine,
    dataset_id: int,
    name: str,
    email: str,
    roles: list[str],
    user: str,
    person_id: int | None = None,
) -> int:
    """Add a person or change one's roles, logged (R-RO-8)."""
    if not name.strip():
        raise ValueError("Give the person's name")
    now = datetime.now()
    with Session(engine) as s, s.begin():
        if person_id is None:
            r = PersonRecord(
                dataset_id=dataset_id, name=name.strip(), email=email.strip(), roles=roles, active=True
            )
            s.add(r)
            s.flush()
            old = ""
        else:
            r = s.get(PersonRecord, person_id)
            if r is None or r.dataset_id != dataset_id:
                raise KeyError(f"Person {person_id} not found")
            old = ", ".join(r.roles)
            r.name, r.email, r.roles = name.strip(), email.strip(), roles
        s.add(
            ChangeRecord(
                dataset_id=dataset_id,
                changed_at=now,
                user=user,
                action="roles",
                row_key=r.name,
                old_value=old,
                new_value=", ".join(roles),
                detail=f"roles of {r.name}",
            )
        )
        return r.id


def section_editors_since(
    engine: Engine, dataset_id: int, group_id: str, section: str, tables: list[str]
) -> set[str]:
    """Who changed the data of one group's section since that section's last sign-off (R-RO-4).

    A change counts when it touched one of the section's tables and a row of this group: its own rows,
    its products, the sites in its supply chain, its MAH or its procedures."""
    with Session(engine) as s:
        changes = s.scalars(
            select(ChangeRecord).where(ChangeRecord.dataset_id == dataset_id).order_by(ChangeRecord.id)
        ).all()
        last_signoff = max(
            (
                c.id
                for c in changes
                if c.action == "sign_off" and (c.detail or "").startswith(f"{group_id} {section} ")
            ),
            default=0,
        )

        def rows(name: str) -> list[dict]:
            return [
                r.data
                for r in s.scalars(
                    select(Record).where(Record.dataset_id == dataset_id, Record.table_name == name)
                )
            ]

        products = [p for p in rows("products") if p.get("product_group_id") == group_id]
        related = {
            group_id,
            *(p["product_id"] for p in products),
            *(p.get("mah_entity_id") for p in products),
        }
        related |= {lk["site_id"] for lk in rows("supply_links") if lk.get("product_group_id") == group_id}
        related |= {
            m.get("procedure_id")
            for m in rows("management_measures")
            if m.get("product_group_id") == group_id
        }
        editors = set()
        for c in changes:
            if (
                c.id <= last_signoff
                or c.table_name not in tables
                or c.action not in ("edit", "add_row", "add_rows", "delete_row")
            ):
                continue
            keys = (
                json.loads(c.new_value)
                if c.action == "add_rows" and c.new_value.startswith("[")
                else [c.row_key or ""]
            )
            if any({part.strip() for part in k.split("|")} & related for k in keys):
                editors.add(c.user.split(" (")[0])  # "M. Keller (from supplier S11, ...)" counts as M. Keller
    return editors


def log_change(engine: Engine, dataset_id: int, user: str, action: str, detail: str) -> None:
    """Record an event that changes no data (an acknowledgment, for example) in the change history."""
    with Session(engine) as s, s.begin():
        s.add(
            ChangeRecord(
                dataset_id=dataset_id, changed_at=datetime.now(), user=user, action=action, detail=detail
            )
        )
