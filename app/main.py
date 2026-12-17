import time
import uuid

import structlog

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel, Field

from app.config import settings
from app.graph import build_graph
from app.logging_config import configure_logging

configure_logging()
log = structlog.get_logger()

class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1)  # LegalTrack session id, used as the thread id
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    turn_count: int


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = AsyncConnectionPool(
        conninfo=settings.database_url,
        max_size=10,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=False,
    )
    await pool.open()
    checkpointer = AsyncPostgresSaver(pool)
    await checkpointer.setup()  # creates checkpoint tables if missing
    app.state.pool = pool
    app.state.graph = build_graph(checkpointer)
    yield
    await pool.close()


app = FastAPI(title="legaltrack-agent", lifespan=lifespan)

@app.middleware("http")
async def request_logging(request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("request_failed", method=request.method, path=request.url.path)
        raise
    response.headers["x-request-id"] = request_id
    log.info(
        "request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=round((time.perf_counter() - start) * 1000),
    )
    return response

@app.get("/health")
async def health():
    try:
        async with app.state.pool.connection() as conn:
            await conn.execute("SELECT 1")
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    config = {
        "configurable": {"thread_id": req.session_id},
        "run_name": "legaltrack_chat",
        "metadata": {"session_id": req.session_id},
        "tags": ["legaltrack", "dummy-graph"],
    }
    start = time.perf_counter()
    out = await app.state.graph.ainvoke({"messages": [("user", req.message)]}, config)
    log.info(
        "chat_completed",
        session_id=req.session_id,
        turn_count=out["turn_count"],
        duration_ms=round((time.perf_counter() - start) * 1000),
    )
    return ChatResponse(
        session_id=req.session_id,
        reply=out["messages"][-1].content,
        turn_count=out["turn_count"],
    )