"""In-memory data layer. Swap for SQLAlchemy/Postgres later without touching routes."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from .schemas import Category, ProductCreate, ProductRead, ProductUpdate


class DuplicateSkuError(Exception):
    def __init__(self, sku: str):
        super().__init__(f"SKU '{sku}' already exists")
        self.sku = sku


class ProductRepository:
    def __init__(self) -> None:
        self._items: dict[UUID, ProductRead] = {}

    # -- helpers
    def _sku_taken(self, sku: str, exclude: UUID | None = None) -> bool:
        return any(p.sku == sku and p.id != exclude for p in self._items.values())

    # -- CRUD
    def create(self, data: ProductCreate) -> ProductRead:
        if self._sku_taken(data.sku):
            raise DuplicateSkuError(data.sku)
        now = datetime.now(timezone.utc)
        product = ProductRead(id=uuid4(), created_at=now, updated_at=now, **data.model_dump())
        self._items[product.id] = product
        return product

    def get(self, product_id: UUID) -> ProductRead | None:
        return self._items.get(product_id)

    def get_by_sku(self, sku: str) -> ProductRead | None:
        return next((p for p in self._items.values() if p.sku == sku), None)

    def list(
        self,
        *,
        category: Category | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        q: str | None = None,
        in_stock: bool | None = None,
    ) -> list[ProductRead]:
        results = sorted(self._items.values(), key=lambda p: p.created_at)
        if category is not None:
            results = [p for p in results if p.category == category]
        if min_price is not None:
            results = [p for p in results if p.price >= min_price]
        if max_price is not None:
            results = [p for p in results if p.price <= max_price]
        if q:
            needle = q.lower()
            results = [p for p in results if needle in p.name.lower()]
        if in_stock is not None:
            results = [p for p in results if (p.stock > 0) == in_stock]
        return results

    def replace(self, product_id: UUID, data: ProductCreate) -> ProductRead | None:
        existing = self._items.get(product_id)
        if existing is None:
            return None
        if self._sku_taken(data.sku, exclude=product_id):
            raise DuplicateSkuError(data.sku)
        updated = existing.model_copy(
            update={**data.model_dump(), "updated_at": datetime.now(timezone.utc)}
        )
        self._items[product_id] = updated
        return updated

    def patch(self, product_id: UUID, data: ProductUpdate) -> ProductRead | None:
        existing = self._items.get(product_id)
        if existing is None:
            return None
        changes = data.model_dump(exclude_unset=True)  # only fields the client sent
        if "sku" in changes and self._sku_taken(changes["sku"], exclude=product_id):
            raise DuplicateSkuError(changes["sku"])
        updated = existing.model_copy(
            update={**changes, "updated_at": datetime.now(timezone.utc)}
        )
        self._items[product_id] = updated
        return updated

    def delete(self, product_id: UUID) -> bool:
        return self._items.pop(product_id, None) is not None
