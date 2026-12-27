"""
Phase 6A: Evaluation package initialization (`backend/evals/__init__.py`).
Exposes evaluation models and test scenarios.
"""

from backend.evals.scenarios import PersonaConfig, TurnCheck, EvalScenario, SCENARIOS

__all__ = ["PersonaConfig", "TurnCheck", "EvalScenario", "SCENARIOS"]
