import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import current_app

logger = logging.getLogger("email_service")


def send_password_reset_email(to_email: str, reset_url: str) -> bool:
    """
    Send a password reset email via SMTP if configured.
    Never exposes reset links to visitors or production logs when SMTP is not set up.
    In local debug mode only, logs the reset URL to the server terminal for testing.
    """
    mail_server = current_app.config.get("MAIL_SERVER")
    mail_username = current_app.config.get("MAIL_USERNAME")
    mail_password = current_app.config.get("MAIL_PASSWORD")
    mail_port = current_app.config.get("MAIL_PORT", 587)
    use_tls = current_app.config.get("MAIL_USE_TLS", True)
    sender = current_app.config.get("MAIL_DEFAULT_SENDER", "noreply@careerpilot.ai")

    if not mail_username or not mail_password:
        if current_app.debug and not current_app.config.get("TESTING"):
            print("\n" + "=" * 60)
            print(" [LOCAL DEBUG ONLY] Password Reset Link:")
            print(f" Recipient: {to_email}")
            print(f" Reset URL: {reset_url}")
            print(" (Configure MAIL_USERNAME and MAIL_PASSWORD in .env for real email)")
            print("=" * 60 + "\n")
        else:
            logger.warning("Password reset requested while SMTP email is not configured.")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "Reset Your CareerPilot AI Password"
        msg["From"] = sender
        msg["To"] = to_email

        text_content = f"""Hello,

We received a request to reset your password for CareerPilot AI.
Open the link below to set a new password:

{reset_url}

This link is valid for 30 minutes and can only be used once.
If you did not request a password reset, you can safely ignore this email.

CareerPilot AI
"""

        html_content = f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, sans-serif; background-color: #f6f8f7; padding: 20px;">
  <div style="max-width: 560px; margin: 0 auto; background: #ffffff; border-radius: 12px; padding: 32px; border: 1px solid #e3e7e5;">
    <h2 style="color: #17221f; margin-top: 0;">Reset Your Password</h2>
    <p style="color: #4b5954; font-size: 15px; line-height: 1.5;">
      We received a request to reset your password for your CareerPilot AI account. Click the button below to choose a new password:
    </p>
    <div style="margin: 24px 0; text-align: center;">
      <a href="{reset_url}" style="background-color: #e8a33d; color: #17221f; padding: 12px 24px; border-radius: 8px; text-decoration: none; font-weight: 600; display: inline-block;">Reset Password</a>
    </div>
    <p style="color: #66756f; font-size: 13px; line-height: 1.4;">
      This link expires in 30 minutes. If you did not request this, you can safely ignore this email.
    </p>
  </div>
</body>
</html>
"""
        msg.attach(MIMEText(text_content, "plain"))
        msg.attach(MIMEText(html_content, "html"))

        with smtplib.SMTP(mail_server, mail_port, timeout=10) as server:
            if use_tls:
                server.starttls()
            server.login(mail_username, mail_password)
            server.send_message(msg)
        return True
    except Exception as e:
        logger.error("Failed to send password reset email: %s", type(e).__name__)
        return False
