# Unit tests for the parts of the script that don't depend on how Live
# behaves. The `Live` module and the `ableton` framework only exist
# inside Live, so this installs minimal stand-ins for the parts that the
# tested modules use. Behavior that depends on the real framework or on
# Live itself has to be checked in Live.
from __future__ import annotations

import functools
import importlib
import pathlib
import shutil
import struct
import sys
import types
import typing

import pytest

if typing.TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

PACKAGE_NAME = "nk2reshift"
SOURCE_DIR = pathlib.Path(__file__).resolve().parent.parent

# `user.py` is rewritten between tests, possibly within the same
# second, so cached bytecode could be stale.
sys.dont_write_bytecode = True


def _install_module(name: str, **attributes: object) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__dict__.update(attributes)
    sys.modules[name] = module
    return module


def _depends(**_: object) -> Callable[[typing.Any], typing.Any]:
    # Dependencies aren't injected, so tests pass them explicitly.
    return lambda function: function


class FakeElement:
    def __init__(self, identifier: int, name: str = "", **_: object) -> None:
        self.identifier = identifier
        self.name = name

    def __repr__(self) -> str:
        return f"<{self.name}>"


class FakeButtonMatrixElement:
    def __init__(
        self,
        rows: Sequence[Sequence[object]] = (),
        name: str = "",
        *,
        is_private: bool = False,
    ) -> None:
        self.name = name
        self.is_private = is_private
        self._orig_buttons = [list(row) for row in rows]


class FakeElementsBase:
    def __init__(self, global_channel: int = 0) -> None:
        self._global_channel = global_channel

    def _create_attribute_name(self, name: str) -> str:
        return name.lower().replace(" ", "_")

    def add_matrix(
        self,
        identifiers: Sequence[Sequence[int]],
        base_name: str,
        channels: object = None,  # noqa: ARG002
        element_factory: Callable[..., object] = FakeElement,
        **k: object,
    ) -> None:
        rows = [
            [
                element_factory(identifier, name=f"{base_name}_{column}_{row}", **k)
                for column, identifier in enumerate(row_identifiers)
            ]
            for row, row_identifiers in enumerate(identifiers)
        ]
        setattr(
            self,
            self._create_attribute_name(base_name),
            FakeButtonMatrixElement(rows=rows, name=base_name),
        )

    def add_encoder_matrix(
        self,
        identifiers: Sequence[Sequence[int]],
        base_name: str,
        channels: object = None,
        **k: typing.Any,  # noqa: ANN401
    ) -> None:
        self.add_matrix(identifiers, base_name, channels=channels, **k)

    def add_submatrix(
        self,
        matrix: FakeButtonMatrixElement,
        name: str,
        columns: tuple[int, int] | None = None,
        rows: tuple[int, int] | None = None,
    ) -> None:
        column_slice = slice(*columns) if columns else slice(None)
        row_slice = slice(*rows) if rows else slice(None)
        submatrix = FakeButtonMatrixElement(
            rows=[row[column_slice] for row in matrix._orig_buttons[row_slice]],  # noqa: SLF001
            name=name,
        )
        setattr(self, self._create_attribute_name(name), submatrix)


class FakeMappedControl:
    # Mirrors the parts of the framework's `MappedControl.State` that
    # `ScaledMappedControl` builds on: a mapped parameter is connected to
    # the control element directly, and value events are only listened
    # to while there's no direct mapping.
    class State:
        def __init__(self, *_: object, **__: object) -> None:
            self._direct_mapping: object = None
            self._control_element: typing.Any = None
            self._value_slot = types.SimpleNamespace(subject=None)
            self.received_values: list[int] = []

        @property
        def mapped_parameter(self) -> object:
            return self._direct_mapping

        @mapped_parameter.setter
        def mapped_parameter(self, direct_mapping: object) -> None:
            self._direct_mapping = direct_mapping
            self._update_direct_connection()
            self._update_value_slot()

        def set_control_element(self, control_element: object) -> None:
            if self._control_element:
                self._control_element.release_parameter()
            self._control_element = control_element
            self._update_direct_connection()
            self._update_value_slot()

        def _update_direct_connection(self) -> None:
            if self._control_element:
                self._control_element.connect_to(self._direct_mapping)

        def _update_value_slot(self) -> None:
            self._value_slot.subject = (
                None if self._direct_mapping is not None else self._control_element
            )

        def _on_value(self, value: int, *_: object, **__: object) -> None:
            self.received_values.append(value)


def _install_stubs() -> None:
    _install_module(
        "Live",
        MidiMap=types.SimpleNamespace(
            MapMode=types.SimpleNamespace(absolute=0, relative_signed_bit=1)
        ),
    )
    _install_module("ableton")
    _install_module("ableton.v3")
    _install_module(
        "ableton.v3.base",
        depends=_depends,
        lazy_attribute=functools.cached_property,
        task=types.SimpleNamespace(),
    )
    _install_module(
        "ableton.v3.control_surface",
        ControlSurface=object,
        ElementsBase=FakeElementsBase,
        InputControlElement=object,
        MIDI_NOTE_TYPE=0,
        MIDI_CC_TYPE=1,
        MIDI_PB_TYPE=2,
    )
    _install_module(
        "ableton.v3.control_surface.controls", MappedControl=FakeMappedControl
    )
    _install_module(
        "ableton.v3.control_surface.elements",
        ButtonElement=FakeElement,
        ButtonMatrixElement=FakeButtonMatrixElement,
    )
    _install_module(
        "ableton.v3.control_surface.mode",
        CallFunctionMode=types.SimpleNamespace,
        ModesComponent=object,
    )
    _install_module("ableton.v3.live", liveobj_valid=lambda obj: obj is not None)


_install_stubs()


# A copy of the script's sources without any local `user.py`, set up as
# a package without running its `__init__.py`, which needs the whole
# framework.
@pytest.fixture(scope="session")
def package_dir(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    directory = tmp_path_factory.mktemp("package")
    for path in [*SOURCE_DIR.glob("*.py"), *SOURCE_DIR.glob("*.pyi")]:
        if path.name != "user.py":
            shutil.copy(path, directory)

    package = types.ModuleType(PACKAGE_NAME)
    package.__path__ = [str(directory)]
    sys.modules[PACKAGE_NAME] = package
    return directory


@pytest.fixture
def import_module(package_dir: pathlib.Path) -> Callable[[str], typing.Any]:  # noqa: ARG001
    return lambda name: importlib.import_module(f"{PACKAGE_NAME}.{name}")


# Example `user.py` files, one per case. They're excluded from linting
# and type checking, since many are deliberately invalid.
USER_PY_DIR = pathlib.Path(__file__).resolve().parent / "user_py"


# Installs `user_py/<name>.py` as the package's `user.py`. It's removed
# after the test.
@pytest.fixture
def install_user_py(package_dir: pathlib.Path) -> Iterator[Callable[[str], None]]:
    path = package_dir / "user.py"
    module_name = f"{PACKAGE_NAME}.user"

    def install(name: str) -> None:
        shutil.copy(USER_PY_DIR / f"{name}.py", path)
        sys.modules.pop(module_name, None)
        importlib.invalidate_caches()

    yield install

    path.unlink(missing_ok=True)
    sys.modules.pop(module_name, None)
    importlib.invalidate_caches()


# Live stores parameter values as 32-bit floats.
def _to_float32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


class FakeParameter:
    min = 0.0
    max = 1.0
    is_enabled = True

    def __init__(self, value: float) -> None:
        self._value = _to_float32(value)

    @property
    def value(self) -> float:
        return self._value

    @value.setter
    def value(self, value: float) -> None:
        assert self.min <= value <= self.max
        self._value = _to_float32(value)


class FakeControlElement:
    # A pitch bend fader, as on the nanoKONTROL2 in its default setup.
    def __init__(self) -> None:
        self.connected_parameter: object = None

    def max_value(self) -> int:
        return 2**14

    def connect_to(self, parameter: object) -> None:
        self.connected_parameter = parameter

    def release_parameter(self) -> None:
        self.connected_parameter = None
