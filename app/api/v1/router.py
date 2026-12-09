from fastapi import APIRouter

from app.api.v1.endpoints.catalog import router as catalog_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.admin_catalog import router as admin_catalog_router
from app.api.v1.endpoints.admin_inventory import router as admin_inventory_router
from app.api.v1.endpoints.cart import router as cart_router

from app.api.v1.endpoints.payment import router as payment_router
from app.api.v1.endpoints.address import router as address_router

from app.api.v1.endpoints.commerce import router as commerce_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(catalog_router)
api_router.include_router(admin_catalog_router)
api_router.include_router(admin_inventory_router)
api_router.include_router(cart_router)

api_router.include_router(payment_router)
api_router.include_router(address_router)

api_router.include_router(commerce_router)

from app.api.v1.endpoints.reporting import router as reporting_router
api_router.include_router(reporting_router)
