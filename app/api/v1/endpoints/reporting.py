"""Administrator-only JSON reports and bounded CSV/Excel exports."""
import csv
from datetime import date, datetime, timedelta, timezone
from io import BytesIO, StringIO
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin_user
from app.db.session import get_db
from app.services.reporting import ReportingService

router = APIRouter(prefix="/admin/reports", tags=["Admin Reporting"], dependencies=[Depends(require_admin_user)])
ReportName = Literal["dashboard", "sales", "products", "customers", "inventory", "coupons", "refunds"]
GroupBy = Literal["day", "month", "year"]
ReportFormat = Literal["json", "csv", "xlsx"]


def report_service(start_date: date | None = None, end_date: date | None = None, db: Session = Depends(get_db)):
    end = end_date or datetime.now(timezone.utc).date()
    start = start_date or max(date.min, end - timedelta(days=min(29, end.toordinal()-1)))
    if start > end or (end - start).days > 3659 or end == date.max:
        raise HTTPException(422, "Date range must be ordered, at most 3660 inclusive days, and end before 9999-12-31")
    return ReportingService(db, start, end)


def safe_cell(value):
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("", value)
        if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
            return "'" + value
    return value


def export_rows(data):
    if isinstance(data, list):
        return data
    rows = []
    for section, metrics in data.items():
        if isinstance(metrics, dict):
            rows.extend({"section": section, "metric": k, "value": v} for k, v in metrics.items())
        else:
            rows.append({"section": "summary", "metric": section, "value": metrics})
    return rows


def export(report, envelope, fmt):
    rows = export_rows(envelope["data"])
    columns = list(rows[0]) if rows else {
        "sales": ["period", "orders_created", "retained_orders", "retained_order_total_toman"],
        "products": ["product_id", "current_product_name", "is_active", "units_sold", "merchandise_before_discount_toman"],
        "customers": ["user_id", "retained_orders", "retained_order_total_toman"],
        "inventory": ["warehouse_code", "variant_id", "sku", "current_product_name", "on_hand", "reserved", "available_units", "price_toman", "unit_cost_toman", "retail_value_toman", "current_cost_value_toman"],
        "coupons": ["coupon_code", "retained_orders", "discount_toman"],
        "refunds": ["refund_id", "order_id", "amount_toman", "created_at"],
    }.get(report, ["section", "metric", "value"])
    # Metadata repeated in CSV rows; Excel gets a separate sheet. Null means unknown, not zero.
    meta = {k: v for k, v in envelope.items() if k != "data"}
    headers = {"Content-Disposition": f'attachment; filename="coffee-{report}.{fmt}"', "Cache-Control": "no-store"}
    if fmt == "csv":
        buf = StringIO(newline="")
        writer = csv.writer(buf)
        writer.writerow([*meta, *columns])
        for row in rows:
            writer.writerow([*meta.values(), *(safe_cell(row.get(c)) for c in columns)])
        return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8", headers=headers)
    wb = Workbook(write_only=True)
    info = wb.create_sheet("Metadata")
    info.append(["field", "value"])
    for key, value in meta.items():
        info.append([key, value])
    sheet = wb.create_sheet("Report")
    sheet.append(columns)
    for row in rows:
        # Excel stores only 15 significant decimal digits; preserve larger integers as text.
        sheet.append([str(v) if type(v) is int and abs(v) >= 10**15 else safe_cell(v) for v in (row.get(c) for c in columns)])
    buf = BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers=headers)


@router.get("/{report}")
def get_report(report: ReportName, response: Response, service: ReportingService = Depends(report_service),
               group_by: GroupBy = "day", sort: Literal["best", "worst"] = "best",
               offset: int = Query(0, ge=0, le=1_000_000), limit: int = Query(50, ge=1, le=1000),
               low_stock: int | None = Query(None, ge=0, le=1_000_000), format: ReportFormat = "json"):
    if report == "dashboard":
        data = service.dashboard()
    elif report == "sales":
        data = service.series(group_by)
    elif report == "products":
        data = service.products(offset, limit, sort)
    elif report == "customers":
        data = service.customer_rows(offset, limit)
    elif report == "inventory":
        data = service.inventory_rows(offset, limit, low_stock)
    elif report == "coupons":
        data = service.coupons(offset, limit)
    else:
        data = service.refunds(offset, limit)
    basis = {"inventory": "current_stock", "refunds": "refund_created_at_utc", "dashboard": "mixed_see_sections"}.get(report, "order_created_at_utc_current_status")
    envelope = {"currency": "TOMAN", "start_date": service.start.isoformat(), "end_date": service.end.isoformat(),
                "date_basis": basis, "data": data}
    if report in {"products", "customers", "inventory", "coupons", "refunds"}:
        envelope.update(offset=offset, limit=limit)
    if report == "sales":
        envelope["group_by"] = group_by
    if format != "json":
        return export(report, envelope, format)
    response.headers["Cache-Control"] = "no-store"
    return envelope
