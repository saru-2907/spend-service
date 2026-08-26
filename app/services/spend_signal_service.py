from abc import ABC, abstractmethod
from typing import List, Optional
from app.schemas.spend_signal import (
    SpendSignalQueueResponse,
    SpendSignalDetail,
    SpendSignalResolve,
    SpendSignalResolveResult,
)


class SpendSignalService(ABC):
    @abstractmethod
    async def list_signals(
        self, workspace_id: str, status: Optional[List[str]], signal_type: Optional[List[str]]
    ) -> SpendSignalQueueResponse:
        pass

    @abstractmethod
    async def get_signal(self, workspace_id: str, signal_id: str) -> SpendSignalDetail:
        pass

    @abstractmethod
    async def resolve_signal(
        self,
        workspace_id: str,
        signal_id: str,
        payload: SpendSignalResolve,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> SpendSignalResolveResult:
        pass