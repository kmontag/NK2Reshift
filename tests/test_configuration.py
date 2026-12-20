# Tests for loading `user.py`. Each test installs one of the example
# files in `user_py/` as the script's `user.py`, then loads the
# configuration from it.
from __future__ import annotations

import types
import typing

import pytest

if typing.TYPE_CHECKING:
    from collections.abc import Callable


@pytest.fixture
def configuration(import_module: Callable[[str], typing.Any]) -> typing.Any:  # noqa: ANN401
    return import_module("configuration")


def _load(configuration: typing.Any, song: object = None) -> typing.Any:  # noqa: ANN401
    return configuration.load_configuration(
        configuration.ConfigurationContext(song=song)
    )


def test_default_without_user_py(configuration: typing.Any) -> None:  # noqa: ANN401
    assert _load(configuration) == configuration.Configuration()


def test_static_configuration(
    configuration: typing.Any,  # noqa: ANN401
    install_user_py: Callable[[str], None],
) -> None:
    install_user_py("static")
    assert _load(configuration).initial_mode == "alt"


def test_get_configuration_receives_the_song(
    configuration: typing.Any,  # noqa: ANN401
    install_user_py: Callable[[str], None],
) -> None:
    install_user_py("get_configuration")
    song = types.SimpleNamespace(mode="ctrl")
    assert _load(configuration, song=song).initial_mode == "ctrl"


def test_nanokontrol2shift_configuration_applies_overrides(
    configuration: typing.Any,  # noqa: ANN401
    install_user_py: Callable[[str], None],
) -> None:
    install_user_py("nanokontrol2shift")
    loaded = _load(configuration)
    assert loaded.initial_mode == "ctrl"
    assert loaded.track_left_button == configuration.cc_button(40)


def test_override_elements_accept_lists(
    configuration: typing.Any,  # noqa: ANN401
    install_user_py: Callable[[str], None],
) -> None:
    install_user_py("override_list")
    assert _load(configuration).override_elements["ctrl"][0][0] == [
        "knobs",
        "sliders",
    ]


# Each invalid `user.py` in `user_py/`, and a part of the error message
# that loading it should raise.
INVALID_USER_PY = {
    "both_names": "exports both",
    "neither_name": "exports neither",
    "unknown_setting": "could not be loaded",
    "import_error": "could not be loaded",
    "get_configuration_raises": "raised an error",
    "wrong_type": "provided a dict instead of a Configuration",
    "unknown_mode": "Unknown modes",
    "unknown_element": "Unknown elements",
    "override_set": "must be a name or a tuple or list of names",
}


@pytest.mark.parametrize(("name", "message"), INVALID_USER_PY.items())
def test_invalid_user_py(
    configuration: typing.Any,  # noqa: ANN401
    install_user_py: Callable[[str], None],
    name: str,
    message: str,
) -> None:
    install_user_py(name)
    with pytest.raises(configuration.ConfigurationError, match=message):
        _load(configuration)
