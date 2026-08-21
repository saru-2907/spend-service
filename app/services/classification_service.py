from abc import ABC, abstractmethod

class ClassificationService(ABC):
    """
    Abstract interface for Classification operations.
    """
    @abstractmethod
    async def get_rules(self) -> dict:
        """
        Retrieves classification rules.
        """
        pass
