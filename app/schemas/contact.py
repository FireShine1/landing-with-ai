import re
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

PHONE_RE = re.compile(r"^\+?[0-9\s\-\(\)]{7,20}$")


class ContactRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=7, max_length=20)
    email: EmailStr
    comment: str = Field(..., min_length=5, max_length=2000)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not PHONE_RE.match(value):
            raise ValueError("Invalid phone number format")
        return value

    @field_validator("name", "comment")
    @classmethod
    def strip_and_check_non_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Field cannot be empty or whitespace only")
        return value


class AIAnalysis(BaseModel):
    sentiment: str
    category: str
    priority: str
    ai_available: bool


class ContactResponse(BaseModel):
    success: bool
    message: str
    submitted_at: datetime
    analysis: AIAnalysis
