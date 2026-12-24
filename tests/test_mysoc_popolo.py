import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest
import requests
from mysoc_validator.models.dates import FixedDate
from mysoc_validator.models.popolo import (
    Chamber,
    LordName,
    Membership,
    MembershipRedirect,
    Organization,
    Person,
    PersonRedirect,
    Popolo,
    PopoloAmbiguousError,
    Post,
)

iso = date.fromisoformat


@pytest.fixture(scope="session")
def popolo_data():
    return Popolo.from_parlparse()


def test_lookup_from_id(popolo_data: Popolo):
    """Verify lookup from id."""
    person = popolo_data.persons["uk.org.publicwhip/person/10001"]
    assert "Diane Abbott" in person.names_on_date(date=iso("2024-07-31"))


def test_lookup_from_identifer(popolo_data: Popolo):
    """Verify lookup from identifer."""
    person = popolo_data.persons.from_identifier("172", scheme="datadotparl_id")
    assert "Diane Abbott" in person.names_on_date(date=iso("2024-07-31"))


def test_lookup_from_name(popolo_data: Popolo):
    """Verify lookup from name."""
    person = popolo_data.persons.from_name(
        "Elizabeth Truss", chamber_id=Chamber.COMMONS, date=iso("2022-07-31")
    )
    assert person is not None
    assert person.id == "uk.org.publicwhip/person/24941"


def test_lookup_lord_full_title(popolo_data: Popolo):
    # Lord Allan of Hallam — full peerage title lookup
    """Verify lookup lord full title."""
    person = popolo_data.persons.from_name(
        "Lord Allan of Hallam", chamber_id=Chamber.LORDS, date=iso("2024-01-01")
    )
    assert person is not None
    assert person.id == "uk.org.publicwhip/person/10007"


def test_lookup_lord_no_lordname(popolo_data: Popolo):
    # Bishops have no lordname; transcripts use several forms inconsistently
    """Verify lookup lord no lordname."""
    for name in [
        "Bishop of Norwich",  # simple form seen in some transcripts
        "The Bishop of Norwich",  # with "The" prefix
        "The Lord Bishop of Norwich",  # formal Lords chamber style
    ]:
        person = popolo_data.persons.from_name(
            name, chamber_id=Chamber.LORDS, date=iso("2010-01-01")
        )
        assert person is not None, f"Failed to find person for {name!r}"
        assert person.id == "uk.org.publicwhip/person/12844"

    # Earls without a lordname also appear with and without "The"
    for name in ["Earl of Sandwich", "The Earl of Sandwich"]:
        person = popolo_data.persons.from_name(
            name, chamber_id=Chamber.LORDS, date=iso("2010-01-01")
        )
        assert person is not None, f"Failed to find person for {name!r}"
        assert person.id == "uk.org.publicwhip/person/13633"


def test_lookup_historical_name_resolves(popolo_data: Popolo):
    # Nigel Dodds was an MLA for Belfast North long before he became
    # Lord Dodds of Duncairn in 2020 - include_historical_names lets his
    # later peerage name match against his earlier NI Assembly membership.
    """Verify lookup historical name resolves."""
    person = popolo_data.persons.from_name(
        "Lord Dodds of Duncairn",
        chamber_id=Chamber.NORTHERN_IRELAND,
        date=iso("2001-01-01"),
        include_historical_names=True,
    )
    assert person is not None
    assert person.id == "uk.org.publicwhip/person/10857"


def test_lookup_historical_name_requires_flag(popolo_data: Popolo):
    # Without include_historical_names, the same lookup fails - the
    # peerage name wasn't valid on the lookup date.
    """Verify lookup historical name requires flag."""
    person = popolo_data.persons.from_name(
        "Lord Dodds of Duncairn",
        chamber_id=Chamber.NORTHERN_IRELAND,
        date=iso("2001-01-01"),
    )
    assert person is None


def test_lookup_historical_name_still_needs_chamber_eligibility(popolo_data: Popolo):
    # By 2015 Nigel Dodds was no longer an MLA - include_historical_names
    # only widens which of a person's names can match, it doesn't widen
    # who counts as eligible for the chamber on that date.
    """Verify lookup historical name still needs chamber eligibility."""
    person = popolo_data.persons.from_name(
        "Lord Dodds of Duncairn",
        chamber_id=Chamber.NORTHERN_IRELAND,
        date=iso("2015-01-01"),
        include_historical_names=True,
    )
    assert person is None


def test_lookup_historical_name_ambiguous_raises():
    # Two different people who share a chamber/date, both given the same
    # historical alt name, should not silently resolve to either one.
    """Verify lookup historical name ambiguous raises."""
    popolo = Popolo.from_parlparse()
    person_a = popolo.persons["uk.org.publicwhip/person/10001"]
    person_b = popolo.persons["uk.org.publicwhip/person/24941"]

    for person in (person_a, person_b):
        person.add_alt_name(
            one_name="Ambiguous Historical Name",
            start_date=iso("2000-01-01"),
            end_date=iso("2001-01-01"),
        )

    matches = popolo.persons.matching_names(
        "Ambiguous Historical Name",
        chamber_id=Chamber.COMMONS,
        date=iso("2022-07-31"),
        include_historical_names=True,
    )
    assert sorted(person.id for person in matches) == [person_a.id, person_b.id]
    assert not popolo.persons.matching_names(
        "Ambiguous Historical Name", chamber_id=Chamber.COMMONS, date=iso("2022-07-31")
    )
    with pytest.raises(PopoloAmbiguousError):
        popolo.persons.from_name(
            "Ambiguous Historical Name",
            chamber_id=Chamber.COMMONS,
            date=iso("2022-07-31"),
            include_historical_names=True,
        )


def test_valid_addition(popolo_data: Popolo):
    """Verify valid addition."""
    person = popolo_data.persons["uk.org.publicwhip/person/10001"]
    last_membership = person.memberships()[-1]
    if last_membership.end_date == FixedDate.FUTURE:
        # cap membership
        last_membership.end_date = last_membership.start_date + timedelta(days=1)
    new_start_date = last_membership.end_date + timedelta(days=1)
    new_end_date = new_start_date + timedelta(days=365)
    new_membership = Membership(
        id="uk.org.publicwhip/member/122323232",
        person_id=person.id,
        start_date=new_start_date,
        end_date=new_end_date,
        organization_id="labour",
        post_id=last_membership.post_id,
    )
    popolo_data.memberships.extend([new_membership])
    assert popolo_data.memberships.root[-1].id == "uk.org.publicwhip/member/122323232"


def test_invalid_overlapping_memberhsip(popolo_data: Popolo):
    """Verify invalid overlapping memberhsip."""
    person = popolo_data.persons["uk.org.publicwhip/person/10001"]
    last_membership = person.memberships()[-1]
    new_membership = Membership(
        id="uk.org.publicwhip/member/122323232",
        person_id=person.id,
        start_date=last_membership.start_date,
        end_date=last_membership.end_date,
        organization_id="labour",
        post_id=last_membership.post_id,
    )
    with pytest.raises(ValueError):
        popolo_data.memberships.extend([new_membership])


def _popolo_for_org_only_overlap_checks() -> Popolo:
    """
    A minimal Popolo with a person who holds an organisation-only membership
    (post_id is None) in the House of Lords, plus a couple of other
    organisations to check overlaps against.
    """
    return Popolo.model_validate(
        {
            "organizations": [
                {"id": "house-of-lords", "name": "House of Lords"},
                {"id": "committee-a", "name": "Committee A"},
                {"id": "house-of-commons", "name": "House of Commons"},
            ],
            "posts": [
                {
                    "id": "uk.org.publicwhip/cons/1",
                    "label": "Test Seat",
                    "organization_id": "house-of-commons",
                    "role": "Member of Parliament",
                    "area": {"name": "Test Seat"},
                }
            ],
            "persons": [{"id": "uk.org.publicwhip/person/10001"}],
            "memberships": [
                {
                    "id": "uk.org.publicwhip/member/1",
                    "person_id": "uk.org.publicwhip/person/10001",
                    "organization_id": "house-of-lords",
                    "start_date": "2020-01-01",
                    "end_date": "2021-01-01",
                }
            ],
        }
    )


def test_org_only_overlap_allowed_for_different_organizations():
    """
    Organisation-only memberships (no post_id) with the same person but in
    different organisations - e.g. a Lords membership and an overlapping
    committee membership - should be allowed to overlap.
    """
    popolo = _popolo_for_org_only_overlap_checks()
    committee_membership = Membership(
        id="uk.org.publicwhip/member/2",
        person_id="uk.org.publicwhip/person/10001",
        organization_id="committee-a",
        start_date=iso("2020-06-01"),
        end_date=iso("2020-12-01"),
    )
    popolo.memberships.extend([committee_membership])
    assert popolo.memberships.root[-1].id == "uk.org.publicwhip/member/2"


def test_org_only_overlap_rejected_for_same_organization():
    """
    Organisation-only memberships (no post_id) for the same person and the
    same organisation should still be rejected if they overlap.
    """
    popolo = _popolo_for_org_only_overlap_checks()
    duplicate_lords_membership = Membership(
        id="uk.org.publicwhip/member/2",
        person_id="uk.org.publicwhip/person/10001",
        organization_id="house-of-lords",
        start_date=iso("2020-06-01"),
        end_date=iso("2020-12-01"),
    )
    with pytest.raises(ValueError, match="overlaps with membership"):
        popolo.memberships.extend([duplicate_lords_membership])


def test_post_overlap_still_rejected_for_same_post():
    """
    Memberships that share a post_id should remain rejected when they
    overlap, regardless of organization_id.
    """
    popolo = _popolo_for_org_only_overlap_checks()
    commons_membership = Membership(
        id="uk.org.publicwhip/member/2",
        person_id="uk.org.publicwhip/person/10001",
        organization_id="house-of-commons",
        post_id="uk.org.publicwhip/cons/1",
        start_date=iso("2020-06-01"),
        end_date=iso("2020-12-01"),
    )
    popolo.memberships.extend([commons_membership])

    overlapping_commons_membership = Membership(
        id="uk.org.publicwhip/member/3",
        person_id="uk.org.publicwhip/person/10001",
        organization_id="house-of-commons",
        post_id="uk.org.publicwhip/cons/1",
        start_date=iso("2020-08-01"),
        end_date=iso("2021-02-01"),
    )
    with pytest.raises(ValueError, match="overlaps with membership"):
        popolo.memberships.extend([overlapping_commons_membership])


def add_invalid_membership_duplicate_id(popolo_data: Popolo):
    person = popolo_data.persons["uk.org.publicwhip/person/10001"]
    new_membership = Membership(
        id="uk.org.publicwhip/member/10001",
        person_id=person.id,
        start_date=iso("2022-01-01"),
        end_date=iso("2024-01-01"),
        organization_id="conservative",
    )
    with pytest.raises(ValueError):
        popolo_data.memberships.extend([new_membership])


def add_invalid_membership_bad_id_format(popolo_data: Popolo):
    new_membership = Membership(
        id="uk.org.publicwhip/personmembership/10001",
        person_id="uk.org.publicwhip/person/34343243",
        start_date=iso("2022-01-01"),
        end_date=iso("2024-01-01"),
        organization_id="conservative",
    )
    with pytest.raises(ValueError):
        popolo_data.memberships.extend([new_membership])


def add_invalid_membership_not_a_person(popolo_data: Popolo):
    new_membership = Membership(
        id="uk.org.publicwhip/member/10001",
        person_id="uk.org.publicwhip/person/34343243",
        start_date=iso("2022-01-01"),
        end_date=iso("2024-01-01"),
        organization_id="conservative",
    )
    with pytest.raises(ValueError):
        popolo_data.memberships.extend([new_membership])


def test_round_trip():
    """Verify round trip."""
    branch = "master"
    parlparse_url = f"https://raw.githubusercontent.com/mysociety/parlparse/{branch}/members/people.json"

    # don't need to be consistent on final whitespace
    original_text = requests.get(parlparse_url).text.strip()
    popolo = Popolo.model_validate_json(original_text)
    dumped_text = popolo.to_json_str()
    popolo2 = Popolo.model_validate_json(dumped_text)
    dumped_text2 = popolo2.to_json_str()
    assert dumped_text == dumped_text2, "Internal round trip failed"
    assert original_text == dumped_text, "External round trip failed"


def test_write_popolo(popolo_data: Popolo):
    """Verify write popolo."""
    with tempfile.TemporaryDirectory() as temp_dir:
        data_dir = Path(temp_dir, "data")
        data_dir.mkdir()
        dest = Path(data_dir, "people_test_dump.json")
        popolo_data.to_path(dest)
        assert dest.exists()
        Popolo.from_path(dest)  # test reimport parses ok
        dest.unlink()
        data_dir.rmdir()


def test_lord_name_surname_without_lord_style_rejected():
    """A bare surname isn't a valid Lords name - it needs a lordname, or a
    lordofname paired with an honorific_prefix, to build a peerage-style name."""
    with pytest.raises(ValueError, match="also needs a lordname"):
        LordName(note="Main", surname="Smith", honorific_prefix="Baron")

    # surname with lordofname but no honorific_prefix is still not enough
    with pytest.raises(ValueError, match="also needs a lordname"):
        LordName(
            note="Main", surname="Smith", lordofname="Somewhere", honorific_prefix=""
        )


def test_lord_name_surname_with_lord_style_accepted():
    """A surname is fine alongside a lordname, or alongside a lordofname and
    honorific_prefix."""
    LordName(
        note="Main",
        surname="Smith",
        lordname="Smith of Somewhere",
        honorific_prefix="Baron",
    )
    LordName(
        note="Main",
        surname="Smith",
        lordofname="Somewhere",
        honorific_prefix="Baron",
    )


def test_duplicate_person_rejected(popolo_data: Popolo):
    """Appending a Person with an already-existing ID should raise ValueError."""
    dup = Person(id="uk.org.publicwhip/person/10001")
    with pytest.raises(ValueError, match="Duplicate Person id"):
        popolo_data.persons.append(dup)


def test_duplicate_person_redirect_rejected(popolo_data: Popolo):
    """Appending a PersonRedirect whose ID already exists in the list should raise ValueError."""
    # person/10001 already exists as a Person entry
    dup = PersonRedirect(
        id="uk.org.publicwhip/person/10001",
        redirect="uk.org.publicwhip/person/10002",
    )
    with pytest.raises(ValueError, match="Duplicate PersonRedirect id"):
        popolo_data.persons.append(dup)


def test_duplicate_post_rejected(popolo_data: Popolo):
    """Appending a Post with an already-existing ID should raise ValueError."""
    existing: Post = popolo_data.posts.root[0]
    dup = existing.model_copy()
    with pytest.raises(ValueError, match="Duplicate Post id"):
        popolo_data.posts.append(dup)


def test_non_spec_extra_accessors_round_trip():
    """Verify non spec extra accessors round trip."""
    popolo = Popolo.model_validate(
        {
            "organizations": [
                {
                    "id": "body",
                    "name": "Body",
                    "extra": {"upstream_reference": "external/body/1"},
                }
            ]
        }
    )
    organization = popolo.organizations["body"]
    assert organization.extra is not None

    assert organization.extra["upstream_reference"] == "external/body/1"

    organization.extra["sync_metadata"] = {
        "source": "example",
        "revision": 2,
    }
    assert organization.extra["sync_metadata"] == {
        "source": "example",
        "revision": 2,
    }

    dumped = popolo.to_json_str()
    restored = Popolo.model_validate_json(dumped)
    restored_extra = restored.organizations["body"].extra

    assert restored_extra is not None
    assert restored_extra["upstream_reference"] == "external/body/1"
    assert restored_extra["sync_metadata"] == {"source": "example", "revision": 2}
    assert restored.to_json_str() == dumped


def test_organization_supports_supplemental_details():
    """Verify organization supports supplemental details."""
    organization_data = {
        "id": "finance-committee",
        "name": "Finance Committee",
        "abstract": "A finance committee",
        "description": "A longer description",
        "founding_date": "2021-05",
        "dissolution_date": "2026-04-06",
        "links": ["https://example.com/finance-committee"],
        "parent_id": "welsh-parliament",
    }

    organization = Organization.model_validate(organization_data)

    assert organization.model_dump(mode="json", exclude_unset=True) == organization_data


def test_organization_supplemental_details_are_optional():
    """Verify organization supplemental details are optional."""
    organization = Organization(id="body", name="Body")

    assert organization.abstract is None
    assert organization.description is None
    assert organization.founding_date is None
    assert organization.dissolution_date is None
    assert organization.links == []
    assert organization.parent_id is None
    assert organization.model_dump(exclude_unset=True) == {"id": "body", "name": "Body"}


def test_organization_parent_id_is_cross_checked():
    """Verify organization parent id is cross checked."""
    valid = Popolo.model_validate(
        {
            "organizations": [
                {"id": "parent", "name": "Parent"},
                {"id": "child", "name": "Child", "parent_id": "parent"},
            ]
        }
    )
    assert valid.organizations["child"].parent_id == "parent"

    missing_parent_data = {
        "organizations": [
            {"id": "child", "name": "Child", "parent_id": "missing-parent"}
        ]
    }
    with pytest.raises(
        ValueError,
        match=(
            "Organization child refers to invalid parent organization missing-parent"
        ),
    ):
        Popolo.model_validate(missing_parent_data)

    # check that we can skip cross-checks if we want to
    partial = Popolo.model_validate(
        missing_parent_data, context={"skip_cross_checks": True}
    )
    assert partial.organizations["child"].parent_id == "missing-parent"


def test_duplicate_organization_rejected(popolo_data: Popolo):
    """Appending an Organization with an already-existing ID should raise ValueError."""
    dup = Organization(id="house-of-commons", name="Duplicate")
    with pytest.raises(ValueError, match="Duplicate Organization id"):
        popolo_data.organizations.append(dup)


def test_duplicate_membership_redirect_rejected(popolo_data: Popolo):
    """Appending a MembershipRedirect whose ID already exists should raise ValueError."""
    redirects = popolo_data.memberships.redirects()
    if redirects:
        dup = redirects[0].model_copy()
    else:
        first, second = popolo_data.memberships.root[:2]
        dup = MembershipRedirect(id=first.id, redirect=second.id)
    with pytest.raises(ValueError, match="Duplicate MembershipRedirect id"):
        popolo_data.memberships.append(dup)
