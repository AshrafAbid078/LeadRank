from fastapi import APIRouter, Request, Response, status

from app.db.session import database_is_ready

router = APIRouter(tags=["Health"])


@router.get("/health")
def health(response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}


@router.get("/ready", responses={503: {"description": "Database unavailable"}})
def ready(request: Request, response: Response) -> dict[str, str]:
    response.headers["Cache-Control"] = "no-store"
    if database_is_ready(request.app.state.settings):
        return {"status": "ready", "database": "ok"}

    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "not_ready", "database": "unavailable"}
