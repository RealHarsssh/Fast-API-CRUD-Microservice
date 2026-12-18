"""Reusable dependencies, injected into routes with Depends()."""
import os
import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, status

from .repository import ProductRepository

# One shared repo for the process. Tests override get_repository for isolation.
_repo = ProductRepository()


def get_repository() -> ProductRepository:
    return _repo


RepoDep = Annotated[ProductRepository, Depends(get_repository)]


class Pagination:
    """Class-based dependency: FastAPI reads __init__ params as query params."""

    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100, description="Page size")] = 20,
        offset: Annotated[int, Query(ge=0, description="Items to skip")] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


PaginationDep = Annotated[Pagination, Depends()]


def require_api_key(
    x_api_key: Annotated[str | None, Header(description="API key for write operations")] = None,
) -> None:
    """Guards write routes. Set API_KEY env var; defaults to 'dev-secret' for local use."""
    expected = os.getenv("API_KEY", "dev-secret")
    if x_api_key is None or not secrets.compare_digest(
        x_api_key.encode(), expected.encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-API-Key header",
        )
