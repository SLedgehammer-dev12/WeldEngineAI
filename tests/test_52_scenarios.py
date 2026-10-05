"""
Pytest Test Suite for 52 Engineering Scenarios
Verifies 100% integrity across API 1104, ASME BPVC, Heat Input, and Audit Engines.
"""

import pytest
from tests.scenario_evaluator import run_all_scenarios

scenarios = run_all_scenarios()

@pytest.mark.parametrize(
    "scenario", 
    scenarios, 
    ids=[f"Scenario_{s['scenario_id']:02d}_{s['title'][:40].strip().replace(' ', '_')}" for s in scenarios]
)
def test_engineering_scenario(scenario):
    assert scenario["is_correct"] is True, (
        f"Senaryo {scenario['scenario_id']} ({scenario['title']}) Başarısız: "
        f"Beklenen: {scenario['expected']}, Alınan: {scenario['actual']}. "
        f"Detaylar: {scenario['details']}"
    )
