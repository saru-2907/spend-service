from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.datasource_repository import DataSourceRepository
from app.repositories.ingestion_batch_repository import IngestionBatchRepository
from app.repositories.spend_signal_repository import SpendSignalRepository
from app.repositories.supplier_merge_suggestion_repository import (
    SupplierMergeSuggestionRepository,
)
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.dashboard import (
    AddressabilityBucket,
    AddressabilityResponse,
    CategorySpendItem,
    DashboardOverviewResponse,
    NeedsAttentionResponse,
    SpendByCategoryResponse,
    SpendTrendPoint,
    SpendTrendResponse,
    SpendTrendSeries,
    SupplierConcentrationPoint,
    SupplierConcentrationResponse,
    TailSpendDriverItem,
    TailSpendDriversResponse,
    TimeRangeOption,
    TimeRangesResponse,
)
from app.services.dashboard_service import DashboardService

# Domain status values used to derive the Dashboard KPIs. None of these are
# modeled as DB-level enums today, so they are centralized here as the single
# source of truth until the underlying tables enforce them.
ADDRESSABLE_STATUS = "ADDRESSABLE"
NOT_ADDRESSABLE_STATUS = "NOT_ADDRESSABLE"
UNMAPPED_BUCKET = "UNMAPPED"
CLASSIFIED_STATUS = "CLASSIFIED"
REVIEW_STATUS = "NEEDS_REVIEW"
SOURCE_STALE_STATUS = "STALE"
SOURCE_ERROR_STATUS = "ERROR"
SUPPLIER_PENDING_REVIEW_STATUS = "PENDING_REVIEW"
MERGE_SUGGESTION_PENDING_STATUS = "PENDING"
SPEND_SIGNAL_OPEN_STATUS = "OPEN"

# Classic 80/20 (Pareto) split used to derive "tail spend": the smallest
# suppliers whose combined spend falls outside this head-coverage threshold
# are counted as the long tail.
TAIL_HEAD_COVERAGE_PCT = Decimal("0.80")

# DASH-004: Tail supplier membership must be evaluated using a fixed
# "configured evaluation window", independent of whatever range the
# dashboard is currently displaying - otherwise switching the dashboard's
# date filter would redefine which suppliers count as Tail, which the
# story explicitly forbids. No policy value has been provided yet, so this
# defaults to trailing-12-months; confirm with product if a different
# window/threshold should apply.
TAIL_EVALUATION_RANGE_KEY = "trailing_12_months"

# "Top N suppliers = X% of spend" headline shown on the Supplier
# Concentration widget.
SUPPLIER_CONCENTRATION_TOP_N = 5

TIME_RANGE_LABELS = {
    "trailing_12_months": "Trailing 12 months",
    "ytd": "Year to date",
    "last_year": "Last year",
    "all": "All time",
}
DEFAULT_RANGE_KEY = "trailing_12_months"


class InvalidTimeRangeError(Exception):
    pass


class DashboardServiceImpl(DashboardService):
    """
    Concrete implementation of the DashboardService interface, backing the
    executive Dashboard screen (overview KPIs, spend trend, needs-attention
    queue, spend by category, and supported time ranges).
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.transaction_repo = TransactionRepository(session)
        self.datasource_repo = DataSourceRepository(session)
        self.ingestion_batch_repo = IngestionBatchRepository(session)
        self.supplier_repo = SupplierRepository(session)
        self.merge_suggestion_repo = SupplierMergeSuggestionRepository(session)
        self.spend_signal_repo = SpendSignalRepository(session)

    @staticmethod
    def _resolve_date_range(
        range_key: Optional[str],
    ) -> tuple[Optional[datetime], Optional[datetime]]:
        key = range_key or DEFAULT_RANGE_KEY
        if key not in TIME_RANGE_LABELS:
            raise InvalidTimeRangeError(key)

        # `posting_date` is stored as a naive UTC datetime (see
        # seed_spend_analytics.py's `as_utc`), so range bounds must match.
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if key == "trailing_12_months":
            # Approximated as 365 days; the project has no calendar-month
            # date-math dependency (e.g. dateutil) to lean on instead.
            return now - timedelta(days=365), now
        if key == "ytd":
            return datetime(now.year, 1, 1), now
        if key == "last_year":
            start = datetime(now.year - 1, 1, 1)
            end = datetime(now.year, 1, 1) - timedelta(microseconds=1)
            return start, end
        return None, None  # "all"

    @staticmethod
    def _resolve_prior_range(
        start_date: Optional[datetime], end_date: Optional[datetime]
    ) -> Optional[tuple[datetime, datetime]]:
        """
        The immediately preceding period of equal length, used to compute
        period-over-period change. Undefined for the open-ended "all" range.
        """
        if start_date is None or end_date is None:
            return None
        period_length = end_date - start_date
        prior_end = start_date - timedelta(microseconds=1)
        prior_start = prior_end - period_length
        return prior_start, prior_end

    @staticmethod
    def _split_tail_suppliers(
        supplier_totals: list[tuple[str, Decimal]],
    ) -> set[str]:
        """
        Classic 80/20 (Pareto) tail-spend split: suppliers are ranked by
        spend (over the fixed evaluation window - see
        `_resolve_tail_supplier_ids`), largest first. The smallest suppliers
        whose combined spend falls outside the configured head-coverage
        threshold are the "tail". Returns the tail supplier ids only; how
        much they spent in any particular display period is a separate
        question, answered against whatever range the caller is showing.
        """
        total = sum((amount for _, amount in supplier_totals), Decimal("0"))
        if total <= 0:
            return set()

        ranked = sorted(supplier_totals, key=lambda row: row[1], reverse=True)
        head_cutoff = total * TAIL_HEAD_COVERAGE_PCT

        running_total = Decimal("0")
        tail_ids: set[str] = set()
        for supplier_id, amount in ranked:
            if running_total < head_cutoff:
                running_total += amount
            else:
                tail_ids.add(supplier_id)
        return tail_ids

    async def _resolve_tail_supplier_ids(self, workspace_id: str) -> set[str]:
        """
        DASH-004: Tail supplier membership evaluated over a fixed window,
        independent of the dashboard's currently selected date range - see
        TAIL_EVALUATION_RANGE_KEY above.
        """
        eval_start, eval_end = self._resolve_date_range(TAIL_EVALUATION_RANGE_KEY)
        supplier_totals = await self.transaction_repo.sum_by_supplier(
            workspace_id, eval_start, eval_end
        )
        return self._split_tail_suppliers(supplier_totals)

    async def get_overview(
        self, workspace_id: str, range_key: Optional[str]
    ) -> DashboardOverviewResponse:
        start_date, end_date = self._resolve_date_range(range_key)

        total_spend = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date
        )
        addressable_spend = (
            await self.transaction_repo.sum_reporting_amount_by_category_addressability(
                workspace_id, ADDRESSABLE_STATUS, start_date, end_date
            )
        )
        # DASH-005: Classification Coverage uses absolute-value sums for
        # both numerator and denominator - distinct from `total_spend`
        # above, which stays signed/net per DASH-002.
        classified_spend_abs = (
            await self.transaction_repo.sum_reporting_amount_by_classification_status(
                workspace_id, CLASSIFIED_STATUS, start_date, end_date, absolute=True
            )
        )
        ingested_canonical_spend_abs = await self.transaction_repo.sum_reporting_amount(
            workspace_id, start_date, end_date, absolute=True
        )

        # DASH-004: tail membership is fixed (see _resolve_tail_supplier_ids);
        # only the spend total below is scoped to the currently selected range.
        tail_supplier_ids = await self._resolve_tail_supplier_ids(workspace_id)
        tail_supplier_count = len(tail_supplier_ids)
        tail_spend = await self.transaction_repo.sum_reporting_amount_for_suppliers(
            workspace_id, tail_supplier_ids, start_date, end_date
        )

        stale_source_count = await self.datasource_repo.count_by_status(
            workspace_id, SOURCE_STALE_STATUS
        )
        error_source_count = await self.datasource_repo.count_by_status(
            workspace_id, SOURCE_ERROR_STATUS
        )
        reconciliation_exception_count = (
            await self.ingestion_batch_repo.count_reconciliation_exceptions(workspace_id)
        )
        data_as_of = await self.ingestion_batch_repo.latest_completed_at(workspace_id)

        total_spend_change_pct: Optional[float] = None
        prior_range = self._resolve_prior_range(start_date, end_date)
        if prior_range is not None:
            prior_start, prior_end = prior_range
            prior_total = await self.transaction_repo.sum_reporting_amount(
                workspace_id, prior_start, prior_end
            )
            if prior_total:
                total_spend_change_pct = float(
                    (total_spend - prior_total) / prior_total * 100
                )

        addressable_spend_pct = (
            float(addressable_spend / total_spend * 100) if total_spend else 0.0
        )
        classification_coverage_pct = (
            float(classified_spend_abs / ingested_canonical_spend_abs * 100)
            if ingested_canonical_spend_abs
            else 0.0
        )

        return DashboardOverviewResponse(
            data_as_of=data_as_of,
            stale_source_count=stale_source_count,
            reconciliation_exception_count=reconciliation_exception_count,
            error_source_count=error_source_count,
            # Static for now: this deployment only ever runs the synthetic
            # mock AI classifier, there is no real-model flag to read yet.
            is_synthetic_classifier=True,
            total_spend=float(total_spend),
            total_spend_change_pct=total_spend_change_pct,
            addressable_spend=float(addressable_spend),
            addressable_spend_pct=addressable_spend_pct,
            tail_spend=float(tail_spend),
            tail_supplier_count=tail_supplier_count,
            classified_spend=float(classified_spend_abs),
            ingested_canonical_spend=float(ingested_canonical_spend_abs),
            classification_coverage_pct=classification_coverage_pct,
        )

    async def get_spend_trend(
        self, workspace_id: str, years: Optional[list[int]] = None
    ) -> SpendTrendResponse:
        rows = await self.transaction_repo.monthly_totals(workspace_id)

        amounts_by_year_month: dict[int, dict[int, Decimal]] = {}
        for year, month, amount in rows:
            amounts_by_year_month.setdefault(year, {})[month] = amount

        # DASH-008: "allow up to configured number of comparison years" /
        # "user views or changes year selections" - `years` lets the caller
        # pick which years to compare; defaults to every year with data.
        years_to_render = sorted(years) if years else sorted(amounts_by_year_month.keys())

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        series = []
        for year in years_to_render:
            month_amounts = amounts_by_year_month.get(year, {})
            points: list[SpendTrendPoint] = []
            for month in range(1, 13):
                if month in month_amounts:
                    points.append(
                        SpendTrendPoint(month=month, amount=float(month_amounts[month]))
                    )
                    continue
                if (year, month) > (now.year, now.month):
                    # Must not fill missing future months with fabricated
                    # values - simply omit them rather than zero-fill.
                    continue
                # A genuinely zero month (no transactions), not a future
                # one - zero-fill so the series aligns Jan-Dec.
                points.append(SpendTrendPoint(month=month, amount=0.0))
            series.append(SpendTrendSeries(year=year, points=points))

        return SpendTrendResponse(series=series)

    async def get_needs_attention(self, workspace_id: str) -> NeedsAttentionResponse:
        classification_reviews = await self.transaction_repo.count_by_classification_status(
            workspace_id, REVIEW_STATUS
        )
        new_supplier_reviews = await self.supplier_repo.count_by_status(
            workspace_id, SUPPLIER_PENDING_REVIEW_STATUS
        )
        supplier_match_reviews = await self.merge_suggestion_repo.count_by_status(
            workspace_id, MERGE_SUGGESTION_PENDING_STATUS
        )
        stale_sources = await self.datasource_repo.count_by_status(
            workspace_id, SOURCE_STALE_STATUS
        )
        reconciliation_exceptions = (
            await self.ingestion_batch_repo.count_reconciliation_exceptions(workspace_id)
        )
        error_sources = await self.datasource_repo.count_by_status(
            workspace_id, SOURCE_ERROR_STATUS
        )
        spend_signals = await self.spend_signal_repo.count_by_status(
            workspace_id, SPEND_SIGNAL_OPEN_STATUS
        )

        total = (
            classification_reviews
            + new_supplier_reviews
            + supplier_match_reviews
            + stale_sources
            + reconciliation_exceptions
            + error_sources
            + spend_signals
        )

        return NeedsAttentionResponse(
            classification_reviews=classification_reviews,
            new_supplier_reviews=new_supplier_reviews,
            supplier_match_reviews=supplier_match_reviews,
            stale_sources=stale_sources,
            reconciliation_exceptions=reconciliation_exceptions,
            error_sources=error_sources,
            spend_signals=spend_signals,
            total=total,
        )

    async def get_spend_by_category(
        self, workspace_id: str, range_key: Optional[str]
    ) -> SpendByCategoryResponse:
        start_date, end_date = self._resolve_date_range(range_key)
        rows = await self.transaction_repo.sum_by_category(
            workspace_id, start_date, end_date
        )

        total_spend = sum((amount for _, _, amount in rows), Decimal("0"))
        items = [
            CategorySpendItem(
                category_id=category_id,
                category_name=category_name,
                amount=float(amount),
                percentage=float(amount / total_spend * 100) if total_spend else 0.0,
            )
            for category_id, category_name, amount in rows
        ]
        return SpendByCategoryResponse(total_spend=float(total_spend), items=items)

    def get_time_ranges(self) -> TimeRangesResponse:
        options = [
            TimeRangeOption(key=key, label=label)
            for key, label in TIME_RANGE_LABELS.items()
        ]
        return TimeRangesResponse(default_key=DEFAULT_RANGE_KEY, options=options)

    async def get_addressability(
        self, workspace_id: str, range_key: Optional[str]
    ) -> AddressabilityResponse:
        start_date, end_date = self._resolve_date_range(range_key)
        buckets = await self.transaction_repo.sum_by_addressability_bucket(
            workspace_id, start_date, end_date
        )
        total_spend = sum(buckets.values(), Decimal("0"))

        def _bucket(label: str) -> AddressabilityBucket:
            amount = buckets.get(label, Decimal("0"))
            percentage = float(amount / total_spend * 100) if total_spend else 0.0
            return AddressabilityBucket(
                label=label, amount=float(amount), percentage=percentage
            )

        return AddressabilityResponse(
            total_spend=float(total_spend),
            addressable=_bucket(ADDRESSABLE_STATUS),
            non_addressable=_bucket(NOT_ADDRESSABLE_STATUS),
            unmapped=_bucket(UNMAPPED_BUCKET),
        )

    async def get_supplier_concentration(
        self, workspace_id: str, range_key: Optional[str]
    ) -> SupplierConcentrationResponse:
        start_date, end_date = self._resolve_date_range(range_key)
        rows = await self.transaction_repo.sum_by_supplier_with_name(
            workspace_id, start_date, end_date
        )
        total_spend = sum((amount for _, _, amount in rows), Decimal("0"))

        points: list[SupplierConcentrationPoint] = []
        running_total = Decimal("0")
        for rank, (supplier_id, supplier_name, amount) in enumerate(rows, start=1):
            running_total += amount
            cumulative_pct = (
                float(running_total / total_spend * 100) if total_spend else 0.0
            )
            points.append(
                SupplierConcentrationPoint(
                    rank=rank,
                    supplier_id=supplier_id,
                    supplier_name=supplier_name,
                    amount=float(amount),
                    cumulative_amount=float(running_total),
                    cumulative_percentage=cumulative_pct,
                )
            )

        top_n_index = min(SUPPLIER_CONCENTRATION_TOP_N, len(points)) - 1
        top_n_share_pct = points[top_n_index].cumulative_percentage if points else 0.0

        return SupplierConcentrationResponse(
            total_spend=float(total_spend),
            top_n_share_pct=top_n_share_pct,
            top_n=SUPPLIER_CONCENTRATION_TOP_N,
            points=points,
        )

    async def get_tail_spend_drivers(
        self, workspace_id: str, range_key: Optional[str]
    ) -> TailSpendDriversResponse:
        start_date, end_date = self._resolve_date_range(range_key)

        # DASH-004: tail membership is fixed (see _resolve_tail_supplier_ids);
        # only the category breakdown below is scoped to the selected range.
        tail_supplier_ids = await self._resolve_tail_supplier_ids(workspace_id)
        tail_supplier_count = len(tail_supplier_ids)

        if not tail_supplier_ids:
            return TailSpendDriversResponse(
                tail_spend=0.0, tail_supplier_count=0, drivers=[]
            )

        rows = await self.transaction_repo.sum_by_category_for_suppliers(
            workspace_id, tail_supplier_ids, start_date, end_date
        )
        tail_spend = sum((amount for _, _, amount in rows), Decimal("0"))
        drivers = [
            TailSpendDriverItem(
                category_id=category_id,
                category_name=category_name,
                amount=float(amount),
                percentage=float(amount / tail_spend * 100) if tail_spend else 0.0,
            )
            for category_id, category_name, amount in rows
        ]

        return TailSpendDriversResponse(
            tail_spend=float(tail_spend),
            tail_supplier_count=tail_supplier_count,
            drivers=drivers,
        )
