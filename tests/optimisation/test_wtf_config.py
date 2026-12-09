"""Test the configuration of the ``[wtf]`` table."""

import copy
import logging
from typing import Any, get_args

import pytest
from pydantic import TypeAdapter, ValidationError

pytestmark = pytest.mark.smoke

from lightwin.config.table_spec import TableConfSpec
from lightwin.failures.strategy import STRATEGIES_MAPPING
from lightwin.optimisation.wtf_config import (
    CorrectorAtExit,
    Global,
    GlobalDownstream,
    KOutOfN,
    LNeighboringLattices,
    Manual,
    WtfConfig,
)
from lightwin.optimisation.wtf_specs import WTF_CONFIGS, WTF_MONKEY_PATCHES

ADAPTER = TypeAdapter(WtfConfig)

_COMMON = {
    "id_nature": "name",
    "objective_preset": "EnergyPhaseMismatch",
    "optimisation_algorithm": "downhill_simplex",
    "optimisation_algorithm_kwargs": {"options": {"disp": False}},
}
TABLES = {
    "k_out_of_n": _COMMON
    | {"strategy": "k out of n", "failed": [["FM120"]], "k": 5, "shift": 0},
    "l_neighboring_lattices": _COMMON
    | {"strategy": "l neighboring lattices", "failed": [["FM11"]], "l": 3},
    "corrector_at_exit": _COMMON
    | {
        "strategy": "corrector at exit",
        "failed": [["FM120"]],
        "n_compensating": 2,
        "n_correctors": 2,
    },
    "manual": _COMMON
    | {
        "strategy": "manual",
        "failed": [[["FM11"]]],
        "compensating_manual": [[["FM9", "FM10", "FM12"]]],
    },
    "tiny": _COMMON
    | {
        "strategy": "k out of n",
        "id_nature": "cavity",
        "failed": [[11]],
        "index_offset": 1,
        "k": 3,
    },
    "systematic_study": _COMMON
    | {
        "strategy": "k out of n",
        "id_nature": "section",
        "automatic_study": "cryomodule failures",
        "failed": [1],
        "k": 4,
    },
    "history": _COMMON
    | {
        "strategy": "k out of n",
        "failed": [["FM11"]],
        "k": 3,
        "history_kwargs": {"folder": "optimization_history/", "x": None},
    },
}


def _validate(table: dict[str, Any]) -> Any:
    """Validate a table as ``process_config`` will."""
    return ADAPTER.validate_python(table)


@pytest.mark.parametrize("table", TABLES.values(), ids=TABLES.keys())
def test_parity_with_legacy_specs(table: dict[str, Any]) -> None:
    """Check that new and old paths give the same keys and values."""
    legacy = copy.deepcopy(table)
    old = TableConfSpec(
        "wtf",
        "wtf",
        WTF_CONFIGS,
        selectkey_n_default=("strategy", "k out of n"),
        monkey_patches=WTF_MONKEY_PATCHES,
    )
    assert old.prepare(legacy)

    new = _validate(table).to_legacy()

    # The offset is applied once, then reset
    assert legacy.keys() <= new.keys() | {"index_offset"}
    for key, value in legacy.items():
        if key == "index_offset":
            continue
        assert new[key] == value, key


@pytest.mark.parametrize(
    ("strategy", "extra", "expected"),
    [
        ("k out of n", {"k": 2}, KOutOfN),
        ("l neighboring lattices", {"l": 2}, LNeighboringLattices),
        (
            "corrector at exit",
            {"n_compensating": 1, "n_correctors": 2},
            CorrectorAtExit,
        ),
        ("global", {}, Global),
        ("global downstream", {}, GlobalDownstream),
    ],
)
def test_strategy_selects_the_model(
    strategy: str, extra: dict[str, Any], expected: type
) -> None:
    """Check that every non-manual strategy selects the right model."""
    table = {"strategy": strategy, "failed": [[5]]} | extra
    assert isinstance(_validate(table), expected)


def test_manual_selects_the_model() -> None:
    """Check that the ``manual`` strategy selects its model."""
    assert isinstance(_validate(TABLES["manual"]), Manual)


def test_strategy_defaults_to_k_out_of_n() -> None:
    """Check that a table without ``strategy`` is a ``k out of n``."""
    config = _validate({"failed": [[5]], "k": 2})
    assert isinstance(config, KOutOfN)
    assert config.strategy == "k out of n"


def test_unknown_strategy_is_rejected() -> None:
    """Check that an unknown strategy raises a ``ValidationError``."""
    with pytest.raises(ValidationError):
        _validate({"strategy": "foo", "failed": [[5]]})


def test_strategies_cover_the_mapping() -> None:
    """Check that every implemented strategy has a configuration."""
    models = (
        KOutOfN,
        LNeighboringLattices,
        CorrectorAtExit,
        Global,
        GlobalDownstream,
        Manual,
    )
    strategies = {
        value
        for model in models
        for value in get_args(model.model_fields["strategy"].annotation)
    }
    assert strategies == set(STRATEGIES_MAPPING)


def test_defaults_are_inserted() -> None:
    """Check the entries that the former code needed in every table."""
    legacy = _validate({"failed": [[5]], "k": 2}).to_legacy()
    assert legacy["id_nature"] == "element"
    assert legacy["objective_preset"] == "EnergyMismatch"
    assert legacy["optimisation_algorithm"] == "downhill_simplex"
    assert legacy["strategy"] == "k out of n"


def test_unset_optional_entries_are_not_in_legacy_dict() -> None:
    """Check that entries left to the consumers do not reach the dict."""
    legacy = _validate({"failed": [[5]], "k": 2}).to_legacy()
    for key in (
        "tie_politics",
        "shift",
        "automatic_study",
        "history_kwargs",
        "optimisation_algorithm_kwargs",
    ):
        assert key not in legacy


def test_nested_none_in_history_kwargs_is_kept() -> None:
    """Check that a ``None`` inside ``history_kwargs`` survives."""
    legacy = _validate(TABLES["history"]).to_legacy()
    assert legacy["history_kwargs"]["x"] is None


@pytest.mark.parametrize(
    ("table", "missing"),
    [
        (TABLES["k_out_of_n"], "k"),
        (TABLES["l_neighboring_lattices"], "l"),
        (TABLES["corrector_at_exit"], "n_correctors"),
        (TABLES["manual"], "compensating_manual"),
        (TABLES["k_out_of_n"], "failed"),
    ],
)
def test_mandatory_entries(table: dict[str, Any], missing: str) -> None:
    """Check that the entries without a sensible default are required."""
    table = {k: v for k, v in table.items() if k != missing}
    with pytest.raises(ValidationError):
        _validate(table)


def test_manual_needs_a_3d_list() -> None:
    """Check that ``failed`` must be a 3D list with ``manual``."""
    table = TABLES["manual"] | {"failed": [["FM11"]]}
    with pytest.raises(ValidationError):
        _validate(table)


def test_keys_of_other_strategies_are_rejected() -> None:
    """Check that a key unknown to the selected strategy is rejected."""
    with pytest.raises(ValidationError):
        _validate(TABLES["k_out_of_n"] | {"l": 3})
    with pytest.raises(ValidationError):
        _validate(TABLES["manual"] | {"shift": 1})


def test_index_offset_is_applied_then_reset() -> None:
    """Check that the offset shifts the indexes, once."""
    config = _validate(TABLES["tiny"])
    assert config.failed == [[10]]
    assert config.index_offset == 0
    assert _validate(config.to_legacy()).failed == [[10]]


def test_index_offset_applies_to_manual_compensating_cavities() -> None:
    """Check that ``compensating_manual`` is shifted too."""
    table = {
        "strategy": "manual",
        "id_nature": "cavity",
        "index_offset": 1,
        "failed": [[[2]]],
        "compensating_manual": [[[1, 3]]],
    }
    config = _validate(table)
    assert config.failed == [[[1]]]
    assert config.compensating_manual == [[[0, 2]]]


def test_index_offset_is_disregarded_for_names(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Check that names are not shifted, with a warning."""
    table = TABLES["k_out_of_n"] | {"index_offset": 1}
    with caplog.at_level(logging.WARNING):
        config = _validate(table)
    assert config.failed == [["FM120"]]
    assert "was disregarded" in caplog.text


def test_automatic_study_accepts_a_1d_list() -> None:
    """Check that ``failed`` can be 1D for an automatic study."""
    config = _validate(TABLES["systematic_study"])
    assert config.failed == [1]


def test_unknown_automatic_study_is_rejected() -> None:
    """Check that only the implemented automatic studies are accepted."""
    with pytest.raises(ValidationError):
        _validate(TABLES["k_out_of_n"] | {"automatic_study": "foo"})
