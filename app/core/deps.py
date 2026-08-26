from typing import Optional
from fastapi import HTTPException, Header


def get_workspace_context(
    x_org_id: str = Header(..., alias="X-Org-Id"),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    x_user_role: Optional[str] = Header(None, alias="X-User-Role"),
) -> tuple[str, Optional[str], Optional[str]]:
    """
    Shared FastAPI dependency: extracts (workspace_id, user_id, user_role)
    from request headers. Used by every router that needs tenant/actor
    context.

    NOTE: currently keyed off X-Org-Id — this is Phase 0's Organization.id,
    not the same value as Phase 1's own Workspace.id per the cross-service
    design discussed separately. Confirm with the team whether the gateway
    resolves org_id -> workspace_id before this service sees the request,
    or whether this service needs to do that resolution itself.
    """
    return x_org_id, x_user_id, x_user_role


def require_spend_owner(user_role: Optional[str]) -> None:
    if user_role != "SPEND_OWNER":
        raise HTTPException(
            status_code=403, detail="Only the Spend Owner may perform this action."
        )


def require_approver_or_owner(user_role: Optional[str]) -> None:
    if user_role not in ("APPROVER", "SPEND_OWNER"):
        raise HTTPException(
            status_code=403, detail="Only an Approver or Spend Owner may perform this action."
        )