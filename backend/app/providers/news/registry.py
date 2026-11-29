import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from ...models import NewsSource

REGISTRY_PATH = Path(__file__).with_name("sources.json")


class Verification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["unverified", "verified", "failed"]
    verified_at: datetime | None
    notes: str


class SourceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name_bn: str
    name_en: str
    website_url: str
    feed_url: str | None
    allowed_feed_hosts: list[str]
    allowed_article_hosts: list[str]
    language: Literal["bn"]
    enabled: bool
    content_policy: Literal["headlines_and_permitted_excerpts_only", "headlines_only"]
    verification: Verification

    @model_validator(mode="after")
    def require_verification(self):
        if self.enabled and (
            self.verification.status != "verified"
            or not self.verification.verified_at
            or not self.feed_url
        ):
            raise ValueError("An enabled publisher requires a verified timestamp and feed URL")
        return self


def load_registry() -> dict[str, SourceSpec]:
    rows = [SourceSpec.model_validate(row) for row in json.loads(REGISTRY_PATH.read_text())]
    registry = {row.slug: row for row in rows}
    if len(registry) != len(rows):
        raise ValueError("Duplicate source slugs")
    return registry


def sync_registry(db, registry):
    with db.session.begin() as session:
        existing = {source.slug: source for source in session.scalars(select(NewsSource))}
        for slug, entry in registry.items():
            fields = entry.model_dump(
                mode="json", exclude={"allowed_feed_hosts", "allowed_article_hosts"}
            )
            row = existing.get(slug)
            if row is None:
                session.add(NewsSource(**fields))
            elif (
                row.verification.get("status") != "verified"
                or entry.verification.status == "verified"
            ):
                if row.feed_url != fields["feed_url"]:
                    row.etag = row.last_modified = row.next_poll_at = None
                for key, value in fields.items():
                    setattr(row, key, value)
