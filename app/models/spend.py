from sqlalchemy import Column, String, Integer, Numeric, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship
from app.models.base import Base

class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)
    domain = Column(String, nullable=True)
    owner = Column(String, nullable=True)
    expected_cadence_days = Column(Integer, nullable=True)
    expected_refresh_cadence = Column(String, nullable=True)
    last_successful_sync = Column(DateTime, nullable=True)
    precedence_rank = Column(Integer, default=1, nullable=False)
    status = Column(String, default="HEALTHY", nullable=False)
    version = Column(Integer, default=1, nullable=False)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    deleted_by = Column(String, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    ingestion_batches = relationship("IngestionBatch", back_populates="data_source", cascade="all, delete-orphan")
    supplier_aliases = relationship("SupplierAlias", back_populates="source")
    transactions = relationship("Transaction", back_populates="source")


class IngestionBatch(Base):
    __tablename__ = "ingestion_batches"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    data_source_id = Column(String, ForeignKey("data_sources.id"), nullable=False)
    status = Column(String, default="RECEIVED", nullable=False)
    raw_count = Column(Integer, default=0, nullable=False)
    accepted_count = Column(Integer, default=0, nullable=False)
    rejected_count = Column(Integer, default=0, nullable=False)
    source_control_amount = Column(Numeric(20, 4), nullable=True)
    accepted_amount = Column(Numeric(20, 4), nullable=True)
    reconciliation_variance = Column(Numeric(20, 4), default=0.0, nullable=False)
    started_at = Column(DateTime, default=func.now(), nullable=False)
    completed_at = Column(DateTime, nullable=True)

    data_source = relationship("DataSource", back_populates="ingestion_batches")
    transactions = relationship("Transaction", back_populates="ingestion_batch", cascade="all, delete-orphan")


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    display_name = Column(String, nullable=False)
    legal_name = Column(String, nullable=True)
    status = Column(String, nullable=False)
    parent_supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=True)
    country = Column(String, nullable=True)
    merged_into_supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=True)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    deleted_by = Column(String, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    supplier_aliases = relationship("SupplierAlias", back_populates="supplier", foreign_keys="[SupplierAlias.supplier_id]", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="normalized_supplier", foreign_keys="[Transaction.normalized_supplier_id]")


class SupplierAlias(Base):
    __tablename__ = "supplier_aliases"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=False)
    raw_name = Column(String, nullable=False)
    source_id = Column(String, ForeignKey("data_sources.id"), nullable=True)
    status = Column(String, nullable=True)
    confidence = Column(Numeric(5, 4), nullable=True)

    supplier = relationship("Supplier", back_populates="supplier_aliases", foreign_keys=[supplier_id])
    source = relationship("DataSource", back_populates="supplier_aliases")


class Category(Base):
    __tablename__ = "categories"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    code = Column(String, nullable=False)
    name = Column(String, nullable=False)
    parent_category_id = Column(String, ForeignKey("categories.id"), nullable=True)
    description = Column(String, nullable=True)
    level = Column(Integer, default=0, nullable=False)
    status = Column(String, default="ACTIVE", nullable=False)
    addressability_status = Column(String, default="UNREVIEWED", nullable=False)
    display_order = Column(Integer, default=0, nullable=False)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    parent = relationship("Category", remote_side=[id], back_populates="children")
    children = relationship("Category", back_populates="parent", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="category", foreign_keys="[Transaction.category_id]")
    classification_rules = relationship("ClassificationRule", back_populates="target_category", cascade="all, delete-orphan")
    suggested_decisions = relationship("ClassificationDecision", back_populates="suggested_category", foreign_keys="[ClassificationDecision.suggested_category_id]", cascade="all, delete-orphan")
    final_decisions = relationship("ClassificationDecision", back_populates="final_category", foreign_keys="[ClassificationDecision.final_category_id]", cascade="all, delete-orphan")
    budget_lines = relationship("BudgetLine", back_populates="category", cascade="all, delete-orphan")
    sourcing_opportunities = relationship("SourcingOpportunity", back_populates="category")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    source_id = Column(String, ForeignKey("data_sources.id"), nullable=False)
    ingestion_batch_id = Column(String, ForeignKey("ingestion_batches.id"), nullable=True)
    source_record_id = Column(String, nullable=True)
    posting_date = Column(DateTime, nullable=False, index=True)
    raw_supplier_name = Column(String, nullable=True)
    normalized_supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=True)
    gl_code = Column(String, nullable=True)
    description = Column(String, nullable=True)
    category_id = Column(String, ForeignKey("categories.id"), nullable=True)
    native_amount = Column(Numeric(20, 4), nullable=False)
    native_currency = Column(String, nullable=False)
    reporting_amount = Column(Numeric(20, 4), nullable=True)
    reporting_currency = Column(String, nullable=True)
    business_unit_id = Column(String, nullable=True)
    invoice_number = Column(String, nullable=True)
    po_number = Column(String, nullable=True)
    classification_origin = Column(String, nullable=True)
    classification_confidence = Column(Numeric(5, 4), nullable=True)
    classification_status = Column(String, default="UNCLASSIFIED", nullable=False)
    data_quality_status = Column(String, default="CLEAN", nullable=False)

    source = relationship("DataSource", back_populates="transactions")
    ingestion_batch = relationship("IngestionBatch", back_populates="transactions")
    normalized_supplier = relationship("Supplier", back_populates="transactions", foreign_keys=[normalized_supplier_id])
    category = relationship("Category", back_populates="transactions", foreign_keys=[category_id])
    decisions = relationship("ClassificationDecision", back_populates="transaction", cascade="all, delete-orphan")


class ClassificationRule(Base):
    __tablename__ = "classification_rules"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    priority = Column(Integer, default=100, nullable=False)
    conditions = Column(String, nullable=True)  # JSON payload
    target_category_id = Column(String, ForeignKey("categories.id"), nullable=False)
    status = Column(String, default="ACTIVE", nullable=False)
    version = Column(Integer, default=1, nullable=False)
    effective_from = Column(DateTime, nullable=True)
    created_by = Column(String, nullable=False)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    target_category = relationship("Category", back_populates="classification_rules")


class ClassificationDecision(Base):
    __tablename__ = "classification_decisions"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    transaction_id = Column(String, ForeignKey("transactions.id"), nullable=False)
    suggested_category_id = Column(String, ForeignKey("categories.id"), nullable=True)
    final_category_id = Column(String, ForeignKey("categories.id"), nullable=True)
    origin = Column(String, nullable=False)
    confidence = Column(Numeric(5, 4), nullable=True)
    model_version = Column(String, nullable=True)
    rule_id = Column(String, ForeignKey("classification_rules.id"), nullable=True)
    rule_version = Column(Integer, nullable=True)
    actor_user_id = Column(String, nullable=True)
    reason = Column(String, nullable=True)
    correlation_id = Column(String, nullable=True)

    transaction = relationship("Transaction", back_populates="decisions")
    suggested_category = relationship("Category", back_populates="suggested_decisions", foreign_keys=[suggested_category_id])
    final_category = relationship("Category", back_populates="final_decisions", foreign_keys=[final_category_id])
    human_decision_events = relationship("HumanDecisionEvent", back_populates="decision", cascade="all, delete-orphan")


class HumanDecisionEvent(Base):
    __tablename__ = "human_decision_events"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    decision_id = Column(String, ForeignKey("classification_decisions.id"), nullable=False)
    event_type = Column(String, nullable=False)
    reason = Column(String, nullable=True)
    note = Column(String, nullable=True)
    actor_id = Column(String, nullable=False)
    timestamp = Column(DateTime, default=func.now(), nullable=False)

    decision = relationship("ClassificationDecision", back_populates="human_decision_events")


class BudgetLine(Base):
    __tablename__ = "budget_lines"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    category_id = Column(String, ForeignKey("categories.id"), nullable=False)
    business_unit_id = Column(String, nullable=False)
    amount = Column(Numeric(20, 4), nullable=False)
    budget_month = Column(DateTime, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    category = relationship("Category", back_populates="budget_lines")


class SupplierMergeSuggestion(Base):
    __tablename__ = "supplier_merge_suggestions"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    supplier_id_1 = Column(String, ForeignKey("suppliers.id"), nullable=False)
    supplier_id_2 = Column(String, ForeignKey("suppliers.id"), nullable=False)
    similarity_score = Column(Numeric(5, 4), nullable=False)
    status = Column(String, default="PENDING", nullable=False)
    reason = Column(String, nullable=True)
    updated_at = Column(DateTime, default=func.now(), nullable=False)
    updated_by = Column(String, nullable=True)

    supplier_1 = relationship("Supplier", foreign_keys=[supplier_id_1])
    supplier_2 = relationship("Supplier", foreign_keys=[supplier_id_2])


class DuplicatePaymentAlert(Base):
    __tablename__ = "duplicate_payment_alerts"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    transaction_id_1 = Column(String, ForeignKey("transactions.id"), nullable=False)
    transaction_id_2 = Column(String, ForeignKey("transactions.id"), nullable=False)
    status = Column(String, default="PENDING", nullable=False)
    reason = Column(String, nullable=True)
    updated_at = Column(DateTime, default=func.now(), nullable=False)
    updated_by = Column(String, nullable=True)

    transaction_1 = relationship("Transaction", foreign_keys=[transaction_id_1])
    transaction_2 = relationship("Transaction", foreign_keys=[transaction_id_2])


class SpendSignal(Base):
    __tablename__ = "spend_signals"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    signal_type = Column(String, nullable=False)
    scope_type = Column(String, nullable=False)
    scope_id = Column(String, nullable=True)
    scope_name = Column(String, nullable=True)
    status = Column(String, default="PENDING", nullable=False)
    severity = Column(String, nullable=True)
    title = Column(String, nullable=False)
    summary = Column(String, nullable=True)
    evidence = Column(String, nullable=True)  # JSON string
    metric_snapshot = Column(String, nullable=True)  # JSON string
    current_value = Column(Numeric(20, 4), nullable=True)
    comparison_value = Column(Numeric(20, 4), nullable=True)
    evaluation_window_start = Column(DateTime, nullable=True)
    evaluation_window_end = Column(DateTime, nullable=True)
    deduplication_key = Column(String, nullable=False)
    policy_snapshot = Column(String, nullable=True)  # JSON string
    assigned_to = Column(String, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String, nullable=True)
    resolution_reason = Column(String, nullable=True)
    resolution_notes = Column(String, nullable=True)
    converted_opportunity_id = Column(String, nullable=True)
    triggered_at = Column(DateTime, default=func.now(), nullable=False)

    sourcing_opportunities = relationship("SourcingOpportunity", back_populates="originating_signal")


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"

    id = Column(String, primary_key=True)
    from_currency = Column(String, nullable=False)
    to_currency = Column(String, nullable=False)
    rate_date = Column(DateTime, nullable=False)
    rate_value = Column(Numeric(12, 6), nullable=False)
    provider = Column(String, default="OpenExchangeRates", nullable=False)
    created_at = Column(DateTime, default=func.now(), nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    actor_id = Column(String, nullable=True)
    actor_role = Column(String, nullable=True)
    event_type = Column(String, nullable=False)
    object_type = Column(String, nullable=False)
    object_id = Column(String, nullable=True)
    previous_value = Column(String, nullable=True)  # JSON payload
    new_value = Column(String, nullable=True)  # JSON payload
    reason = Column(String, nullable=True)
    correlation_id = Column(String, nullable=True)
    timestamp = Column(DateTime, default=func.now(), nullable=False)


class DecisionItem(Base):
    __tablename__ = "decision_items"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    type = Column(String, nullable=False)
    status = Column(String, nullable=False)
    priority = Column(Integer, nullable=True)
    assigned_to = Column(String, nullable=True)
    source_object_type = Column(String, nullable=False)
    source_object_id = Column(String, nullable=False)
    evidence = Column(String, nullable=True)  # JSON payload
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String, nullable=True)
    resolution = Column(String, nullable=True)
    resolution_reason = Column(String, nullable=True)


class SavedReport(Base):
    __tablename__ = "saved_reports"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    report_type = Column(String, nullable=False)
    scope = Column(String, nullable=True)  # JSON payload
    owner_id = Column(String, nullable=False)
    description = Column(String, nullable=True)
    last_generated_at = Column(DateTime, nullable=True)
    last_export_format = Column(String, nullable=True)
    last_export_at = Column(DateTime, nullable=True)
    last_exported_by = Column(String, nullable=True)


class SourcingOpportunity(Base):
    __tablename__ = "sourcing_opportunities"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    category_id = Column(String, ForeignKey("categories.id"), nullable=True)
    originating_signal_id = Column(String, ForeignKey("spend_signals.id"), nullable=True)
    status = Column(String, nullable=False)
    owner = Column(String, nullable=True)
    original_snapshot = Column(String, nullable=True)  # JSON payload
    current_metrics = Column(String, nullable=True)  # JSON payload
    notes = Column(String, nullable=True)

    category = relationship("Category", back_populates="sourcing_opportunities")
    originating_signal = relationship("SpendSignal", back_populates="sourcing_opportunities")
