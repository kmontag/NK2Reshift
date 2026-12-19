# This file defines the configuration schema and defaults for the
# application.
#
# To customize these settings, create a file called
# `user.py` in this directory, and export a custom
# `Configuration` instance named `configuration`, for example:
#
#   # user.py
#   from .configuration import cc_button, Configuration
#
#   configuration = Configuration(
#       track_left_button=cc_button(50),
#       track_right_button=cc_button(51),
#       # ...
#   )
#
# Alternatively, export a function named `get_configuration`, which
# receives a `ConfigurationContext` and returns a `Configuration`. It's
# called whenever the control surface is created, i.e. at startup and
# whenever a Set is loaded, so it can return a different configuration
# per Set:
#
#   # user.py
#   from .configuration import Configuration, ConfigurationContext
#
#   def get_configuration(context: ConfigurationContext) -> Configuration:
#       if any(track.name == "Synths" for track in context.song.tracks):
#           return Configuration(initial_mode="ctrl")
#       return Configuration()
#
# If `user.py` can't be loaded or doesn't provide a valid
# configuration, the default configuration is used, and the error is
# written to Live's log.
from __future__ import annotations

import collections.abc
import dataclasses
import importlib
import Live
import logging
import traceback
import types
import typing

from ableton.v3.control_surface import MIDI_CC_TYPE, MIDI_NOTE_TYPE, MIDI_PB_TYPE

if typing.TYPE_CHECKING:
    # Type-only, since `elements` imports this module.
    from .elements import ElementName

logger = logging.getLogger(__name__)

DEFAULT_CHANNEL = 0
MAP_MODES = Live.MidiMap.MapMode


class ButtonConfiguration(typing.NamedTuple):
    identifier: int
    msg_type: int
    channel: int


class EncoderConfiguration(typing.NamedTuple):
    identifier: int
    msg_type: int
    channel: int
    map_mode: int


def cc_button(identifier: int, channel: int = DEFAULT_CHANNEL) -> ButtonConfiguration:
    return ButtonConfiguration(
        identifier=identifier, msg_type=MIDI_CC_TYPE, channel=channel
    )


def cc_encoder(
    identifier: int,
    channel: int = DEFAULT_CHANNEL,
    map_mode: int = MAP_MODES.absolute,
) -> EncoderConfiguration:
    return EncoderConfiguration(
        identifier=identifier, msg_type=MIDI_CC_TYPE, channel=channel, map_mode=map_mode
    )


def note_button(identifier: int, channel: int = DEFAULT_CHANNEL) -> ButtonConfiguration:
    return ButtonConfiguration(
        identifier=identifier, msg_type=MIDI_NOTE_TYPE, channel=channel
    )


def pb_encoder(channel: int = DEFAULT_CHANNEL) -> EncoderConfiguration:
    return EncoderConfiguration(
        identifier=0,
        msg_type=MIDI_PB_TYPE,
        channel=channel,
        map_mode=MAP_MODES.absolute,
    )


# A dataclass rather than a NamedTuple, so fields can only be accessed
# by name, and adding fields can't break unpacking or indexing in
# `user.py`.
@dataclasses.dataclass(frozen=True)
class ConfigurationContext:
    """
    Passed to `get_configuration` in `user.py`. More fields may be added
    in the future.
    """

    # The current Live Set, i.e. a `Live.Song.Song`.
    song: Live.Song.Song


ModeName = typing.Literal["default", "shift", "alt", "ctrl"]

# An element name, or a sequence (e.g. tuple or list) of element names
# to be combined into a single control list in the given order.
OverrideElement = typing.Union["ElementName", typing.Sequence["ElementName"]]

# Element, component name, attribute name, e.g. (("knobs", "sliders"),
# "Device", "parameter_controls").
ElementOverride = tuple[OverrideElement, str, str]


class Configuration(typing.NamedTuple):
    """
    Application configuration, including mappings for all controls on the nanoKONTROL2.

    The default layout can be loaded onto the device by holding the SET and STOP buttons
    while plugging it in. This layout also works with the built-in MackieControl control
    surface.

    All buttons are expected to have momentary behavior.
    """

    #### Physical controls.

    # Transport and navigation buttons.
    track_left_button: ButtonConfiguration = note_button(46)
    track_right_button: ButtonConfiguration = note_button(47)

    cycle_button: ButtonConfiguration = note_button(86)

    marker_set_button: ButtonConfiguration = note_button(82)
    marker_left_button: ButtonConfiguration = note_button(84)
    marker_right_button: ButtonConfiguration = note_button(85)

    rewind_button: ButtonConfiguration = note_button(91)
    fast_forward_button: ButtonConfiguration = note_button(92)
    stop_button: ButtonConfiguration = note_button(93)
    play_button: ButtonConfiguration = note_button(94)
    record_button: ButtonConfiguration = note_button(95)

    # Channel strip buttons.
    solo_buttons: typing.Sequence[ButtonConfiguration] = tuple(
        note_button(8 + i) for i in range(8)
    )
    mute_buttons: typing.Sequence[ButtonConfiguration] = tuple(
        note_button(16 + i) for i in range(8)
    )
    arm_buttons: typing.Sequence[ButtonConfiguration] = tuple(
        note_button(i) for i in range(8)
    )

    # Encoders.
    sliders: typing.Sequence[EncoderConfiguration] = tuple(
        pb_encoder(i) for i in range(8)
    )
    knobs: typing.Sequence[EncoderConfiguration] = tuple(
        cc_encoder(16 + i, map_mode=MAP_MODES.relative_signed_bit) for i in range(8)
    )

    #### Control surface behavior.

    # The mode active at startup. Options are: default, shift, alt,
    # ctrl.
    initial_mode: str = "default"

    # Use Live's legacy "best of" parameter banks instead of the
    # framework's default banks. These pick slightly different
    # parameters for built-in devices, matching the original
    # NanoKontrol2Shift script, and provide at most 8 parameters per
    # device.
    use_best_of_banks: bool = False

    # Scale the volume controls so their full range covers -inf to
    # 0 dB instead of -inf to +6 dB. Live's takeover setting doesn't
    # apply to controls scaled this way. Instead, after a track's
    # volume changes from elsewhere, its control has no effect until
    # it reaches the current volume.
    scale_volume_to_0_db: bool = False

    # Bind elements to component attributes in specific modes. Each
    # override replaces the mode's own binding for the same component
    # and attribute, if any. For example, to control parameters 1-16
    # of the selected device (e.g. Macros 1-16 of a rack) with the
    # knobs and sliders in CTRL mode:
    #
    #   override_elements = {
    #       "ctrl": [(("knobs", "sliders"), "Device", "parameter_controls")]
    #   }
    #
    # The element can be a single name, or a tuple or list of names to
    # combine several elements into one list of controls. Controls are
    # taken in the order the names are listed, and each matrix
    # contributes all of its controls. In the example above, the knobs
    # are parameters 1-8 and the sliders are parameters 9-16. Listing
    # ("sliders", "knobs") instead would swap them. Single buttons can
    # be mixed in too, e.g. ("solo_buttons", "cycle_button") gives 9
    # buttons.
    #
    # Combining elements takes them away from their other bindings in
    # that mode, e.g. the sliders stop controlling volume in CTRL mode
    # above, and get them back when the mode is left.
    #
    # Valid element names are listed in `ElementName`. Component and
    # attribute names are those used in `create_mappings`.
    override_elements: typing.Mapping[ModeName, typing.Sequence[ElementOverride]] = (
        types.MappingProxyType({})
    )


# Control mappings from the original NanoKontrol2Shift layout. To use
# them, do something like the following in `user.py`:
#
#   # user.py
#   from .configuration import NanoKontrol2ShiftConfiguration
#
#   configuration = NanoKontrol2ShiftConfiguration()
#
# Other settings can be passed as keyword arguments, e.g.
# `NanoKontrol2ShiftConfiguration(initial_mode="ctrl")`.
#
# This is a function rather than a `Configuration` subclass, since
# fields overridden in a NamedTuple subclass shadow the values passed
# to the constructor. It keeps its class-style name so existing
# `user.py` files keep working.
def NanoKontrol2ShiftConfiguration(**overrides: typing.Any) -> Configuration:  # noqa: N802, ANN401
    return Configuration(
        track_left_button=cc_button(40),
        track_right_button=cc_button(41),
        cycle_button=cc_button(42),
        marker_set_button=cc_button(43),
        marker_left_button=cc_button(44),
        marker_right_button=cc_button(45),
        rewind_button=cc_button(46),
        fast_forward_button=cc_button(47),
        stop_button=cc_button(48),
        play_button=cc_button(49),
        record_button=cc_button(50),
        solo_buttons=tuple(cc_button(16 + i) for i in range(8)),
        mute_buttons=tuple(cc_button(24 + i) for i in range(8)),
        arm_buttons=tuple(cc_button(32 + i) for i in range(8)),
        sliders=tuple(cc_encoder(i) for i in range(8)),
        knobs=tuple(cc_encoder(8 + i) for i in range(8)),
    )._replace(**overrides)


class ConfigurationError(Exception):
    pass


# Check the parts of a configuration that the type checker would catch,
# since `user.py` usually isn't type-checked. Raises `ConfigurationError`
# if the configuration is invalid.
def validate_configuration(configuration: Configuration) -> None:
    # Imported here, since `elements` imports this module.
    from .elements import ElementName  # noqa: PLC0415

    unknown_modes = set(configuration.override_elements) - set(
        typing.get_args(ModeName)
    )
    if unknown_modes:
        raise ConfigurationError(f"Unknown modes in override_elements: {unknown_modes}")

    # Unordered collections like sets are rejected, since the order of
    # names determines the order of controls.
    for overrides in configuration.override_elements.values():
        for element, _, _ in overrides:
            if not isinstance(element, collections.abc.Sequence):
                raise ConfigurationError(
                    f"Elements in override_elements must be a name or a tuple or list of names: {element!r}"
                )

    unknown_elements = {
        name
        for overrides in configuration.override_elements.values()
        for element, _, _ in overrides
        for name in ((element,) if isinstance(element, str) else element)
    } - set(typing.get_args(ElementName))
    if unknown_elements:
        raise ConfigurationError(
            f"Unknown elements in override_elements: {unknown_elements}"
        )


# Get the configuration from `user.py`, or the default configuration if
# there's no `user.py`. Raises `ConfigurationError` if `user.py` can't
# be used.
def load_configuration(context: ConfigurationContext) -> Configuration:
    # Imported here rather than at the top, since `user.py` imports
    # this module.
    user_module_name = f"{__package__}.user"
    try:
        user_module = importlib.import_module(user_module_name)
    except ModuleNotFoundError as e:
        if e.name != user_module_name:
            raise ConfigurationError(
                f"user.py could not be loaded:\n{traceback.format_exc()}"
            ) from None
        logger.info("loaded default configuration")
        return Configuration()
    # Any error in `user.py` falls back to the default configuration.
    except Exception:  # noqa: BLE001
        raise ConfigurationError(
            f"user.py could not be loaded:\n{traceback.format_exc()}"
        ) from None

    has_configuration = hasattr(user_module, "configuration")
    has_get_configuration = hasattr(user_module, "get_configuration")
    if has_configuration and has_get_configuration:
        raise ConfigurationError(
            "user.py exports both `configuration` and `get_configuration`"
        )

    configuration: object
    if has_get_configuration:
        try:
            configuration = user_module.get_configuration(context)
        except Exception:  # noqa: BLE001
            raise ConfigurationError(
                f"get_configuration in user.py raised an error:\n{traceback.format_exc()}"
            ) from None
    elif has_configuration:
        configuration = user_module.configuration
    else:
        raise ConfigurationError(
            "user.py exports neither `configuration` nor `get_configuration`"
        )

    if not isinstance(configuration, Configuration):
        raise ConfigurationError(
            f"user.py provided a {type(configuration).__name__} instead of a Configuration"
        )
    validate_configuration(configuration)

    logger.info("loaded local configuration")
    return configuration
