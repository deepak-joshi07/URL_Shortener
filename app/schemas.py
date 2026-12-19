from pydantic import BaseModel , EmailStr , HttpUrl , Field
from typing import Optional
from datetime import datetime

class UserRegister(BaseModel):
    username : str
    email : EmailStr
    password: str = Field(min_length=8, max_length=128)

class UserLogin(BaseModel):
    identifier: str = Field(min_length=1)
    password: str = Field(min_length=8, max_length=128)
class UserResponse(BaseModel): 
    user_id : int
    username : str
    email : EmailStr
class LinkCreate(BaseModel): 
    original_url : HttpUrl
    custom_alias : Optional[str] = None
    expires_at : Optional[datetime] = None
class LinkUpdate(BaseModel): 
    original_url : Optional[HttpUrl]
    expires_at : Optional[datetime]

class LinkResponse(BaseModel): 
    short_code : str
    short_url : str
    original_url : HttpUrl
    click_count : int 
    created_at : datetime
    expires_at : Optional[datetime] = None

class TokenResponse(BaseModel): 
    access_token : str
    refresh_token : str
    token_type : str = 'bearer'

class RefreshTokenRequest(BaseModel):
    refresh_token : str