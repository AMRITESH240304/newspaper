"""Data passed between the steps."""

from typing import Literal

from pydantic import BaseModel


Topic = Literal["ai", "security-policy", "infrastructure", "engineering"]


class Item(BaseModel):
    id: str
    summary: str
    key_points: list[str]
    category: Literal["news", "tutorial", "opinion", "opportunity"]
    topic: Topic


class Batch(BaseModel):
    items: list[Item]


class Duplicate(BaseModel):
    duplicate_id: str
    kept_id: str


class Figure(BaseModel):
    value: str
    label: str
    story_id: str


class Layout(BaseModel):
    ranked_ids: list[str]
    duplicates: list[Duplicate]
    figures: list[Figure]


class Article(BaseModel):
    id: str
    platform: str
    title: str
    url: str
    image: str = ""
    snippet: str = ""
    content: str = ""
    level: Literal["full", "preview", "email_only"] = "email_only"
    summary: Item | None = None


class Link(BaseModel):
    platform: str
    title: str
    url: str


class Story(Link):
    id: str
    image: str
    summary: str
    key_points: list[str]
    category: str
    topic: Topic | None
    level: str
    also: list[Link]


class Edition(BaseModel):
    """What the website reads from Redis. Changing a field means changing the site too."""

    date: str
    stories: list[Story]  # best first; the first one is the lead
    figures: list[Figure]
    more: list[Link]
