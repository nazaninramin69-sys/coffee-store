import csv
from datetime import datetime, timezone
from io import BytesIO, StringIO

from openpyxl import load_workbook
from sqlalchemy import select

from app.models import Coupon, Order, OrderItem, Product, ProductVariant
from tests.test_cart_checkout_api import setup_customer
from tests.test_payment_api import mock_settings, admin_headers, start, proof, callback

BASE = "/api/v1"
REPORTS = BASE + "/admin/reports"


def report(client, name, **params):
    r = client.get(f"{REPORTS}/{name}", headers=admin_headers(), params=params)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def build_order(client, db, customer, qty=2, coupon=None, paid=True):
    _, address, _, variant, _, headers = customer
    assert client.post(BASE+"/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": qty}).status_code == 200
    r = client.post(BASE+"/checkout", headers=headers, json={"address_id": address.id, "coupon_code": coupon})
    assert r.status_code == 201, r.text
    order = r.json()["order"]
    if paid:
        p = start(client, order, headers)
        if p:
            assert callback(client, proof(client, p, headers)).status_code == 200
    return order


def test_reports_admin_only(client, db_session):
    customer = setup_customer(db_session)
    for name in ["dashboard", "sales", "products", "customers", "inventory", "coupons", "refunds"]:
        assert client.get(f"{REPORTS}/{name}").status_code == 401
        assert client.get(f"{REPORTS}/{name}", headers=customer[-1], params={"format":"xlsx"}).status_code == 403


def test_margin_cost_snapshot_and_privacy(client, db_session, mock_settings):
    customer = setup_customer(db_session)
    variant = customer[3]
    url = f"{BASE}/admin/variants/{variant.id}"
    r = client.patch(url, headers=admin_headers(), json={"unit_cost_toman": 200000})
    assert r.status_code == 200, r.text
    assert r.json()["unit_cost_toman"] == 200000
    assert client.patch(url, headers=admin_headers(), json={"unit_cost_toman": -1}).status_code == 422
    assert client.patch(url, headers=customer[-1], json={"unit_cost_toman": 0}).status_code == 403
    db_session.refresh(variant)
    db_session.add(Coupon(code="REPORT", discount_type="fixed", discount_value=100000, is_active=True))
    db_session.commit()
    order = build_order(client, db_session, customer, coupon="REPORT")
    assert "unit_cost_toman" not in order["items"][0]
    assert db_session.scalar(select(OrderItem).where(OrderItem.order_id == order["id"])).unit_cost_toman == 200000
    assert client.patch(url, headers=admin_headers(), json={"unit_cost_toman": 300000}).status_code == 200
    dashboard = report(client, "dashboard")
    assert dashboard["sales"]["net_merchandise_sales_toman"] == 900000
    assert dashboard["sales"]["retained_order_total_toman"] == order["total_toman"]
    assert dashboard["margin"]["estimated_merchandise_margin_toman"] == 500000
    assert dashboard["inventory_current"]["current_cost_value_toman"] == 8 * 300000
    assert client.patch(url, headers=admin_headers(), json={"unit_cost_toman": None}).status_code == 200
    assert report(client, "dashboard")["inventory_current"]["current_cost_value_toman"] is None
    assert report(client, "dashboard")["margin"]["estimated_merchandise_margin_toman"] == 500000


def test_unknown_cost_not_zero(client, db_session, mock_settings):
    customer = setup_customer(db_session)
    build_order(client, db_session, customer)
    margin = report(client, "dashboard")["margin"]
    assert not margin["cost_complete"] and margin["units_missing_cost"] == 2
    assert margin["estimated_merchandise_margin_toman"] is None


def test_report_status_dates_and_periods(client, db_session, mock_settings):
    customer = setup_customer(db_session)
    first = build_order(client, db_session, customer, qty=1)
    second = build_order(client, db_session, customer, qty=1, paid=False)
    third = build_order(client, db_session, customer, qty=1, paid=False)
    assert client.post(BASE+f"/orders/{third['id']}/cancel", headers=customer[-1]).status_code == 200
    for order, stamp in [(first,"2026-01-31T23:59:59+00:00"), (second,"2026-02-01T00:00:00+00:00"), (third,"2026-02-01T12:00:00+00:00")]:
        db_session.get(Order, order["id"]).created_at = datetime.fromisoformat(stamp)
    db_session.commit()
    dates = {"start_date":"2026-01-31", "end_date":"2026-02-01"}
    for group, periods in [("day",["2026-01-31","2026-02-01"]), ("month",["2026-01","2026-02"]), ("year",["2026"])]:
        rows = report(client,"sales",group_by=group,**dates)
        assert [x["period"] for x in rows] == periods
        assert sum(x["orders_created"] for x in rows) == 3
        assert sum(x["retained_order_total_toman"] for x in rows) == first["total_toman"]
        assert sum(x["cancelled_orders"] for x in rows) == 1
    assert report(client,"dashboard",start_date="2026-02-01",end_date="2026-02-01")["sales"]["retained_orders"] == 0


def test_refunds_not_double_subtracted(client, db_session, mock_settings):
    customer = setup_customer(db_session)
    order = build_order(client, db_session, customer)
    r = client.post(BASE+f"/admin/orders/{order['id']}/refund", headers=admin_headers(), json={"reason":"Customer cancellation"})
    assert r.status_code == 200, r.text
    dash = report(client,"dashboard")
    assert dash["sales"]["retained_order_total_toman"] == 0
    assert dash["sales"]["refunded_order_total_toman"] == order["total_toman"]
    assert dash["refund_events"] == {"refund_count":1, "refund_amount_toman":order["total_toman"]}
    assert report(client,"refunds")[0]["order_id"] == order["id"]
    assert report(client,"products")[0]["units_sold"] == 0


def test_product_rank_customer_and_coupon_reports(client, db_session, mock_settings):
    customer = setup_customer(db_session)
    db_session.add_all([Product(name="Unsold", slug="unsold-report", origin_country="Iran", processing="Washed"),
                        Coupon(code="REPEAT", discount_type="fixed", discount_value=10000, is_active=True)])
    db_session.commit()
    build_order(client, db_session, customer, qty=1, coupon="REPEAT")
    build_order(client, db_session, customer, qty=2, coupon="REPEAT")
    best = report(client,"products")
    assert [r["units_sold"] for r in best] == [3,0]
    assert report(client,"products",sort="worst",limit=1)[0]["current_product_name"] == "Unsold"
    assert report(client,"products",offset=1,limit=1)[0]["units_sold"] == 0
    assert report(client,"customers")[0]["retained_orders"] == 2
    assert report(client,"dashboard")["customers"]["repeat_buyers_in_period"] == 1
    assert report(client,"coupons") == [{"coupon_code":"REPEAT","retained_orders":2,"discount_toman":20000}]
    assert report(client,"inventory",low_stock=6) == []
    assert report(client,"inventory",low_stock=7)[0]["available_units"] == 7


def test_reports_bounds_and_empty(client):
    for params in [{"start_date":"2026-02-02","end_date":"2026-02-01"}, {"start_date":"2000-01-01","end_date":"2026-01-01"}, {"limit":1001}, {"group_by":"week"}, {"end_date":"9999-12-31"}]:
        assert client.get(REPORTS+"/sales",headers=admin_headers(),params=params).status_code == 422
    assert report(client,"sales") == []
    assert report(client,"dashboard")["sales"]["orders_created"] == 0


def test_exports_safe_csv_and_xlsx(client, db_session):
    customer = setup_customer(db_session)
    customer[2].name = '=HYPERLINK("https://example.com")'
    db_session.commit()
    url = REPORTS+"/products"
    response = client.get(url,headers=admin_headers(),params={"format":"csv"})
    assert response.status_code == 200
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert rows[0]["current_product_name"].startswith("'=")
    response = client.get(url,headers=admin_headers(),params={"format":"xlsx"})
    assert response.status_code == 200
    wb = load_workbook(BytesIO(response.content))
    assert wb.sheetnames == ["Metadata","Report"]
    cell = wb["Report"]["B2"]
    assert cell.data_type == "s" and cell.value.startswith("'=")
    wb.close()
