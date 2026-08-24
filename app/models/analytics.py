from sqlalchemy import Column, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from app.models.base import Base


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
    triggered_at = Column(DateTime, default=now(), nullable=False)

    sourcing_opportunities = relationship(
        "SourcingOpportunity", back_populates="originating_signal"
    )


class SourcingOpportunity(Base):
    __tablename__ = "sourcing_opportunities"

    id = Column(String, primary_key=True)
    workspace_id = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    category_id = Column(String, ForeignKey("categories.id"), nullable=True)
    originating_signal_id = Column(
        String, ForeignKey("spend_signals.id"), nullable=True
    )
    status = Column(String, nullable=False)
    owner = Column(String, nullable=True)
    original_snapshot = Column(String, nullable=True)  # JSON payload
    current_metrics = Column(String, nullable=True)  # JSON payload
    notes = Column(String, nullable=True)

    category = relationship("Category", back_populates="sourcing_opportunities")
    originating_signal = relationship(
        "SpendSignal", back_populates="sourcing_opportunities"
    )
