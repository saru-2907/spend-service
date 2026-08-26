from abc import ABC, abstractmethod
from typing import List, Optional
from app.schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryTreeNode,
    CategoryImpactPreview,
    TaxonomySummary
)


class TaxonomyService(ABC):
    """
    Abstract interface for Taxonomy Governance operations.
    """

    @abstractmethod
    async def get_tree(self, workspace_id: str) -> List[CategoryTreeNode]:
        pass

    @abstractmethod
    async def create_category(
        self, workspace_id: str, payload: CategoryCreate, actor_id: Optional[str]
    ) -> CategoryResponse:
        pass

    @abstractmethod
    async def update_category(
        self,
        workspace_id: str,
        category_id: str,
        payload: CategoryUpdate,
        actor_id: Optional[str],
    ) -> CategoryResponse:
        pass

    @abstractmethod
    async def deactivate_category(
        self, workspace_id: str, category_id: str, actor_id: Optional[str]
    ) -> CategoryResponse:
        pass

    @abstractmethod
    async def get_impact_preview(
        self, workspace_id: str, category_id: str
    ) -> CategoryImpactPreview:
        pass

    @abstractmethod
    async def get_summary(self, workspace_id: str) -> TaxonomySummary:
        pass