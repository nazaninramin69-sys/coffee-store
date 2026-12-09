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
