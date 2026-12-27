import contextlib
import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import jwt

from backend.app.db.session import get_db, lifespan as db_lifespan
from backend.app.services.auth import JWT_SECRET, JWT_ALGORITHM
from backend.app.mcp_server import mcp, current_mcp_user_id
from backend.app.api import auth as auth_api
from backend.app.api import commerce as commerce_api
from backend.app.api import chat as chat_api

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async with contextlib.AsyncExitStack() as stack:
        await stack.enter_async_context(mcp.session_manager.run())
        try:
            await stack.enter_async_context(db_lifespan(app))
        except TypeError:
            await stack.enter_async_context(db_lifespan())
        yield

app = FastAPI(
    title="Twiggy Genie API",
    version="1.0.0",
    description="FastAPI REST API for Twiggy Auth, Eval Token, and Commerce Service",
    lifespan=lifespan
)

cors_origins_env = os.getenv(
    "CORS_ORIGINS",
    "https://twiggy-genie-nu-sandy.vercel.app,http://localhost:3000,http://127.0.0.1:3000"
)
origins = [origin.strip().rstrip("/") for origin in cors_origins_env.split(",") if origin.strip()]

if "*" in origins:
    allow_origins = ["*"]
    allow_credentials = False
else:
    allow_origins = origins
    allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "mcp-protocol-version", "mcp-session-id"],
    expose_headers=["mcp-session-id"],
)

@app.middleware("http")
async def mcp_auth_middleware(request: Request, call_next):
    path = request.url.path
    if path == "/mcp" or path.startswith("/mcp/"):
        if request.method == "OPTIONS":
            return await call_next(request)
        
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing bearer token"})
        
        token = auth_header.split(" ")[1]
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            user_id = payload.get("sub")
            if not user_id:
                return JSONResponse(status_code=401, content={"detail": "Invalid or missing bearer token"})
        except jwt.PyJWTError:
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing bearer token"})
        
        token_ctx = current_mcp_user_id.set(user_id)
        try:
            return await call_next(request)
        finally:
            current_mcp_user_id.reset(token_ctx)
    else:
        return await call_next(request)

app.include_router(auth_api.router, prefix="/api/auth", tags=["Auth"])
app.include_router(auth_api.eval_router, prefix="/api/eval", tags=["Eval"])
app.include_router(commerce_api.router, prefix="/api", tags=["Commerce"])
app.include_router(chat_api.router, prefix="/api/chat", tags=["Chat"])

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "twiggy-genie-backend"}

app.mount("/", mcp.streamable_http_app())


