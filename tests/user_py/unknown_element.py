# Invalid: an override that names an element that does not exist.
from .configuration import Configuration

configuration = Configuration(
    override_elements={
        "ctrl": [(("knobs", "nope"), "Device", "parameter_controls")],
    },
)
