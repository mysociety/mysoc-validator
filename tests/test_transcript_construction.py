from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree
from pydantic import ValidationError

from mysoc_validator.models.transcripts import (
    Division,
    DivisionCount,
    MajorHeading,
    MinorHeading,
    MSPName,
    RepList,
    RepName,
    Speech,
    SpeechItem,
    Transcript,
)
from mysoc_validator.models.xml_base import MixedContentHolder

COMMITTEE_GID = (
    "uk.org.publicwhip/spor/finance-and-public-administration-committee/2025-03-27.0.1"
)


def test_construct_committee_transcript() -> None:
    """
    Build a report from Python objects and read it back using its XML aliases.
    """
    title = MixedContentHolder.from_text("Health & Social Care")
    assert title.raw == "Health &amp; Social Care"
    paragraph = SpeechItem(
        tag="p",
        class_="italic",
        content=MixedContentHolder.from_xml(
            'See <a href="/x?a=1&amp;b=2"><i>café</i></a> now.'
        ),
    )
    assert paragraph.content.text == "See café now."
    report = Transcript(
        items=[
            MajorHeading(id=COMMITTEE_GID, content=title),
            MinorHeading(id=COMMITTEE_GID + "a", content=title),
            Speech(id=COMMITTEE_GID + "b", items=[paragraph], oral_qnum="2"),
            Speech(id="uk.org.publicwhip/spor/2025-03-27.0.1"),
        ]
    )
    xml = report.model_dump_xml()
    assert 'class="italic"' in xml and 'oral-qnum="2"' in xml
    assert 'href="/x?a=1&amp;b=2"' in xml
    assert Transcript.model_validate_xml(xml) == report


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


def test_mixed_content_excludes_parent_tail() -> None:
    """
    Preserve nested text, child tails and escaped characters without moving children.
    """
    parent = etree.fromstring(
        b"<div><p>One <b>two <i>three</i> four</b> five</p> outside</div>"
    )
    element = parent[0]
    content = MixedContentHolder.from_element(element)
    assert content.text == "One two three four five"
    assert content.raw == "One <b>two <i>three</i> four</b> five"
    assert element.tail == " outside" and len(element) == 1
    assert MixedContentHolder.from_xml(content.raw) == content
    plain = MixedContentHolder.from_text("À <b> & >")
    assert plain.raw == "À &lt;b&gt; &amp; &gt;"
    assert MixedContentHolder.from_xml(plain.raw) == plain
    assert MixedContentHolder.from_xml("").raw == ""
    with pytest.raises(etree.XMLSyntaxError):
        MixedContentHolder.from_xml("<b>unfinished")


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
    count = DivisionCount(ayes=1, spoiled=0)
    assert count == DivisionCount.model_validate({"for": 1, "spoiledvotes": 0})
    with pytest.raises(ValidationError, match="extra_forbidden"):
        DivisionCount.model_validate({"spoiled": 0, "unexpected": 1})
    division = Division(
        id="d", date="2025-03-27", divnumber=1, count=count, representatives=[group]
    )
    division.validate_counts()
    xml = division.model_dump_xml()
    assert 'spoiledvotes="0"' in xml
    assert Division.model_validate_xml(xml) == division
    count.ayes = 3
    with pytest.raises(ValueError, match="ayes"):
        division.validate_counts()


def test_division_count_groups() -> None:
    """
    Combine synonymous votes and keep tellers separate from ordinary voters.
    """
    member = RepName(name="Example", vote="aye", proxy="proxy")
    teller = RepName(name="Teller", vote="aye", teller="yes")
    groups = [
        RepList(vote="aye", items=[member, teller]),
        RepList(
            vote="for", items=[MSPName(name="MSP", vote="for", person_id="unknown")]
        ),
        RepList(vote="against"),
        RepList(vote="abstain", items=[RepName(name="A", vote="abstain")]),
        RepList(vote="abstentions", items=[RepName(name="B", vote="abstentions")]),
        RepList(vote="didnotvote", items=[RepName(name="C", vote="didnotvote")]),
        RepList(vote="spoiledvotes"),
        RepList(vote="not-content", items=[RepName(name="D", vote="not-content")]),
    ]
    assert DivisionCount.from_representatives(groups) == DivisionCount(
        ayes=2, tellerayes=1, noes=0, neutral=2, absent=1, spoiled=0, not_content=1
    )


def test_scottish_division_counts() -> None:
    """
    Compare reported counts in the Scottish debate fixture with the named voters.
    """
    transcript = Transcript.from_xml_path(Path("data/sp-debates2026-03-13.xml"))
    divisions = list(transcript.iter_type(Division))
    assert divisions
    for division in divisions:
        division.validate_counts()
