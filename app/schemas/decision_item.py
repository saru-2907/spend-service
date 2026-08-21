from datetime import datetime
from typing import Optional, Dict, Any
from app.schemas.base import BaseSchema

class DecisionItemBase(BaseSchema):
    workspace_id: str
    type: str
    status: str
    priority: Optional[int] = None
    assigned_to: Optional[str] = None
    source_object_type: str
    source_object_id: str
    evidence: Optional[Dict[str, Any]] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution: Optional[str] = None
    resolution_reason: Optional[str] = None

class DecisionItemCreate(DecisionItemBase):
    id: str

class DecisionItemUpdate(BaseSchema):
    status: Optional[str] = None
    priority: Optional[int] = None
    assigned_to: Optional[str] = None
    evidence: Optional[Dict[str, Any]] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution: Optional[str] = None
    resolution_reason: Optional[str] = None

class DecisionItemResponse(DecisionItemBase):
    id: str
