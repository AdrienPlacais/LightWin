"""Ensure that loading and validating ``TOML`` works as expected."""

import logging
from importlib.resources.abc import Traversable
from pathlib import Path
from unittest.mock import MagicMock, call, mock_open, patch

import pytest
from pydantic import ValidationError

from lightwin.config.config_manager import (
    ConfigFileNotFoundError,
    InvalidTomlSyntaxError,
    _load_toml,
    _process_toml,
    _user_override_toml_entries,
    dict_to_toml,
    process_config,
)

_TOML = Path(__file__).parents[2] / "data" / "example" / "lightwin.toml"
_KEYS = {
    "files": "files",
    "beam": "beam",
    "beam_calculator": "envelope1d",
    "wtf": "wtf_generic",
    "design_space": "design_space_generic",
}


def _override(tmp_path: Path) -> dict[str, dict]:
    """Set generic configuration override settings.

    - Move outputs to a tmp directory.

    """
    return {"files": {"project_folder": tmp_path / "results"}}


def test_returns_one_dict_per_table(tmp_path: Path) -> None:
    """Check the shape expected by the code that is not ported yet."""
    config = process_config(_TOML, _KEYS, override=_override(tmp_path))
    assert set(config) == set(_KEYS)
    assert config["beam"]["e_mev"] == 20.0
    assert config["wtf"]["strategy"] == "k out of n"


def test_string_path_is_accepted(tmp_path: Path) -> None:
    """Check that the path can be given as a string."""
    config = process_config(str(_TOML), _KEYS, override=_override(tmp_path))
    assert "beam" in config


def test_project_folder_is_created_and_resolved(tmp_path: Path) -> None:
    """Check that the folder exists, and is absolute in the output."""
    config = process_config(_TOML, _KEYS, override=_override(tmp_path))
    project_folder = config["files"]["project_folder"]
    assert project_folder == (tmp_path / "results").resolve()
    assert project_folder.is_dir()


def test_original_toml_is_copied_in_project_folder(tmp_path: Path) -> None:
    """Check that the configuration file is archived."""
    process_config(_TOML, _KEYS, override=_override(tmp_path))
    copy = tmp_path / "results" / _TOML.name
    assert copy.read_bytes() == _TOML.read_bytes()


def test_running_twice_in_same_folder_is_fine(tmp_path: Path) -> None:
    """Check that an existing project folder and archive are accepted."""
    for _ in range(2):
        process_config(_TOML, _KEYS, override=_override(tmp_path))


def test_invalid_table_raises_a_validation_error(tmp_path: Path) -> None:
    """Check that an invalid value is no longer only logged."""
    override = _override(tmp_path) | {"beam": {"e_rest_mev": 0.0}}
    with pytest.raises(ValidationError):
        process_config(_TOML, _KEYS, override=override)


def test_validation_error_does_not_create_the_project_folder(
    tmp_path: Path,
) -> None:
    """Check that nothing is written when the configuration is invalid."""
    override = _override(tmp_path) | {"beam": {"e_rest_mev": 0.0}}
    with pytest.raises(ValidationError):
        process_config(_TOML, _KEYS, override=override)
    assert not (tmp_path / "results").exists()


def test_missing_table_is_a_key_error(tmp_path: Path) -> None:
    """Check that a table absent from the ``TOML`` is still a ``KeyError``."""
    keys = _KEYS | {"plots": "no_such_table"}
    with pytest.raises(KeyError):
        process_config(_TOML, keys, override=_override(tmp_path))


def test_override_is_validated(tmp_path: Path) -> None:
    """Check that an overridden value goes through the models."""
    override = _override(tmp_path) | {"beam": {"e_mev": 25.0}}
    config = process_config(_TOML, _KEYS, override=override)
    assert config["beam"]["e_mev"] == 25.0


# =============================================================================
# Mocks and fixtures
# =============================================================================
@pytest.fixture
def mock_toml_content() -> bytes:
    """Fixture to mock a valid TOML file and its data."""
    return b"""
    [proton_beam]
    key1 = "value1"
    key2 = "value2"
    """


@pytest.fixture
def mock_conf_spec() -> MagicMock:
    """Mock the ConfSpec class for dict_to_toml tests."""
    mock = MagicMock()
    mock.to_toml_strings.return_value = [
        "[beam]",
        "key1 = 'value1'",
        "key2 = 'value2'",
    ]
    return mock


# =============================================================================
# Tests for every function of the config_manager_module
# =============================================================================
class TestLoadToml:
    """Test the :func:`._load_toml` function."""

    def test_file_not_found(self) -> None:
        """Test for non-existent file.

        Ensures
        -------
        Raises ConfigFileNotFoundError when the specified file does not exist.

        """
        with pytest.raises(
            ConfigFileNotFoundError,
            match="The file non_existent_file.toml does not exist.",
        ):
            _load_toml("non_existent_file.toml")

    def test_invalid_syntax(self) -> None:
        """Test for invalid TOML syntax.

        Ensures
        -------
        Raises InvalidTomlSyntaxError for invalid TOML syntax.

        """
        bad_content = b"invalid: toml::"
        with (
            patch("builtins.open", mock_open(read_data=bad_content)),
            patch("pathlib.Path.is_file", return_value=True),
            pytest.raises(
                InvalidTomlSyntaxError,
                match="Invalid TOML syntax in file mock_path",
            ),
        ):
            _load_toml("mock_path")

    def test_valid_toml_file(self, mock_toml_content: bytes) -> None:
        """Ensure valid TOML content is correctly loaded."""
        with (
            patch("builtins.open", mock_open(read_data=mock_toml_content)),
            patch("pathlib.Path.is_file", return_value=True),
            patch(
                "tomllib.load",
                return_value={
                    "proton_beam": {"key1": "value1", "key2": "value2"}
                },
            ),
        ):
            result = _load_toml("mock_path")
            assert result == {
                "proton_beam": {"key1": "value1", "key2": "value2"}
            }

    def test_traversable_input(self, mock_toml_content: bytes):
        """Ensure Traversable inputs are correctly processed."""
        mock_traversable = MagicMock(spec=Traversable)
        mock_traversable.open.return_value = mock_open(
            read_data=mock_toml_content
        ).return_value

        with (
            patch("importlib.resources.files", return_value=mock_traversable),
            patch(
                "tomllib.load",
                return_value={
                    "proton_beam": {"key1": "value1", "key2": "value2"}
                },
            ),
        ):
            result = _load_toml(mock_traversable)
            assert result == {
                "proton_beam": {"key1": "value1", "key2": "value2"}
            }

    def test_empty_toml(self):
        """Validate handling of empty TOML files."""
        with (
            patch("builtins.open", mock_open(read_data=b"")),
            patch("pathlib.Path.is_file", return_value=True),
        ):
            result = _load_toml("mock_path")
            assert result == {}


class TestProcessToml:
    """Test the :func:`._process_toml` function."""

    def test_missing_table_key(self):
        """Test for missing table key.

        Ensures
        -------
        Raises KeyError if a required table is missing in the TOML file.

        """
        raw_toml = {"files": {"key": "value"}}
        config_keys = {"beam": "proton_beam"}
        with pytest.raises(
            KeyError, match="Expected table 'proton_beam' for key 'beam'"
        ):
            _process_toml(
                raw_toml, config_keys, warn_mismatch=False, override=None
            )

    def test_with_override(self) -> None:
        """Test for applying overrides.

        Parameters
        ----------
        mock_toml_content : bytes
            Mocked TOML content fixture.

        Ensures
        -------
        Overrides are correctly applied to the loaded TOML.

        """
        raw_toml = {"proton_beam": {"key1": "value1", "key2": "value2"}}
        override = {"beam": {"key1": "new_value"}}
        result = _process_toml(
            raw_toml,
            {"beam": "proton_beam"},
            warn_mismatch=False,
            override=override,
        )
        assert result == {"beam": {"key1": "new_value", "key2": "value2"}}

    def test_warn_mismatch(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test for warnings on mismatched overrides.

        Ensures
        -------
        Logs warnings for overrides that mismatch existing keys.

        """
        raw_toml = {"proton_beam": {"key1": "value1"}}
        override = {"beam": {"nonexistent_key": "new_value"}}

        caplog.set_level(logging.WARNING)
        result = _process_toml(
            raw_toml,
            {"beam": "proton_beam"},
            warn_mismatch=True,
            override=override,
        )
        assert result == {
            "beam": {"key1": "value1", "nonexistent_key": "new_value"}
        }
        warnings = [
            record.getMessage()
            for record in caplog.records
            if record.levelno == logging.WARNING
        ]
        assert len(warnings) == 1

    def test_nested_overrides(self):
        """Ensure `_process_toml` applies nested overrides correctly."""
        raw_toml = {"proton_beam": {"key1": {"subkey1": "value1"}}}
        override = {"beam": {"key1": {"subkey1": "new_value"}}}
        result = _process_toml(
            raw_toml,
            {"beam": "proton_beam"},
            warn_mismatch=False,
            override=override,
        )
        assert result == {"beam": {"key1": {"subkey1": "new_value"}}}


@pytest.mark.smoke
class TestProcessConfig:
    """Define tests for the :func:``.process_config`` function.

    .. todo::
        Maybe a smoke test as this is part of API?

    """


class TestOverrideSomeTomlEntries:
    """Provide methods to validate :func:`._override_some_toml_entries."""

    def test_success(self) -> None:
        """Test that overrides are correctly applied."""
        toml_fulldict = {
            "beam": {"key1": "value1", "key2": "value2"},
            "files": {"file1": "path/to/file"},
        }
        override = {"beam": {"key1": "new_value1", "key2": "new_value2"}}

        _user_override_toml_entries(
            toml_fulldict, warn_mismatch=False, **override
        )

        assert toml_fulldict == {
            "beam": {"key1": "new_value1", "key2": "new_value2"},
            "files": {"file1": "path/to/file"},
        }

    def test_missing_key(self) -> None:
        """Test that an AssertionError is raised when keys miss."""
        toml_fulldict = {"beam": {"key1": "value1", "key2": "value2"}}
        override = {"nonexistent_key": {"key1": "new_value"}}

        with pytest.raises(
            AssertionError, match="You want to override entries in .*"
        ):
            _user_override_toml_entries(
                toml_fulldict, warn_mismatch=False, **override
            )

    def test_warn_mismatch(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that warnings are logged for missing keys."""
        toml_fulldict = {"beam": {"key1": "value1"}}
        override = {"beam": {"nonexistent_key": "new_value"}}

        caplog.set_level(logging.WARNING)
        _user_override_toml_entries(
            toml_fulldict, warn_mismatch=True, **override
        )
        expected = [
            (
                "You want to override key = 'nonexistent_key', which was not "
                "found in conf_subdict.keys() = dict_keys(['key1']). Setting "
                "it anyway..."
            )
        ]
        warnings = [
            record.getMessage()
            for record in caplog.records
            if record.levelno == logging.WARNING
        ]
        assert warnings == expected
        assert toml_fulldict == {
            "beam": {"key1": "value1", "nonexistent_key": "new_value"}
        }


class TestDictToToml:
    """Test suite for the dict_to_toml function."""

    def test_success(self, mock_conf_spec: MagicMock, tmp_path: Path) -> None:
        """Test that dict_to_toml writes the correct TOML content to a file."""
        toml_path = tmp_path / "test.toml"
        toml_fulldict = {"beam": {"key1": "value1", "key2": "value2"}}

        with patch("builtins.open", mock_open()) as mocked_file:
            dict_to_toml(toml_fulldict, toml_path, mock_conf_spec)
            mocked_file().write.assert_has_calls(
                [
                    call("[beam]"),
                    call("\n"),
                    call("key1 = 'value1'"),
                    call("\n"),
                    call("key2 = 'value2'"),
                    call("\n"),
                ]
            )

    def test_no_overwrite(
        self,
        mock_conf_spec: MagicMock,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test dict_to_toml does not overwrite an existing file by default."""
        toml_path = tmp_path / "test.toml"
        toml_path.touch()  # Create the file to simulate pre-existence
        toml_fulldict = {"beam": {"key1": "value1"}}

        caplog.set_level(logging.ERROR)
        dict_to_toml(toml_fulldict, toml_path, mock_conf_spec)
        expected = ["Overwritting not permitted. Skipping action..."]
        warnings = [
            record.getMessage()
            for record in caplog.records
            if record.levelno == logging.ERROR
        ]
        assert expected == warnings

    def test_allow_overwrite(
        self, mock_conf_spec: MagicMock, tmp_path: Path
    ) -> None:
        """Test that file is overwritten when allow_overwrite is True."""
        toml_path = tmp_path / "test.toml"
        toml_path.write_text("[old_content]\nkey = 'old_value'")
        toml_fulldict = {"beam": {"key1": "value1"}}

        with (
            patch("builtins.open", mock_open()) as mocked_file,
            patch("shutil.copy") as mock_copy,
        ):
            dict_to_toml(
                toml_fulldict, toml_path, mock_conf_spec, allow_overwrite=True
            )

            mock_copy.assert_called_once_with(
                toml_path, toml_path.with_suffix(".toml.old")
            )

            mocked_file.assert_called_once_with(toml_path, "w")
            mocked_file().write.assert_has_calls(
                [
                    call("[beam]"),
                    call("\n"),
                    call("key1 = 'value1'"),
                    call("\n"),
                ]
            )

    def test_calls_to_toml_strings(
        self, mock_conf_spec: MagicMock, tmp_path: Path
    ) -> None:
        """Test calls ConfSpec.to_toml_strings with correct arguments."""
        toml_path = tmp_path / "test.toml"
        toml_fulldict = {"beam": {"key1": "value1"}}

        dict_to_toml(toml_fulldict, toml_path, mock_conf_spec)

        mock_conf_spec.to_toml_strings.assert_called_once_with(
            toml_fulldict, original_toml_folder=None
        )

    def test_round_trip(
        self, mock_conf_spec: MagicMock, tmp_path: Path
    ) -> None:
        """Ensure configuration saved with `dict_to_toml` can be reloaded."""
        toml_path = tmp_path / "config.toml"
        toml_fulldict = {"beam": {"key1": "value1", "key2": "value2"}}

        dict_to_toml(toml_fulldict, toml_path, mock_conf_spec)

        with patch("pathlib.Path.is_file", return_value=True):
            result = _load_toml(toml_path)

        assert result == toml_fulldict
