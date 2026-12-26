"""Data passed between the steps."""

from typing import Literal

from pydantic import BaseModel


class Item(BaseModel):
    id: str
    summary: str
    key_points: list[str]
    category: Literal["news", "tutorial", "opinion", "opportunity"]


class Batch(BaseModel):
    items: list[Item]


class Duplicate(BaseModel):
    duplicate_id: str
    kept_id: str


class Layout(BaseModel):
    ranked_ids: list[str]
    duplicates: list[Duplicate]


class Article(BaseModel):
    id: str
    platform: str
    title: str
    url: str
    snippet: str = ""
    content: str = ""
    level: Literal["full", "preview", "email_only"] = "email_only"
    summary: Item | None = None
