"""Strict input/output contracts for the assessed REST API."""
from pydantic import BaseModel, Field, ConfigDict, field_validator
import re

class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=3, max_length=300)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = re.sub(r"\s+", " ", value).strip()
        if len(value) < 3 or not any(ch.isalpha() for ch in value):
            raise ValueError("query must contain meaningful text")
        if any(ord(ch) < 32 for ch in value):
            raise ValueError("control characters are not allowed")
        return value

class Location(BaseModel):
    city: str = ""
    state: str = ""
    country: str = ""

class SearchIntent(BaseModel):
    interest: str = ""
    audience: str = ""
    location: Location = Field(default_factory=Location)
    target_type: str = "individual"

class SocialLink(BaseModel):
    platform: str
    link: str

class Prospect(BaseModel):
    name: str
    location: str = ""
    social_link: list[SocialLink] = Field(default_factory=list)

class DiscoveryResponse(BaseModel):
    success: bool = True
    query: str
    total_prospects: int
    prospects: list[Prospect]

class SearchResult(BaseModel):
    title: str
    url: str
    description: str = ""
    search_engine: str = ""
