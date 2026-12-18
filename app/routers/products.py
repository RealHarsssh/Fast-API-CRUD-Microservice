from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status

from ..dependencies import PaginationDep, RepoDep, require_api_key
from ..repository import DuplicateSkuError
from ..schemas import (
    SKU_PATTERN,
    Category,
    ErrorDetail,
    ProductCreate,
    ProductPage,
    ProductRead,
    ProductUpdate,
)

router = APIRouter(prefix="/products", tags=["products"])

NOT_FOUND = {404: {"model": ErrorDetail, "description": "Product not found"}}
CONFLICT = {409: {"model": ErrorDetail, "description": "SKU already exists"}}
UNAUTH = {401: {"model": ErrorDetail, "description": "Bad or missing API key"}}

ProductId = Annotated[UUID, Path(description="Product UUID")]


def _not_found(product_id: UUID | str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Product '{product_id}' not found")


# ---------------- READ ----------------
@router.get("", response_model=ProductPage, summary="List products (filter + paginate)")
def list_products(
    repo: RepoDep,
    pagination: PaginationDep,
    category: Annotated[Category | None, Query(description="Filter by category")] = None,
    min_price: Annotated[float | None, Query(ge=0)] = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=50, description="Name search")] = None,
    in_stock: Annotated[bool | None, Query(description="Only in-stock / out-of-stock")] = None,
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "min_price cannot be greater than max_price")
    items = repo.list(
        category=category, min_price=min_price, max_price=max_price, q=q, in_stock=in_stock
    )
    page = items[pagination.offset : pagination.offset + pagination.limit]
    return ProductPage(
        items=page, total=len(items), limit=pagination.limit, offset=pagination.offset
    )


@router.get(
    "/sku/{sku}",
    response_model=ProductRead,
    responses=NOT_FOUND,
    summary="Get a product by SKU",
)
def get_product_by_sku(
    sku: Annotated[str, Path(pattern=SKU_PATTERN, examples=["ELE-0042"])],
    repo: RepoDep,
):
    product = repo.get_by_sku(sku)
    if product is None:
        raise _not_found(sku)
    return product


@router.get(
    "/{product_id}",
    response_model=ProductRead,
    responses=NOT_FOUND,
    summary="Get a product by ID",
)
def get_product(product_id: ProductId, repo: RepoDep):
    product = repo.get(product_id)
    if product is None:
        raise _not_found(product_id)
    return product


# ---------------- WRITE (API-key protected) ----------------
@router.post(
    "",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
    responses={**CONFLICT, **UNAUTH},
    dependencies=[Depends(require_api_key)],
    summary="Create a product",
)
def create_product(payload: ProductCreate, repo: RepoDep):
    try:
        return repo.create(payload)
    except DuplicateSkuError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))


@router.put(
    "/{product_id}",
    response_model=ProductRead,
    responses={**NOT_FOUND, **CONFLICT, **UNAUTH},
    dependencies=[Depends(require_api_key)],
    summary="Replace a product (all fields required)",
)
def replace_product(product_id: ProductId, payload: ProductCreate, repo: RepoDep):
    try:
        product = repo.replace(product_id, payload)
    except DuplicateSkuError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    if product is None:
        raise _not_found(product_id)
    return product


@router.patch(
    "/{product_id}",
    response_model=ProductRead,
    responses={**NOT_FOUND, **CONFLICT, **UNAUTH},
    dependencies=[Depends(require_api_key)],
    summary="Partially update a product",
)
def patch_product(product_id: ProductId, payload: ProductUpdate, repo: RepoDep):
    try:
        product = repo.patch(product_id, payload)
    except DuplicateSkuError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    if product is None:
        raise _not_found(product_id)
    return product


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**NOT_FOUND, **UNAUTH},
    dependencies=[Depends(require_api_key)],
    summary="Delete a product",
)
def delete_product(product_id: ProductId, repo: RepoDep):
    if not repo.delete(product_id):
        raise _not_found(product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
