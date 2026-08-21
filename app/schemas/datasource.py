from datetime import datetime
from typing import Optional
from app.schemas.base import BaseSchema

class DataSourceBase(BaseSchema):
    workspace_id: str
    name: str
    type: str
    status: str = "HEALTHY"
    domain: Optional[str] = None
    owner: Optional[str] = None
    expected_cadence_days: Optional[int] = None
    expected_refresh_cadence: Optional[str] = None
    last_successful_sync: Optional[datetime] = None
    precedence_rank: int = 1
    version: int = 1

class DataSourceCreate(DataSourceBase):
    id: str

class DataSourceUpdate(BaseSchema):
    name: Optional[str] = None
    type: Optional[str] = None
    status: Optional[str] = None
    domain: Optional[str] = None
    owner: Optional[str] = None
    expected_cadence_days: Optional[int] = None
    expected_refresh_cadence: Optional[str] = None
    last_successful_sync: Optional[datetime] = None
    precedence_rank: Optional[int] = None
    version: Optional[int] = None
    updated_by: Optional[str] = None

class DataSourceResponse(DataSourceBase):
    id: str
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    deleted_by: Optional[str] = None
    deleted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
