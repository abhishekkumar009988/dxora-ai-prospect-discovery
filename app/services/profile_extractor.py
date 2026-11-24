"""Extract sufficiently attributable public profiles from search provider responses."""
import re
import ipaddress
from urllib.parse import urlsplit, urlunsplit, unquote
from dataclasses import dataclass, field
from app.schemas import SearchResult

EMAIL_RE = re.compile(r"(?<![\w.])([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})(?![\w.])", re.I)
WA_RE = re.compile(r"https://(?:wa\.me|api\.whatsapp\.com/send)\/[0-9?&=+]+", re.I)
PHONE_RE = re.compile(r"(?<!\w)(\+[1-9]\d{7,14})(?!\d)")
SKIP_NAMES = frozenset({"linkedin", "facebook", "instagram", "threads", "youtube", "x", "home", "login", "log in", "sign in", "profile", "search", "videos", "posts", "account", "explore"})

@dataclass
class Candidate:
    name: str
    url: str
    platform: str
    evidence: str
    location: str = ""
    emails: set[str] = field(default_factory=set)
    phones: set[str] = field(default_factory=set)
    whatsapp: set[str] = field(default_factory=set)


def canonical_public_url(value: str) -> str | None:
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
            return None
        hostname = (parsed.hostname or "").lower().rstrip(".")
        if not hostname or hostname in ("localhost", "localhost.localdomain") or hostname.endswith(".local") or hostname.startswith("www.localhost"):
            return None
        try:
            ipaddress.ip_address(hostname)
            return None
        except ValueError:
            pass
        if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", hostname):
            return None
        path = unquote(parsed.path)
        if any(ord(c) < 32 for c in path) or ".." in path.split("/"):
            return None
        path = re.sub(r"/+", "/", path).rstrip("/")
        return urlunsplit(("https", hostname, path, "", ""))
    except (TypeError, ValueError):
        return None


def classify(url: str) -> str | None:
    p = urlsplit(url)
    host = (p.hostname or "").removeprefix("www.").lower()
    path = p.path.lower()
    seg = path.strip("/").split("/")
    if host in ("linkedin.com", "uk.linkedin.com", "in.linkedin.com") and len(seg) >= 2 and seg[0] in ("in", "company"):
        return "LinkedIn"
    if host in ("x.com", "twitter.com") and len(seg) == 1 and seg[0] not in ("home", "search", "i", "settings", "explore", "login"):
        return "X"
    if host == "youtube.com" and (path.startswith("/@") or path.startswith("/channel/") or path.startswith("/c/")):
        return "YouTube"
    if host == "instagram.com" and len(seg) == 1 and seg[0] not in ("p", "reel", "stories", "explore", "accounts", "direct"):
        return "Instagram"
    if host in ("facebook.com", "m.facebook.com") and path.strip("/") and not path.startswith(("/login", "/watch", "/events", "/groups", "/reel", "/share")):
        return "Facebook"
    if host in ("threads.net", "threads.com") and path.startswith("/@"):
        return "Threads"
    return None


def extract_name(title: str, platform: str) -> str | None:
    # Search engines can return marketing titles or login prompts; never infer from URL handles alone.
    text = re.sub(r"<[^>]+>", " ", title or "")
    text = re.split(r"\s+[|–-]\s+|\s+\(@", text, maxsplit=1)[0]
    text = re.sub(r"\s+(?:on\s+)?(?:LinkedIn|Facebook|Instagram|YouTube|Threads|Twitter|X)(?:\s+Profile)?$", "", text, flags=re.I)
    text = text.strip(" -|\t\n·•").strip()
    if not (2 <= len(text) <= 90) or text.lower() in SKIP_NAMES or not re.search(r"[A-Za-z]", text):
        return None
    if re.search(r"(log\s*in|sign\s*up|forgot\s*password|\bsearch\b|\bresults\b)", text, re.I):
        return None
    return text


def extract_candidate(result: SearchResult) -> Candidate | None:
    url = canonical_public_url(result.url)
    platform = classify(url) if url else None
    if not platform:
        return None
    name = extract_name(result.title, platform)
    if not name:
        return None
    evidence = " ".join((result.title, result.description))[:1000]
    c = Candidate(name=name, url=url, platform=platform, evidence=evidence)
    # Contact evidence must appear in the *same* public search hit as the identified profile.
    # No address or phone is guessed from names or handle patterns.
    c.emails = {e.lower() for e in EMAIL_RE.findall(evidence) if not e.endswith((".png", ".jpg"))}
    c.phones = {p for p in PHONE_RE.findall(evidence) if 8 <= len(p.lstrip("+")) <= 15}
    c.whatsapp = {m for m in WA_RE.findall(evidence) if canonical_public_url(m)}
    return c
