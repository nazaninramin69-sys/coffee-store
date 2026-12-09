"""Release regression tests and an end-to-end simulated purchase/refund."""
from datetime import datetime, timezone

from app.core.config import Settings, get_settings
from app.main import app
from app.models import Coupon, InventoryMovement, Order, PhoneOTP, User
from app.security.tokens import hash_password
from tests.test_cart_checkout_api import SECRET, setup_customer
from tests.test_phone_auth_api import capture_sms, extract_code, register_phone, request_otp, verify_otp
from tests.test_payment_api import mock_settings, start, proof, callback

BASE = '/api/v1'
PHONE = '09123456789'
PASSWORD = 'correct-horse-battery-123'


def test_registration_rejects_unverified_dual_identity(client):
    r = client.post(BASE+'/auth/register', json={
        'full_name': 'Dual Account', 'email': 'dual@example.com', 'phone': PHONE, 'password': PASSWORD})
    assert r.status_code == 422


def test_first_phone_verification_requires_registration_password(client, db_session, monkeypatch):
    messages = capture_sms(monkeypatch)
    assert register_phone(client).status_code == 201
    assert request_otp(client).status_code == 200
    code = extract_code(messages)
    url = BASE+'/auth/phone/otp/verify'
    data = {'phone': PHONE, 'purpose': 'verify_phone', 'code': code}
    assert client.post(url, json=data).status_code == 422
    assert client.post(url, json={**data, 'password': 'wrong-password'}).status_code == 401
    assert db_session.query(PhoneOTP).one().consumed_at is None
    assert client.post(url, json={**data, 'password': PASSWORD}).status_code == 200


def test_otp_login_does_not_activate_unverified_phone(client, db_session, monkeypatch):
    from app.security.otp import hash_otp
    from datetime import timedelta
    messages = capture_sms(monkeypatch)
    assert register_phone(client).status_code == 201
    assert request_otp(client, purpose='login').status_code == 200
    assert messages == []
    # Even a previously issued valid login code cannot activate an unverified account.
    now = datetime.now(timezone.utc)
    settings = app.dependency_overrides[get_settings]()
    db_session.add(PhoneOTP(phone='+989123456789', purpose='login',
        code_hash=hash_otp('+989123456789', 'login', '123456', settings), expires_at=now+timedelta(minutes=5)))
    db_session.commit()
    assert verify_otp(client, '123456', purpose='login').status_code == 401
    assert db_session.query(User).filter_by(phone='+989123456789').one().phone_verified_at is None


def test_phone_owner_can_recover_unverified_account_and_invalidate_old_codes(client, db_session, monkeypatch):
    messages = capture_sms(monkeypatch)
    assert register_phone(client).status_code == 201
    assert request_otp(client).status_code == 200
    old_code = extract_code(messages)
    assert client.post(BASE+'/auth/password-reset/request', json={'phone': PHONE}).status_code == 200
    new_password = 'new-owner-password-456'
    assert client.post(BASE+'/auth/password-reset/confirm', json={
        'phone': PHONE, 'code': extract_code(messages), 'new_password': new_password}).status_code == 200
    assert verify_otp(client, old_code).status_code == 401
    assert client.post(BASE+'/auth/login', json={'phone': PHONE, 'password': PASSWORD}).status_code == 401
    assert client.post(BASE+'/auth/login', json={'phone': PHONE, 'password': new_password}).status_code == 200
    assert all(row.consumed_at is not None for row in db_session.query(PhoneOTP).all())


def test_legacy_dual_identity_phone_recovery_disabled(client, db_session, monkeypatch):
    messages = capture_sms(monkeypatch)
    db_session.add(User(full_name='Legacy', email='legacy@example.com', phone='+989123456789',
        phone_verified_at=datetime.now(timezone.utc), hashed_password=hash_password(PASSWORD)))
    db_session.commit()
    assert request_otp(client, purpose='login').status_code == 200
    assert client.post(BASE+'/auth/password-reset/request', json={'phone': PHONE}).status_code == 200
    assert messages == []
    assert client.post(BASE+'/auth/login', json={'phone': PHONE, 'password': PASSWORD}).status_code == 403
    assert client.post(BASE+'/auth/login', json={'email': 'legacy@example.com', 'password': PASSWORD}).status_code == 200


def test_production_no_payment_checkout_does_not_reserve_inventory(client, db_session, mock_settings):
    user, address, _, variant, inventory, headers = setup_customer(db_session)
    assert client.post(BASE+'/cart/items', headers=headers, json={'variant_id': variant.id, 'quantity': 1}).status_code == 200
    mock_settings.app_env = 'production'
    mock_settings.payment_provider = 'disabled'
    response = client.post(BASE+'/checkout', headers=headers, json={'address_id': address.id})
    assert response.status_code == 503
    assert db_session.query(Order).count() == 0
    db_session.refresh(inventory)
    assert inventory.reserved == 0
    assert client.get(BASE+'/cart', headers=headers).json()['total_quantity'] == 1


def test_production_disabled_sms_rejects_phone_signup_and_otp_generically(client, db_session, mock_settings):
    assert register_phone(client).status_code == 201
    mock_settings.app_env = 'production'
    mock_settings.sms_provider = 'disabled'
    assert register_phone(client, phone='09129999999').status_code == 503
    assert request_otp(client, phone=PHONE).status_code == 503
    assert request_otp(client, phone='09129999999').status_code == 503
    assert db_session.query(PhoneOTP).count() == 0


def test_end_to_end_customer_purchase_refund_and_report(client, db_session, mock_settings):
    _, _, _, variant, inventory, _ = setup_customer(db_session)
    variant.unit_cost_toman = 200000
    coupon = Coupon(code='FINALQA', discount_type='fixed', discount_value=10000, is_active=True)
    db_session.add(coupon)
    db_session.commit()
    assert client.post(BASE+'/auth/register', json={'full_name': 'Final QA', 'email': 'final-qa@example.com', 'password': PASSWORD}).status_code == 201
    login = client.post(BASE+'/auth/login', json={'email': 'final-qa@example.com', 'password': PASSWORD})
    assert login.status_code == 200
    headers = {'Authorization': 'Bearer '+login.json()['access_token']}
    admin_login = client.post(BASE+'/auth/login', json={'email': 'test-admin@example.com', 'password': 'test-admin-password-123'})
    assert admin_login.status_code == 200
    admin = {'Authorization': 'Bearer '+admin_login.json()['access_token']}
    address = client.post(BASE+'/addresses', headers=headers, json={'title': 'Home', 'recipient_name': 'Final QA',
        'phone': PHONE, 'city': 'Tehran', 'province': 'Tehran', 'address_line': 'Example street 10', 'postal_code': '1234567890'})
    assert address.status_code == 201
    assert client.post(BASE+'/cart/items', headers=headers, json={'variant_id': variant.id, 'quantity': 2}).status_code == 200
    checkout_data = {'address_id': address.json()['id'], 'coupon_code': coupon.code}
    quote = client.post(BASE+'/checkout/quote', headers=headers, json=checkout_data)
    assert quote.status_code == 200
    created = client.post(BASE+'/checkout', headers=headers, json=checkout_data)
    assert created.status_code == 201
    order = created.json()['order']
    assert order['total_toman'] == quote.json()['total_toman']
    assert callback(client, proof(client, start(client, order, headers), headers)).status_code == 200
    assert client.get(BASE+f"/orders/{order['id']}", headers=headers).json()['status'] == 'paid'
    dashboard_url = BASE+'/admin/reports/dashboard'
    assert client.get(dashboard_url, headers=headers).status_code == 403
    dashboard = client.get(dashboard_url, headers=admin).json()['data']
    assert dashboard['sales']['net_merchandise_sales_toman'] == 990000
    assert dashboard['margin']['estimated_merchandise_margin_toman'] == 590000
    refund = client.post(BASE+f"/admin/orders/{order['id']}/refund", headers=admin, json={'reason': 'Final release QA'})
    assert refund.status_code == 200, refund.text
    assert refund.json()['amount_toman'] == order['total_toman']
    assert client.get(BASE+f"/orders/{order['id']}", headers=headers).json()['status'] == 'refunded'
    dashboard = client.get(dashboard_url, headers=admin).json()['data']
    assert dashboard['sales']['net_merchandise_sales_toman'] == 0
    assert dashboard['refund_events']['refund_amount_toman'] == order['total_toman']
    db_session.refresh(inventory)
    assert (inventory.on_hand, inventory.reserved) == (10, 0)
    assert db_session.query(InventoryMovement).count() == 2
