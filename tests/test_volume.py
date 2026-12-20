from __future__ import annotations

import typing

import pytest
from conftest import FakeControlElement, FakeParameter

if typing.TYPE_CHECKING:
    from collections.abc import Callable

FADER_MAX = 2**14 - 1


class Fader(typing.NamedTuple):
    state: typing.Any
    element: FakeControlElement

    # Moves the fader to a position from 0.0 to 1.0.
    def move(self, position: float) -> None:
        self.state._on_value(round(position * FADER_MAX))  # noqa: SLF001


@pytest.fixture
def volume(import_module: Callable[[str], typing.Any]) -> typing.Any:  # noqa: ANN401
    return import_module("volume")


def _fader(volume: typing.Any, parameter: FakeParameter, *, scaled: bool) -> Fader:  # noqa: ANN401
    state = volume.ScaledMappedControl.State()
    element = FakeControlElement()
    state.set_control_element(element)
    state.mapped_parameter = parameter
    if scaled:
        state.max_parameter_value = volume.ZERO_DB_VOLUME
    return Fader(state=state, element=element)


def test_unscaled_maps_directly(volume: typing.Any) -> None:  # noqa: ANN401
    parameter = FakeParameter(0.5)
    fader = _fader(volume, parameter, scaled=False)
    assert fader.element.connected_parameter is parameter

    fader.move(0.1)
    assert fader.state.received_values == [round(0.1 * FADER_MAX)]
    assert parameter.value == 0.5


def test_scaled_releases_the_direct_mapping(volume: typing.Any) -> None:  # noqa: ANN401
    fader = _fader(volume, FakeParameter(0.5), scaled=True)
    assert fader.element.connected_parameter is None
    assert fader.state._value_slot.subject is fader.element  # noqa: SLF001


def test_top_of_travel_is_0_db(volume: typing.Any) -> None:  # noqa: ANN401
    parameter = FakeParameter(0.85)
    fader = _fader(volume, parameter, scaled=True)
    fader.move(1.0)
    assert parameter.value == pytest.approx(volume.ZERO_DB_VOLUME)


def test_picks_up_when_crossing_the_volume(volume: typing.Any) -> None:  # noqa: ANN401
    parameter = FakeParameter(0.5)
    fader = _fader(volume, parameter, scaled=True)

    fader.move(0.1)
    fader.move(0.2)
    assert parameter.value == 0.5

    fader.move(0.7)
    assert parameter.value == pytest.approx(0.7 * 0.85, abs=1e-4)

    fader.move(0.2)
    assert parameter.value == pytest.approx(0.2 * 0.85, abs=1e-4)


def test_picks_up_within_tolerance(volume: typing.Any) -> None:  # noqa: ANN401
    parameter = FakeParameter(0.3)
    fader = _fader(volume, parameter, scaled=True)
    fader.move(0.3 / 0.85 + 0.005)
    assert parameter.value != 0.3


def test_external_change_requires_pickup_again(volume: typing.Any) -> None:  # noqa: ANN401
    parameter = FakeParameter(0.0)
    fader = _fader(volume, parameter, scaled=True)
    fader.move(0.0)
    fader.move(0.5)
    assert parameter.value == pytest.approx(0.5 * 0.85, abs=1e-4)

    # Changed with the mouse, for example.
    parameter.value = 0.1
    fader.move(0.6)
    assert parameter.value == pytest.approx(0.1)


def test_new_parameter_requires_pickup(volume: typing.Any) -> None:  # noqa: ANN401
    fader = _fader(volume, FakeParameter(0.0), scaled=True)
    fader.move(0.0)

    parameter = FakeParameter(0.1)
    fader.state.mapped_parameter = parameter
    fader.move(0.6)
    assert parameter.value == pytest.approx(0.1)

    fader.move(0.05)
    assert parameter.value == pytest.approx(0.05 * 0.85, abs=1e-4)


def test_unscaling_maps_directly_again(volume: typing.Any) -> None:  # noqa: ANN401
    parameter = FakeParameter(0.5)
    fader = _fader(volume, parameter, scaled=True)
    fader.state.max_parameter_value = None
    assert fader.element.connected_parameter is parameter
