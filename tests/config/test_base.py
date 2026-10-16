"""Test the base of the configuration tables."""

from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.smoke
from pydantic import ValidationError

from lightwin.config.base import Table, TomlFile


class _Dummy(Table):
    """A table to test the base class."""

    a: int = 1
    b: int | None = None
    c: dict[str, Any] | None = None


class _WithFile(Table):
    """A table holding a path."""

    file: TomlFile


def test_extra_keys_are_forbidden() -> None:
    """Check that a key without a matching field is rejected."""
    with pytest.raises(ValidationError):
        _Dummy.model_validate({"unknown": 1})


def test_table_is_frozen() -> None:
    """Check that fields cannot be modified after creation."""
    table = _Dummy()
    with pytest.raises(ValidationError):
        setattr(table, "a", 2)  # noqa: B010


def test_to_legacy_drops_only_top_level_none() -> None:
    """Check that ``None`` is dropped at top level but kept when nested."""
    table = _Dummy(c={"folder": None})
    assert table.to_legacy() == {"a": 1, "c": {"folder": None}}


def test_toml_file_is_resolved_from_toml_folder(tmp_path: Path) -> None:
    """Check that a relative path is searched in the ``TOML`` folder."""
    (tmp_path / "some.txt").touch()
    table = _WithFile.model_validate(
        {"file": "some.txt"}, context={"toml_folder": tmp_path}
    )
    assert table.file == (tmp_path / "some.txt").resolve()


def test_absolute_toml_file_needs_no_context(tmp_path: Path) -> None:
    """Check that an absolute path is accepted without ``TOML`` folder."""
    file = tmp_path / "some.txt"
    file.touch()
    assert _WithFile(file=file).file == file.resolve()


def test_missing_toml_file_is_a_validation_error(tmp_path: Path) -> None:
    """Check that a missing file raises a ``ValidationError``."""
    with pytest.raises(ValidationError):
        _WithFile.model_validate(
            {"file": "missing.txt"}, context={"toml_folder": tmp_path}
        )


def test_relative_toml_file_without_context_is_a_validation_error() -> None:
    """Check that a relative path needs the ``TOML`` folder to be found."""
    with pytest.raises(ValidationError):
        _WithFile.model_validate({"file": "some.txt"})
