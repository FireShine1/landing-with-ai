from sqlalchemy import func

from app.database import SessionLocal
from app.database.models import ContactSubmission
from app.schemas.contact import AIAnalysis, ContactRequest


async def record_contact_submission(
    data: ContactRequest, analysis: AIAnalysis, email_sent: bool
) -> None:
    with SessionLocal() as session:
        session.add(
            ContactSubmission(
                name=data.name,
                phone=data.phone,
                email=data.email,
                comment=data.comment,
                sentiment=analysis.sentiment,
                category=analysis.category,
                priority=analysis.priority,
                ai_available=analysis.ai_available,
                email_sent=email_sent,
            )
        )
        session.commit()


async def get_metrics() -> dict:
    with SessionLocal() as session:
        total_requests = session.query(func.count(ContactSubmission.id)).scalar() or 0
        successful = (
            session.query(func.count(ContactSubmission.id))
            .filter(ContactSubmission.email_sent.is_(True))
            .scalar()
            or 0
        )
        ai_available_count = (
            session.query(func.count(ContactSubmission.id))
            .filter(ContactSubmission.ai_available.is_(True))
            .scalar()
            or 0
        )
        by_sentiment = dict(
            session.query(ContactSubmission.sentiment, func.count(ContactSubmission.id))
            .group_by(ContactSubmission.sentiment)
            .all()
        )
        by_category = dict(
            session.query(ContactSubmission.category, func.count(ContactSubmission.id))
            .group_by(ContactSubmission.category)
            .all()
        )

        return {
            "total_requests": total_requests,
            "successful": successful,
            "email_failures": total_requests - successful,
            "by_sentiment": by_sentiment,
            "by_category": by_category,
            "ai_available_count": ai_available_count,
        }
