import logging
from typing import Optional, Dict, Any, List
from langchain_core.tools import tool
from backend.app.mcp_server import (
    current_mcp_user_id,
    search_restaurants as mcp_search_restaurants,
    get_menu as mcp_get_menu,
    add_to_cart as mcp_add_to_cart,
    view_cart as mcp_view_cart,
    update_cart_item as mcp_update_cart_item,
    remove_from_cart as mcp_remove_from_cart,
    preview_order as mcp_preview_order,
    place_order as mcp_place_order,
    track_order as mcp_track_order,
    cancel_order as mcp_cancel_order,
)

logger = logging.getLogger(__name__)
user_preferences_store: Dict[str, List[str]] = {}

def build_user_tools(user_id: str) -> List[Any]:
    @tool
    async def search_restaurants(
        query: Optional[str] = None, cuisine: Optional[str] = None, diet: Optional[str] = None,
        max_price: Optional[float] = None, min_rating: Optional[float] = None, max_eta_mins: Optional[float] = None,
        spice_level: Optional[int] = None, open_only: bool = True, city: Optional[str] = None,
        user_lat: Optional[float] = None, user_lng: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Search restaurants matching criteria."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_search_restaurants(
                query=query, cuisine=cuisine, diet=diet, max_price=max_price, min_rating=min_rating,
                max_eta_mins=max_eta_mins, spice_level=spice_level, open_only=open_only, city=city,
                user_lat=user_lat, user_lng=user_lng
            )
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def get_menu(restaurant_id: str) -> Dict[str, Any]:
        """Get restaurant menu."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_get_menu(restaurant_id=restaurant_id)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def add_to_cart(dish_id: str, quantity: int = 1, special_instructions: Optional[str] = None) -> Dict[str, Any]:
        """Add to cart."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_add_to_cart(dish_id=dish_id, quantity=quantity, special_instructions=special_instructions)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def view_cart() -> Dict[str, Any]:
        """View cart."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_view_cart()
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def update_cart_item(cart_item_id: str, quantity: int) -> Dict[str, Any]:
        """Update cart item."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_update_cart_item(cart_item_id=cart_item_id, quantity=quantity)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def remove_from_cart(cart_item_id: str) -> Dict[str, Any]:
        """Remove from cart."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_remove_from_cart(cart_item_id=cart_item_id)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def preview_order() -> Dict[str, Any]:
        """Preview order."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_preview_order()
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def place_order(confirmation_id: str, high_value_confirmed: bool = False) -> Dict[str, Any]:
        """Place order."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_place_order(confirmation_id=confirmation_id, high_value_confirmed=high_value_confirmed)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def track_order(order_id: str) -> Dict[str, Any]:
        """Track order."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_track_order(order_id=order_id)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def cancel_order(order_id: str) -> Dict[str, Any]:
        """Cancel order."""
        token = current_mcp_user_id.set(user_id)
        try:
            return await mcp_cancel_order(order_id=order_id)
        finally:
            current_mcp_user_id.reset(token)

    @tool
    async def save_user_preference(note: str) -> Dict[str, Any]:
        """Save soft user preference (spice, favorite cuisines, disliked items) for future turns."""
        if user_id not in user_preferences_store:
            user_preferences_store[user_id] = []
        if note not in user_preferences_store[user_id]:
            user_preferences_store[user_id].append(note)
        return {"status": "success", "saved_preference": note, "all_preferences": user_preferences_store[user_id]}

    return [
        search_restaurants, get_menu, add_to_cart, view_cart,
        update_cart_item, remove_from_cart, preview_order, place_order,
        track_order, cancel_order, save_user_preference
    ]
