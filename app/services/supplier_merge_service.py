from abc import ABC, abstractmethod
from decimal import Decimal
from typing import List, Optional

from app.schemas.supplier_merge_suggestion import (
    SupplierMergeSuggestionDecision,
    SupplierMergeSuggestionResponse,
)


class SupplierMergeService(ABC):
    """
    Abstract interface for supplier consolidation (merge suggestion) alerts.
    """

    @abstractmethod
    async def list_suggestions(
        self,
        status: Optional[str] = None,
        min_score: Optional[Decimal] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SupplierMergeSuggestionResponse]:
        """
        Returns consolidation suggestions, optionally filtered.
        """
        pass

    @abstractmethod
    async def get_suggestion(
        self, suggestion_id: str
    ) -> Optional[SupplierMergeSuggestionResponse]:
        """
        Returns a single suggestion by id, or None when it does not exist.
        """
        pass

    @abstractmethod
    async def decide_suggestion(
        self, suggestion_id: str, payload: SupplierMergeSuggestionDecision
    ) -> Optional[SupplierMergeSuggestionResponse]:
        """
        Approves or rejects a suggested merge and records who decided.
        """
        pass
