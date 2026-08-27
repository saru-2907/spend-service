from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from app.schemas.spend_analysis import (
    AddressabilityDetailedResponse,
    ByCategoryResponse,
    ByOrganizationResponse,
    BySupplierResponse,
    MonthlyTrendResponse,
    SpendAnalysisFiltersResponse,
    SpendAnalysisOverviewResponse,
    TopCategoriesResponse,
    TopSuppliersResponse,
    TrustContextResponse,
)


class SpendAnalysisService(ABC):
    """
    Abstract interface for the Spend Analysis workspace's Overview tab
    (S360-SPEND-001): KPI overview, trust context, monthly trend, top
    categories/suppliers, addressability breakdown, and filter options.
    """

    @abstractmethod
    async def get_overview(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> SpendAnalysisOverviewResponse:
        pass

    @abstractmethod
    async def get_trust_context(self, workspace_id: str) -> TrustContextResponse:
        pass

    @abstractmethod
    async def get_monthly_trend(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> MonthlyTrendResponse:
        pass

    @abstractmethod
    async def get_top_categories(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
        limit: int,
    ) -> TopCategoriesResponse:
        pass

    @abstractmethod
    async def get_top_suppliers(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
        limit: int,
    ) -> TopSuppliersResponse:
        pass

    @abstractmethod
    async def get_addressability(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> AddressabilityDetailedResponse:
        pass

    @abstractmethod
    async def get_filters(self, workspace_id: str) -> SpendAnalysisFiltersResponse:
        pass

    @abstractmethod
    async def get_by_category(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> ByCategoryResponse:
        pass

    @abstractmethod
    async def get_by_supplier(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> BySupplierResponse:
        pass

    @abstractmethod
    async def get_by_organization(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> ByOrganizationResponse:
        pass
