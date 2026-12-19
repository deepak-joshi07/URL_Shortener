from email.message import EmailMessage



def build_verification_email(recipient:str , otp:str)->EmailMessage:
    message = EmailMessage()

    message["Subject"] = "Verify your email address"
    message["To"] = recipient

    message.set_content(
        f"""
Hello,

We received a request to verify your email address.

Your verification code is:

{otp}

This code expires in 10 minutes.

If you did not request this verification, you can safely ignore this email.

Regards,
URL Shortener Team
        """.strip()
    )

    return message
