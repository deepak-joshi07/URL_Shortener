from app.auth_service import hash_refresh_token , create_refresh_token , create_session , refresh_access_token
from app.database.models import RefreshToken
from sqlmodel import select
import pytest
from datetime import datetime , timezone
from unittest.mock import MagicMock , patch

def test_valid_refresh_token(test_user , session):
    user_session = create_session(test_user.user_id , session)
    

    refresh_token = create_refresh_token(user_session.session_id,session)
    refresh_token_hash = hash_refresh_token(refresh_token)
    session.flush()

    token_record = session.exec(
        select(RefreshToken).where(
        RefreshToken.token_hash == refresh_token_hash
        )
    ).first()
    assert token_record is not None
    assert refresh_token_hash == token_record.token_hash
    assert token_record.session_id == user_session.session_id

def test_reject_old_token(test_user , session):
    user_session = create_session(test_user.user_id , session)
    

    old_refresh_token = create_refresh_token(user_session.session_id,session)

    refresh_access_token(old_refresh_token, session)


    with pytest.raises(ValueError , match = "Refresh token already consumed"):
        refresh_access_token(old_refresh_token, session)


def test_reject_unknown_token(session):
    unknown_refresh_token = "random_unknown_token"

    with pytest.raises(ValueError , match = "Invalid or expired refresh token"):
        refresh_access_token(unknown_refresh_token, session)

def test_reject_expired_token(test_user , session):
    user_session = create_session(test_user.user_id , session)
    
    refresh_token = create_refresh_token(user_session.session_id,session)
    token_record = session.exec(
        select(RefreshToken).where(
        RefreshToken.session_id == user_session.session_id
        )
    ).first()

    token_record.expires_at = datetime.now(timezone.utc)

    with pytest.raises(ValueError , match = "Refresh token already expired"):
        refresh_access_token(refresh_token, session)

def test_reject_consumed_token(test_user , session):
    user_session = create_session(test_user.user_id , session)
    
    refresh_token = create_refresh_token(user_session.session_id,session)
    token_record = session.exec(
        select(RefreshToken).where(
        RefreshToken.session_id == user_session.session_id
        )
    ).first()

    token_record.consumed_at = datetime.now(timezone.utc)

    with pytest.raises(ValueError , match = "Refresh token already consumed"):
        refresh_access_token(refresh_token, session)


def test_reject_missing_session(test_user, session):

    user_session = create_session(test_user.user_id, session)

    refresh_token = create_refresh_token(
        user_session.session_id, session
    )

    session.flush()

    with patch.object(session, "get", return_value = None):
        with pytest.raises(ValueError, match="User Session doesn't exist"):
            refresh_access_token(refresh_token, session)

def test_reject_missing_user(test_user , session):

    user_session = create_session(test_user.user_id, session)

    refresh_token = create_refresh_token(
        user_session.session_id, session
    )

    session.flush()

    real_exec = session.exec

    def mock_exec(query):
        if query.column_descriptions[0]["entity"] is RefreshToken:
            return real_exec(query)

        mock_result = MagicMock()
        mock_result.first.return_value = None

        return mock_result

    with patch.object(session, "exec", side_effect=mock_exec):
        with pytest.raises(ValueError, match="User not found"):
            refresh_access_token(refresh_token, session)

def reject_expired_session(test_user,session):
    user_session = create_session(test_user.user_id , session)

    user_session.expires_at = datetime.now(timezone.utc)

    refresh_token = create_refresh_token(user_session.session_id , session)

    with pytest.raises(ValueError , match = "Session already expires"):
        refresh_access_token(refresh_token, session)
        
def reject_revoked_session(test_user,session):
    user_session = create_session(test_user.user_id , session)

    user_session.is_revoked = True

    refresh_token = create_refresh_token(user_session.session_id , session)

    with pytest.raises(ValueError , match = "Session doesn't exist"):
        refresh_access_token(refresh_token, session)