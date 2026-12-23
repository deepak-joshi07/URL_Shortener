from fastapi import Request
from fastapi.responses import JSONResponse

from app.exception.auth_exception import (
    RegistrationChallengeNotFoundError,
    RegistrationChallengeAlreadyUsedError,
    RegistrationChallengeAlreadyVerifiedError,
    RegistrationChallengeExpiredError,
    RegistrationChallengeInvalidatedError,
    RegistrationChallengeNotVerifiedError,
    RegistrationEmailMismatchError,
    InvalidRegistrationTokenError
)

from app.exception.email_exception import EmailDeliveryError

from app.exception.link_exception import CustomAliasAlreadyTaken


async def handle_registration_not_found(
    request: Request,
    exc: RegistrationChallengeNotFoundError
):
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc)}
    )

async def handle_registration_already_used(
        request : Request,
        exc : RegistrationChallengeAlreadyUsedError
):
    return JSONResponse(
        status_code=409,
        content={"detail":str(exc)}
    )

async def handle_registration_email_mismatch(
        request : Request,
        exc : RegistrationEmailMismatchError
):
    return JSONResponse(
        status_code=400,
        content={"detail":str(exc)}
    )

async def handle_registration_invalidated(
        request : Request,
        exc : RegistrationChallengeInvalidatedError
):
    return JSONResponse(
        status_code=409,
        content={"detail":str(exc)}
    )

async def handle_registration_challenge_not_verified(
        request : Request,
        exc : RegistrationChallengeNotVerifiedError
):
    return JSONResponse(
        status_code=400,
        content={"detail":str(exc)}
    )
async def handle_registration_challenge_expired(
        request : Request,
        exc : RegistrationChallengeExpiredError
):
    return JSONResponse(
        status_code=400,
        content={"detail":str(exc)}
    )

async def handle_invalid_registration_token(
        request : Request,
        exc : InvalidRegistrationTokenError
):
    return JSONResponse(
        status_code=400,
        content={"detail":str(exc)}
    )

async def handle_registration_challenge_already_verified(
        request : Request,
        exc : RegistrationChallengeAlreadyVerifiedError
):
    return JSONResponse(
        status_code=409,
        content={"detail":str(exc)}
    )


async def handle_email_delivery_error(
    request: Request,
    exc: EmailDeliveryError
):
    return JSONResponse(
        status_code=503,
        content={"detail": str(exc)}
    )

async def handle_custom_alias_already_taken(
        request : Request,
        exc : CustomAliasAlreadyTaken
):
    return JSONResponse(
        status_code= 409,
        content={"detail": str(exc)}
    )