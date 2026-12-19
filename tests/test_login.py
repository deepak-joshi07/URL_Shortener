
import pytest
from sqlmodel import select

from app import auth_service as auth
from app.database.models import User, UserSession, RefreshToken
from app.security import hash_password


TEST_PASSWORD = "TestPassword123!"


def test_login_success(session):
    user = User(
        user_id=auth.id_generator.generate_id(),
        username="loginuser",
        email="login@example.com",
        hashed_password=hash_password(TEST_PASSWORD),
    )

    session.add(user)
    session.flush()

    result = auth.login_user(
        identifier="loginuser",
        password=TEST_PASSWORD,
        session=session,
    )

    assert result["access_token"]
    assert result["refresh_token"]
    assert result["token_type"] == "bearer"

    user_session = session.exec(
        select(UserSession).where(
            UserSession.user_id == user.user_id
        )
    ).first()

    assert user_session is not None

    payload = auth.decode_access_token(result["access_token"])

    assert payload["sub"] == str(user.user_id)
    assert payload["sid"] == str(user_session.session_id)

    token_record = session.exec(
        select(RefreshToken).where(
            RefreshToken.session_id == user_session.session_id
        )
    ).first()

    assert token_record is not None
    assert token_record.token_hash == auth.hash_refresh_token(
        result["refresh_token"]
    )


def test_login_with_email(session):
    user = User(
        user_id=auth.id_generator.generate_id(),
        username="emailuser",
        email="emailuser@example.com",
        hashed_password=hash_password(TEST_PASSWORD),
    )

    session.add(user)
    session.flush()

    result = auth.login_user(
        identifier="emailuser@example.com",
        password=TEST_PASSWORD,
        session=session,
    )

    assert result["access_token"]
    assert result["refresh_token"]


def test_login_wrong_password(session):
    user = User(
        user_id=auth.id_generator.generate_id(),
        username="wrongpassworduser",
        email="wrongpassword@example.com",
        hashed_password=hash_password(TEST_PASSWORD),
    )

    session.add(user)
    session.flush()

    with pytest.raises(ValueError, match="Invalid credentials"):
        auth.login_user(
            identifier=user.username,
            password="WrongPassword123!",
            session=session,
        )


def test_login_unknown_user(session):
    with pytest.raises(ValueError, match="Invalid credentials"):
        auth.login_user(
            identifier="unknownuser",
            password=TEST_PASSWORD,
            session=session,
        )
