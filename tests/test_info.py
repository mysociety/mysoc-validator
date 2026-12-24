import pytest
from mysoc_validator import ConsInfo, InfoCollection, PersonInfo
from mysoc_validator.models.xml_base import AsAttrStr, XMLDict
from pydantic import ValidationError


class SocialInfo(PersonInfo):
    facebook_page: str | None = None
    twitter_username: str | None = None
    bluesky_handle: str | None = None
    instagram_username: str | None = None
    threads_username: str | None = None


class SocialInfoMissingField(PersonInfo):
    twitter_username: str | None = None


class DemoDataModel(PersonInfo):
    regmem_info: XMLDict
    random_string: AsAttrStr


def test_person_info_validates():
    """Verify person info validates."""
    info = InfoCollection[PersonInfo].from_parlparse("social-media-commons")
    assert len(info.items) > 0


def test_subclassed_info_validates():
    """Verify subclassed info validates."""
    info = InfoCollection[SocialInfo].from_parlparse("social-media-commons")
    assert len(info.items) > 0


def test_subclassed_info_missing_field():
    """Verify subclassed info missing field."""
    with pytest.raises(ValidationError):
        InfoCollection[SocialInfoMissingField].from_parlparse("social-media-commons")


def test_cons_info_validates():
    """Verify cons info validates."""
    info = InfoCollection[ConsInfo].from_parlparse("constituency-links")
    assert len(info.items) > 0


example_xml_data = """
<?xml version="1.0" encoding="UTF-8"?>
<twfy>
  <personinfo id="uk.org.publicwhip/person/10001">
    <regmem_info>{"hello": ["yes", "no"]}</regmem_info>
    <random_string>banana</random_string>
  </personinfo>
</twfy>
"""


def test_attr_xml():
    """Verify attr xml."""
    item = DemoDataModel(
        person_id="uk.org.publicwhip/person/10001",
        regmem_info={"hello": ["yes", "no"]},
        random_string="banana",
    )

    items = InfoCollection[DemoDataModel](items=[item])

    xml_data = items.model_dump_xml()
    json_data = items.model_dump_json()

    # Which looks like

    assert xml_data.strip() == example_xml_data.strip()

    reread = InfoCollection[DemoDataModel].model_validate_xml(xml_data)
    new_json_data = reread.model_dump_json()
    assert json_data == new_json_data

    # which can either be round-triped in the same model - or read by the generic model like this

    generic_read = (
        InfoCollection[PersonInfo].model_validate_xml(xml_data).promote_children()
    )

    assert generic_read.items[0].random_string == "banana"


def test_xml_extra_override_is_local_to_one_read(tmp_path) -> None:
    """
    Overriding validation for one XML file leaves the base model unchanged.
    """
    path = tmp_path / "info.xml"
    path.write_text('<personinfo id="uk.org.publicwhip/person/1" example="1"/>')
    with pytest.raises(ValidationError, match="extra_forbidden"):
        PersonInfo.from_xml_path(path, extra="forbid")
    assert PersonInfo.from_xml_path(path, extra="ignore").model_extra is None
    assert PersonInfo.from_xml_path(path).model_extra == {"example": "1"}
