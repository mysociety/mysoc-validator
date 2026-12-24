"""
mysoc democracy validation models
"""

from __future__ import annotations

from .models.info import ConsInfo, InfoCollection, PersonInfo
from .models.interests import RegmemRegister
from .models.popolo import Popolo
from .models.transcripts import Transcript
from .models.xml_interests import Register as XMLRegister

__version__ = "1.5.1"

__all__ = [
    "Popolo",
    "Transcript",
    "XMLRegister",
    "RegmemRegister",
    "InfoCollection",
    "PersonInfo",
    "ConsInfo",
    "__version__",
]
