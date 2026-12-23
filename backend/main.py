from contextlib import asynccontextmanager
from fastapi import FastAPI

from db import get_pool, close_pool
from routers import actions, activity, cases, executions


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    yield
    await close_pool()


# There is no CORS setup on purpose: the dashboard reaches this API through its own address.
app = FastAPI(title="Collections Dashboard API", lifespan=lifespan)

app.include_router(cases.router, prefix="/api")
app.include_router(activity.router, prefix="/api")
app.include_router(executions.router, prefix="/api")
app.include_router(actions.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok"}
