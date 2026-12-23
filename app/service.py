from app.database.models import Link
from app.base62 import encode_base62
from sqlmodel import select , update
from datetime import datetime, timezone
from app.id_generation.snowflake import id_generator
from sqlalchemy.exc import IntegrityError
from typing import Optional
from app.exception.link_exception import CustomAliasAlreadyTaken


def create_link(url: str,user_id, session , custom_alias: Optional[str] = None ,expires_at : Optional[datetime] = None ):
    max_attempts = 3

    if custom_alias:
        existing = session.exec(
            select(Link).where(Link.short_code == custom_alias)
        ).first()

        if existing:
            raise CustomAliasAlreadyTaken("Custom alias already taken")

    for attempt in range(max_attempts):
        try:
            link_id = id_generator.generate_id()

            short_code = (
                custom_alias
                if custom_alias
                else encode_base62(link_id)
            )

            link_obj = Link(
                original_url=str(url),
                user_id=user_id,
                link_id=link_id,
                short_code=short_code,
                expires_at=expires_at,
            )

            session.add(link_obj)
            session.commit()
            session.refresh(link_obj)

            return link_obj

        except IntegrityError as exc:
            session.rollback()
            constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None
        )
            if constraint_name =="uq_link_short_code":
                if custom_alias:
                    raise CustomAliasAlreadyTaken(
                        "Custom alias already taken"
                    ) from exc

                if attempt < max_attempts - 1:
                    continue

            raise

def get_link_by_short_code_for_user(short_code: str,user_id : str , session ):
    link = session.exec(
        select(Link).where(
            Link.short_code == short_code,
            Link.user_id == user_id
        )
        ).first()

    return link        

def get_link_by_short_code(short_code: str, session ):
    link = session.exec(
        select(Link).where(
            Link.short_code == short_code
        )
        ).first()

    return link
    

def increment_click_count(link, session):
    statement = (
        update(Link)
        .where(Link.link_id == link.link_id)
        .values(click_count = Link.click_count +1)
    )
    session.exec(statement)
    session.commit()
    

def is_link_expired(link, now=None):
    if link.expires_at is None:
        return False

    if now is None:
        now = datetime.now(timezone.utc)

    return link.expires_at <= now


def delete_link(link, session):
    session.delete(link)
    session.commit()