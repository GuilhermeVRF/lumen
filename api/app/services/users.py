from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, CategoryKind, User
from app.security import hash_password

# Names and colours approved in the phase 0 prototype; the web app mirrors them in
# web/src/lib/categories.ts.
DEFAULT_CATEGORIES: tuple[tuple[str, str, CategoryKind], ...] = (
    ("Moradia", "#2563EB", CategoryKind.EXPENSE),
    ("Alimentação", "#EA580C", CategoryKind.EXPENSE),
    ("Transporte", "#0D9488", CategoryKind.EXPENSE),
    ("Assinaturas", "#7C3AED", CategoryKind.EXPENSE),
    ("Saúde", "#DB2777", CategoryKind.EXPENSE),
    ("Contas da casa", "#CA8A04", CategoryKind.EXPENSE),
    ("Lazer", "#0EA5E9", CategoryKind.EXPENSE),
    ("Educação", "#65A30D", CategoryKind.EXPENSE),
    ("Outros", "#64748B", CategoryKind.EXPENSE),
    ("Receitas", "#15803D", CategoryKind.INCOME),
    ("Transferência", "#64748B", CategoryKind.TRANSFER),
)

MIN_PASSWORD_LENGTH = 10


class UserAlreadyExistsError(Exception):
    """Raised when creating a user whose e-mail is already registered."""


def create_user(session: Session, *, email: str, name: str, password: str) -> User:
    """Create a user with the default categories and commit.

    Raises:
        UserAlreadyExistsError: If the e-mail is already taken.
        ValueError: If the password is shorter than ``MIN_PASSWORD_LENGTH``.
    """
    normalized_email = email.strip().lower()
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"password must have at least {MIN_PASSWORD_LENGTH} characters")
    if session.scalar(select(User.id).where(User.email == normalized_email)) is not None:
        raise UserAlreadyExistsError(normalized_email)

    user = User(email=normalized_email, name=name.strip(), password_hash=hash_password(password))
    session.add(user)
    session.flush()
    _seed_default_categories(session, user.id)
    session.commit()
    return user


def _seed_default_categories(session: Session, user_id: int) -> None:
    session.add_all(
        Category(user_id=user_id, name=name, color=color, kind=kind)
        for name, color, kind in DEFAULT_CATEGORIES
    )
