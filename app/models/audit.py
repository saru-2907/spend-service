import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String

from app.models.base import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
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
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
