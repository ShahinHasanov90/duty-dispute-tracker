from __future__ import annotations

from fastapi import FastAPI

from .api import router as disputes_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="duty-dispute-tracker",
        version="0.1.0",
        description=(
            "Case-management service for importers disputing an "
            "import duty assessment."
        ),
    )
    app.include_router(disputes_router)

    @app.get("/health", tags=["system"])
    def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
