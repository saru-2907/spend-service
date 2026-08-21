from datetime import datetime
from typing import Optional, Dict, Any
from app.schemas.base import BaseSchema

class SavedReportBase(BaseSchema):
    workspace_id: str
    name: str
    report_type: str
    scope: Optional[Dict[str, Any]] = None
    owner_id: str
    description: Optional[str] = None
    last_generated_at: Optional[datetime] = None
    last_export_format: Optional[str] = None
    last_export_at: Optional[datetime] = None
    last_exported_by: Optional[str] = None

class SavedReportCreate(SavedReportBase):
    id: str

class SavedReportUpdate(BaseSchema):
    name: Optional[str] = None
    scope: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    last_generated_at: Optional[datetime] = None
    last_export_format: Optional[str] = None
    last_export_at: Optional[datetime] = None
    last_exported_by: Optional[str] = None

class SavedReportResponse(SavedReportBase):
    id: str
