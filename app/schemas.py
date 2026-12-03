"""Request and response shapes, with validation."""
import re
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .logic import STATUSES

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_status(value: str) -> str:
    if value not in STATUSES:
        raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
    return value


def _check_url(value: str | None) -> str | None:
    """Only http(s) links are allowed, so a saved link can never be a javascript: URL."""
    if value is None or value == "":
        return None
    if not re.match(r"^https?://", value, re.IGNORECASE):
        raise ValueError("job_url must start with http:// or https://")
    return value


# ---------- auth ----------

class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("enter a valid email address")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- applications ----------

class ApplicationBase(BaseModel):
    location: str | None = Field(default=None, max_length=200)
    job_url: str | None = Field(default=None, max_length=500)
    salary: str | None = Field(default=None, max_length=100)
    job_description: str | None = Field(default=None, max_length=20000)
    notes: str | None = Field(default=None, max_length=5000)
    applied_date: date | None = None
    reminder_date: date | None = None
    reminder_note: str | None = Field(default=None, max_length=300)

    @field_validator("job_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return _check_url(v)


class ApplicationCreate(ApplicationBase):
    company: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=200)
    status: str = "wishlist"

    @field_validator("status")
    @classmethod
    def _status(cls, v: str) -> str:
        return _check_status(v)


class ApplicationUpdate(ApplicationBase):
    """Partial update. Status changes go through the /move endpoint instead."""

    company: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = Field(default=None, min_length=1, max_length=200)


class MoveIn(BaseModel):
    status: str
    position: int = Field(ge=0, le=10000)

    @field_validator("status")
    @classmethod
    def _status(cls, v: str) -> str:
        return _check_status(v)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    from_status: str | None
    to_status: str
    at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    role: str
    status: str
    position: int
    location: str | None
    job_url: str | None
    salary: str | None
    job_description: str | None
    notes: str | None
    applied_date: date | None
    reminder_date: date | None
    reminder_note: str | None
    reminder_state: str | None = None
    created_at: datetime
    updated_at: datetime


class ApplicationDetail(ApplicationOut):
    events: list[EventOut] = []


# ---------- AI ----------

class TipsIn(BaseModel):
    application_id: int
    resume_text: str = Field(min_length=50, max_length=15000)


class TipsOut(BaseModel):
    tips: str
