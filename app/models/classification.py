from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from app.models.base import Base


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
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)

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
    suggested_category = relationship(
        "Category",
        back_populates="suggested_decisions",
        foreign_keys=[suggested_category_id],
    )
    final_category = relationship(
        "Category", back_populates="final_decisions", foreign_keys=[final_category_id]
    )
    human_decision_events = relationship(
        "HumanDecisionEvent", back_populates="decision", cascade="all, delete-orphan"
    )
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)


class HumanDecisionEvent(Base):
    __tablename__ = "human_decision_events"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False)
    decision_id = Column(
        String, ForeignKey("classification_decisions.id"), nullable=False
    )
    event_type = Column(String, nullable=False)
    reason = Column(String, nullable=True)
    note = Column(String, nullable=True)
    actor_id = Column(String, nullable=False)
    timestamp = Column(DateTime, default=now(), nullable=False)
    decision = relationship(
        "ClassificationDecision", back_populates="human_decision_events"
    )
