from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import (
    analytics_router,
    classification_router,
    dashboard_router,
    spend_analysis_router,
    taxonomy_router,
)
    
from app.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Automatically initialize the database and tables on startup
    await init_db()
    yield

app = FastAPI(
    title="Spend Analysis Service",
    description="Python microservice handling ingestion, currency translation, rules engine, and AI classification",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def extract_tenant_context_middleware(request: Request, call_next):
    org_id = request.headers.get("X-Org-Id")
    user_id = request.headers.get("X-User-Id")
    user_role = request.headers.get("X-User-Role")
    
    request.state.org_id = org_id
    request.state.user_id = user_id
    request.state.user_role = user_role
    
    internal_token = request.headers.get("X-Internal-Token")
    if internal_token and internal_token == settings.INTERNAL_TOKEN:
        request.state.is_internal = True
    else:
        request.state.is_internal = False
        
    response = await call_next(request)
    return response

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "spend-analysis-python"}

API_V1_PREFIX = "/api/v1"

app.include_router(analytics_router, prefix=API_V1_PREFIX)
app.include_router(classification_router, prefix=API_V1_PREFIX)
app.include_router(dashboard_router, prefix=API_V1_PREFIX)
app.include_router(spend_analysis_router, prefix=API_V1_PREFIX)
app.include_router(taxonomy_router, prefix=API_V1_PREFIX)
