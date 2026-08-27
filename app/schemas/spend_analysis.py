from datetime import datetime
from typing import List, Optional

from app.schemas.base import BaseSchema


class SpendAnalysisOverviewResponse(BaseSchema):
    total_spend: float
    total_spend_prior: Optional[float] = None
    total_spend_change_pct: Optional[float] = None

    # SPEND-001: Classification Coverage uses absolute-value sums for both
    # numerator and denominator, same rule as the Dashboard (DASH-005).
    classified_spend: float
    ingested_canonical_spend: float
    classification_coverage_pct: float

    addressable_spend: float
    non_addressable_spend: float
    unreviewed_spend: float

    tail_spend: float
    tail_spend_pct: float
    tail_supplier_count: int


class TrustContextResponse(BaseSchema):
    data_as_of: Optional[datetime] = None
    stale_source_count: int
    total_source_count: int
    reconciliation_exception_count: int
    error_source_count: int
    is_synthetic_classifier: bool


class MonthlyTrendPoint(BaseSchema):
    year: int
    month: int
    amount: float


class MonthlyTrendResponse(BaseSchema):
    points: List[MonthlyTrendPoint]


class TopCategoryItem(BaseSchema):
    category_id: str
    category_name: str
    amount: float
    percentage: float


class TopCategoriesResponse(BaseSchema):
    total_spend: float
    items: List[TopCategoryItem]


class TopSupplierItem(BaseSchema):
    supplier_id: str
    supplier_name: str
    amount: float
    percentage: float


class TopSuppliersResponse(BaseSchema):
    total_spend: float
    items: List[TopSupplierItem]


class AddressabilityDetailedBucket(BaseSchema):
    label: str
    amount: float
    percentage: float


class AddressabilityDetailedResponse(BaseSchema):
    total_spend: float
    addressable: AddressabilityDetailedBucket
    non_addressable: AddressabilityDetailedBucket
    unreviewed: AddressabilityDetailedBucket
    unmapped: AddressabilityDetailedBucket


class FilterOption(BaseSchema):
    id: str
    name: str


class SpendAnalysisFiltersResponse(BaseSchema):
    categories: List[FilterOption]
    suppliers: List[FilterOption]
    business_units: List[str]


class CategoryNode(BaseSchema):
    category_id: str
    category_name: str
    level: int
    parent_category_id: Optional[str] = None

    total_spend: float
    percentage: float
    transaction_count: int
    supplier_count: int

    # SPEND-004: "Mixed" when children disagree, "Unreviewed" when no
    # usable policy applies - never inferred from a single child's state.
    addressability_status: str

    tail_spend: float
    trend_pct: Optional[float] = None

    children: List["CategoryNode"] = []


CategoryNode.model_rebuild()


class ByCategoryResponse(BaseSchema):
    total_spend: float
    categories: List[CategoryNode]


class SupplierRow(BaseSchema):
    supplier_id: str
    supplier_name: str
    total_spend: float
    percentage: float
    transaction_count: int
    categories: List[str]
    business_units: List[str]
    trend_pct: Optional[float] = None
    is_tail: bool


class BySupplierResponse(BaseSchema):
    total_spend: float
    top_supplier_share_pct: float
    top_5_supplier_share_pct: float
    active_supplier_count: int
    tail_supplier_count: int
    suppliers: List[SupplierRow]


class OrganizationVisibility(BaseSchema):
    is_configured: bool
    visibility_pct: Optional[float] = None
    message: str


class BusinessUnitRow(BaseSchema):
    business_unit_id: str
    total_spend: float
    percentage: float
    supplier_count: int
    category_count: int
    transaction_count: int
    addressable_spend: float
    tail_spend: float
    trend_pct: Optional[float] = None


class ByOrganizationResponse(BaseSchema):
    total_spend: float
    visibility: OrganizationVisibility
    business_units: List[BusinessUnitRow]
