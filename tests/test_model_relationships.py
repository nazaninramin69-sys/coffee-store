import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    Address,
    Category,
    Coupon,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductVariant,
    User,
)


def make_user(db, email="model-test@example.com"):
    user = User(
        full_name="Model Test User",
        email=email,
        hashed_password="test-hashed-password",
    )
    db.add(user)
    db.flush()
    return user


def make_address(title="Home", is_default=False):
    return Address(
        title=title,
        recipient_name="Model Test User",
        phone="09123456789",
        country="Iran",
        city="Tehran",
        address_line=f"{title} Test Street",
        postal_code="1234567890",
        is_default=is_default,
    )


def make_order(
    user,
    order_number="MODEL-TEST-ORDER-001",
    subtotal=500000,
    discount=0,
    shipping=0,
    coupon=None,
):
    order = Order(
        order_number=order_number,
        shipping_recipient="Model Test User",
        shipping_phone="09123456789",
        shipping_country="Iran",
        shipping_city="Tehran",
        shipping_address="Test Street, No. 10",
        shipping_postal_code="1234567890",
        coupon=coupon,
        subtotal_toman=subtotal,
        discount_amount_toman=discount,
        shipping_cost_toman=shipping,
        total_toman=subtotal - discount + shipping,
    )
    user.orders.append(order)
    return order


def test_only_one_default_address_is_allowed_per_user(db_session):
    user = make_user(db_session, email="address-unique@example.com")
    user.addresses.extend(
        [
            make_address("Home", is_default=True),
            make_address("Office", is_default=False),
            make_address("Warehouse", is_default=False),
        ]
    )
    db_session.commit()

    address_count = db_session.scalar(
        select(func.count(Address.id)).where(Address.user_id == user.id)
    )
    assert address_count == 3

    second_default = make_address("Second Default", is_default=True)
    user.addresses.append(second_default)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_removing_address_from_user_deletes_orphan_but_keeps_user(db_session):
    user = make_user(db_session, email="address-orphan@example.com")
    address = make_address(is_default=True)
    user.addresses.append(address)
    db_session.commit()

    user_id = user.id
    address_id = address.id

    user.addresses.remove(address)
    db_session.commit()

    assert db_session.get(Address, address_id) is None
    assert db_session.get(User, user_id) is not None


def test_user_cannot_be_deleted_while_orders_exist(db_session):
    user = make_user(db_session, email="user-order@example.com")
    order = make_order(user, order_number="MODEL-USER-ORDER-001")
    db_session.commit()

    user_id = user.id
    order_id = order.id

    assert order in user.orders
    assert order.user is user

    db_session.delete(user)
    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()
    assert db_session.get(User, user_id) is not None
    assert db_session.get(Order, order_id) is not None


def test_deleting_coupon_preserves_order_and_sets_coupon_id_null(db_session):
    user = make_user(db_session, email="coupon-order@example.com")
    coupon = Coupon(
        code="MODELTEST10",
        discount_type="percentage",
        discount_value=1000,
        minimum_order_amount_toman=100000,
        usage_limit=100,
    )
    order = make_order(
        user,
        order_number="MODEL-COUPON-ORDER-001",
        subtotal=500000,
        discount=50000,
        coupon=coupon,
    )
    db_session.add(coupon)
    db_session.commit()

    order_id = order.id
    coupon_id = coupon.id

    assert order.coupon is coupon
    assert order in coupon.orders

    db_session.delete(coupon)
    db_session.commit()
    db_session.refresh(order)

    assert db_session.get(Coupon, coupon_id) is None
    assert db_session.get(Order, order_id) is order
    assert order.coupon_id is None
    assert order.coupon is None
    assert order.discount_amount_toman == 50000


def test_order_item_links_order_and_variant_and_restricts_order_delete(db_session):
    user = make_user(db_session, email="order-item@example.com")
    product = Product(
        name="Ethiopia Test Coffee",
        slug="ethiopia-order-item-test",
        origin_country="Ethiopia",
        processing="Washed",
    )
    variant = ProductVariant(
        product=product,
        sku="ETH-TEST-250-ESP",
        weight_grams=250,
        grind_type="espresso",
        price_toman=450000,
    )
    order = make_order(
        user,
        order_number="MODEL-ORDER-ITEM-001",
        subtotal=900000,
    )
    item = OrderItem(
        variant=variant,
        product_name="Ethiopia Test Coffee",
        product_weight_grams=250,
        product_origin_country="Ethiopia",
        product_processing="Washed",
        variant_sku="ETH-TEST-250-ESP",
        variant_grind_type="espresso",
        quantity=2,
        unit_price_toman=450000,
        total_price_toman=900000,
    )
    order.items.append(item)
    db_session.add(product)
    db_session.commit()

    order_id = order.id
    item_id = item.id

    assert item in order.items
    assert item.order is order
    assert item.variant is variant
    assert order.items[0].total_price_toman == 900000

    db_session.delete(order)
    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()
    assert db_session.get(Order, order_id) is not None
    assert db_session.get(OrderItem, item_id) is not None


def test_payment_links_order_and_restricts_order_delete(db_session):
    user = make_user(db_session, email="payment-order@example.com")
    order = make_order(
        user,
        order_number="MODEL-PAYMENT-ORDER-001",
    )
    payment = Payment(
        amount_toman=500000,
        payment_method="online",
        status="successful",
        transaction_id="MODEL-TEST-TRANSACTION-001",
    )
    order.payments.append(payment)
    db_session.commit()

    order_id = order.id
    payment_id = payment.id

    assert payment in order.payments
    assert payment.order is order

    db_session.delete(order)
    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()
    assert db_session.get(Order, order_id) is not None
    assert db_session.get(Payment, payment_id) is not None


def test_product_category_many_to_many_relationship(db_session):
    category = Category(
        name="Specialty Coffee",
        slug="specialty-coffee-model-test",
        description="Test category",
    )
    product = Product(
        name="Ethiopia Yirgacheffe Test",
        slug="ethiopia-yirgacheffe-category-test",
        origin_country="Ethiopia",
        origin_region="Yirgacheffe",
        processing="Washed",
    )
    product.categories.append(category)
    db_session.add(product)
    db_session.commit()

    product_id = product.id
    category_id = category.id

    assert category in product.categories
    assert product in category.products

    product.categories.remove(category)
    db_session.commit()

    saved_product = db_session.get(Product, product_id)
    saved_category = db_session.get(Category, category_id)

    assert saved_product is not None
    assert saved_category is not None
    assert saved_product.categories == []
    assert saved_category.products == []
