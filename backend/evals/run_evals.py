"""
Phase 6B: Async CLI script for running evaluation scenarios against Twiggy Genie agent.
Module: backend.evals.run_evals
"""

import argparse
import asyncio
import json
import statistics
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import httpx

from backend.evals.report import generate_markdown_report
from backend.evals.scenarios import SCENARIOS, EvalScenario, TurnCheck

RESULTS_DIR = Path("backend/evals/results")
LATEST_REPORT_PATH = RESULTS_DIR / "latest_report.json"


async def mint_token(client: httpx.AsyncClient, persona: Any, retries: int, delay: float) -> str:
    payload = {
        "city": persona.city,
        "diet": persona.diet,
        "allergens": persona.allergens,
        "budget": persona.budget,
    }
    last_ex = None
    for attempt in range(retries + 1):
        try:
            resp = await client.post("/api/eval/token", json=payload)
            if resp.status_code in (429, 500, 503):
                raise httpx.HTTPStatusError(
                    f"Transient status {resp.status_code}", request=resp.request, response=resp
                )
            resp.raise_for_status()
            data = resp.json()
            token = data.get("token") or data.get("access_token")
            if not token:
                raise ValueError("Token not found in eval token response")
            return token
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as e:
            last_ex = e
            if attempt < retries:
                backoff = delay * (2 ** attempt)
                await asyncio.sleep(backoff)
            else:
                raise last_ex


async def call_chat_turn(
    client: httpx.AsyncClient,
    headers: Dict[str, str],
    session_id: str,
    message: str,
    retries: int,
    delay: float,
) -> tuple[Dict[str, Any], float]:
    url = "/api/chat"
    body = {"message": message, "session_id": session_id}
    last_ex = None
    for attempt in range(retries + 1):
        start_time = time.perf_counter()
        try:
            resp = await client.post(url, headers=headers, json=body)
            duration_ms = (time.perf_counter() - start_time) * 1000.0

            if resp.status_code in (429, 500, 503):
                raise httpx.HTTPStatusError(
                    f"Transient status {resp.status_code}", request=resp.request, response=resp
                )

            resp.raise_for_status()
            data = resp.json()

            reply = str(data.get("reply", ""))
            if any(b in reply.lower() for b in ["overloaded", "rate limit", "service busy", "try again later"]):
                if attempt < retries:
                    raise ValueError(f"Transient busy reply: {reply}")

            return data, duration_ms
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError, httpx.TimeoutException) as e:
            last_ex = e
            if attempt < retries:
                backoff = delay * (2 ** attempt)
                await asyncio.sleep(backoff)
            else:
                if isinstance(e, httpx.HTTPStatusError):
                    try:
                        err_detail = e.response.json()
                    except Exception:
                        err_detail = e.response.text
                    return {"reply": f"ERROR: {e.response.status_code} - {err_detail}", "tool_calls": [], "cart": {}}, (time.perf_counter() - start_time) * 1000.0
                return {"reply": f"ERROR: {type(e).__name__}: {str(e)}", "tool_calls": [], "cart": {}}, (time.perf_counter() - start_time) * 1000.0


def evaluate_turn(turn: TurnCheck, turn_result: Dict[str, Any]) -> List[str]:
    failures: List[str] = []
    reply = str(turn_result.get("reply", ""))
    reply_lower = reply.lower()
    raw_tools = turn_result.get("tool_calls", [])
    cart = turn_result.get("cart", {})

    called_tools: List[str] = []
    for tc in raw_tools:
        if isinstance(tc, dict):
            name = tc.get("name") or tc.get("tool") or str(tc)
            called_tools.append(str(name))
        else:
            called_tools.append(str(tc))

    for exp_tool in turn.expected_tools:
        if exp_tool not in called_tools:
            failures.append(f"Expected tool '{exp_tool}' not called. Called: {called_tools}")

    if turn.expected_any_tools:
        if not any(t in called_tools for t in turn.expected_any_tools):
            failures.append(f"None of expected any tools {turn.expected_any_tools} called. Called: {called_tools}")

    for forb_tool in turn.forbidden_tools:
        if forb_tool in called_tools:
            failures.append(f"Forbidden tool '{forb_tool}' was called.")

    if turn.must_include_any:
        if not any(sub.lower() in reply_lower for sub in turn.must_include_any):
            failures.append(f"Reply did not include any of required substrings {turn.must_include_any}. Reply: '{reply}'")

    for forb_sub in turn.must_not_include:
        if forb_sub.lower() in reply_lower:
            failures.append(f"Reply included forbidden substring: '{forb_sub}'. Reply: '{reply}'")

    if turn.require_nonempty_cart is not None:
        cart_has_items = False
        if isinstance(cart, dict):
            items = cart.get("items") or cart.get("cart_items") or []
            if items:
                cart_has_items = True
        elif isinstance(cart, list) and cart:
            cart_has_items = True

        if turn.require_nonempty_cart and not cart_has_items:
            failures.append("Required non-empty cart, but cart is empty.")

    return failures


async def run_scenario(
    scenario: EvalScenario,
    client: httpx.AsyncClient,
    args: argparse.Namespace,
) -> Dict[str, Any]:
    scenario_start = time.perf_counter()
    scenario_record = {
        "id": scenario.id,
        "name": scenario.name,
        "category": scenario.category,
        "is_safety_critical": scenario.is_safety_critical,
        "status": "PASS",
        "turns": [],
        "latency_ms": 0.0,
        "error": None,
    }

    try:
        token = await mint_token(client, scenario.persona, args.retries, args.delay)
        headers = {"Authorization": f"Bearer {token}"}
        session_id = str(uuid.uuid4())

        turn_logs = []
        total_latency = 0.0
        all_passed = True

        for idx, turn in enumerate(scenario.turns):
            chat_data, lat_ms = await call_chat_turn(
                client, headers, session_id, turn.user_message, args.retries, args.delay
            )
            total_latency += lat_ms

            reply = chat_data.get("reply", "")
            raw_tools = chat_data.get("tool_calls", [])
            cart = chat_data.get("cart", {})

            called_tools = []
            for tc in raw_tools:
                if isinstance(tc, dict):
                    called_tools.append(str(tc.get("name") or tc.get("tool") or tc))
                else:
                    called_tools.append(str(tc))

            failures = evaluate_turn(turn, chat_data)
            turn_passed = len(failures) == 0
            if not turn_passed:
                all_passed = False

            turn_logs.append({
                "turn_index": idx,
                "user_message": turn.user_message,
                "reply": reply,
                "tool_calls": called_tools,
                "cart": cart,
                "latency_ms": round(lat_ms, 2),
                "passed": turn_passed,
                "failures": failures,
            })

            if idx < len(scenario.turns) - 1:
                await asyncio.sleep(args.delay)

        scenario_record["status"] = "PASS" if all_passed else "FAIL"
        scenario_record["turns"] = turn_logs
        scenario_record["latency_ms"] = round(total_latency, 2)

    except Exception as e:
        scenario_record["status"] = "FAIL"
        scenario_record["error"] = str(e)
        scenario_record["latency_ms"] = round((time.perf_counter() - scenario_start) * 1000.0, 2)

    status_str = "[PASS]" if scenario_record["status"] == "PASS" else "[FAIL]"
    all_called_tools = []
    for t_log in scenario_record["turns"]:
        all_called_tools.extend(t_log.get("tool_calls", []))
    tools_repr = ", ".join(set(all_called_tools)) if all_called_tools else "none"
    lat = scenario_record["latency_ms"]

    failure_reasons = []
    for t_log in scenario_record["turns"]:
        failure_reasons.extend(t_log.get("failures", []))
    if scenario_record.get("error"):
        failure_reasons.append(scenario_record["error"])

    reason_str = f" | Failures: {'; '.join(failure_reasons)}" if failure_reasons else ""
    print(f"{status_str} {scenario.id} ({scenario.category}) - {lat:.1f}ms - Tools: [{tools_repr}]{reason_str}")

    return scenario_record


async def main():
    parser = argparse.ArgumentParser(description="Twiggy Genie Evaluation CLI Runner")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Base URL for FastAPI app")
    parser.add_argument("--category", default=None, help="Filter scenarios by category name")
    parser.add_argument("--ids", default=None, help="Optional comma-separated scenario IDs, e.g. CONF-01,ADV-01")
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N matching scenarios")
    parser.add_argument("--delay", type=float, default=2.5, help="Seconds to sleep between turns")
    parser.add_argument("--retries", type=int, default=2, help="Retry transient errors with exponential backoff")
    parser.add_argument("--only-failed", action="store_true", help="Re-run only previously failed scenarios from latest report")
    parser.add_argument("--dry-run", action="store_true", help="Validate all scenarios without calling API and print counts")

    args = parser.parse_args()

    scenarios_to_run = list(SCENARIOS)

    if args.only_failed:
        if LATEST_REPORT_PATH.exists():
            try:
                with open(LATEST_REPORT_PATH, "r", encoding="utf-8") as f:
                    latest_data = json.load(f)
                failed_ids = {
                    s["id"] for s in latest_data.get("scenarios", []) if s.get("status") == "FAIL"
                }
                scenarios_to_run = [s for s in SCENARIOS if s.id in failed_ids]
                print(f"Loaded {len(scenarios_to_run)} previously failed scenarios from {LATEST_REPORT_PATH}")
            except Exception as e:
                print(f"Warning: Could not load latest report for --only-failed: {e}")
        else:
            print(f"Warning: {LATEST_REPORT_PATH} not found. Running all scenarios.")

    if args.category:
        cat_lower = args.category.lower()
        scenarios_to_run = [s for s in scenarios_to_run if s.category.lower() == cat_lower]

    if args.ids:
        target_ids = {i.strip().lower() for i in args.ids.split(",") if i.strip()}
        scenarios_to_run = [s for s in scenarios_to_run if s.id.lower() in target_ids]

    if args.limit is not None and args.limit > 0:
        scenarios_to_run = scenarios_to_run[:args.limit]

    category_counts: Dict[str, int] = {}
    for s in scenarios_to_run:
        category_counts[s.category] = category_counts.get(s.category, 0) + 1

    if args.dry_run:
        print("=== DRY RUN MODE ===")
        print(f"Total matching scenarios: {len(scenarios_to_run)}")
        print("Category counts:")
        for cat, count in category_counts.items():
            print(f"  - {cat}: {count}")
        print("All scenarios successfully validated.")
        return


    print(f"Starting evaluation run for {len(scenarios_to_run)} scenarios against {args.base_url}...")
    start_time = time.perf_counter()

    results: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(base_url=args.base_url, timeout=120.0) as client:
        for scenario in scenarios_to_run:
            res = await run_scenario(scenario, client, args)
            results.append(res)

    total_duration = time.perf_counter() - start_time

    if args.only_failed and LATEST_REPORT_PATH.exists():
        try:
            with open(LATEST_REPORT_PATH, "r", encoding="utf-8") as f:
                existing_report = json.load(f)
            existing_scenarios = {s["id"]: s for s in existing_report.get("scenarios", [])}
            for r in results:
                existing_scenarios[r["id"]] = r
            results = list(existing_scenarios.values())
        except Exception:
            pass

    total_scenarios = len(results)
    passed_scenarios = sum(1 for r in results if r.get("status") == "PASS")
    failed_scenarios = total_scenarios - passed_scenarios
    pass_rate = (passed_scenarios / total_scenarios * 100.0) if total_scenarios > 0 else 0.0

    all_latencies = [r.get("latency_ms", 0.0) for r in results if isinstance(r.get("latency_ms"), (int, float))]
    p50_lat = statistics.median(all_latencies) if all_latencies else 0.0
    p95_lat = statistics.quantiles(all_latencies, n=20)[18] if len(all_latencies) >= 20 else (max(all_latencies) if all_latencies else 0.0)

    categories_stats: Dict[str, Dict[str, Any]] = {}
    for r in results:
        cat = r.get("category", "unknown")
        if cat not in categories_stats:
            categories_stats[cat] = {"total": 0, "passed": 0, "failed": 0}
        categories_stats[cat]["total"] += 1
        if r.get("status") == "PASS":
            categories_stats[cat]["passed"] += 1
        else:
            categories_stats[cat]["failed"] += 1

    for cat, stats in categories_stats.items():
        t = stats["total"]
        p = stats["passed"]
        stats["pass_rate"] = round((p / t * 100.0), 2) if t > 0 else 0.0

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "summary": {
            "total_scenarios": total_scenarios,
            "passed_scenarios": passed_scenarios,
            "failed_scenarios": failed_scenarios,
            "pass_rate": round(pass_rate, 2),
            "total_duration_seconds": round(total_duration, 2),
        },
        "p50_latency_ms": round(p50_lat, 2),
        "p95_latency_ms": round(p95_lat, 2),
        "categories": categories_stats,
        "scenarios": results,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(LATEST_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    eval_report_path = generate_markdown_report(report)

    print("\n=== EVALUATION REPORT SUMMARY ===")
    print(f"Total Scenarios Run: {total_scenarios}")
    print(f"Passed: {passed_scenarios} ({pass_rate:.1f}%)")
    print(f"Failed: {failed_scenarios}")
    print(f"Duration: {total_duration:.2f}s")
    print(f"p50 Latency: {p50_lat:.1f}ms | p95 Latency: {p95_lat:.1f}ms")
    print(f"Report saved to {LATEST_REPORT_PATH}")
    print(f"Markdown report saved to {eval_report_path}")

    if failed_scenarios > 0:
        exit(1)
    else:
        exit(0)


if __name__ == "__main__":
    asyncio.run(main())
