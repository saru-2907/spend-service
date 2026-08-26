import json
from decimal import Decimal
from typing import List, Optional, cast
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.decision_service import DecisionService
from app.repositories.decision_item_repository import DecisionItemRepository
from app.repositories.classification_repository import ClassificationDecisionRepository
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.supplier_alias_repository import SupplierAliasRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.category_repository import CategoryRepository
from app.core.ids import generate_id

from app.schemas.decision_item import (
    DecisionItemResponse,
    DecisionItemResolve,
    DecisionQueueCounts,
    TransactionClassificationCorrect,
    ClassificationDecisionOut,
    ClassificationReviewTransaction,
    SimilarPatternInfo,
    ClassificationReviewItem,
    ClassificationReviewListResponse,
)
from app.schemas.supplier import (
    NewSupplierEvidence,
    NewSupplierReviewItem,
    RecentlyResolvedItem,
    NewSupplierQueueResponse,
    NewSupplierResolve,
    NewSupplierResolveResult,
)

from app.repositories.spend_signal_repository import SpendSignalRepository

def build_pattern_key(
    supplier_id: Optional[str], raw_name: Optional[str], category_id: Optional[str]
) -> str:
    s = supplier_id or raw_name or "__unknown_supplier__"
    c = category_id or "__no_category__"
    return f"{s}::{c}"

# ── Exceptions ──────────────────────────────────────────────────────────

class DecisionItemNotFoundError(Exception):
    pass


class TransactionNotFoundError(Exception):
    pass


class StaleWriteError(Exception):
    pass


class ReasonRequiredError(Exception):
    pass


class InvalidActionError(Exception):
    pass


class SupplierNotFoundError(Exception):
    pass


class SupplierAlreadyMergedError(Exception):
    pass


class DecisionServiceImpl(DecisionService):
    """
    Concrete implementation of the DecisionService interface.
    Covers three Decision Center tabs owned by this developer:
    Classification, New Suppliers, Supplier Matches (Supplier Matches
    endpoints follow the same pattern as New Suppliers — not yet built).
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.decision_repo = DecisionItemRepository(session)
        self.decision_history_repo = ClassificationDecisionRepository(session)
        self.transaction_repo = TransactionRepository(session)
        self.supplier_repo = SupplierRepository(session)
        self.supplier_alias_repo = SupplierAliasRepository(session)
        self.audit_repo = AuditRepository(session)
        self.category_repo = CategoryRepository(session)
        self.signal_repo = SpendSignalRepository(session)
    # ── Classification tab (US-09 / US-10 / US-12) ──────────────────────

    async def list_queue(
        self,
        workspace_id: str,
        type: Optional[str],
        status: Optional[str],
        assigned_to: Optional[str],
        skip: int,
        take: int,
    ) -> List[DecisionItemResponse]:
        items = await self.decision_repo.find_queue(
            workspace_id, type=type, status=status, assigned_to=assigned_to, skip=skip, take=take
        )
        return [DecisionItemResponse.model_validate(i) for i in items]

    async def get_counts(self, workspace_id: str) -> DecisionQueueCounts:
        owned_types = ["CLASSIFICATION_REVIEW", "NEW_SUPPLIER", "SUPPLIER_MATCH"]
        counts = await self.decision_repo.count_by_type(workspace_id, types=owned_types, status="OPEN")
        signal_counts = await self.signal_repo.count_by_status(workspace_id)  # needs self.signal_repo added to __init__

        return DecisionQueueCounts(
            classification=counts.get("CLASSIFICATION_REVIEW", 0),
            new_supplier=counts.get("NEW_SUPPLIER", 0),
            supplier_match=counts.get("SUPPLIER_MATCH", 0),
            spend_signals=signal_counts.get("OPEN", 0),
            total_open=sum(counts.values()) + signal_counts.get("OPEN", 0),
        )

    async def get_item(self, workspace_id: str, item_id: str) -> DecisionItemResponse:
        item = await self.decision_repo.find_one_in_workspace(workspace_id, item_id)
        if item is None:
            raise DecisionItemNotFoundError(item_id)
        return DecisionItemResponse.model_validate(item)

    async def resolve_item(
        self,
        workspace_id: str,
        item_id: str,
        payload: DecisionItemResolve,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> DecisionItemResponse:
        item = await self.decision_repo.find_one_in_workspace(workspace_id, item_id)
        if item is None:
            raise DecisionItemNotFoundError(item_id)

        # US-10 Scenario 4 — reject stale/concurrent submissions
        if cast(int, item.version) != payload.version:
            raise StaleWriteError(
                "This item was already resolved by someone else. Refresh and try again."
            )

        if payload.action not in ("CONFIRM", "CORRECT"):
            raise InvalidActionError(payload.action)

        # US-10 Scenario 3 — reason is mandatory when correcting
        if payload.action == "CORRECT" and not payload.reason:
            raise ReasonRequiredError("A reason is required when correcting a classification.")

        transaction_id = cast(str, item.source_object_id)
        transaction = await self.transaction_repo.find_one_in_workspace(
            workspace_id, transaction_id
        )
        if transaction is None:
            raise TransactionNotFoundError(transaction_id)

        latest_decision = await self.decision_history_repo.find_latest_by_transaction(
            workspace_id, transaction_id
        )

        if payload.action == "CONFIRM":
            final_category_id = (
                cast(str, latest_decision.final_category_id)
                if latest_decision is not None
                else cast(Optional[str], transaction.category_id)
            )
            new_status = "HUMAN_CONFIRMED"
        else:
            final_category_id = payload.final_category_id
            new_status = "HUMAN_CORRECTED"

        correlation_id = generate_id()

        # Append a NEW ClassificationDecision — never mutate history (INV-046)
        decision_data = {
            "id": generate_id(),
            "workspace_id": workspace_id,
            "transaction_id": transaction_id,
            "suggested_category_id": (
                latest_decision.suggested_category_id if latest_decision else None
            ),
            "final_category_id": final_category_id,
            "origin": "HUMAN",
            "confidence": None,
            "model_version": None,
            "rule_id": None,
            "rule_version": None,
            "actor_user_id": actor_id,
            "reason": payload.reason,
            "correlation_id": correlation_id,
        }
        await self.decision_history_repo.create(decision_data)

        prev_category = cast(Optional[str], transaction.category_id)
        await self.transaction_repo.update(
            transaction_id,
            {
                "category_id": final_category_id,
                "classification_origin": "HUMAN",
                "classification_status": new_status,
            },
        )

        updated_item = await self.decision_repo.update(
            item_id,
            {
                "status": "RESOLVED",
                "resolved_at": datetime.now(timezone.utc).replace(tzinfo=None),
                "resolved_by": actor_id,
                "resolution": payload.action,
                "resolution_reason": payload.reason,
                "version": cast(int, item.version) + 1,
            },
        )

        await self.audit_repo.log(
            workspace_id=workspace_id,
            event_type=(
                "classification_confirmed" if payload.action == "CONFIRM"
                else "classification_corrected"
            ),
            object_type="Transaction",
            object_id=transaction_id,
            actor_id=actor_id,
            actor_role=actor_role,
            previous_value=str(prev_category),
            new_value=str(final_category_id),
            reason=payload.reason,
            correlation_id=correlation_id,
        )

        return DecisionItemResponse.model_validate(updated_item)

    async def correct_transaction_classification(
        self,
        workspace_id: str,
        transaction_id: str,
        payload: TransactionClassificationCorrect,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> ClassificationDecisionOut:
        """
        US-12 — correction from Transaction Explorer drill-down, independent
        of any Decision Center queue item. Reason is always required.
        """
        transaction = await self.transaction_repo.find_one_in_workspace(
            workspace_id, transaction_id
        )
        if transaction is None:
            raise TransactionNotFoundError(transaction_id)

        latest_decision = await self.decision_history_repo.find_latest_by_transaction(
            workspace_id, transaction_id
        )
        prev_category = cast(Optional[str], transaction.category_id)
        correlation_id = generate_id()

        decision_data = {
            "id": generate_id(),
            "workspace_id": workspace_id,
            "transaction_id": transaction_id,
            "suggested_category_id": (
                latest_decision.suggested_category_id if latest_decision else None
            ),
            "final_category_id": payload.final_category_id,
            "origin": "HUMAN",
            "confidence": None,
            "model_version": None,
            "rule_id": None,
            "rule_version": None,
            "actor_user_id": actor_id,
            "reason": payload.reason,
            "correlation_id": correlation_id,
        }
        created = await self.decision_history_repo.create(decision_data)

        # NOTE: per PRD Scenario 2 — correcting a rule-classified transaction
        # changes the transaction only; the rule itself stays active and a
        # "review warning" should surface client-side. This service doesn't
        # deactivate or flag the rule — that's a UI-level warning, not a
        # server-side mutation.
        await self.transaction_repo.update(
            transaction_id,
            {
                "category_id": payload.final_category_id,
                "classification_origin": "HUMAN",
                "classification_status": "HUMAN_CORRECTED",
            },
        )

        await self.audit_repo.log(
            workspace_id=workspace_id,
            event_type="classification_corrected",
            object_type="Transaction",
            object_id=transaction_id,
            actor_id=actor_id,
            actor_role=actor_role,
            previous_value=str(prev_category),
            new_value=str(payload.final_category_id),
            reason=payload.reason,
            correlation_id=correlation_id,
        )

        return ClassificationDecisionOut.model_validate(created)

    async def get_classification_history(
        self, workspace_id: str, transaction_id: str
    ) -> List[ClassificationDecisionOut]:
        transaction = await self.transaction_repo.find_one_in_workspace(
            workspace_id, transaction_id
        )
        if transaction is None:
            raise TransactionNotFoundError(transaction_id)

        history = await self.decision_history_repo.find_history_by_transaction(
            workspace_id, transaction_id
        )
        return [ClassificationDecisionOut.model_validate(d) for d in history]

    async def get_classification_review_items(
        self, workspace_id: str
    ) -> ClassificationReviewListResponse:
        review_items = await self.decision_repo.find_open_classification_reviews(workspace_id)
        transactions = await self.transaction_repo.find_all_by_workspace(workspace_id)
        categories = await self.category_repo.find_all_by_workspace(workspace_id)
        all_decisions = await self.decision_history_repo.find_all_by_workspace(workspace_id)

        tx_by_id = {cast(str, t.id): t for t in transactions}
        cat_by_id = {cast(str, c.id): c for c in categories}

        # ── Similarity aggregation: same supplier + proposed category
        # across all historical decisions -> acceptance/correction rate.
        agg: dict[str, dict] = {}
        for d in all_decisions:
            suggested = cast(Optional[str], d.suggested_category_id)
            if not suggested:
                continue
            tx = tx_by_id.get(cast(str, d.transaction_id))
            supplier_id = cast(Optional[str], tx.normalized_supplier_id) if tx else None
            raw_name = cast(Optional[str], tx.raw_supplier_name) if tx else None
            key = build_pattern_key(supplier_id, raw_name, suggested)
            rec = agg.setdefault(key, {"count": 0, "accepted": 0, "corrected": 0})
            final = cast(Optional[str], d.final_category_id)
            rec["count"] += 1
            if final and final == suggested:
                rec["accepted"] += 1
            elif final and final != suggested:
                rec["corrected"] += 1

        enriched: List[ClassificationReviewItem] = []
        for item in review_items:
            evidence_raw = cast(Optional[str], item.evidence)
            evidence = json.loads(evidence_raw) if evidence_raw else {}

            tx_id = evidence.get("transactionId") or cast(str, item.source_object_id)
            tx = tx_by_id.get(tx_id)

            proposed_category_id = evidence.get("proposedCategoryId")
            proposed_category_name = (
                cast(str, cat_by_id[proposed_category_id].name)
                if proposed_category_id and proposed_category_id in cat_by_id
                else None
            )

            current_category_id = evidence.get("previousCategoryId")
            if not current_category_id and tx:
                tx_category = cast(Optional[str], tx.category_id)
                if tx_category and tx_category != proposed_category_id:
                    current_category_id = tx_category
            current_category_name = (
                cast(str, cat_by_id[current_category_id].name)
                if current_category_id and current_category_id in cat_by_id
                else None
            )

            supplier_id = cast(Optional[str], tx.normalized_supplier_id) if tx else None
            raw_name = cast(Optional[str], tx.raw_supplier_name) if tx else None
            pattern_key = build_pattern_key(supplier_id, raw_name, proposed_category_id)
            similar_rec = agg.get(pattern_key, {"count": 0, "accepted": 0, "corrected": 0})
            accepted_rate = (
                similar_rec["accepted"] / similar_rec["count"]
                if similar_rec["count"] > 0
                else None
            )

            transaction_out = None
            if tx:
                transaction_out = ClassificationReviewTransaction(
                    id=cast(str, tx.id),
                    posting_date=cast(Optional[datetime], tx.posting_date),
                    description=cast(Optional[str], tx.description),
                    raw_supplier_name=cast(Optional[str], tx.raw_supplier_name),
                    normalized_supplier_id=cast(Optional[str], tx.normalized_supplier_id),
                    gl_code=cast(Optional[str], tx.gl_code),
                    source_id=cast(Optional[str], tx.source_id),
                    business_unit_id=cast(Optional[str], tx.business_unit_id),
                    native_amount=(
                        float(cast(Decimal, tx.native_amount))
                        if tx.native_amount is not None
                        else None
                    ),
                    native_currency=cast(Optional[str], tx.native_currency),
                    reporting_amount=(
                        float(cast(Decimal, tx.reporting_amount))
                        if tx.reporting_amount is not None
                        else None
                    ),
                    reporting_currency=cast(Optional[str], tx.reporting_currency),
                    invoice_number=cast(Optional[str], tx.invoice_number),
                    po_number=cast(Optional[str], tx.po_number),
                    data_quality_status=cast(Optional[str], tx.data_quality_status),
                )

            enriched.append(
                ClassificationReviewItem(
                    id=cast(str, item.id),
                    status=cast(str, item.status),
                    priority=cast(int, item.priority) if item.priority is not None else 5,
                    assigned_to=cast(Optional[str], item.assigned_to),
                    created_at=cast(datetime, item.created_at),
                    transaction=transaction_out,
                    proposed_category_id=proposed_category_id,
                    proposed_category_name=proposed_category_name,
                    current_category_id=current_category_id,
                    current_category_name=current_category_name,
                    confidence=evidence.get("confidence"),
                    failure=evidence.get("failure"),
                    synthetic=evidence.get("synthetic", True) is not False,
                    model_version=evidence.get("modelVersion"),
                    rule_id=evidence.get("ruleId"),
                    pattern_key=pattern_key,
                    similar=SimilarPatternInfo(
                        count=similar_rec["count"],
                        accepted=similar_rec["accepted"],
                        corrected=similar_rec["corrected"],
                        accepted_rate=accepted_rate,
                    ),
                    is_new_pattern=(similar_rec["count"] == 0),
                )
            )

        return ClassificationReviewListResponse(items=enriched, total=len(enriched))
    # ── New Suppliers tab ────────────────────────────────────────────────

    async def get_new_supplier_queue(self, workspace_id: str) -> NewSupplierQueueResponse:
        open_items = await self.decision_repo.find_open_new_supplier_items(workspace_id)
        resolved = await self.decision_repo.find_recently_resolved(
            workspace_id, type="NEW_SUPPLIER", limit=25
        )

        items: List[NewSupplierReviewItem] = []
        for d in open_items:
            evidence_raw = cast(Optional[str], d.evidence)
            evidence_dict = json.loads(evidence_raw) if evidence_raw else {}
            items.append(
                NewSupplierReviewItem(
                    id=cast(str, d.id),
                    status=cast(str, d.status),
                    priority=cast(Optional[int], d.priority),
                    assigned_to=cast(Optional[str], d.assigned_to),
                    created_at=cast(datetime, d.created_at),
                    evidence=NewSupplierEvidence(
                        raw_name=evidence_dict.get("rawName", ""),
                        transaction_count=evidence_dict.get("transactionCount", 0),
                        affected_spend=evidence_dict.get("affectedSpend", 0.0),
                        source_ids=evidence_dict.get("sourceIds", []),
                        business_unit_ids=evidence_dict.get("businessUnitIds", []),
                        category_ids=evidence_dict.get("categoryIds", []),
                        suggested_existing_suppliers=cast(
                            list, evidence_dict.get("suggestedExistingSuppliers", [])
                        ),
                    ),
                )
            )

        recently_resolved: List[RecentlyResolvedItem] = [
            RecentlyResolvedItem(
                id=cast(str, d.id),
                status=cast(str, d.status),
                resolution=cast(Optional[str], d.resolution),
                resolution_reason=cast(Optional[str], d.resolution_reason),
                resolved_at=cast(Optional[datetime], d.resolved_at),
                resolved_by=cast(Optional[str], d.resolved_by),
                summary=(
                    json.loads(cast(str, d.evidence)).get("rawName", "(supplier review)")
                    if d.evidence
                    else "(supplier review)"
                ),
            )
            for d in resolved
        ]

        return NewSupplierQueueResponse(
            open_count=len(items), items=items, recently_resolved=recently_resolved
        )

    async def resolve_new_supplier(
        self,
        workspace_id: str,
        item_id: str,
        payload: NewSupplierResolve,
        actor_id: Optional[str],
        actor_role: Optional[str],
    ) -> NewSupplierResolveResult:
        item = await self.decision_repo.find_one_in_workspace(workspace_id, item_id)
        if item is None:
            raise DecisionItemNotFoundError(item_id)
        if cast(str, item.type) != "NEW_SUPPLIER":
            raise InvalidActionError("Decision item is not a new-supplier review")

        current_status = cast(str, item.status)
        if current_status not in ("OPEN", "IN_REVIEW"):
            raise StaleWriteError(
                "This review item is no longer open. Refresh and try again."
            )

        evidence_raw = cast(Optional[str], item.evidence)
        evidence = json.loads(evidence_raw) if evidence_raw else {}
        raw_name = evidence.get("rawName") or evidence.get("normalizedRawName") or ""

        unresolved_txns = (
            await self.transaction_repo.find_unresolved_by_raw_name(workspace_id, raw_name)
            if raw_name
            else []
        )
        txn_ids = [cast(str, t.id) for t in unresolved_txns]

        supplier_id: Optional[str] = None
        display_name: Optional[str] = None
        audit_events: list[dict] = []

        if payload.action == "create":
            new_display_name = (payload.new_display_name or raw_name).strip()
            if not new_display_name:
                raise InvalidActionError("new_display_name is required")
            created_supplier = await self.supplier_repo.create(
                {
                    "id": generate_id(),
                    "workspace_id": workspace_id,
                    "display_name": new_display_name,
                    "legal_name": payload.new_legal_name,
                    "country": payload.new_country,
                    "status": "CONFIRMED",
                }
            )
            supplier_id = cast(str, created_supplier.id)
            display_name = new_display_name
            audit_events.append(
                {
                    "event_type": "SUPPLIER_CREATED",
                    "object_type": "Supplier",
                    "object_id": supplier_id,
                    "previous_value": None,
                    "new_value": json.dumps(
                        {
                            "displayName": new_display_name,
                            "legalName": payload.new_legal_name,
                            "country": payload.new_country,
                            "status": "CONFIRMED",
                        }
                    ),
                    "reason": "New supplier created from unresolved identity review",
                }
            )

        elif payload.action == "link":
            if not payload.existing_supplier_id:
                raise InvalidActionError("existing_supplier_id is required")
            existing = await self.supplier_repo.find_one_in_workspace(
                workspace_id, payload.existing_supplier_id
            )
            if existing is None:
                raise SupplierNotFoundError(payload.existing_supplier_id)
            if existing.merged_into_supplier_id:
                raise SupplierAlreadyMergedError(
                    "The selected existing supplier has been merged; choose the surviving identity."
                )
            supplier_id = cast(str, existing.id)
            display_name = cast(str, existing.display_name)

        else:  # ignore
            audit_events.append(
                {
                    "event_type": "NEW_SUPPLIER_IGNORED",
                    "object_type": "RawSupplier",
                    "object_id": evidence.get("normalizedRawName") or raw_name or None,
                    "previous_value": json.dumps(evidence),
                    "new_value": None,
                    "reason": payload.reason or "Ignored — not treated as a supplier",
                }
            )

        linked_count = 0
        if supplier_id:
            existing_alias = await self.supplier_alias_repo.find_by_supplier_and_raw_name(
                workspace_id, supplier_id, raw_name
            )
            if existing_alias is None:
                source_ids = evidence.get("sourceIds") or []
                source_id = source_ids[0] if source_ids else None
                await self.supplier_alias_repo.create(
                    {
                        "id": generate_id(),
                        "workspace_id": workspace_id,
                        "supplier_id": supplier_id,
                        "raw_name": raw_name,
                        "source_id": source_id,
                        "status": "CONFIRMED",
                        "confidence": 1.0,
                    }
                )
                audit_events.append(
                    {
                        "event_type": "SUPPLIER_ALIAS_LINKED",
                        "object_type": "Supplier",
                        "object_id": supplier_id,
                        "previous_value": None,
                        "new_value": json.dumps({"rawName": raw_name, "sourceId": source_id}),
                        "reason": f'Alias "{raw_name}" linked from new-supplier review',
                    }
                )
            if txn_ids:
                linked_count = await self.transaction_repo.bulk_set_supplier(
                    workspace_id, txn_ids, supplier_id
                )

        resolution = {
            "create": "CREATED_NEW_SUPPLIER",
            "link": "LINKED_EXISTING_SUPPLIER",
            "ignore": "IGNORED_NOT_A_SUPPLIER",
        }[payload.action]

        correlation_id = item_id

        updated_item = await self.decision_repo.update(
            item_id,
            {
                "status": "RESOLVED",
                "resolved_at": datetime.now(timezone.utc).replace(tzinfo=None),
                "resolved_by": actor_id,
                "resolution": resolution,
                "resolution_reason": payload.reason,
            },
        )

        audit_events.append(
            {
                "event_type": "NEW_SUPPLIER_RESOLVED",
                "object_type": "DecisionItem",
                "object_id": item_id,
                "previous_value": json.dumps(evidence),
                "new_value": json.dumps(
                    {
                        "action": payload.action,
                        "supplierId": supplier_id,
                        "linkedTransactionIds": txn_ids,
                        "resolution": resolution,
                    }
                ),
                "reason": payload.reason or "New supplier identity resolved",
            }
        )

        for ae in audit_events:
            await self.audit_repo.log(
                workspace_id=workspace_id,
                actor_id=actor_id,
                actor_role=actor_role,
                correlation_id=correlation_id,
                **ae,
            )

        return NewSupplierResolveResult(
            ok=True,
            action=payload.action,
            supplier_id=supplier_id,
            display_name=display_name,
            linked_transaction_count=linked_count,
            decision_item_id=item_id,
            resolution=resolution,
        )