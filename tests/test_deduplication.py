"""Order independence and evidence retention with synthetic profiles."""

from itertools import permutations
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.schemas import SearchResult
from app.services.deduplication_service import consolidate
from app.services.llm_service import fallback_intent
from app.services.profile_extractor import Candidate
from app.services.prospect_service import DiscoveryService


def profile(name, handle, email=None):
    return Candidate(
        name,
        f"https://example.org/{handle}",
        "Example",
        "same evidence",
        "Delhi",
        {email} if email else set(),
    )


def test_shared_inbox_keeps_one_group_per_matching_name_in_every_order():
    email = "team@example.org"
    a = profile("Aman Kumar", "a", email)
    b = profile("Riya Shah", "b", email)
    c = profile("Aman Kumar", "c", email)
    for order in permutations([a, b, c]):
        result = consolidate(list(order))
        assert [(p.name, [s.link for s in p.social_link]) for p in result] == [
            ("Aman Kumar", [f"mailto:{email}", a.url, c.url]),
            ("Riya Shah", [f"mailto:{email}", b.url]),
        ]


def test_transitive_url_and_email_matches_have_a_stable_display_name():
    a = profile("Sam", "sam")
    b = profile("Sam Lee", "sam", "sam@example.org")
    c = profile("sam lee", "lee", "sam@example.org")
    for order in permutations([a, b, c]):
        (person,) = consolidate(list(order))
        assert person.name == "Sam Lee"
        assert {s.link for s in person.social_link} == {
            a.url,
            c.url,
            "mailto:sam@example.org",
        }


def test_unrelated_namesakes_stay_separate_in_a_stable_order():
    a = profile("Alex Lee", "alex-a")
    b = profile("Alex Lee", "alex-b")
    assert len(consolidate([a, b])) == 2
    assert consolidate([a, b]) == consolidate([b, a])


@pytest.mark.asyncio
async def test_repeated_profile_preserves_contacts_from_each_relevant_result():
    query = "Football lovers in Washington DC in USA"
    url = "https://www.linkedin.com/in/avery-example"
    hits = [
        SearchResult(
            title="Avery Example | LinkedIn",
            url=url,
            description=f"Football in Washington DC. Contact {value}",
        )
        for value in ("avery@example.org", "+12025550199")
    ]
    llm = AsyncMock()
    llm.understand.return_value = fallback_intent(query)
    search = AsyncMock()
    service = DiscoveryService(Settings(cache_ttl_seconds=0), llm, search)
    for order in permutations(hits):
        search.discover.return_value = (list(order), 0)
        response = await service.discover(query)
        (person,) = response.prospects
        assert {s.link for s in person.social_link} == {
            url,
            "mailto:avery@example.org",
            "tel:+12025550199",
        }
