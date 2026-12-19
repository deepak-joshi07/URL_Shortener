import logging
import pytest
from unittest.mock import patch, AsyncMock

from resend.exceptions import ResendError

from app.email.email_service import send_verification_email
from app.exception.email_exception import EmailDeliveryError


@pytest.mark.asyncio
async def test_email_success_logs_info(caplog):
    with patch(
        "app.email.email_service.resend.Emails.send_async",
        new_callable=AsyncMock,
    ) as mock_send:

        mock_send.return_value = {"id": "test-email-id"}

        with caplog.at_level(logging.INFO):
            await send_verification_email(
                "test@example.com",
                "123456",
            )

    assert "Email sent successfully" in caplog.text


@pytest.mark.asyncio
async def test_email_failure_logs_exception(caplog):
    with patch(
        "app.email.email_service.resend.Emails.send_async",
        new_callable=AsyncMock,
    ) as mock_send:

        mock_send.side_effect = ResendError(
            code=500,
            message="Provider failure",
            error_type="HttpClientError",
            suggested_action="Check the provider configuration and try again.",
        )

        with caplog.at_level(logging.ERROR):
            with pytest.raises(EmailDeliveryError):
                await send_verification_email(
                    "test@example.com",
                    "123456",
                )

    assert "Email delivery fails" in caplog.text

    assert any(
        record.exc_info is not None
        for record in caplog.records
    )