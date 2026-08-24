from sqlalchemy import Column, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from app.models.base import Base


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
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)
    supplier_aliases = relationship(
        "SupplierAlias",
        back_populates="supplier",
        foreign_keys="[SupplierAlias.supplier_id]",
        cascade="all, delete-orphan",
    )
    transactions = relationship(
        "Transaction",
        back_populates="normalized_supplier",
        foreign_keys="[Transaction.normalized_supplier_id]",
    )


class SupplierAlias(Base):
    __tablename__ = "supplier_aliases"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    supplier_id = Column(String, ForeignKey("suppliers.id"), nullable=False)
    raw_name = Column(String, nullable=False)
    source_id = Column(String, ForeignKey("data_sources.id"), nullable=True)
    status = Column(String, nullable=True)
    confidence = Column(Numeric(5, 4), nullable=True)
    supplier = relationship(
        "Supplier", back_populates="supplier_aliases", foreign_keys=[supplier_id]
    )
    source = relationship("DataSource", back_populates="supplier_aliases")


class SupplierMergeSuggestion(Base):
    __tablename__ = "supplier_merge_suggestions"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    supplier_id_1 = Column(String, ForeignKey("suppliers.id"), nullable=False)
    supplier_id_2 = Column(String, ForeignKey("suppliers.id"), nullable=False)
    similarity_score = Column(Numeric(5, 4), nullable=False)
    status = Column(String, default="PENDING", nullable=False)
    reason = Column(String, nullable=True)
    updated_at = Column(DateTime, default=now(), nullable=False)
    updated_by = Column(String, nullable=True)
    supplier_1 = relationship("Supplier", foreign_keys=[supplier_id_1])
    supplier_2 = relationship("Supplier", foreign_keys=[supplier_id_2])
