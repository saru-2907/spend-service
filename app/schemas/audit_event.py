from datetime import datetime
from typing import Optional, Dict, Any
from app.schemas.base import BaseSchema

class AuditEventBase(BaseSchema):
    workspace_id: str
    actor_id: Optional[str] = None
    actor_role: Optional[str] = None
    event_type: str
    object_type: str
    object_id: Optional[str] = None
    previous_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    reason: Optional[str] = None
    correlation_id: Optional[str] = None

class AuditEventCreate(AuditEventBase):
    id: str

class AuditEventResponse(AuditEventBase):
    id: str
    timestamp: datetime
