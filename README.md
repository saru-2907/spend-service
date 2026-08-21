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
│   │   ├── base.py         # Base class for all ORM models
│   │   └── spend.py        # All DB tables defined as Python classes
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

1. **Database Model:** Define your database table and relations in [`app/models/spend.py`](file:///c:/Sarumathi/Projects/Source360/spend-service/app/models/spend.py).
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
```bash
# Optional: Clear out old tables
python clear_db.py

# Seed database with Book_4.xlsx mock data
python seed_spend_analytics.py
```

### 4. Run the Dev Server
```bash
python -m uvicorn app.main:app --reload --port 8000
```
* Interactive API Documentation will be available at: http://localhost:8000/docs

---

## 🔍 Code Linting & Static Type Checking

We use **Pyrefly** (developed by Meta) to ensure strict type compliance. Run checks before making a commit:

```bash
# Run the type checker
pyrefly check
```
Configuration is managed in [`pyrefly.toml`].
