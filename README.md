# Product Catalog Service (FastAPI)

## Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc:      http://127.0.0.1:8000/redoc
- OpenAPI:    http://127.0.0.1:8000/openapi.json

Write routes need header `X-API-Key: dev-secret` (override with `API_KEY` env var).

## Test
```bash
pytest -q
```

## Endpoints (`/api/v1`)
| Method | Path | Notes |
|---|---|---|
| GET | /products | filters: category, min_price, max_price, q, in_stock; pagination: limit, offset |
| GET | /products/{id} | UUID path param |
| GET | /products/sku/{sku} | SKU pattern `AAA-0000` |
| POST | /products | 201, 409 on duplicate SKU |
| PUT | /products/{id} | full replace |
| PATCH | /products/{id} | partial; at least one field |
| DELETE | /products/{id} | 204 |

## Layout
- `app/schemas.py` – Pydantic models and constrained types
- `app/repository.py` – in-memory data layer (swap for a DB later)
- `app/dependencies.py` – DI: repository, pagination, API-key auth
- `app/routers/products.py` – route handlers
- `app/main.py` – app, metadata, router wiring
