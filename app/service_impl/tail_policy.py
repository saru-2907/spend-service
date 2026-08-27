"""
SPEND-009: Tail supplier qualification policy.

Centralized here because the story requires Tail status to be "reused
across Dashboard, Spend Analysis and Supplier Intelligence" - every
consumer must call `resolve_tail_supplier_ids` rather than re-deriving
its own version of this rule.

Policy values confirmed 2026-08-26:
- Threshold: $50,000 gross absolute spend
- Boundary rule: inclusive (spend == threshold still counts as Tail)
- Evaluation window: fixed trailing 12 months, independent of whatever
  date range/filter the calling page currently has selected
- Computed live (not precomputed/stored) - no "policy version" tracking
  yet, since nothing is persisted

SPEND-005/SPEND-009: qualification is evaluated per "analytical supplier"
(a merged identity's survivor), not per raw supplier record - a supplier
that was merged into another must have its spend rolled into the
survivor before the threshold test runs, so merges can't artificially
split one real supplier's spend across two Tail/non-Tail verdicts.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

TAIL_SPEND_THRESHOLD_USD = Decimal("50000")
TAIL_EVALUATION_WINDOW_DAYS = 365


def tail_evaluation_range(now: datetime) -> tuple[datetime, datetime]:
    return now - timedelta(days=TAIL_EVALUATION_WINDOW_DAYS), now


def split_tail_suppliers(supplier_totals: list[tuple[str, Decimal]]) -> set[str]:
    """
    `supplier_totals` must already be gross absolute amounts (not
    signed/net) over the fixed evaluation window. A supplier qualifies as
    Tail when its total is at or below TAIL_SPEND_THRESHOLD_USD.
    """
    return {
        supplier_id
        for supplier_id, amount in supplier_totals
        if amount <= TAIL_SPEND_THRESHOLD_USD
    }


def build_survivor_map(suppliers) -> dict[str, str]:
    """
    Maps every supplier id to its "analytical supplier" (survivor) id by
    walking `merged_into_supplier_id` chains. A supplier with no merge
    target maps to itself. Cycle-guarded in case of bad data.
    """
    parent_of = {str(s.id): s.merged_into_supplier_id for s in suppliers}
    survivor_of: dict[str, str] = {}
    for supplier_id in parent_of:
        current = supplier_id
        seen = {current}
        while parent_of.get(current):
            next_id = str(parent_of[current])
            if next_id in seen:
                break
            seen.add(next_id)
            current = next_id
        survivor_of[supplier_id] = current
    return survivor_of


async def resolve_tail_supplier_ids(transaction_repo, supplier_repo, workspace_id: str) -> set[str]:
    """
    Returns the set of *original* supplier ids (not survivor ids) whose
    analytical supplier qualifies as Tail - callers filter transactions by
    `normalized_supplier_id`, which is always the original id, so the
    returned set is pre-expanded to match every id that rolls up to a
    Tail survivor.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    eval_start, eval_end = tail_evaluation_range(now)
    raw_totals = await transaction_repo.sum_by_supplier(
        workspace_id, eval_start, eval_end, absolute=True
    )

    suppliers = await supplier_repo.find_all_by_workspace(workspace_id)
    survivor_of = build_survivor_map(suppliers)

    survivor_totals: dict[str, Decimal] = {}
    for original_id, amount in raw_totals:
        survivor_id = survivor_of.get(original_id, original_id)
        survivor_totals[survivor_id] = survivor_totals.get(survivor_id, Decimal("0")) + amount

    tail_survivor_ids = split_tail_suppliers(list(survivor_totals.items()))

    return {
        original_id
        for original_id, survivor_id in survivor_of.items()
        if survivor_id in tail_survivor_ids
    }
