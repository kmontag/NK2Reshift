# Invalid: an override for a mode that does not exist.
from .configuration import Configuration

configuration = Configuration(override_elements={"nope": []})
