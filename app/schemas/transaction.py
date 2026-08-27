from datetime import datetime
from typing import Optional
from decimal import Decimal
from app.schemas.base import BaseSchema

class TransactionBase(BaseSchema):
    workspace_id: str
    source_id: str
    ingestion_batch_id: Optional[str] = None
    source_record_id: Optional[str] = None
    posting_date: datetime
    raw_supplier_name: Optional[str] = None
    normalized_supplier_id: Optional[str] = None
    gl_code: Optional[str] = None
    description: Optional[str] = None
    category_id: Optional[str] = None
    native_amount: Decimal
    native_currency: str
    reporting_amount: Optional[Decimal] = None
    reporting_currency: Optional[str] = None
    business_unit_id: Optional[str] = None
    business_name: Optional[str] = None
    invoice_number: Optional[str] = None
    po_number: Optional[str] = None
    classification_origin: Optional[str] = None
    classification_confidence: Optional[Decimal] = None
    classification_status: str = "UNCLASSIFIED"
    data_quality_status: str = "CLEAN"

class TransactionCreate(TransactionBase):
    id: str

class TransactionUpdate(BaseSchema):
    normalized_supplier_id: Optional[str] = None
    category_id: Optional[str] = None
    classification_origin: Optional[str] = None
    classification_confidence: Optional[Decimal] = None
    classification_status: Optional[str] = None
    data_quality_status: Optional[str] = None

class TransactionResponse(TransactionBase):
    id: str
