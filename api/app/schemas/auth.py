from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

# Login only looks the address up, so it is normalized rather than RFC-validated:
# strict validation would lock out accounts on special-use domains such as ".test".
LoginEmail = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=320),
]


class LoginRequest(BaseModel):
    """Credentials sent by the login form."""

    email: LoginEmail
    password: str
    remember: bool = False


class UserOut(BaseModel):
    """Public view of the logged-in user."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
