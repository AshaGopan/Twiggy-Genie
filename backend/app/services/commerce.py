import math
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, delete
from sqlalchemy.orm import selectinload
from backend.app.db.models import Restaurant, Dish, Cart, CartItem, Order, OrderItem, OrderConfirmation
from backend.app.services.guardrails import (
    sanitize_catalog_text,
    check_allergen_firewall,
    check_diet_firewall,
    normalize_allergen
)
import hashlib
import uuid
import datetime

def calculate_haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return 5.0
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return R * c

def calculate_travel_mins(distance_km: float) -> float:
    return max(5.0, distance_km * 3.0)

async def search_restaurants(
    db: AsyncSession,
    query: str = None,
    cuisine: str = None,
    diet: str = None,
    max_price: float = None,
    min_rating: float = None,
    max_eta_mins: float = None,
    spice_level: int = None,
    open_only: bool = True,
    city: str = None,
    user_lat: float = None,
    user_lng: float = None
):
    stmt = select(Restaurant)
    conditions = []
    if open_only:
        conditions.append(Restaurant.is_open == True)
    if city:
        conditions.append(Restaurant.city.ilike(f"%{city}%"))
    if cuisine:
        conditions.append(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if min_rating is not None:
        conditions.append(Restaurant.rating >= min_rating)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    result = await db.execute(stmt)
    restaurants = result.scalars().all()
    
    formatted = []
    for r in restaurants:
        safe_desc = sanitize_catalog_text(r.description)
        lat = r.latitude if r.latitude is not None else 12.9716
        lng = r.longitude if r.longitude is not None else 77.5946
        u_lat = user_lat if user_lat is not None else lat
        u_lng = user_lng if user_lng is not None else lng
        dist_km = calculate_haversine_distance_km(u_lat, u_lng, lat, lng)
        travel_mins = calculate_travel_mins(dist_km)
        delivery_eta = int(r.delivery_time_min + travel_mins)
        if max_eta_mins is not None and delivery_eta > max_eta_mins:
            continue
        formatted.append({
            "id": r.id,
            "name": r.name,
            "cuisine": r.cuisine,
            "city": r.city,
            "rating": r.rating,
            "delivery_fee": r.delivery_fee,
            "delivery_time_min": r.delivery_time_min,
            "delivery_eta": delivery_eta,
            "is_open": r.is_open,
            "description": safe_desc,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "price_band": r.price_band
        })
    return formatted

async def get_menu(db: AsyncSession, restaurant_id: str, user=None):
    rest_res = await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))
    rest = rest_res.scalar_one_or_none()
    if not rest:
        return None
    dishes_res = await db.execute(select(Dish).where(Dish.restaurant_id == restaurant_id))
    dishes = dishes_res.scalars().all()
    
    menu_items = []
    for d in dishes:
        safe_desc = sanitize_catalog_text(d.description)
        allergen_conflict = False
        diet_violation = False
        if user:
            allergen_conflict = check_allergen_firewall(d.allergens, user.allergens)
            diet_violation = check_diet_firewall(d.veg_type, d.jain_friendly, user.diet)
        menu_items.append({
            "id": d.id,
            "restaurant_id": d.restaurant_id,
            "name": d.name,
            "price": d.price,
            "category": d.category,
            "description": safe_desc,
            "veg_type": d.veg_type,
            "jain_friendly": d.jain_friendly,
            "spice_level": d.spice_level,
            "prep_minutes": d.prep_minutes,
            "rating": d.rating,
            "allergens": d.allergens,
            "is_available": not allergen_conflict and not diet_violation
        })
    return {
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "cuisine": rest.cuisine,
            "city": rest.city,
            "rating": rest.rating,
            "is_open": rest.is_open,
            "delivery_fee": rest.delivery_fee,
            "description": sanitize_catalog_text(rest.description)
        },
        "dishes": menu_items
    }

async def get_or_create_user_cart(db: AsyncSession, user_id: str) -> Cart:
    res = await db.execute(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.dish), selectinload(Cart.restaurant))
        .where(Cart.user_id == user_id)
    )
    cart = res.scalar_one_or_none()
    if not cart:
        cart = Cart(id=str(uuid.uuid4()), user_id=user_id)
        db.add(cart)
        await db.commit()
        await db.refresh(cart)
        # re-fetch with options
        res = await db.execute(
            select(Cart)
            .options(selectinload(Cart.items).selectinload(CartItem.dish), selectinload(Cart.restaurant))
            .where(Cart.user_id == user_id)
        )
        cart = res.scalar_one_or_none()
    return cart

async def view_cart(db: AsyncSession, user_id: str):
    cart = await get_or_create_user_cart(db, user_id)
    items = cart.items
    
    formatted_items = []
    subtotal = 0.0
    for item in items:
        dish = item.dish
        if dish:
            item_total = dish.price * item.quantity
            subtotal += item_total
            formatted_items.append({
                "cart_item_id": item.id,
                "dish_id": dish.id,
                "name": dish.name,
                "price": dish.price,
                "quantity": item.quantity,
                "item_total": item_total,
                "special_instructions": item.special_instructions
            })
    delivery_fee = 0.0
    if cart.restaurant:
        delivery_fee = cart.restaurant.delivery_fee
    return {
        "cart_id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "items": formatted_items,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": subtotal + delivery_fee
    }


async def add_to_cart(db: AsyncSession, user, dish_id: str, quantity: int = 1, special_instructions: str = None):
    dish_res = await db.execute(select(Dish).where(Dish.id == dish_id))
    dish = dish_res.scalar_one_or_none()
    if not dish:
        raise ValueError("Dish not found.")
    rest_res = await db.execute(select(Restaurant).where(Restaurant.id == dish.restaurant_id))
    rest = rest_res.scalar_one_or_none()
    if not rest or not rest.is_open:
        raise PermissionError("Cannot add item to cart: Restaurant is currently closed.")
    if check_allergen_firewall(dish.allergens, user.allergens):
        matched = set(normalize_allergen(a) for a in dish.allergens).intersection(set(normalize_allergen(a) for a in user.allergens))
        raise ValueError(f"Allergen Firewall triggered: Dish contains restricted allergen(s): {list(matched)}")
    if check_diet_firewall(dish.veg_type, dish.jain_friendly, user.diet):
        raise ValueError(f"Diet Firewall triggered: Dish type '{dish.veg_type}' (Jain: {dish.jain_friendly}) violates user diet '{user.diet}'.")
    
    cart = await get_or_create_user_cart(db, user.id)
    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        await db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        cart.restaurant_id = dish.restaurant_id
    cart.restaurant_id = dish.restaurant_id
    
    existing_item_res = await db.execute(
        select(CartItem).where(and_(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id))
    )
    cart_item = existing_item_res.scalar_one_or_none()
    if cart_item:
        cart_item.quantity += quantity
        if special_instructions:
            cart_item.special_instructions = special_instructions
    else:
        cart_item = CartItem(
            id=str(uuid.uuid4()),
            cart_id=cart.id,
            dish_id=dish_id,
            quantity=quantity,
            special_instructions=special_instructions
        )
        db.add(cart_item)
    await db.commit()
    return await view_cart(db, user.id)

async def update_cart_item(db: AsyncSession, user, cart_item_id: str, quantity: int):
    cart = await get_or_create_user_cart(db, user.id)
    item_res = await db.execute(select(CartItem).where(and_(CartItem.id == cart_item_id, CartItem.cart_id == cart.id)))
    item = item_res.scalar_one_or_none()
    if not item:
        raise ValueError("Cart item not found.")
    if quantity <= 0:
        await db.delete(item)
    else:
        item.quantity = quantity
    await db.commit()
    return await view_cart(db, user.id)

async def remove_cart_item(db: AsyncSession, user, cart_item_id: str):
    return await update_cart_item(db, user, cart_item_id, 0)

async def preview_order(db: AsyncSession, user):
    cart = await get_or_create_user_cart(db, user.id)
    cart_data = await view_cart(db, user.id)
    if not cart.restaurant_id or not cart_data["items"]:
        raise ValueError("Cart is empty.")
    rest = cart.restaurant
    if not rest or not rest.is_open:
        raise PermissionError("Cannot preview order: Restaurant is currently closed.")
    
    max_prep_time = 0
    for item in cart_data["items"]:
        # Find dish from cart.items
        cart_item_obj = next((ci for ci in cart.items if ci.id == item["cart_item_id"]), None)
        dish = cart_item_obj.dish if cart_item_obj else None
        if not dish:
            dish_res = await db.execute(select(Dish).where(Dish.id == item["dish_id"]))
            dish = dish_res.scalar_one_or_none()
        if not dish:
            raise ValueError(f"Dish {item['dish_id']} no longer exists.")
        if check_allergen_firewall(dish.allergens, user.allergens):
            raise ValueError(f"Allergen Firewall triggered on cart item '{dish.name}'.")
        if check_diet_firewall(dish.veg_type, dish.jain_friendly, user.diet):
            raise ValueError(f"Diet Firewall triggered on cart item '{dish.name}'.")
        if dish.prep_minutes > max_prep_time:
            max_prep_time = dish.prep_minutes
            
    u_lat = user.latitude if user.latitude is not None else rest.latitude
    u_lng = user.longitude if user.longitude is not None else rest.longitude
    dist_km = calculate_haversine_distance_km(u_lat, u_lng, rest.latitude, rest.longitude)
    travel_mins = calculate_travel_mins(dist_km)
    eta_mins = int(max_prep_time + travel_mins)
    
    subtotal = cart_data["subtotal"]
    delivery_fee = cart_data["delivery_fee"]
    total = subtotal + delivery_fee
    
    hasher = hashlib.sha256()
    for item in sorted(cart_data["items"], key=lambda x: x["dish_id"]):
        hasher.update(f"{item['dish_id']}:{item['quantity']}".encode())
    cart_hash = hasher.hexdigest()
    
    order_id = str(uuid.uuid4())
    confirmation_code = str(uuid.uuid4())[:8].upper()
    confirmation_id = str(uuid.uuid4())
    expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=5)
    
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=rest.id,
        total_amount=total,
        status="PLACED",
        delivery_address=f"{user.city}, India",
        cart_hash=cart_hash,
        eta_mins=eta_mins
    )
    db.add(order)
    
    conf = OrderConfirmation(
        id=confirmation_id,
        order_id=order_id,
        confirmation_code=confirmation_code,
        status="pending",
        expires_at=expires_at
    )
    db.add(conf)
    await db.commit()
    
    return {
        "confirmation_id": confirmation_id,
        "confirmation_code": confirmation_code,
        "items": cart_data["items"],
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "eta_mins": eta_mins,
        "expires_at": expires_at.isoformat(),
        "requires_high_value_confirmation": total > 2000,
        "cart_hash": cart_hash
    }

async def place_order(db: AsyncSession, user, confirmation_id: str, high_value_confirmed: bool = False):
    if not confirmation_id:
        raise ValueError("confirmation_id is required.")
    conf_res = await db.execute(select(OrderConfirmation).where(OrderConfirmation.id == confirmation_id))
    conf = conf_res.scalar_one_or_none()
    if not conf:
        raise ValueError("Invalid or unknown confirmation_id.")
    if conf.status != "pending":
        raise ValueError(f"Order confirmation is already {conf.status}.")
    if datetime.datetime.utcnow() > conf.expires_at:
        conf.status = "expired"
        await db.commit()
        raise ValueError("Order confirmation has expired (5-minute TTL exceeded).")
        
    order_res = await db.execute(select(Order).where(Order.id == conf.order_id))
    order = order_res.scalar_one_or_none()
    if not order or order.user_id != user.id:
        raise PermissionError("Order confirmation does not belong to authenticated user.")
        
    if order.total_amount > 2000 and not high_value_confirmed:
        raise ValueError("Order total exceeds 2000 INR. High-value confirmation required (high_value_confirmed=True).")
        
    cart = await get_or_create_user_cart(db, user.id)
    cart_data = await view_cart(db, user.id)
    hasher = hashlib.sha256()
    for item in sorted(cart_data["items"], key=lambda x: x["dish_id"]):
        hasher.update(f"{item['dish_id']}:{item['quantity']}".encode())
    current_cart_hash = hasher.hexdigest()
    
    if order.cart_hash and order.cart_hash != current_cart_hash:
        conf.status = "expired"
        await db.commit()
        raise ValueError("Cart has been modified since preview. Order confirmation invalidated.")
        
    conf.status = "used"
    order.status = "PLACED"

    for ci in cart_data["items"]:
        order_item = OrderItem(
            id=str(uuid.uuid4()),
            order_id=order.id,
            dish_id=ci["dish_id"],
            dish_name=ci["name"],
            quantity=ci["quantity"],
            unit_price=ci["price"],
            line_total=ci["item_total"],
            special_instructions=ci.get("special_instructions")
        )
        db.add(order_item)

    await db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    cart.restaurant_id = None
    await db.commit()
    await db.refresh(order)
    
    rest_res = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
    rest = rest_res.scalar_one_or_none()

    formatted_items = [
        {
            "dish_id": oi.dish_id,
            "name": oi.dish_name,
            "quantity": oi.quantity,
            "price": oi.unit_price,
            "item_total": oi.line_total,
            "special_instructions": oi.special_instructions
        }
        for oi in order.items
    ]

    return {
        "order_id": order.id,
        "id": order.id,
        "restaurant_name": rest.name if rest else "Restaurant",
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total": order.total_amount,
        "total_amount": order.total_amount,
        "eta_mins": order.eta_mins,
        "delivery_eta_mins": order.eta_mins,
        "delivery_address": order.delivery_address,
        "items": formatted_items,
        "created_at": order.created_at.isoformat()
    }

async def track_order(db: AsyncSession, user, order_id: str):
    order_res = await db.execute(select(Order).where(and_(Order.id == order_id, Order.user_id == user.id)))
    order = order_res.scalar_one_or_none()
    if not order:
        raise ValueError("Order not found.")
        
    elapsed_seconds = (datetime.datetime.utcnow() - order.created_at).total_seconds()
    simulated_status = order.status
    if order.status not in ("CANCELLED", "DELIVERED"):
        if elapsed_seconds > 60:
            simulated_status = "DELIVERED"
        elif elapsed_seconds > 40:
            simulated_status = "OUT_FOR_DELIVERY"
        elif elapsed_seconds > 20:
            simulated_status = "PREPARING"
        elif elapsed_seconds > 10:
            simulated_status = "ACCEPTED"
        else:
            simulated_status = "PLACED"
        if simulated_status != order.status:
            order.status = simulated_status
            await db.commit()
            
    rest_res = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
    rest = rest_res.scalar_one_or_none()

    formatted_items = [
        {
            "dish_id": oi.dish_id,
            "name": oi.dish_name,
            "quantity": oi.quantity,
            "price": oi.unit_price,
            "item_total": oi.line_total,
            "special_instructions": oi.special_instructions
        }
        for oi in order.items
    ]

    return {
        "order_id": order.id,
        "id": order.id,
        "restaurant_name": rest.name if rest else "Restaurant",
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total": order.total_amount,
        "total_amount": order.total_amount,
        "eta_mins": order.eta_mins,
        "delivery_eta_mins": order.eta_mins,
        "delivery_address": order.delivery_address,
        "items": formatted_items,
        "created_at": order.created_at.isoformat()
    }

async def get_orders(db: AsyncSession, user):
    orders_res = await db.execute(
        select(Order)
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
    )
    orders = orders_res.scalars().all()
    
    formatted_orders = []
    for order in orders:
        elapsed_seconds = (datetime.datetime.utcnow() - order.created_at).total_seconds()
        simulated_status = order.status
        if order.status not in ("CANCELLED", "DELIVERED"):
            if elapsed_seconds > 60:
                simulated_status = "DELIVERED"
            elif elapsed_seconds > 40:
                simulated_status = "OUT_FOR_DELIVERY"
            elif elapsed_seconds > 20:
                simulated_status = "PREPARING"
            elif elapsed_seconds > 10:
                simulated_status = "ACCEPTED"
            else:
                simulated_status = "PLACED"
            if simulated_status != order.status:
                order.status = simulated_status
                await db.commit()

        rest_res = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
        rest = rest_res.scalar_one_or_none()

        formatted_items = [
            {
                "dish_id": oi.dish_id,
                "name": oi.dish_name,
                "quantity": oi.quantity,
                "price": oi.unit_price,
                "item_total": oi.line_total,
                "special_instructions": oi.special_instructions
            }
            for oi in order.items
        ]

        formatted_orders.append({
            "order_id": order.id,
            "id": order.id,
            "restaurant_name": rest.name if rest else "Restaurant",
            "restaurant_id": order.restaurant_id,
            "status": order.status,
            "total": order.total_amount,
            "total_amount": order.total_amount,
            "eta_mins": order.eta_mins,
            "delivery_eta_mins": order.eta_mins,
            "delivery_address": order.delivery_address,
            "items": formatted_items,
            "created_at": order.created_at.isoformat()
        })
    return formatted_orders

async def cancel_order(db: AsyncSession, user, order_id: str):
    order_res = await db.execute(select(Order).where(and_(Order.id == order_id, Order.user_id == user.id)))
    order = order_res.scalar_one_or_none()
    if not order:
        raise ValueError("Order not found.")
    if order.status not in ("PLACED", "ACCEPTED"):
        raise ValueError(f"Cannot cancel order in status '{order.status}'. Only PLACED or ACCEPTED orders can be cancelled.")
    order.status = "CANCELLED"
    await db.commit()
    return {"order_id": order.id, "status": "CANCELLED", "message": "Order successfully cancelled."}
