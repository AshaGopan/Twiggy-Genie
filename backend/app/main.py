from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db, lifespan
from app.services.auth import ensure_demo_accounts
from app.api import auth as auth_api
from app.api import commerce as commerce_api

app = FastAPI(
    title="Twiggy Genie API",
    version="1.0.0",
    description="FastAPI REST API for Twiggy Auth, Eval Token, and Commerce Service",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_api.router, prefix="/api/auth", tags=["Auth"])
app.include_router(auth_api.eval_router, prefix="/api/eval", tags=["Eval"])
app.include_router(commerce_api.router, prefix="/api", tags=["Commerce"])

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "twiggy-genie-backend"}

