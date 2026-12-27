from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from pydantic import BaseModel
from backend.app.db.session import get_db
from backend.app.db.models import User
from backend.app.services.auth import get_current_user
from backend.app.services import commerce

router = APIRouter()

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = 1
    special_instructions: Optional[str] = None

class UpdateCartItemRequest(BaseModel):
    quantity: int

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    high_value_confirmed: Optional[bool] = False

@router.get("/restaurants")
async def list_restaurants(
    query: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta_mins: Optional[float] = None,
    spice_level: Optional[int] = None,
    open_only: bool = True,
    city: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    target_city = city or current_user.city
    restaurants = await commerce.search_restaurants(
        db=db,
        query=query,
        cuisine=cuisine,
        diet=diet,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_mins=max_eta_mins,
        spice_level=spice_level,
        open_only=open_only,
        city=target_city,
        user_lat=current_user.latitude,
        user_lng=current_user.longitude
    )
    return restaurants

@router.get("/restaurants/{restaurant_id}/menu")
async def get_restaurant_menu(
    restaurant_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    menu = await commerce.get_menu(db, restaurant_id, user=current_user)
    if not menu:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    return menu

@router.get("/cart")
async def get_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    return await commerce.view_cart(db, current_user.id)

@router.post("/cart")
async def add_item_to_cart(
    payload: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.add_to_cart(
            db,
            user=current_user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            special_instructions=payload.special_instructions
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))

@router.patch("/cart/{cart_item_id}")
async def update_cart_item(
    cart_item_id: str,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.update_cart_item(db, current_user, cart_item_id, payload.quantity)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))

@router.delete("/cart/{cart_item_id}")
async def remove_cart_item(
    cart_item_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.remove_cart_item(db, current_user, cart_item_id)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))

@router.post("/orders/preview")
async def preview_order(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.preview_order(db, current_user)
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))

@router.post("/orders")
async def place_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.place_order(
            db,
            current_user,
            confirmation_id=payload.confirmation_id,
            high_value_confirmed=payload.high_value_confirmed
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))

@router.get("/orders")
async def list_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.get_orders(db, current_user)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/orders/{order_id}")
async def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.track_order(db, current_user, order_id)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))

@router.post("/orders/{order_id}/cancel")
async def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await commerce.cancel_order(db, current_user, order_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
