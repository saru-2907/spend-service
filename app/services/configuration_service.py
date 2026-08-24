from abc import ABC, abstractmethod
from typing import List, Optional

from app.schemas.classification import (
    ClassificationRuleResponse,
    ClassificationRuleUpdate,
)


class ConfigurationService(ABC):
    """
    Abstract interface for global business configuration (classification rules,
    precedence ranks, validation settings).
    """

    @abstractmethod
    async def list_rules(
        self,
        status: Optional[str] = None,
        target_category_id: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[ClassificationRuleResponse]:
        """
        Returns classification rules ordered by precedence rank.
        """
        pass

    @abstractmethod
    async def get_rule(self, rule_id: str) -> Optional[ClassificationRuleResponse]:
        """
        Returns a single rule by id, or None when it does not exist.
        """
        pass

    @abstractmethod
    async def update_rule(
        self, rule_id: str, payload: ClassificationRuleUpdate
    ) -> Optional[ClassificationRuleResponse]:
        """
        Applies a partial update and bumps the rule version.
        """
        pass
