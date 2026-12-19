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
import Live
import typing

from ableton.v3.control_surface import MIDI_CC_TYPE, MIDI_NOTE_TYPE, MIDI_PB_TYPE

if typing.TYPE_CHECKING:
    # Type-only, since `elements` imports this module.
    from .elements import ElementName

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


def cc_button(identifier, channel=DEFAULT_CHANNEL):
    return ButtonConfiguration(
        identifier=identifier, msg_type=MIDI_CC_TYPE, channel=channel
    )


def cc_encoder(identifier, channel=DEFAULT_CHANNEL, map_mode=MAP_MODES.absolute):
    return EncoderConfiguration(
        identifier=identifier, msg_type=MIDI_CC_TYPE, channel=channel, map_mode=map_mode
    )


def note_button(identifier, channel=DEFAULT_CHANNEL):
    return ButtonConfiguration(
        identifier=identifier, msg_type=MIDI_NOTE_TYPE, channel=channel
    )


def pb_encoder(channel=DEFAULT_CHANNEL):
    return EncoderConfiguration(
        identifier=0,
        msg_type=MIDI_PB_TYPE,
        channel=channel,
        map_mode=MAP_MODES.absolute,
    )


ModeName = typing.Literal["default", "shift", "alt", "ctrl"]

# An element name, or a tuple of element names to be combined into a
# single control list in the given order.
OverrideElement = typing.Union["ElementName", typing.Tuple["ElementName", ...]]

# Element, component name, attribute name, e.g. (("knobs", "sliders"),
# "Device", "parameter_controls").
ElementOverride = typing.Tuple[OverrideElement, str, str]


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
    solo_buttons: typing.List[ButtonConfiguration] = [
        note_button(8 + i) for i in range(8)
    ]
    mute_buttons: typing.List[ButtonConfiguration] = [
        note_button(16 + i) for i in range(8)
    ]
    arm_buttons: typing.List[ButtonConfiguration] = [note_button(i) for i in range(8)]

    # Encoders.
    sliders: typing.List[EncoderConfiguration] = [pb_encoder(i) for i in range(8)]
    knobs: typing.List[EncoderConfiguration] = [
        cc_encoder(16 + i, map_mode=MAP_MODES.relative_signed_bit) for i in range(8)
    ]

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
    # The element can be a single name, or a tuple of names to combine
    # several elements into one list of controls. Controls are taken
    # in the order the names are listed, and each matrix contributes
    # all of its controls. In the example above, the knobs are
    # parameters 1-8 and the sliders are parameters 9-16. Listing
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
    override_elements: typing.Dict[ModeName, typing.List[ElementOverride]] = {}


# To use the original NanoKontrol2Shift configuration, do something
# like the following in `user.py`:
#
#   # user.py
#   from .configuration import NanoKontrol2ShiftConfiguration
#
#   configuration = NanoKontrol2ShiftConfiguration()
#
class NanoKontrol2ShiftConfiguration(Configuration):
    """
    Control mappings from the original NanoKontrol2Shift layout.
    """

    track_left_button = cc_button(40)
    track_right_button = cc_button(41)

    cycle_button = cc_button(42)
    marker_set_button = cc_button(43)
    marker_left_button = cc_button(44)
    marker_right_button = cc_button(45)

    rewind_button = cc_button(46)
    fast_forward_button = cc_button(47)
    stop_button = cc_button(48)
    play_button = cc_button(49)
    record_button = cc_button(50)

    solo_buttons = [cc_button(16 + i) for i in range(8)]
    mute_buttons = [cc_button(24 + i) for i in range(8)]
    arm_buttons = [cc_button(32 + i) for i in range(8)]

    sliders = [cc_encoder(i) for i in range(8)]
    knobs = [cc_encoder(8 + i) for i in range(8)]
