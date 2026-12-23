from sqlmodel import SQLModel , Field , Relationship
from sqlalchemy import BigInteger , DateTime
from typing import Optional , List
from datetime import datetime , timezone
from sqlalchemy import UniqueConstraint

class User(SQLModel , table = True):
    user_id : int = Field(primary_key=True , sa_type=BigInteger)
    username : str = Field(unique = True , index=True)
    email : str = Field(unique=True , index = True)
    hashed_password : str
    links : List["Link"] = Relationship(back_populates="user")

class Link(SQLModel , table = True):
    __table_args__ = (
        UniqueConstraint(
            "short_code",
            name="uq_link_short_code"
        ),
    )

    link_id: int | None = Field(default=None , primary_key=True , sa_type=BigInteger)
    short_code : str = Field(index = True)
    original_url : str 
    click_count : int = Field(default=0)
    user_id : Optional[int] = Field(default = None , foreign_key="user.user_id" , sa_type=BigInteger)
    created_at : datetime = Field(default_factory= lambda : datetime.now(timezone.utc) , sa_type=DateTime(timezone=True))
    expires_at : Optional[datetime] = Field(default=None , sa_type=DateTime(timezone=True))
    user : Optional[User]  = Relationship(back_populates="links")
class UserSession(SQLModel , table = True):
    session_id : int | None = Field(primary_key=True , default=None , sa_type=BigInteger)
    user_id : int = Field(foreign_key="user.user_id" , sa_type=BigInteger , nullable= False , index= True)
    is_revoked : bool = Field(default= False , nullable=False)
    expires_at : datetime = Field(sa_type = DateTime(timezone=True), nullable=False)
    created_at : datetime = Field(default_factory=lambda:datetime.now(timezone.utc) , sa_type=DateTime(timezone=True) , nullable=False)
    last_activity_at : datetime = Field(sa_type=DateTime(timezone=True) , nullable=False)

class RefreshToken(SQLModel, table=True):
    refresh_token_id: int | None = Field(default=None,primary_key=True,sa_type=BigInteger)
    session_id: int = Field(foreign_key="usersession.session_id",nullable=False , sa_type=BigInteger)
    token_hash: str = Field(unique=True,index=True,nullable=False)
    is_revoked: bool = Field(default=False,nullable=False)
    rotated_at: datetime | None = Field(default=None,sa_type=DateTime(timezone=True),nullable=True)
    consumed_at: datetime | None = Field(default=None,sa_type=DateTime(timezone=True),nullable=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc),sa_type=DateTime(timezone=True),nullable=False)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True),nullable=False)
class EmailVerification(SQLModel , table = True):
    id : int | None = Field(default= None , primary_key= True , sa_type=BigInteger)
    email : str = Field(index=True)
    otp_hash : str 
    created_at : datetime = Field(default_factory=lambda:datetime.now(timezone.utc) , sa_type=DateTime(timezone=True) , nullable=False)
    expires_at : datetime = Field(sa_type = DateTime(timezone=True), nullable=False)
    verified_at : datetime | None = Field(sa_type = DateTime(timezone=True), nullable=True)
    consumed_at : datetime | None = Field(default= None , sa_type = DateTime(timezone=True), nullable=True)
    invalidated_at: datetime | None = Field(default=None,sa_type=DateTime(timezone=True),nullable=True)
    registration_token_hash : str | None = Field(default=None , unique = True , nullable=True)
    registration_token_expires_at : datetime | None = Field(default = None , sa_type=DateTime(timezone=True) , nullable=True)