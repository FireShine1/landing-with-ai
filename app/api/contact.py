import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app.config import settings
from app.core.exceptions import EmailDeliveryError
from app.core.rate_limit import limiter
from app.schemas.contact import ContactRequest, ContactResponse
from app.services.ai_service import analyze_comment
from app.services.email_service import send_contact_notifications
from app.services.storage_service import record_contact_submission

logger = logging.getLogger(__name__)

router = APIRouter(tags=["contact"])


@router.post("/api/contact", response_model=ContactResponse, status_code=201)
@limiter.limit(settings.rate_limit)
async def submit_contact_form(request: Request, payload: ContactRequest) -> ContactResponse:
    analysis = await analyze_comment(payload.comment)

    email_sent = True
    email_error: EmailDeliveryError | None = None
    try:
        await send_contact_notifications(payload, analysis)
    except EmailDeliveryError as exc:
        email_sent = False
        email_error = exc
        logger.error("Contact submission stored but email delivery failed: %s", exc)

    await record_contact_submission(payload, analysis, email_sent)

    if email_error is not None:
        raise email_error

    return ContactResponse(
        success=True,
        message="Your message has been sent successfully.",
        submitted_at=datetime.now(timezone.utc),
        analysis=analysis,
    )
