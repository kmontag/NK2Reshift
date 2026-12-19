from __future__ import annotations

import typing

from ableton.v3.control_surface.controls import MappedControl
from ableton.v3.live import liveobj_valid

if typing.TYPE_CHECKING:
    import Live

    from ableton.v3.control_surface import InputControlElement

# Value of Live's volume parameters at 0 dB. Checked against
# `str_for_value` on a track and the master track in Live 12.4.17.
ZERO_DB_VOLUME = 0.85

# How close a fader must come to the parameter's value to pick it up
# without crossing it.
PICKUP_TOLERANCE = 0.01

# Tolerance when checking whether the parameter still has the value we
# last set. Live stores parameter values as 32-bit floats.
VALUE_TOLERANCE = 0.0001


class ScaledMappedControl(MappedControl):
    """
    A `MappedControl` which can optionally scale an absolute control
    to a reduced range of its parameter.

    While `max_parameter_value` is `None`, the control is mapped
    directly as usual. Otherwise the script sets the parameter value
    itself, with the full range of the control covering the
    parameter's minimum up to `max_parameter_value`.

    Live's takeover setting only applies to direct mappings, so scaled
    controls use their own pickup behavior: after the parameter changes
    from elsewhere, the control has no effect until it reaches or
    crosses the parameter's current value.
    """

    class State(MappedControl.State):
        def __init__(self, *a: object, **k: object) -> None:
            self._max_parameter_value: float | None = None
            self._last_target: float | None = None
            self._last_set_value: float | None = None
            self._is_picked_up = False
            super().__init__(*a, **k)

        @property
        def max_parameter_value(self) -> float | None:
            return self._max_parameter_value

        @max_parameter_value.setter
        def max_parameter_value(self, value: float | None) -> None:
            self._max_parameter_value = value
            self._reset_pickup()
            self._update_direct_connection()
            self._update_value_slot()

        @property
        def mapped_parameter(self) -> Live.DeviceParameter.DeviceParameter | None:
            return MappedControl.State.mapped_parameter.fget(self)  # pyright: ignore[reportOptionalCall]

        @mapped_parameter.setter
        def mapped_parameter(
            self, direct_mapping: Live.DeviceParameter.DeviceParameter | None
        ) -> None:
            if direct_mapping != self.mapped_parameter:
                self._reset_pickup()
            MappedControl.State.mapped_parameter.fset(self, direct_mapping)  # pyright: ignore[reportOptionalCall]

        def set_control_element(
            self, control_element: InputControlElement | None
        ) -> None:
            self._reset_pickup()
            super().set_control_element(control_element)

        def _update_direct_connection(self) -> None:
            if self._max_parameter_value is None:
                super()._update_direct_connection()
            elif self._control_element:
                self._control_element.release_parameter()

        def _update_value_slot(self) -> None:
            if self._max_parameter_value is None:
                super()._update_value_slot()
            else:
                assert self._value_slot
                self._value_slot.subject = self._control_element

        def _on_value(self, value: int, *a: object, **k: object) -> None:
            if self._max_parameter_value is None:
                super()._on_value(value, *a, **k)
                return

            parameter = self.mapped_parameter
            control_element = self._control_element
            if (
                parameter is None
                or not liveobj_valid(parameter)
                or not parameter.is_enabled
                or control_element is None
            ):
                return

            position: float = value / (control_element.max_value() - 1)
            target: float = parameter.min + position * (
                self._max_parameter_value - parameter.min
            )
            current: float = parameter.value

            # The parameter was changed from elsewhere since we last
            # set it.
            if (
                self._last_set_value is not None
                and abs(current - self._last_set_value) > VALUE_TOLERANCE
            ):
                self._is_picked_up = False

            if not self._is_picked_up:
                crossed = (
                    self._last_target is not None
                    and (self._last_target - current) * (target - current) <= 0
                )
                self._is_picked_up = (
                    crossed or abs(target - current) <= PICKUP_TOLERANCE
                )

            self._last_target = target
            if self._is_picked_up:
                parameter.value = target
                self._last_set_value = parameter.value

        def _reset_pickup(self) -> None:
            self._last_target = None
            self._last_set_value = None
            self._is_picked_up = False
