from __future__ import annotations

import enum
from collections.abc import Iterator
from typing import Any, Generic, TypeVar

from ..._annotations import get_namespace_annotations

TA = TypeVar("TA")


class MiniEnum(Generic[TA]):
    _enum_type: type[TA]

    def __class_getitem__(cls, item: type[TA]):
        class modified_cls(cls):
            _enum_type: type[TA] = item

        return modified_cls

    @classmethod
    def options(cls) -> Iterator[TA]:
        for name, option in cls.__dict__.items():
            if not name.startswith("_") and isinstance(option, cls._enum_type):
                yield option


class TypedEnumType(enum.EnumType):
    def __new__(cls, name: str, bases: Any, dct: dict[str, Any]):
        # Go through the type annotations
        annotations = get_namespace_annotations(dct)
        for attr, typ in annotations.items():
            # if typ is annotated, extract the metadata and use that as
            # the function to create the attribute
            if typ in [str, "str"] and attr not in dct:
                # Assign the auto class to the attribute
                dct[attr] = enum.auto()
        for key, value in dct.items():
            if isinstance(value, str):
                if key.lower() == value.lower() and value != value.lower():
                    raise ValueError(f"value {value} is not lowercase version of {key}")
        # Create the class as normal
        return super().__new__(cls, name, bases, dct)  # type: ignore


class StrEnum(enum.StrEnum, metaclass=TypedEnumType):
    """
    Generate lowercase values for members declared with a str annotation.
    """

    def __repr__(self) -> str:
        return str.__repr__(self.value)
