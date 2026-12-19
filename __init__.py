from __future__ import annotations

import logging
import typing

from ableton.v3.base import const, inject
from ableton.v3.control_surface import (
    ControlSurface,
    ControlSurfaceSpecification,
    create_skin,
)
from ableton.v3.control_surface.capabilities import (
    CONTROLLER_ID_KEY,
    NOTES_CC,
    PORTS_KEY,
    REMOTE,
    SCRIPT,
    controller_id,
    inport,
    outport,
)
from ableton.v3.control_surface.legacy_bank_definitions import best_of_banks

from .colors import Skin
from .configuration import (
    Configuration,
    ConfigurationContext,
    ConfigurationError,
    load_configuration,
)
from .elements import NUM_SCENES, NUM_TRACKS, Elements
from .mappings import create_mappings
from .mixer import MixerComponent
from .transport import TransportComponent

if typing.TYPE_CHECKING:
    import Live

logger = logging.getLogger(__name__)


def get_capabilities() -> dict[str, typing.Any]:
    return {
        CONTROLLER_ID_KEY: controller_id(
            vendor_id=0x0944,
            product_ids=0x0117,
            model_name=["nanoKONTROL2"],
        ),
        PORTS_KEY: [
            inport(props=[NOTES_CC]),
            inport(props=[NOTES_CC, SCRIPT, REMOTE]),
            outport(props=[NOTES_CC]),
            outport(props=[NOTES_CC, SCRIPT, REMOTE]),
        ],
    }


# The `c_instance` Live passes to the script. Only the parts this
# script uses directly are declared; the framework uses more.
class CInstance(typing.Protocol):
    def song(self) -> Live.Song.Song: ...


def create_instance(c_instance: CInstance) -> NK2Reshift:
    return NK2Reshift(c_instance=c_instance)


class Specification(ControlSurfaceSpecification):
    # Set on the per-instance subclass created by `_create_specification`.
    configuration: Configuration

    identity_response_id_bytes = (0x42, 0x13, 0x01)
    elements_type = Elements
    control_surface_skin = create_skin(skin=Skin)
    num_tracks = NUM_TRACKS
    num_scenes = NUM_SCENES
    create_mappings_function = create_mappings
    component_map: typing.ClassVar[dict[str, typing.Any]] = {
        "Mixer": MixerComponent,
        "Transport": TransportComponent,
    }

    # Use the framework's default bank definitions, and provide up to
    # 16 parameters for the selected device, i.e. two banks at a time.
    # The default mappings only bind the 8 knobs to the device, and
    # the device component connects only as many parameters as it has
    # controls, so the knobs get parameters 1-8 and parameters 9-16 go
    # unused.
    # Parameters 9-16 are only reachable through `override_elements`
    # in the configuration, by binding more than 8 controls to the
    # device's `parameter_controls`, e.g. ("knobs", "sliders") to
    # control all 16 macros of a rack.
    #
    # Devices with only one bank provide just its 8 parameters. For
    # devices with more than one bank, the bank name shown in the
    # status bar covers both banks, e.g. "Macros and Macros 2", even
    # when only the knobs are bound.
    parameter_bank_size = 16


def _create_specification(
    configuration: Configuration,
) -> type[Specification]:
    class ConfiguredSpecification(Specification):
        pass

    ConfiguredSpecification.configuration = configuration
    if configuration.use_best_of_banks:
        ConfiguredSpecification.parameter_bank_definitions = best_of_banks()

    return ConfiguredSpecification


class NK2Reshift(ControlSurface):
    def __init__(
        self, *a: object, c_instance: CInstance | None = None, **k: object
    ) -> None:
        assert c_instance

        # The configuration has to be known before the base class
        # creates the elements.
        error: str | None = None
        try:
            self._configuration = load_configuration(
                ConfigurationContext(song=c_instance.song())
            )
        except ConfigurationError as e:
            error = str(e)
            self._configuration = Configuration()

        if error is not None:
            logger.error("using the default configuration: %s", error)

        super().__init__(
            *a,
            c_instance=c_instance,
            specification=_create_specification(self._configuration),
            **k,
        )

        if error is not None:
            self.show_message(
                "NK2Reshift: The configuration in user.py could not be used, so the default configuration is active. See Log.txt for details."
            )

    # Dependencies to be injected throughout the application.
    #
    # We need the `Any` return type because otherwise the type checker
    # infers `None` as the only valid return type.
    def _get_additional_dependencies(self) -> typing.Any:  # noqa: ANN401
        deps: dict[str, typing.Any] = super()._get_additional_dependencies() or {}

        deps["configuration"] = const(self._configuration)

        return deps

    @staticmethod
    def _create_elements(specification: ControlSurfaceSpecification) -> Elements:
        assert issubclass(typing.cast("type", specification), Specification)
        configuration = typing.cast("Specification", specification).configuration

        # Element creation happens before the main dependency injector
        # is built, so we need to explicitly inject any necessary
        # dependencies for this stage.
        with inject(configuration=const(configuration)).everywhere():
            return typing.cast(
                "Elements",
                super(NK2Reshift, NK2Reshift)._create_elements(specification),
            )

    def setup(self) -> None:
        super().setup()
        logger.info("%s setup complete", self.__class__.__name__)

    def on_identified(self, response_bytes: tuple[int, ...]) -> None:
        super().on_identified(response_bytes)
        logger.info("identified nanoKONTROL2 device")
