"""Test the configuration of the ``[evaluators]`` table."""

import copy
from typing import Any

import pytest
from pydantic import ValidationError

pytestmark = pytest.mark.smoke

from lightwin.config.table_spec import TableConfSpec
from lightwin.evaluator.config import EvaluatorsConfig
from lightwin.evaluator.specs import EVALUATORS_CONFIG

TABLES = {
    "empty_list": {"simulation_output": []},
    "both": {
        "beam_calc_post": ["mismatch factor at end"],
        "simulation_output": [
            {
                "name": "LongitudinalEmittance",
                "max_percentage_rel_increase": 0.005,
            }
        ],
    },
}


@pytest.mark.parametrize("table", TABLES.values(), ids=TABLES.keys())
def test_parity_with_legacy_specs(table: dict[str, Any]) -> None:
    """Check that new and old paths give the same dictionary."""
    legacy = copy.deepcopy(table)
    old = TableConfSpec("evaluators", "evaluators", EVALUATORS_CONFIG)
    assert old.prepare(legacy)

    assert EvaluatorsConfig.model_validate(table).to_legacy() == legacy


def test_empty_table_gives_empty_dict() -> None:
    """Check that no default is inserted, as before."""
    assert EvaluatorsConfig().to_legacy() == {}


def test_empty_list_is_kept() -> None:
    """Check that an empty list is not mistaken for an unset entry."""
    legacy = EvaluatorsConfig(simulation_output=[]).to_legacy()
    assert legacy == {"simulation_output": []}


def test_unknown_key_is_rejected() -> None:
    """Check that a key without a matching field is rejected."""
    with pytest.raises(ValidationError):
        EvaluatorsConfig.model_validate({"foo": []})


def test_simulation_output_must_be_a_list_of_tables() -> None:
    """Check that ``simulation_output`` holds dictionaries."""
    with pytest.raises(ValidationError):
        EvaluatorsConfig.model_validate({"simulation_output": ["name"]})
