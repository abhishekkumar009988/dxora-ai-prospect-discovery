"""Conservative evidence-based relevance gating (not query-based assumptions)."""
import re
from app.schemas import SearchIntent
from app.services.profile_extractor import Candidate

STOP = {"in", "the", "of", "and", "a", "an", "to", "for", "at", "with", "people", "persons", "lovers", "enthusiasts", "owners", "individuals", "business", "businesses", "person", "who", "are", "from"}

def tokens(text: str) -> set[str]:
    return {x for x in re.findall(r"[a-z0-9]+", text.lower()) if len(x) >= 3 and x not in STOP}

def check_relevance(candidate: Candidate, intent: SearchIntent) -> bool:
    evidence = candidate.evidence.lower()
    keywords = tokens(intent.interest or intent.audience)
    if not keywords or not (keywords & tokens(evidence)):
        return False
    city = intent.location.city.strip().lower()
    country = intent.location.country.strip().lower()
    # Do not assert residency from a site-specific query alone.
    if city and city not in evidence:
        # Allow common punctuation variant like 'Washington, DC'.
        if re.sub(r"[^a-z0-9]", "", city) not in re.sub(r"[^a-z0-9]", "", evidence):
            return False
    if not city and country and country not in evidence:
        return False
    candidate.location = ", ".join(x for x in (intent.location.city, intent.location.state, intent.location.country) if x) if city else (intent.location.country if country else "")
    return True
