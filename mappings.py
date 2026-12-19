import typing

from ableton.v3.base import depends
from ableton.v3.control_surface import ControlSurface
from ableton.v3.control_surface.elements import ButtonMatrixElement
from ableton.v3.control_surface.mode import CallFunctionMode

from .configuration import Configuration, ModeName, OverrideElement
from .elements import NUM_TRACKS, ElementName

SHIFT_BUTTON = "stop_button"
ALT_BUTTON = "play_button"
CTRL_BUTTON = "record_button"


@depends(configuration=None)
def create_mappings(
    control_surface: ControlSurface, configuration: typing.Optional[Configuration]
):
    assert configuration
    mappings = {}

    # Layers shared by all modes. These are bound per-mode rather than
    # globally so that the configuration can override them.
    def common_layers():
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
    def sends_mode():
        return dict(
            component="Mixer",
            send_controls="knobs",
            next_send_index_button="marker_right_button",
            prev_send_index_button="marker_left_button",
        )

    # A mode that just selects another mode. We use this to get a
    # different button color when selecting e.g. SHIFT mode from
    # DEFAULT mode versus SHIFT mode from ALT mode. Specifically, in
    # DEFAULT mode, all mode buttons are lit, but in the other modes,
    # only the back-to-DEFAULT button is lit.
    def set_selected_mode_mode(target_mode_name):
        def on_enter():
            control_surface.component_map["Modes"].selected_mode = target_mode_name

        return CallFunctionMode(on_enter_fn=on_enter)

    unknown_modes = set(configuration.override_elements) - set(
        typing.get_args(ModeName)
    )
    if unknown_modes:
        raise ValueError(f"Unknown modes in override_elements: {unknown_modes}")

    # Catch unknown names here as well as in the type checker, since
    # `user.py` usually isn't type-checked.
    unknown_elements = {
        name
        for overrides in configuration.override_elements.values()
        for element, _, _ in overrides
        for name in ((element,) if isinstance(element, str) else element)
    } - set(typing.get_args(ElementName))
    if unknown_elements:
        raise ValueError(f"Unknown elements in override_elements: {unknown_elements}")

    # Resolve an override's element to the name of an attribute on the
    # elements container. A tuple of names is combined into a single-row
    # matrix, created once and shared across modes.
    def element_name(element: OverrideElement) -> str:
        if isinstance(element, str):
            return element

        elements = control_surface.elements
        name = "_and_".join(element)
        if not hasattr(elements, name):
            controls: typing.List[typing.Any] = []
            for part in element:
                control = getattr(elements, part)
                if isinstance(control, ButtonMatrixElement):
                    controls.extend(c for row in control._orig_buttons for c in row)
                else:
                    controls.append(control)
            setattr(
                elements,
                name,
                ButtonMatrixElement(name=name, rows=[controls], is_private=True),
            )
        return name

    # Build the full layer list for a mode: the common layers, the
    # mode's own layers, and the configured overrides. Bindings for
    # overridden attributes are removed from the other layers.
    def mode_layers(mode_name: ModeName, layers: typing.List[typing.Any]):
        layers = [*common_layers(), *layers]
        overrides = configuration.override_elements.get(mode_name, [])
        for _, component, attribute in overrides:
            for layer in layers:
                if isinstance(layer, dict) and layer.get("component") == component:
                    layer.pop(attribute, None)
        return [
            *layers,
            *(
                {"component": component, attribute: element_name(element)}
                for element, component, attribute in overrides
            ),
        ]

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
                    sends_mode(),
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
                    sends_mode(),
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
                    sends_mode(),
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
