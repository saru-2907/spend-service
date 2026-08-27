from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from app.models.base import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    source_id = Column(String, ForeignKey("data_sources.id"), nullable=False)
    ingestion_batch_id = Column(
        String, ForeignKey("ingestion_batches.id"), nullable=True
    )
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
    business_name = Column(String, nullable=True)
    invoice_number = Column(String, nullable=True)
    po_number = Column(String, nullable=True)
    classification_origin = Column(String, nullable=True)
    classification_confidence = Column(Numeric(5, 4), nullable=True)
    classification_status = Column(String, default="UNCLASSIFIED", nullable=False)
    data_quality_status = Column(String, default="CLEAN", nullable=False)

    source = relationship("DataSource", back_populates="transactions")
    ingestion_batch = relationship("IngestionBatch", back_populates="transactions")
    normalized_supplier = relationship(
        "Supplier", back_populates="transactions", foreign_keys=[normalized_supplier_id]
    )
    category = relationship(
        "Category", back_populates="transactions", foreign_keys=[category_id]
    )
    decisions = relationship(
        "ClassificationDecision",
        back_populates="transaction",
        cascade="all, delete-orphan",
    )


class DuplicatePaymentAlert(Base):
    __tablename__ = "duplicate_payment_alerts"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    transaction_id_1 = Column(String, ForeignKey("transactions.id"), nullable=False)
    transaction_id_2 = Column(String, ForeignKey("transactions.id"), nullable=False)
    status = Column(String, default="PENDING", nullable=False)
    reason = Column(String, nullable=True)
    updated_at = Column(DateTime, default=now(), nullable=False)
    updated_by = Column(String, nullable=True)
    transaction_1 = relationship("Transaction", foreign_keys=[transaction_id_1])
    transaction_2 = relationship("Transaction", foreign_keys=[transaction_id_2])
