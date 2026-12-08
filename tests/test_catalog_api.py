from app.models import Category, Inventory, Product, ProductVariant, Warehouse


def seed_catalog(db):
    category = Category(name="Single Origin", slug="single-origin")
    product = Product(
        name="Ethiopia Yirgacheffe",
        slug="ethiopia-yirgacheffe",
        origin_country="Ethiopia",
        origin_region="Yirgacheffe",
        processing="Washed",
        description="Floral specialty coffee.",
    )
    variant = ProductVariant(
        sku="ETH-YIR-250-ESP",
        weight_grams=250,
        grind_type="espresso",
        price_toman=450000,
        product=product,
    )
    warehouse = Warehouse(code="MAIN", name="Main Warehouse")
    variant.inventories.append(Inventory(warehouse=warehouse, on_hand=12, reserved=2))
    product.categories.append(category)
    db.add(product)
    db.commit()
    return product


def test_list_products_returns_active_variant_and_stock_flag(client, db_session):
    seed_catalog(db_session)
    response = client.get("/api/v1/products")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["slug"] == "ethiopia-yirgacheffe"
    assert body[0]["variants"][0]["price_toman"] == 450000
    assert body[0]["variants"][0]["in_stock"] is True


def test_product_detail_includes_categories(client, db_session):
    seed_catalog(db_session)
    response = client.get("/api/v1/products/ethiopia-yirgacheffe")
    assert response.status_code == 200
    assert response.json()["categories"][0]["slug"] == "single-origin"


def test_missing_product_returns_404(client):
    response = client.get("/api/v1/products/not-here")
    assert response.status_code == 404


def test_categories_endpoint(client, db_session):
    db_session.add(Category(name="Blends", slug="blends"))
    db_session.commit()
    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    assert response.json()[0]["slug"] == "blends"
