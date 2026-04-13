from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from src.api.routes import router as api_router


def create_app() -> FastAPI:
    app = FastAPI(title="Faculty Exam Checker", version="0.1.0")

    # Register API routes
    app.include_router(api_router)

    # Serve static frontend files
    static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/")
    async def serve_frontend():
        index = static_dir / "index.html"
        return FileResponse(str(index))

    return app


app = create_app()
