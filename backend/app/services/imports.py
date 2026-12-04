import csv
import io
import re
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models import Company, Difficulty, Question, QuestionCompany, QuestionTag, Tag, User
from app.schemas import ImportRowError, QuestionImportResult
from app.services.errors import AppError
from app.services.questions import _blank_to_none, validate_url

MAX_BYTES = 1_000_000
MAX_ROWS = 500
_NAME_SPLIT = re.compile(r"[;|,]")
_HEADER = re.compile(r"[^a-z0-9]+")

_ALIASES: dict[str, tuple[str, ...]] = {
    "title": ("title", "question", "question_title", "problem", "problem_title", "problem_name", "name"),
    "url": ("url", "link", "problem_url", "leetcode_url", "question_url"),
    "difficulty": ("difficulty", "level"),
    "tags": ("tags", "tag", "topics", "topic"),
    "companies": ("companies", "company"),
    "notes": ("notes", "note"),
}


@dataclass
class _Row:
    number: int
    title: str
    url: str
    difficulty: Difficulty
    notes: str | None
    tags: list[str]
    companies: list[str]


def _normalize_header(value: str) -> str:
    return _HEADER.sub("_", value.strip().lower()).strip("_")


def _split_names(value: str, limit: int, label: str, row_number: int) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for part in _NAME_SPLIT.split(value):
        name = part.strip()
        if not name:
            continue
        if len(name) > limit:
            raise AppError(f"{label} '{name[:40]}' is longer than {limit} characters.", status_code=422)
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        names.append(name)
    if len(names) > 20:
        raise AppError(f"Row {row_number} has more than 20 {label.lower()}s.", status_code=422)
    return names


def _map_headers(fieldnames: list[str | None]) -> dict[str, str]:
    available = {_normalize_header(name): name for name in fieldnames if name and name.strip()}
    mapping: dict[str, str] = {}
    for canonical, aliases in _ALIASES.items():
        for alias in aliases:
            original = available.get(alias)
            if original:
                mapping[canonical] = original
                break
    missing = [name for name in ("title", "url", "difficulty") if name not in mapping]
    if missing:
        raise AppError(
            "CSV must include title, url, and difficulty columns. Missing: " + ", ".join(missing) + ".",
            status_code=422,
        )
    return mapping


def _cell(row: dict[str, str | None], header: str | None) -> str:
    if header is None:
        return ""
    return (row.get(header) or "").strip()


def parse_csv(text: str) -> tuple[list[_Row], list[ImportRowError]]:
    sample = text.lstrip("\ufeff")
    if not sample.strip():
        raise AppError("CSV is empty.", status_code=422)
    first_line = sample.splitlines()[0]
    delimiter = ";" if ";" in first_line and "," not in first_line else ","
    reader = csv.DictReader(io.StringIO(sample), delimiter=delimiter)
    if reader.fieldnames is None:
        raise AppError("CSV is empty.", status_code=422)
    headers = _map_headers(list(reader.fieldnames))
    rows: list[_Row] = []
    errors: list[ImportRowError] = []
    seen = 0
    for offset, raw in enumerate(reader, start=2):
        if raw is None or all(not (value or "").strip() for value in raw.values()):
            continue
        seen += 1
        if seen > MAX_ROWS:
            raise AppError(f"CSV can include at most {MAX_ROWS} questions.", status_code=422)
        try:
            title = _cell(raw, headers.get("title"))
            url = _cell(raw, headers.get("url"))
            difficulty_raw = _cell(raw, headers.get("difficulty")).lower()
            if not title:
                raise AppError("Title is required.", status_code=422)
            if len(title) > 300:
                raise AppError("Title is longer than 300 characters.", status_code=422)
            if not url:
                raise AppError("URL is required.", status_code=422)
            if len(url) > 2000:
                raise AppError("URL is longer than 2000 characters.", status_code=422)
            try:
                difficulty = Difficulty(difficulty_raw)
            except ValueError as exc:
                raise AppError("Difficulty must be easy, medium, or hard.", status_code=422) from exc
            rows.append(
                _Row(
                    number=offset,
                    title=title,
                    url=validate_url(url),
                    difficulty=difficulty,
                    notes=_blank_to_none(_cell(raw, headers.get("notes"))),
                    tags=_split_names(_cell(raw, headers.get("tags")), 80, "Tag", offset),
                    companies=_split_names(_cell(raw, headers.get("companies")), 120, "Company", offset),
                )
            )
        except AppError as exc:
            errors.append(ImportRowError(row=offset, message=exc.detail))
    if seen == 0:
        raise AppError("CSV has a header but no questions.", status_code=422)
    return rows, errors


def _ensure(session: Session, model: type[Tag] | type[Company], user_id, cache: dict, name: str, created_keys: list[str]):
    key = name.lower()
    found = cache.get(key)
    if found is not None:
        return found
    created = model(user_id=user_id, name=name)
    session.add(created)
    session.flush()
    cache[key] = created
    created_keys.append(key)
    return created


def read_bounded(upload, limit: int = MAX_BYTES) -> bytes:
    """Read an upload in chunks and stop once it passes the cap."""
    chunks: list[bytes] = []
    total = 0
    while True:
        block = upload.read(64 * 1024)
        if not block:
            break
        total += len(block)
        if total > limit:
            raise AppError("CSV must be 1 MB or smaller.", status_code=422)
        chunks.append(block)
    return b"".join(chunks)


def _decoded_rows(raw: bytes) -> tuple[list[_Row], list[ImportRowError]]:
    if len(raw) > MAX_BYTES:
        raise AppError("CSV must be 1 MB or smaller.", status_code=422)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError("CSV must be UTF-8.", status_code=422) from exc
    return parse_csv(text)


def import_questions(
    session: Session, user: User, raw: bytes, company: Company | None = None
) -> QuestionImportResult:
    rows, errors = _decoded_rows(raw)
    tag_cache = {tag.name.lower(): tag for tag in session.exec(select(Tag).where(Tag.user_id == user.id)).all()}
    company_cache = {
        item.name.lower(): item
        for item in session.exec(select(Company).where(Company.user_id == user.id)).all()
    }
    if company is not None:
        company_cache[company.name.lower()] = company
    known = {
        question.url: question
        for question in session.exec(select(Question).where(Question.user_id == user.id)).all()
    }
    created = 0
    skipped = 0
    for row in rows:
        existing = known.get(row.url)
        if existing is not None:
            if company is not None:
                _link_company(session, existing.id, company.id)
            skipped += 1
            continue
        new_tags: list[str] = []
        new_companies: list[str] = []
        try:
            with session.begin_nested():
                question = Question(
                    user_id=user.id,
                    title=row.title,
                    url=row.url,
                    difficulty=row.difficulty,
                    notes=row.notes,
                )
                session.add(question)
                session.flush()
                for name in row.tags:
                    tag = _ensure(session, Tag, user.id, tag_cache, name, new_tags)
                    session.add(QuestionTag(question_id=question.id, tag_id=tag.id))
                names = list(row.companies)
                if company is not None and company.name.lower() not in {name.lower() for name in names}:
                    names.append(company.name)
                for name in names:
                    linked = _ensure(session, Company, user.id, company_cache, name, new_companies)
                    session.add(QuestionCompany(question_id=question.id, company_id=linked.id))
            known[row.url] = question
            created += 1
        except (AppError, IntegrityError) as exc:
            for key in new_tags:
                tag_cache.pop(key, None)
            for key in new_companies:
                company_cache.pop(key, None)
            message = exc.detail if isinstance(exc, AppError) else "Could not save this row."
            errors.append(ImportRowError(row=row.number, message=message))
    session.commit()
    errors.sort(key=lambda item: item.row)
    return QuestionImportResult(created=created, skipped=skipped, errors=errors)


def questions_from_csv(session: Session, user: User, raw: bytes, company: Company) -> tuple[list, int, list[ImportRowError]]:
    """Create missing questions and return ids in file order, including ones that already exist."""
    rows, errors = _decoded_rows(raw)
    tag_cache = {tag.name.lower(): tag for tag in session.exec(select(Tag).where(Tag.user_id == user.id)).all()}
    company_cache = {
        item.name.lower(): item for item in session.exec(select(Company).where(Company.user_id == user.id)).all()
    }
    company_cache[company.name.lower()] = company
    known = {
        question.url: question
        for question in session.exec(select(Question).where(Question.user_id == user.id)).all()
    }
    ordered = []
    created = 0
    for row in rows:
        existing = known.get(row.url)
        if existing is not None:
            _link_company(session, existing.id, company.id)
            ordered.append(existing.id)
            continue
        new_tags: list[str] = []
        new_companies: list[str] = []
        try:
            with session.begin_nested():
                question = Question(
                    user_id=user.id,
                    title=row.title,
                    url=row.url,
                    difficulty=row.difficulty,
                    notes=row.notes,
                )
                session.add(question)
                session.flush()
                for name in row.tags:
                    tag = _ensure(session, Tag, user.id, tag_cache, name, new_tags)
                    session.add(QuestionTag(question_id=question.id, tag_id=tag.id))
                names = list(row.companies)
                if company.name.lower() not in {name.lower() for name in names}:
                    names.append(company.name)
                for name in names:
                    linked = _ensure(session, Company, user.id, company_cache, name, new_companies)
                    session.add(QuestionCompany(question_id=question.id, company_id=linked.id))
            known[row.url] = question
            ordered.append(question.id)
            created += 1
        except (AppError, IntegrityError) as exc:
            for key in new_tags:
                tag_cache.pop(key, None)
            for key in new_companies:
                company_cache.pop(key, None)
            message = exc.detail if isinstance(exc, AppError) else "Could not save this row."
            errors.append(ImportRowError(row=row.number, message=message))
    errors.sort(key=lambda item: item.row)
    return ordered, created, errors


def _link_company(session: Session, question_id, company_id) -> None:
    if session.get(QuestionCompany, (question_id, company_id)) is None:
        session.add(QuestionCompany(question_id=question_id, company_id=company_id))
