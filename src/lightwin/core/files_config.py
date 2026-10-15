"""Define the configuration of the ``[files]`` table."""

import datetime
import logging

logger = logging.getLogger(__name__)
from pathlib import Path
from typing import Any

from lightwin.config.base import Table, TomlFile
from lightwin.util.log_manager import LOG_LEVEL_T, set_up_logging


class FilesConfig(Table):
    """Configuration of the ``[files]`` table."""

    dat_file: TomlFile
    """Path to the ``DAT`` file."""

    logfile_console_level: LOG_LEVEL_T = "INFO"
    """Level of messages written in console."""

    logfile_file: str = "lightwin.log"
    """Name of the file where the logging output will be written."""

    logfile_log_level: LOG_LEVEL_T = "INFO"
    """Level of messages written in logfile."""

    project_folder: Path | None = None
    """Where output results will be stored.

    If not given, a folder named after the current time is created next to the
    ``TOML``.

    """

    pickle_paths: dict[str, Any] | None = None
    """Associates accelerator names with pickle files.

    Check :ref:`dedicated notebook<notebooks-pickling>`.

    """


def set_up_files(files: FilesConfig, toml_folder: Path) -> FilesConfig:
    """Create the project folder and set up the logging.

    Parameters
    ----------
    files :
        The validated ``[files]`` table.
    toml_folder :
        Folder of the ``TOML``; a relative ``project_folder`` is resolved from
        there.

    Returns
    -------
        A copy of ``files`` where ``project_folder`` is the absolute path of
        the created folder.

    """
    project_path = _create_project_folder(toml_folder, files.project_folder)
    set_up_logging(
        package_name="lightwin",
        fancy_name="LightWin",
        logfile_file=project_path / files.logfile_file,
        logfile_log_level=files.logfile_log_level,
        console_log_level=files.logfile_console_level,
    )
    logger.info(f"Setting {project_path = }")
    return files.model_copy(update={"project_folder": project_path})


def _create_project_folder(
    toml_folder: Path, project_folder: Path | None
) -> Path:
    """Create the folder to store outputs and log messages."""
    if project_folder is not None:
        project_path = (toml_folder / project_folder).resolve()
        project_path.mkdir(exist_ok=True)
        return project_path

    time = datetime.datetime.now(tz=datetime.UTC).strftime(
        "%Y.%m.%d_%Hh%M_%Ss_%fms"
    )
    project_path = (toml_folder / time).absolute()
    project_path.mkdir()
    return project_path
