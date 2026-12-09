"""Test that the tuples and ``Literal`` types of ``util.typing`` agree."""

import types
from typing import Any, Literal, Union, get_args, get_origin

import pytest

from lightwin.core.beam_config import BeamConfig

pytestmark = pytest.mark.smoke

from lightwin.optimisation.design_space.factory import (
    DESIGN_SPACE_FACTORY_PRESETS,
)
from lightwin.util import typing as t


def literal_values(tp: Any) -> set[Any]:
    """Flatten a ``Literal``, or a union of ``Literal``, into its values."""
    origin = get_origin(tp)
    if origin is Literal:
        return set(get_args(tp))
    if origin in (Union, types.UnionType):
        return set().union(*(literal_values(arg) for arg in get_args(tp)))
    raise TypeError(f"{tp} is not a Literal or a union of Literal.")


PAIRS = {
    "phase_spaces": (t.PHASE_SPACES, t.PHASE_SPACE_T),
    "beam_parameters_phase_space": (
        t.GETTABLE_BEAM_PARAMETERS_PHASE_SPACE,
        t.GETTABLE_BEAM_PARAMETERS_PHASE_SPACE_T,
    ),
    "beam_parameters": (
        t.GETTABLE_BEAM_PARAMETERS,
        t.GETTABLE_BEAM_PARAMETERS_T,
    ),
    "beam_keys": (t.BEAM_KEYS, t.BEAM_KEYS_T),
    "particle": (t.GETTABLE_PARTICLE, t.GETTABLE_PARTICLE_T),
    "beam_calc_parameters": (
        t.GETTABLE_BEAM_CALC_PARAMETERS,
        t.GETTABLE_BEAM_CALC_PARAMETERS_T,
    ),
    "reference_phases": (t.REFERENCE_PHASES, t.REFERENCE_PHASES_T),
    "reference_phase_policy": (
        t.REFERENCE_PHASE_POLICY,
        t.REFERENCE_PHASE_POLICY_T,
    ),
    "export_phases": (t.EXPORT_PHASES, t.EXPORT_PHASES_T),
    "status": (t.ALLOWED_STATUS, t.STATUS_T),
    "cavity_settings": (
        t.GETTABLE_CAVITY_SETTINGS,
        t.GETTABLE_CAVITY_SETTINGS_T,
    ),
    "elt": (t.GETTABLE_ELT, t.GETTABLE_ELT_T),
    "field_map": (t.GETTABLE_FIELD_MAP, t.GETTABLE_FIELD_MAP_T),
    "concatenable_elts": (t.CONCATENABLE_ELTS, t.CONCATENABLE_ELTS_T),
    "elts": (t.GETTABLE_ELTS, t.GETTABLE_ELTS_T),
    "transfer_matrix": (
        t.GETTABLE_TRANSFER_MATRIX,
        t.GETTABLE_TRANSFER_MATRIX_T,
    ),
    "needs_3d": (t.NEEDS_3D, t.NEEDS_3D_T),
    "needs_multipart": (t.NEEDS_MULTIPART, t.NEEDS_MULTIPART_T),
    "simulation_output": (
        t.GETTABLE_SIMULATION_OUTPUT,
        t.GETTABLE_SIMULATION_OUTPUT_T,
    ),
    "accelerator": (t.GETTABLE_ACCELERATOR, t.GETTABLE_ACCELERATOR_T),
    "variables": (t.VARIABLES, t.VARIABLES_T),
    "constraints": (t.CONSTRAINTS, t.CONSTRAINTS_T),
    "design_spaces": (t.DESIGN_SPACES, t.DESIGN_SPACES_T),
    "id_nature": (t.ID_NATURE, t.ID_NATURE_T),
}


@pytest.mark.parametrize(
    ("values", "literal"), PAIRS.values(), ids=PAIRS.keys()
)
def test_tuple_matches_literal(values: tuple[str, ...], literal: Any) -> None:
    """Check that a tuple and its ``Literal`` hold the same values."""
    assert set(values) == literal_values(literal)


def test_beam_keys_are_beam_config_entries() -> None:
    """Check that ``BEAM_KEYS`` lists exactly the entries of ``BeamConfig``."""
    entries = set(BeamConfig.model_fields) | set(
        BeamConfig.model_computed_fields
    )
    assert set(t.BEAM_KEYS) == entries


def test_design_space_presets_are_all_implemented_but_user_defined() -> None:
    """Check that every preset but ``UserDefined`` has a factory."""
    not_implemented = {"UserDefined", "user_defined"}
    expected = literal_values(t.DESIGN_SPACES_T) - not_implemented
    assert expected == set(DESIGN_SPACE_FACTORY_PRESETS)
