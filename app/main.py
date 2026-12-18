from fastapi import FastAPI

from .routers import products

app = FastAPI(
    title="Product Catalog Service",
    version="1.0.0",
    description=(
        "A small CRUD microservice demonstrating routing, Path/Query validation, "
        "strict Pydantic models, dependency injection and auto-generated OpenAPI docs.\n\n"
        "Write endpoints require an `X-API-Key` header (default `dev-secret`). "
        "In Swagger UI, fill the `x-api-key` field on each write call."
    ),
    openapi_tags=[{"name": "products", "description": "Product CRUD operations"},
                  {"name": "meta", "description": "Service health"}],
)

app.include_router(products.router, prefix="/api/v1")


@app.get("/health", tags=["meta"], summary="Liveness probe")
def health() -> dict[str, str]:
    return {"status": "ok"}
