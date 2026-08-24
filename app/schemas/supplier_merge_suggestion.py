from datetime import datetime
from decimal import Decimal
from typing import Optional

from app.schemas.base import BaseSchema


class SupplierMergeSuggestionBase(BaseSchema):
    workspace_id: str
    supplier_id_1: str
    supplier_id_2: str
    similarity_score: Decimal
    status: str = "PENDING"
    reason: Optional[str] = None
    updated_at: Optional[datetime] = None
    updated_by: Optional[str] = None


class SupplierMergeSuggestionCreate(SupplierMergeSuggestionBase):
    id: str


class SupplierMergeSuggestionDecision(BaseSchema):
    """
    Body for approving or rejecting a suggested merge.
    """
    status: str
    updated_by: str
    reason: Optional[str] = None


class SupplierMergeSuggestionResponse(SupplierMergeSuggestionBase):
    id: str
