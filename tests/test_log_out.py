from app.auth_service import log_out , create_refresh_token , create_access_token , create_session , hash_refresh_token
from sqlmodel import select
from app.database.models import RefreshToken
import pytest

def test_log_out_sucess(test_user , session):
    user_session = create_session(test_user.user_id , session)
    refresh_token = create_refresh_token(user_session.session_id , session)

    token_data = {
        "sub" : str(test_user.user_id),
        "sid" : str(user_session.session_id)
    }

    access_token = create_access_token(token_data)

    token_record = session.exec(
        select(RefreshToken).where(
        RefreshToken.session_id == user_session.session_id
        )
    ).first()

    log_out(access_token , session)

    session.refresh(user_session)
    session.refresh(token_record)

    assert user_session.is_revoked is True
    assert token_record.is_revoked is True    

def test_logout_rejects_invalid_access_token(session):
    access_token = "Invalid_token"

    with pytest.raises(ValueError , match = "Invalid acess token payload"):
        log_out(access_token, session)    


def test_reject_logout_malformed_payload(test_user, session):
    token_data = {
        "sub": str(test_user.user_id)
    }

    access_token = create_access_token(token_data)

    with pytest.raises(ValueError, match="Invalid acess token payload"):
        log_out(access_token, session)


def test_log_out_revoke_all_refresh_token(test_user , session):
    user_session = create_session(test_user.user_id , session)
    refresh_token_1 = create_refresh_token(user_session.session_id , session)
    refresh_token_2 = create_refresh_token(user_session.session_id , session)

    hash_rt1 = hash_refresh_token(refresh_token_1)
    hash_rt2 = hash_refresh_token(refresh_token_2)

    token_data = {
        "sub" : str(test_user.user_id),
        "sid" : str(user_session.session_id)
    }

    access_token = create_access_token(token_data)

    token_record_1 = session.exec(
        select(RefreshToken).where(
        RefreshToken.token_hash == hash_rt1
        )
    ).first()

    token_record_2 = session.exec(
        select(RefreshToken).where(
        RefreshToken.token_hash == hash_rt2
        )
    ).first()


    log_out(access_token , session)

    session.refresh(user_session)
    session.refresh(token_record_1)
    session.refresh(token_record_2)

    assert token_record_1.is_revoked is True
    assert token_record_2.is_revoked is True

    
def test_logout_does_not_affect_other_sessions(test_user , session):
    user_session_1 = create_session(test_user.user_id , session)

    user_session_2 = create_session(test_user.user_id , session)

    refresh_token_1 = create_refresh_token(user_session_1.session_id , session)
    refresh_token_2 = create_refresh_token(user_session_2.session_id , session)

    hash_rt1 = hash_refresh_token(refresh_token_1)
    hash_rt2 = hash_refresh_token(refresh_token_2)

    token_data_1 = {
        "sub" : str(test_user.user_id),
        "sid" : str(user_session_1.session_id)
    }

    access_token = create_access_token(token_data_1)

    token_record_1 = session.exec(
        select(RefreshToken).where(
        RefreshToken.token_hash == hash_rt1
        )
    ).first()

    token_record_2 = session.exec(
        select(RefreshToken).where(
        RefreshToken.token_hash == hash_rt2
        )
    ).first()


    log_out(access_token , session)

    session.refresh(user_session_1)
    session.refresh(user_session_2)
    session.refresh(token_record_1)
    session.refresh(token_record_2)

    assert token_record_1.is_revoked is True
    assert token_record_2.is_revoked is False