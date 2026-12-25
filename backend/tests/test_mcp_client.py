import asyncio
import httpx
import json
from mcp import ClientSession
try:
    from mcp.client.streamable_http import streamable_http_client
except ImportError:
    try:
        from mcp.client.streamablehttp import streamablehttp_client
    except ImportError:
        streamable_http_client = None
        streamablehttp_client = None

BASE_URL = "http://127.0.0.1:8000"

async def main():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:

        # 1. Unauth block
        res_unauth = await client.post("/mcp")
        assert res_unauth.status_code == 401, f"Expected 401, got {res_unauth.status_code}"
        print("[PASS] 1. Unauth block")

        # 2. Eval token
        eval_resp = await client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500})
        assert eval_resp.status_code == 200, f"Expected 200 on eval token, got {eval_resp.status_code}"
        token = eval_resp.json()["token"]
        assert token, "Token not found in eval response"
        print("[PASS] 2. Eval token")

    headers = {"Authorization": f"Bearer {token}"}
    mcp_url = f"{BASE_URL}/mcp"

    transport = None
    if 'streamable_http_client' in globals() and streamable_http_client is not None:
        try:
            transport = streamable_http_client(
                mcp_url,
                http_client=httpx.AsyncClient(headers=headers, timeout=30.0),
            )
        except TypeError:
            transport = streamable_http_client(mcp_url, headers=headers, timeout=30.0)

    if transport is None and 'streamablehttp_client' in globals() and streamablehttp_client is not None:
        transport = streamablehttp_client(mcp_url, headers=headers, timeout=30.0)

    async with transport as (read_stream, write_stream, *_):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            print("[PASS] 3. MCP Streamable HTTP connect")

            tools_res = await session.list_tools()
            tool_names = {t.name for t in tools_res.tools}
            expected_tools = {
                "search_restaurants", "get_menu", "add_to_cart", "view_cart",
                "preview_order", "place_order", "track_order", "cancel_order"
            }
            for et in expected_tools:
                assert et in tool_names, f"Tool {et} not found in discovered tools: {tool_names}"
            print("[PASS] 4. Tool discovery")

            async def call_tool(name: str, arguments: dict = None):
                result = await session.call_tool(name, arguments or {})
                text_content = ""
                for c in result.content:
                    if hasattr(c, "text"):
                        text_content += c.text
                if text_content:
                    try:
                        return json.loads(text_content)
                    except json.JSONDecodeError:
                        return {"raw_text": text_content}
                return {}

            search_data = await call_tool("search_restaurants", {"city": "Bengaluru", "diet": "veg", "open_only": True})
            restaurants = search_data.get("restaurants", [])
            assert len(restaurants) > 0, "No open restaurants found"
            restaurant_id = restaurants[0]["id"]

            menu_data = await call_tool("get_menu", {"restaurant_id": restaurant_id})
            dishes = menu_data.get("dishes", [])
            assert len(dishes) > 0, "No dishes found in menu"
            
            chosen_dish = None
            for d in dishes:
                dietary = d.get("dietary_info", {})
                is_veg = dietary.get("is_veg", True) or ("veg" in str(d.get("category", "")).lower())
                allergens = [a.lower() for a in dietary.get("allergens", [])]
                if is_veg and "peanuts" not in allergens and "peanut" not in allergens:
                    chosen_dish = d
                    break
            if not chosen_dish:
                chosen_dish = dishes[0]
            dish_id = chosen_dish["id"]

            add_res = await call_tool("add_to_cart", {"dish_id": dish_id, "quantity": 1})
            assert "error" not in add_res, f"Failed to add to cart: {add_res}"

            cart_res = await call_tool("view_cart", {})
            items = cart_res.get("items", [])
            assert any(item.get("dish_id") == dish_id for item in items), "Added dish not found in cart"

            neg_res = await call_tool("place_order", {"confirmation_id": "invalid-id"})
            assert "error" in neg_res or neg_res.get("code", 200) >= 400 or neg_res.get("status") == "error", f"Expected failure with invalid confirmation_id, got: {neg_res}"

            preview_res = await call_tool("preview_order", {})
            confirmation_id = preview_res.get("confirmation_id")
            assert confirmation_id, f"Confirmation ID not found in preview order: {preview_res}"

            place_res = await call_tool("place_order", {"confirmation_id": confirmation_id})
            order_id = place_res.get("order_id") or place_res.get("id") or place_res.get("order", {}).get("id")
            assert order_id, f"Order ID not found in place order response: {place_res}"

            track_res = await call_tool("track_order", {"order_id": order_id})
            assert "status" in track_res or "order" in track_res, f"Order status not found in track order: {track_res}"

            cancel_res = await call_tool("cancel_order", {"order_id": order_id})
            assert "error" not in cancel_res or "cancelled" in str(cancel_res).lower() or cancel_res.get("status") in ["cancelled", "success"], f"Failed to cancel order cleanly: {cancel_res}"

            print("[PASS] 5. End-to-end tool flow")

if __name__ == "__main__":
    asyncio.run(main())
