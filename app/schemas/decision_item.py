import json
from datetime import datetime
from typing import Optional, Dict, Any, List, Literal
from pydantic import field_validator
from app.schemas.base import BaseSchema


class DecisionItemBase(BaseSchema):
    workspace_id: str
    type: str
    status: str = "OPEN"
    priority: Optional[int] = None
    assigned_to: Optional[str] = None
    source_object_type: str
    source_object_id: str
    evidence: Optional[Dict[str, Any]] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution: Optional[str] = None
    resolution_reason: Optional[str] = None

    @field_validator("evidence", mode="before")
    @classmethod
    def _parse_evidence(cls, value):
        # `DecisionItem.evidence` is stored as a raw JSON string column.
        if isinstance(value, str):
            return json.loads(value) if value else None
        return value


class DecisionItemCreate(DecisionItemBase):
    id: str


class DecisionItemUpdate(BaseSchema):
    status: Optional[str] = None
    priority: Optional[int] = None
    assigned_to: Optional[str] = None
    evidence: Optional[Dict[str, Any]] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution: Optional[str] = None
    resolution_reason: Optional[str] = None


class DecisionItemResolve(BaseSchema):
    action: str
    version: int
    final_category_id: Optional[str] = None
    reason: Optional[str] = None


class DecisionItemResponse(DecisionItemBase):
    id: str
    version: int
    created_at: datetime
    updated_at: datetime

class DecisionQueueCounts(BaseSchema):
    classification: int = 0
    new_supplier: int = 0
    supplier_match: int = 0
    total_open: int = 0
    spend_signals: int = 0

class TransactionClassificationCorrect(BaseSchema):
    final_category_id: str
    reason: str


class ClassificationDecisionOut(BaseSchema):
    id: str
    transaction_id: str
    suggested_category_id: Optional[str] = None
    final_category_id: Optional[str] = None
    origin: str
    confidence: Optional[float] = None
    model_version: Optional[str] = None
    rule_id: Optional[str] = None
    rule_version: Optional[int] = None
    actor_user_id: Optional[str] = None
    reason: Optional[str] = None
    correlation_id: Optional[str] = None
    created_at: datetime

class ClassificationReviewTransaction(BaseSchema):
    id: str
    posting_date: Optional[datetime] = None
    description: Optional[str] = None
    raw_supplier_name: Optional[str] = None
    normalized_supplier_id: Optional[str] = None
    gl_code: Optional[str] = None
    source_id: Optional[str] = None
    source_name: Optional[str] = None
    business_unit_id: Optional[str] = None
    native_amount: Optional[float] = None
    native_currency: Optional[str] = None
    reporting_amount: Optional[float] = None
    reporting_currency: Optional[str] = None
    invoice_number: Optional[str] = None
    po_number: Optional[str] = None
    data_quality_status: Optional[str] = None


class PatternGroup(BaseSchema):
    key: str
    supplier_name: Optional[str] = None
    proposed_category_name: Optional[str] = None
    proposed_category_id: Optional[str] = None
    normalized_supplier_id: Optional[str] = None
    count: int = 0
    combined_spend: float = 0.0
    confidence_min: Optional[float] = None
    confidence_max: Optional[float] = None
    accepted_rate: Optional[float] = None
    ids: List[str] = []

class SimilarPatternInfo(BaseSchema):
    count: int = 0
    accepted: int = 0
    corrected: int = 0
    accepted_rate: Optional[float] = None


class RecommendedScore(BaseSchema):
    urgency: float
    materiality: float
    uncertainty: float
    similarity: float
    score: float

class ClassificationReviewItem(BaseSchema):
    id: str
    status: str
    priority: int = 5
    assigned_to: Optional[str] = None
    created_at: datetime
    transaction: Optional[ClassificationReviewTransaction] = None
    proposed_category_id: Optional[str] = None
    proposed_category_name: Optional[str] = None
    current_category_id: Optional[str] = None
    current_category_name: Optional[str] = None
    confidence: Optional[float] = None
    failure: Optional[str] = None
    synthetic: bool = True
    model_version: Optional[str] = None
    rule_id: Optional[str] = None
    pattern_key: str
    similar: SimilarPatternInfo
    is_new_pattern: bool = True
    recommended: Optional[RecommendedScore] = None

class ClassificationReviewListResponse(BaseSchema):
    items: List[ClassificationReviewItem]
    total: int
    groups: List[PatternGroup] = []
    view: str
    bounded: bool = False


class AiReason(BaseSchema):
    label: str
    basis: str


class ConfidenceFactor(BaseSchema):
    label: str
    level: Literal["High", "Medium", "Low", "None"]
    detail: str


class ImpactContext(BaseSchema):
    amount: Optional[float] = None
    currency: Optional[str] = None
    pct_of_workspace: Optional[float] = None
    pct_of_supplier: Optional[float] = None
    pct_of_category: Optional[float] = None


class SimilarDecisionSample(BaseSchema):
    transaction_id: Optional[str] = None
    posting_date: Optional[datetime] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    origin: Optional[str] = None
    final_category_id: Optional[str] = None
    final_category_name: Optional[str] = None
    suggested_category_id: Optional[str] = None
    suggested_category_name: Optional[str] = None

class SimilarDecisionsDetail(BaseSchema):
    count: int = 0
    accepted: int = 0
    corrected: int = 0
    accepted_rate: Optional[float] = None
    samples: List[SimilarDecisionSample] = []


class RelatedSignal(BaseSchema):
    id: str
    title: str
    signal_type: str
    severity: str
    status: str


class ClassificationReviewContext(BaseSchema):
    decision_item_id: str
    status: str
    created_at: datetime
    evidence: dict = {}
    transaction: Optional[ClassificationReviewTransaction] = None
    proposed_category: Optional[dict] = None  # {id, name}
    current_category: Optional[dict] = None
    ai_reasons: List[AiReason] = []
    confidence_factors: List[ConfidenceFactor] = []
    impact: ImpactContext
    similar_decisions: SimilarDecisionsDetail
    related_signals: List[RelatedSignal] = []
    reporting_currency: str = "USD"