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
def _compact_dish(d: Any) -> Any:
    if not isinstance(d, dict):
        return d
    keep = (
        "id", "dish_id", "name", "price", "price_inr",
        "is_veg", "diet", "allergens", "category", "spice_level", "is_available",
    )
    return {k: d[k] for k in keep if k in d and d[k] is not None}


def _compact_search_result(res: Any, max_restaurants: int = 5) -> Any:
    if not isinstance(res, dict):
        return res
    out = dict(res)
    keep_rest = (
        "id", "restaurant_id", "name", "city", "cuisine", "cuisines",
        "rating", "avg_cost_for_two", "price_for_two",
        "eta_mins", "delivery_time_mins", "is_open", "is_veg_only", "veg_only",
    )
    for list_key in ("restaurants", "results", "items"):
        if isinstance(out.get(list_key), list):
            raw_list = out[list_key]
            compact_list = []
            for r in raw_list[:max_restaurants]:
                if isinstance(r, dict):
                    item = {k: r[k] for k in keep_rest if k in r and r[k] is not None}
                    for dish_key in ("matching_dishes", "dishes", "top_dishes"):
                        if isinstance(r.get(dish_key), list):
                            item[dish_key] = [_compact_dish(d) for d in r[dish_key][:3]]
                    compact_list.append(item)
                else:
                    compact_list.append(r)
            out[list_key] = compact_list
            if len(raw_list) > max_restaurants:
                out["truncated_from"] = len(raw_list)
            break
    return out


def _compact_menu_result(res: Any, max_dishes: int = 15) -> Any:
    if not isinstance(res, dict):
        return res
    out = dict(res)
    for list_key in ("dishes", "items", "menu"):
        val = out.get(list_key)
        if isinstance(val, list):
            out[list_key] = [_compact_dish(d) for d in val[:max_dishes]]
            if len(val) > max_dishes:
                out["truncated_from"] = len(val)
            return out
        if isinstance(val, dict):
            compact_cats: Dict[str, Any] = {}
            remaining = max_dishes
            for cat, dishes in val.items():
                if remaining <= 0:
                    break
                if isinstance(dishes, list):
                    sliced = dishes[:remaining]
                    compact_cats[cat] = [_compact_dish(d) for d in sliced]
                    remaining -= len(sliced)
            out[list_key] = compact_cats
            return out
    return out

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
            result = await mcp_search_restaurants(
                query=query, cuisine=cuisine, diet=diet, max_price=max_price, min_rating=min_rating,
                max_eta_mins=max_eta_mins, spice_level=spice_level, open_only=open_only, city=city,
                user_lat=user_lat, user_lng=user_lng
            )
            return _compact_search_result(result)
        finally:
            current_mcp_user_id.reset(token)


    @tool
    async def get_menu(restaurant_id: str) -> Dict[str, Any]:
        """Get restaurant menu."""
        token = current_mcp_user_id.set(user_id)
        try:
            result = await mcp_get_menu(restaurant_id=restaurant_id)
            return _compact_menu_result(result)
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
