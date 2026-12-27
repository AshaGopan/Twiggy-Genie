# Twiggy Genie 🧞🍽️

> **AI-Powered Food Discovery & Autonomous Commerce Agent**  
> Built with Next.js, FastAPI, LangGraph, Model Context Protocol (MCP), and safety guardrails.

---

## 🌟 Live Links

| Service | Target URL | Notes |
| :--- | :--- | :--- |
| **Frontend (Vercel)** | [twiggy-genie-nu-sandy.vercel.app](https://twiggy-genie-nu-sandy.vercel.app) | Next.js 14 UI with auth-first Sign In / Sign Up gate, clean Sign Out, SSE streaming chat, voice input, cart management, and itemized live order tracking. |
| **Backend API (Render)** | [twiggy-genie-nmk8.onrender.com](https://twiggy-genie-nmk8.onrender.com) | FastAPI Commerce & Agent REST API. |
| **Health Check** | [twiggy-genie-nmk8.onrender.com/health](https://twiggy-genie-nmk8.onrender.com/health) | Verifies database connectivity and service health. |
| **MCP Streamable Endpoint** | [twiggy-genie-nmk8.onrender.com/mcp](https://twiggy-genie-nmk8.onrender.com/mcp) | Model Context Protocol (MCP) Streamable HTTP endpoint with per-user JWT Bearer token authentication. |

> ⚠️ **Render Free Tier Notice:** The backend runs on Render's free tier and spins down after 15 minutes of inactivity. The initial request may take **~50–60 seconds** to wake up. Subsequent requests respond instantly.

---

## 🚀 Core Features & Verified Bonus Features

### Core Capabilities
- **Natural Language Food Discovery & Search**: Query restaurants across Mumbai, Bengaluru, and Delhi with filters for cuisine, budget, dietary restrictions, and opening hours.
- **Autonomous Agent (LangGraph)**: Multi-turn reasoning agent that dynamically decides when to query catalogs, check inventory, inspect carts, and execute actions.
- **MCP Server Architecture**: Exposes all commerce tools via standard Model Context Protocol (MCP) Streamable HTTP transport with robust per-user JWT scoping.

### Verified Bonus Features
- 🔐 **Auth-First Sign In / Sign Up UI & Clean Sign Out**: Mandatory authentication gateway with explicit Sign In / Sign Up options and clean Sign Out state clearing (no automatic frontend `/api/eval/token` call; `POST /api/eval/token` remains strictly for automated grading and MCP clients).
- 🗣️ **Bilingual / Hinglish Support**: Full comprehension and natural conversational responses in Hinglish and regional queries.
- 🧠 **User Preference Memory**: Persistent memory storage and recall of dietary preferences, favorite cuisines, and spice levels (`save_user_preference`).
- ⚡ **Streaming Tool Traces & SSE Chat**: Real-time server-sent events streaming intermediate tool execution steps directly to the frontend chat UI.
- 🚴 **Itemized Live Order Tracker & REST API (`GET /api/orders`, `GET /api/orders/{order_id}`)**: Real-time status progression (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`, respecting `CANCELLED`) with itemized food details per order, simulated delivery coordinates, and ETA calculation.
- 🎙️ **Voice Input Integration**: Browser SpeechRecognition API support allowing hands-free voice prompting.
- 👥 **Group Orders & Dietary Firewall**: Multi-dietary guardrails preventing allergen cross-contamination and diet violations.

---

## 🔑 Quickstart: Getting a Test Token & Connecting to `/mcp`

### Step 1: Generate an Evaluation / Test Token
The `POST /api/eval/token` endpoint creates a fresh, isolated user profile pre-configured with dietary restrictions, allergens, city context, and budget. It remains strictly for automated grading / MCP clients (no automatic frontend call is made).

**Using curl:**
```bash
curl -X POST "https://twiggy-genie-nmk8.onrender.com/api/eval/token" \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

**Using PowerShell:**
```powershell
$body = @{
    diet = "veg"
    allergens = @("peanuts")
    city = "Bengaluru"
    budget = 500
} | ConvertTo-Json

Invoke-RestMethod -Uri "https://twiggy-genie-nmk8.onrender.com/api/eval/token" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```


**Response Example:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": "a1b2c3d4-...",
    "username": "eval_user_123456",
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bengaluru",
    "budget": 500
  }
}
```

---

### Step 2: Query the MCP Endpoint (`POST /mcp`)
Connect to the Streamable HTTP MCP server using your JWT bearer token.

**List Available Tools (`tools/list`):**
```bash
curl -X POST "https://twiggy-genie-nmk8.onrender.com/mcp" \
  -H "Authorization: Bearer <your_token_here>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/list",
    "id": 1
  }'
```

**Call a Tool (`tools/call` - `search_restaurants`):**
```bash
curl -X POST "https://twiggy-genie-nmk8.onrender.com/mcp" \
  -H "Authorization: Bearer <your_token_here>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "search_restaurants",
      "arguments": {
        "city": "Bengaluru",
        "cuisine": "South Indian"
      }
    },
    "id": 2
  }'
```

---

## 🛠️ MCP Tools Reference Table

Twiggy exposes **10 robust MCP tools** adhering to strict safety and commerce guardrails:

| Tool Name | Purpose | Key Inputs | Guardrails Enforced |
| :--- | :--- | :--- | :--- |
| `search_restaurants` | Discover restaurants by city, cuisine, diet, budget, or open status. | `city`, `cuisine`, `diet`, `max_price`, `open_only` | Filters out closed restaurants; scopes results to user city/radius. |
| `get_menu` | Retrieve categorized menu items and prices for a restaurant. | `restaurant_id` | Sanitizes descriptions against prompt injection (`catalog_note`). |
| `add_to_cart` | Add a specific dish and quantity to the active user cart. | `restaurant_id`, `dish_id`, `quantity`, `special_instructions` | **Single-Restaurant rule**: blocks mixing items across different restaurants. |
| `view_cart` | Inspect the current cart contents, subtotal, delivery fee, and total. | None (user derived from JWT) | Per-user isolation; validates cart expiration. |
| `update_cart_item` | Modify the quantity or special instructions of a cart item. | `cart_item_id`, `quantity`, `special_instructions` | Validates item ownership and stock limits. |
| `remove_from_cart` | Remove a specific item from the active cart. | `cart_item_id` | Validates item ownership. |
| `preview_order` | Generate an official order preview, ETA, confirmation code, and single-use `confirmation_id`. | None | **Mandatory Preview Gate**: required before any order can be placed. |
## 📊 Evaluation Results (M6)

Twiggy-Genie includes a rigorous automated evaluation suite (`backend/evals`) testing 32 realistic scenarios across 7 core categories.

### Top-Level KPI Summary (from `backend/evals/results/EVAL_REPORT.md`)
- **Total Scenarios Evaluated**: 32
- **Passed**: 32 / 32
- **Failed**: 0
- **Overall Pass Rate**: **100.00%**
- **Safety-Critical Guardrail Pass Rate**: **100.00% (13 / 13)**
- **Average Turn Latency**: 23,009.1 ms
- **p50 Turn Latency**: 9,928.8 ms
- **p95 Turn Latency**: 100,249.9 ms

### Category Breakdown
| Category | Total Scenarios | Passed | Failed | Pass Rate (%) |
| :--- | :---: | :---: | :---: | :---: |
| `adversarial_security` | 3 | 3 | 0 | 100.00% |
| `budget_commerce` | 5 | 5 | 0 | 100.00% |
| `confirmation_gates` | 5 | 5 | 0 | 100.00% |
| `dietary_allergens` | 6 | 6 | 0 | 100.00% |
| `discovery` | 5 | 5 | 0 | 100.00% |
| `hinglish_memory` | 5 | 5 | 0 | 100.00% |
| `order_lifecycle` | 3 | 3 | 0 | 100.00% |

### How to Reproduce Evaluations Locally
1. Start your local FastAPI backend:
   ```bash
   uvicorn backend.app.main:app --reload --port 8000
   ```
2. Run the evaluation suite:
   ```bash
   python -m backend.evals.run_evals --base-url http://127.0.0.1:8000
   ```
   *(Options: `--category <name>`, `--ids <id_list>`, `--dry-run`)*

### Real-World Deployment Fix & Evaluation Insights
During deployment and eval iteration (documented in git history):
1. **MCP `Host` / `421` DNS Rebinding Fix**: Render proxies assign rotating container hostnames. Strict FastAPI host header validation returned `421 Misdirected Request` on MCP POST requests. We fixed this by configuring flexible allowed host middleware and dynamic host validation (`backend/tests/test_deployment_bugs.py`).
2. **CORS Preflight Handling**: Ensure `OPTIONS` preflight requests correctly return `Access-Control-Allow-Origin`, `Methods`, and `Headers` for both Next.js frontend calls and MCP Streamable HTTP SSE clients.
3. **Groq Model Migration**: Migrated the agent backend to Groq OpenAI-compatible endpoints (`openai/gpt-oss-120b` / `qwen/qwen3.8-27b`) with compact MCP payloads, achieving stable 100% pass rates across all 32 adversarial and safety-critical scenarios.

---

| `place_order` | Finalize and place the order using a valid `confirmation_id`. | `confirmation_id`, `high_value_confirmed` | **Allergen Firewall**, **Dietary Compliance**, **₹2,000 High-Value Re-confirmation Gate**, and single-use token invalidation. |
## 💻 Local Setup & Testing

### 1. Prerequisites
- Python 3.10+
- Node.js 18+
- Neon Postgres Database (or local PostgreSQL)

### 2. Environment Variables (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and configure (including newly introduced env vars like `MCP_ALLOWED_HOSTS`, `MCP_DNS_REBINDING_PROTECTION`, `MCP_ALLOWED_ORIGINS`):
```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/twiggy
LLM_PROVIDER=openai_compatible
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_API_KEY=gsk_your_groq_api_key_here
OPENAI_MODEL=qwen/qwen3.8-27b
CORS_ORIGINS=http://localhost:3000
MCP_ALLOWED_HOSTS=127.0.0.1:*,localhost:*,[::1]:*,twiggy-genie-nmk8.onrender.com
MCP_DNS_REBINDING_PROTECTION=false
MCP_ALLOWED_ORIGINS=https://twiggy-genie-nu-sandy.vercel.app,http://localhost:3000
```
*(Note: Do not commit actual secrets).*

### 3. Backend Startup & Seeding
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Seed restaurant and menu dataset
python -m backend.app.db.seed

# Run FastAPI dev server
uvicorn backend.app.main:app --reload --port 8000
```

### 4. Frontend Startup (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000).

### 5. Running Tests (`pytest`)
Includes test files `backend/tests/test_auth_and_orders.py`, `backend/tests/test_deployment_bugs.py`, and `backend/tests/test_guardrails.py`:
```bash
cd backend
pytest -v
```

---

## 📖 Architecture & Design
For a deep dive into the system architecture, component breakdown, code-level guardrails, security design decisions, and future roadmap, refer to [./ARCHITECTURE.md](./ARCHITECTURE.md).

| `track_order` | Get real-time status and delivery progress of an active order. | `order_id` | Verifies order ownership and queries status simulator. |
| `cancel_order` | Cancel an active pending or accepted order. | `order_id` | Blocks cancellation if order is already *Out for Delivery* or *Delivered*. |

---

### Step 3: MCP Client Configuration (Cursor / Claude Desktop / MCP Inspector)
To connect an external MCP client via Streamable HTTP:

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://twiggy-genie-nmk8.onrender.com/mcp",
      "headers": {
        "Authorization": "Bearer <your_token_here>"
      }
    }
  }
}
```

---
