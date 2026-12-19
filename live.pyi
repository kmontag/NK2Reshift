import typing

_T = typing.TypeVar("_T")

# Named to match the framework's decorator.
class lazy_attribute(typing.Generic[_T]):  # noqa: N801
    def __init__(
        self, func: typing.Callable[[typing.Any], _T], name: str = ...
    ) -> None: ...
    def __get__(self, obj: typing.Any, cls: typing.Any = ...) -> _T: ...
