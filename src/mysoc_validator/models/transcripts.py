"""
Structure for handling a transcript file.
"""

from __future__ import annotations

import datetime
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import (
    Annotated,
    Any,
    ClassVar,
    Literal,
    NamedTuple,
    Protocol,
    Self,
    TypeVar,
    runtime_checkable,
)

from pydantic import AliasChoices, Discriminator, Field, Tag

from ..utils.parlparse.downloader import get_latest_for_date
from .consts import TranscriptType as TranscriptType
from .popolo import Chamber as Chamber
from .xml_base import (
    AsAttr,
    AsAttrSingle,
    BaseXMLModel,
    Items,
    MixedContent,
    StrictBaseXMLModel,
    TextStr,
)

T = TypeVar("T", bound=BaseXMLModel)

gid_pattern = (
    r"^uk\.org\.publicwhip/(?:[a-z-]+(?:/(?:en|cy))?|spor/[a-z0-9]+(?:-[a-z0-9]+)*)/"
    r"\d{4}-\d{2}-\d{2}[a-z]?\.[A-Za-z0-9-]+\.[A-Za-z0-9]+"
)
agreement_gid_pattern = (
    r"uk\.org\.publicwhip\/[a-z]+\/\d{4}-\d{2}-\d{2}[a-z]?\.\d+\.\d+\.a\.\d+"
)
person_or_member_id_pattern = r"(uk\.org\.publicwhip/(person|member)/\d+$|unknown$)"
member_id_pattern = r"(uk\.org\.publicwhip/member/\d+$|unknown$)"
GIDPattern = Annotated[str, Field(pattern=gid_pattern)]


@runtime_checkable
class HasText(Protocol):
    def __str__(self) -> str: ...

    @property
    def id(self) -> str: ...


class GIDRedirect(StrictBaseXMLModel, tags=["gidredirect"]):
    oldgid: GIDPattern
    newgid: GIDPattern
    matchtype: str


class OralHeading(StrictBaseXMLModel, tags=["oral-heading"]):
    id: GIDPattern
    nospeaker: str
    colnum: str
    time: str
    url: str
    content: MixedContent

    def __str__(self):
        return self.content.text


class MajorHeading(StrictBaseXMLModel, tags=["major-heading"]):
    id: GIDPattern
    nospeaker: str | None = None
    colnum: str | None = None
    time: str | None = None
    url: str = ""
    content: MixedContent

    def __str__(self):
        return self.content.text


class MinorHeading(StrictBaseXMLModel, tags=["minor-heading"]):
    id: GIDPattern
    nospeaker: str | None = None
    colnum: str | None = None
    time: str | None = None
    url: str | None = None
    content: MixedContent

    def __str__(self):
        return self.content.text


class Source(StrictBaseXMLModel, tags=["source"]):
    url: str


class SpeechItem(StrictBaseXMLModel, tags=["speech.*", "ques.*", "reply.*"]):
    pid: str | None = None
    qnum: str | None = None
    class_: str | None = Field(
        validation_alias="class", serialization_alias="class", default=None
    )
    pwmotiontext: str | None = None
    content: MixedContent

    def __str__(self):
        return self.content.text


class Question(StrictBaseXMLModel, tags=["ques"]):
    id: GIDPattern
    speakername: str | None = None
    person_id: str | None = Field(pattern=person_or_member_id_pattern, default=None)
    member_id: Annotated[str, Field(pattern=member_id_pattern)] | None = Field(
        validation_alias=AliasChoices("speakerid"),
        serialization_alias="speakerid",
        pattern=member_id_pattern,
        default=None,
    )
    spid: str | None = None
    url: str | None = None
    items: Items[SpeechItem]

    def __str__(self):
        return " ".join(str(item) for item in self.items)


class Reply(StrictBaseXMLModel, tags=["reply"]):
    id: GIDPattern
    speakername: str | None = None
    person_id: str | None = Field(pattern=person_or_member_id_pattern, default=None)
    member_id: Annotated[str, Field(pattern=member_id_pattern)] | None = Field(
        validation_alias=AliasChoices("speakerid"),
        serialization_alias="speakerid",
        pattern=member_id_pattern,
        default=None,
    )
    url: str | None = None
    items: Items[SpeechItem]

    def __str__(self):
        return " ".join(str(item) for item in self.items)


class Speech(StrictBaseXMLModel, tags=["speech"]):
    id: GIDPattern
    type: str = ""
    nospeaker: str | None = None
    speakername: str | None = None
    speakeroffice: str | None = None
    error: str | None = None
    speech_type: str | None = Field(
        validation_alias="speech", serialization_alias="speech", default=None
    )
    person_id: str | None = Field(pattern=person_or_member_id_pattern, default=None)
    member_id: Annotated[str, Field(pattern=member_id_pattern)] | None = Field(
        validation_alias=AliasChoices("speakerid"),
        serialization_alias="speakerid",
        pattern=member_id_pattern,
        default=None,
    )
    colnum: str | None = None
    time: str | None = None
    url: str | None = None
    oral_qnum: str | None = Field(
        validation_alias="oral-qnum", serialization_alias="oral-qnum", default=None
    )
    original_lang: str | None = None
    items: Items[SpeechItem] = Field(
        validation_alias=AliasChoices("items", "@children"),
        serialization_alias="@children",
        default_factory=list,
    )


VOTE_COUNT_FIELDS = {
    "aye": "ayes",
    "for": "ayes",
    "no": "noes",
    "against": "noes",
    "neutral": "neutral",
    "abstain": "neutral",
    "abstentions": "neutral",
    "absent": "absent",
    "didnotvote": "absent",
    "spoiledvotes": "spoiled",
    "content": "content",
    "not-content": "not_content",
}


class DivisionCount(StrictBaseXMLModel, tags=["divisioncount"]):
    content: int | None = None
    not_content: int | None = Field(
        default=None, validation_alias="not-content", serialization_alias="not-content"
    )
    ayes: int | None = Field(validation_alias=AliasChoices("ayes", "for"), default=None)
    noes: int | None = Field(
        validation_alias=AliasChoices("noes", "against"), default=None
    )
    neutral: int | None = Field(
        validation_alias=AliasChoices("neutral", "abstentions"), default=None
    )
    absent: int | None = Field(validation_alias=AliasChoices("absent"), default=None)
    spoiled: int | None = Field(
        validation_alias=AliasChoices("spoiledvotes"),
        serialization_alias="spoiledvotes",
        default=None,
    )
    tellerayes: int | None = None
    tellernoes: int | None = None

    @classmethod
    def from_representatives(cls, groups: Iterable[RepList]) -> Self:
        """
        Count each listed voter once by group, including votes cast by proxy.
        Aye and no tellers are reported separately. Omitted groups stay unset.
        """
        counts: Counter[str] = Counter()
        for group in groups:
            field = VOTE_COUNT_FIELDS[group.vote]
            counts[field] += len(group.items)
            if field in ("ayes", "noes"):
                for voter in group.items:
                    if isinstance(voter, RepName) and voter.teller == "yes":
                        counts[field] -= 1
                        counts[f"teller{field}"] += 1
        return cls.model_validate(dict(counts))


class MSPName(StrictBaseXMLModel, tags=["mspname"]):
    person_id: str = Field(
        validation_alias=AliasChoices("person_id", "id"),
        serialization_alias="id",
        pattern=person_or_member_id_pattern,
    )  # scotland uses id rather than person_id
    vote: str
    proxy: str | None = None
    name: TextStr


class RepName(
    StrictBaseXMLModel, tags=["repname", "mpname", "msname", "mlaname", "lord"]
):
    person_id: str | None = Field(pattern=person_or_member_id_pattern, default=None)
    member_id: str | None = Field(
        validation_alias=AliasChoices("id"),
        serialization_alias="id",
        pattern=member_id_pattern,
        default=None,
    )
    vote: str
    teller: str | None = None
    proxy: str | None = None
    name: TextStr


def separate_out_msp(value: Any) -> str:
    """
    Discriminate both XML dictionaries and already constructed representatives.
    """
    return "msp" if extract_tag(value) == "mspname" else "rep"


# Keep imports using the original spelling working.
seperate_out_msp = separate_out_msp


class RepList(
    StrictBaseXMLModel,
    tags=["replist", "mplist", "msplist", "mslist", "mlalist", "lordlist"],
):
    # this duplication is in the sources - twfy internally converts to
    # aye, no, both, absent
    vote: Literal[
        "aye",
        "no",
        "neutral",
        "content",
        "not-content",
        "for",
        "against",
        "spoiledvotes",
        "abstain",
        "absent",
        "abstentions",
        "didnotvote",
    ]
    items: Items[
        Annotated[
            Annotated[MSPName, Tag("msp")] | Annotated[RepName, Tag("rep")],
            Discriminator(separate_out_msp),
        ]
    ] = Field(
        validation_alias=AliasChoices("items", "@children"),
        serialization_alias="@children",
        default_factory=list,
    )


class Motion(StrictBaseXMLModel, tags=["motion"]):
    speech_id: GIDPattern
    motion_status: str
    content: MixedContent


class Agreement(StrictBaseXMLModel, tags=["agreement"]):
    agreement_id: str = Field(pattern=agreement_gid_pattern)
    speech_id: GIDPattern
    date: datetime.date
    agreementnumber: int
    nospeaker: bool = True
    rel_motions: AsAttr[list[Motion]] = []


class Division(StrictBaseXMLModel, tags=["division"]):
    id: str = Field(validation_alias=AliasChoices("id", "division_id"))
    nospeaker: bool | None = None
    date: str = Field(
        validation_alias=AliasChoices("divdate", "date"), serialization_alias="divdate"
    )
    divnumber: int
    colnum: int | None = None
    time: str | None = None
    url: str | None = None
    count: AsAttrSingle[DivisionCount | None]
    rel_motions: AsAttr[list[Motion]] = []
    representatives: Items[RepList]

    def validate_counts(self) -> None:
        """
        Check reported totals against the lists, treating missing groups as zero.
        Historical divisions may use different counting rules, so this is opt-in.
        """
        if self.count is None:
            raise ValueError("No division count to validate")
        calculated = DivisionCount.from_representatives(self.representatives)
        for field in DivisionCount.model_fields:
            if field == "tag":
                continue
            reported = getattr(self.count, field)
            actual = getattr(calculated, field) or 0
            if reported is not None and reported != actual:
                raise ValueError(
                    f"Division {self.id}: {field} reports {reported}, counted {actual}"
                )


def extract_tag(v: Any) -> str:
    if isinstance(v, dict):
        tag = v.get("@tag", v.get("tag"))
    else:
        tag = getattr(v, "tag", None)
    if not isinstance(tag, str):
        raise ValueError(f"Cannot extract tag from {v}")
    return tag


class HeaderSpeechTuple(NamedTuple):
    major_heading: MajorHeading | None
    minor_heading: MinorHeading | None
    speech: Speech
    speech_index: int


class Transcript(StrictBaseXMLModel, tags=["publicwhip"]):
    Chamber: ClassVar[type[Chamber]] = Chamber
    TranscriptType: ClassVar[type[TranscriptType]] = TranscriptType
    scraper_version: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "scraper_version", "scraperversion", "scrapeversion"
        ),
        serialization_alias="scraperversion",
    )
    latest: str | None = Field(default=None)
    items: Items[
        Annotated[
            Annotated[Speech, Tag("speech")]
            | Annotated[Division, Tag("division")]
            | Annotated[GIDRedirect, Tag("gidredirect")]
            | Annotated[OralHeading, Tag("oral-heading")]
            | Annotated[MajorHeading, Tag("major-heading")]
            | Annotated[MinorHeading, Tag("minor-heading")]
            | Annotated[Agreement, Tag("agreement")]
            | Annotated[Source, Tag("source")]
            | Annotated[Question, Tag("ques")]
            | Annotated[Reply, Tag("reply")],
            Discriminator(extract_tag),
        ]
    ]

    @classmethod
    def from_parlparse(
        cls,
        date: datetime.date,
        chamber: Chamber = Chamber.COMMONS,
        transcript_type: TranscriptType = TranscriptType.DEBATES,
    ) -> Transcript:
        file_path = get_latest_for_date(
            date, chamber=chamber, transcript_type=transcript_type
        )
        return cls.from_xml_path(file_path)

    def iter_type(self, type: type[T]) -> Iterator[T]:
        return (item for item in self.items if isinstance(item, type))

    def iter_speeches(self):
        return self.iter_type(Speech)

    def iter_headed_speeches(self) -> Iterator[HeaderSpeechTuple]:
        """
        Return a tuple covering the major heading, minor heading, speech
        and the speeches index within the current minor heading.
        """
        major_heading = None
        minor_heading = None
        speech_index = -1

        for item in self.items:
            if isinstance(item, MajorHeading):
                major_heading = item
                minor_heading = None
            elif isinstance(item, MinorHeading):
                minor_heading = item
                speech_index = -1
            elif isinstance(item, Speech):
                speech_index += 1
                yield HeaderSpeechTuple(
                    major_heading, minor_heading, item, speech_index
                )

    def iter_has_text(self) -> Iterator[HasText]:
        return (item for item in self.items if isinstance(item, HasText))
