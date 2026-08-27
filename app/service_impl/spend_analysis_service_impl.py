from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.category_repository import CategoryRepository
from app.repositories.datasource_repository import DataSourceRepository
from app.repositories.ingestion_batch_repository import IngestionBatchRepository
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.spend_analysis import (
    AddressabilityDetailedBucket,
    AddressabilityDetailedResponse,
    BusinessUnitRow,
    ByCategoryResponse,
    ByOrganizationResponse,
    BySupplierResponse,
    CategoryNode,
    FilterOption,
    MonthlyTrendPoint,
    MonthlyTrendResponse,
    OrganizationVisibility,
    SpendAnalysisFiltersResponse,
    SpendAnalysisOverviewResponse,
    SupplierRow,
    TopCategoriesResponse,
    TopCategoryItem,
    TopSuppliersResponse,
    TopSupplierItem,
    TrustContextResponse,
)
from app.service_impl.tail_policy import build_survivor_map, resolve_tail_supplier_ids
from app.services.spend_analysis_service import SpendAnalysisService

# See app.service_impl.dashboard_service_impl for the same status-value
# rationale - these aren't modeled as DB-level enums, so they're
# centralized here as the source of truth for this service.
CLASSIFIED_STATUS = "CLASSIFIED"
ADDRESSABLE_STATUS = "ADDRESSABLE"
NOT_ADDRESSABLE_STATUS = "NOT_ADDRESSABLE"
UNREVIEWED_STATUS = "UNREVIEWED"
UNMAPPED_BUCKET = "UNMAPPED"
SOURCE_STALE_STATUS = "STALE"
SOURCE_ERROR_STATUS = "ERROR"

# SPEND-003: unlike the Dashboard's named-preset dropdown, this page's
# filter bar is two raw date pickers - so the default is a plain fallback
# window applied only when the caller supplies neither bound, not a named
# range key. Confirm with product if a different default window is wanted.
DEFAULT_WINDOW_DAYS = 182  # ~6 months, matching the Overview mockup's default

DEFAULT_TOP_N = 6


class SpendAnalysisServiceImpl(SpendAnalysisService):
    """
    Concrete implementation of the SpendAnalysisService interface, backing
    the Spend Analysis workspace's Overview tab.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.transaction_repo = TransactionRepository(session)
        self.category_repo = CategoryRepository(session)
        self.supplier_repo = SupplierRepository(session)
        self.datasource_repo = DataSourceRepository(session)
        self.ingestion_batch_repo = IngestionBatchRepository(session)

    @staticmethod
    def _resolve_date_range(
        start_date: Optional[datetime], end_date: Optional[datetime]
    ) -> tuple[Optional[datetime], Optional[datetime]]:
        if start_date is not None or end_date is not None:
            return start_date, end_date
        # `posting_date` is stored as a naive UTC datetime (see
        # seed_spend_analytics.py's `as_utc`), so range bounds must match.
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return now - timedelta(days=DEFAULT_WINDOW_DAYS), now

    @staticmethod
    def _resolve_prior_range(
        start_date: Optional[datetime], end_date: Optional[datetime]
    ) -> Optional[tuple[datetime, datetime]]:
        if start_date is None or end_date is None:
            return None
        period_length = end_date - start_date
        prior_end = start_date - timedelta(microseconds=1)
        prior_start = prior_end - period_length
        return prior_start, prior_end

    async def get_overview(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> SpendAnalysisOverviewResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)

        total_spend = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date
        )

        total_spend_prior: Optional[Decimal] = None
        total_spend_change_pct: Optional[float] = None
        prior_range = self._resolve_prior_range(start_date, end_date)
        if prior_range is not None:
            prior_start, prior_end = prior_range
            total_spend_prior = await self.transaction_repo.sum_reporting_amount(
                workspace_id, prior_start, prior_end
            )
            if total_spend_prior:
                total_spend_change_pct = float(
                    (total_spend - total_spend_prior) / total_spend_prior * 100
                )

        classified_spend_abs = (
            await self.transaction_repo.sum_reporting_amount_by_classification_status(
                workspace_id, CLASSIFIED_STATUS, start_date, end_date, absolute=True
            )
        )
        ingested_canonical_spend_abs = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date, absolute=True
        )
        classification_coverage_pct = (
            float(classified_spend_abs / ingested_canonical_spend_abs * 100)
            if ingested_canonical_spend_abs
            else 0.0
        )

        addressable_spend = (
            await self.transaction_repo.sum_reporting_amount_by_category_addressability(
                workspace_id, ADDRESSABLE_STATUS, start_date, end_date
            )
        )
        non_addressable_spend = (
            await self.transaction_repo.sum_reporting_amount_by_category_addressability(
                workspace_id, NOT_ADDRESSABLE_STATUS, start_date, end_date
            )
        )
        unreviewed_spend = (
            await self.transaction_repo.sum_reporting_amount_by_category_addressability(
                workspace_id, UNREVIEWED_STATUS, start_date, end_date
            )
        )

        # DASH-004 / SPEND-009: tail membership is fixed (see
        # app.service_impl.tail_policy); only the spend total below is
        # scoped to the currently selected range.
        tail_supplier_ids = await resolve_tail_supplier_ids(
            self.transaction_repo, self.supplier_repo, workspace_id
        )
        tail_supplier_count = len(tail_supplier_ids)
        tail_spend = await self.transaction_repo.sum_reporting_amount_for_suppliers(
            workspace_id, tail_supplier_ids, start_date, end_date
        )
        tail_spend_pct = float(tail_spend / total_spend * 100) if total_spend else 0.0

        return SpendAnalysisOverviewResponse(
            total_spend=float(total_spend),
            total_spend_prior=float(total_spend_prior) if total_spend_prior is not None else None,
            total_spend_change_pct=total_spend_change_pct,
            classified_spend=float(classified_spend_abs),
            ingested_canonical_spend=float(ingested_canonical_spend_abs),
            classification_coverage_pct=classification_coverage_pct,
            addressable_spend=float(addressable_spend),
            non_addressable_spend=float(non_addressable_spend),
            unreviewed_spend=float(unreviewed_spend),
            tail_spend=float(tail_spend),
            tail_spend_pct=tail_spend_pct,
            tail_supplier_count=tail_supplier_count,
        )

    async def get_trust_context(self, workspace_id: str) -> TrustContextResponse:
        stale_source_count = await self.datasource_repo.count_by_status(
            workspace_id, SOURCE_STALE_STATUS
        )
        error_source_count = await self.datasource_repo.count_by_status(
            workspace_id, SOURCE_ERROR_STATUS
        )
        total_source_count = await self.datasource_repo.count_by_workspace(workspace_id)
        reconciliation_exception_count = (
            await self.ingestion_batch_repo.count_reconciliation_exceptions(workspace_id)
        )
        data_as_of = await self.ingestion_batch_repo.latest_completed_at(workspace_id)

        return TrustContextResponse(
            data_as_of=data_as_of,
            stale_source_count=stale_source_count,
            total_source_count=total_source_count,
            reconciliation_exception_count=reconciliation_exception_count,
            error_source_count=error_source_count,
            # Static for now, same rationale as the Dashboard: this
            # deployment only ever runs the synthetic mock AI classifier.
            is_synthetic_classifier=True,
        )

    async def get_monthly_trend(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> MonthlyTrendResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        rows = await self.transaction_repo.monthly_totals(workspace_id, start_date, end_date)
        points = [
            MonthlyTrendPoint(year=year, month=month, amount=float(amount))
            for year, month, amount in rows
        ]
        return MonthlyTrendResponse(points=points)

    async def get_top_categories(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
        limit: int,
    ) -> TopCategoriesResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        rows = await self.transaction_repo.sum_by_category(workspace_id, start_date, end_date)
        total_spend = sum((amount for _, _, amount in rows), Decimal("0"))

        items = [
            TopCategoryItem(
                category_id=category_id,
                category_name=category_name,
                amount=float(amount),
                percentage=float(amount / total_spend * 100) if total_spend else 0.0,
            )
            for category_id, category_name, amount in rows[:limit]
        ]
        return TopCategoriesResponse(total_spend=float(total_spend), items=items)

    async def get_top_suppliers(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
        limit: int,
    ) -> TopSuppliersResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        rows = await self.transaction_repo.sum_by_supplier_with_name(
            workspace_id, start_date, end_date
        )
        total_spend = sum((amount for _, _, amount in rows), Decimal("0"))

        items = [
            TopSupplierItem(
                supplier_id=supplier_id,
                supplier_name=supplier_name,
                amount=float(amount),
                percentage=float(amount / total_spend * 100) if total_spend else 0.0,
            )
            for supplier_id, supplier_name, amount in rows[:limit]
        ]
        return TopSuppliersResponse(total_spend=float(total_spend), items=items)

    async def get_addressability(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> AddressabilityDetailedResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        buckets = await self.transaction_repo.sum_by_addressability_bucket_detailed(
            workspace_id, start_date, end_date
        )
        total_spend = sum(buckets.values(), Decimal("0"))

        def _bucket(label: str) -> AddressabilityDetailedBucket:
            amount = buckets.get(label, Decimal("0"))
            percentage = float(amount / total_spend * 100) if total_spend else 0.0
            return AddressabilityDetailedBucket(
                label=label, amount=float(amount), percentage=percentage
            )

        return AddressabilityDetailedResponse(
            total_spend=float(total_spend),
            addressable=_bucket(ADDRESSABLE_STATUS),
            non_addressable=_bucket(NOT_ADDRESSABLE_STATUS),
            unreviewed=_bucket(UNREVIEWED_STATUS),
            unmapped=_bucket(UNMAPPED_BUCKET),
        )

    async def get_filters(self, workspace_id: str) -> SpendAnalysisFiltersResponse:
        categories = await self.category_repo.find_all_by_workspace(workspace_id)
        suppliers = await self.supplier_repo.find_all_by_workspace(workspace_id)
        business_units = await self.transaction_repo.distinct_business_unit_ids(workspace_id)

        return SpendAnalysisFiltersResponse(
            categories=[
                FilterOption(id=str(c.id), name=str(c.name)) for c in categories
            ],
            suppliers=[
                FilterOption(id=str(s.id), name=str(s.display_name)) for s in suppliers
            ],
            business_units=business_units,
        )

    async def get_by_category(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> ByCategoryResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        prior_range = self._resolve_prior_range(start_date, end_date)

        categories = await self.category_repo.find_all_by_workspace(workspace_id)
        direct_agg = await self.transaction_repo.category_aggregates(
            workspace_id, start_date, end_date
        )
        direct_amount = {cid: amount for cid, amount, _ in direct_agg}
        direct_txn_count = {cid: txn for cid, _, txn in direct_agg}

        prior_amount: dict[str, Decimal] = {}
        if prior_range is not None:
            prior_start, prior_end = prior_range
            prior_agg = await self.transaction_repo.category_aggregates(
                workspace_id, prior_start, prior_end
            )
            prior_amount = {cid: amount for cid, amount, _ in prior_agg}

        supplier_pairs = await self.transaction_repo.category_supplier_pairs(
            workspace_id, start_date, end_date
        )
        direct_suppliers: dict[str, set[str]] = {}
        for category_id, supplier_id in supplier_pairs:
            direct_suppliers.setdefault(category_id, set()).add(supplier_id)

        tail_supplier_ids = await resolve_tail_supplier_ids(
            self.transaction_repo, self.supplier_repo, workspace_id
        )
        tail_rows = await self.transaction_repo.sum_by_category_for_suppliers(
            workspace_id, tail_supplier_ids, start_date, end_date
        )
        direct_tail_amount = {cid: amount for cid, _, amount in tail_rows}

        total_spend = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date
        )

        by_id = {str(c.id): c for c in categories}
        children_of: dict[str, list[str]] = {}
        root_ids: list[str] = []
        for c in categories:
            cid = str(c.id)
            parent_id = c.parent_category_id
            if parent_id:
                children_of.setdefault(str(parent_id), []).append(cid)
            else:
                root_ids.append(cid)

        rolled: dict[str, dict] = {}

        def compute(cid: str) -> dict:
            if cid in rolled:
                return rolled[cid]
            child_ids = children_of.get(cid, [])
            child_results = [compute(child_id) for child_id in child_ids]

            own_amount = direct_amount.get(cid, Decimal("0"))
            own_prior = prior_amount.get(cid, Decimal("0"))
            own_txn = direct_txn_count.get(cid, 0)
            own_tail = direct_tail_amount.get(cid, Decimal("0"))
            own_suppliers = direct_suppliers.get(cid, set())
            own_status = str(by_id[cid].addressability_status)

            amount = own_amount + sum((r["amount"] for r in child_results), Decimal("0"))
            prior = own_prior + sum((r["prior"] for r in child_results), Decimal("0"))
            txn_count = own_txn + sum(r["txn_count"] for r in child_results)
            tail_amount = own_tail + sum(
                (r["tail_amount"] for r in child_results), Decimal("0")
            )
            suppliers = set(own_suppliers)
            for r in child_results:
                suppliers |= r["suppliers"]

            # SPEND-004: never infer a parent's addressability from a single
            # child - only collapse to one value when every child (and the
            # parent's own category, if it has direct spend) agrees.
            if not child_results:
                addressability = own_status
            else:
                statuses = {own_status} | {r["addressability"] for r in child_results}
                addressability = statuses.pop() if len(statuses) == 1 else "MIXED"

            result = {
                "amount": amount,
                "prior": prior,
                "txn_count": txn_count,
                "tail_amount": tail_amount,
                "suppliers": suppliers,
                "addressability": addressability,
                "child_ids": child_ids,
            }
            rolled[cid] = result
            return result

        for cid in by_id:
            compute(cid)

        def to_node(cid: str) -> CategoryNode:
            category = by_id[cid]
            r = rolled[cid]
            percentage = float(r["amount"] / total_spend * 100) if total_spend else 0.0
            trend_pct = (
                float((r["amount"] - r["prior"]) / r["prior"] * 100) if r["prior"] else None
            )
            return CategoryNode(
                category_id=cid,
                category_name=str(category.name),
                level=cast(int, category.level),
                parent_category_id=(
                    str(category.parent_category_id) if category.parent_category_id else None
                ),
                total_spend=float(r["amount"]),
                percentage=percentage,
                transaction_count=r["txn_count"],
                supplier_count=len(r["suppliers"]),
                addressability_status=r["addressability"],
                tail_spend=float(r["tail_amount"]),
                trend_pct=trend_pct,
                children=[to_node(child_id) for child_id in r["child_ids"]],
            )

        root_nodes = [to_node(cid) for cid in root_ids]
        return ByCategoryResponse(total_spend=float(total_spend), categories=root_nodes)

    async def get_by_supplier(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> BySupplierResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        prior_range = self._resolve_prior_range(start_date, end_date)

        raw_current = await self.transaction_repo.supplier_aggregates(
            workspace_id, start_date, end_date
        )

        raw_prior: list[tuple[str, Decimal, int]] = []
        if prior_range is not None:
            prior_start, prior_end = prior_range
            raw_prior = await self.transaction_repo.supplier_aggregates(
                workspace_id, prior_start, prior_end
            )

        # SPEND-005: merged identities must not be double counted - every
        # raw (pre-merge) supplier id is rolled up to its "analytical
        # supplier" (survivor) before aggregation.
        suppliers = await self.supplier_repo.find_all_by_workspace(workspace_id)
        survivor_of = build_survivor_map(suppliers)
        supplier_by_id = {str(s.id): s for s in suppliers}

        survivor_amount: dict[str, Decimal] = {}
        survivor_txn_count: dict[str, int] = {}
        for supplier_id, amount, txn_count in raw_current:
            survivor_id = survivor_of.get(supplier_id, supplier_id)
            survivor_amount[survivor_id] = survivor_amount.get(survivor_id, Decimal("0")) + amount
            survivor_txn_count[survivor_id] = survivor_txn_count.get(survivor_id, 0) + txn_count

        survivor_prior_amount: dict[str, Decimal] = {}
        for supplier_id, amount, _ in raw_prior:
            survivor_id = survivor_of.get(supplier_id, supplier_id)
            survivor_prior_amount[survivor_id] = (
                survivor_prior_amount.get(survivor_id, Decimal("0")) + amount
            )

        category_pairs = await self.transaction_repo.supplier_category_pairs(
            workspace_id, start_date, end_date
        )
        survivor_categories: dict[str, set[str]] = {}
        for supplier_id, category_name in category_pairs:
            survivor_id = survivor_of.get(supplier_id, supplier_id)
            survivor_categories.setdefault(survivor_id, set()).add(category_name)

        bu_pairs = await self.transaction_repo.supplier_business_unit_pairs(
            workspace_id, start_date, end_date
        )
        survivor_business_units: dict[str, set[str]] = {}
        for supplier_id, business_unit_id in bu_pairs:
            survivor_id = survivor_of.get(supplier_id, supplier_id)
            survivor_business_units.setdefault(survivor_id, set()).add(business_unit_id)

        tail_supplier_ids = await resolve_tail_supplier_ids(
            self.transaction_repo, self.supplier_repo, workspace_id
        )

        total_spend = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date
        )

        rows: list[SupplierRow] = []
        for survivor_id, amount in survivor_amount.items():
            survivor = supplier_by_id.get(survivor_id)
            supplier_name = str(survivor.display_name) if survivor else survivor_id
            prior = survivor_prior_amount.get(survivor_id, Decimal("0"))
            trend_pct = float((amount - prior) / prior * 100) if prior else None
            rows.append(
                SupplierRow(
                    supplier_id=survivor_id,
                    supplier_name=supplier_name,
                    total_spend=float(amount),
                    percentage=float(amount / total_spend * 100) if total_spend else 0.0,
                    transaction_count=survivor_txn_count.get(survivor_id, 0),
                    categories=sorted(survivor_categories.get(survivor_id, set())),
                    business_units=sorted(survivor_business_units.get(survivor_id, set())),
                    trend_pct=trend_pct,
                    # `resolve_tail_supplier_ids` already returns every raw id
                    # (survivors included) that rolls up to a Tail survivor.
                    is_tail=survivor_id in tail_supplier_ids,
                )
            )

        rows.sort(key=lambda r: r.total_spend, reverse=True)

        top_supplier_share_pct = rows[0].percentage if rows else 0.0
        top_5_supplier_share_pct = sum(r.percentage for r in rows[:5])
        tail_supplier_count = sum(1 for r in rows if r.is_tail)

        return BySupplierResponse(
            total_spend=float(total_spend),
            top_supplier_share_pct=top_supplier_share_pct,
            top_5_supplier_share_pct=top_5_supplier_share_pct,
            active_supplier_count=len(rows),
            tail_supplier_count=tail_supplier_count,
            suppliers=rows,
        )

    async def get_by_organization(
        self,
        workspace_id: str,
        start_date: Optional[datetime],
        end_date: Optional[datetime],
    ) -> ByOrganizationResponse:
        start_date, end_date = self._resolve_date_range(start_date, end_date)
        prior_range = self._resolve_prior_range(start_date, end_date)

        current_agg = await self.transaction_repo.business_unit_aggregates(
            workspace_id, start_date, end_date
        )
        amount_by_bu = {bu: amount for bu, amount, _ in current_agg}
        txn_count_by_bu = {bu: txn for bu, _, txn in current_agg}

        prior_amount_by_bu: dict[str, Decimal] = {}
        if prior_range is not None:
            prior_start, prior_end = prior_range
            prior_agg = await self.transaction_repo.business_unit_aggregates(
                workspace_id, prior_start, prior_end
            )
            prior_amount_by_bu = {bu: amount for bu, amount, _ in prior_agg}

        supplier_pairs = await self.transaction_repo.business_unit_supplier_pairs(
            workspace_id, start_date, end_date
        )
        suppliers_by_bu: dict[str, set[str]] = {}
        for business_unit_id, supplier_id in supplier_pairs:
            suppliers_by_bu.setdefault(business_unit_id, set()).add(supplier_id)

        category_pairs = await self.transaction_repo.business_unit_category_pairs(
            workspace_id, start_date, end_date
        )
        categories_by_bu: dict[str, set[str]] = {}
        for business_unit_id, category_id in category_pairs:
            categories_by_bu.setdefault(business_unit_id, set()).add(category_id)

        addressable_by_bu = await self.transaction_repo.sum_addressable_by_business_unit(
            workspace_id, start_date, end_date
        )

        tail_supplier_ids = await resolve_tail_supplier_ids(
            self.transaction_repo, self.supplier_repo, workspace_id
        )
        tail_amount_by_bu = await self.transaction_repo.sum_by_business_unit_for_suppliers(
            workspace_id, tail_supplier_ids, start_date, end_date
        )

        total_spend = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date
        )

        rows: list[BusinessUnitRow] = []
        for business_unit_id, amount in amount_by_bu.items():
            prior = prior_amount_by_bu.get(business_unit_id, Decimal("0"))
            trend_pct = float((amount - prior) / prior * 100) if prior else None
            rows.append(
                BusinessUnitRow(
                    business_unit_id=business_unit_id,
                    total_spend=float(amount),
                    percentage=float(amount / total_spend * 100) if total_spend else 0.0,
                    supplier_count=len(suppliers_by_bu.get(business_unit_id, set())),
                    category_count=len(categories_by_bu.get(business_unit_id, set())),
                    transaction_count=txn_count_by_bu.get(business_unit_id, 0),
                    addressable_spend=float(addressable_by_bu.get(business_unit_id, Decimal("0"))),
                    tail_spend=float(tail_amount_by_bu.get(business_unit_id, Decimal("0"))),
                    trend_pct=trend_pct,
                )
            )
        rows.sort(key=lambda r: r.total_spend, reverse=True)

        # SPEND-007: never derive or infer a visibility percentage - no
        # Finance-approved organizational spend denominator exists in this
        # schema today, so this always reports "not configured" rather
        # than fabricating a figure.
        visibility = OrganizationVisibility(
            is_configured=False,
            visibility_pct=None,
            message=(
                "A Finance-approved organizational spend denominator is not "
                "configured. Percentage of organizational budget is not "
                "shown to avoid a fabricated figure."
            ),
        )

        return ByOrganizationResponse(
            total_spend=float(total_spend),
            visibility=visibility,
            business_units=rows,
        )
