from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.tables import Difficulty
from app.srs.algorithm import Rating


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=200)


class StatusMessage(BaseModel):
    detail: str


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=20, max_length=512)


class ResendVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class UserRead(BaseModel):
    id: UUID
    email: str
    timezone: str
    digest_hour: int


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: str
    password: str


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class TagRead(BaseModel):
    id: UUID
    name: str


class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CompanyUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CompanyRead(BaseModel):
    id: UUID
    name: str


class QuestionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=1, max_length=2000)
    difficulty: Difficulty
    notes: str | None = None
    tag_ids: list[UUID] = []
    company_ids: list[UUID] = []


class QuestionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    url: str | None = Field(default=None, min_length=1, max_length=2000)
    difficulty: Difficulty | None = None
    notes: str | None = None
    tag_ids: list[UUID] | None = None
    company_ids: list[UUID] | None = None


class ReviewStateRead(BaseModel):
    ease: float
    interval_days: int
    repetitions: int
    lapses: int
    due_at: datetime | None
    last_reviewed_at: datetime | None


class ReviewLogRead(BaseModel):
    id: UUID
    rating: Rating
    notes: str | None
    reviewed_at: datetime
    ease_before: float
    ease_after: float
    interval_before: int
    interval_after: int
    repetitions_after: int


class QuestionRead(BaseModel):
    id: UUID
    title: str
    url: str
    difficulty: Difficulty
    notes: str | None
    created_at: datetime
    updated_at: datetime
    tags: list[TagRead]
    companies: list[CompanyRead]
    review_state: ReviewStateRead | None
    is_due: bool
    recent_logs: list[ReviewLogRead] = []


class ReviewCreate(BaseModel):
    rating: Rating
    notes: str | None = None


class ReviewResult(BaseModel):
    review_state: ReviewStateRead
    log: ReviewLogRead


class RoadmapQuestion(BaseModel):
    id: UUID
    title: str
    url: str
    difficulty: Difficulty
    due_at: datetime | None
    is_due: bool
    step: str | None = None


class RoadmapItemRead(BaseModel):
    position: int
    question: RoadmapQuestion


class RoadmapScheduleRead(BaseModel):
    started_on: date | None
    duration_days: int | None
    revision_count: int
    revision_days: list[int]
    ends_on: date | None


class RoadmapRead(BaseModel):
    company_id: UUID
    schedule: RoadmapScheduleRead
    items: list[RoadmapItemRead]


class RoadmapReplace(BaseModel):
    question_ids: list[UUID]


class RoadmapScheduleWrite(BaseModel):
    duration_days: int | None = Field(default=None, ge=1, le=366)
    revision_count: int = Field(default=2, ge=1, le=2)
    restart: bool = False


class DashboardSummary(BaseModel):
    solved_count: int
    due_today: int
    current_streak: int
    longest_streak: int


class HeatCell(BaseModel):
    date: date
    count: int


class TagMastery(BaseModel):
    tag_id: UUID
    name: str
    total: int
    learning: int
    mastered: int
    score: float


class DigestRunRead(BaseModel):
    sent: int
    skipped: int


class ImportRowError(BaseModel):
    row: int
    message: str


class QuestionImportResult(BaseModel):
    created: int
    skipped: int
    errors: list[ImportRowError]


class RoadmapImportResult(BaseModel):
    created: int
    added: int
    skipped: int
    errors: list[ImportRowError]
    roadmap: RoadmapRead
