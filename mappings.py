import typing

from ableton.v3.base import depends
from ableton.v3.control_surface import ControlSurface
from ableton.v3.control_surface.elements import ButtonMatrixElement
from ableton.v3.control_surface.mode import CallFunctionMode, ModesComponent

from .configuration import Configuration, ModeName, OverrideElement
from .elements import NUM_TRACKS, Elements

SHIFT_BUTTON = "stop_button"
ALT_BUTTON = "play_button"
CTRL_BUTTON = "record_button"


# A layer specification, i.e. a component name and its bindings.
Layer = dict[str, str]


# Layers shared by all modes. These are bound per-mode rather than
# globally so that the configuration can override them.
def _common_layers() -> list[Layer]:
    return [
        dict(
            component="Session_Navigation",
            up_button="rewind_button",
            down_button="fast_forward_button",
            left_button="track_left_button",
            right_button="track_right_button",
        ),
        dict(component="Mixer", volume_controls="sliders"),
    ]


# The common setup shared by default, shift, and alt modes.
#
# The raw object gets modified during mode creation, so we need to
# recreate the object whenever it's needed.
def _sends_mode() -> Layer:
    return dict(
        component="Mixer",
        send_controls="knobs",
        next_send_index_button="marker_right_button",
        prev_send_index_button="marker_left_button",
    )


# Resolve an override's element to the name of an attribute on the
# elements container. A sequence of names is combined into a single-row
# matrix, created once and shared across modes.
def _element_name(elements: Elements, element: OverrideElement) -> str:
    if isinstance(element, str):
        return element

    name = "_and_".join(element)
    if not hasattr(elements, name):
        controls: list[typing.Any] = []
        for part in element:
            control = getattr(elements, part)
            if isinstance(control, ButtonMatrixElement):
                # The framework's own `ElementsBase` reads this too.
                controls.extend(
                    c
                    for row in control._orig_buttons  # noqa: SLF001
                    for c in row
                )
            else:
                controls.append(control)
        setattr(
            elements,
            name,
            ButtonMatrixElement(name=name, rows=[controls], is_private=True),
        )
    return name


# Build the full layer list for a mode: the common layers, the mode's
# own layers, and the configured overrides. Bindings for overridden
# attributes are removed from the other layers.
def _mode_layers(
    configuration: Configuration,
    elements: Elements,
    mode_name: ModeName,
    layers: list[Layer],
) -> list[Layer]:
    layers = [*_common_layers(), *layers]
    overrides = configuration.override_elements.get(mode_name, [])
    for _, component, attribute in overrides:
        for layer in layers:
            if isinstance(layer, dict) and layer.get("component") == component:
                layer.pop(attribute, None)
    return [
        *layers,
        *(
            {"component": component, attribute: _element_name(elements, element)}
            for element, component, attribute in overrides
        ),
    ]


@depends(configuration=None)
def create_mappings(
    control_surface: ControlSurface, configuration: Configuration | None
) -> dict[str, typing.Any]:
    assert configuration
    mappings: dict[str, typing.Any] = {}

    def mode_layers(mode_name: ModeName, layers: list[Layer]) -> list[Layer]:
        elements = typing.cast("Elements", control_surface.elements)
        return _mode_layers(configuration, elements, mode_name, layers)

    # A mode that just selects another mode. We use this to get a
    # different button color when selecting e.g. SHIFT mode from
    # DEFAULT mode versus SHIFT mode from ALT mode. Specifically, in
    # DEFAULT mode, all mode buttons are lit, but in the other modes,
    # only the back-to-DEFAULT button is lit.
    def set_selected_mode_mode(target_mode_name: str) -> CallFunctionMode:
        def on_enter() -> None:
            component_map = control_surface.component_map
            assert component_map is not None
            modes = typing.cast("ModesComponent", component_map["Modes"])
            modes.selected_mode = target_mode_name

        return CallFunctionMode(on_enter_fn=on_enter)

    mappings["Modes"] = dict(
        initial=set_selected_mode_mode(configuration.initial_mode),
        # Use wrapper modes to get a different button color when DEFAULT is active.
        shift_from_default_button=SHIFT_BUTTON,
        alt_from_default_button=ALT_BUTTON,
        ctrl_from_default_button=CTRL_BUTTON,
        default=dict(
            modes=mode_layers(
                "default",
                [
                    dict(
                        component="Session",
                        clip_launch_buttons="mixer_buttons",
                    ),
                    _sends_mode(),
                ],
            ),
        ),
        shift_from_default=set_selected_mode_mode("shift"),
        alt_from_default=set_selected_mode_mode("alt"),
        ctrl_from_default=set_selected_mode_mode("ctrl"),
        shift=dict(
            modes=mode_layers(
                "shift",
                [
                    dict(
                        component="Mixer",
                        solo_buttons="solo_buttons",
                        mute_buttons="mute_buttons",
                        arm_buttons="arm_buttons",
                    ),
                    dict(
                        component="Modes",
                        default_button=SHIFT_BUTTON,
                        alt_button=ALT_BUTTON,
                        ctrl_button=CTRL_BUTTON,
                    ),
                    _sends_mode(),
                ],
            ),
        ),
        alt=dict(
            modes=mode_layers(
                "alt",
                [
                    dict(
                        component="Session",
                        stop_track_clip_buttons="arm_buttons",
                    ),
                    dict(
                        component="Mixer",
                        reset_send_buttons="solo_buttons",
                        track_select_buttons="mute_buttons",
                    ),
                    dict(
                        component="Modes",
                        shift_button=SHIFT_BUTTON,
                        default_button=ALT_BUTTON,
                        ctrl_button=CTRL_BUTTON,
                    ),
                    _sends_mode(),
                ],
            ),
        ),
        ctrl=dict(
            modes=mode_layers(
                "ctrl",
                [
                    dict(
                        component="Device",
                        parameter_controls="knobs",
                        device_lock_button="marker_set_button",
                        device_on_off_button="cycle_button",
                    ),
                    dict(
                        component="Device_Navigation",
                        prev_button="marker_left_button",
                        next_button="marker_right_button",
                    ),
                    dict(component="Mixer", clip_view_buttons="solo_buttons"),
                    dict(
                        component="Transport",
                        stop_button=f"mixer_buttons_raw[{2 * NUM_TRACKS}]",
                        play_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 1}]",
                        clip_trigger_quantization_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 3}]",
                        tempo_down_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 4}]",
                        tempo_up_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 5}]",
                        metronome_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 6}]",
                    ),
                    dict(
                        component="Recording",
                        arrangement_record_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 2}]",
                    ),
                    dict(
                        component="Session",
                        scene_launch_buttons="scene_launch_buttons",
                        stop_all_clips_button=f"mixer_buttons_raw[{2 * NUM_TRACKS + 7}]",
                    ),
                    dict(
                        component="Modes",
                        shift_button=SHIFT_BUTTON,
                        alt_button=ALT_BUTTON,
                        default_button=CTRL_BUTTON,
                    ),
                ],
            ),
        ),
    )

    return mappings
