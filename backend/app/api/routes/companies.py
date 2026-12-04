from uuid import UUID

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import Company, User
from app.schemas import (
    CompanyCreate,
    CompanyRead,
    CompanyUpdate,
    RoadmapImportResult,
    RoadmapRead,
    RoadmapReplace,
    RoadmapScheduleWrite,
)
from app.services.errors import AppError
from app.services.imports import read_bounded
from app.services.roadmaps import get_roadmap, import_csv, replace_roadmap, set_schedule

router = APIRouter(prefix="/companies", tags=["companies"])


def _read(company: Company) -> CompanyRead:
    return CompanyRead(id=company.id, name=company.name)


@router.get("", response_model=list[CompanyRead])
def list_companies(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[CompanyRead]:
    companies = session.exec(select(Company).where(Company.user_id == user.id).order_by(Company.name)).all()
    return [_read(company) for company in companies]


@router.post("", response_model=CompanyRead, status_code=201)
def create_company(
    body: CompanyCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CompanyRead:
    name = body.name.strip()
    if not name:
        raise AppError("Company name is required.", status_code=422)
    existing = session.exec(select(Company).where(Company.user_id == user.id)).all()
    for company in existing:
        if company.name.lower() == name.lower():
            raise AppError("That company already exists.", status_code=409)
    company = Company(user_id=user.id, name=name)
    session.add(company)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError("That company already exists.", status_code=409) from exc
    session.refresh(company)
    return _read(company)


@router.patch("/{company_id}", response_model=CompanyRead)
def update_company(
    company_id: UUID,
    body: CompanyUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CompanyRead:
    company = session.get(Company, company_id)
    if company is None or company.user_id != user.id:
        raise AppError("Company not found.", status_code=404)
    company.name = body.name.strip()
    session.add(company)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError("That company already exists.", status_code=409) from exc
    session.refresh(company)
    return _read(company)


@router.delete("/{company_id}", status_code=204)
def delete_company(
    company_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    company = session.get(Company, company_id)
    if company is None or company.user_id != user.id:
        raise AppError("Company not found.", status_code=404)
    session.delete(company)
    session.commit()
    return Response(status_code=204)


@router.get("/{company_id}/roadmap", response_model=RoadmapRead)
def read_roadmap(
    company_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoadmapRead:
    return get_roadmap(session, user, company_id)


@router.put("/{company_id}/roadmap", response_model=RoadmapRead)
def put_roadmap(
    company_id: UUID,
    body: RoadmapReplace,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoadmapRead:
    return replace_roadmap(session, user, company_id, body.question_ids)


@router.put("/{company_id}/roadmap/schedule", response_model=RoadmapRead)
def put_schedule(
    company_id: UUID,
    body: RoadmapScheduleWrite,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoadmapRead:
    return set_schedule(
        session,
        user,
        company_id,
        body.duration_days,
        body.revision_count,
        restart=body.restart,
    )


@router.post("/{company_id}/roadmap/import", response_model=RoadmapImportResult)
def post_roadmap_import(
    company_id: UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> RoadmapImportResult:
    return import_csv(session, user, company_id, read_bounded(file.file))
