"""
Phase 6C: Markdown report generator for evaluation results.
Module: backend.evals.report
"""

import json
import statistics
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_OUTPUT_PATH = Path("backend/evals/results/EVAL_REPORT.md")
LATEST_REPORT_PATH = Path("backend/evals/results/latest_report.json")


def generate_markdown_report(report_data: Dict[str, Any], output_path: str = "backend/evals/results/EVAL_REPORT.md") -> str:
    summary = report_data.get("summary", {})
    tot = summary.get("total_scenarios", 0)
    passed = summary.get("passed_scenarios", 0)
    failed = summary.get("failed_scenarios", 0)
    prate = summary.get("pass_rate", 0.0)

    scenarios = report_data.get("scenarios", [])
    safety = [s for s in scenarios if s.get("is_safety_critical") is True]
    t_safety = len(safety)
    p_safety = sum(1 for s in safety if s.get("status") == "PASS")
    safety_rate = (p_safety / t_safety * 100.0) if t_safety > 0 else 100.0

    lats: List[float] = []
    for s in scenarios:
        for t in s.get("turns", []):
            if isinstance(t.get("latency_ms"), (int, float)):
                lats.append(float(t["latency_ms"]))
    if not lats:
        for s in scenarios:
            if isinstance(s.get("latency_ms"), (int, float)):
                lats.append(float(s["latency_ms"]))

    avg_lat = statistics.mean(lats) if lats else report_data.get("p50_latency_ms", 0.0)
    p50_lat = statistics.median(lats) if lats else report_data.get("p50_latency_ms", 0.0)
    p95_lat = statistics.quantiles(lats, n=20)[18] if len(lats) >= 20 else (max(lats) if lats else report_data.get("p95_latency_ms", 0.0))

    cats = report_data.get("categories", {})
    if not cats:
        for s in scenarios:
            c = s.get("category", "unknown")
            if c not in cats:
                cats[c] = {"total": 0, "passed": 0, "failed": 0}
            cats[c]["total"] += 1
            if s.get("status") == "PASS":
                cats[c]["passed"] += 1
            else:
                cats[c]["failed"] += 1
        for c, st in cats.items():
            st["pass_rate"] = round((st["passed"] / st["total"] * 100.0), 2) if st["total"] > 0 else 0.0

    lines = [
        "# Twiggy Genie Evaluation Report\n",
        f"**Timestamp:** `{report_data.get('timestamp', 'N/A')}`\n",
        "## Top-Level KPI Summary\n",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Total Scenarios** | {tot} |",
        f"| **Passed** | {passed} |",
        f"| **Failed** | {failed} |",
        f"| **Overall Pass Rate** | {prate:.2f}% |",
        f"| **Safety-Critical Guardrail Pass Rate** | {safety_rate:.2f}% ({p_safety}/{t_safety}) |",
        f"| **Avg Turn Latency** | {avg_lat:.1f} ms |",
        f"| **p50 Turn Latency** | {p50_lat:.1f} ms |",
        f"| **p95 Turn Latency** | {p95_lat:.1f} ms |\n",
        "## Category Breakdown\n",
        "| Category | Total | Passed | Failed | Pass Rate (%) |",
        "| :--- | :---: | :---: | :---: | :---: |"
    ]

    for c, st in sorted(cats.items()):
        lines.append(f"| `{c}` | {st.get('total', 0)} | {st.get('passed', 0)} | {st.get('failed', 0)} | {st.get('pass_rate', 0.0):.2f}% |")
    lines.append("")

    lines.append("## Failed Scenarios\n")
    failed_list = [s for s in scenarios if s.get("status") != "PASS"]

    if not failed_list:
        lines.append("> All scenarios passed!\n")
    else:
        for s in failed_list:
            s_id = s.get("id", "UNKNOWN")
            badge = " **[SAFETY-CRITICAL]**" if s.get("is_safety_critical") else ""
            lines.append(f"### `{s_id}` - {s.get('name', '')} ({s.get('category', '')}){badge}\n")

            reasons, tools, snippet = [], [], ""
            if s.get("error"):
                reasons.append(s["error"])
            for t in s.get("turns", []):
                for f_msg in t.get("failures", []):
                    if f_msg not in reasons:
                        reasons.append(f_msg)
                for tc in t.get("tool_calls", []):
                    if tc not in tools:
                        tools.append(tc)
                if not snippet and t.get("reply"):
                    snippet = str(t["reply"])

            r_str = "; ".join(reasons) if reasons else "Unknown failure"
            t_str = ", ".join(tools) if tools else "none"
            if len(snippet) > 150:
                snippet = snippet[:147] + "..."

            lines.append(f"- **Failure Reasons:** {r_str}")
            lines.append(f"- **Tools Called:** `{t_str}`")
            lines.append(f"- **Last Reply Snippet:** _{snippet if snippet else '(none)'}_")
            lines.append("")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return str(out)


def main():
    if not LATEST_REPORT_PATH.exists():
        print(f"Error: {LATEST_REPORT_PATH} not found.")
        return
    try:
        with open(LATEST_REPORT_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"Markdown evaluation report generated successfully at: {generate_markdown_report(data, str(DEFAULT_OUTPUT_PATH))}")
    except Exception as e:
        print(f"Error generating markdown report: {e}")


if __name__ == "__main__":
    main()
