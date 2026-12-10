from datetime import date, datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import Column, Date, DateTime, ForeignKey, String, UniqueConstraint, Uuid
from sqlmodel import Field, SQLModel

from app.srs.algorithm import INITIAL_EASE, Rating


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Difficulty(str, Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(sa_column=Column(String(255), unique=True, nullable=False, index=True))
    password_hash: str
    timezone: str = Field(default="Asia/Kolkata", sa_column=Column(String(64), nullable=False))
    digest_hour: int = Field(default=8)
    email_verified_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class EmailToken(SQLModel, table=True):
    __tablename__ = "email_tokens"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        sa_column=Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    token_hash: str = Field(sa_column=Column(String(64), unique=True, nullable=False, index=True))
    expires_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    used_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Tag(SQLModel, table=True):
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_tag_user_name"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        sa_column=Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    name: str = Field(sa_column=Column(String(80), nullable=False))


class Company(SQLModel, table=True):
    __tablename__ = "companies"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_company_user_name"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        sa_column=Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    name: str = Field(sa_column=Column(String(120), nullable=False))
    plan_started_on: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    plan_duration_days: int | None = Field(default=None)
    revision_count: int = Field(default=2)


class Question(SQLModel, table=True):
    __tablename__ = "questions"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        sa_column=Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    title: str = Field(sa_column=Column(String(300), nullable=False))
    url: str = Field(sa_column=Column(String(2000), nullable=False))
    difficulty: Difficulty = Field(sa_column=Column(String(16), nullable=False))
    notes: str | None = Field(default=None)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class QuestionTag(SQLModel, table=True):
    __tablename__ = "question_tags"

    question_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("questions.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    tag_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("tags.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )


class QuestionCompany(SQLModel, table=True):
    __tablename__ = "question_companies"

    question_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("questions.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    company_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("companies.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )


class RoadmapItem(SQLModel, table=True):
    __tablename__ = "roadmap_items"
    __table_args__ = (
        UniqueConstraint("company_id", "question_id", name="uq_roadmap_question"),
        UniqueConstraint("company_id", "position", name="uq_roadmap_position"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    company_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    question_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        )
    )
    position: int
    checkpoints_done: int = Field(default=0)


class ReviewState(SQLModel, table=True):
    __tablename__ = "review_states"

    question_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("questions.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    ease: float = Field(default=INITIAL_EASE)
    interval_days: int = Field(default=0)
    repetitions: int = Field(default=0)
    lapses: int = Field(default=0)
    due_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    last_reviewed_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )


class ReviewLog(SQLModel, table=True):
    __tablename__ = "review_logs"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    question_id: UUID = Field(
        sa_column=Column(
            Uuid(as_uuid=True),
            ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    user_id: UUID = Field(
        sa_column=Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    rating: Rating = Field(sa_column=Column(String(16), nullable=False))
    notes: str | None = Field(default=None)
    reviewed_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    ease_before: float
    ease_after: float
    interval_before: int
    interval_after: int
    repetitions_after: int


class DigestLog(SQLModel, table=True):
    __tablename__ = "digest_logs"
    __table_args__ = (UniqueConstraint("user_id", "sent_on", name="uq_digest_user_day"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        sa_column=Column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    sent_on: date = Field(sa_column=Column(Date, nullable=False))
    question_count: int
