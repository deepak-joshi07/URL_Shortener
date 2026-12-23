from fastapi import FastAPI
from app.routes import api_router , redirect_router
from app.core.logging_config import configure_logging
from app.global_exception import *
from app.exception.auth_exception import *
from app.exception.link_exception import *
from app.exception.email_exception import EmailDeliveryError

configure_logging()

app = FastAPI(title="Short Link API")

app.include_router(api_router)
app.include_router(redirect_router)

@app.get("/health")
def health():
    return {"status": "ok"}

handlers = {
    RegistrationChallengeNotFoundError: handle_registration_not_found,
    RegistrationChallengeAlreadyUsedError: handle_registration_already_used,
    RegistrationEmailMismatchError: handle_registration_email_mismatch,
    RegistrationChallengeInvalidatedError: handle_registration_invalidated,
    RegistrationChallengeNotVerifiedError: handle_registration_challenge_not_verified,
    RegistrationChallengeExpiredError: handle_registration_challenge_expired,
    InvalidRegistrationTokenError: handle_invalid_registration_token,
    RegistrationChallengeAlreadyVerifiedError: handle_registration_challenge_already_verified,
    EmailDeliveryError: handle_email_delivery_error,
    CustomAliasAlreadyTaken : handle_custom_alias_already_taken , 
}

for exception, handler in handlers.items():
    app.add_exception_handler(exception, handler)
