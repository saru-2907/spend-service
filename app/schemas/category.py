from datetime import datetime
from typing import Optional, List
from app.schemas.base import BaseSchema

class CategoryBase(BaseSchema):
    workspace_id: str
    code: str
    name: str
    parent_category_id: Optional[str] = None
    description: Optional[str] = None
    level: int = 0
    status: str = "ACTIVE"
    addressability_status: str = "UNREVIEWED"
    display_order: int = 0

class CategoryCreate(CategoryBase):
    id: str

class CategoryUpdate(BaseSchema):
    code: Optional[str] = None
    name: Optional[str] = None
    parent_category_id: Optional[str] = None
    description: Optional[str] = None
    level: Optional[int] = None
    status: Optional[str] = None
    addressability_status: Optional[str] = None
    display_order: Optional[int] = None
    updated_by: Optional[str] = None

class CategoryResponse(CategoryBase):
    id: str
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class CategoryTreeNode(BaseSchema):
    id: str
    code: str
    name: str
    level: int
    status: str
    addressability_status: str
    display_order: int
    children: List["CategoryTreeNode"] = []


CategoryTreeNode.model_rebuild()


class CategoryImpactPreview(BaseSchema):
    category_id: str
    transaction_count: int
    decision_count: int
    active_rule_count: int
    active_rule_names: List[str]
    child_count: int
    child_ids: List[str]
    future_only: bool = True