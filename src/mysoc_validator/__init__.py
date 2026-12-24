"""
mysoc democracy validation models
"""

from __future__ import annotations

from .models.info import ConsInfo, InfoCollection, PersonInfo
from .models.interests import RegmemRegister
from .models.popolo import (
    Popolo,
    PopoloAmbiguousError,
    PopoloLookupError,
    PopoloNotFoundError,
    PopoloRedirectError,
)
from .models.transcripts import Transcript
from .models.xml_interests import Register as XMLRegister

__version__ = "1.5.1"

__all__ = [
    "Popolo",
    "PopoloAmbiguousError",
    "PopoloLookupError",
    "PopoloNotFoundError",
    "PopoloRedirectError",
    "Transcript",
    "XMLRegister",
    "RegmemRegister",
    "InfoCollection",
    "PersonInfo",
    "ConsInfo",
    "__version__",
]
