"""Test that the plot factory understands the ``[plots]`` table."""

from types import SimpleNamespace
from typing import Any

import pytest

from lightwin.visualization import plot
from lightwin.visualization.config import PlotsConfig

pytestmark = pytest.mark.smoke


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict]]:
    """Record the plots instead of drawing them."""
    recorded: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(
        plot, "_build_plot_groups", lambda accelerators: [[object()]]
    )
    monkeypatch.setattr(
        plot,
        "_plot_preset",
        lambda preset, *accs, **kwargs: recorded.append((preset, kwargs)),
    )
    return recorded


def _accelerators() -> dict[int, list[Any]]:
    """Give the minimal accelerators mapping."""
    return {0: [SimpleNamespace()]}


def test_only_enabled_presets_are_plotted(calls: list) -> None:
    """Check that the flags select the presets."""
    plot.factory(
        _accelerators(), PlotsConfig(energy=True, twiss=True), save_fig=False
    )
    assert [preset for preset, _ in calls] == ["energy", "twiss"]


def test_nothing_enabled_plots_nothing(calls: list) -> None:
    """Check that an empty table draws no figure."""
    plot.factory(_accelerators(), PlotsConfig(), save_fig=False)
    assert calls == []


def test_user_kwargs_reach_the_plot(calls: list) -> None:
    """Check that ``kwargs`` becomes ``usr_kwargs``, for |axplot|."""
    plot.factory(
        _accelerators(),
        PlotsConfig(energy=True, kwargs={"lw": 2}),
        save_fig=False,
    )
    ((_, kwargs),) = calls
    assert kwargs["usr_kwargs"] == {"lw": 2}
    assert kwargs["add_objectives"] is False


def test_reference_accelerator_is_mandatory() -> None:
    """Check that the mapping must hold the reference at key 0."""
    with pytest.raises(ValueError, match="accelerators must contain key 0"):
        plot.factory({1: []}, PlotsConfig(energy=True))
