import asyncio
from sqlalchemy import text
from app.database import AsyncSessionLocal

async def main():
    async with AsyncSessionLocal() as session:
        tables = [
            "classification_decisions", "human_decision_events", "duplicate_payment_alerts", 
            "supplier_merge_suggestions", "budget_lines", "transaction_lines", "sync_batches", 
            "category_addressability", "categories", "supplier_aliases", "suppliers", 
            "data_sources", "exchange_rates", "product_events", "spend_signals"
        ]
        print("Database record counts:")
        for t in tables:
            res = await session.execute(text(f"SELECT count(*) FROM {t}"))
            count = res.scalar()
            print(f" - {t}: {count}")

if __name__ == "__main__":
    asyncio.run(main())
