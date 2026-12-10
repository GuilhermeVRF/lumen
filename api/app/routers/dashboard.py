from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.deps import CurrentUser, DbSession
from app.schemas.dashboard import Dashboard
from app.services.dashboard import build_dashboard
from app.services.periods import parse_month

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=Dashboard)
def get_dashboard(
    user: CurrentUser,
    session: DbSession,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
) -> Dashboard:
    """Overview of one month (``YYYY-MM``); defaults to the current month."""
    today = date.today()
    try:
        month_start = parse_month(month) if month else today.replace(day=1)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Mês inválido.") from error
    return build_dashboard(session, user.id, month_start, today)
