from datetime import datetime
from typing import Optional, Dict, Any, List, Literal
from decimal import Decimal
from app.schemas.base import BaseSchema

class SpendSignalBase(BaseSchema):
    workspace_id: str
    signal_type: str
    scope_type: str
    scope_id: Optional[str] = None
    scope_name: Optional[str] = None
    status: str = "OPEN"  # NOTE: was "PENDING" — not a valid SpendSignal status.
    # Valid values: OPEN | REVIEWED | DISMISSED | CONVERTED_TO_SOURCING_OPPORTUNITY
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


class SpendSignalListItem(BaseSchema):
    id: str
    signal_type: str
    scope_type: str
    scope_id: Optional[str] = None
    scope_name: Optional[str] = None
    status: str
    severity: str
    title: str
    summary: Optional[str] = None
    triggered_at: datetime

class SpendSignalDetail(BaseSchema):
    id: str
    signal_type: str
    scope_type: str
    scope_id: Optional[str] = None
    scope_name: Optional[str] = None
    status: str
    severity: str
    title: str
    summary: Optional[str] = None
    current_value: Optional[float] = None
    comparison_value: Optional[float] = None
    evaluation_window_start: Optional[datetime] = None
    evaluation_window_end: Optional[datetime] = None
    triggered_at: datetime
    assigned_to: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_reason: Optional[str] = None
    resolution_notes: Optional[str] = None
    converted_opportunity_id: Optional[str] = None
    evidence: dict = {}
    policy_snapshot: dict = {}
    data_changed_since_detected: bool = False

class SpendSignalCounts(BaseSchema):
    open: int = 0
    reviewed: int = 0
    dismissed: int = 0
    converted: int = 0

class SpendSignalQueueResponse(BaseSchema):
    items: List[SpendSignalListItem]
    counts: SpendSignalCounts
    currency: str = "USD"


class SpendSignalResolve(BaseSchema):
    """
    Powers Mark Reviewed / Dismiss / Save for Sourcing.
    action:
      - "reviewed" -> notes optional
      - "dismiss"  -> reason required (controlled vocabulary), notes optional
      - "sourcing" -> creates a SourcingOpportunity; notes/owner optional
    """
    action: Literal["reviewed", "dismiss", "sourcing"]
    expected_status: str = "OPEN"  # stale-write guard, defaults to OPEN
    reason: Optional[str] = None
    notes: Optional[str] = None
    owner: Optional[str] = None


class SpendSignalResolveResult(BaseSchema):
    id: str
    status: str
    reason: Optional[str] = None
    opportunity_id: Optional[str] = None