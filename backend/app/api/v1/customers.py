from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import Customer, User
from app.db.postgres import get_db
from app.schemas.operations import CustomerOut, CustomerUpdate, mask_phone

router = APIRouter(prefix="/customers", tags=["Customers"])


def _to_out(c: Customer) -> CustomerOut:
    return CustomerOut(
        id=c.id,
        name=c.name,
        phone_masked=mask_phone(c.phone),
        language=c.language,
        address=c.address,
        service_area=c.service_area,
        do_not_call=c.do_not_call,
        created_at=c.created_at,
    )


@router.get("", response_model=List[CustomerOut])
def list_customers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = db.query(Customer).order_by(Customer.id).offset(skip).limit(limit).all()
    return [_to_out(c) for c in rows]


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return _to_out(c)


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    if payload.language is not None:
        c.language = payload.language
    if payload.address is not None:
        c.address = payload.address
    if payload.do_not_call is not None:
        c.do_not_call = payload.do_not_call
    db.commit()
    db.refresh(c)
    return _to_out(c)

