"""Provide configuration for all tests."""

from collections.abc import Callable
from pathlib import Path

import pytest

from lightwin.config import config_manager
from lightwin.config.full_config import Config
from lightwin.core import files_config, files_specs


@pytest.fixture(autouse=True)
def no_logging_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace the functions setting up logging by dummy functions.

    .. note::
        The ``autouse`` makes it called before every test.

    """
    for module in (files_specs, files_config):
        monkeypatch.setattr(
            module, "set_up_logging", lambda *args, **kwargs: None
        )


@pytest.fixture
def load(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., Config]:
    """Load a configuration whose outputs go to a temporary folder."""

    def _load(path: Path, keys: dict[str, str], **override: dict) -> Config:
        out = tmp_path_factory.mktemp("tmp")
        files = {"project_folder": out} | override.pop("files", {})
        return config_manager.process_config(
            path, keys, override={"files": files, **override}
        )

    return _load
