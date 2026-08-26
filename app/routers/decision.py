from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Header, Query, status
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
from app.schemas.supplier import NewSupplierQueueResponse, NewSupplierResolve, NewSupplierResolveResult

from app.schemas.supplier import (
    SupplierMatchQueueResponse,
    SupplierMatchResolve,
    SupplierMatchResolveResult,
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

from app.schemas.spend_signal import (SpendSignalQueueResponse, SpendSignalDetail, SpendSignalResolve, SpendSignalResolveResult)

from app.service_impl.spend_signal_service_impl import SpendSignalServiceImpl, SpendSignalNotFoundError, SpendSignalStaleError, SpendSignalAlreadyConvertedError, InvalidDismissalReasonError


router = APIRouter(prefix="/spend/decisions", tags=["Decision Center"])


def require_approver_or_owner(user_role: str | None):
    # US-10: "Permission: Approver and Spend Owner."
    if user_role not in ("APPROVER", "SPEND_OWNER"):
        raise HTTPException(
            status_code=403, detail="Only an Approver or Spend Owner may resolve decisions."
        )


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
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.list_queue(workspace_id, type, status_filter, assigned_to, skip, take)


@router.get("/counts", response_model=DecisionQueueCounts)
async def get_counts(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.get_counts(workspace_id)


@router.get("/classification-review-items", response_model=ClassificationReviewListResponse)
async def get_classification_review_items(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    return await service.get_classification_review_items(workspace_id)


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


@router.get("/new-suppliers", response_model=NewSupplierQueueResponse)
async def get_new_supplier_queue(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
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
    workspace_id, user_id, user_role = context
    require_approver_or_owner(user_role)
    service = DecisionServiceImpl(db)
    try:
        return await service.resolve_new_supplier(workspace_id, item_id, payload, user_id, user_role)
    except DecisionItemNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")
    except SupplierNotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")
    except SupplierAlreadyMergedError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except InvalidActionError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/supplier-matches", response_model=SupplierMatchQueueResponse)
async def get_supplier_match_queue(
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = SupplierMatchServiceImpl(db)
    return await service.get_queue(workspace_id)


@router.get("/{item_id}", response_model=DecisionItemResponse)
async def get_item(
    item_id: str,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    try:
        return await service.get_item(workspace_id, item_id)
    except DecisionItemNotFoundError:
        raise HTTPException(status_code=404, detail="Decision item not found")


@router.post("/{item_id}/resolve", response_model=DecisionItemResponse)
async def resolve_item(
    item_id: str,
    payload: DecisionItemResolve,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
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
    workspace_id, _, _ = context
    service = DecisionServiceImpl(db)
    try:
        return await service.get_classification_history(workspace_id, transaction_id)
    except TransactionNotFoundError:
        raise HTTPException(status_code=404, detail="Transaction not found")


@router.post("/supplier-matches/{item_id}/resolve", response_model=SupplierMatchResolveResult)
async def resolve_supplier_match(
    item_id: str,
    payload: SupplierMatchResolve,
    db: AsyncSession = Depends(get_db),
    context: tuple[str, str | None, str | None] = Depends(get_workspace_context),
):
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
        raise HTTPException(status_code=409, detail=f"Already converted to sourcing opportunity {e}")
    except InvalidDismissalReasonError as e:
        raise HTTPException(status_code=400, detail=str(e))