from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import CurrentUser, DbSession
from app.models import Category
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate

router = APIRouter(prefix="/api/categories", tags=["categories"])

_DUPLICATE_NAME = "Já existe uma categoria com esse nome."


@router.get("", response_model=list[CategoryOut])
def list_categories(user: CurrentUser, session: DbSession) -> list[Category]:
    """List the user's categories alphabetically."""
    query = select(Category).where(Category.user_id == user.id).order_by(Category.name)
    return list(session.scalars(query))


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, user: CurrentUser, session: DbSession) -> Category:
    """Create a category."""
    category = Category(user_id=user.id, **payload.model_dump())
    session.add(category)
    _commit_or_conflict(session)
    return category


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Category:
    """Rename, recolour or change the kind of a category."""
    category = get_owned_category(session, user.id, category_id)
    for field, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(category, field, value)
    _commit_or_conflict(session)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, user: CurrentUser, session: DbSession) -> None:
    """Delete a category; its transactions become uncategorized."""
    session.delete(get_owned_category(session, user.id, category_id))
    session.commit()


def get_owned_category(session: DbSession, user_id: int, category_id: int) -> Category:
    """Load a category of ``user_id`` or answer 404 (also for other users' ids)."""
    category = session.scalar(
        select(Category).where(Category.id == category_id, Category.user_id == user_id)
    )
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada.")
    return category


def _commit_or_conflict(session: DbSession) -> None:
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, _DUPLICATE_NAME) from error
