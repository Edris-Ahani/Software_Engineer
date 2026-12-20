"""
Example 003: Layered Clean Architecture in FastAPI (Domain, Protocol, Service, Router).

Demonstrates:
1. Strict inward dependency rule:
   - Domain layer: pure dataclasses & domain exceptions (zero FastAPI/DB imports).
   - Port layer: `TaskRepository` typing `Protocol` defining persistence contract.
   - Application/Service layer: `TaskService` enforcing business invariants.
   - Infrastructure layer: `InMemoryTaskRepository` implementing the Protocol.
   - Interface/HTTP layer: FastAPI `APIRouter` + DTO schemas + DI wiring.
2. Swapping repositories cleanly in tests via `app.dependency_overrides` without
   modifying service or route code.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field


# =============================================================================
# 1. DOMAIN LAYER (Pure Python — zero framework or database dependencies)
# =============================================================================


@dataclass(frozen=True)
class TaskEntity:
    id: int
    title: str
    completed: bool = False


class TaskDomainError(Exception):
    """Base exception for task domain rule violations."""


class TaskNotFoundError(TaskDomainError):
    """Raised when a task cannot be found."""


class DuplicateTaskTitleError(TaskDomainError):
    """Raised when attempting to create a task with an already active title."""


# =============================================================================
# 2. PORT / REPOSITORY CONTRACT (Dependency Inversion Principle)
# =============================================================================


class TaskRepository(Protocol):
    """Abstract persistence port depended on by TaskService."""

    def list_all(self) -> list[TaskEntity]: ...
    def get_by_id(self, task_id: int) -> TaskEntity | None: ...
    def find_by_title(self, title: str) -> TaskEntity | None: ...
    def create(self, title: str) -> TaskEntity: ...
    def mark_completed(self, task_id: int) -> TaskEntity | None: ...


# =============================================================================
# 3. APPLICATION / SERVICE LAYER (Use cases & business invariants)
# =============================================================================


class TaskService:
    """Orchestrates task use cases depending only on the TaskRepository port."""

    def __init__(self, repository: TaskRepository) -> None:
        self._repository = repository

    def list_tasks(self) -> list[TaskEntity]:
        return self._repository.list_all()

    def create_task(self, title: str) -> TaskEntity:
        normalized = title.strip()
        existing = self._repository.find_by_title(normalized)
        if existing is not None and not existing.completed:
            raise DuplicateTaskTitleError(f"Active task '{normalized}' already exists")
        return self._repository.create(normalized)

    def complete_task(self, task_id: int) -> TaskEntity:
        updated = self._repository.mark_completed(task_id)
        if updated is None:
            raise TaskNotFoundError(f"Task {task_id} not found")
        return updated


# =============================================================================
# 4. INFRASTRUCTURE / ADAPTER LAYER (Concrete storage implementation)
# =============================================================================


class InMemoryTaskRepository:
    """Concrete in-memory adapter satisfying the TaskRepository protocol."""

    def __init__(self) -> None:
        self._storage: dict[int, TaskEntity] = {}
        self._next_id = 1

    def list_all(self) -> list[TaskEntity]:
        return list(self._storage.values())

    def get_by_id(self, task_id: int) -> TaskEntity | None:
        return self._storage.get(task_id)

    def find_by_title(self, title: str) -> TaskEntity | None:
        lower_title = title.lower()
        for task in self._storage.values():
            if task.title.lower() == lower_title:
                return task
        return None

    def create(self, title: str) -> TaskEntity:
        task = TaskEntity(id=self._next_id, title=title, completed=False)
        self._storage[self._next_id] = task
        self._next_id += 1
        return task

    def mark_completed(self, task_id: int) -> TaskEntity | None:
        current = self._storage.get(task_id)
        if current is None:
            return None
        updated = TaskEntity(id=current.id, title=current.title, completed=True)
        self._storage[task_id] = updated
        return updated


# =============================================================================
# 5. INTERFACE / HTTP LAYER (FastAPI DTOs, Router, and DI Wiring)
# =============================================================================


class TaskCreateDTO(BaseModel):
    title: str = Field(min_length=3, max_length=120)


class TaskResponseDTO(BaseModel):
    id: int
    title: str
    completed: bool

    @classmethod
    def from_entity(cls, entity: TaskEntity) -> TaskResponseDTO:
        return cls(id=entity.id, title=entity.title, completed=entity.completed)


DEFAULT_REPO = InMemoryTaskRepository()


def get_task_repository() -> TaskRepository:
    return DEFAULT_REPO


def get_task_service(
    repo: TaskRepository = Depends(get_task_repository),
) -> TaskService:
    return TaskService(repository=repo)


tasks_router = APIRouter(prefix="/tasks", tags=["Tasks"])


@tasks_router.post("", response_model=TaskResponseDTO, status_code=status.HTTP_201_CREATED)
def create_task_endpoint(
    payload: TaskCreateDTO,
    service: TaskService = Depends(get_task_service),
) -> TaskResponseDTO:
    try:
        entity = service.create_task(payload.title)
        return TaskResponseDTO.from_entity(entity)
    except DuplicateTaskTitleError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@tasks_router.get("", response_model=list[TaskResponseDTO])
def list_tasks_endpoint(
    service: TaskService = Depends(get_task_service),
) -> list[TaskResponseDTO]:
    return [TaskResponseDTO.from_entity(e) for e in service.list_tasks()]


@tasks_router.post("/{task_id}/complete", response_model=TaskResponseDTO)
def complete_task_endpoint(
    task_id: int,
    service: TaskService = Depends(get_task_service),
) -> TaskResponseDTO:
    try:
        entity = service.complete_task(task_id)
        return TaskResponseDTO.from_entity(entity)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


app = FastAPI(title="Layered Clean Architecture Demo")
app.include_router(tasks_router, prefix="/api/v1")


if __name__ == "__main__":
    # Inject a fresh isolated repository for testing via dependency_overrides.
    isolated_repo = InMemoryTaskRepository()
    app.dependency_overrides[get_task_repository] = lambda: isolated_repo

    try:
        with TestClient(app) as client:
            r1 = client.post("/api/v1/tasks", json={"title": "Design ASGI middleware"})
            assert r1.status_code == 201
            created = r1.json()
            print("POST /api/v1/tasks ->", created)

            # Duplicate active task rejected by TaskService domain rule (409)
            r_dup = client.post("/api/v1/tasks", json={"title": "design asgi middleware"})
            assert r_dup.status_code == 409

            # Complete the task
            r_done = client.post(f"/api/v1/tasks/{created['id']}/complete")
            assert r_done.status_code == 200
            assert r_done.json()["completed"] is True
            print("POST /api/v1/tasks/{id}/complete ->", r_done.json())

            # Missing task returns 404
            assert client.post("/api/v1/tasks/999/complete").status_code == 404

            # Default repository remained completely untouched thanks to DI override
            assert DEFAULT_REPO.list_all() == []
    finally:
        app.dependency_overrides.clear()

    print("All Clean Architecture assertions passed.")
