from sqlalchemy import Column, String, DateTime, func
from app.models.base import Base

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
