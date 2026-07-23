import json
import logging

from openai import AsyncOpenAI, OpenAIError

from app.config import settings
from app.schemas.contact import AIAnalysis

logger = logging.getLogger(__name__)

# max_retries=0: the SDK's default retry sleeps for the provider's Retry-After header on 429,
# which for congested free-tier models can be tens of seconds — better to fail fast into the
# fallback below than block the whole contact-form request that long.
_client: AsyncOpenAI | None = (
    AsyncOpenAI(base_url=settings.openai_base_url, api_key=settings.openai_api_key, max_retries=0)
    if settings.openai_api_key
    else None
)

SYSTEM_PROMPT = (
    "You classify contact-form messages sent to a software developer's personal website. "
    "Respond with strict JSON only, matching this schema: "
    '{"sentiment": "positive|neutral|negative", '
    '"category": "vacancy|collaboration|question|feedback|spam|other", '
    '"priority": "low|medium|high"}. '
    "No explanations, no markdown, JSON only."
)

FALLBACK_ANALYSIS = AIAnalysis(
    sentiment="unknown",
    category="uncategorized",
    priority="medium",
    ai_available=False,
)


async def analyze_comment(comment: str) -> AIAnalysis:
    """Classify sentiment/category/priority of a contact form comment via OpenAI.

    Falls back to a neutral default if OpenAI is not configured or the call fails,
    so the contact form flow never breaks because of the AI step.
    """
    if _client is None:
        logger.warning("OpenAI API key not configured, skipping AI analysis")
        return FALLBACK_ANALYSIS

    try:
        response = await _client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": comment},
            ],
            response_format={"type": "json_object"},
            temperature=0,
            timeout=10,
        )
        raw = response.choices[0].message.content
        data = json.loads(raw)
        return AIAnalysis(
            sentiment=data.get("sentiment", "neutral"),
            category=data.get("category", "other"),
            priority=data.get("priority", "medium"),
            ai_available=True,
        )
    except (OpenAIError, json.JSONDecodeError, KeyError, TimeoutError) as exc:
        logger.error("AI analysis failed, falling back to defaults: %s", exc)
        return FALLBACK_ANALYSIS
