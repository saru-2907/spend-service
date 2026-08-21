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
        table_list = ", ".join(tables)
        print("Clearing all data from database tables...")
        await session.execute(text(f"TRUNCATE TABLE {table_list} CASCADE;"))
        await session.commit()
        print("Database cleared successfully (all tables are now empty).")

if __name__ == "__main__":
    asyncio.run(main())
