"""Project CRUD endpoints scoped to the authenticated owner."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project, User
from app.schemas import (
    PaginatedProjectsResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.security import get_current_user
from app.services import ProjectService

router = APIRouter(prefix="/api/v1/projects", tags=["Projects"])


def get_project_service(db: Session = Depends(get_db)) -> ProjectService:
    return ProjectService(db=db)


@router.get("", response_model=PaginatedProjectsResponse)
def list_projects(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> PaginatedProjectsResponse:
    """List projects owned by the current user with pagination."""
    items, total = service.list_projects(current_user, limit=limit, offset=offset)
    return PaginatedProjectsResponse(
        items=[ProjectResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> Project:
    """Create a new project owned by the current user."""
    return service.create_project(current_user, payload)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> Project:
    """Retrieve a single project owned by the current user."""
    return service.get_project(current_user, project_id)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> Project:
    """Partially update an owned project."""
    return service.update_project(current_user, project_id, payload)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    service: ProjectService = Depends(get_project_service),
) -> Response:
    """Delete an owned project and cascade-delete its tasks."""
    service.delete_project(current_user, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
