from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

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
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)
    ingestion_batches = relationship(
        "IngestionBatch", back_populates="data_source", cascade="all, delete-orphan"
    )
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
    started_at = Column(DateTime, default=now(), nullable=False)
    completed_at = Column(DateTime, nullable=True)
    data_source = relationship("DataSource", back_populates="ingestion_batches")
    transactions = relationship(
        "Transaction", back_populates="ingestion_batch", cascade="all, delete-orphan"
    )
