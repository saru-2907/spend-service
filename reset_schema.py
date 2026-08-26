"""
One-off utility: drops and recreates the `public` schema in the target
database, wiping all tables. Use this when the live DB schema has drifted
from the current SQLAlchemy models (e.g. after a model refactor), since
`create_all` only creates missing tables and never alters existing ones.

Run once, then restart the app (or call init_db()) to recreate tables
from the current models, then re-run seed_spend_analytics.py.
"""

import asyncio
from sqlalchemy import text
from app.database import engine


async def main():
    async with engine.begin() as conn:
        print("Dropping schema 'public' (all tables)...")
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
        print("Schema reset complete.")


if __name__ == "__main__":
    asyncio.run(main())
