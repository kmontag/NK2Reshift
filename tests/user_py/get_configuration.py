# A configuration that depends on the Set. The tests pass a fake song
# with a `mode` attribute.
from .configuration import Configuration


def get_configuration(context):
    return Configuration(initial_mode=context.song.mode)
