"""Repository layer encapsulating all SQLAlchemy persistence queries."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Project, Task, User


class UserRepository:
    """Data-access operations for User entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        return self.db.scalar(stmt)

    def create(self, email: str, full_name: str, password_hash: str) -> User:
        user = User(email=email, full_name=full_name, password_hash=password_hash)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user


class ProjectRepository:
    """Data-access operations for Project entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, project_id: int) -> Project | None:
        return self.db.get(Project, project_id)

    def list_by_owner(
        self, owner_id: int, limit: int, offset: int
    ) -> tuple[list[Project], int]:
        count_stmt = select(func.count()).select_from(Project).where(Project.owner_id == owner_id)
        total = int(self.db.scalar(count_stmt) or 0)

        items_stmt = (
            select(Project)
            .where(Project.owner_id == owner_id)
            .order_by(Project.id.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(items_stmt).all())
        return items, total

    def create(self, owner_id: int, name: str, description: str) -> Project:
        project = Project(owner_id=owner_id, name=name, description=description)
        self.db.add(project)
        self.db.commit()
        self.db.refresh(project)
        return project

    def update(self, project: Project, *, name: str | None, description: str | None) -> Project:
        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        self.db.add(project)
        self.db.commit()
        self.db.refresh(project)
        return project

    def delete(self, project: Project) -> None:
        self.db.delete(project)
        self.db.commit()


class TaskRepository:
    """Data-access operations for Task entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, task_id: int) -> Task | None:
        return self.db.get(Task, task_id)

    def list_by_project(
        self,
        project_id: int,
        *,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Task], int]:
        base_filter = [Task.project_id == project_id]
        if status_filter is not None:
            base_filter.append(Task.status == status_filter)

        count_stmt = select(func.count()).select_from(Task).where(*base_filter)
        total = int(self.db.scalar(count_stmt) or 0)

        items_stmt = (
            select(Task)
            .where(*base_filter)
            .order_by(Task.id.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(items_stmt).all())
        return items, total

    def create(
        self,
        project_id: int,
        title: str,
        description: str,
        status: str,
        priority: str,
    ) -> Task:
        task = Task(
            project_id=project_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def update(
        self,
        task: Task,
        *,
        title: str | None,
        description: str | None,
        status: str | None,
        priority: str | None,
    ) -> Task:
        if title is not None:
            task.title = title
        if description is not None:
            task.description = description
        if status is not None:
            task.status = status
        if priority is not None:
            task.priority = priority
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def delete(self, task: Task) -> None:
        self.db.delete(task)
        self.db.commit()
