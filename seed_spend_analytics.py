"""
Seed script for `spend_analytics_db`.

Reads the raw mock data from Book_4.xlsx and splits it across the models
defined in the spend_analytics_db schema:

    DataSource -> IngestionBatch -> Transaction -> ClassificationDecision
    Supplier
    Category
    ExchangeRate
    ...and other supporting/analytical tables
"""

import asyncio
import json
import sys
import uuid
from datetime import datetime, timezone
from collections import defaultdict

import openpyxl
from sqlalchemy import text
from app.database import AsyncSessionLocal
from app.models import (
    DataSource,
    IngestionBatch,
    Supplier,
    SupplierAlias,
    Category,
    Transaction,
    ClassificationRule,
    ClassificationDecision,
    HumanDecisionEvent,
    BudgetLine,
    SupplierMergeSuggestion,
    DuplicatePaymentAlert,
    SpendSignal,
    ExchangeRate,
    AuditEvent,
    DecisionItem,
    SavedReport,
    SourcingOpportunity,
)

# Fixed org id — sourced from the auth-service-v1 DB (Organization "Orion Precision")
ORGANIZATION_ID = "6edf4a6a-81ac-4f9c-9210-15a0f960c218"


def load_rows(xlsx_path: str) -> list[dict]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["Sheet1"]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    return [dict(zip(header, r)) for r in rows[1:]]


def as_utc(dt):
    if dt is None:
        return None
    if isinstance(dt, datetime):
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.replace(tzinfo=None)
    return dt


def domain_from_source_system(source_system_id: str) -> str:
    # e.g. "ERP-SAP-01" -> "ERP", "FILE-UPLOAD-05" -> "FILE", "AP-LEDGER-03" -> "AP"
    return source_system_id.split("-")[0]


def slugify(name: str) -> str:
    return name.strip().lower().replace(" ", "-").replace("&", "and")


async def main():
    clear_flag = "--clear" in sys.argv
    args = [arg for arg in sys.argv[1:] if arg != "--clear"]
    xlsx_path = args[0] if len(args) > 0 else "Book_4.xlsx"
    
    if clear_flag:
        async with AsyncSessionLocal() as session:
            tables = [
                "classification_decisions", "human_decision_events", "duplicate_payment_alerts", 
                "supplier_merge_suggestions", "budget_lines", "transactions", "ingestion_batches", 
                "categories", "supplier_aliases", "suppliers", 
                "data_sources", "exchange_rates", "audit_events", "spend_signals",
                "decision_items", "saved_reports", "sourcing_opportunities"
            ]
            table_list = ", ".join(tables)
            print("Clearing existing data from database tables...")
            await session.execute(text(f"TRUNCATE TABLE {table_list} CASCADE;"))
            await session.commit()
            print("Database cleared successfully.")
            
    rows = load_rows(xlsx_path)

    # ---------------------------------------------------------------
    # 1. DATA SOURCES (unique by Source System ID)
    # ---------------------------------------------------------------
    data_sources: dict[str, dict] = {}
    for r in rows:
        sid = r["Source System ID"]
        if sid not in data_sources:
            data_sources[sid] = {
                "id": str(uuid.uuid4()),
                "workspace_id": ORGANIZATION_ID,
                "name": sid,
                "type": domain_from_source_system(sid),
                "domain": domain_from_source_system(sid),
                "expected_cadence_days": 1,  # not present in sheet, default assumption
                "precedence_rank": 1,
                "status": "HEALTHY",
            }

    # ---------------------------------------------------------------
    # 2. SUPPLIERS (unique by Supplier ID)
    # ---------------------------------------------------------------
    suppliers: dict[str, dict] = {}
    for r in rows:
        sup_id = r["Supplier ID"]
        if sup_id not in suppliers:
            suppliers[sup_id] = {
                "id": sup_id,
                "workspace_id": ORGANIZATION_ID,
                "display_name": r["Supplier Name"],
                "status": "ACTIVE",
            }

    # ---------------------------------------------------------------
    # 3. CATEGORIES (unique by Category name, flat — no hierarchy in data)
    # ---------------------------------------------------------------
    categories: dict[str, dict] = {}
    for r in rows:
        cat_name = r["Category"]
        if cat_name not in categories:
            categories[cat_name] = {
                "id": str(uuid.uuid4()),
                "workspace_id": ORGANIZATION_ID,
                "code": slugify(cat_name),
                "name": cat_name,
                "level": 0,
                "status": "ACTIVE",
                "addressability_status": "UNREVIEWED",
                "display_order": len(categories),
            }

    # ---------------------------------------------------------------
    # 4. INGESTION BATCHES (one synthesized batch per DataSource)
    # ---------------------------------------------------------------
    rows_by_source = defaultdict(list)
    for r in rows:
        rows_by_source[r["Source System ID"]].append(r)

    ingestion_batches: dict[str, dict] = {}
    for sid, source_rows in rows_by_source.items():
        posting_dates = [as_utc(r["Posting Date"]) for r in source_rows if r["Posting Date"]]
        accepted = sum(1 for r in source_rows if r["Validation Status"] == "Valid")
        rejected = sum(1 for r in source_rows if r["Validation Status"] not in ("Valid",))
        accepted_amount = sum(
            float(r["Reporting Amount USD"] or 0)
            for r in source_rows
            if r["Reconciliation Status"] == "Reconciled"
        )
        ingestion_batches[sid] = {
            "id": str(uuid.uuid4()),
            "workspace_id": ORGANIZATION_ID,
            "data_source_id": data_sources[sid]["id"],
            "status": "PUBLISHED",
            "raw_count": len(source_rows),
            "accepted_count": accepted,
            "rejected_count": rejected,
            "source_control_amount": None,
            "accepted_amount": accepted_amount,
            "reconciliation_variance": 0.0,
            "started_at": min(posting_dates) if posting_dates else as_utc(datetime.now(timezone.utc)),
            "completed_at": max(posting_dates) if posting_dates else as_utc(datetime.now(timezone.utc)),
        }

    # ---------------------------------------------------------------
    # 5. TRANSACTIONS + 6. CLASSIFICATION DECISIONS (one pair per row)
    # ---------------------------------------------------------------
    transactions_data = []
    classification_decisions_data = []
    for r in rows:
        tx_id = str(uuid.uuid4())
        sid = r["Source System ID"]
        transactions_data.append({
            "id": tx_id,
            "workspace_id": ORGANIZATION_ID,
            "source_id": data_sources[sid]["id"],
            "ingestion_batch_id": ingestion_batches[sid]["id"],
            "source_record_id": r["Purchase Order ID"],
            "posting_date": as_utc(r["Posting Date"]),
            "raw_supplier_name": r["Supplier Name"],
            "normalized_supplier_id": r["Supplier ID"],
            "gl_code": None,
            "description": r["Item Name"],
            "category_id": categories[r["Category"]]["id"],
            "native_amount": r["Native Amount"],
            "native_currency": r["Native Currency"],
            "reporting_amount": r["Reporting Amount USD"],
            "reporting_currency": r["Reporting Currency"],
            "business_unit_id": None,
            "invoice_number": None,
            "po_number": r["Purchase Order ID"],
            "classification_origin": (r["Classification Origin"] or "").upper().replace("-", "_"),
            "classification_confidence": None,
            "classification_status": "CLASSIFIED",
            "data_quality_status": "CLEAN",
        })

        classification_decisions_data.append({
            "id": str(uuid.uuid4()),
            "workspace_id": ORGANIZATION_ID,
            "transaction_id": tx_id,
            "suggested_category_id": categories[r["Category"]]["id"],
            "final_category_id": categories[r["Category"]]["id"],
            "origin": (r["Classification Origin"] or "").upper().replace("-", "_"),
            "confidence": None,
            "model_version": None,
            "rule_id": None,
            "rule_version": None,
            "actor_user_id": None,
            "reason": None,
            "correlation_id": None,
        })

    # ---------------------------------------------------------------
    # 5b. Flag a handful of transactions as pending classification review
    #     (one per distinct supplier+category pattern, varying confidence)
    #     so the Classification Review queue has data to work with.
    # ---------------------------------------------------------------
    review_confidences = [0.42, 0.58, 0.72, 0.35, 0.81]
    seen_patterns = set()
    review_candidate_indices = []
    for i, tx in enumerate(transactions_data):
        pattern = (tx["normalized_supplier_id"], tx["category_id"])
        if pattern in seen_patterns:
            continue
        seen_patterns.add(pattern)
        review_candidate_indices.append(i)
        if len(review_candidate_indices) >= len(review_confidences):
            break

    review_decision_items_data = []
    for n, i in enumerate(review_candidate_indices):
        tx = transactions_data[i]
        cd = classification_decisions_data[i]
        confidence = review_confidences[n]
        tx["classification_status"] = "REVIEW_REQUIRED"
        tx["classification_confidence"] = confidence
        cd["confidence"] = confidence
        cd["model_version"] = "synthetic-classifier-v1"
        review_decision_items_data.append({
            "id": str(uuid.uuid4()),
            "workspace_id": ORGANIZATION_ID,
            "type": "CLASSIFICATION_REVIEW",
            "status": "OPEN",
            "priority": (n % 5) + 1,
            "assigned_to": None,
            "source_object_type": "Transaction",
            "source_object_id": tx["id"],
            "evidence": json.dumps({
                "transactionId": tx["id"],
                "proposedCategoryId": tx["category_id"],
                "confidence": confidence,
                "synthetic": True,
                "modelVersion": "synthetic-classifier-v1",
            }),
        })

    # ---------------------------------------------------------------
    # 7. EXCHANGE RATES (unique by currency pair + rate date)
    # ---------------------------------------------------------------
    exchange_rates_data: dict[tuple, dict] = {}
    for r in rows:
        rate_date = as_utc(r["Posting Date"])
        key = (r["Native Currency"], "USD", rate_date)
        if r["Native Currency"] != "USD" and key not in exchange_rates_data:
            exchange_rates_data[key] = {
                "id": str(uuid.uuid4()),
                "from_currency": r["Native Currency"],
                "to_currency": "USD",
                "rate_date": rate_date,
                "rate_value": r["Currency Rate To USD"],
                "provider": "OpenExchangeRates",
            }

    # ---------------------------------------------------------------
    # WRITE TO DB (using direct ORM instantiation for simplicity & completeness)
    # ---------------------------------------------------------------
    async with AsyncSessionLocal() as session:
        # Seed 1: DataSources
        data_sources_models = [DataSource(**ds) for ds in data_sources.values()]
        session.add_all(data_sources_models)
        
        # Seed 2: Suppliers
        suppliers_models = [Supplier(**sup) for sup in suppliers.values()]
        session.add_all(suppliers_models)
        
        # Seed 3: Categories
        categories_models = [Category(**cat) for cat in categories.values()]
        session.add_all(categories_models)
        
        # Seed 4: IngestionBatches
        ingestion_batches_models = [IngestionBatch(**ib) for ib in ingestion_batches.values()]
        session.add_all(ingestion_batches_models)
        
        # Seed 5: Transactions
        transactions_models = [Transaction(**tx) for tx in transactions_data]
        session.add_all(transactions_models)
        
        # Seed 6: ClassificationDecisions
        decisions_models = [ClassificationDecision(**cd) for cd in classification_decisions_data]
        session.add_all(decisions_models)
        
        # Seed 7: ExchangeRates
        exchange_rates_models = [ExchangeRate(**er) for er in exchange_rates_data.values()]
        session.add_all(exchange_rates_models)

        # -----------------------------------------------------------
        # Seed 8: SupplierAliases
        # -----------------------------------------------------------
        supplier_aliases = []
        for sup in suppliers.values():
            supplier_aliases.append(SupplierAlias(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                supplier_id=sup["id"],
                raw_name=sup["display_name"] + " Inc.",
                status="ACTIVE",
                confidence=1.0
            ))
        session.add_all(supplier_aliases)

        # -----------------------------------------------------------
        # Seed 9: ClassificationRules
        # -----------------------------------------------------------
        classification_rules = []
        if categories:
            cat_list = list(categories.values())
            classification_rules.append(ClassificationRule(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                name="Cloud Spend Rule",
                priority=10,
                conditions='{"field": "raw_supplier_name", "operator": "CONTAINS", "value": "Amazon"}',
                target_category_id=cat_list[0]["id"],
                status="ACTIVE",
                version=1,
                created_by="system-seeder"
            ))
            if len(cat_list) > 1:
                classification_rules.append(ClassificationRule(
                    id=str(uuid.uuid4()),
                    workspace_id=ORGANIZATION_ID,
                    name="Office Supplies Rule",
                    priority=20,
                    conditions='{"field": "raw_supplier_name", "operator": "CONTAINS", "value": "Staples"}',
                    target_category_id=cat_list[1]["id"],
                    status="ACTIVE",
                    version=1,
                    created_by="system-seeder"
                ))
        session.add_all(classification_rules)

        # -----------------------------------------------------------
        # Seed 10: HumanDecisionEvents
        # -----------------------------------------------------------
        human_decision_events = []
        # Link to first classification decision if available
        if decisions_models:
            human_decision_events.append(HumanDecisionEvent(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                decision_id=decisions_models[0].id,
                event_type="CONFIRM",
                reason="Verified by procurement manager",
                note="Seed verification note",
                actor_id="user-123"
            ))
        session.add_all(human_decision_events)

        # -----------------------------------------------------------
        # Seed 11: BudgetLines
        # -----------------------------------------------------------
        budget_lines = []
        for cat in categories.values():
            budget_lines.append(BudgetLine(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                category_id=cat["id"],
                business_unit_id="BU-IT",
                amount=50000.0,
                budget_month=datetime(2026, 8, 1),
                version=1,
                created_by="system-seeder"
            ))
        session.add_all(budget_lines)

        # -----------------------------------------------------------
        # Seed 12: SupplierMergeSuggestions
        # -----------------------------------------------------------
        supplier_merge_suggestions = []
        if len(suppliers) >= 2:
            sup_list = list(suppliers.values())
            supplier_merge_suggestions.append(SupplierMergeSuggestion(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                supplier_id_1=sup_list[0]["id"],
                supplier_id_2=sup_list[1]["id"],
                similarity_score=0.85,
                status="PENDING",
                reason="Highly similar names and addresses"
            ))
        session.add_all(supplier_merge_suggestions)

        # -----------------------------------------------------------
        # Seed 13: DuplicatePaymentAlerts
        # -----------------------------------------------------------
        duplicate_payment_alerts = []
        if len(transactions_models) >= 2:
            duplicate_payment_alerts.append(DuplicatePaymentAlert(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                transaction_id_1=transactions_models[0].id,
                transaction_id_2=transactions_models[1].id,
                status="PENDING",
                reason="Same amount, date, and supplier"
            ))
        session.add_all(duplicate_payment_alerts)

        # -----------------------------------------------------------
        # Seed 14: SpendSignals
        # -----------------------------------------------------------
        spend_signals = []
        if categories:
            cat_list = list(categories.values())
            spend_signals.append(SpendSignal(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                signal_type="SPIKE",
                scope_type="CATEGORY",
                scope_id=cat_list[0]["id"],
                scope_name=cat_list[0]["name"],
                status="OPEN",
                severity="MEDIUM",
                title="Spike in Cloud Spend",
                summary="Spend increased by 45% compared to previous month",
                evidence='{"current": 12000, "previous": 8275}',
                metric_snapshot='{"current": 12000}',
                current_value=12000.0,
                comparison_value=8275.0,
                deduplication_key=f"SPIKE|CATEGORY|{cat_list[0]['id']}|2026-08-01",
                policy_snapshot='{"threshold": 30.0}',
                triggered_at=as_utc(datetime.now(timezone.utc))
            ))
        session.add_all(spend_signals)

        # -----------------------------------------------------------
        # Seed 15: AuditEvents
        # -----------------------------------------------------------
        audit_events = [
            AuditEvent(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                actor_id="user-123",
                actor_role="ADMIN",
                event_type="CLASSIFICATION_RULE_CREATE",
                object_type="ClassificationRule",
                object_id="some-rule-id",
                previous_value=None,
                new_value='{"name": "Cloud Spend Rule"}',
                reason="Automated classification setup",
                correlation_id=str(uuid.uuid4()),
                timestamp=as_utc(datetime.now(timezone.utc))
            )
        ]
        session.add_all(audit_events)

        # -----------------------------------------------------------
        # Seed 16: DecisionItems
        # -----------------------------------------------------------
        decision_items = [
            DecisionItem(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                type="MERGE_SUPPLIERS",
                status="OPEN",
                priority=1,
                assigned_to="user-123",
                source_object_type="SupplierMergeSuggestion",
                source_object_id="some-suggestion-id",
                evidence='{"score": 0.85}'
            )
        ]
        decision_items.extend(DecisionItem(**d) for d in review_decision_items_data)
        session.add_all(decision_items)

        # -----------------------------------------------------------
        # Seed 17: SavedReports
        # -----------------------------------------------------------
        saved_reports = [
            SavedReport(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                name="Q3 Cloud Spend Analytics",
                report_type="SPEND_OVERVIEW",
                scope='{"categories": ["Cloud Services"]}',
                owner_id="user-123",
                description="Overview of spend in cloud infrastructure services"
            )
        ]
        session.add_all(saved_reports)

        # -----------------------------------------------------------
        # Seed 18: SourcingOpportunities
        # -----------------------------------------------------------
        sourcing_opportunities = []
        if categories and spend_signals:
            cat_list = list(categories.values())
            sourcing_opportunities.append(SourcingOpportunity(
                id=str(uuid.uuid4()),
                workspace_id=ORGANIZATION_ID,
                title="Consolidate Cloud Vendors",
                category_id=cat_list[0]["id"],
                originating_signal_id=spend_signals[0].id,
                status="OPEN",
                owner="user-123",
                notes="Consolidating multi-cloud spend into AWS to negotiate tier discounts."
            ))
        session.add_all(sourcing_opportunities)

        await session.commit()
        print(f"Successfully seeded database tables with comprehensive mock data.")


if __name__ == "__main__":
    asyncio.run(main())