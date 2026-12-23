from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import CategoryKind

CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class CategoryOut(BaseModel):
    """A category as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str
    kind: CategoryKind


class CategoryCreate(BaseModel):
    """Payload to create a category."""

    name: CategoryName
    color: HexColor
    kind: CategoryKind = CategoryKind.EXPENSE


class CategoryUpdate(BaseModel):
    """Partial update of a category; omitted fields stay unchanged."""

    name: CategoryName | None = None
    color: HexColor | None = None
    kind: CategoryKind | None = None
