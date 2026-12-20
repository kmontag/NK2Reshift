# An override that combines elements listed in a list rather than a
# tuple.
from .configuration import Configuration

configuration = Configuration(
    override_elements={
        "ctrl": [(["knobs", "sliders"], "Device", "parameter_controls")],
    },
)
