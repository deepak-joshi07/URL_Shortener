from fastapi import HTTPException , Depends , APIRouter , Request
from fastapi.responses import RedirectResponse
from sqlmodel import Session 
from typing import Optional


from app.database.db import get_session
from app.service import (
    create_link ,
      get_link_by_short_code , 
      get_link_by_short_code_for_user,
      increment_click_count ,
        is_link_expired , 
        delete_link 
)

from app.schemas import (
    LinkCreate ,
    RegistrationEmail,
    RegistrationEmailResponse,
    VerifyRegistrationOTP,
    VerifyRegistrationResponse,
    CompleteRegistration,             
    LinkResponse , 
    UserLogin , 
    TokenResponse , 
    RefreshTokenRequest
)
from app.auth_service import (
    get_current_user , 
    get_optional_current_user , 
    refresh_access_token , 
    request_email_verification , 
    verify_registration_otp , 
    register_user,
    login_user
)
from app.database.models import User


api_router = APIRouter(prefix="/api")

@api_router.post("/links", response_model=LinkResponse)
def create_short_link(
    data: LinkCreate,
    request : Request,
    current_user: Optional[User] = Depends(get_optional_current_user),
    session: Session = Depends(get_session)
):
        created_link = create_link(
            url=data.original_url,
            user_id =current_user.user_id if current_user else None,
            session=session,
            custom_alias=data.custom_alias,
            expires_at= data.expires_at
        )

        base_url = str(request.base_url).rstrip("/")
        short_url = f"{base_url}/{created_link.short_code}"

        return LinkResponse(
            short_code=created_link.short_code,
            short_url=short_url,
            original_url=created_link.original_url,
            click_count=created_link.click_count,
            created_at=created_link.created_at,
            expires_at=created_link.expires_at
        )


@api_router.delete('/links/{short_code}')
def delete_link_by_shortcode(
        short_code : str,
        current_user: User = Depends(get_current_user),
        session : Session = Depends(get_session)
):
    link = get_link_by_short_code_for_user(
        short_code,
        current_user.user_id,
        session
    )

    if link is None: 
        raise HTTPException(
            status_code= 404, 
            detail="Short link not found"
        )
    
    delete_link(
        link ,  
        session = session
        )

    return {"message": "Short link deleted successfully"}

@api_router.post(
    "/registration/email",
    response_model=RegistrationEmailResponse
)
def registration_email(
    data: RegistrationEmail,
    session: Session = Depends(get_session)
):
    challenge_id = request_email_verification(
        data.email, session
    )

    return {"challenge_id": challenge_id}


@api_router.post(
    "/registration/verify-email",
    response_model=VerifyRegistrationResponse
)
def verify_email(
    data: VerifyRegistrationOTP,
    session: Session = Depends(get_session)
):
    response = verify_registration_otp(
        data.challenge_id,
        data.provided_otp,
        session
    )

    return response


@api_router.post("/registration/complete")
def complete_registration(
    data: CompleteRegistration,
    session: Session = Depends(get_session)
):
    register_user(
        data.challenge_id,
        data.username,
        data.registration_token,
        data.password,
        session
    )

    return {"message": "User successfully registered"}



@api_router.post("/login" , response_model=TokenResponse)
def login_existing_user(
    data : UserLogin,
    session: Session = Depends(get_session)
):
    try:
        token = login_user(
            data.identifier,
            data.password, 
            session
        )

        return TokenResponse(**token)
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    
@api_router.post("/refresh" , response_model= TokenResponse)
def refresh_token(
    data: RefreshTokenRequest , 
    session: Session = Depends(get_session)
):
    try:
        tokens = refresh_access_token(data.refresh_token , session)
        return TokenResponse(**tokens)
    
    except ValueError as e:
        raise HTTPException(
            status_code=401,
            detail=str(e)
        )

redirect_router = APIRouter()
@redirect_router.get('/{short_code}')
def redirect_to_original_url(
    short_code : str , 
    session : Session = Depends(get_session)
    ):
    link =  get_link_by_short_code(short_code, session)

    if link is None:
        raise HTTPException(
            status_code=404,
            detail= "Short link not found"
        )

    if is_link_expired(link):
        raise HTTPException(
            status_code=410,
            detail='Short link expired'
        )

    increment_click_count(
        link , 
        session
    )

    return RedirectResponse(
        url= link.original_url,
        status_code= 307
    )
