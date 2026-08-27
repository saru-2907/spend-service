from app.schemas.decision_item import RecommendedScore
from app.schemas.decision_item import SimilarDecisionsDetail
from app.schemas.decision_item import SimilarDecisionSample
from app.schemas.decision_item import RelatedSignal
from app.schemas.decision_item import ImpactContext
from app.schemas.decision_item import ConfidenceFactor
from app.schemas.decision_item import AiReason
from app.schemas.decision_item import ClassificationReviewContext
from app.schemas.decision_item import PatternGroup
import json
import math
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
from app.repositories.datasource_repository import DataSourceRepository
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
from app.models import SpendSignal

def build_pattern_key(
    supplier_id: Optional[str], raw_name: Optional[str], category_id: Optional[str]
) -> str:
    s = supplier_id or raw_name or "__unknown_supplier__"
    c = category_id or "__no_category__"
    return f"{s}::{c}"

def decision_key(supplier_id, raw_name, category_id) -> str:
    s = supplier_id or raw_name or "__unknown_supplier__"
    c = category_id or "__no_category__"
    return f"{s}::{c}"


def compute_recommended_score(priority, reporting_amount, confidence, has_proposal, accepted_rate) -> RecommendedScore:
    urgency = max(0.0, min(1.0, (10 - (priority if priority is not None else 5)) / 10))
    amt = abs(reporting_amount or 0)
    materiality = min(1.0, math.log10(1 + amt) / 7) if amt > 0 else 0.0
    uncertainty = (1 - max(0.0, min(1.0, confidence))) if (has_proposal and confidence is not None) else 1.0
    similarity = max(0.0, min(1.0, accepted_rate)) if accepted_rate is not None else 0.0
    score = 0.3 * urgency + 0.3 * materiality + 0.25 * uncertainty + 0.15 * similarity
    return RecommendedScore(urgency=urgency, materiality=materiality, uncertainty=uncertainty, similarity=similarity, score=score)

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
        self.data_source_repo = DataSourceRepository(session)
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
        self,
        workspace_id: str,
        view: str = "recommended",
        sort_by: str = "oldest",
        search: Optional[str] = None,
        proposed_category_id: Optional[str] = None,
        source_id: Optional[str] = None,
        confidence_min: Optional[float] = None,
        confidence_max: Optional[float] = None,
        assigned_to: Optional[str] = None,
    ) -> ClassificationReviewListResponse:
        review_items = await self.decision_repo.find_open_classification_reviews(workspace_id)
        transactions = await self.transaction_repo.find_all_by_workspace(workspace_id)
        categories = await self.category_repo.find_all_by_workspace(workspace_id)
        sources = await self.data_source_repo.find_all_by_workspace(workspace_id)
        all_decisions = await self.decision_history_repo.find_all_by_workspace(workspace_id)

        tx_by_id = {cast(str, t.id): t for t in transactions}
        cat_by_id = {cast(str, c.id): c for c in categories}
        src_by_id = {cast(str, s.id): s for s in sources}

        agg: dict[str, dict] = {}
        for d in all_decisions:
            suggested = cast(Optional[str], d.suggested_category_id)
            if not suggested:
                continue
            tx = tx_by_id.get(cast(str, d.transaction_id))
            key = decision_key(
                cast(Optional[str], tx.normalized_supplier_id) if tx else None,
                cast(Optional[str], tx.raw_supplier_name) if tx else None,
                suggested,
            )
            rec = agg.setdefault(key, {"count": 0, "accepted": 0, "corrected": 0})
            final = cast(Optional[str], d.final_category_id)
            rec["count"] += 1
            rec["accepted" if (final and final == suggested) else "corrected"] += 1

        enriched: List[ClassificationReviewItem] = []
        for item in review_items:
            evidence_raw = cast(Optional[str], item.evidence)
            evidence = json.loads(evidence_raw) if evidence_raw else {}
            tx_id = evidence.get("transactionId") or cast(str, item.source_object_id)
            tx = tx_by_id.get(tx_id)

            proposed_category_id_val = evidence.get("proposedCategoryId")
            proposed_category_name = (
                cast(str, cat_by_id[proposed_category_id_val].name)
                if proposed_category_id_val in cat_by_id else None
            )
            current_category_id = evidence.get("previousCategoryId")
            if not current_category_id and tx:
                tx_cat = cast(Optional[str], tx.category_id)
                if tx_cat and tx_cat != proposed_category_id_val:
                    current_category_id = tx_cat
            current_category_name = (
                cast(str, cat_by_id[current_category_id].name)
                if current_category_id in cat_by_id else None
            )

            supplier_id = cast(Optional[str], tx.normalized_supplier_id) if tx else None
            raw_name = cast(Optional[str], tx.raw_supplier_name) if tx else None
            pattern_key = decision_key(supplier_id, raw_name, proposed_category_id_val)
            similar_rec = agg.get(pattern_key, {"count": 0, "accepted": 0, "corrected": 0})
            accepted_rate = (
                similar_rec["accepted"] / similar_rec["count"] if similar_rec["count"] > 0 else None
            )

            transaction_out = None
            if tx:
                tx_source_id = cast(Optional[str], tx.source_id)
                src = src_by_id.get(tx_source_id) if tx_source_id is not None else None
                native_amount_val = cast(Optional[Decimal], tx.native_amount)
                reporting_amount_val = cast(Optional[Decimal], tx.reporting_amount)
                transaction_out = ClassificationReviewTransaction(
                    id=cast(str, tx.id),
                    posting_date=cast(Optional[datetime], tx.posting_date),
                    description=cast(Optional[str], tx.description),
                    raw_supplier_name=raw_name,
                    normalized_supplier_id=supplier_id,
                    gl_code=cast(Optional[str], tx.gl_code),
                    source_id=cast(Optional[str], tx.source_id),
                    source_name=cast(str, src.name) if src else None,
                    business_unit_id=cast(Optional[str], tx.business_unit_id),
                    native_amount=(
                        float(native_amount_val) if native_amount_val is not None else None
                    ),
                    native_currency=cast(Optional[str], tx.native_currency),
                    reporting_amount=(
                        float(reporting_amount_val) if reporting_amount_val is not None else None
                    ),
                    reporting_currency=cast(Optional[str], tx.reporting_currency),
                    invoice_number=cast(Optional[str], tx.invoice_number),
                    po_number=cast(Optional[str], tx.po_number),
                    data_quality_status=cast(Optional[str], tx.data_quality_status),
                )

            confidence = evidence.get("confidence")
            priority = cast(Optional[int], item.priority)
            reporting_amount = transaction_out.reporting_amount if transaction_out else None
            recommended = compute_recommended_score(
                priority, reporting_amount, confidence,
                bool(proposed_category_id_val), accepted_rate,
            )

            enriched.append(ClassificationReviewItem(
                id=cast(str, item.id),
                status=cast(str, item.status),
                priority=priority if priority is not None else 5,
                assigned_to=cast(Optional[str], item.assigned_to),
                created_at=cast(datetime, item.created_at),
                transaction=transaction_out,
                proposed_category_id=proposed_category_id_val,
                proposed_category_name=proposed_category_name,
                current_category_id=current_category_id,
                current_category_name=current_category_name,
                confidence=confidence,
                failure=evidence.get("failure"),
                synthetic=evidence.get("synthetic", True) is not False,
                model_version=evidence.get("modelVersion"),
                rule_id=evidence.get("ruleId"),
                pattern_key=pattern_key,
                similar=SimilarPatternInfo(
                    count=similar_rec["count"], accepted=similar_rec["accepted"],
                    corrected=similar_rec["corrected"], accepted_rate=accepted_rate,
                ),
                is_new_pattern=(similar_rec["count"] == 0),
                recommended=recommended,
            ))

        # ── pattern groups (Similar Cases view) ──
        groups_map: dict[str, dict] = {}
        for e in enriched:
            g = groups_map.setdefault(e.pattern_key, {
                "key": e.pattern_key,
                "supplier_name": (e.transaction.raw_supplier_name if e.transaction else None) or "Unresolved supplier",
                "proposed_category_name": e.proposed_category_name or "—",
                "proposed_category_id": e.proposed_category_id,
                "normalized_supplier_id": e.transaction.normalized_supplier_id if e.transaction else None,
                "count": 0, "combined_spend": 0.0, "confidences": [], "ids": [],
            })
            g["count"] += 1
            g["combined_spend"] += abs(e.transaction.reporting_amount or 0) if e.transaction else 0
            if e.confidence is not None:
                g["confidences"].append(e.confidence)
            g["ids"].append(e.id)

        # ── filters ──
        filtered = enriched
        if search:
            q = search.lower()
            filtered = [
                e for e in filtered
                if q in ((e.transaction.description or "") if e.transaction else "").lower()
                or q in ((e.transaction.raw_supplier_name or "") if e.transaction else "").lower()
            ]
        if proposed_category_id:
            filtered = [e for e in filtered if e.proposed_category_id == proposed_category_id]
        if source_id:
            filtered = [e for e in filtered if e.transaction and e.transaction.source_id == source_id]
        if confidence_min is not None:
            filtered = [e for e in filtered if (e.confidence or 0) >= confidence_min]
        if confidence_max is not None:
            filtered = [e for e in filtered if (e.confidence if e.confidence is not None else 1) <= confidence_max]
        if assigned_to:
            filtered = [e for e in filtered if e.assigned_to == assigned_to]

        if view == "new_patterns":
            filtered = [e for e in filtered if e.is_new_pattern]

        def sort_key(e):
            if view == "recommended":
                return -e.recommended.score
            if view == "lowest_confidence":
                return e.confidence if e.confidence is not None else 1.5
            if view == "highest_spend":
                return -abs(e.transaction.reporting_amount or 0) if e.transaction else 0
            if view == "similar_cases":
                return -groups_map.get(e.pattern_key, {}).get("count", 0)
            ts = e.created_at.timestamp() if e.created_at else 0
            return -ts if sort_by == "newest" else ts

        filtered = sorted(filtered, key=sort_key)

        groups = []
        if view == "similar_cases":
            groups = [
                PatternGroup(
                    key=g["key"], supplier_name=g["supplier_name"],
                    proposed_category_name=g["proposed_category_name"],
                    proposed_category_id=g["proposed_category_id"],
                    normalized_supplier_id=g["normalized_supplier_id"],
                    count=g["count"], combined_spend=g["combined_spend"],
                    confidence_min=min(g["confidences"]) if g["confidences"] else None,
                    confidence_max=max(g["confidences"]) if g["confidences"] else None,
                    accepted_rate=next(
                        (e.similar.accepted_rate for e in enriched if e.pattern_key == g["key"]), None
                    ),
                    ids=g["ids"],
                )
                for g in groups_map.values() if g["count"] > 1
            ]
            groups.sort(key=lambda g: (-g.count, -g.combined_spend))

        return ClassificationReviewListResponse(
            items=filtered, total=len(filtered), groups=groups, view=view, bounded=False,
        )


    async def get_classification_review_context(
        self, workspace_id: str, item_id: str
    ) -> ClassificationReviewContext:
        item = await self.decision_repo.find_one_in_workspace(workspace_id, item_id)
        if item is None:
            raise DecisionItemNotFoundError(item_id)
        if cast(str, item.type) != "CLASSIFICATION_REVIEW":
            raise InvalidActionError("Item is not a classification review")

        evidence_raw = cast(Optional[str], item.evidence)
        evidence = json.loads(evidence_raw) if evidence_raw else {}
        tx_id = evidence.get("transactionId") or cast(str, item.source_object_id)

        transactions = await self.transaction_repo.find_all_by_workspace(workspace_id)
        categories = await self.category_repo.find_all_by_workspace(workspace_id)
        sources = await self.data_source_repo.find_all_by_workspace(workspace_id)
        all_decisions = await self.decision_history_repo.find_all_by_workspace(workspace_id)

        tx_by_id = {cast(str, t.id): t for t in transactions}
        cat_by_id = {cast(str, c.id): c for c in categories}
        src_by_id = {cast(str, s.id): s for s in sources}
        tx = tx_by_id.get(tx_id)

        proposed_category_id = evidence.get("proposedCategoryId")
        proposed_category_name = (
            cast(str, cat_by_id[proposed_category_id].name)
            if proposed_category_id in cat_by_id else None
        )
        current_category_id = evidence.get("previousCategoryId")
        if not current_category_id and tx:
            tx_cat = cast(Optional[str], tx.category_id)
            if tx_cat and tx_cat != proposed_category_id:
                current_category_id = tx_cat

        supplier_id = cast(Optional[str], tx.normalized_supplier_id) if tx else None
        raw_name = cast(Optional[str], tx.raw_supplier_name) if tx else None
        key = decision_key(supplier_id, raw_name, proposed_category_id)

        agg: dict = {"count": 0, "accepted": 0, "corrected": 0, "samples": []}
        for d in all_decisions:
            suggested = cast(Optional[str], d.suggested_category_id)
            if not suggested:
                continue
            d_tx = tx_by_id.get(cast(str, d.transaction_id))
            d_key = decision_key(
                cast(Optional[str], d_tx.normalized_supplier_id) if d_tx else None,
                cast(Optional[str], d_tx.raw_supplier_name) if d_tx else None,
                suggested,
            )
            if d_key != key:
                continue
            final = cast(Optional[str], d.final_category_id)
            agg["count"] += 1
            agg["accepted" if (final and final == suggested) else "corrected"] += 1
            if len(agg["samples"]) < 5:
                d_tx_amount = cast(Optional[Decimal], d_tx.reporting_amount) if d_tx else None
                agg["samples"].append({
                    "transaction_id": cast(str, d.transaction_id),
                    "posting_date": cast(Optional[datetime], d_tx.posting_date) if d_tx else None,
                    "amount": float(d_tx_amount) if d_tx_amount is not None else None,
                    "currency": cast(Optional[str], d_tx.reporting_currency) if d_tx else None,
                    "origin": cast(str, d.origin),
                    "final_category_id": final,
                    "suggested_category_id": suggested,
                })

        accepted_rate = agg["accepted"] / agg["count"] if agg["count"] > 0 else None

        # ── AI reasons ──
        ai_reasons: List[AiReason] = []
        rule_id = evidence.get("ruleId")
        if rule_id:
            ai_reasons.append(AiReason(label="A deterministic classification rule matched this transaction", basis="rule_id"))
        elif not evidence.get("failure"):
            ai_reasons.append(AiReason(label="No deterministic classification rule matched — routed to AI classification", basis="no_rule"))
        if evidence.get("reasoning"):
            ai_reasons.append(AiReason(label=f"Model rationale: {str(evidence['reasoning'])[:220]}", basis="model_reasoning"))
        if agg["count"] > 0:
            rate_pct = round(accepted_rate * 100) if accepted_rate is not None else None
            plural = "" if agg["count"] == 1 else "s"
            cat_label = proposed_category_name or proposed_category_id
            rate_str = f" ({rate_pct}% accepted)" if rate_pct is not None else ""
            ai_reasons.append(AiReason(
                label=f'{agg["count"]} historical decision{plural} for the same supplier + "{cat_label}" — {agg["accepted"]} accepted, {agg["corrected"]} corrected{rate_str}',
                basis="similar_history",
            ))
        if evidence.get("synthetic", True) is not False:
            ai_reasons.append(AiReason(label="Classification produced by the synthetic/test AI adapter (no production model configured)", basis="synthetic_adapter"))

        # ── Confidence factors ──
        def level_for_history():
            if agg["count"] == 0:
                return "None"
            r = accepted_rate or 0
            return "High" if r >= 0.8 else "Medium" if r >= 0.5 else "Low"

        confidence = evidence.get("confidence")
        def level_for_confidence():
            if confidence is None:
                return "None"
            if confidence >= 0.8:
                return "High"
            if confidence >= 0.6:
                return "Medium"
            if confidence >= 0.4:
                return "Low"
            return "None"

        supplier_resolved = bool(tx and tx.normalized_supplier_id)
        dq = cast(Optional[str], tx.data_quality_status) if tx else None

        confidence_factors = [
            ConfidenceFactor(label="Historical consistency", level=level_for_history(),
                              detail=f'{agg["count"]} prior decisions' if agg["count"] else "No comparable history"),
            ConfidenceFactor(label="Supplier resolution", level="High" if supplier_resolved else "Low",
                              detail="Supplier normalized" if supplier_resolved else "Unresolved raw supplier"),
            ConfidenceFactor(label="Confidence signal", level=level_for_confidence(),
                              detail=f"{round(confidence * 100)}%" if confidence is not None else "No confidence"),
            ConfidenceFactor(label="Rule coverage", level="High" if rule_id else "None",
                              detail="Rule matched" if rule_id else "No rule matched"),
            ConfidenceFactor(label="Source record quality", level="High" if dq == "CLEAN" else ("Low" if dq else "None"),
                              detail=dq or "Not assessed"),
        ]

        # ── Financial context ──
        totals_workspace = sum(
            float(cast(Optional[Decimal], t.reporting_amount) or 0) for t in transactions
        )
        totals_by_supplier: dict = {}
        totals_by_category: dict = {}
        for t in transactions:
            amt = float(cast(Optional[Decimal], t.reporting_amount) or 0)
            sid = cast(Optional[str], t.normalized_supplier_id)
            cid = cast(Optional[str], t.category_id)
            if sid:
                totals_by_supplier[sid] = totals_by_supplier.get(sid, 0) + amt
            if cid:
                totals_by_category[cid] = totals_by_category.get(cid, 0) + amt

        tx_reporting_amount = cast(Optional[Decimal], tx.reporting_amount) if tx else None
        amount = float(tx_reporting_amount) if tx_reporting_amount is not None else None
        cat_id_for_pct = proposed_category_id or current_category_id
        impact = ImpactContext(
            amount=amount,
            currency=cast(Optional[str], tx.reporting_currency) if tx else "USD",
            pct_of_workspace=(abs(amount or 0) / abs(totals_workspace)) if totals_workspace else None,
            pct_of_supplier=(
                abs(amount or 0) / abs(totals_by_supplier[supplier_id])
                if supplier_id and supplier_id in totals_by_supplier else None
            ),
            pct_of_category=(
                abs(amount or 0) / abs(totals_by_category[cat_id_for_pct])
                if cat_id_for_pct and cat_id_for_pct in totals_by_category else None
            ),
        )

        # ── Related signals ──
        related_signals: List[SpendSignal] = []
        if supplier_id:
            sigs = await self.signal_repo.find_related_to_scope(workspace_id, "SUPPLIER", supplier_id)
            related_signals += sigs
        if cat_id_for_pct:
            sigs = await self.signal_repo.find_related_to_scope(workspace_id, "CATEGORY", cat_id_for_pct)
            related_signals += sigs
        related_signals_out = [
            RelatedSignal(id=cast(str, s.id), title=cast(str, s.title), signal_type=cast(str, s.signal_type),
                           severity=cast(str, s.severity), status=cast(str, s.status))
            for s in related_signals[:5]
        ]

        transaction_out = None
        if tx:
            tx_source_id = cast(Optional[str], tx.source_id)
            src = src_by_id.get(tx_source_id) if tx_source_id is not None else None
            native_amount_val = cast(Optional[Decimal], tx.native_amount)
            transaction_out = ClassificationReviewTransaction(
                id=cast(str, tx.id), posting_date=cast(Optional[datetime], tx.posting_date),
                description=cast(Optional[str], tx.description), raw_supplier_name=raw_name,
                normalized_supplier_id=supplier_id, gl_code=cast(Optional[str], tx.gl_code),
                source_id=cast(Optional[str], tx.source_id),
                source_name=cast(str, src.name) if src else None,
                business_unit_id=cast(Optional[str], tx.business_unit_id),
                native_amount=float(native_amount_val) if native_amount_val is not None else None,
                native_currency=cast(Optional[str], tx.native_currency),
                reporting_amount=amount, reporting_currency=cast(Optional[str], tx.reporting_currency),
                invoice_number=cast(Optional[str], tx.invoice_number), po_number=cast(Optional[str], tx.po_number),
                data_quality_status=dq,
            )

        return ClassificationReviewContext(
            decision_item_id=item_id,
            status=cast(str, item.status),
            created_at=cast(datetime, item.created_at),
            evidence=evidence,
            transaction=transaction_out,
            proposed_category=({"id": proposed_category_id, "name": proposed_category_name} if proposed_category_id else None),
            current_category=({"id": current_category_id, "name": cast(str, cat_by_id[current_category_id].name)} if current_category_id in cat_by_id else None),
            ai_reasons=ai_reasons,
            confidence_factors=confidence_factors,
            impact=impact,
            similar_decisions=SimilarDecisionsDetail(
                count=agg["count"], accepted=agg["accepted"], corrected=agg["corrected"],
                accepted_rate=accepted_rate,
                samples=[
                    SimilarDecisionSample(
                        transaction_id=s["transaction_id"], posting_date=s["posting_date"],
                        amount=s["amount"], currency=s["currency"], origin=s["origin"],
                        final_category_id=s["final_category_id"],
                        final_category_name=cast(str, cat_by_id[s["final_category_id"]].name) if s["final_category_id"] in cat_by_id else None,
                        suggested_category_id=s["suggested_category_id"],
                        suggested_category_name=cast(str, cat_by_id[s["suggested_category_id"]].name) if s["suggested_category_id"] in cat_by_id else None,
                    )
                    for s in agg["samples"]
                ],
            ),
            related_signals=related_signals_out,
            reporting_currency=(cast(Optional[str], tx.reporting_currency) if tx else None) or "USD",
        )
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