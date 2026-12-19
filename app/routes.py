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
        delete_link )

from app.schemas import LinkCreate ,LinkResponse , UserRegister , UserLogin , UserResponse ,TokenResponse , RefreshTokenRequest
from app.auth_service import get_current_user , get_optional_current_user , refresh_access_token
from app.database.models import User

from app.auth_service import create_user , login_user

api_router = APIRouter(prefix="/api")

@api_router.post("/links", response_model=LinkResponse)
def create_short_link(
    data: LinkCreate,
    request : Request,
    current_user: Optional[User] = Depends(get_optional_current_user),
    session: Session = Depends(get_session)
):
    try:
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

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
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

@api_router.post("/register", response_model=UserResponse,status_code=201)
def register_new_user(
    data : UserRegister,
    session : Session = Depends(get_session)
):
    try:
        created_user = create_user(
            username = data.username,
            email = data.email,
            password = data.password,
            session = session 
        )

        return UserResponse(
            user_id=created_user.user_id,
            username=created_user.username,
            email=created_user.email
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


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
