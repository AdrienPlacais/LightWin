"""Test the configuration of the ``[files]`` table."""

import copy
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

pytestmark = pytest.mark.smoke

from lightwin.core import files_config
from lightwin.core.files_config import FilesConfig, set_up_files
from lightwin.core.files_specs import FILES_CONFIG, FilesTableConfSpec


@pytest.fixture
def files_toml(tmp_path: Path) -> dict[str, Any]:
    """Give a ``[files]`` table, as it is read from a ``TOML``."""
    (tmp_path / "example.dat").touch()
    return {"dat_file": "example.dat", "project_folder": "results"}


def _build(table: dict[str, Any], toml_folder: Path) -> FilesConfig:
    """Validate a table and set up the files, as ``process_config`` will."""
    files = FilesConfig.model_validate(
        table, context={"toml_folder": toml_folder}
    )
    return set_up_files(files, toml_folder)


def test_parity_with_legacy_specs(
    files_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that new and old paths give the same values."""
    legacy = copy.deepcopy(files_toml)
    table = FilesTableConfSpec("files", "files", FILES_CONFIG)
    assert table.prepare(legacy, toml_folder=tmp_path)

    new = _build(files_toml, tmp_path).to_legacy()

    assert legacy.keys() <= new.keys()
    for key, value in legacy.items():
        assert new[key] == value, key


def test_dat_file_is_mandatory(tmp_path: Path) -> None:
    """Check that the ``DAT`` file must be given."""
    with pytest.raises(ValidationError):
        FilesConfig.model_validate({}, context={"toml_folder": tmp_path})


def test_missing_dat_file_is_rejected(tmp_path: Path) -> None:
    """Check that a ``DAT`` file which does not exist is rejected."""
    with pytest.raises(ValidationError):
        FilesConfig.model_validate(
            {"dat_file": "missing.dat"}, context={"toml_folder": tmp_path}
        )


def test_unknown_log_level_is_rejected(
    files_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that an invalid logging level is rejected."""
    files_toml["logfile_log_level"] = "LOUD"
    with pytest.raises(ValidationError):
        FilesConfig.model_validate(
            files_toml, context={"toml_folder": tmp_path}
        )


def test_relative_project_folder_is_created_from_toml_folder(
    files_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that the project folder is created and made absolute."""
    files = _build(files_toml, tmp_path)
    assert files.project_folder == (tmp_path / "results").resolve()
    assert files.project_folder.is_dir()


def test_default_project_folder_is_timestamped(
    files_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that a folder named after the time is created by default."""
    del files_toml["project_folder"]
    files = _build(files_toml, tmp_path)
    assert files.project_folder is not None
    assert files.project_folder.parent == tmp_path.absolute()
    assert files.project_folder.is_dir()


def test_logging_receives_the_configured_values(
    files_toml: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check that the ``logfile_*`` entries reach the logging set-up."""
    received: dict[str, Any] = {}
    monkeypatch.setattr(
        files_config,
        "set_up_logging",
        lambda **kwargs: received.update(kwargs),
    )
    files_toml |= {
        "logfile_file": "my.log",
        "logfile_log_level": "DEBUG",
        "logfile_console_level": "WARNING",
    }
    files = _build(files_toml, tmp_path)

    assert files.project_folder is not None
    assert received["logfile_file"] == files.project_folder / "my.log"
    assert received["logfile_log_level"] == "DEBUG"
    assert received["console_log_level"] == "WARNING"


def test_input_table_is_not_modified_by_set_up(
    files_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that ``set_up_files`` returns a copy and keeps the input."""
    files = FilesConfig.model_validate(
        files_toml, context={"toml_folder": tmp_path}
    )
    set_up_files(files, tmp_path)
    assert files.project_folder == Path("results")
