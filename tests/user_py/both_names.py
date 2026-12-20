# Invalid: exports both names.
from .configuration import Configuration

configuration = Configuration()


def get_configuration(context):
    return Configuration()
