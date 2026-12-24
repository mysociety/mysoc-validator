from __future__ import annotations


import pytest
from pydantic import ValidationError

from mysoc_validator.models.transcripts import (
    MSPName,
    RepList,
    Speech,
)

COMMITTEE_GID = (
    "uk.org.publicwhip/spor/finance-and-public-administration-committee/2025-03-27.0.1"
)


def test_construct_committee_transcript() -> None:
    """
    Accept a Scottish committee report ID.
    """
    assert Speech(id=COMMITTEE_GID).id == COMMITTEE_GID


@pytest.mark.parametrize(
    "path",
    [
        "debates/finance-committee",
        "spwa/finance-committee",
        "spor/a/b",
        "spor/Bad_Name",
        "spor//bad",
    ],
)
def test_invalid_committee_paths(path: str) -> None:
    """
    Only Scottish reports may have one extra committee slug.
    """
    with pytest.raises(ValidationError):
        Speech(id=f"uk.org.publicwhip/{path}/2025-03-27.0.1")


def test_division_construction_and_aliases() -> None:
    """
    Accept model instances and dictionaries using either field names or aliases.
    """
    voter = MSPName(
        person_id="uk.org.publicwhip/person/123", name="Example, Member", vote="for"
    )
    group = RepList(tag="msplist", vote="for", items=[voter])
    for by_alias in (True, False):
        assert RepList.model_validate(group.model_dump(by_alias=by_alias)) == group
    assert isinstance(group.items[0], MSPName)
