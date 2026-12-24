"""
This contains the pydantic schema for a generic register of members interests format.
"""

from __future__ import annotations

import builtins
import datetime
from collections.abc import Iterator
from decimal import Decimal
from enum import Enum
from hashlib import md5
from pathlib import Path
from typing import (
    Annotated,
    Any,
    Generic,
    Literal,
    NamedTuple,
    Protocol,
    TypeVar,
    overload,
    runtime_checkable,
)

from mysoc_validator.models.consts import Chamber
from pydantic import (
    BaseModel,
    Discriminator,
    Field,
    RootModel,
    Tag,
    computed_field,
    model_validator,
)


@runtime_checkable
class DataFrameLike(Protocol):
    """
    The subset of the pandas DataFrame API used to import detail rows.
    """

    def to_dict(self, *, orient: Literal["records"]) -> list[dict[Any, Any]]: ...


ContentType = Literal["string", "markdown", "xml"]
ValidDetailTypes = (
    int | str | Decimal | datetime.date | float | bool | list["RegmemDetailGroup"]
)

T = TypeVar(
    "T",
    bound=ValidDetailTypes,
)


def slugify(s: str) -> str:
    """
    lowercase, space with _, only otherwise alphanumeric, no double __
    """
    # remove non-alphanumeric
    s = "".join([c for c in s if c.isalnum() or c == " "]).strip()
    # replace spaces with _
    s = s.replace(" ", "_")
    # lowercase
    s = s.lower()
    # remove double __
    s = s.replace("__", "_")
    return s


def df_to_details_group(df: DataFrameLike) -> list[RegmemDetailGroup]:
    groups: list[RegmemDetailGroup] = []
    for row in df.to_dict(orient="records"):
        row_group = RegmemDetailGroup()

        for k, v in row.items():
            row_group.append(DETAIL_CLASSES[detail_type(v)](display_as=str(k), value=v))

        groups.append(row_group)

    return groups


class CommonKey(str, Enum):
    COMPANIES_HOUSE = "companies_house"
    URL = "url"
    STANDARDISED_NAME = "standardised_name"
    SIC_CODE = "sic_code"


class RegmemDetail(BaseModel, Generic[T]):
    """
    Flexible model for storing key-value information about an interest.

    This is mostly expressing the complexity of the Commons register.

    Details can also have sub_detail_groups - these are grouped so values can relate to each other.

    This is used for:
    'declaring interest of trip' (entry)
    'leg of journey' (detail)
    'details about leg' (detail in detail)

    The discriminator union applies the correct type validator to the input.

    It's not strictly required for adding new entries, but add correct type information.
    e.g.
    RegmemDetail[datetime.date](slug="date", value=datetime.date(2021, 1, 1))
    """

    source: str = Field(
        default="official",
        description="The source of the information, for flagging when info is added by third parties",
    )
    slug: str | None = None
    display_as: str | None = None
    common_key: CommonKey | None = Field(
        default=None,
        description="For adding a key against standardised list without changing the slug",
    )
    description: str | None = Field(
        default=None, description="A description of the field - rather than the value"
    )
    type: str | None = Field(default=None, description="The type of the value")
    value: T | None = Field(
        default=None, description="Might be a direct value or a list of DetailGroups"
    )
    annotations: list[RegmemAnnotation] = Field(default_factory=list)

    @property
    def sub_detail_groups(self) -> list[RegmemDetailGroup]:
        """
        Shortcut for accessing details of containers
        """
        if isinstance(self.value, list):
            return self.value
        return []

    @model_validator(mode="after")
    def infer_slug(self):
        """
        if slug is missing, infer from display_as and vice versa.
        """
        if not self.slug and self.display_as:
            self.slug = slugify(self.display_as)
        if not self.display_as and self.slug:
            self.display_as = self.slug.replace("_", " ").title()
        return self

    @staticmethod
    def parameterized_class_from_str(type_str: str) -> builtins.type[RegmemDetail[Any]]:
        return DETAIL_CLASSES[type_str]

    def dict_value(self):
        if self.sub_detail_groups:
            return [x.detail_dict() for x in self.sub_detail_groups]
        else:
            return self.value

    def iter_sub_details(self) -> Iterator[RegmemDetail[Any]]:
        for group in self.sub_detail_groups:
            for detail in group:
                yield detail

    @model_validator(mode="after")
    def infer_type(self):
        """
        if type information is missing, infer from value.
        """
        if not self.type and self.value is not None:
            self.type = detail_type(self.value)
        return self


def detail_type(value: Any) -> str:
    """
    Match the serialized discriminator, checking bool before its parent int.
    """
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "int"
    if isinstance(value, Decimal):
        return "decimal"
    if isinstance(value, datetime.date):
        return "date"
    if isinstance(value, float):
        return "float"
    if isinstance(value, list):
        return "container"
    return "string"


def get_tag(v: Any) -> str:
    if isinstance(v, dict):
        return v.get("type") or detail_type(v.get("value"))
    return getattr(v, "type", None) or detail_type(getattr(v, "value", None))


class RegmemDetailGroup(RootModel[Any]):
    """
    This is a container object for groups of details.
    The discriminator union applies the correct type validator
    logic depending on the type property.
    """

    root: list[
        Annotated[
            Annotated[RegmemDetail[int], Tag("int")]
            | Annotated[RegmemDetail[str], Tag("string")]
            | Annotated[RegmemDetail[Decimal], Tag("decimal")]
            | Annotated[RegmemDetail[datetime.date], Tag("date")]
            | Annotated[RegmemDetail[float], Tag("float")]
            | Annotated[RegmemDetail[bool], Tag("boolean")]
            | Annotated[RegmemDetail[list[RegmemDetailGroup]], Tag("container")],
            Discriminator(get_tag),
        ]
    ] = Field(default_factory=list)

    def detail_dict(self) -> dict[str, ValidDetailTypes]:
        """
        Condense a group of details into a dictionary of keys and values.
        """
        return {x.slug: x.dict_value() for x in self.root}  # type: ignore

    def __iter__(  # pyright: ignore[reportIncompatibleMethodOverride]
        self,
    ) -> Iterator[RegmemDetail[Any]]:  # ty: ignore[incompatible-method-override]
        return iter(self.root)

    @overload
    def __getitem__(self, index: int) -> RegmemDetail[Any]: ...

    @overload
    def __getitem__(self, index: slice) -> list[RegmemDetail[Any]]: ...

    def __getitem__(
        self, index: int | slice
    ) -> RegmemDetail[Any] | list[RegmemDetail[Any]]:
        return self.root[index]

    def __len__(self):
        return len(self.root)

    def append(self, item: RegmemDetail[Any], *, source: str | None = None):
        self.check_unique_detail_names([*self.root, item])
        if source:
            item.source = source
        self.root.append(item)

    def extend(self, items: list[RegmemDetail[Any]], *, source: str | None = None):
        self.check_unique_detail_names([*self.root, *items])
        if source:
            for item in items:
                item.source = source
        self.root.extend(items)

    def check_unique_detail_names(self, items: list[RegmemDetail[Any]] | None = None):
        names = [x.slug for x in (self.root if items is None else items)]
        if len(names) != len(set(names)):
            duplicate_names = set([x for x in names if names.count(x) > 1])
            raise ValueError(f"Duplicate detail names in entry: {duplicate_names}")


RegmemDetailContainer = RegmemDetail[list[RegmemDetailGroup]]
DETAIL_CLASSES: dict[str, type[RegmemDetail[Any]]] = {
    "decimal": RegmemDetail[Decimal],
    "date": RegmemDetail[datetime.date],
    "int": RegmemDetail[int],
    "float": RegmemDetail[float],
    "boolean": RegmemDetail[bool],
    "string": RegmemDetail[str],
    "container": RegmemDetailContainer,
}


class RegmemAnnotation(BaseModel):
    """
    A simple Annotation for a register entry.
    """

    author: str
    type: str = "note"
    content: str
    date_added: datetime.date | None = None
    content_format: ContentType = Field(
        default="string", description="The format of the content"
    )

    @model_validator(mode="after")
    def date_is_today(self):
        if not self.date_added:
            self.date_added = datetime.date.today()
        return self


class RegmemInfoBase(BaseModel):
    """
    The core entry where the actual details are.

    The complexity here mostly reflects the Commons register.
    There are concepts of child interests and details.

    Details are a set of key-value pairs (ish - see RegmemDetail).
    Child interests will represent multiple payments from a single source.
    The content for the Commons will be the 'summary' of the interest.
    The Senedd register also uses Details to store information - but does not have a summary.
    When this is storing XML from the legacy format, the description_format is set to 'xml'.

    """

    id: str | None = Field(
        default=None,
        description="A identifier for the entry (may not be unique, and reflect id in original system). If blank a hash is used.",
    )
    content: str = Field(default="", description="The main content of the entry")
    content_format: ContentType = Field(
        default="string", description="The format of the content"
    )
    date_registered: datetime.date | None = None  # or lodged
    date_published: datetime.date | None = None
    date_updated: datetime.date | None = None
    date_received: datetime.date | None = None
    null_entry: bool = Field(
        default=False,
        description="If the entry is saying 'no entries declared' or similar.",
    )
    annotations: list[RegmemAnnotation] = Field(default_factory=list)
    details: RegmemDetailGroup = Field(default_factory=RegmemDetailGroup)
    sub_entries: list[RegmemEntry] = Field(
        default_factory=list,
        description="Sub-entries - for instance multiple payments to this person.",
    )

    def add_details(
        self,
        *,
        source: str | None = None,
        **values: ValidDetailTypes | DataFrameLike,
    ):
        for key, value in values.items():
            if isinstance(value, DataFrameLike):
                value = df_to_details_group(value)
            detail_class = DETAIL_CLASSES[detail_type(value)]
            self.details.append(detail_class(value=value, slug=key), source=source)

    def details_dict(self, reduce: dict[str, list[str]] | None = None):
        """
        Condense the entry and its details into a dictionary of keys and values.

        ``reduce`` can project fields from a container detail into top-level
        columns. It maps the container's slug to the nested slugs to extract. For
        example, given a ``payments`` detail whose value is::

            [
                {
                    "name": "A",
                    "amount": 1,
                },
                {
                    "name": "B",
                    "amount": 2,
                },
            ]

        passing ``reduce={"payments": ["name", "amount"]}`` produces
        ``name=["A", "B"]`` and ``amount=[1, 2]`` in the returned dictionary.
        The original ``payments`` key is removed. A nested record that does not
        contain a requested slug contributes no value to that projected column.
        A reduce key that is not present in the details is ignored.
        """
        data: dict[str, Any] = {"id": self.comparable_id, "content": self.content}
        if self.date_registered:
            data["date_registered"] = self.date_registered.isoformat()
        if self.date_published:
            data["date_published"] = self.date_published.isoformat()
        data |= self.details.detail_dict()

        def extract_description(
            list_of_groups: list[dict[str, ValidDetailTypes]], slug: str
        ) -> list[ValidDetailTypes]:
            return [group[slug] for group in list_of_groups if slug in group]

        if reduce:
            for key, slugs in reduce.items():
                if key in data:
                    for slug in slugs:
                        value = data[key]
                        if isinstance(value, list):
                            data[slug] = extract_description(value, slug)
                    # remove the original key
                    del data[key]
        return data

    def get_detail(self, name: str | CommonKey) -> RegmemDetail[Any] | None:
        for detail in self.details:
            if (
                detail.slug == name
                or detail.display_as == name
                or detail.common_key == name
            ):
                return detail
        return None

    def get_detail_value(self, name: str | CommonKey) -> Any | None:
        detail = self.get_detail(name)
        if detail:
            return detail.value
        return None

    @computed_field
    @property
    def comparable_id(self) -> str:
        if self.id:
            return self.id
        return self.item_hash

    @computed_field
    @property
    def item_hash(self) -> str:
        hash_cols = [
            "content",
            "date_registered",
            "date_published",
            "date_updated",
            "date_received",
            "id",
            "details",
        ]
        data = self.model_dump(include=set(hash_cols))
        data["sub_items"] = [x.item_hash for x in self.sub_entries]
        return md5(str(data).encode()).hexdigest()[:10]


class RegmemEntry(RegmemInfoBase):
    info_type: Literal["entry", "subentry"] = "entry"


class RegmemSummary(RegmemInfoBase):
    info_type: Literal["summary"] = "summary"


class RegmemCategory(BaseModel):
    """
    Across all registers there are different categories of interests.
    We mostly use these to structure the output - they vary by chamber.

    *Ideally* category_id is a number, or at least sortable.

    """

    category_id: str = Field(
        default="", description="The unique identifier for the category"
    )
    category_name: str
    category_description: str | None = None
    legislation_or_rule_name: str | None = None
    legislation_or_rule_url: str | None = None
    summaries: list[RegmemSummary] = Field(default_factory=list)
    entries: list[RegmemEntry] = Field(default_factory=list)

    def entries_and_subentries(self) -> Iterator[RegmemEntry]:
        for entry in self.entries:
            yield entry
            for subentry in entry.sub_entries:
                yield subentry


class RegmemPerson(BaseModel):
    """
    All registered interests for a person.
    Duplicate published_date here with overall register because sometimes
    we know the individual date of publication.
    """

    person_id: str
    person_name: str
    published_date: datetime.date
    chamber: Chamber
    language: Literal["en", "cy"] = "en"
    categories: list[RegmemCategory] = Field(default_factory=list)

    def get_category_from_id(self, category_id: str) -> RegmemCategory:
        for category in self.categories:
            if category.category_id == category_id:
                return category
        raise ValueError(f"Category {category_id} not found in register")


class EntryIterator(NamedTuple):
    person: RegmemPerson
    category: RegmemCategory
    entry: RegmemEntry
    parent_entry: RegmemEntry | None


class RegmemRegister(BaseModel):
    """
    General container for a specific release of a register in a chamber.
    This may in practice be "the public information as of date" rather
    than an explicitly released register.
    """

    chamber: Chamber | None = None
    language: Literal["en", "cy"] | None = "en"
    published_date: datetime.date | None = None
    annotations: list[RegmemAnnotation] = Field(default_factory=list)
    summaries: list[RegmemSummary] = Field(default_factory=list)
    persons: list[RegmemPerson] = Field(default_factory=list)

    @model_validator(mode="after")
    def either_global_or_person_chambers(self):
        """
        We want to make sure either all persons have a chamber and language value,
        or that there is a global one set.

        This is so in principle you could use the format to contain registers from
        multiple chambers.
        """
        if self.chamber is None:
            for person in self.persons:
                if person.chamber is None:
                    raise ValueError("Either global or per-person chamber must be set")
        else:
            # confirm all persons have the same chamber
            for person in self.persons:
                if person.chamber != self.chamber:
                    raise ValueError(
                        "All persons must have the same chamber as the register"
                    )
        if self.language is not None:
            # confirm all persons have the same language
            for person in self.persons:
                if person.language != self.language:
                    raise ValueError(
                        "All persons must have the same language as the register"
                    )
        if self.published_date is None:
            for person in self.persons:
                if person.published_date is None:
                    raise ValueError("Published date must be set")
        return self

    def iter_entries(self) -> Iterator[EntryIterator]:
        for person in self.persons:
            for category in person.categories:
                for entry in category.entries:
                    yield EntryIterator(person, category, entry, None)
                    for subentry in entry.sub_entries:
                        yield EntryIterator(person, category, subentry, entry)

    def get_person_from_id(self, person_id: str) -> RegmemPerson:
        for person in self.persons:
            if person.person_id == person_id:
                return person
        raise ValueError(f"Person {person_id} not found in register")

    @classmethod
    def from_path(cls, path: Path) -> RegmemRegister:
        data = path.read_text()
        return cls.model_validate_json(data)

    def to_path(self, path: Path, full: bool = False):
        if full:
            data = self.model_dump_json(indent=2)
        else:
            data = self.model_dump_json(
                indent=2, exclude_none=True, exclude_defaults=True
            )
        path.write_text(data)
