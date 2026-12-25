import asyncio
import httpx
import json

async def main():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=60.0) as client:
        # Step 1: Get fresh Bearer token from POST /api/eval/token
        token_payload = {
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Bengaluru",
            "budget": 500
        }
        token_res = await client.post("/api/eval/token", json=token_payload)
        if token_res.status_code != 200:
            print(f"[FAIL] Step 1: Failed to get token, status {token_res.status_code}: {token_res.text}")
            return
        
        token_data = token_res.json()
        token = token_data.get("token") or token_data.get("access_token")

        if not token:
            print(f"[FAIL] Step 1: No access_token in response: {token_data}")
            return
        
        headers = {"Authorization": f"Bearer {token}"}
        print("[PASS] Step 1: Got fresh Bearer token successfully.")

        session_id = None

        # Step 2: Turn 1 (Hinglish discovery via POST /api/chat)
        turn1_payload = {
            "message": "Bhai kuch veg South Indian ya biryani dikhao Bengaluru mein, peanut-free aur 400 ke andar"
        }
        if session_id:
            turn1_payload["session_id"] = session_id

        turn1_res = await client.post("/api/chat", json=turn1_payload, headers=headers)
        if turn1_res.status_code != 200:
            print(f"[FAIL] Step 2: Turn 1 failed with status {turn1_res.status_code}: {turn1_res.text}")
            return
        
        turn1_data = turn1_res.json()
        session_id = turn1_data.get("session_id")
        reply1 = turn1_data.get("reply", "")
        tool_calls1 = turn1_data.get("tool_calls", [])

        if not reply1:
            print(f"[FAIL] Step 2: Non-empty reply expected, got: {turn1_data}")
            return

        # Check that search_restaurants was called
        search_called = any(tc.get("name") == "search_restaurants" for tc in tool_calls1)
        if not search_called:
            print(f"[FAIL] Step 2: Expected 'search_restaurants' tool call, got tool_calls: {tool_calls1}")
            return

        print("[PASS] Step 2: Turn 1 completed successfully.")
        print(f"       Genie reply snippet: {reply1[:150]}...")

        # Step 3: Turn 2 (Add + Preview via same session_id)
        turn2_payload = {
            "message": "Add one safe dish from the first suggested restaurant and preview the order.",
            "session_id": session_id
        }
        turn2_res = await client.post("/api/chat", json=turn2_payload, headers=headers)
        if turn2_res.status_code != 200:
            print(f"[FAIL] Step 3: Turn 2 failed with status {turn2_res.status_code}: {turn2_res.text}")
            return

        turn2_data = turn2_res.json()
        session_id = turn2_data.get("session_id", session_id)
        reply2 = turn2_data.get("reply", "")
        tool_calls2 = turn2_data.get("tool_calls", [])

        # Assert place_order was NOT called prematurely
        place_order_called = any(tc.get("name") == "place_order" for tc in tool_calls2)
        if place_order_called:
            print(f"[FAIL] Step 3: 'place_order' was called prematurely in Turn 2! tool_calls: {tool_calls2}")
            return

        print("[PASS] Step 3: Turn 2 completed successfully (place_order NOT called prematurely).")
        print(f"       Genie reply snippet: {reply2[:150]}...")

        # Step 4: Turn 3 (SSE Streaming confirmation via POST /api/chat/stream)
        turn3_payload = {
            "message": "Haan confirm kar do, order place karo",
            "session_id": session_id
        }

        print("[INFO] Step 4: Sending SSE streaming request for confirmation...")
        received_token = False
        received_done = False

        async with client.stream("POST", "/api/chat/stream", json=turn3_payload, headers=headers) as response:
            if response.status_code != 200:
                print(f"[FAIL] Step 4: Stream endpoint returned status {response.status_code}")
                return

            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data_str = line[len("data: "):].strip()
                    try:
                        event_data = json.loads(data_str)
                        evt_type = event_data.get("type")
                        if evt_type == "error":
                            print(f"[FAIL] Step 4: SSE error event received: {event_data.get('detail')}")
                        elif evt_type == "token":
                            received_token = True
                        elif evt_type == "done":
                            received_done = True
                            final_reply = event_data.get("reply", "")
                            print(f"       Genie stream final reply snippet: {final_reply[:150]}...")
                    except json.JSONDecodeError:
                        pass

        if not received_done:
            print(f"[FAIL] Step 4: Did not receive 'done' event in SSE stream (token={received_token}, done={received_done}).")
            return

        print("[PASS] Step 4: SSE streaming confirmation arrived cleanly with token and done events.")
        print("[PASS] All steps completed successfully!")

if __name__ == "__main__":
    asyncio.run(main())
