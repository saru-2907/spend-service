from datetime import datetime
from typing import Optional, List, Literal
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


# ─────────────────────────────────────────────────────────────
# Decision Center — New Supplier review (queue + resolve action)
# Owner: Decision Center / Taxonomy Governance (Dev 3)
# ─────────────────────────────────────────────────────────────

class NewSupplierEvidence(BaseSchema):
    """
    Recomputed evidence for one unresolved raw-supplier identity — never
    stale, since the source data (transactions with no normalized_supplier_id
    yet) is re-aggregated at read time rather than trusted from whatever was
    stored when the DecisionItem was first created.
    """
    raw_name: str
    transaction_count: int = 0
    affected_spend: float = 0.0
    source_ids: List[str] = []
    business_unit_ids: List[str] = []
    category_ids: List[str] = []
    suggested_existing_suppliers: List[dict] = []  # [{id, displayName, score}, ...]


class NewSupplierReviewItem(BaseSchema):
    """One row in the left-hand Review Queue for the New Suppliers tab."""
    id: str
    status: str
    priority: Optional[int] = None
    assigned_to: Optional[str] = None
    created_at: datetime
    evidence: NewSupplierEvidence


class RecentlyResolvedItem(BaseSchema):
    """One row in the right-hand 'Recently resolved' panel."""
    id: str
    status: str
    resolution: Optional[str] = None
    resolution_reason: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    summary: str


class NewSupplierQueueResponse(BaseSchema):
    """Full payload for GET /spend/decisions/new-suppliers"""
    open_count: int
    items: List[NewSupplierReviewItem]
    recently_resolved: List[RecentlyResolvedItem]


class NewSupplierResolve(BaseSchema):
    """
    Body for POST /spend/decisions/new-suppliers/{item_id}/resolve

    action:
      - "create" -> new_display_name required (falls back to raw_name if
        omitted), new_legal_name / new_country optional
      - "link"   -> existing_supplier_id required
      - "ignore" -> no supplier fields needed; reason recommended
    """
    action: Literal["create", "link", "ignore"]
    new_display_name: Optional[str] = None
    new_legal_name: Optional[str] = None
    new_country: Optional[str] = None
    existing_supplier_id: Optional[str] = None
    reason: Optional[str] = None


class NewSupplierResolveResult(BaseSchema):
    """Response body after a successful resolve."""
    ok: bool
    action: str
    supplier_id: Optional[str] = None
    display_name: Optional[str] = None
    linked_transaction_count: int
    decision_item_id: str
    resolution: str

class SupplierMatchProfile(BaseSchema):
    id: str
    display_name: Optional[str] = None
    legal_name: Optional[str] = None
    country: Optional[str] = None
    status: Optional[str] = None
    spend: float = 0.0
    transaction_count: int = 0
    alias_raw_names: List[str] = []
    source_ids: List[str] = []
    category_ids: List[str] = []
    parent_supplier_name: Optional[str] = None


class SupplierMatchEvidence(BaseSchema):
    supplier_a: SupplierMatchProfile
    supplier_b: SupplierMatchProfile
    reasons: List[str] = []
    score: float = 0.0


class SupplierMatchReviewItem(BaseSchema):
    id: str
    status: str
    priority: Optional[int] = None
    assigned_to: Optional[str] = None
    created_at: datetime
    evidence: SupplierMatchEvidence


class SupplierMatchQueueResponse(BaseSchema):
    open_count: int
    items: List[SupplierMatchReviewItem]
    recently_resolved: List[RecentlyResolvedItem]


class SupplierMergeImpactPreview(BaseSchema):
    surviving_id: str
    merged_id: str
    surviving_name: Optional[str] = None
    merged_name: Optional[str] = None
    aliases_affected: int = 0
    transactions_affected: int = 0
    spend_affected: float = 0.0
    categories_affected: List[str] = []
    business_units_affected: List[str] = []
    open_decision_items_affected: int = 0
    merged_supplier_current_status: Optional[str] = None


class SupplierMatchResolve(BaseSchema):
    """
    action:
      - "merge"        -> surviving_id / merged_id required (or falls back
        to the decision item's own evidence.supplierAId/supplierBId)
      - "not_a_match"  -> reason optional
    """
    action: Literal["merge", "not_a_match"]
    surviving_id: Optional[str] = None
    merged_id: Optional[str] = None
    reason: Optional[str] = None


class SupplierMatchResolveResult(BaseSchema):
    ok: bool
    action: str
    surviving_id: Optional[str] = None
    merged_id: Optional[str] = None
    surviving_name: Optional[str] = None
    merged_name: Optional[str] = None
    impact: Optional[SupplierMergeImpactPreview] = None
    decision_item_id: str
    resolution: str