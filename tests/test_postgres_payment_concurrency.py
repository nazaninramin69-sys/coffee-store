"""Opt-in PostgreSQL locking tests; create/drop only a fresh temporary schema."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.models import Address, Inventory, InventoryMovement, Order, Payment, User
from app.services.cart import CartError, CartService
from app.services.payment import PaymentService
from app.services.payment_gateway import get_gateway
from tests.test_cart_checkout_api import setup_customer, SECRET

pytestmark = pytest.mark.skipif(os.getenv("COFFEE_PG_TEST") != "1", reason="Opt in with COFFEE_PG_TEST=1")


@pytest.fixture
def pg_sessions():
    url = get_settings().database_url
    control = create_engine(url)
    if control.dialect.name != "postgresql":
        control.dispose()
        pytest.fail("COFFEE_PG_TEST requires PostgreSQL DATABASE_URL")
    schema = "coffee_qa_" + uuid4().hex
    engine = None
    created = False
    try:
        with control.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        created = True
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT current_schema()")) == schema
        Base.metadata.create_all(engine)
        yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    finally:
        if engine is not None:
            engine.dispose()
        if created:
            with control.begin() as conn:
                conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        control.dispose()


def settings():
    return Settings(jwt_secret_key=SECRET, app_env="test", payment_provider="mock",
                    payment_mock_secret="test-mock-payment-secret-at-least-32-chars")


def race(sessions, actions):
    barrier = Barrier(len(actions), timeout=10)
    def run(action):
        with sessions() as db:
            # Bound lock waits for a diagnostic failure rather than a hung test.
            db.execute(text("SET LOCAL lock_timeout = '10s'"))
            barrier.wait()
            try:
                return action(db)
            except CartError as exc:
                return exc.status_code
    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(run, actions))


def create_order(sessions):
    with sessions() as db:
        user, address, _, variant, inventory, _ = setup_customer(db)
        service = CartService(db, settings())
        service.add_item(user.id, variant.id, 2)
        order = service.checkout(user.id, address.id)
        return user.id, order.id, inventory.id


def test_pg_duplicate_start_and_callback(pg_sessions):
    uid, oid, iid = create_order(pg_sessions)
    ids = race(pg_sessions, [lambda db: PaymentService(db, settings()).start(oid, uid)[1].id] * 2)
    assert ids[0] == ids[1]
    with pg_sessions() as db:
        p = db.get(Payment, ids[0])
        authority = p.authority
        proof = get_gateway(settings()).sign(authority, p.amount_toman, "success")
    outcomes = race(pg_sessions, [lambda db: PaymentService(db, settings()).callback(authority, "success", proof)[0].status] * 2)
    assert outcomes == ["paid", "paid"]
    with pg_sessions() as db:
        inv = db.get(Inventory, iid)
        assert (inv.on_hand, inv.reserved) == (8, 0)
        assert db.query(Payment).count() == 1
        assert db.query(InventoryMovement).count() == 1


def test_pg_payment_cancel_race(pg_sessions):
    uid, oid, iid = create_order(pg_sessions)
    with pg_sessions() as db:
        _, p = PaymentService(db, settings()).start(oid, uid)
        authority = p.authority
        proof = get_gateway(settings()).sign(authority, p.amount_toman, "success")
    outcomes = race(pg_sessions, [
        lambda db: PaymentService(db, settings()).callback(authority, "success", proof)[0].status,
        lambda db: PaymentService(db, settings()).cancel(oid, uid).status,
    ])
    assert outcomes in (["paid", 409], [409, "cancelled"])
    with pg_sessions() as db:
        inv = db.get(Inventory, iid)
        order = db.get(Order, oid)
        assert inv.reserved == 0
        assert inv.on_hand == (8 if order.status == "paid" else 10)
        assert db.query(InventoryMovement).count() == (1 if order.status == "paid" else 0)


def test_pg_checkout_competing_for_same_stock(pg_sessions):
    with pg_sessions() as db:
        user, address, _, variant, inv, _ = setup_customer(db)
        second = User(full_name="Second customer", email="second@example.com", hashed_password=user.hashed_password)
        db.add(second)
        db.flush()
        other_address = Address(user_id=second.id, title="Home", recipient_name="Second", phone="09123456789",
                                country="Iran", city="Tehran", address_line="Example", postal_code="1234567890")
        db.add(other_address)
        db.commit()
        a, b, vid, iid = (user.id, address.id), (second.id, other_address.id), variant.id, inv.id
        for uid, _ in (a, b):
            CartService(db, settings()).add_item(uid, vid, 7)
    actions = [lambda db, pair=pair: CartService(db, settings()).checkout(*pair).status for pair in (a, b)]
    outcomes = race(pg_sessions, actions)
    assert outcomes.count("pending") == 1 and outcomes.count(409) == 1
    with pg_sessions() as db:
        inv = db.get(Inventory, iid)
        assert (inv.on_hand, inv.reserved) == (10, 7)
        assert db.query(Order).count() == 1


def test_pg_duplicate_refund_is_atomic(pg_sessions):
    from app.models import Refund
    uid, oid, iid = create_order(pg_sessions)
    with pg_sessions() as db:
        admin = User(full_name="Refund admin", email="refund-admin@example.com", hashed_password="unused-test-hash", is_admin=True)
        db.add(admin)
        db.commit()
        aid = admin.id
        _, p = PaymentService(db, settings()).start(oid, uid)
        authority = p.authority
        proof = get_gateway(settings()).sign(authority, p.amount_toman, "success")
        PaymentService(db, settings()).callback(authority, "success", proof)
    results = race(pg_sessions, [lambda db: PaymentService(db, settings()).refund(oid, aid, "Test refund").id] * 2)
    assert results[0] == results[1]
    with pg_sessions() as db:
        inv = db.get(Inventory, iid)
        assert (inv.on_hand, inv.reserved) == (10, 0)
        assert db.query(Refund).count() == 1
        assert db.query(InventoryMovement).count() == 2
        assert db.get(Order, oid).status == "refunded"


def test_pg_refund_vs_shipment(pg_sessions):
    from app.models import Refund
    uid, oid, iid = create_order(pg_sessions)
    with pg_sessions() as db:
        admin = User(full_name="Refund admin", email="refund-admin@example.com", hashed_password="unused-test-hash", is_admin=True)
        db.add(admin)
        db.commit()
        aid = admin.id
        _, p = PaymentService(db, settings()).start(oid, uid)
        authority = p.authority
        proof = get_gateway(settings()).sign(authority, p.amount_toman, "success")
        svc = PaymentService(db, settings())
        svc.callback(authority, "success", proof)
        svc.transition(oid, "processing")
    def refund(db):
        PaymentService(db, settings()).refund(oid, aid, "Test refund")
        return "refunded"
    results = race(pg_sessions, [refund, lambda db: PaymentService(db, settings()).transition(oid, "shipped").status])
    assert results in (["refunded", 409], [409, "shipped"])
    with pg_sessions() as db:
        order = db.get(Order, oid)
        inv = db.get(Inventory, iid)
        assert inv.on_hand == (10 if order.status == "refunded" else 8)
        assert db.query(Refund).count() == (1 if order.status == "refunded" else 0)


def test_pg_coupon_global_limit_across_distinct_stock(pg_sessions):
    from app.models import Coupon, ProductVariant
    with pg_sessions() as db:
        u, a, product, variant, inv, _ = setup_customer(db)
        other = User(full_name="Second customer", email="second@example.com", hashed_password=u.hashed_password)
        second_variant = ProductVariant(product_id=product.id, sku="SECOND-250", weight_grams=250,
                                        grind_type="whole_bean", price_toman=500000)
        db.add_all([other, second_variant])
        db.flush()
        other_address = Address(user_id=other.id, title="Home", recipient_name="Second", phone="09123456789",
                                country="Iran", city="Tehran", address_line="Example", postal_code="1234567890")
        second_inv = Inventory(variant_id=second_variant.id, warehouse_id=inv.warehouse_id, on_hand=10, reserved=0)
        coupon = Coupon(code="RACE", discount_type="fixed", discount_value=1000, usage_limit=1, is_active=True)
        db.add_all([other_address, second_inv, coupon])
        db.commit()
        pairs = [(u.id, a.id), (other.id, other_address.id)]
        for (uid, _), vid in zip(pairs, (variant.id, second_variant.id)):
            CartService(db, settings()).add_item(uid, vid, 1)
    outcomes = race(pg_sessions, [lambda db, pair=pair: CartService(db, settings()).checkout(*pair, "RACE").status for pair in pairs])
    assert outcomes.count("pending") == 1 and outcomes.count(422) == 1
    with pg_sessions() as db:
        assert db.query(Order).count() == 1
        assert db.query(Coupon).one().used_count == 1
        assert sum(i.reserved for i in db.query(Inventory)) == 1


def test_pg_reporting_utc_cost_and_exact_large_inventory(pg_sessions):
    from datetime import date, datetime, timezone
    from app.models import ProductVariant
    from app.services.reporting import ReportingService

    with pg_sessions() as db:
        user, address, _, variant, inventory, _ = setup_customer(db)
        variant.unit_cost_toman = 200000
        db.commit()
        cart = CartService(db, settings())
        cart.add_item(user.id, variant.id, 2)
        order = cart.checkout(user.id, address.id)
        order.created_at = datetime(2026, 1, 31, 23, 59, tzinfo=timezone.utc)
        db.commit()
        _, p = PaymentService(db, settings()).start(order.id, user.id)
        proof = get_gateway(settings()).sign(p.authority, p.amount_toman, "success")
        PaymentService(db, settings()).callback(p.authority, "success", proof)
        # Current catalog cost must not rewrite the order's cost snapshot. This also tests
        # numeric widening on PostgreSQL (8 units times 9e18 exceeds bigint).
        db.get(ProductVariant, variant.id).unit_cost_toman = 9_000_000_000_000_000_000
        db.commit()
        db.execute(text("SET LOCAL TIME ZONE 'Asia/Tehran'"))
        service = ReportingService(db, date(2026, 1, 31), date(2026, 1, 31))
        assert service.series("day")[0]["period"] == "2026-01-31"
        assert service.series("month")[0]["period"] == "2026-01"
        assert service.series("year")[0]["period"] == "2026"
        result = service.dashboard()
        assert result["sales"]["retained_orders"] == 1
        assert result["margin"]["estimated_merchandise_margin_toman"] == 600000
        assert result["inventory_current"]["current_cost_value_toman"] == 72_000_000_000_000_000_000
        assert ReportingService(db, date(2026, 2, 1), date(2026, 2, 1)).sales()["orders_created"] == 0


def test_pg_refresh_rotation_serializes_on_user(pg_sessions):
    from app.services.auth import AuthError, AuthService
    from app.security.tokens import hash_password
    from app.models import RefreshToken
    with pg_sessions() as db:
        user = User(full_name='Refresh QA', email='refresh@example.com', hashed_password=hash_password('refresh-test-password'))
        db.add(user)
        db.commit()
        original = AuthService(db, settings()).issue_tokens(user)['refresh_token']
    def rotate(db):
        try:
            return AuthService(db, settings()).refresh(original)['refresh_token']
        except AuthError as exc:
            return exc.status_code
    results = race(pg_sessions, [rotate, rotate])
    assert results.count(401) == 1 and sum(isinstance(v, str) for v in results) == 1
    with pg_sessions() as db:
        assert db.query(RefreshToken).filter_by(revoked_at=None).count() == 1


def test_pg_password_reset_and_refresh_leave_no_active_old_sessions(pg_sessions):
    from datetime import datetime, timedelta, timezone
    from app.services.auth import AuthError, AuthService
    from app.security.tokens import hash_password, verify_password
    from app.security.otp import hash_otp
    from app.models import PhoneOTP, RefreshToken
    config = settings()
    phone = '+989123456789'
    now = datetime.now(timezone.utc)
    with pg_sessions() as db:
        user = User(full_name='Reset QA', phone=phone, phone_verified_at=now,
                    hashed_password=hash_password('old-password-for-reset'))
        db.add(user)
        db.commit()
        original = AuthService(db, config).issue_tokens(user)['refresh_token']
        db.add(PhoneOTP(phone=phone, purpose='password_reset', code_hash=hash_otp(phone, 'password_reset', '123456', config),
                        expires_at=now+timedelta(minutes=5)))
        db.commit()
    def rotate(db):
        try:
            return AuthService(db, config).refresh(original)['refresh_token']
        except AuthError as exc:
            return exc.status_code
    def reset(db):
        AuthService(db, config).confirm_password_reset(phone, '123456', 'new-password-for-reset')
        return 'reset'
    results = race(pg_sessions, [rotate, reset])
    assert results[1] == 'reset'
    assert results[0] == 401 or isinstance(results[0], str)
    with pg_sessions() as db:
        user = db.query(User).filter_by(phone=phone).one()
        assert verify_password('new-password-for-reset', user.hashed_password)
        assert db.query(RefreshToken).filter_by(revoked_at=None).count() == 0
