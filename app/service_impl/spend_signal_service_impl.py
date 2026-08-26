from app.schemas.spend_signal import (
    SpendSignalListItem,
    SpendSignalDetail,
    SpendSignalCounts,
    SpendSignalQueueResponse,
    SpendSignalResolve,
    SpendSignalResolveResult,
)

from decimal import Decimal
from typing import List, Optional, cast
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.spend_signal_service import SpendSignalService
from app.repositories.spend_signal_repository import SpendSignalRepository
from app.repositories.sourcing_opportunity_repository import SourcingOpportunityRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.transaction_repository import TransactionRepository
from app.core.ids import generate_id
from app.core.enums import SIGNAL_DISMISSAL_REASONS
from app.schemas.spend_signal import (
    SpendSignalListItem,
    SpendSignalDetail,
    SpendSignalCounts,
    SpendSignalQueueResponse,
    SpendSignalResolve,
    SpendSignalResolveResult,
)
import json


class SpendSignalNotFoundError(Exception):
    pass


class SpendSignalStaleError(Exception):
    pass


class SpendSignalAlreadyConvertedError(Exception):
    pass


class InvalidDismissalReasonError(Exception):
    pass


class SpendSignalServiceImpl(SpendSignalService):
    def __init__(self, session: AsyncSession):
        self.session = session
        self.signal_repo = SpendSignalRepository(session)
        self.opportunity_repo = SourcingOpportunityRepository(session)
        self.audit_repo = AuditRepository(session)
        self.transaction_repo = TransactionRepository(session)

    async def list_signals(
        self, workspace_id: str, status: Optional[List[str]], signal_type: Optional[List[str]], search: Optional[str] = None
    ) -> SpendSignalQueueResponse:
        signals = await self.signal_repo.find_queue(workspace_id, status, signal_type, search)
        counts_raw = await self.signal_repo.count_by_status(workspace_id)

        items = [
            SpendSignalListItem(
                id=cast(str, s.id),
                signal_type=cast(str, s.signal_type),
                scope_type=cast(str, s.scope_type),
                scope_id=cast(Optional[str], s.scope_id),
                scope_name=cast(Optional[str], s.scope_name),
                status=cast(str, s.status),
                severity=cast(str, s.severity),
                title=cast(str, s.title),
                summary=cast(Optional[str], s.summary),
                triggered_at=cast(datetime, s.triggered_at),
            )
            for s in signals
        ]

        return SpendSignalQueueResponse(
            items=items,
            counts=SpendSignalCounts(
                open=counts_raw.get("OPEN", 0),
                reviewed=counts_raw.get("REVIEWED", 0),
                dismissed=counts_raw.get("DISMISSED", 0),
                converted=counts_raw.get("CONVERTED_TO_SOURCING_OPPORTUNITY", 0),
            ),
        )

    async def get_signal(self, workspace_id: str, signal_id: str) -> SpendSignalDetail:
        s = await self.signal_repo.find_one_in_workspace(workspace_id, signal_id)
        if s is None:
            raise SpendSignalNotFoundError(signal_id)

        def parse(raw):
            if not raw:
                return {}
            return json.loads(raw) if isinstance(raw, str) else raw

        return SpendSignalDetail(
            id=cast(str, s.id),
            signal_type=cast(str, s.signal_type),
            scope_type=cast(str, s.scope_type),
            scope_id=cast(Optional[str], s.scope_id),
            scope_name=cast(Optional[str], s.scope_name),
            status=cast(str, s.status),
            severity=cast(str, s.severity),
            title=cast(str, s.title),
            summary=cast(Optional[str], s.summary),
            current_value=(
                float(cast(Decimal, s.current_value)) if s.current_value is not None else None
            ),
            comparison_value=(
                float(cast(Decimal, s.comparison_value))
                if s.comparison_value is not None
                else None
            ),
            evaluation_window_start=cast(Optional[datetime], s.evaluation_window_start),
            evaluation_window_end=cast(Optional[datetime], s.evaluation_window_end),
            triggered_at=cast(datetime, s.triggered_at),
            assigned_to=cast(Optional[str], s.assigned_to),
            resolved_at=cast(Optional[datetime], s.resolved_at),
            resolved_by=cast(Optional[str], s.resolved_by),
            resolution_reason=cast(Optional[str], s.resolution_reason),
            resolution_notes=cast(Optional[str], s.resolution_notes),
            converted_opportunity_id=cast(Optional[str], s.converted_opportunity_id),
            evidence=parse(s.evidence),
            policy_snapshot=parse(s.policy_snapshot),
        )

    async def resolve_signal(
        self,
        workspace_id: str,
        signal_id: str,
        payload: SpendSignalResolve,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> SpendSignalResolveResult:
        signal = await self.signal_repo.find_one_in_workspace(workspace_id, signal_id)
        if signal is None:
            raise SpendSignalNotFoundError(signal_id)

        current_status = cast(str, signal.status)
        if current_status != payload.expected_status:
            raise SpendSignalStaleError(
                "This signal has been updated by another action. Please refresh."
            )

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if payload.action == "reviewed":
            await self.signal_repo.update(
                signal_id,
                {
                    "status": "REVIEWED",
                    "resolved_at": now,
                    "resolved_by": actor_id,
                    "resolution_reason": None,
                    "resolution_notes": payload.notes,
                },
            )
            await self.audit_repo.log(
                workspace_id=workspace_id,
                event_type="SIGNAL_REVIEWED",
                object_type="SpendSignal",
                object_id=signal_id,
                actor_id=actor_id,
                actor_role=actor_role,
                new_value=json.dumps({"notes": payload.notes}),
                reason="Reviewed",
            )
            return SpendSignalResolveResult(id=signal_id, status="REVIEWED")

        if payload.action == "dismiss":
            if not payload.reason or payload.reason not in SIGNAL_DISMISSAL_REASONS:
                raise InvalidDismissalReasonError(
                    "A controlled dismissal reason is required."
                )
            await self.signal_repo.update(
                signal_id,
                {
                    "status": "DISMISSED",
                    "resolved_at": now,
                    "resolved_by": actor_id,
                    "resolution_reason": payload.reason,
                    "resolution_notes": payload.notes,
                },
            )
            await self.audit_repo.log(
                workspace_id=workspace_id,
                event_type="SIGNAL_DISMISSED",
                object_type="SpendSignal",
                object_id=signal_id,
                actor_id=actor_id,
                actor_role=actor_role,
                new_value=json.dumps({"reason": payload.reason, "notes": payload.notes}),
                reason=payload.reason,
            )
            return SpendSignalResolveResult(
                id=signal_id, status="DISMISSED", reason=payload.reason
            )

        # action == "sourcing"
        if signal.converted_opportunity_id:
            raise SpendSignalAlreadyConvertedError(
                cast(str, signal.converted_opportunity_id)
            )

        def parse(raw):
            if not raw:
                return {}
            return json.loads(raw) if isinstance(raw, str) else raw

        evidence = parse(signal.evidence)
        scope_type = cast(str, signal.scope_type)
        category_id = (
            cast(Optional[str], signal.scope_id)
            if scope_type == "CATEGORY"
            else evidence.get("categoryId")
        )
        owner = payload.owner or actor_id

        snapshot = {
            "signalType": signal.signal_type,
            "signalTitle": signal.title,
            "signalSummary": signal.summary,
            "signalSeverity": signal.severity,
            "categoryId": category_id,
            "evaluationWindowStart": str(signal.evaluation_window_start),
            "evaluationWindowEnd": str(signal.evaluation_window_end),
            "detectedAt": str(signal.triggered_at),
            "evidence": evidence,
        }

        opportunity = await self.opportunity_repo.create(
            {
                "id": generate_id(),
                "workspace_id": workspace_id,
                "title": signal.title,
                "category_id": category_id,
                "originating_signal_id": signal_id,
                "status": "NEEDS_REVIEW",
                "owner": owner,
                "original_snapshot": json.dumps(snapshot),
                "current_metrics": json.dumps(snapshot),
                "notes": payload.notes,
            }
        )
        opportunity_id = cast(str, opportunity.id)

        await self.signal_repo.update(
            signal_id,
            {
                "status": "CONVERTED_TO_SOURCING_OPPORTUNITY",
                "resolved_at": now,
                "resolved_by": actor_id,
                "converted_opportunity_id": opportunity_id,
            },
        )
        await self.audit_repo.log(
            workspace_id=workspace_id,
            event_type="SIGNAL_CONVERTED",
            object_type="SpendSignal",
            object_id=signal_id,
            actor_id=actor_id,
            actor_role=actor_role,
            new_value=json.dumps({"opportunityId": opportunity_id, "categoryId": category_id}),
            reason=payload.notes or "Converted to sourcing opportunity",
        )

        return SpendSignalResolveResult(
            id=signal_id,
            status="CONVERTED_TO_SOURCING_OPPORTUNITY",
            opportunity_id=opportunity_id,
        )