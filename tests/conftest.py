"""Provide configuration for all tests."""

import pytest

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
