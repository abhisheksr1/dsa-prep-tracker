from fastapi import APIRouter, Depends, Response
from sqlmodel import Session, select

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import Tag, User
from app.schemas import TagCreate, TagRead
from app.services.errors import AppError
from sqlalchemy.exc import IntegrityError
from uuid import UUID

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagRead])
def list_tags(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> list[TagRead]:
    tags = session.exec(select(Tag).where(Tag.user_id == user.id).order_by(Tag.name)).all()
    return [TagRead(id=tag.id, name=tag.name) for tag in tags]


@router.post("", response_model=TagRead, status_code=201)
def create_tag(
    body: TagCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> TagRead:
    name = body.name.strip()
    if not name:
        raise AppError("Tag name is required.", status_code=422)
    existing = session.exec(select(Tag).where(Tag.user_id == user.id)).all()
    for tag in existing:
        if tag.name.lower() == name.lower():
            raise AppError("That tag already exists.", status_code=409)
    tag = Tag(user_id=user.id, name=name)
    session.add(tag)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError("That tag already exists.", status_code=409) from exc
    session.refresh(tag)
    return TagRead(id=tag.id, name=tag.name)


@router.delete("/{tag_id}", status_code=204)
def delete_tag(
    tag_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    tag = session.get(Tag, tag_id)
    if tag is None or tag.user_id != user.id:
        raise AppError("Tag not found.", status_code=404)
    session.delete(tag)
    session.commit()
    return Response(status_code=204)
