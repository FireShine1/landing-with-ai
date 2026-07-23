import logging
from html import escape

import httpx

from app.config import settings
from app.core.exceptions import EmailDeliveryError
from app.schemas.contact import AIAnalysis, ContactRequest

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


def _owner_email_payload(data: ContactRequest, analysis: AIAnalysis) -> dict:
    return {
        "from": settings.from_email,
        "to": [settings.owner_email],
        "subject": f"New contact form submission ({analysis.priority} priority)",
        "text": (
            f"Name: {data.name}\n"
            f"Phone: {data.phone}\n"
            f"Email: {data.email}\n\n"
            f"Comment:\n{data.comment}\n\n"
            f"--- AI analysis ---\n"
            f"Sentiment: {analysis.sentiment}\n"
            f"Category: {analysis.category}\n"
            f"Priority: {analysis.priority}\n"
            f"AI available: {analysis.ai_available}\n"
        ),
        "html": (
            "<h2>New contact form submission</h2>"
            f"<p><b>Name:</b> {escape(data.name)}</p>"
            f"<p><b>Phone:</b> {escape(data.phone)}</p>"
            f"<p><b>Email:</b> {escape(data.email)}</p>"
            f"<p><b>Comment:</b><br>{escape(data.comment)}</p>"
            "<hr>"
            f"<p><b>AI analysis</b> (available: {analysis.ai_available})<br>"
            f"Sentiment: {escape(analysis.sentiment)}<br>"
            f"Category: {escape(analysis.category)}<br>"
            f"Priority: {escape(analysis.priority)}</p>"
        ),
    }


def _user_confirmation_payload(data: ContactRequest) -> dict:
    return {
        "from": settings.from_email,
        "to": [data.email],
        "subject": "We received your message",
        "text": (
            f"Hi {data.name},\n\n"
            "Thank you for reaching out. Your message has been received and will be reviewed shortly.\n\n"
            f"Your message:\n{data.comment}\n\n"
            "Best regards"
        ),
        "html": (
            f"<p>Hi {escape(data.name)},</p>"
            "<p>Thank you for reaching out. Your message has been received and will be reviewed shortly.</p>"
            f"<p><b>Your message:</b><br>{escape(data.comment)}</p>"
            "<p>Best regards</p>"
        ),
    }


async def send_contact_notifications(data: ContactRequest, analysis: AIAnalysis) -> None:
    """Send an email to the site owner and a confirmation copy to the user via Resend's HTTP API.

    A raw SMTP client isn't viable here: free-tier PaaS hosting (Railway, Render) blocks
    outbound traffic to SMTP ports (25/465/587) to prevent spam abuse, so an HTTPS API is the
    only transport that actually works from these platforms.

    Raises EmailDeliveryError on failure so the API layer can return a proper HTTP status,
    while the caller decides whether the submission is still persisted.
    """
    if not settings.resend_api_key or not settings.owner_email:
        raise EmailDeliveryError("Email sending is not configured")

    headers = {"Authorization": f"Bearer {settings.resend_api_key}"}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            for payload in (_owner_email_payload(data, analysis), _user_confirmation_payload(data)):
                response = await client.post(RESEND_API_URL, json=payload, headers=headers)
                response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("Failed to send contact notification emails: %s", exc)
        raise EmailDeliveryError("Failed to send notification emails") from exc
