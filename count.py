import asyncio
from sqlalchemy import text
from app.database import AsyncSessionLocal

async def main():
    async with AsyncSessionLocal() as session:
        tables = [
            "classification_decisions", "human_decision_events", "duplicate_payment_alerts", 
            "supplier_merge_suggestions", "budget_lines", "transactions", "ingestion_batches", 
            "categories", "supplier_aliases", "suppliers", 
            "data_sources", "exchange_rates", "audit_events", "spend_signals",
            "decision_items", "saved_reports", "sourcing_opportunities"
        ]
        print("Database record counts:")
        for t in tables:
            res = await session.execute(text(f"SELECT count(*) FROM {t}"))
            count = res.scalar()
            print(f" - {t}: {count}")

if __name__ == "__main__":
    asyncio.run(main())
