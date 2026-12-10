import pytest
from sqlalchemy.orm import Session

from app.models import User
from app.security import verify_password
from app.services.users import UserAlreadyExistsError, create_user
from tests.conftest import TEST_PASSWORD


def test_should_normalize_email_and_hash_password(session: Session) -> None:
    user = create_user(session, email="  Gui@Example.COM ", name=" Gui ", password=TEST_PASSWORD)

    assert user.email == "gui@example.com"
    assert user.name == "Gui"
    assert user.password_hash != TEST_PASSWORD
    assert verify_password(TEST_PASSWORD, user.password_hash)


def test_should_refuse_short_password(session: Session) -> None:
    with pytest.raises(ValueError, match="at least"):
        create_user(session, email="a@example.com", name="A", password="short")


def test_should_refuse_duplicate_email(session: Session, user: User) -> None:
    with pytest.raises(UserAlreadyExistsError):
        create_user(session, email=user.email.upper(), name="Dup", password=TEST_PASSWORD)
