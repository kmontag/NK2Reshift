# Invalid: get_configuration raises.
def get_configuration(context):
    raise RuntimeError("boom")
