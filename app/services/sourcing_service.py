from abc import ABC, abstractmethod
from typing import List, Optional

from app.schemas.sourcing_opportunity import (
    SourcingOpportunityResponse,
    SourcingOpportunityUpdate,
)


class SourcingService(ABC):
    """
    Abstract interface for Sourcing Opportunity operations.
    """

    @abstractmethod
    async def list_opportunities(
        self,
        status: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SourcingOpportunityResponse]:
        """
        Returns sourcing opportunities, optionally filtered by status.
        """
        pass

    @abstractmethod
    async def get_opportunity(
        self, opportunity_id: str
    ) -> Optional[SourcingOpportunityResponse]:
        """
        Returns a single opportunity by id, or None when it does not exist.
        """
        pass

    @abstractmethod
    async def update_opportunity(
        self, opportunity_id: str, payload: SourcingOpportunityUpdate
    ) -> Optional[SourcingOpportunityResponse]:
        """
        Applies a partial update (status, owner, notes, metrics).
        """
        pass
