"""
Example 003: Relationships and Preventing the N+1 Query Problem with selectinload.

Demonstrates:
1. Defining a One-to-Many `Author -> Book` relationship in SQLAlchemy 2.0.
2. Measuring exact SQL statement counts using SQLAlchemy's `before_cursor_execute`
   engine event listener.
3. Proving that lazy loading executes N + 1 queries (1 for authors + N per author),
   whereas `options(selectinload(AuthorModel.books))` executes only 2 queries total.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ForeignKey, Integer, String, create_engine, event, select
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    selectinload,
    sessionmaker,
)
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Declarative base for publishing models."""


class AuthorModel(Base):
    """One author with many books."""

    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    books: Mapped[list[BookModel]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan",
    )


class BookModel(Base):
    """Book belonging to a single author."""

    __tablename__ = "books"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"), nullable=False, index=True)
    author: Mapped[AuthorModel] = relationship(back_populates="books")


engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base.metadata.create_all(bind=engine)


def seed_sample_data() -> None:
    """Populate 5 authors with 2 books each so N+1 overhead is unmistakable."""
    with SessionLocal() as db:
        if db.scalar(select(AuthorModel.id).limit(1)) is not None:
            return
        for idx in range(1, 6):
            author = AuthorModel(
                name=f"Author {idx}",
                books=[
                    BookModel(title=f"Architecture Vol {idx}.1"),
                    BookModel(title=f"Systems Design Vol {idx}.2"),
                ],
            )
            db.add(author)
        db.commit()


seed_sample_data()


@contextmanager
def count_sql_queries() -> Iterator[list[str]]:
    """Context manager recording every SQL statement executed on `engine`."""
    executed_statements: list[str] = []

    def before_cursor_execute(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        executed_statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield executed_statements
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)


class BookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str


class AuthorWithBooksRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    books: list[BookRead]


class AuthorsQueryReport(BaseModel):
    strategy: str
    sql_query_count: int
    author_count: int
    authors: list[AuthorWithBooksRead]


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="SQLAlchemy Relationships and N+1 Prevention Demo")


@app.get("/authors/lazy", response_model=AuthorsQueryReport)
def list_authors_lazy(db: Session = Depends(get_db)) -> AuthorsQueryReport:
    """Anti-pattern: Triggers 1 SELECT for authors + N SELECTs for each author's books."""
    with count_sql_queries() as queries:
        authors = list(db.scalars(select(AuthorModel).order_by(AuthorModel.id)).all())
        serialized = [AuthorWithBooksRead.model_validate(a) for a in authors]

    return AuthorsQueryReport(
        strategy="lazy_n_plus_1",
        sql_query_count=len(queries),
        author_count=len(serialized),
        authors=serialized,
    )


@app.get("/authors/eager", response_model=AuthorsQueryReport)
def list_authors_eager(db: Session = Depends(get_db)) -> AuthorsQueryReport:
    """Best practice: Uses `selectinload` to fetch all authors and books in 2 queries."""
    with count_sql_queries() as queries:
        stmt = (
            select(AuthorModel)
            .options(selectinload(AuthorModel.books))
            .order_by(AuthorModel.id)
        )
        authors = list(db.scalars(stmt).all())
        serialized = [AuthorWithBooksRead.model_validate(a) for a in authors]

    return AuthorsQueryReport(
        strategy="eager_selectinload",
        sql_query_count=len(queries),
        author_count=len(serialized),
        authors=serialized,
    )


if __name__ == "__main__":
    with TestClient(app) as client:
        lazy_resp = client.get("/authors/lazy")
        assert lazy_resp.status_code == 200
        lazy_data = lazy_resp.json()
        print(
            f"Lazy strategy  -> authors={lazy_data['author_count']}, "
            f"sql_query_count={lazy_data['sql_query_count']}"
        )

        eager_resp = client.get("/authors/eager")
        assert eager_resp.status_code == 200
        eager_data = eager_resp.json()
        print(
            f"Eager strategy -> authors={eager_data['author_count']}, "
            f"sql_query_count={eager_data['sql_query_count']}"
        )

        # 5 authors -> lazy issues 1 + 5 = 6 queries; selectinload issues only 2!
        assert lazy_data["author_count"] == 5
        assert lazy_data["sql_query_count"] == 6
        assert eager_data["author_count"] == 5
        assert eager_data["sql_query_count"] == 2
        assert lazy_data["authors"] == eager_data["authors"]

    print("All N+1 detection and selectinload assertions passed.")
