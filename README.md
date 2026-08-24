# Spend Service

A backend service built with Python and FastAPI for managing, type-checking, and classifying corporate spend data.

---

## 📂 Folder Structure & Architectural Layers

This service follows a layered architecture to maintain separation of concerns:

```text
spend-service/
├── app/
│   ├── config.py           # Application configurations & Env Variables (Pydantic Settings)
│   ├── database.py         # SQLAlchemy DB engine & async session setup
│   ├── main.py             # FastAPI App entrypoint (registers routers & startup tasks)
│   │
│   ├── models/             # 1. Database Schema definition (SQLAlchemy ORM)
│   │   ├── __init__.py     # Package entrypoint that exposes all models
│   │   ├── base.py         # Base class for all ORM models
│   │   ├── datasource.py   # DataSource and IngestionBatch models
│   │   ├── supplier.py     # Supplier and alias models
│   │   ├── category.py     # Category model
│   │   ├── transaction.py  # Transaction and duplicate alert models
│   │   ├── classification.py # Classification rules and decisions
│   │   ├── budget.py       # Budget models
│   │   └── ...             # Other modular domain models
│   │
│   ├── schemas/            # 2. Request validation & Response serialization (Pydantic)
│   │   └── *.py            # DTO schemas for transactions, suppliers, categories, etc.
│   │
│   ├── repositories/       # 3. Database Queries & Data Access (SQLAlchemy async)
│   │   ├── base_repository.py  # Generic CRUD operations
│   │   └── *_repository.py # Specific CRUD queries per model
│   │
│   ├── services/           # 4. Business logic contracts (Interfaces)
│   │   └── *_service.py    # Abstracts the methods a service must implement
│   │
│   ├── service_impl/       # 5. Service implementations (Concrete logic)
│   │   └── *_service_impl.py # Contains actual business computations
│   │
│   └── routers/            # 6. HTTP Endpoints (FastAPI controllers)
│       └── *.py            # Binds HTTP routes, accepts schemas, calls services
│
├── seed_spend_analytics.py # DB seed script (reads Book_4.xlsx & populates tables)
├── clear_db.py             # Utility to truncate all database tables
├── pyrefly.toml            # Linter & Type-checker configuration
└── requirements.txt        # Python dependency list
```

### Layer Responsibilities
* **Models Layer (`app/models/`):** Defines the physical database schema structure.
* **Schemas Layer (`app/schemas/`):** Handles input validation and structures the JSON API payloads.
* **Repository Layer (`app/repositories/`):** Isolates all raw SQL/SQLAlchemy database queries.
* **Services (`app/services/` and `app/service_impl/`):** Declares and implements business domain logic.
* **Routers (`app/routers/`):** Defind HTTP endpoints and links schemas to service execution.

---

## 🔄 Request Lifecycle / Data Flow

For any API action, the data flows sequentially through these layers:

```mermaid
graph TD
    Client[HTTP Client] -->|1. Request JSON| Router[Routers / Endpoints]
    Router -->|2. Validates Request| Schema[Schemas / Pydantic]
    Router -->|3. Calls Business Logic| Service[Service Implementation]
    Service -->|4. Requests Data| Repository[Repositories]
    Repository -->|5. Queries Database| Models[SQLAlchemy ORM Models]
    Models -->|6. Result Set| Repository
    Repository -->|7. ORM Entity| Service
    Service -->|8. Processed Data| Router
    Router -->|9. Response JSON| Client
```

---

## 🛠️ Step-by-Step Module Development Guide

When implementing a new module (e.g., `Category`, `Supplier`, `Transaction`), develop the layers in this bottom-up sequence:

1. **Database Model:** Define your database table and relations in a new model file under [`app/models/`](file:///c:/Users/arun/Arunachalam/source360/spend-service/app/models/) and export it in `app/models/__init__.py`.
2. **Repository:** Create a repository in [`app/repositories/`](file:///c:/Sarumathi/Projects/Source360/spend-service/app/repositories/) that extends `BaseRepository` for async database access.
3. **Schemas:** Define the request inputs and response structures in [`app/schemas/`](file:///c:/Sarumathi/Projects/Source360/spend-service/app/schemas/).
4. **Service Contract:** Declare interface methods in [`app/services/`](file:///c:/Sarumathi/Projects/Source360/spend-service/app/services/).
5. **Service Implementation:** Implement the contract in [`app/service_impl/`](file:///c:/Sarumathi/Projects/Source360/spend-service/app/service_impl/).
6. **Router:** Create router endpoints in [`app/routers/`](file:///c:/Sarumathi/Projects/Source360/spend-service/app/routers/) to expose functionality over HTTP.

---

## ⚙️ Local Development Setup

Follow these steps to run the service locally:

### 1. Set Up Virtual Environment
```bash
python -m venv venv

# On Windows (PowerShell/CMD):
.\venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Initialize & Seed Database
Ensure you have configured your environment variables in `.env`.

* **Automatic DB & Table Setup:** The service automatically checks for, creates, and initializes the database (`spend_analytics_db`) and all 18 tables on application startup. You don't need to run database creation commands manually.
* **Seed Database:** Run the seed script to load mock data from `Book_4.xlsx`:
  ```bash
  # Seed database with Book_4.xlsx mock data
  python seed_spend_analytics.py
  ```
  *(Note: You can run `python clear_db.py` beforehand if you need to wipe table records.)*

### 4. Run the Dev Server
```bash
python -m uvicorn app.main:app --reload --port 8000
```
* Interactive API Documentation will be available at: http://localhost:8000/docs

---

## 🗄️ Database Migrations (Alembic)

We use **Alembic** to manage database schema evolution. Alembic handles migrations synchronously (using a synchronous connection wrapper over the same database URL configured in `.env`).

### 1. Apply Pending Migrations
To bring your database schema up-to-date with all existing migrations, run:
```bash
alembic upgrade head
```

> [!NOTE]
> If the database was initialized automatically via application startup (`Base.metadata.create_all`), you should stamp the database at the current revision so Alembic knows the tables already exist and doesn't try to recreate them:
> ```bash
> alembic stamp head
> ```

### 2. Create a New Migration
When you modify database models in the [`app/models/`](file:///c:/Users/arun/Arunachalam/source360/spend-service/app/models/) directory:

1. **Autogenerate a new revision:**
   ```bash
   alembic revision --autogenerate -m "describe your changes"
   ```
2. **Review the migration:**
   Check the newly created Python file under [`alembic/versions/`](file:///c:/Users/arun/Arunachalam/source360/spend-service/alembic/versions/). Ensure it correctly captures your model changes.
3. **Apply the migration:**
   ```bash
   alembic upgrade head
   ```

### 3. Downgrade a Migration
To rollback the latest migration:
```bash
alembic downgrade -1
```
Or to downgrade to a specific revision ID:
```bash
alembic downgrade <revision_id>
```

---

## 🔍 Code Linting & Static Type Checking

We use **Pyrefly** (developed by Meta) to ensure strict type compliance. Run checks before making a commit:

```bash
# Run the type checker
pyrefly check
```
Configuration is managed in [`pyrefly.toml`].
