from abc import ABC, abstractmethod

class AnalyticsService(ABC):
    """
    Abstract interface for Analytics operations.
    """
    @abstractmethod
    async def get_spend_summary(self) -> dict:
        """
        Retrieves a summary of the spend analytics.
        """
        pass
