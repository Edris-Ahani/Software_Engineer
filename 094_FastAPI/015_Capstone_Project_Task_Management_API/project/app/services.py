"""Service layer enforcing authentication, authorization, and business rules."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import AppSettings
from app.exceptions import (
    AuthenticationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.models import Project, Task, User
from app.repositories import ProjectRepository, TaskRepository, UserRepository
from app.schemas import (
    ProjectCreateRequest,
    ProjectUpdateRequest,
    TaskCreateRequest,
    TaskUpdateRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
)
from app.security import create_access_token, hash_password, verify_password


class AuthService:
    """User registration and credential verification workflows."""

    def __init__(self, db: Session, settings: AppSettings) -> None:
        self.users = UserRepository(db)
        self.settings = settings

    def register(self, payload: UserRegisterRequest) -> User:
        existing = self.users.get_by_email(payload.email)
        if existing is not None:
            raise ConflictError(f"Email '{payload.email}' is already registered.")
        password_hash = hash_password(payload.password)
        return self.users.create(
            email=payload.email,
            full_name=payload.full_name,
            password_hash=password_hash,
        )

    def login(self, payload: UserLoginRequest) -> TokenResponse:
        user = self.users.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        token, ttl_seconds = create_access_token(
            user_id=user.id,
            email=user.email,
            settings=self.settings,
        )
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in_seconds=ttl_seconds,
        )


class ProjectService:
    """Project lifecycle management with strict per-user ownership isolation."""

    def __init__(self, db: Session) -> None:
        self.projects = ProjectRepository(db)

    def _get_owned_project(self, project_id: int, actor: User) -> Project:
        project = self.projects.get_by_id(project_id)
        if project is None:
            raise NotFoundError(f"Project {project_id} was not found.")
        if project.owner_id != actor.id:
            raise ForbiddenError("You do not have permission to access this project.")
        return project

    def list_projects(
        self, actor: User, *, limit: int, offset: int
    ) -> tuple[list[Project], int]:
        return self.projects.list_by_owner(actor.id, limit=limit, offset=offset)

    def create_project(self, actor: User, payload: ProjectCreateRequest) -> Project:
        return self.projects.create(
            owner_id=actor.id,
            name=payload.name.strip(),
            description=payload.description.strip(),
        )

    def get_project(self, actor: User, project_id: int) -> Project:
        return self._get_owned_project(project_id, actor)

    def update_project(
        self, actor: User, project_id: int, payload: ProjectUpdateRequest
    ) -> Project:
        project = self._get_owned_project(project_id, actor)
        return self.projects.update(
            project,
            name=payload.name.strip() if payload.name is not None else None,
            description=payload.description.strip() if payload.description is not None else None,
        )

    def delete_project(self, actor: User, project_id: int) -> None:
        project = self._get_owned_project(project_id, actor)
        self.projects.delete(project)


class TaskService:
    """Task CRUD workflows enforcing parent project ownership."""

    def __init__(self, db: Session) -> None:
        self.projects = ProjectRepository(db)
        self.tasks = TaskRepository(db)

    def _require_owned_project(self, project_id: int, actor: User) -> Project:
        project = self.projects.get_by_id(project_id)
        if project is None:
            raise NotFoundError(f"Project {project_id} was not found.")
        if project.owner_id != actor.id:
            raise ForbiddenError("You do not have permission to access tasks in this project.")
        return project

    def _require_owned_task(self, project_id: int, task_id: int, actor: User) -> Task:
        self._require_owned_project(project_id, actor)
        task = self.tasks.get_by_id(task_id)
        if task is None or task.project_id != project_id:
            raise NotFoundError(f"Task {task_id} was not found in project {project_id}.")
        return task

    def list_tasks(
        self,
        actor: User,
        project_id: int,
        *,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Task], int]:
        self._require_owned_project(project_id, actor)
        return self.tasks.list_by_project(
            project_id,
            status_filter=status_filter,
            limit=limit,
            offset=offset,
        )

    def create_task(
        self, actor: User, project_id: int, payload: TaskCreateRequest
    ) -> Task:
        self._require_owned_project(project_id, actor)
        return self.tasks.create(
            project_id=project_id,
            title=payload.title.strip(),
            description=payload.description.strip(),
            status=payload.status,
            priority=payload.priority,
        )

    def get_task(self, actor: User, project_id: int, task_id: int) -> Task:
        return self._require_owned_task(project_id, task_id, actor)

    def update_task(
        self,
        actor: User,
        project_id: int,
        task_id: int,
        payload: TaskUpdateRequest,
    ) -> Task:
        task = self._require_owned_task(project_id, task_id, actor)
        return self.tasks.update(
            task,
            title=payload.title.strip() if payload.title is not None else None,
            description=payload.description.strip() if payload.description is not None else None,
            status=payload.status,
            priority=payload.priority,
        )

    def delete_task(self, actor: User, project_id: int, task_id: int) -> None:
        task = self._require_owned_task(project_id, task_id, actor)
        self.tasks.delete(task)
