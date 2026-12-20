"""
Example 001: SQLAlchemy 2.0 Typed ORM Models, Session Dependency, and Full CRUD API.

Demonstrates:
1. Modern SQLAlchemy 2.0 `DeclarativeBase`, `Mapped`, and `mapped_column` models.
2. In-memory SQLite engine configured with `StaticPool` and `check_same_thread=False`
   so FastAPI worker threads share the same in-memory database safely.
3. Request-scoped `yield` database session dependency with automatic cleanup.
4. Full CRUD endpoints (Create, Read list, Read by ID, Update, Delete) with
   Pydantic v2 `ConfigDict(from_attributes=True)` response schemas.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class ProductModel(Base):
    """ORM entity representing a catalog product."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


# Configure synchronous SQLite in-memory engine with StaticPool for multi-threaded tests.
engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base.metadata.create_all(bind=engine)


class ProductCreate(BaseModel):
    """Request schema for creating a new product."""

    sku: str = Field(min_length=3, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    price_cents: int = Field(gt=0)
    stock: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    """Partial update schema for an existing product."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    price_cents: int | None = Field(default=None, gt=0)
    stock: int | None = Field(default=None, ge=0)


class ProductRead(BaseModel):
    """Response schema serialized directly from ProductModel ORM objects."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    price_cents: int
    stock: int
    created_at: datetime


def get_db() -> Iterator[Session]:
    """Yield a request-scoped SQLAlchemy session and always close it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="SQLAlchemy 2.0 CRUD API Demo")


@app.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)) -> ProductModel:
    """Create a product while enforcing unique SKU constraints cleanly."""
    existing = db.scalar(select(ProductModel).where(ProductModel.sku == payload.sku))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"SKU '{payload.sku}' already exists",
        )

    product = ProductModel(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.get("/products", response_model=list[ProductRead])
def list_products(
    offset: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
) -> list[ProductModel]:
    """List products using SQLAlchemy 2.0 `select()` with deterministic ordering."""
    stmt = select(ProductModel).order_by(ProductModel.id).offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


@app.get("/products/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Session = Depends(get_db)) -> ProductModel:
    """Fetch a single product by primary key."""
    product = db.get(ProductModel, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@app.patch("/products/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
) -> ProductModel:
    """Apply partial updates to an existing product."""
    product = db.get(ProductModel, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    for field_name, field_value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field_name, field_value)

    db.commit()
    db.refresh(product)
    return product


@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete a product by primary key."""
    product = db.get(ProductModel, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    db.delete(product)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


if __name__ == "__main__":
    with TestClient(app) as client:
        # 1. Create two products
        r1 = client.post(
            "/products",
            json={"sku": "KB-001", "name": "Mechanical Keyboard", "price_cents": 12900, "stock": 15},
        )
        assert r1.status_code == 201
        kb = r1.json()
        print("POST /products ->", kb)

        r_dup = client.post(
            "/products",
            json={"sku": "KB-001", "name": "Duplicate Keyboard", "price_cents": 9900, "stock": 1},
        )
        assert r_dup.status_code == 409

        # 2. List products
        r_list = client.get("/products")
        assert r_list.status_code == 200
        assert len(r_list.json()) == 1

        # 3. Partial update (PATCH)
        r_patch = client.patch(f"/products/{kb['id']}", json={"price_cents": 11500, "stock": 12})
        assert r_patch.status_code == 200
        updated = r_patch.json()
        print("PATCH /products/{id} ->", updated)
        assert updated["price_cents"] == 11500
        assert updated["stock"] == 12

        # 4. Delete and verify 404 afterward
        r_del = client.delete(f"/products/{kb['id']}")
        assert r_del.status_code == 204

        r_missing = client.get(f"/products/{kb['id']}")
        assert r_missing.status_code == 404

    print("All SQLAlchemy 2.0 CRUD assertions passed.")
