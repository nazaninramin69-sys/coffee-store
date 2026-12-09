from tests.test_cart_checkout_api import setup_customer, SECRET
from app.security.tokens import create_access_token
from app.core.config import Settings


def test_customer_address_crud_and_default(client, db_session):
    user, address, _, _, _, headers = setup_customer(db_session)
    admin = {"Authorization": "Bearer " + create_access_token(1, Settings(jwt_secret_key=SECRET))}
    body = {"title": "Office", "recipient_name": "Test Customer", "phone": "۰۹۱۲۳۴۵۶۷۸۹",
            "city": "Tehran", "province": "Tehran", "address_line": "Example street 10",
            "postal_code": "۱۲۳۴۵۶۷۸۹۰", "is_default": True}
    assert client.get("/api/v1/addresses").status_code == 401
    assert client.post("/api/v1/addresses", headers=headers, json={**body, "postal_code": "abc"}).status_code == 422
    created = client.post("/api/v1/addresses", headers=headers, json=body)
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["phone"] == "+989123456789"
    assert item["postal_code"] == "1234567890"
    items = client.get("/api/v1/addresses", headers=headers).json()
    assert sum(row["is_default"] for row in items) == 1
    assert items[0]["id"] == item["id"]
    url = f"/api/v1/addresses/{item['id']}"
    assert client.put(url, headers=admin, json=body).status_code == 404
    assert client.delete(url, headers=admin).status_code == 404
    assert client.put(url, headers=headers, json={**body, "title": "Updated"}).json()["title"] == "Updated"
    assert client.delete(url, headers=headers).status_code == 204
    assert len(client.get("/api/v1/addresses", headers=headers).json()) == 1
