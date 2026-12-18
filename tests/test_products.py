import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_repository
from app.main import app
from app.repository import ProductRepository

H = {"X-API-Key": "dev-secret"}
URL = "/api/v1/products"

VALID = {
    "name": "Mechanical Keyboard",
    "sku": "ELE-0042",
    "price": 89.99,
    "stock": 25,
    "category": "electronics",
    "tags": ["Keyboard", "usb"],
}


@pytest.fixture
def client():
    repo = ProductRepository()  # fresh, isolated store per test
    app.dependency_overrides[get_repository] = lambda: repo
    yield TestClient(app)
    app.dependency_overrides.clear()


def create(client, **over):
    return client.post(URL, json={**VALID, **over}, headers=H)


def test_create_and_get(client):
    r = create(client)
    assert r.status_code == 201
    body = r.json()
    assert body["tags"] == ["keyboard", "usb"]  # normalised
    assert client.get(f"{URL}/{body['id']}").json()["sku"] == "ELE-0042"
    assert client.get(f"{URL}/sku/ELE-0042").status_code == 200


def test_requires_api_key(client):
    assert client.post(URL, json=VALID).status_code == 401
    assert client.post(URL, json=VALID, headers={"X-API-Key": "nope"}).status_code == 401


@pytest.mark.parametrize(
    "over",
    [
        {"price": "19.99"},          # string, strict rejects
        {"price": -5},
        {"price": 1.999},            # >2 decimals
        {"stock": 1.5},
        {"stock": -1},
        {"sku": "bad-sku"},
        {"name": "x"},
        {"category": "weapons"},
        {"tags": ["a", "A"]},        # duplicate after normalising
        {"unknown_field": 1},        # extra forbidden
    ],
)
def test_invalid_payloads_422(client, over):
    assert create(client, **over).status_code == 422


def test_duplicate_sku_409(client):
    create(client)
    assert create(client).status_code == 409


def test_list_filters_and_pagination(client):
    for i in range(5):
        create(client, sku=f"ELE-000{i}", price=10 * (i + 1), name=f"Item {i}")
    create(client, sku="BOK-0001", category="books", name="Python Book", stock=0)
    page = client.get(URL, params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 6 and len(page["items"]) == 2
    assert client.get(URL, params={"category": "books"}).json()["total"] == 1
    assert client.get(URL, params={"min_price": 20, "max_price": 40}).json()["total"] == 3
    assert client.get(URL, params={"in_stock": False}).json()["total"] == 1
    assert client.get(URL, params={"q": "python"}).json()["total"] == 1


def test_bad_query_params_422(client):
    assert client.get(URL, params={"limit": 0}).status_code == 422
    assert client.get(URL, params={"limit": 1000}).status_code == 422
    assert client.get(URL, params={"category": "nope"}).status_code == 422
    assert client.get(URL, params={"min_price": 50, "max_price": 10}).status_code == 422


def test_bad_path_params(client):
    assert client.get(f"{URL}/not-a-uuid").status_code == 422
    assert client.get(f"{URL}/sku/lowercase-1").status_code == 422
    assert client.get(f"{URL}/00000000-0000-0000-0000-000000000000").status_code == 404


def test_patch(client):
    pid = create(client).json()["id"]
    r = client.patch(f"{URL}/{pid}", json={"price": 79.5}, headers=H)
    assert r.status_code == 200 and r.json()["price"] == 79.5
    assert r.json()["name"] == VALID["name"]  # untouched
    assert client.patch(f"{URL}/{pid}", json={}, headers=H).status_code == 422
    assert client.patch(f"{URL}/{pid}", json={"name": None}, headers=H).status_code == 422
    assert client.patch(f"{URL}/{pid}", json={"description": None}, headers=H).status_code == 200


def test_patch_sku_conflict(client):
    create(client)
    other = create(client, sku="ELE-0099").json()["id"]
    assert client.patch(f"{URL}/{other}", json={"sku": "ELE-0042"}, headers=H).status_code == 409


def test_put_replaces(client):
    pid = create(client).json()["id"]
    r = client.put(f"{URL}/{pid}", json={**VALID, "name": "New Name", "stock": 1}, headers=H)
    assert r.status_code == 200 and r.json()["name"] == "New Name"
    assert client.put(f"{URL}/{pid}", json={"name": "only"}, headers=H).status_code == 422


def test_delete(client):
    pid = create(client).json()["id"]
    assert client.delete(f"{URL}/{pid}", headers=H).status_code == 204
    assert client.get(f"{URL}/{pid}").status_code == 404
    assert client.delete(f"{URL}/{pid}", headers=H).status_code == 404


def test_openapi_and_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    spec = client.get("/openapi.json").json()
    assert "/api/v1/products/{product_id}" in spec["paths"]
