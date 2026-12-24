from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI

from auth import current_user
from db import get_pool, close_pool
from routers import actions, activity, cases, executions, session


@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_pool()
    yield
    await close_pool()


# There is no CORS setup on purpose: the dashboard reaches this API through its own address.
app = FastAPI(title="Collections Dashboard API", lifespan=lifespan)

app.include_router(session.router, prefix="/api")
# Everything about customers needs a signed-in person.
for router in (cases.router, activity.router, executions.router, actions.router):
    app.include_router(router, prefix="/api", dependencies=[Depends(current_user)])


@app.get("/api/health")
async def health():
    return {"status": "ok"}
