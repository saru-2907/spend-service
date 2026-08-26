from datetime import datetime
from typing import List, Optional

from app.schemas.base import BaseSchema


class DashboardOverviewResponse(BaseSchema):
    data_as_of: Optional[datetime] = None
    stale_source_count: int
    reconciliation_exception_count: int
    error_source_count: int
    is_synthetic_classifier: bool

    total_spend: float
    total_spend_change_pct: Optional[float] = None

    addressable_spend: float
    addressable_spend_pct: float

    tail_spend: float
    tail_supplier_count: int

    # DASH-005: Classification Coverage is defined as |classified spend| /
    # |ingested canonical spend| - both fields below are absolute-value sums,
    # not the signed/net totals used elsewhere on this response (e.g. total_spend).
    classified_spend: float
    ingested_canonical_spend: float
    classification_coverage_pct: float


class SpendTrendPoint(BaseSchema):
    month: int
    amount: float


class SpendTrendSeries(BaseSchema):
    year: int
    points: List[SpendTrendPoint]


class SpendTrendResponse(BaseSchema):
    series: List[SpendTrendSeries]


class NeedsAttentionResponse(BaseSchema):
    classification_reviews: int
    new_supplier_reviews: int
    supplier_match_reviews: int
    stale_sources: int
    reconciliation_exceptions: int
    error_sources: int
    spend_signals: int
    total: int


class CategorySpendItem(BaseSchema):
    category_id: str
    category_name: str
    amount: float
    percentage: float


class SpendByCategoryResponse(BaseSchema):
    total_spend: float
    items: List[CategorySpendItem]


class TimeRangeOption(BaseSchema):
    key: str
    label: str


class TimeRangesResponse(BaseSchema):
    default_key: str
    options: List[TimeRangeOption]


class AddressabilityBucket(BaseSchema):
    label: str
    amount: float
    percentage: float


class AddressabilityResponse(BaseSchema):
    total_spend: float
    addressable: AddressabilityBucket
    non_addressable: AddressabilityBucket
    unmapped: AddressabilityBucket


class SupplierConcentrationPoint(BaseSchema):
    rank: int
    supplier_id: str
    supplier_name: str
    amount: float
    cumulative_amount: float
    cumulative_percentage: float


class SupplierConcentrationResponse(BaseSchema):
    total_spend: float
    top_n_share_pct: float
    top_n: int
    points: List[SupplierConcentrationPoint]


class TailSpendDriverItem(BaseSchema):
    category_id: str
    category_name: str
    amount: float
    percentage: float


class TailSpendDriversResponse(BaseSchema):
    tail_spend: float
    tail_supplier_count: int
    drivers: List[TailSpendDriverItem]
