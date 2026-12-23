from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models import User
from app.security import read_session_token

DbSession = Annotated[Session, Depends(get_session)]


def get_current_user(request: Request, session: DbSession) -> User:
    """Resolve the logged-in user from the session cookie or answer 401."""
    token = request.cookies.get(get_settings().session_cookie_name)
    user_id = read_session_token(token) if token else None
    user = session.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão expirada. Entre novamente.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
