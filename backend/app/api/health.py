from fastapi import APIRouter, Request, Response, status

from app.db.session import SCHEMA_REVISION, database_is_ready, schema_is_ready
from app.release import VERSION

router = APIRouter(tags=["Health"])


@router.get("/health")
def health(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}


@router.get("/ready", responses={503: {"description": "Database unavailable"}})
def ready(request: Request, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    if database_is_ready(request.app.state.settings):
        schema = schema_is_ready(request.app.state.settings)
        model = request.app.state.model
        model_ready = model is not None or not request.app.state.settings.require_model
        if not schema or not model_ready:
            response.status_code = 503
        return {
            "status": "ready" if schema and model_ready else "not_ready",
            "release": VERSION,
            "database": "ok",
            "schema": SCHEMA_REVISION if schema else "incompatible",
            "model": model.version
            if model
            else "unavailable"
            if not model_ready
            else "not_configured",
        }

    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "not_ready", "database": "unavailable"}
