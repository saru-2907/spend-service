import json
from typing import List, Optional, cast
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.decision_item_repository import DecisionItemRepository
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.supplier_alias_repository import SupplierAliasRepository
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.audit_repository import AuditRepository
from app.core.ids import generate_id
from app.schemas.supplier import (
    SupplierMatchProfile,
    SupplierMatchEvidence,
    SupplierMatchReviewItem,
    SupplierMatchQueueResponse,
    RecentlyResolvedItem,
    SupplierMergeImpactPreview,
    SupplierMatchResolve,
    SupplierMatchResolveResult,
)


class DecisionItemNotFoundError(Exception):
    pass


class StaleWriteError(Exception):
    pass


class InvalidActionError(Exception):
    pass


class SupplierNotFoundError(Exception):
    pass


class SupplierAlreadyMergedError(Exception):
    pass


class SupplierMergeCycleError(Exception):
    pass


def resolve_merged_supplier_id(
    supplier_id: Optional[str], supplier_map: dict, depth_limit: int = 20
) -> Optional[str]:
    """Chase merged_into_supplier_id to the ultimate surviving identity."""
    if not supplier_id:
        return None
    cur = supplier_id
    depth = 0
    while depth < depth_limit:
        s = supplier_map.get(cur)
        into = cast(Optional[str], s.merged_into_supplier_id) if s else None
        if not into or into == cur:
            return cur
        cur = into
        depth += 1
    return cur


class SupplierMatchServiceImpl:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.decision_repo = DecisionItemRepository(session)
        self.supplier_repo = SupplierRepository(session)
        self.alias_repo = SupplierAliasRepository(session)
        self.transaction_repo = TransactionRepository(session)
        self.audit_repo = AuditRepository(session)

    def _build_profile(
        self, supplier_id: str, supplier_map: dict, aliases: list, transactions: list
    ) -> SupplierMatchProfile:
        s = supplier_map.get(supplier_id)
        txns = [
            t for t in transactions
            if cast(Optional[str], t.normalized_supplier_id) == supplier_id
        ]
        supplier_aliases = [a for a in aliases if cast(str, a.supplier_id) == supplier_id]
        parent_id = cast(Optional[str], s.parent_supplier_id) if s else None
        parent = supplier_map.get(parent_id) if parent_id else None

        return SupplierMatchProfile(
            id=supplier_id,
            display_name=cast(Optional[str], s.display_name) if s else None,
            legal_name=cast(Optional[str], s.legal_name) if s else None,
            country=cast(Optional[str], s.country) if s else None,
            status=cast(Optional[str], s.status) if s else None,
            spend=sum(float(t.reporting_amount or 0) for t in txns),
            transaction_count=len(txns),
            alias_raw_names=[cast(str, a.raw_name) for a in supplier_aliases],
            source_ids=list({cast(str, t.source_id) for t in txns if t.source_id}),
            category_ids=list({cast(str, t.category_id) for t in txns if t.category_id}),
            parent_supplier_name=(
                cast(str, parent.display_name) if parent is not None else None
            ),
        )

    async def get_queue(self, workspace_id: str) -> SupplierMatchQueueResponse:
        open_items = await self.decision_repo.find_open_supplier_match_items(workspace_id)
        resolved = await self.decision_repo.find_recently_resolved(
            workspace_id, type="SUPPLIER_MATCH", limit=25
        )
        suppliers = await self.supplier_repo.find_all_by_workspace(workspace_id)
        aliases = await self.alias_repo.find_all_by_workspace(workspace_id)
        transactions = await self.transaction_repo.find_all_by_workspace(workspace_id)
        supplier_map = {cast(str, s.id): s for s in suppliers}

        items: List[SupplierMatchReviewItem] = []
        for item in open_items:
            evidence_raw = cast(Optional[str], item.evidence)
            ev = json.loads(evidence_raw) if evidence_raw else {}
            a_id, b_id = ev.get("supplierAId"), ev.get("supplierBId")
            if not a_id or not b_id:
                continue
            items.append(
                SupplierMatchReviewItem(
                    id=cast(str, item.id),
                    status=cast(str, item.status),
                    priority=cast(Optional[int], item.priority),
                    assigned_to=cast(Optional[str], item.assigned_to),
                    created_at=cast(datetime, item.created_at),
                    evidence=SupplierMatchEvidence(
                        supplier_a=self._build_profile(a_id, supplier_map, aliases, transactions),
                        supplier_b=self._build_profile(b_id, supplier_map, aliases, transactions),
                        reasons=ev.get("reasons", []),
                        score=ev.get("score", 0.0),
                    ),
                )
            )

        recently_resolved = [
            RecentlyResolvedItem(
                id=cast(str, d.id),
                status=cast(str, d.status),
                resolution=cast(Optional[str], d.resolution),
                resolution_reason=cast(Optional[str], d.resolution_reason),
                resolved_at=cast(Optional[datetime], d.resolved_at),
                resolved_by=cast(Optional[str], d.resolved_by),
                summary=(
                    (json.loads(cast(str, d.evidence)).get("supplierAName")
                     or "(supplier match)")
                    if d.evidence else "(supplier match)"
                ),
            )
            for d in resolved
        ]

        return SupplierMatchQueueResponse(
            open_count=len(items), items=items, recently_resolved=recently_resolved
        )

    async def resolve_supplier_match(
        self,
        workspace_id: str,
        item_id: str,
        payload: SupplierMatchResolve,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> SupplierMatchResolveResult:
        item = await self.decision_repo.find_one_in_workspace(workspace_id, item_id)
        if item is None:
            raise DecisionItemNotFoundError(item_id)
        if cast(str, item.type) != "SUPPLIER_MATCH":
            raise InvalidActionError("Decision item is not a supplier-match review")

        current_status = cast(str, item.status)
        if current_status not in ("OPEN", "IN_REVIEW"):
            raise StaleWriteError(
                "This review item is no longer open. Refresh and try again."
            )

        evidence_raw = cast(Optional[str], item.evidence)
        ev = json.loads(evidence_raw) if evidence_raw else {}

        if payload.action == "not_a_match":
            await self.decision_repo.update(
                item_id,
                {
                    "status": "RESOLVED",
                    "resolved_at": datetime.now(timezone.utc).replace(tzinfo=None),
                    "resolved_by": actor_id,
                    "resolution": "NOT_A_MATCH",
                    "resolution_reason": payload.reason or "Not a duplicate supplier",
                },
            )
            await self.audit_repo.log(
                workspace_id=workspace_id,
                event_type="SUPPLIER_MATCH_REJECTED",
                object_type="DecisionItem",
                object_id=item_id,
                actor_id=actor_id,
                actor_role=actor_role,
                previous_value=json.dumps(ev),
                new_value=json.dumps({"resolution": "NOT_A_MATCH"}),
                reason=payload.reason or "Not a duplicate supplier",
                correlation_id=item_id,
            )
            return SupplierMatchResolveResult(
                ok=True,
                action="not_a_match",
                decision_item_id=item_id,
                resolution="NOT_A_MATCH",
            )

        # action == "merge"
        surviving_id = payload.surviving_id or ev.get("supplierAId")
        merged_id = payload.merged_id or ev.get("supplierBId")
        if not surviving_id or not merged_id or surviving_id == merged_id:
            raise InvalidActionError("surviving_id and merged_id must differ")

        a = await self.supplier_repo.find_one_in_workspace(workspace_id, surviving_id)
        b = await self.supplier_repo.find_one_in_workspace(workspace_id, merged_id)
        if a is None:
            raise SupplierNotFoundError(surviving_id)
        if b is None:
            raise SupplierNotFoundError(merged_id)

        if cast(Optional[str], b.merged_into_supplier_id):
            raise SupplierAlreadyMergedError("The merged supplier has already been merged.")
        if cast(Optional[str], a.merged_into_supplier_id):
            raise SupplierAlreadyMergedError(
                "The surviving supplier is itself merged into another; choose the ultimate survivor."
            )

        all_suppliers = await self.supplier_repo.find_all_by_workspace(workspace_id)
        supplier_map = {cast(str, s.id): s for s in all_suppliers}
        if resolve_merged_supplier_id(surviving_id, supplier_map) == merged_id:
            raise SupplierMergeCycleError("Merge would create a cycle")

        aliases = await self.alias_repo.find_all_by_workspace(workspace_id)
        transactions = await self.transaction_repo.find_all_by_workspace(workspace_id)
        merged_aliases = [al for al in aliases if cast(str, al.supplier_id) == merged_id]
        merged_txns = [
            t for t in transactions
            if cast(Optional[str], t.normalized_supplier_id) == merged_id
        ]
        open_di = await self.decision_repo.find_open_by_source(
            workspace_id, "Supplier", merged_id
        )

        impact = SupplierMergeImpactPreview(
            surviving_id=surviving_id,
            merged_id=merged_id,
            surviving_name=cast(Optional[str], a.display_name),
            merged_name=cast(Optional[str], b.display_name),
            aliases_affected=len(merged_aliases),
            transactions_affected=len(merged_txns),
            spend_affected=sum(
                float(cast(Optional[Decimal], t.reporting_amount) or 0) for t in merged_txns
            ),
            categories_affected=list(
                {cast(str, t.category_id) for t in merged_txns if t.category_id}
            ),
            business_units_affected=list(
                {cast(str, t.business_unit_id) for t in merged_txns if t.business_unit_id}
            ),
            open_decision_items_affected=len(open_di),
            merged_supplier_current_status=cast(str, b.status),
        )

        merged_previous_status = cast(Optional[str], b.status) or "NEEDS_REVIEW"

        # Atomic soft merge — aliases/transactions are NOT moved; analytics
        # resolve merged -> survivor by following the pointer.
        await self.supplier_repo.update(
            merged_id, {"merged_into_supplier_id": surviving_id, "status": "INACTIVE"}
        )

        default_reason = f'Merged "{impact.merged_name}" into "{impact.surviving_name}"'
        await self.decision_repo.update(
            item_id,
            {
                "status": "RESOLVED",
                "resolved_at": datetime.now(timezone.utc).replace(tzinfo=None),
                "resolved_by": actor_id,
                "resolution": "MERGED",
                "resolution_reason": payload.reason or default_reason,
            },
        )

        await self.audit_repo.log(
            workspace_id=workspace_id,
            event_type="SUPPLIER_MERGED",
            object_type="Supplier",
            object_id=surviving_id,
            actor_id=actor_id,
            actor_role=actor_role,
            previous_value=json.dumps(
                {
                    "mergedSupplierId": merged_id,
                    "mergedSupplierName": impact.merged_name,
                    "mergedSupplierPreviousStatus": merged_previous_status,
                    "survivingSupplierId": surviving_id,
                    "survivingSupplierName": impact.surviving_name,
                }
            ),
            new_value=json.dumps(
                {
                    "mergedSupplierId": merged_id,
                    "mergedIntoSupplierId": surviving_id,
                    "mergedSupplierNewStatus": "INACTIVE",
                }
            ),
            reason=payload.reason or default_reason,
            correlation_id=item_id,
        )

        return SupplierMatchResolveResult(
            ok=True,
            action="merge",
            surviving_id=surviving_id,
            merged_id=merged_id,
            surviving_name=impact.surviving_name,
            merged_name=impact.merged_name,
            impact=impact,
            decision_item_id=item_id,
            resolution="MERGED",
        )