"""Load, validate and post-process the configuration."""

import logging

logger = logging.getLogger(__name__)
import shutil
import tomllib
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

from lightwin.config.full_config import Config, SimplestConfig
from lightwin.core.files_config import set_up_files


class ConfigFileNotFoundError(FileNotFoundError):
    """Custom exception raised when the configuration file is not found."""


class InvalidTomlSyntaxError(ValueError):
    """Custom exception raised for invalid ``TOML`` syntax."""


def process_config(
    toml_path: Path | str | Traversable,
    config_keys: dict[str, str],
    warn_mismatch: bool = False,
    override: dict[str, dict[str, Any]] | None = None,
    config_t: type[Config] = Config,
) -> Config:
    """Load and test the configuration file.

    Parameters
    ----------
    toml_path :
        Path to the configuration file. It can be path to a real file or a
        resource reference.
    config_keys :
        Associate the name of LightWin's group of parameters to the entry in
        the configuration file.
    warn_mismatch :
        Raise a warning if a key in a ``override`` sub-dict is not found.
    override :
        To override entries in the ``TOML``.
    config_t :
        The specifications that the ``TOML`` must match to be accepted.

    Returns
    -------
        The validated configuration. Output folders were created in the
        process.

    Raises
    ------
    pydantic_core.ValidationError
        If the configuration is invalid.

    """
    raw_toml = _load_toml(toml_path)
    toml_fulldict = _process_toml(
        raw_toml, config_keys, warn_mismatch=warn_mismatch, override=override
    )

    if isinstance(toml_path, str):
        toml_path = Path(toml_path)

    if isinstance(toml_path, Path):
        return _build(toml_fulldict, toml_path, config_t)

    with resources.as_file(toml_path) as extracted_path:
        return _build(toml_fulldict, extracted_path, config_t)


def _build[T: SimplestConfig](
    toml_fulldict: dict[str, dict[str, Any]],
    toml_path: Path,
    config_t: type[T],
) -> T:
    """Validate tables, then create output folders and log file."""
    toml_folder = toml_path.parent
    config = config_t.model_validate(
        toml_fulldict, context={"toml_folder": toml_folder}
    )
    files = set_up_files(config.files, toml_folder)
    _archive_toml(toml_path, files.project_folder)
    return config.model_copy(update={"files": files})


def _archive_toml(toml_path: Path, project_folder: Path | None = None) -> None:
    """Backup the original ``TOML`` file."""
    assert project_folder is not None
    destination = project_folder / toml_path.name
    if destination.exists() and destination.samefile(toml_path):
        return
    shutil.copy(toml_path, destination)
    logger.info(f"Archived configuration file to {destination}")


def _load_toml(
    toml_path: Path | str | Traversable,
) -> dict[str, dict[str, Any]]:
    """Load the ``TOML`` and extract the dicts asked by user.

    Parameters
    ----------
    toml_path :
        Path to the configuration file. It can be path to a real file or a
        resource reference.

    Returns
    -------
        Dictionary holding the whole ``TOML`` file.

    """
    if isinstance(toml_path, (str, Path)):
        toml_path = Path(toml_path)
        if not toml_path.is_file():
            raise ConfigFileNotFoundError(
                f"The file {toml_path} does not exist."
            )
        try:
            with open(toml_path, "rb") as f:
                raw_toml = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise InvalidTomlSyntaxError(
                f"Invalid TOML syntax in file {toml_path}: {e}"
            )

        return raw_toml

    if isinstance(toml_path, Traversable):
        try:
            with toml_path.open("rb") as f:
                raw_toml = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise InvalidTomlSyntaxError(
                f"Invalid TOML syntax in resource {toml_path}: {e}"
            )
        return raw_toml

    raise TypeError(
        f"Unsupported type for `config_path`: {type(toml_path)}. Expected "
        "str, Path, or Traversable."
    )


def _process_toml(
    raw_toml: dict[str, dict[str, Any]],
    config_keys: dict[str, str],
    *,
    warn_mismatch: bool,
    override: dict[str, dict[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    """Extract the dicts asked by user. Override some keys if requested.

    Parameters
    ----------
    raw_toml :
        Dictionary holding the whole ``TOML`` file.
    config_keys :
        Keys will be the keys of the output. Values are the name of the tables
        in the configuration file. If ``config_keys = {"beam": "proton_beam"}``
        , the output will look like ``{"beam": {<content of [proton_beam]>}}``.
    warn_mismatch :
        Check if there are discrepancies between ``override`` and the keys or
        dicts to override in ``config_keys``.
    override :
        To override some entries of the output dictionary, before even testing
        it.

    Returns
    -------
        A dictionary which keys are the keys of ``config_keys``, and the values
        are dictionaries holding corresponding table entries from the
        configuration file.

    """
    toml_fulldict = {}
    for key, value in config_keys.items():
        if value not in raw_toml:
            raise KeyError(
                f"Expected table '{value}' for key '{key}' not found in the "
                "TOML file."
            )
        toml_fulldict[key] = raw_toml[value]

    if override:
        _user_override_toml_entries(toml_fulldict, warn_mismatch, **override)

    return toml_fulldict


def _user_override_toml_entries(
    toml_fulldict: dict[str, dict[str, Any]],
    warn_mismatch: bool,
    **override: dict[str, Any],
) -> None:
    """Override some entries before testing."""
    for over_key, over_subdict in override.items():
        assert over_key in toml_fulldict, (
            f"You want to override entries in {over_key = }, which was not "
            f"found in {toml_fulldict.keys() = }"
        )
        conf_subdict = toml_fulldict[over_key]

        for key, val in over_subdict.items():
            if warn_mismatch and key not in conf_subdict:
                logger.warning(
                    f"You want to override {key = }, which was not found in "
                    f"{conf_subdict.keys() = }. Setting it anyway..."
                )
            conf_subdict[key] = val
