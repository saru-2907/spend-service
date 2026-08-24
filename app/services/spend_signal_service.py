from abc import ABC, abstractmethod
from typing import List, Optional

from app.schemas.spend_signal import SpendSignalResponse


class SpendSignalService(ABC):
    """
    Abstract interface for Spend Signal (spike detection) operations.
    """

    @abstractmethod
    async def list_signals(
        self,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        signal_type: Optional[str] = None,
        skip: int = 0,
        take: int = 50,
    ) -> List[SpendSignalResponse]:
        """
        Returns spend signals, optionally filtered.
        """
        pass

    @abstractmethod
    async def get_signal(self, signal_id: str) -> Optional[SpendSignalResponse]:
        """
        Returns a single signal by id, or None when it does not exist.
        """
        pass

    @abstractmethod
    async def resolve_signal(
        self,
        signal_id: str,
        resolved_by: str,
        resolution_reason: Optional[str] = None,
        resolution_notes: Optional[str] = None,
    ) -> Optional[SpendSignalResponse]:
        """
        Marks a signal resolved and stamps who closed it.
        """
        pass
