from datetime import datetime
from typing import Optional, List
from decimal import Decimal
from app.schemas.base import BaseSchema

# --- Supplier Alias Schemas ---
class SupplierAliasBase(BaseSchema):
    workspace_id: str
    supplier_id: str
    raw_name: str
    source_id: Optional[str] = None
    status: Optional[str] = None
    confidence: Optional[Decimal] = None

class SupplierAliasCreate(SupplierAliasBase):
    id: str

class SupplierAliasResponse(SupplierAliasBase):
    id: str


# --- Supplier Schemas ---
class SupplierBase(BaseSchema):
    workspace_id: str
    display_name: str
    legal_name: Optional[str] = None
    status: str = "ACTIVE"
    parent_supplier_id: Optional[str] = None
    country: Optional[str] = None
    merged_into_supplier_id: Optional[str] = None

class SupplierCreate(SupplierBase):
    id: str

class SupplierUpdate(BaseSchema):
    display_name: Optional[str] = None
    legal_name: Optional[str] = None
    status: Optional[str] = None
    parent_supplier_id: Optional[str] = None
    country: Optional[str] = None
    merged_into_supplier_id: Optional[str] = None
    updated_by: Optional[str] = None

class SupplierResponse(SupplierBase):
    id: str
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    deleted_by: Optional[str] = None
    deleted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    supplier_aliases: List[SupplierAliasResponse] = []
