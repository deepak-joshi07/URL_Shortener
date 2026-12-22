import jwt
import secrets
import hashlib 
import hmac
import logging
from sqlmodel import select , Session , update
from jwt.exceptions import InvalidTokenError
from fastapi.security import OAuth2PasswordBearer
from fastapi import Depends , HTTPException , Request , status
from typing import Optional
from datetime import datetime, timedelta, timezone

from app.database.models import User , RefreshToken , UserSession , EmailVerification
from app.id_generation.snowflake import id_generator
from app.security import hash_password , verify_password
from app.database.db import get_session
from app.core.config import get_settings
from app.email.email_service import send_verification_email
from app.exception.auth_exception import (
    RegistrationChallengeAlreadyUsedError,
    RegistrationChallengeExpiredError,
    RegistrationChallengeInvalidatedError,
    RegistrationChallengeNotFoundError,
    RegistrationChallengeNotVerifiedError,
    InvalidRegistrationTokenError,
    RegistrationChallengeAlreadyVerifiedError
)


logger = logging.getLogger(__name__)

def check_existing_username(username ,session)->str:
    existing_user = session.exec(
        select(User).where(
            User.username == username
        ).with_for_update()
    ).first()

    if existing_user:
        raise ValueError("Username not available")

    return username

def check_existing_email(email , session)->str:
    email = normalize_email(email)
    existing_email = session.exec(
        select(User).where(
            User.email == email
        ).with_for_update()
    ).first()

    if existing_email:
        raise ValueError("Email already in use")


    return email 


def create_user(username : str , email : str, password, session):
    email = check_existing_email(email , session)
    username = check_existing_username(username,session)


    user_id = id_generator.generate_id()

    hashed_password = hash_password(password)

    user = User(
        user_id=user_id,
        username=username,
        email=email,
        hashed_password=hashed_password
    )
    session.add(user)
    session.flush()

    return user


settings = get_settings()

ALGORITHM = settings.jwt_algorithm
ACCESS_TOKEN_EXPIRE_DELTA = settings.access_token_expire_minutes
REFRESH_TOKEN_EXPIRE_DELTA = settings.refresh_token_expire_days 
SECRET_KEY = settings.jwt_secret_key


def create_token(data:dict , expire_delta : timedelta , token_type:str):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expire_delta
    now = datetime.now(timezone.utc)
    to_encode.update({
        'iat' : now,
        'exp':expire,
        'type': token_type,
        'jti': secrets.token_urlsafe(32)
        })

    encode_jwt = jwt.encode(to_encode ,SECRET_KEY , algorithm= ALGORITHM)

    return encode_jwt


def create_access_token(data:dict):
    return create_token(
        data, 
        timedelta(minutes = ACCESS_TOKEN_EXPIRE_DELTA),
        "access"
    )

def generate_refresh_token()->tuple[str, str]:
    token =  secrets.token_urlsafe(32)
    hash = hash_refresh_token(token)
    return token , hash

def create_refresh_token(session_id:int , session: Session):
    now = datetime.now(timezone.utc)
    raw_token , token_hash = generate_refresh_token()
    refresh_token = RefreshToken(
        session_id=session_id,
        refresh_token_id= id_generator.generate_id(),
        token_hash= token_hash,
        expires_at= now + timedelta(days = REFRESH_TOKEN_EXPIRE_DELTA)
    )

    session.add(refresh_token)
    session.flush()

    return raw_token


def generate_registration_token() -> str:
    return secrets.token_urlsafe(32)

def hash_registration_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def generate_otp()->str:
    return f"{secrets.randbelow(10**6):06d}"

OTP_SECRET_KEY = settings.otp_secret_key.encode("utf-8")

def hash_otp(otp:str ,challenge_id:str)->str:
    message = f"{challenge_id}:{otp}".encode("utf-8")
    return hmac.new(OTP_SECRET_KEY ,message , hashlib.sha256 ).hexdigest()

    
def normalize_email(email: str) -> str:
    return email.strip().lower()

def normalize_username(username:str)->str:
    return username.strip().lower()

def otp_validation_check(challenge_id:int , session):
    emailverification_detail = session.exec(
        select(EmailVerification).where(
            EmailVerification.id == challenge_id
        ).with_for_update()
    ).first()

    if emailverification_detail is None:
        raise ValueError("Verification challenge not found")

    expiration_time = emailverification_detail.expires_at

    now = datetime.now(timezone.utc)

    if now >= expiration_time:
        raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Verification challenge has expired."
    )

    consumed_at = emailverification_detail.consumed_at

    if consumed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail = "Verification challenge has already been used"
        )

    invalidated_at = emailverification_detail.invalidated_at

    if invalidated_at is not None:
        raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Verification challenge is no longer valid."
    )

    return emailverification_detail


def invalidate_previous_challenges(email:str , session):

    now = datetime.now(timezone.utc)

    previous_challenges = session.exec(
        select(EmailVerification).where(
            EmailVerification.email == email,
            EmailVerification.consumed_at.is_(None),
            EmailVerification.invalidated_at.is_(None),
            EmailVerification.expires_at > now
        )
    ).all()

    for challenge in previous_challenges:
        challenge.invalidated_at = now

def generate_new_challenge(email:str , otp:str , session):
    email = normalize_email(email)
    now = datetime.now(timezone.utc)
    challenge_id = id_generator.generate_id()
    otp_hash = hash_otp(otp , str(challenge_id))

    invalidate_previous_challenges(email , session)

    new_challenge = EmailVerification(
        id = challenge_id,
        email= email,
        created_at=now,
        otp_hash= otp_hash,
        expires_at= now + timedelta(minutes = 10)
    )

    session.add(new_challenge)
    session.flush()

    return challenge_id

async def request_email_verification(email:str , session):
    email = check_existing_email(email , session )
    otp = generate_otp()

    try:
        challange_id = generate_new_challenge(email , otp , session)
        session.commit()
    except Exception:
        session.rollback()
        raise

    await send_verification_email(email , otp)


    return challange_id

def verify_registration_otp(challenge_id: int,provided_otp: str,session):
    try:
        now = datetime.now(timezone.utc)
        challenge = otp_validation_check(challenge_id, session)
        expected_hash = hash_otp(provided_otp ,str(challenge_id))
        
        
        is_valid = hmac.compare_digest(expected_hash , challenge.otp_hash)

        if not is_valid:
            session.rollback()
            return False

        if challenge.verified_at is not None:
            raise RegistrationChallengeAlreadyVerifiedError(
                "Email has already been verified."
            )

        challenge.verified_at = datetime.now(timezone.utc)


        registration_token = generate_registration_token()
        challenge.registration_token_hash = hash_registration_token(registration_token)

        challenge.registration_token_expires_at = (now + timedelta(minutes=20))

        session.commit()

        return {
        "verified": True,
        "registration_token": registration_token,
        }
    except Exception:
        session.rollback()
        raise


def register_user(challenge_id:int  ,username:str  ,registration_token:str, password , session):
    try:
        challenge = session.exec(
            select(EmailVerification).where(
               EmailVerification.id == challenge_id
            ).with_for_update()
        ).first()

        now = datetime.now(timezone.utc)
        username = normalize_username(username)

        if challenge is None:
            raise RegistrationChallengeNotFoundError(
                "Registration challenge not found."
            )
 
        email = normalize_email(challenge.email)

        if challenge.consumed_at is not None:
            raise RegistrationChallengeAlreadyUsedError(
                "Registration challenge has already been used."
            )

        if challenge.invalidated_at is not None:
            raise RegistrationChallengeInvalidatedError(
                "Registration challenge is no longer valid."
            )

        if challenge.verified_at is None:
            raise RegistrationChallengeNotVerifiedError(
                "Email verification is required before completing registration."
            )

        if (challenge.registration_token_hash is None 
            or challenge.registration_token_expires_at is None):
                raise InvalidRegistrationTokenError("Invalid registration token.")

        if challenge.registration_token_expires_at <= now:
                raise RegistrationChallengeExpiredError(
                    "Registration token has expired."
                )
        provided_hash = hash_registration_token(registration_token)

        if not hmac.compare_digest(
            provided_hash,
            challenge.registration_token_hash or ""):
            raise InvalidRegistrationTokenError("Invalid registration token.")
        user = create_user(username , email , password , session)

        user_id = user.user_id
        user_session = create_session(user_id , session)
        session_id = user_session.session_id
        refresh_token = create_refresh_token(session_id,session)
        token_data = {
            "sub": str(user.user_id),
            "sid": str(user_session.session_id)
        }

        access_token = create_access_token(token_data)
        

        challenge.consumed_at = now

        session.commit()
        return {
            "user": user,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
        }
    except Exception:
        session.rollback()
        raise


def authenticate_user(identifier , password , session): 
        user = session.exec(
        select(User).where(
            (User.username == identifier) | (User.email == identifier)
        )
    ).first()

        if not user: 
            return False

        if not verify_password(password, user.hashed_password):
            return False


        return user

def create_session(user_id: int , session : Session):
    now = datetime.now(timezone.utc)
    user_session = UserSession(
        session_id= id_generator.generate_id(),
        user_id= user_id,
        created_at= now,
        expires_at= now + timedelta(days = 90),
        last_activity_at= now
    )

    session.add(user_session)
    session.flush()

    return user_session

def is_session_expired(user_session: UserSession) -> bool:

    now = datetime.now(timezone.utc)

    absolute_expired = now >= user_session.expires_at

    inactivity_expired = (
        now >= user_session.last_activity_at + timedelta(days=30)
    )

    return absolute_expired or inactivity_expired

def update_last_activity(user_session: UserSession,session: Session) -> bool:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=6)
    statement = (
        update(UserSession)
        .where(
            UserSession.session_id == user_session.session_id,
            UserSession.last_activity_at <= cutoff
        )
        .values(last_activity_at=now)
    )

    result = session.exec(statement)

    return result.rowcount > 0

def login_user(identifier : str , password , session):
    try:
        user = authenticate_user(identifier , password , session)

        if not user:
            raise ValueError("Invalid credentials")

        user_id = user.user_id

        session_detail = create_session(user_id , session)

        session_id = session_detail.session_id



        token_data = {
                "sub": str(user.user_id),
                "sid": str(session_id)
            }
        

        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(session_id , session)

        session.commit()

        return {
            "access_token" : access_token,
            "refresh_token" : refresh_token,
            "token_type" : "bearer"
        }
    except Exception:
        session.rollback()
        raise

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl= "/login"
)

def decode_access_token(token : str): 
    try: 
        payload = jwt.decode(
            token,
            SECRET_KEY , 
            algorithms= [ALGORITHM]
        )

        if payload.get("type") != "access":
            return None

        return payload
    except InvalidTokenError:
        return None


def get_current_user(token: str = Depends(oauth2_scheme),session: Session = Depends(get_session)):
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    user_id = payload.get("sub")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token payload"
        )

    try:
        user_id = int(user_id)
    except (TypeError , ValueError):
        raise HTTPException(
            status_code= 401 , 
            detail= 'Invalid token payload'
        )

    user = session.exec(
        select(User)
        .where(User.user_id == user_id)
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


def get_optional_current_user(
    request: Request,
    session: Session = Depends(get_session)
) -> Optional[User]:
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        return None 
    
    token = auth_header.split(" ")[1]
    
    try:
        payload = decode_access_token(token)  

        if payload is None:
            return None
        
        user_id = payload.get("sub")
        if not user_id:
            return None
        user = session.get(User, int(user_id))
        return user
    except Exception:
        return None  

def hash_refresh_token(refresh_token: str) -> str:
    return hashlib.sha256(
        refresh_token.encode("utf-8")
    ).hexdigest()

def refresh_access_token(refresh_token:str , session:Session):
    try:
        token_hash = hash_refresh_token(refresh_token)
        now = datetime.now(timezone.utc)

        token_record = session.exec(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash
            ).with_for_update()
        ).first()       

        if token_record is None:
            raise ValueError("Invalid or expired refresh token")


        if token_record.is_revoked:
            raise ValueError("Refresh token already revoked")

        if token_record.consumed_at is not None:
            raise ValueError("Refresh token already consumed")

        if token_record.expires_at <=now:
            raise ValueError("Refresh token already expired")

        user_session = session.get(UserSession , token_record.session_id)

        if user_session is None:
            raise ValueError("User Session doesn't exist")

        if user_session.is_revoked:
            raise ValueError("Session doesn't exist")
        if is_session_expired(user_session):
            raise ValueError("Session already expires")

        user_id = user_session.user_id

        if user_id is None:
            raise ValueError("invalid refresh token payload")

        try:
            user_id = int(user_id)
        except (TypeError , ValueError):
            raise ValueError("Invalid refresh token payload")

        user = session.exec(
            select(User).where(User.user_id == user_id)
        ).first()

        if user is None: 
            raise ValueError("User not found")

        token_data = {
                "sub": str(user.user_id),
                "sid": str(user_session.session_id)
            }

        new_access_token = create_access_token(token_data)
        new_refresh_token = create_refresh_token(user_session.session_id , session)
        token_record.rotated_at = now
        token_record.consumed_at = now
        session.commit()

        return {
            "access_token" : new_access_token,
            "refresh_token" : new_refresh_token,
            "token_type" : "bearer"
        }
    except Exception:
        session.rollback()
        raise

def log_out(access_token:str , session:Session):
    try:
        payload = decode_access_token(access_token)

        try:
            session_id = int(payload["sid"])
            user_id = int(payload["sub"])

        except (KeyError , TypeError , ValueError):
            raise ValueError("Invalid acess token payload")

        user_session = session.exec(
            select(UserSession).where(
                UserSession.session_id == session_id,
                UserSession.user_id == user_id
            ).with_for_update()
        ).first()


        if user_session is None:
            raise ValueError("Invalid session")


        user_session.is_revoked = True

        session.exec(
            update(RefreshToken)
            .where(RefreshToken.session_id == user_session.session_id)
            .values(is_revoked=True)
        )

        session.commit()
    except Exception:
        session.rollback()
        raise