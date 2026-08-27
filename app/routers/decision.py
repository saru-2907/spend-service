
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.core.deps import get_workspace_context

from app.schemas.decision_item import (
    DecisionItemResponse,
    DecisionItemResolve,
    DecisionQueueCounts,
    TransactionClassificationCorrect,
    ClassificationDecisionOut,
    ClassificationReviewListResponse,
    ClassificationReviewContext
)
from app.schemas.supplier import (
    NewSupplierQueueResponse,
    NewSupplierResolve,
    NewSupplierResolveResult,
    SupplierMatchQueueResponse,
    SupplierMatchResolve,
    SupplierMatchResolveResult,
)
from app.schemas.spend_signal import (
    SpendSignalQueueResponse,
    SpendSignalDetail,
    SpendSignalResolve,
    SpendSignalResolveResult,
)

from app.service_impl.decision_service_impl import (
    DecisionServiceImpl,
    DecisionItemNotFoundError,
    TransactionNotFoundError,
    StaleWriteError,
    ReasonRequiredError,
    InvalidActionError,
    SupplierNotFoundError,
    SupplierAlreadyMergedError,
)
from app.service_impl.supplier_match_service_impl import (
    SupplierMatchServiceImpl,
    DecisionItemNotFoundError as MatchNotFoundError,
    StaleWriteError as MatchStaleError,
    InvalidActionError as MatchInvalidActionError,
    SupplierNotFoundError as MatchSupplierNotFoundError,
    SupplierAlreadyMergedError as MatchAlreadyMergedError,
    SupplierMergeCycleError,
)
from app.service_impl.spend_signal_service_impl import (
    SpendSignalServiceImpl,
    SpendSignalNotFoundError,
    SpendSignalStaleError,
    SpendSignalAlreadyConvertedError,
    InvalidDismissalReasonError,
)

router = APIRouter(prefix="/spend/decisions", tags=["Decision Center"])


def require_approver_or_owner(user_role: str | None):
    # US-10: "Permission: Approver and Spend Owner."
    if user_role not in ("APPROVER", "SPEND_OWNER"):
        raise HTTPException(
            status_code=403, detail="Only an Approver or Spend Owner may resolve decisions."
        )


# ═══════════════════════════════════════════════════════════════════════
# SHARED — powers the tab-count strip + AI workload strip at the top of
# the Decision Center screen (not tied to any single tab)
# ═══════════════════════════════════════════════════════════════════════

@router.get("/counts", response_model=DecisionQueueCounts)
async def get_counts(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Tab badge counts: Classification / New Suppliers / Supplier Matches / Spend Signals."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.get_counts(workspace_id)


# ═══════════════════════════════════════════════════════════════════════
# TAB 1 — CLASSIFICATION
# ═══════════════════════════════════════════════════════════════════════

@router.get("/classification-review-items", response_model=ClassificationReviewListResponse)
async def get_classification_review_items(
    view: str = Query("recommended"),
    sort_by: str = Query("oldest"),
    search: Optional[str] = Query(None),
    proposed_category_id: Optional[str] = Query(None),
    source_id: Optional[str] = Query(None),
    confidence_min: Optional[float] = Query(None),
    confidence_max: Optional[float] = Query(None),
    assigned_to: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Queue view + source data for the 'AI workload' summary strip."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.get_classification_review_items(
        workspace_id,
        view,
        sort_by,
        search,
        proposed_category_id,
        source_id,
        confidence_min,
        confidence_max,
        assigned_to,
    )

@router.post("/{item_id}/resolve", response_model=DecisionItemResponse)
async def resolve_classification_item(
    item_id: str,
    payload: DecisionItemResolve,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Confirm or Correct one Classification review item."""
    workspace_id, user_id, user_role = context
    require_approver_or_owner(user_role)
    service = DecisionServiceImpl(db)
    try:
        return await service.resolve_item(workspace_id, item_id, payload, user_id, user_role)
    except DecisionItemNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")
    except TransactionNotFoundError:
        raise HTTPException(status_code=404, detail="Related transaction not found")
    except StaleWriteError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ReasonRequiredError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except InvalidActionError:
        raise HTTPException(status_code=400, detail="action must be CONFIRM or CORRECT")


@router.post(
    "/transactions/{transaction_id}/classification/correct",
    response_model=ClassificationDecisionOut,
)
async def correct_transaction_classification(
    transaction_id: str,
    payload: TransactionClassificationCorrect,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Correct a transaction's classification directly from Transaction Explorer."""
    workspace_id, user_id, user_role = context
    require_approver_or_owner(user_role)
    service = DecisionServiceImpl(db)
    try:
        return await service.correct_transaction_classification(
            workspace_id, transaction_id, payload, user_id, user_role
        )
    except TransactionNotFoundError:
        raise HTTPException(status_code=404, detail="Transaction not found")


@router.get(
    "/transactions/{transaction_id}/classification/history",
    response_model=list[ClassificationDecisionOut],
)
async def get_classification_history(
    transaction_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Full, append-only classification decision trail for one transaction."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    try:
        return await service.get_classification_history(workspace_id, transaction_id)
    except TransactionNotFoundError:
        raise HTTPException(status_code=404, detail="Transaction not found")


# ═══════════════════════════════════════════════════════════════════════
# TAB 2 — NEW SUPPLIERS
# ═══════════════════════════════════════════════════════════════════════

@router.get("/new-suppliers", response_model=NewSupplierQueueResponse)
async def get_new_supplier_queue(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Review queue + recently resolved for unrecognized raw supplier names."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.get_new_supplier_queue(workspace_id)


@router.post("/new-suppliers/{item_id}/resolve", response_model=NewSupplierResolveResult)
async def resolve_new_supplier(
    item_id: str,
    payload: NewSupplierResolve,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Create New Supplier / Link Existing / Ignore."""
    workspace_id, user_id, user_role = context
    require_approver_or_owner(user_role)
    service = DecisionServiceImpl(db)
    try:
        return await service.resolve_new_supplier(
            workspace_id, item_id, payload, user_id, user_role
        )
    except DecisionItemNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")
    except StaleWriteError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except SupplierNotFoundError:
        raise HTTPException(status_code=404, detail="Existing supplier not found")
    except SupplierAlreadyMergedError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except InvalidActionError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ═══════════════════════════════════════════════════════════════════════
# TAB 3 — SUPPLIER MATCHES
# ═══════════════════════════════════════════════════════════════════════

@router.get("/supplier-matches", response_model=SupplierMatchQueueResponse)
async def get_supplier_match_queue(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Review queue: candidate duplicate-supplier pairs, both profiles enriched."""
    workspace_id, _, _ = context
    service = SupplierMatchServiceImpl(db)
    return await service.get_queue(workspace_id)


@router.post("/supplier-matches/{item_id}/resolve", response_model=SupplierMatchResolveResult)
async def resolve_supplier_match(
    item_id: str,
    payload: SupplierMatchResolve,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Merge (soft merge, atomic) or Not a Match."""
    workspace_id, user_id, user_role = context
    require_approver_or_owner(user_role)
    service = SupplierMatchServiceImpl(db)
    try:
        return await service.resolve_supplier_match(
            workspace_id, item_id, payload, user_id, user_role
        )
    except MatchNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")
    except MatchStaleError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except MatchAlreadyMergedError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except SupplierMergeCycleError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except MatchSupplierNotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")
    except MatchInvalidActionError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ═══════════════════════════════════════════════════════════════════════
# TAB 4 — SPEND SIGNALS
# (backed by SpendSignal, NOT DecisionItem — see architecture summary)
# ═══════════════════════════════════════════════════════════════════════

@router.get("/spend-signals", response_model=SpendSignalQueueResponse)
async def list_spend_signals(
    status: Optional[List[str]] = Query(None),
    signal_type: Optional[List[str]] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = SpendSignalServiceImpl(db)
    return await service.list_signals(workspace_id, status, signal_type, search)


@router.get("/spend-signals/{signal_id}", response_model=SpendSignalDetail)
async def get_spend_signal(
    signal_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = SpendSignalServiceImpl(db)
    try:
        return await service.get_signal(workspace_id, signal_id)
    except SpendSignalNotFoundError:
        raise HTTPException(status_code=404, detail="Spend signal not found")


@router.post("/spend-signals/{signal_id}/resolve", response_model=SpendSignalResolveResult)
async def resolve_spend_signal(
    signal_id: str,
    payload: SpendSignalResolve,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Mark Reviewed / Dismiss / Save for Sourcing."""
    workspace_id, user_id, user_role = context
    require_approver_or_owner(user_role)
    service = SpendSignalServiceImpl(db)
    try:
        return await service.resolve_signal(workspace_id, signal_id, payload, user_id, user_role)
    except SpendSignalNotFoundError:
        raise HTTPException(status_code=404, detail="Spend signal not found")
    except SpendSignalStaleError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except SpendSignalAlreadyConvertedError as e:
        raise HTTPException(
            status_code=409, detail=f"Already converted to sourcing opportunity {e}"
        )
    except InvalidDismissalReasonError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ═══════════════════════════════════════════════════════════════════════
# GENERIC / FALLBACK — cross-tab DecisionItem access, not screen-specific.
# MUST stay last: "" and "/{item_id}" are wildcards that would otherwise
# swallow any literal path above (e.g. "/counts", "/new-suppliers") if
# declared earlier in the file.
# ═══════════════════════════════════════════════════════════════════════

@router.get("", response_model=list[DecisionItemResponse])
async def list_queue(
    type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    assigned_to: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    take: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Generic list across any DecisionItem type — not tied to one tab's UI."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.list_queue(workspace_id, type, status_filter, assigned_to, skip, take)


@router.get("/{item_id}", response_model=DecisionItemResponse)
async def get_item(
    item_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Generic single-item fetch, any DecisionItem type."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    try:
        return await service.get_item(workspace_id, item_id)
    except DecisionItemNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")


@router.get("/{item_id}/context", response_model=ClassificationReviewContext)
async def get_classification_review_context(
    item_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    """Right-panel 'AI Context': why proposed, confidence factors, financial impact, similar decisions, related signals."""
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    try:
        return await service.get_classification_review_context(workspace_id, item_id)
    except DecisionItemNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")
    except InvalidActionError as e:
        raise HTTPException(status_code=400, detail=str(e))