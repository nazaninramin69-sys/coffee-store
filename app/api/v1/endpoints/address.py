from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models import Address, User
from app.schemas.address import AddressRead, AddressWrite

router = APIRouter(prefix="/addresses", tags=["Customer Addresses"])


def lock_user(db, user):
    db.execute(select(User.id).where(User.id == user.id).with_for_update()).scalar_one()


def owned(db, user, address_id):
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if address is None:
        raise HTTPException(404, "Address not found")
    return address


def clear_default(db, user):
    db.execute(update(Address).where(Address.user_id == user.id, Address.is_default.is_(True)).values(is_default=False))


@router.get("", response_model=list[AddressRead])
def list_addresses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Address).where(Address.user_id == user.id).order_by(Address.is_default.desc(), Address.id)))


@router.post("", response_model=AddressRead, status_code=201)
def create_address(payload: AddressWrite, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    if payload.is_default:
        clear_default(db, user)
    address = Address(user_id=user.id, **payload.model_dump())
    db.add(address)
    db.commit()
    return address


@router.put("/{address_id}", response_model=AddressRead)
def replace_address(address_id: int, payload: AddressWrite, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    address = owned(db, user, address_id)
    if payload.is_default:
        clear_default(db, user)
    for key, value in payload.model_dump().items():
        setattr(address, key, value)
    db.commit()
    return address


@router.delete("/{address_id}", status_code=204)
def delete_address(address_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lock_user(db, user)
    db.delete(owned(db, user, address_id))
    db.commit()
    return Response(status_code=204)
