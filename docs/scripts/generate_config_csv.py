#!/usr/bin/env python3
"""Create function converting configuration specs to a ``CSV`` for doc.

.. note::
   Some methods could be simpler in Python 3.14. Citing the typing
   documentation:
   > Changed in version 3.14: types.UnionType is now an alias for Union, and
   > both Union[int, str] and int | str create instances of the same class. To
   > check whether an object is a Union at runtime, use isinstance(obj, Union).
   > For compatibility with earlier versions of Python, use get_origin(obj) is
   > typing.Union or get_origin(obj) is types.UnionType.

"""

import csv
import types
from pathlib import Path
from typing import Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from lightwin.beam_calculation.envelope_1d.config import Envelope1DConfig
from lightwin.beam_calculation.envelope_3d.config import Envelope3DConfig
from lightwin.beam_calculation.tracewin.config import TraceWinConfig
from lightwin.constants import doc_folder
from lightwin.core.beam_config import BeamConfig
from lightwin.core.files_config import FilesConfig
from lightwin.evaluator.config import EvaluatorsConfig
from lightwin.optimisation.design_space_config import (
    DesignSpaceCalculated,
    DesignSpaceFromFile,
)
from lightwin.optimisation.wtf_config import (
    CorrectorAtExit,
    KOutOfN,
    LNeighboringLattices,
    Manual,
    _WtfCommon,
)
from lightwin.visualization.config import PlotsConfig

_CSV_HEADER = ["Entry", "Type", "Description", "Mandatory?", "Allowed values"]


def _flatten(annotation: Any) -> list[Any]:
    """Convert the annotations defined as Union into a list of types.

    ``None`` is dropped.

    """
    if get_origin(annotation) in (Union, types.UnionType):
        _types = [t for a in get_args(annotation) for t in _flatten(a)]
        return [t for t in _types if t is not type(None)]
    return [annotation]


def _type_names(annotation: Any) -> list[str]:
    """Convert a field's types into a human-readable list of types names."""
    names: list[str] = []
    for member in _flatten(annotation):
        if get_origin(member) is Literal:
            literal_types = {type(v) for v in get_args(member)}
            names += [t.__name__ for t in literal_types]
            continue
        if get_origin(member) is not None:
            names.append(get_origin(member).__name__)
            continue
        names.append(getattr(member, "__name__", str(member)))
    return list(dict.fromkeys(names))


def _allowed_values(annotation: Any) -> list[Any]:
    """Unpack allowed values for ``Literal``-based annotation members.

    An empty list is returned if ``annotation`` does not contain any
    ``Literal``.

    """
    return [
        v
        for member in _flatten(annotation)
        if get_origin(member) is Literal
        for v in get_args(member)
    ]


def _csv_line(key: str, field: FieldInfo) -> list[str]:
    """Convert a field to a line in parameters documentation."""
    annotation = field.annotation
    _types = " or ".join(f"`{t}`" for t in _type_names(annotation))
    _allowed = ", ".join(f"`{v}`" for v in _allowed_values(annotation))
    mandatory = "✅" if field.is_required() else "❌"
    return [f"`{key}`", _types, field.description or "", mandatory, _allowed]


def write_model_to_csv(
    model: type[BaseModel], output_file: Path, exclude: type[BaseModel] | None
) -> None:
    """Write the fields defined in ``model`` to a ``CSV``.

    Parameters
    ----------
    model :
        A Pydantic configuration table. Computed field won't be documented, as
        they are not set by the user but rather for internal use.
    output_file :
        Path to the ``CSV`` file.
    exclude :
        If given, the fields of this parent are skipped; this is used to avoid
        re-documenting the same entries again and again.

    """
    skipped = set(exclude.model_fields) if exclude else set()
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(_CSV_HEADER)
        for key, field in model.model_fields.items():
            if key in skipped:
                continue
            writer.writerow(_csv_line(key, field))


def main() -> None:
    """Generate all the necessary CSV files."""
    output_dir = doc_folder / "manual/configuration/entries"

    files: dict[str, tuple[type[BaseModel], type[BaseModel] | None]]
    files = {
        "beam": (BeamConfig, None),
        "beam_calculator_envelope_1d": (Envelope1DConfig, None),
        "beam_calculator_envelope_3d": (Envelope3DConfig, None),
        "beam_calculator_tracewin": (TraceWinConfig, None),
        "design_space_calculated": (DesignSpaceCalculated, None),
        "design_space_from_file": (DesignSpaceFromFile, None),
        "evaluator": (EvaluatorsConfig, None),
        "files": (FilesConfig, None),
        "plots": (PlotsConfig, None),
        "wtf_common": (_WtfCommon, None),
        "wtf_corrector_at_exit": (CorrectorAtExit, _WtfCommon),
        "wtf_k_out_of_n": (KOutOfN, _WtfCommon),
        "wtf_l_neighboring_lattices": (LNeighboringLattices, _WtfCommon),
        "wtf_manual": (Manual, _WtfCommon),
    }

    for name, (model, exclude) in files.items():
        write_model_to_csv(
            model, (output_dir / name).with_suffix(".csv"), exclude
        )


if __name__ == "__main__":
    main()
