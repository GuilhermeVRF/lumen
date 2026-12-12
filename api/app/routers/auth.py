from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.models import User
from app.schemas.auth import LoginRequest, PasswordChange, ProfileUpdate, UserOut
from app.security import create_session_token, hash_password, verify_password
from app.services.login_throttle import login_throttle
from app.services.users import MIN_PASSWORD_LENGTH

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Verifying against a throwaway hash when the e-mail is unknown keeps the response
# time the same as a wrong password, so timing doesn't reveal which e-mails exist.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


@router.post("/login", response_model=UserOut)
def login(payload: LoginRequest, session: DbSession, response: Response) -> User:
    """Check credentials and set the session cookie."""
    email = payload.email
    if login_throttle.is_blocked(email):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas tentativas. Tente de novo em alguns minutos.",
        )

    user = session.scalar(select(User).where(User.email == email))
    password_ok = verify_password(payload.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not password_ok:
        login_throttle.record_failure(email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")

    login_throttle.reset(email)
    _set_session_cookie(response, user.id, remember=payload.remember)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    """Clear the session cookie."""
    settings = get_settings()
    response.delete_cookie(
        settings.session_cookie_name,
        path="/api",
        secure=settings.is_production,
        httponly=True,
        samesite="strict",
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    """Return the logged-in user."""
    return user


@router.patch("/me", response_model=UserOut)
def update_profile(payload: ProfileUpdate, user: CurrentUser, session: DbSession) -> User:
    """Change the user's display name."""
    user.name = payload.name
    session.commit()
    return user


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordChange, user: CurrentUser, session: DbSession) -> None:
    """Change the password after re-checking the current one (throttled like the login)."""
    if login_throttle.is_blocked(user.email):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas tentativas. Tente de novo em alguns minutos.",
        )
    if not verify_password(payload.current_password, user.password_hash):
        login_throttle.record_failure(user.email)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta.")
    if len(payload.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"A nova senha precisa ter pelo menos {MIN_PASSWORD_LENGTH} caracteres.",
        )
    user.password_hash = hash_password(payload.new_password)
    session.commit()


def _set_session_cookie(response: Response, user_id: int, *, remember: bool) -> None:
    settings = get_settings()
    lifetime = (
        timedelta(days=settings.remembered_session_days)
        if remember
        else timedelta(hours=settings.session_hours)
    )
    response.set_cookie(
        settings.session_cookie_name,
        create_session_token(user_id, lifetime),
        max_age=int(lifetime.total_seconds()) if remember else None,
        path="/api",
        secure=settings.is_production,
        httponly=True,
        samesite="strict",
    )
