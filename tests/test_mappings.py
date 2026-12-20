from __future__ import annotations

import types
import typing

import pytest

if typing.TYPE_CHECKING:
    from collections.abc import Callable


class Modules(typing.NamedTuple):
    configuration: typing.Any
    elements: typing.Any
    mappings: typing.Any


@pytest.fixture
def modules(import_module: Callable[[str], typing.Any]) -> Modules:
    return Modules(
        configuration=import_module("configuration"),
        elements=import_module("elements"),
        mappings=import_module("mappings"),
    )


class Mapped(typing.NamedTuple):
    elements: typing.Any
    # Layer lists by mode name.
    modes: dict[str, list[dict[str, object]]]


def _create_mappings(modules: Modules, **configuration_args: object) -> Mapped:
    configuration = modules.configuration.Configuration(**configuration_args)
    elements = modules.elements.Elements(configuration=configuration)
    control_surface = types.SimpleNamespace(elements=elements, component_map={})
    mappings = modules.mappings.create_mappings(
        control_surface, configuration=configuration
    )
    modes = {
        name: mappings["Modes"][name]["modes"]
        for name in ("default", "shift", "alt", "ctrl")
    }
    return Mapped(elements=elements, modes=modes)


def _bindings(layers: list[dict[str, object]], component: str) -> dict[str, object]:
    bindings: dict[str, object] = {}
    for layer in layers:
        if layer.get("component") == component:
            bindings.update({k: v for k, v in layer.items() if k != "component"})
    return bindings


def _controls(element: typing.Any) -> list[object]:  # noqa: ANN401
    return [control for row in element._orig_buttons for control in row]  # noqa: SLF001


def test_every_element_name_is_created(modules: Modules) -> None:
    elements = _create_mappings(modules).elements
    for name in typing.get_args(modules.elements.ElementName):
        assert hasattr(elements, name), name


def test_submatrices(modules: Modules) -> None:
    elements = _create_mappings(modules).elements
    mixer_rows = elements.mixer_buttons._orig_buttons  # noqa: SLF001
    assert _controls(elements.solo_buttons) == mixer_rows[0]
    assert _controls(elements.mute_buttons) == mixer_rows[1]
    assert _controls(elements.arm_buttons) == mixer_rows[2]
    assert (
        _controls(elements.scene_launch_buttons)
        == mixer_rows[1][: modules.elements.NUM_SCENES]
    )


def test_sliders_control_volume_in_every_mode(modules: Modules) -> None:
    for name, layers in _create_mappings(modules).modes.items():
        assert _bindings(layers, "Mixer")["volume_controls"] == "sliders", name


def test_knobs_control_device_in_ctrl_mode(modules: Modules) -> None:
    layers = _create_mappings(modules).modes["ctrl"]
    assert _bindings(layers, "Device")["parameter_controls"] == "knobs"


def test_override_replaces_the_mode_binding(modules: Modules) -> None:
    modes = _create_mappings(
        modules,
        override_elements={"default": [("knobs", "Mixer", "volume_controls")]},
    ).modes
    assert _bindings(modes["default"], "Mixer")["volume_controls"] == "knobs"
    assert _bindings(modes["shift"], "Mixer")["volume_controls"] == "sliders"

    # Only the override binds the attribute.
    bound = [
        layer
        for layer in modes["default"]
        if layer.get("component") == "Mixer" and "volume_controls" in layer
    ]
    assert len(bound) == 1


def test_combined_elements_in_listed_order(modules: Modules) -> None:
    mapped = _create_mappings(
        modules,
        override_elements={
            "ctrl": [(("knobs", "sliders"), "Device", "parameter_controls")],
            "alt": [(["sliders", "cycle_button"], "Device", "parameter_controls")],
        },
    )
    elements = mapped.elements

    assert (
        _bindings(mapped.modes["ctrl"], "Device")["parameter_controls"]
        == "knobs_and_sliders"
    )
    assert _controls(elements.knobs_and_sliders) == [
        *_controls(elements.knobs),
        *_controls(elements.sliders),
    ]
    assert _controls(elements.sliders_and_cycle_button) == [
        *_controls(elements.sliders),
        elements.cycle_button,
    ]


def test_combined_element_is_shared_across_modes(modules: Modules) -> None:
    override = (("knobs", "sliders"), "Device", "parameter_controls")
    mapped = _create_mappings(
        modules, override_elements={"ctrl": [override], "alt": [override]}
    )
    for name in ("ctrl", "alt"):
        assert (
            _bindings(mapped.modes[name], "Device")["parameter_controls"]
            == "knobs_and_sliders"
        )
