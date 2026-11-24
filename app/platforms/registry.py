"""Supported platform constraints. Discovery always uses authorized search endpoints."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Platform:
    name: str
    domain: str

# Google is a search SOURCE; never output a Google SERP as a prospect.
PLATFORMS = (
    Platform("LinkedIn", "linkedin.com/in/"),
    Platform("X", "x.com/"),
    Platform("YouTube", "youtube.com/"),
    Platform("Instagram", "instagram.com/"),
    Platform("Facebook", "facebook.com/"),
    Platform("Threads", "threads.net/"),
)
ALL_PLATFORMS = frozenset(("Google", "LinkedIn", "X", "YouTube", "Instagram", "WhatsApp", "Facebook", "Email", "Phone", "Threads"))
