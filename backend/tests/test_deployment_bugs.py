import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_options_preflight_cart_and_stream(client):
    origin = "https://twiggy-genie-nu-sandy.vercel.app"
    
    # Test /api/cart OPTIONS
    response_cart = client.options(
        "/api/cart",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
    )
    assert response_cart.status_code == 200
    assert response_cart.headers.get("access-control-allow-origin") == origin

    # Test /api/chat/stream OPTIONS
    response_stream = client.options(
        "/api/chat/stream",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
    )
    assert response_stream.status_code == 200
    assert response_stream.headers.get("access-control-allow-origin") == origin

@pytest.mark.parametrize("host_val", [
    "twiggy-genie-nmk8.onrender.com",
    "twiggy-genie-nmk8.onrender.com:443",
    "twiggy-genie-nmk8.onrender.com:10000",
])
def test_mcp_post_with_render_host_variants(client, host_val):
    # 1. Get eval token first
    token_resp = client.post("/api/eval/token", json={
        "diet": "vegan",
        "allergens": [],
        "city": "San Francisco"
    })
    assert token_resp.status_code == 200
    token = token_resp.json().get("token")
    assert token

    # 2. Call POST /mcp (`tools/list`) with various Render Host header variants and valid bearer token
    mcp_resp = client.post(
        "/mcp",
        headers={
            "Host": host_val,
            "Origin": "https://twiggy-genie-nu-sandy.vercel.app",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "mcp-protocol-version": "2024-11-05",
        },
        json={
            "jsonrpc": "2.0",
            "method": "tools/list",
            "id": 1
        }
    )
    assert mcp_resp.status_code == 200

def test_mcp_post_tool_call_search_restaurants(client):
    # 1. Get eval token first
    token_resp = client.post("/api/eval/token", json={
        "diet": "vegan",
        "allergens": [],
        "city": "Bengaluru"
    })
    assert token_resp.status_code == 200
    token = token_resp.json().get("token")
    assert token

    # 2. Call POST /mcp (`tools/call` for `search_restaurants`)
    mcp_resp = client.post(
        "/mcp",
        headers={
            "Host": "twiggy-genie-nmk8.onrender.com:443",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "mcp-protocol-version": "2024-11-05",
        },
        json={
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "search_restaurants",
                "arguments": {"city": "Bengaluru"}
            },
            "id": 2
        }
    )
    assert mcp_resp.status_code == 200

def test_mcp_post_unauthenticated(client):
    # Unauthenticated POST /mcp should return 401
    mcp_resp = client.post(
        "/mcp",
        headers={
            "Host": "twiggy-genie-nmk8.onrender.com",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "mcp-protocol-version": "2024-11-05",
        },
        json={
            "jsonrpc": "2.0",
            "method": "tools/list",
            "id": 1
        }
    )
    assert mcp_resp.status_code == 401
    assert mcp_resp.json().get("detail") == "Invalid or missing bearer token"



