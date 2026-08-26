from abc import ABC, abstractmethod
from typing import Optional

from app.schemas.dashboard import (
    AddressabilityResponse,
    DashboardOverviewResponse,
    NeedsAttentionResponse,
    SpendByCategoryResponse,
    SpendTrendResponse,
    SupplierConcentrationResponse,
    TailSpendDriversResponse,
    TimeRangesResponse,
)


class DashboardService(ABC):
    """
    Abstract interface for the executive Dashboard's read-only analytics
    endpoints (overview KPIs, spend trend, needs-attention queue, spend
    by category, and the supported time-range filters).
    """

    @abstractmethod
    async def get_overview(
        self, workspace_id: str, range_key: Optional[str]
    ) -> DashboardOverviewResponse:
        pass

    @abstractmethod
    async def get_spend_trend(
        self, workspace_id: str, years: Optional[list[int]] = None
    ) -> SpendTrendResponse:
        pass

    @abstractmethod
    async def get_needs_attention(self, workspace_id: str) -> NeedsAttentionResponse:
        pass

    @abstractmethod
    async def get_spend_by_category(
        self, workspace_id: str, range_key: Optional[str]
    ) -> SpendByCategoryResponse:
        pass

    @abstractmethod
    def get_time_ranges(self) -> TimeRangesResponse:
        pass

    @abstractmethod
    async def get_addressability(
        self, workspace_id: str, range_key: Optional[str]
    ) -> AddressabilityResponse:
        pass

    @abstractmethod
    async def get_supplier_concentration(
        self, workspace_id: str, range_key: Optional[str]
    ) -> SupplierConcentrationResponse:
        pass

    @abstractmethod
    async def get_tail_spend_drivers(
        self, workspace_id: str, range_key: Optional[str]
    ) -> TailSpendDriversResponse:
        pass
