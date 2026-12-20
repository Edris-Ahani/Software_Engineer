"""Task CRUD endpoints nested under a parent project."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Task, User
from app.schemas import (
    PaginatedTasksResponse,
    TaskCreateRequest,
    TaskResponse,
    TaskStatus,
    TaskUpdateRequest,
)
from app.security import get_current_user
from app.services import TaskService

router = APIRouter(prefix="/api/v1/projects/{project_id}/tasks", tags=["Tasks"])


def get_task_service(db: Session = Depends(get_db)) -> TaskService:
    return TaskService(db=db)


@router.get("", response_model=PaginatedTasksResponse)
def list_tasks(
    project_id: int,
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
) -> PaginatedTasksResponse:
    """List tasks inside an owned project with optional status filter and pagination."""
    items, total = service.list_tasks(
        current_user,
        project_id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedTasksResponse(
        items=[TaskResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: int,
    payload: TaskCreateRequest,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
) -> Task:
    """Create a task inside an owned project."""
    return service.create_task(current_user, project_id, payload)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    project_id: int,
    task_id: int,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
) -> Task:
    """Retrieve a single task inside an owned project."""
    return service.get_task(current_user, project_id, task_id)


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    project_id: int,
    task_id: int,
    payload: TaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
) -> Task:
    """Partially update a task inside an owned project."""
    return service.update_task(current_user, project_id, task_id, payload)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    project_id: int,
    task_id: int,
    current_user: User = Depends(get_current_user),
    service: TaskService = Depends(get_task_service),
) -> Response:
    """Delete a task inside an owned project."""
    service.delete_task(current_user, project_id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
