from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import get_pool, close_pool
from routers import cases, metrics, activity, execution, executions_list, actions


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    yield
    await close_pool()


app = FastAPI(title="Collections Dashboard API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cases.router, prefix="/api")
app.include_router(metrics.router, prefix="/api")
app.include_router(activity.router, prefix="/api")
app.include_router(execution.router, prefix="/api")
app.include_router(executions_list.router, prefix="/api")
app.include_router(actions.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok"}
