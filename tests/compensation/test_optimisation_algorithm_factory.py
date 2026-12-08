"""Test how the optimisation algorithms are created from the ``wtf``."""

import inspect
from types import SimpleNamespace
from typing import Any

import pytest

from lightwin.optimisation.algorithms.factory import (
    ALGORITHM_SELECTOR,
    OptimisationAlgorithmFactory,
)
from lightwin.optimisation.wtf_config import (
    CorrectorAtExit,
    Global,
    GlobalDownstream,
    KOutOfN,
    LNeighboringLattices,
    Manual,
)

pytestmark = pytest.mark.smoke

_PASSED = {"optimisation_algorithm_kwargs", "history_kwargs"}


def _factory(**kwargs) -> OptimisationAlgorithmFactory:
    """Create a factory with stand-ins for the heavy objects."""
    return OptimisationAlgorithmFactory(
        "downhill_simplex",
        beam_calculator=SimpleNamespace(cavity_settings_factory="csf"),
        reference_simulation_output="ref",
        accelerator_id="id",
        **kwargs,
    )


def _create(factory: OptimisationAlgorithmFactory) -> dict[str, Any]:
    """Give the keyword arguments received by the algorithm."""
    return factory.create(
        compensating_elements=[],
        objective_factory="obj",
        design_space="ds",
        subset_elts="elts",
    )


def test_only_the_algorithm_entries_are_passed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check that the rest of the ``wtf`` table is not forwarded."""
    factory = _factory(
        optimisation_algorithm_kwargs={"options": {"disp": False}},
        history_kwargs={"folder": None},
    )
    monkeypatch.setattr(factory, "_class", lambda **kwargs: kwargs)
    received = _create(factory)

    assert received["optimisation_algorithm_kwargs"] == {
        "options": {"disp": False}
    }
    assert received["history_kwargs"] == {"folder": None}
    assert not {"strategy", "k", "id_nature"} & received.keys()


def test_unset_entries_are_not_passed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check that the algorithm defaults apply to missing entries."""
    factory = _factory()
    monkeypatch.setattr(factory, "_class", lambda **kwargs: kwargs)
    received = _create(factory)
    assert not _PASSED & received.keys()


def _explicit_parameters(cls: type) -> set[str]:
    """Collect the named parameters of every ``__init__`` of a class."""
    names: set[str] = set()
    for klass in cls.__mro__:
        init = klass.__dict__.get("__init__")
        if init is None:
            continue
        names |= set(inspect.signature(init).parameters)
    return names


@pytest.mark.parametrize(
    "algorithm", set(ALGORITHM_SELECTOR.values()), ids=lambda c: c.__name__
)
def test_no_algorithm_expects_other_wtf_entries(algorithm: type) -> None:
    """Check that dropping the other ``wtf`` entries changes nothing."""
    models = (
        KOutOfN,
        LNeighboringLattices,
        CorrectorAtExit,
        Global,
        GlobalDownstream,
        Manual,
    )
    wtf_entries = {name for model in models for name in model.model_fields}
    assert not (wtf_entries - _PASSED) & _explicit_parameters(algorithm)
