from typing import Optional, Dict, Any
from app.schemas.base import BaseSchema

class SourcingOpportunityBase(BaseSchema):
    workspace_id: str
    title: str
    category_id: Optional[str] = None
    originating_signal_id: Optional[str] = None
    status: str
    owner: Optional[str] = None
    original_snapshot: Optional[Dict[str, Any]] = None
    current_metrics: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None

class SourcingOpportunityCreate(SourcingOpportunityBase):
    id: str

class SourcingOpportunityUpdate(BaseSchema):
    title: Optional[str] = None
    status: Optional[str] = None
    owner: Optional[str] = None
    current_metrics: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None

class SourcingOpportunityResponse(SourcingOpportunityBase):
    id: str
