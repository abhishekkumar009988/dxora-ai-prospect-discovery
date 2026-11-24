"""High-precision dedup; do not merge names based on fuzzy similarity."""
from collections import defaultdict
from app.schemas import Prospect, SocialLink
from app.services.profile_extractor import Candidate


def consolidate(candidates: list[Candidate]) -> list[Prospect]:
    # Equal public URLs and exact identical verified email identifiers are strong signals.
    # Name+city alone is NOT sufficient: it risks merging different people.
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
    seen_email: dict[str, int] = {}
    for i, c in enumerate(candidates):
        if c.url in seen_url:
            join(i, seen_url[c.url])
        seen_url[c.url] = i
        for email in c.emails:
            if email in seen_email and candidates[seen_email[email]].name.casefold() == c.name.casefold():
                join(i, seen_email[email])
            seen_email[email] = i
    buckets: dict[int, list[Candidate]] = defaultdict(list)
    for i, c in enumerate(candidates):
        buckets[root(i)].append(c)
    output = []
    for rows in buckets.values():
        rows.sort(key=lambda x: (len(x.name.split()) < 2, -len(x.evidence)))
        name = rows[0].name
        location = next((x.location for x in rows if x.location), "")
        links = set()
        for row in rows:
            links.add((row.platform, row.url))
            links |= {("Email", f"mailto:{e}") for e in row.emails}
            links |= {("Phone", f"tel:{p}") for p in row.phones}
            links |= {("WhatsApp", w) for w in row.whatsapp}
        if links:
            output.append(Prospect(name=name, location=location,
                social_link=[SocialLink(platform=p, link=u) for p, u in sorted(links)]))
    return sorted(output, key=lambda p: p.name.casefold())
