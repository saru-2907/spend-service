from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from app.models.base import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    code = Column(String, nullable=False)
    name = Column(String, nullable=False)
    parent_category_id = Column(
        String, ForeignKey("categories.id"), nullable=True, index=True
    )
    description = Column(String, nullable=True)
    level = Column(Integer, default=0, nullable=False)
    status = Column(String, default="ACTIVE", nullable=False)
    addressability_status = Column(String, default="UNREVIEWED", nullable=False)
    display_order = Column(Integer, default=0, nullable=False)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    deleted_by = Column(String, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)
    parent = relationship("Category", remote_side=[id], back_populates="children")
    children = relationship("Category", back_populates="parent")
    transactions = relationship(
        "Transaction",
        back_populates="category",
        foreign_keys="[Transaction.category_id]",
    )
    classification_rules = relationship(
        "ClassificationRule", back_populates="target_category"
    )
    suggested_decisions = relationship(
        "ClassificationDecision",
        back_populates="suggested_category",
        foreign_keys="[ClassificationDecision.suggested_category_id]",
    )
    final_decisions = relationship(
        "ClassificationDecision",
        back_populates="final_category",
        foreign_keys="[ClassificationDecision.final_category_id]",
    )
    budget_lines = relationship("BudgetLine", back_populates="category")
    sourcing_opportunities = relationship(
        "SourcingOpportunity", back_populates="category"
    )
