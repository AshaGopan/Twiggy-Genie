# Twiggy Genie Architecture & Engineering Walkthrough

> **Comprehensive Engineering & System Design Documentation** for Twiggy-Genie.

---

## 1. High-Level System Architecture Diagram

```mermaid
flowchart TD
    subgraph Client Layer
        Browser[Next.js 14 Frontend\n(Vercel Hosted)] -->|SSE Chat / Voice / UI| API[FastAPI Commerce API\n(Render Hosted)]
        External[MCP Client\n(Cursor / MCP Inspector)] -->|Streamable HTTP /mcp\nJWT Bearer Auth| MCP[MCP Server\n(FastMCP /stateless_http)]
    end

    subgraph Backend Application (FastAPI)
        API --> Auth[JWT Auth & /api/eval/token]
        API --> Agent[LangGraph Genie Agent\n(Groq LLM / OpenAI Compatible)]
        API --> Commerce[Commerce & Order Service]
        
        Agent -->|Tool Execution| MCP
        MCP --> Guardrails[Code Guardrails\n(Allergens, Diets, ₹2k Gate, Injection Filter)]
        Guardrails --> Commerce
    end

    subgraph Persistence & Simulation
        Commerce --> DB[(Neon Postgres Database)]
        Commerce --> Sim[Order Status Simulator\n(PLACED -> DELIVERED)]
    end
```

---

## 2. Component Breakdown & Core Services

### A. Authentication & Per-User Isolation
- **Auth-First Frontend Gate**: Mandatory Sign In / Sign Up UI requiring explicit user authentication before interacting with the app.
- **Clean Sign Out State Clearing**: Fully clears local auth tokens and session state without triggering automatic frontend `/api/eval/token` requests.
- **JWT & Bearer Auth**: Every API request and MCP session is authenticated via JWT tokens verifying user identity and permissions.
- **Evaluation Token (`POST /api/eval/token`)**: Designed strictly for automated evaluators and MCP testing clients. It provisions an isolated user record with custom dietary requirements (`diet`), food allergens (`allergens`), target city (`city`), and budget limit (`budget`), returning a bearer token.
- **Per-User Scoping (`ContextVar`)**: The MCP server uses `current_mcp_user_id` context variables to ensure database queries and cart sessions are strictly isolated per user.

### B. Commerce API & Order Lifecycle
- **Cart Management**: Enforces the **Single-Restaurant Rule** (users cannot mix items from multiple restaurants in a single active cart).
- **REST Orders API (`GET /api/orders`, `GET /api/orders/{order_id}`)**: Exposes endpoints for users to list their placed orders and fetch detailed order status.
- **Itemized Order Details (`OrderItem`)**: Orders store itemized quantities, dish names, unit prices, line totals, and special instructions, displayed live in the frontend order tracker.
- **ETA & Delivery Calculation**: Computes delivery time windows based on geographic proximity and restaurant preparation capacity.
- **Closed Restaurant Enforcement**: Validates restaurant operating hours before allowing menu retrieval or cart additions.
- **Order Lifecycle States**:
  $$\text{PLACED} \longrightarrow \text{ACCEPTED} \longrightarrow \text{PREPARING} \longrightarrow \text{OUT\_FOR\_DELIVERY} \longrightarrow \text{DELIVERED}$$
  *(Respecting `CANCELLED` status).*

### C. Model Context Protocol (MCP) Server (`backend/app/mcp_server.py`)
- **Transport**: Standard **Streamable HTTP** transport (`/mcp`) supporting JSON-RPC 2.0 tool discovery (`tools/list`) and invocation (`tools/call`).
- **Stateless Architecture**: Built with `FastMCP(stateless_http=True)` ensuring resilient scaling across stateless container replicas (Render).
- **Security & Headers**: Configured with explicit CORS middleware and allowed host validation to prevent DNS rebinding attacks (`421` misdirected requests).

---

## 3. Guardrails in Code (M5)

Twiggy-Genie implements strict safety guardrails directly in backend code (`backend/app/services/guardrails.py` and `commerce.py`):

| Guardrail | Enforcement Function / File | Description |
| :--- | :--- | :--- |
| **Allergen Firewall** | `check_allergen_firewall()` in `guardrails.py` | Inspects dish ingredients against user profile allergens (e.g., peanuts, dairy, nuts). Blocks cart addition and order placement if a match occurs. |
| **Dietary Compliance** | `check_diet_compliance()` in `guardrails.py` | Enforces strict dietary restrictions (Veg, Jain, Eggetarian, Non-Veg) preventing prohibited meats or animal derivatives from entering the cart. |
| **₹2,000 High-Value Gate** | `place_order()` in `commerce.py` | When cart total exceeds ₹2,000, requires explicit `high_value_confirmed: true` flag from user confirmation before execution. |
| **Closed Restaurant Block** | `add_to_cart()` / `preview_order()` | Rejects orders and cart additions for restaurants whose operating status is closed. |
| **Prompt Injection Defense** | `sanitize_catalog_text()` in `guardrails.py` | Sanitizes catalog descriptions to neutralize injection attempts (e.g., replacing malicious prompt overrides with `[FILTERED]` and enforcing the `catalog_note` trust boundary). |

---

## 4. Walkthrough Design Decisions

### Why `confirmation_id` Lives in Code
- **Security & Immutability**: The LLM agent is never trusted to calculate totals, construct prices, or finalize orders directly.
- **Server-Generated Tokens**: When a user requests an order preview (`preview_order`), the backend generates a single-use, unexpired `confirmation_id` tied to the cart hash and user ID with a 5-minute TTL (`OrderConfirmation` table).
- **Prevention of LLM Hallucination**: The `place_order` tool strictly requires this cryptographic `confirmation_id`. If the LLM tries to fabricate an order or bypass preview, the tool call fails instantly.

### How the Genie Agent Decides to Ask vs. Act
- **LangGraph Multi-Turn State Machine**: The agent evaluates user intent through a structured reasoning loop.
- **Clarification First**: If a prompt is ambiguous (e.g., "Get me some food"), the agent asks **one concise clarifying question** rather than guessing.
- **Mandatory Preview Gate**: Whenever items are ready, the agent executes `preview_order` to display the exact subtotal, delivery fee, ETA, and confirmation code before invoking `place_order`.

### Order State Simulator & Concurrency
- **Asynchronous Status Progression**: Placed orders automatically transition through lifecycle stages in background task loops or upon `track_order` queries, updating mock delivery coordinates.
- **Database Isolation**: Async SQLAlchemy session management (`AsyncSessionLocal`) with connection pooling ensures thread-safe and transaction-isolated cart/order mutations.

### Database Models & Startup Schema Migration (`backend/app/db/models.py`, `backend/app/db/session.py`)
- **New Columns & Tables**: Added `OrderItem` model in `backend/app/db/models.py` linking orders to itemized food details.
- **Startup Schema Migration (`backend/app/db/session.py`)**: Automatic table creation (`Base.metadata.create_all`) in the FastAPI application lifespan startup hook ensuring zero missing table errors on fresh deployments or test databases.
- **Auth / Token / Test Fixes**: Post-`9cafc65` patches resolved pytest database session isolation fallbacks and user uniqueness constraints in `backend/tests/test_auth_and_orders.py`.

---

## 5. What I'd Do Next (Roadmap)

1. **Populate Real Geographic Coordinates**: Integrate real Mapbox / Google Maps lat/lng distance calculation for precise multi-restaurant delivery fee pricing.
2. **Redis-Backed Rate Limiting**: Implement distributed rate limiting across MCP endpoints to protect against volumetric API abuse.
3. **Always-On Paid Hosting**: Upgrade production backend deployment to dedicated cloud instances to eliminate cold start latency.
4. **Payment Gateway Integration**: Add mock / sandbox Stripe or Razorpay checkout webhooks for end-to-end payment capture.
5. **LLM Evaluation Latency Optimization**: Optimize p95 prompt turn latency through prompt compression and streaming model output caching.
