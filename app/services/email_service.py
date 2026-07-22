import logging
from email.message import EmailMessage
from html import escape

import aiosmtplib

from app.config import settings
from app.core.exceptions import EmailDeliveryError
from app.schemas.contact import AIAnalysis, ContactRequest

logger = logging.getLogger(__name__)


def _build_owner_email(data: ContactRequest, analysis: AIAnalysis) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"New contact form submission ({analysis.priority} priority)"
    message["From"] = settings.from_email
    message["To"] = settings.owner_email
    message.set_content(
        f"Name: {data.name}\n"
        f"Phone: {data.phone}\n"
        f"Email: {data.email}\n\n"
        f"Comment:\n{data.comment}\n\n"
        f"--- AI analysis ---\n"
        f"Sentiment: {analysis.sentiment}\n"
        f"Category: {analysis.category}\n"
        f"Priority: {analysis.priority}\n"
        f"AI available: {analysis.ai_available}\n"
    )
    message.add_alternative(
        f"""
        <html><body>
        <h2>New contact form submission</h2>
        <p><b>Name:</b> {escape(data.name)}</p>
        <p><b>Phone:</b> {escape(data.phone)}</p>
        <p><b>Email:</b> {escape(data.email)}</p>
        <p><b>Comment:</b><br>{escape(data.comment)}</p>
        <hr>
        <p><b>AI analysis</b> (available: {analysis.ai_available})<br>
        Sentiment: {escape(analysis.sentiment)}<br>
        Category: {escape(analysis.category)}<br>
        Priority: {escape(analysis.priority)}</p>
        </body></html>
        """,
        subtype="html",
    )
    return message


def _build_user_confirmation_email(data: ContactRequest) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = "We received your message"
    message["From"] = settings.from_email
    message["To"] = data.email
    message.set_content(
        f"Hi {data.name},\n\n"
        "Thank you for reaching out. Your message has been received and will be reviewed shortly.\n\n"
        f"Your message:\n{data.comment}\n\n"
        "Best regards"
    )
    message.add_alternative(
        f"""
        <html><body>
        <p>Hi {escape(data.name)},</p>
        <p>Thank you for reaching out. Your message has been received and will be reviewed shortly.</p>
        <p><b>Your message:</b><br>{escape(data.comment)}</p>
        <p>Best regards</p>
        </body></html>
        """,
        subtype="html",
    )
    return message


async def send_contact_notifications(data: ContactRequest, analysis: AIAnalysis) -> None:
    """Send an email to the site owner and a confirmation copy to the user.

    Raises EmailDeliveryError on failure so the API layer can return a proper
    HTTP status, while the caller decides whether the submission is still persisted.
    """
    if not settings.smtp_host or not settings.owner_email:
        raise EmailDeliveryError("SMTP is not configured")

    owner_message = _build_owner_email(data, analysis)
    user_message = _build_user_confirmation_email(data)

    smtp_kwargs = {
        "hostname": settings.smtp_host,
        "port": settings.smtp_port,
        "username": settings.smtp_user or None,
        "password": settings.smtp_password or None,
        "start_tls": settings.smtp_use_tls,
        "timeout": 10,
    }

    try:
        for message in (owner_message, user_message):
            await aiosmtplib.send(message, **smtp_kwargs)
    except (aiosmtplib.SMTPException, OSError, TimeoutError) as exc:
        logger.error("Failed to send contact notification emails: %s", exc)
        raise EmailDeliveryError("Failed to send notification emails") from exc
