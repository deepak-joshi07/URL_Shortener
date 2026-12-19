import resend
import logging
from resend.exceptions import ResendError
from app.core.config import get_settings
from .templates import build_verification_email
from app.exception.email_exception import EmailDeliveryError

settings = get_settings()

logger = logging.getLogger(__name__)

resend.api_key = settings.resend_api_key
email_from = settings.email_provider

async def send_verification_email(recipient: str, otp: str):
    message = build_verification_email(recipient, otp)

    params = {
        "from": email_from,
        "to": [recipient],
        "subject": message["Subject"],
        "text": message.get_content(),
    }

    try:
        response = await resend.Emails.send_async(params)
        logger.info("Email sent successfully")
        return response
    except ResendError as exc:
        logger.exception("Email delivery fails")
        raise EmailDeliveryError() from exc
