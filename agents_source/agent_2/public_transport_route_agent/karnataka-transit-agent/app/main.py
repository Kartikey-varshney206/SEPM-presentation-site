import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.config import settings
from app.api.routes import api_router
from app.api.sse import sse_router
from app.api.mcp import mcp_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    yield
    # Shutdown


app = FastAPI(
    title="Public Transport Route Optimization Agent API",
    description=(
        "Autonomous AI Public Transport Route Optimization Agent that audits bus & metro data, "
        "diagnoses crowding and transfer bottlenecks, protects accessibility and equity, "
        "and generates 7-section transport planner recommendations with strict HITL approval."
    ),
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for local development and integrations
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes & real-time SSE streaming
app.include_router(api_router)
app.include_router(sse_router, prefix="/api")
app.include_router(mcp_router)

# Static files & Dashboard
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/", include_in_schema=False)
    @app.get("/dashboard", include_in_schema=False)
    async def get_dashboard():
        index_file = os.path.join(static_dir, "index.html")
        return FileResponse(index_file)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
