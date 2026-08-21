from datetime import datetime
from typing import Optional, Dict, Any
from decimal import Decimal
from app.schemas.base import BaseSchema

class SpendSignalBase(BaseSchema):
    workspace_id: str
    signal_type: str
    scope_type: str
    scope_id: Optional[str] = None
    scope_name: Optional[str] = None
    status: str = "PENDING"
    severity: Optional[str] = None
    title: str
    summary: Optional[str] = None
    evidence: Optional[Dict[str, Any]] = None
    metric_snapshot: Optional[Dict[str, Any]] = None
    current_value: Optional[Decimal] = None
    comparison_value: Optional[Decimal] = None
    evaluation_window_start: Optional[datetime] = None
    evaluation_window_end: Optional[datetime] = None
    deduplication_key: str
    policy_snapshot: Optional[Dict[str, Any]] = None
    assigned_to: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_reason: Optional[str] = None
    resolution_notes: Optional[str] = None
    converted_opportunity_id: Optional[str] = None
    triggered_at: datetime

class SpendSignalCreate(SpendSignalBase):
    id: str

class SpendSignalUpdate(BaseSchema):
    status: Optional[str] = None
    assigned_to: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_reason: Optional[str] = None
    resolution_notes: Optional[str] = None
    converted_opportunity_id: Optional[str] = None

class SpendSignalResponse(SpendSignalBase):
    id: str
