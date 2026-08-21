from datetime import datetime
from typing import Optional
from decimal import Decimal
from app.schemas.base import BaseSchema

class IngestionBatchBase(BaseSchema):
    workspace_id: str
    data_source_id: str
    status: str = "RECEIVED"
    started_at: datetime
    completed_at: Optional[datetime] = None
    raw_count: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    source_control_amount: Optional[Decimal] = None
    accepted_amount: Optional[Decimal] = None
    reconciliation_variance: Decimal = Decimal("0.0")

class IngestionBatchCreate(IngestionBatchBase):
    id: str

class IngestionBatchUpdate(BaseSchema):
    status: Optional[str] = None
    completed_at: Optional[datetime] = None
    raw_count: Optional[int] = None
    accepted_count: Optional[int] = None
    rejected_count: Optional[int] = None
    source_control_amount: Optional[Decimal] = None
    accepted_amount: Optional[Decimal] = None
    reconciliation_variance: Optional[Decimal] = None

class IngestionBatchResponse(IngestionBatchBase):
    id: str
