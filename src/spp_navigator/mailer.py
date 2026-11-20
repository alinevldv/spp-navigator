"""Delivering e-mails (PLAN.md step 40). Data layer.

By default nothing leaves the tool: every message is kept in the outbox, where it can be read in the
app (project rule: no data is sent to outside services). A company that wants real e-mails sets the
SMTP environment variables below on its own server; then each message is also handed to that mail
server, and the outbox records what the server said.

    SPP_SMTP_HOST, SPP_SMTP_PORT (default 587), SPP_SMTP_USER, SPP_SMTP_PASSWORD, SPP_SMTP_FROM
"""

import os
import smtplib
from email.message import EmailMessage

KEPT = "kept in outbox (sending is off)"


def sending_enabled() -> bool:
    return bool(os.environ.get("SPP_SMTP_HOST"))


def deliver(to_name: str, to_address: str, subject: str, body: str) -> str:
    """Send through the configured mail server, or keep it in the outbox. Never raises: returns
    what happened, for the outbox record."""
    if not sending_enabled():
        return KEPT
    message = EmailMessage()
    message["From"] = os.environ.get("SPP_SMTP_FROM", "spp-navigator@localhost")
    message["To"] = f"{to_name} <{to_address}>" if to_name else to_address
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(
            os.environ["SPP_SMTP_HOST"], int(os.environ.get("SPP_SMTP_PORT", "587")), timeout=20
        ) as smtp:
            smtp.starttls()
            if os.environ.get("SPP_SMTP_USER"):
                smtp.login(os.environ["SPP_SMTP_USER"], os.environ.get("SPP_SMTP_PASSWORD", ""))
            smtp.send_message(message)
        return "sent by the mail server"
    except (OSError, smtplib.SMTPException) as e:
        return f"not sent: {e}"[:300]
