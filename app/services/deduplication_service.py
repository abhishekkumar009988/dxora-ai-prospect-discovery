"""High-precision dedup; do not merge names based on fuzzy similarity."""

from collections import defaultdict

from app.schemas import Prospect, SocialLink
from app.services.profile_extractor import Candidate


def consolidate(candidates: list[Candidate]) -> list[Prospect]:
    # Merge on a canonical URL or a matching name and email, never just name and city.
    parents = list(range(len(candidates)))

    def root(i: int) -> int:
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    def join(a: int, b: int) -> None:
        ra, rb = root(a), root(b)
        if ra != rb:
            parents[max(ra, rb)] = min(ra, rb)

    seen_url: dict[str, int] = {}
    seen_contact: dict[tuple[str, str], int] = {}
    for i, c in enumerate(candidates):
        join(i, seen_url.setdefault(c.url, i))
        # A shared inbox may appear under several names. Keep each name's match.
        for email in c.emails:
            key = (c.name.casefold(), email)
            join(i, seen_contact.setdefault(key, i))
    buckets: dict[int, list[Candidate]] = defaultdict(list)
    for i, c in enumerate(candidates):
        buckets[root(i)].append(c)
    output = []
    for rows in buckets.values():
        # Prefer a full name and richer evidence, then break ties consistently.
        rows.sort(
            key=lambda x: (
                len(x.name.split()) < 2,
                -len(x.evidence),
                x.name.casefold(),
                x.name,
                x.location,
            )
        )
        name = rows[0].name
        location = next((x.location for x in rows if x.location), "")
        links = set()
        for row in rows:
            links.add((row.platform, row.url))
            links |= {("Email", f"mailto:{e}") for e in row.emails}
            links |= {("Phone", f"tel:{p}") for p in row.phones}
            links |= {("WhatsApp", w) for w in row.whatsapp}
        if links:
            output.append(
                Prospect(
                    name=name,
                    location=location,
                    social_link=[
                        SocialLink(platform=p, link=u) for p, u in sorted(links)
                    ],
                )
            )
    return sorted(
        output,
        key=lambda p: (
            p.name.casefold(),
            p.name,
            p.location,
            tuple((s.platform, s.link) for s in p.social_link),
        ),
    )
