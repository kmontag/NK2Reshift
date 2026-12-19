from __future__ import annotations

import typing

from ableton.v3.base import depends, task
from ableton.v3.control_surface import ElementsBase
from ableton.v3.control_surface.elements import ButtonElement

from .live import lazy_attribute

if typing.TYPE_CHECKING:
    from .colors import BlinkManager
    from .configuration import (
        ButtonConfiguration,
        Configuration,
        EncoderConfiguration,
    )

NUM_TRACKS = 8
NUM_SCENES = 3


class BlinkingButtonElement(ButtonElement):
    # Passed through to the base class, whose parameters are typed.
    def __init__(self, *a: typing.Any, **k: typing.Any) -> None:  # noqa: ANN401
        super().__init__(*a, **k)

        # Current blink value generator, if any.
        self._value_generator: BlinkManager.ValueGenerator | None = None

    def send_value(
        self,
        value: int,
        # Positional to match the base class signature.
        force: bool = False,  # noqa: FBT001, FBT002
        channel: int | None = None,
        *,
        is_blinking: bool = False,
    ) -> None:
        """
        :param bool is_blinking: whether this value is being sent as part of the blinking task.
        """

        # Don't kill the blink task if this is being called as
        # part of the blink loop.
        if not is_blinking:
            self._stop_blinking()

        super().send_value(value, force, channel)

    # This gets invoked by `BlinkingColor` skin values.
    def send_blink(self, ticks_per_toggle: int, blink_manager: BlinkManager) -> None:
        # Don't do anything if we're already blinking at this rate.
        if not (
            self._value_generator
            and self._value_generator.ticks_per_toggle is ticks_per_toggle
        ):
            self._start_blinking(ticks_per_toggle, blink_manager)

    def _start_blinking(
        self, ticks_per_toggle: int, blink_manager: BlinkManager
    ) -> None:
        # Clean up the old blink state, if any.
        self._stop_blinking()

        self._value_generator = blink_manager.get_value_generator(ticks_per_toggle)
        self._blink_task.restart()

    def _stop_blinking(self) -> None:
        if self._value_generator:
            self._value_generator.disconnect()
            self._value_generator = None
            # Include this within the conditional - if no value
            # generator has been set, the blink task must be killed or
            # non-existent, so there's no need to call the lazy
            # generator.
            self._blink_task.kill()

    @lazy_attribute
    def _blink_task(self) -> task.Task:
        # Created lazily by the framework, which isn't typed.
        tasks = typing.cast("task.TaskGroup", self._tasks)
        blink_task = tasks.add(task.loop(task.run(self._handle_blink_tick)))
        blink_task.kill()
        return blink_task

    def _handle_blink_tick(self) -> None:
        assert self._value_generator
        self._value_generator.on_tick()

        value = self._value_generator.value
        if value is not self._last_sent_value:
            self.send_value(value, is_blinking=True)


# Names of all elements, in creation order. `Elements` creates exactly
# these, and `_add_element` must handle every name, so this type is
# the full list of names that the mappings and `override_elements` can
# refer to. A submatrix must come after the matrix it's taken from.
ElementName = typing.Literal[
    "track_left_button",
    "track_right_button",
    "cycle_button",
    "marker_set_button",
    "marker_left_button",
    "marker_right_button",
    "rewind_button",
    "fast_forward_button",
    "stop_button",
    "play_button",
    "record_button",
    "mixer_buttons",
    "sliders",
    "knobs",
    "solo_buttons",
    "mute_buttons",
    "arm_buttons",
    "scene_launch_buttons",
]


def _get_matrix_args(
    # List of list of control configurations.
    row_configurations: typing.Sequence[typing.Sequence[typing.Any]],
    # Attributes that should be mapped into a list of lists. Keys are
    # the matrix creation helper argument name, values are the name of
    # the attribute on individual control configurations.
    variadic_attrs: dict[str, str],
    # Attributes provided as additional kwargs. These need to be the
    # same for all individual control configurations.
    common_attrs: list[str],
) -> dict[str, typing.Any]:
    assert len(row_configurations) > 0
    assert len(row_configurations[0]) > 0
    example_control = row_configurations[0][0]

    common_attr_values = {}
    for common_attr in common_attrs:
        common_attr_values[common_attr] = getattr(example_control, common_attr)

    for row_configuration in row_configurations:
        assert len(row_configuration) is NUM_TRACKS
        for control_configuration in row_configuration:
            for common_attr, common_attr_value in common_attr_values.items():
                assert getattr(control_configuration, common_attr) is common_attr_value

    variadic_attr_values = {}
    for arg_name, attr_name in variadic_attrs.items():
        variadic_attr_values[arg_name] = [
            [
                getattr(control_configuration, attr_name)
                for control_configuration in row_configuration
            ]
            for row_configuration in row_configurations
        ]

    return dict(**common_attr_values, **variadic_attr_values)


def _get_encoder_matrix_args(
    row_configurations: typing.Sequence[typing.Sequence[EncoderConfiguration]],
) -> dict[str, typing.Any]:
    return _get_matrix_args(
        row_configurations,
        dict(identifiers="identifier", channels="channel"),
        ["msg_type", "map_mode"],
    )


def _get_button_matrix_args(
    row_configurations: typing.Sequence[typing.Sequence[ButtonConfiguration]],
) -> dict[str, typing.Any]:
    return _get_matrix_args(
        row_configurations,
        dict(identifiers="identifier", channels="channel"),
        ["msg_type"],
    )


class Elements(ElementsBase):
    @depends(configuration=None)
    def __init__(
        self,
        # Passed through to the base class, whose parameters are typed.
        *a: typing.Any,  # noqa: ANN401
        configuration: Configuration | None = None,
        **k: typing.Any,  # noqa: ANN401
    ) -> None:
        super().__init__(*a, **k)

        assert configuration
        self._configuration = configuration

        # Type checker helpers for implicitly created attributes.
        self.mixer_buttons = None

        for name in typing.get_args(ElementName):
            self._add_element(name)

    # The base class' button helpers don't allow for providing
    # an alternate button factory via arguments; we need to reimplement them with
    # our own button-create method.
    def add_button(self, identifier: int, name: str, **k: object) -> None:
        attr_name = self._create_attribute_name(name)
        k["channel"] = k.get("channel", self._global_channel)
        setattr(self, attr_name, self._create_button(identifier, name, **k))

    def add_button_matrix(
        self,
        identifiers: typing.Sequence[typing.Sequence[int]],
        base_name: str,
        channels: typing.Sequence[typing.Sequence[int]] | int | None = None,
        *a: object,
        **k: object,
    ) -> None:
        (self.add_matrix)(
            identifiers,
            base_name,
            *a,
            channels=channels,
            element_factory=self._create_button,
            **k,
        )

    def _create_button(
        self, identifier: int, name: str, **k: object
    ) -> BlinkingButtonElement:
        return BlinkingButtonElement(identifier, name=name, **k)

    # Create the element with the given name. This is the only place
    # elements should be created, so that `ElementName` stays complete.
    def _add_element(self, name: ElementName) -> None:
        configuration = self._configuration
        match name:
            case (
                "track_left_button"
                | "track_right_button"
                | "cycle_button"
                | "marker_set_button"
                | "marker_left_button"
                | "marker_right_button"
                | "rewind_button"
                | "fast_forward_button"
                | "stop_button"
                | "play_button"
                | "record_button"
            ):
                control_config: ButtonConfiguration = getattr(configuration, name)
                self.add_button(
                    control_config.identifier,
                    name,
                    msg_type=control_config.msg_type,
                    channel=control_config.channel,
                )
            case "mixer_buttons":
                self.add_button_matrix(
                    base_name=name,
                    **_get_button_matrix_args(
                        [
                            configuration.solo_buttons,
                            configuration.mute_buttons,
                            configuration.arm_buttons,
                        ]
                    ),
                )
            case "sliders" | "knobs":
                self.add_encoder_matrix(
                    base_name=name,
                    **_get_encoder_matrix_args([getattr(configuration, name)]),
                )
            case "solo_buttons":
                self.add_submatrix(self.mixer_buttons, name, rows=(0, 1))
            case "mute_buttons":
                self.add_submatrix(self.mixer_buttons, name, rows=(1, 2))
            case "arm_buttons":
                self.add_submatrix(self.mixer_buttons, name, rows=(2, 3))
            case "scene_launch_buttons":
                # A subset of the mute buttons are used for scene launch.
                self.add_submatrix(
                    self.mixer_buttons,
                    name,
                    columns=(0, NUM_SCENES),
                    rows=(1, 2),
                )
            case _:
                typing.assert_never(name)
