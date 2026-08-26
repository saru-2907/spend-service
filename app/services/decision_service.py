from abc import ABC, abstractmethod
from typing import List, Optional
from app.schemas.decision_item import (
    DecisionItemResponse,
    DecisionItemResolve,
    DecisionQueueCounts,
    TransactionClassificationCorrect,
    ClassificationDecisionOut,
    ClassificationReviewListResponse,
)


class DecisionService(ABC):
    @abstractmethod
    async def list_queue(
        self,
        workspace_id: str,
        type: Optional[str],
        status: Optional[str],
        assigned_to: Optional[str],
        skip: int,
        take: int,
    ) -> List[DecisionItemResponse]:
        pass

    @abstractmethod
    async def get_counts(self, workspace_id: str) -> DecisionQueueCounts:
        pass

    @abstractmethod
    async def get_item(self, workspace_id: str, item_id: str) -> DecisionItemResponse:
        pass

    @abstractmethod
    async def resolve_item(
        self,
        workspace_id: str,
        item_id: str,
        payload: DecisionItemResolve,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> DecisionItemResponse:
        pass

    @abstractmethod
    async def correct_transaction_classification(
        self,
        workspace_id: str,
        transaction_id: str,
        payload: TransactionClassificationCorrect,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> ClassificationDecisionOut:
        pass

    @abstractmethod
    async def get_classification_history(
        self, workspace_id: str, transaction_id: str
    ) -> List[ClassificationDecisionOut]:
        pass

    @abstractmethod
    async def get_classification_review_items(
        self, workspace_id: str
    ) -> ClassificationReviewListResponse:
        pass