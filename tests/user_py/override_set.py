# Invalid: combined elements given as a set, which has no order.
from .configuration import Configuration

configuration = Configuration(
    override_elements={
        "ctrl": [({"knobs", "sliders"}, "Device", "parameter_controls")],
    },
)
