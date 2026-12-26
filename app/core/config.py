from pydantic_settings import BaseSettings , SettingsConfigDict
from pydantic import Field
from typing import Literal

from functools import lru_cache


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    database_url: str

    jwt_secret_key: str = Field(min_length=32)

    otp_secret_key: str = Field(min_length=32)

    jwt_algorithm: Literal["HS256"] = "HS256"

    access_token_expire_minutes: int = Field(default=60, gt=0)

    refresh_token_expire_days: int = Field(default=30, gt=0)

    resend_api_key : str = Field(min_length=20, pattern=r"^re_[A-Za-z0-9_]+$")

    email_provider : str = "resend"

    redis_host: str = "localhost"

    redis_port: int = Field(default=6397 , ge=1 , le=65535)

    redis_db: int = Field(default=0 , ge=0)




    environment: Literal["development", "testing", "production"] = "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()