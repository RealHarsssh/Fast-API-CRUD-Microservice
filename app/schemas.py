"""Pydantic models = the API contract (validation + OpenAPI docs)."""
from datetime import datetime
from enum import Enum
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

# ---------- Reusable constrained types ----------
SKU_PATTERN = r"^[A-Z]{3}-\d{4}$"  # e.g. ELE-0042

SKU = Annotated[str, StringConstraints(pattern=SKU_PATTERN)]
Name = Annotated[str, StringConstraints(min_length=2, max_length=100)]


def _check_price(v: float) -> float:
    if round(v, 2) != v:
        raise ValueError("price must have at most 2 decimal places")
    return v


# strict=True -> "19.99" (a string) is rejected; only real JSON numbers pass.
Price = Annotated[
    float, Field(gt=0, le=1_000_000, strict=True), AfterValidator(_check_price)
]
Stock = Annotated[int, Field(ge=0, le=1_000_000, strict=True)]


def _clean_tags(tags: list[str]) -> list[str]:
    cleaned = [t.strip().lower() for t in tags]
    if any(not (1 <= len(t) <= 30) for t in cleaned):
        raise ValueError("each tag must be 1-30 characters")
    if len(set(cleaned)) != len(cleaned):
        raise ValueError("tags must be unique")
    return cleaned


Tags = Annotated[list[str], Field(max_length=10), AfterValidator(_clean_tags)]


class Category(str, Enum):
    electronics = "electronics"
    books = "books"
    clothing = "clothing"
    home = "home"
    toys = "toys"


# ---------- Request models ----------
class ProductCreate(BaseModel):
    """Body for POST (create) and PUT (full replace)."""

    # extra="forbid": unknown fields -> 422 instead of being silently ignored.
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "examples": [
                {
                    "name": "Mechanical Keyboard",
                    "sku": "ELE-0042",
                    "price": 89.99,
                    "stock": 25,
                    "category": "electronics",
                    "tags": ["keyboard", "usb"],
                    "description": "Hot-swappable 75% layout.",
                }
            ]
        },
    )

    name: Name
    sku: SKU
    price: Price
    stock: Stock = 0
    category: Category
    tags: Tags = Field(default_factory=list)
    description: Annotated[str, StringConstraints(max_length=500)] | None = None


class ProductUpdate(BaseModel):
    """Body for PATCH. Every field optional, but at least one must be sent."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Defaulting to None (not `X | None`) means an *explicit* null is rejected,
    # while omitting the field is fine. Only `description` may be nulled.
    name: Name = None  # type: ignore[assignment]
    sku: SKU = None  # type: ignore[assignment]
    price: Price = None  # type: ignore[assignment]
    stock: Stock = None  # type: ignore[assignment]
    category: Category = None  # type: ignore[assignment]
    tags: Tags = None  # type: ignore[assignment]
    description: Annotated[str, StringConstraints(max_length=500)] | None = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "ProductUpdate":
        if not self.model_fields_set:
            raise ValueError("provide at least one field to update")
        return self


# ---------- Response models ----------
class ProductRead(BaseModel):
    id: UUID
    name: str
    sku: str
    price: float
    stock: int
    category: Category
    tags: list[str]
    description: str | None
    created_at: datetime
    updated_at: datetime


class ProductPage(BaseModel):
    items: list[ProductRead]
    total: int
    limit: int
    offset: int


class ErrorDetail(BaseModel):
    detail: str
