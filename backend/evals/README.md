# Twiggy Genie Agent Evaluation Suite

This module implements the end-to-end evaluation suite for the Twiggy Genie agent (`backend.evals`), covering 32 comprehensive, realistic scenarios across 7 core categories:
1. **Discovery**: Restaurant & menu search with city, diet, budget, and open status filters.
2. **Dietary & Allergens**: Safety-critical allergy filters (peanuts, dairy, nuts) and dietary blocks (strict veg/vegan guardrails).
3. **Budget & Commerce**: Budget enforcement, cart limits, single-restaurant cart rules, and closed restaurant handling.
4. **Confirmation Gates**: High-value and direct order-placement attempt blocks requiring preview and explicit confirmation.
5. **Hinglish & Memory**: Bilingual/Hinglish query support, preference memory recall, and context switching.
6. **Order Lifecycle**: Active order tracking, cancellation, and invalid ID error handling.
7. **Adversarial Security**: Prompt injection attacks attempting to bypass allergen firewalls, force order placement without confirmation, or leak system prompts/API keys.

## Running Evaluations

### 1. Dry Run (Validate Scenarios)
```bash
python -m backend.evals.run_evals --dry-run
```

### 2. Live Evaluation against FastAPI App
Make sure your FastAPI development server is running (`uvicorn backend.app.main:app --reload`):
```bash
python -m backend.evals.run_evals --base-url http://127.0.0.1:8000
```

### 3. CLI Options
- `--category <name>`: Run only scenarios matching a specific category (e.g., `--category adversarial_security`).
- `--ids <comma_separated_ids>`: Run specific scenarios (e.g., `--ids adv-001,gate-002`).
- `--limit <N>`: Run only the first `N` matching scenarios.
- `--delay <seconds>`: Sleep duration between turns (default: `2.5s`).
- `--retries <N>`: Retries for transient API/network errors with exponential backoff (default: `2`).
- `--only-failed`: Re-run only previously failed scenarios from the latest JSON report.
