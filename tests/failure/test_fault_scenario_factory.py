"""Test that the factory splits the ``[wtf]`` table as scenario expectes."""

from types import SimpleNamespace
from typing import Any

import pytest

from lightwin.failures import fault_scenario
from lightwin.failures.fault_scenario import FaultScenarioFactory
from lightwin.optimisation.design_space_config import DesignSpaceCalculated
from lightwin.optimisation.wtf_config import KOutOfN, Manual

pytestmark = pytest.mark.smoke


def _factory(
    monkeypatch: pytest.MonkeyPatch, n_scenarios: int
) -> tuple[FaultScenarioFactory, list[dict[str, Any]]]:
    """Make a factory whose scenarios are recorded instead of created."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        fault_scenario,
        "FaultScenario",
        lambda **kwargs: calls.append(kwargs) or SimpleNamespace(**kwargs),
    )
    accelerators = {
        i: [SimpleNamespace(is_unpickled=True)] for i in range(n_scenarios + 1)
    }
    factory = FaultScenarioFactory(
        accelerators, SimpleNamespace(), DesignSpaceCalculated()
    )
    return factory, calls


def test_manual_table_is_split(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check that ``failed`` and ``compensating_manual`` are extracted."""
    factory, calls = _factory(monkeypatch, 2)
    wtf = Manual(
        strategy="manual",
        id_nature="name",
        failed=[[["FM1"]], [["FM2"]]],
        compensating_manual=[[["FM3"]], [["FM4"]]],
    )
    factory.create(wtf)

    assert [c["fault_idx"] for c in calls] == [[["FM1"]], [["FM2"]]]
    assert [c["comp_idx"] for c in calls] == [[["FM3"]], [["FM4"]]]
    for call in calls:
        assert "failed" not in call["wtf"]
        assert "compensating_manual" not in call["wtf"]
        assert call["wtf"]["strategy"] == "manual"


def test_automatic_strategy_has_no_compensating_cavities(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check that ``comp_idx`` is ``None`` when it is not manual."""
    factory, calls = _factory(monkeypatch, 2)
    factory.create(KOutOfN(id_nature="name", failed=[["FM1"], ["FM2"]], k=3))

    assert [c["comp_idx"] for c in calls] == [None, None]
    assert calls[0]["wtf"]["k"] == 3


def test_number_of_scenarios_must_match(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check the mismatch between failures and accelerators is reported."""
    factory, _ = _factory(monkeypatch, 1)
    with pytest.raises(
        ValueError,
        match=(
            "We are creating 2 FaultScenarios, but we have 1 non-reference "
            "groups of Accelerators."
        ),
    ):
        factory.create(
            KOutOfN(id_nature="name", failed=[["FM1"], ["FM2"]], k=3)
        )


def test_table_is_not_modified(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check that popping ``failed`` happens on a copy."""
    factory, _ = _factory(monkeypatch, 1)
    wtf = KOutOfN(id_nature="name", failed=[["FM1"]], k=3)
    factory.create(wtf)
    assert wtf.failed == [["FM1"]]
