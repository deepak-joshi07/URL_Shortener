
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app import auth_service as auth
from app.database.models import (
    User,
    UserSession,
    RefreshToken,
    EmailVerification,
)
from app.exception.auth_exception import (
    RegistrationChallengeNotFoundError,
    RegistrationChallengeAlreadyUsedError,
    RegistrationChallengeInvalidatedError,
    RegistrationChallengeNotVerifiedError,
    RegistrationChallengeExpiredError,
    InvalidRegistrationTokenError,
    RegistrationChallengeAlreadyVerifiedError,
)


TEST_OTP = "123456"
TEST_PASSWORD = "TestPassword123!"
TEST_REGISTRATION_TOKEN = "test-registration-token"


def create_challenge(
    session,
    email="newuser@example.com",
    otp=TEST_OTP,
    verified=False,
    consumed=False,
    invalidated=False,
    registration_token=TEST_REGISTRATION_TOKEN,
    otp_expiry=None,
    registration_expiry=None,
):
    now = datetime.now(timezone.utc)
    challenge_id = auth.id_generator.generate_id()

    challenge = EmailVerification(
        id=challenge_id,
        email=email,
        otp_hash=auth.hash_otp(otp, str(challenge_id)),
        created_at=now,
        expires_at=otp_expiry or now + timedelta(minutes=10),
        verified_at=now if verified else None,
        consumed_at=now if consumed else None,
        invalidated_at=now if invalidated else None,
        registration_token_hash=(
            auth.hash_registration_token(registration_token)
            if verified and registration_token
            else None
        ),
        registration_token_expires_at=(
            registration_expiry
            or (now + timedelta(minutes=20) if verified else None)
        ),
    )

    session.add(challenge)
    session.flush()

    return challenge


# --------------------------------------------------
# EMAIL VERIFICATION REQUEST
# --------------------------------------------------

@pytest.mark.asyncio
async def test_request_email_verification(session, monkeypatch):
    mock_send = AsyncMock()

    monkeypatch.setattr(
        auth,
        "send_verification_email",
        mock_send,
    )

    challenge_id = await auth.request_email_verification(
        " NewUser@Example.com ",
        session,
    )

    challenge = session.get(EmailVerification, challenge_id)

    assert challenge is not None
    assert challenge.email == "newuser@example.com"

    mock_send.assert_awaited_once()

    recipient, otp = mock_send.await_args.args

    assert recipient == "newuser@example.com"
    assert auth.hash_otp(otp, str(challenge_id)) == challenge.otp_hash


def test_request_verification_for_existing_email(session, test_user):
    with pytest.raises(ValueError, match="Email already in use"):
        import asyncio
        asyncio.run(
            auth.request_email_verification(test_user.email, session)
        )


# --------------------------------------------------
# OTP VERIFICATION
# --------------------------------------------------

def test_verify_correct_otp(session):
    challenge = create_challenge(session)

    result = auth.verify_registration_otp(
        challenge.id,
        TEST_OTP,
        session,
    )

    assert result["verified"] is True
    assert result["registration_token"]

    updated_challenge = session.get(
        EmailVerification,
        challenge.id,
    )

    assert updated_challenge.verified_at is not None
    assert updated_challenge.registration_token_hash == (
        auth.hash_registration_token(result["registration_token"])
    )
    assert updated_challenge.registration_token_expires_at is not None


def test_verify_incorrect_otp(session):
    challenge = create_challenge(session)

    result = auth.verify_registration_otp(
        challenge.id,
        "999999",
        session,
    )

    assert result is False


def test_verify_expired_otp(session):
    challenge = create_challenge(
        session,
        otp_expiry=datetime.now(timezone.utc) - timedelta(minutes=1),
    )

    with pytest.raises(HTTPException):
        auth.verify_registration_otp(
            challenge.id,
            TEST_OTP,
            session,
        )


def test_verify_already_verified_challenge(session):
    challenge = create_challenge(
        session,
        verified=True,
    )

    with pytest.raises(RegistrationChallengeAlreadyVerifiedError):
        auth.verify_registration_otp(
            challenge.id,
            TEST_OTP,
            session,
        )


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

def test_successful_registration(session):
    challenge = create_challenge(
        session,
        verified=True,
    )

    result = auth.register_user(
        challenge_id=challenge.id,
        username="newuser",
        registration_token=TEST_REGISTRATION_TOKEN,
        password=TEST_PASSWORD,
        session=session,
    )

    assert result["user"].username == "newuser"
    assert result["user"].email == "newuser@example.com"
    assert result["access_token"]
    assert result["refresh_token"]
    assert result["token_type"] == "bearer"

    # User was persisted.
    user = session.exec(
        select(User).where(User.email == "newuser@example.com")
    ).first()

    assert user is not None

    # Session was persisted.
    user_session = session.exec(
        select(UserSession).where(
            UserSession.user_id == user.user_id
        )
    ).first()

    assert user_session is not None
    assert not user_session.is_revoked

    # Refresh token was stored as a hash.
    token_record = session.exec(
        select(RefreshToken).where(
            RefreshToken.session_id == user_session.session_id
        )
    ).first()

    assert token_record is not None
    assert token_record.token_hash == auth.hash_refresh_token(
        result["refresh_token"]
    )
    assert token_record.token_hash != result["refresh_token"]

    # Access token contains the correct user and session IDs.
    payload = auth.decode_access_token(result["access_token"])

    assert payload["sub"] == str(user.user_id)
    assert payload["sid"] == str(user_session.session_id)

    # Challenge cannot be reused.
    updated_challenge = session.get(EmailVerification, challenge.id)

    assert updated_challenge.consumed_at is not None


def test_registration_challenge_not_found(session):
    with pytest.raises(RegistrationChallengeNotFoundError):
        auth.register_user(
            challenge_id=999999999,
            username="newuser",
            registration_token=TEST_REGISTRATION_TOKEN,
            password=TEST_PASSWORD,
            session=session,
        )


def test_registration_challenge_already_consumed(session):
    challenge = create_challenge(
        session,
        verified=True,
        consumed=True,
    )

    with pytest.raises(RegistrationChallengeAlreadyUsedError):
        auth.register_user(
            challenge.id,
            "newuser",
            TEST_REGISTRATION_TOKEN,
            TEST_PASSWORD,
            session,
        )


def test_registration_challenge_invalidated(session):
    challenge = create_challenge(
        session,
        invalidated=True,
    )

    with pytest.raises(RegistrationChallengeInvalidatedError):
        auth.register_user(
            challenge.id,
            "newuser",
            TEST_REGISTRATION_TOKEN,
            TEST_PASSWORD,
            session,
        )


def test_registration_challenge_not_verified(session):
    challenge = create_challenge(session)

    with pytest.raises(RegistrationChallengeNotVerifiedError):
        auth.register_user(
            challenge.id,
            "newuser",
            TEST_REGISTRATION_TOKEN,
            TEST_PASSWORD,
            session,
        )


def test_registration_token_invalid(session):
    challenge = create_challenge(
        session,
        verified=True,
    )

    with pytest.raises(InvalidRegistrationTokenError):
        auth.register_user(
            challenge.id,
            "newuser",
            "wrong-registration-token",
            TEST_PASSWORD,
            session,
        )


def test_registration_token_expired(session):
    challenge = create_challenge(
        session,
        verified=True,
        registration_expiry=(
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ),
    )

    with pytest.raises(RegistrationChallengeExpiredError):
        auth.register_user(
            challenge.id,
            "newuser",
            TEST_REGISTRATION_TOKEN,
            TEST_PASSWORD,
            session,
        )


def test_duplicate_email(session, test_user):
    challenge = create_challenge(
        session,
        email=test_user.email,
        verified=True,
    )

    with pytest.raises(ValueError, match="Email already in use"):
        auth.register_user(
            challenge.id,
            "anotheruser",
            TEST_REGISTRATION_TOKEN,
            TEST_PASSWORD,
            session,
        )


def test_duplicate_username(session, test_user):
    challenge = create_challenge(
        session,
        email="different@example.com",
        verified=True,
    )

    with pytest.raises(ValueError, match="Username not available"):
        auth.register_user(
            challenge.id,
            test_user.username,
            TEST_REGISTRATION_TOKEN,
            TEST_PASSWORD,
            session,
        )
