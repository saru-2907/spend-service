from sqlalchemy import Column, String, Integer, DateTime
from sqlalchemy.sql.functions import now

from app.models.base import Base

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
    version = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=now(), nullable=False)
    updated_at = Column(DateTime, default=now(), onupdate=now(), nullable=False)