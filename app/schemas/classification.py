from datetime import datetime
from typing import Optional, Dict, Any
from decimal import Decimal
from app.schemas.base import BaseSchema

# --- Classification Rule Schemas ---
class ClassificationRuleBase(BaseSchema):
    workspace_id: str
    name: str
    priority: int = 100
    conditions: Optional[Dict[str, Any]] = None
    target_category_id: str
    status: str = "ACTIVE"
    version: int = 1
    effective_from: Optional[datetime] = None
    created_by: str

class ClassificationRuleCreate(ClassificationRuleBase):
    id: str

class ClassificationRuleUpdate(BaseSchema):
    name: Optional[str] = None
    priority: Optional[int] = None
    conditions: Optional[Dict[str, Any]] = None
    target_category_id: Optional[str] = None
    status: Optional[str] = None
    version: Optional[int] = None
    effective_from: Optional[datetime] = None
    updated_by: Optional[str] = None

class ClassificationRuleResponse(ClassificationRuleBase):
    id: str
    updated_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Classification Decision Schemas ---
class ClassificationDecisionBase(BaseSchema):
    workspace_id: str
    transaction_id: str
    suggested_category_id: Optional[str] = None
    final_category_id: Optional[str] = None
    origin: str
    confidence: Optional[Decimal] = None
    model_version: Optional[str] = None
    rule_id: Optional[str] = None
    rule_version: Optional[int] = None
    actor_user_id: Optional[str] = None
    reason: Optional[str] = None
    correlation_id: Optional[str] = None

class ClassificationDecisionCreate(ClassificationDecisionBase):
    id: str

class ClassificationDecisionUpdate(BaseSchema):
    suggested_category_id: Optional[str] = None
    final_category_id: Optional[str] = None
    confidence: Optional[Decimal] = None
    model_version: Optional[str] = None
    rule_id: Optional[str] = None
    rule_version: Optional[int] = None
    actor_user_id: Optional[str] = None
    reason: Optional[str] = None
    correlation_id: Optional[str] = None

class ClassificationDecisionResponse(ClassificationDecisionBase):
    id: str
