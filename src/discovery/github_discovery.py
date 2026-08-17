"""
GitHub discovery: open-source repositories + MCP servers.

Uses the real GitHub REST v3 Search API (api.github.com). Works
unauthenticated (60 req/hr) or authenticated via GITHUB_TOKEN
(5000 req/hr) — the client degrades automatically.
"""
from __future__ import annotations
from typing import Iterator

from src.config import SETTINGS
from src.discovery.base import BaseDiscoverer
from src.schema import RawRecord
from src.utils.http_client import ResilientClient

API_ROOT = "https://api.github.com"

# Curated search queries: broad AI/ML repo coverage + explicit MCP server surfacing
REPO_QUERIES = [
    ('topic:artificial-intelligence', 'repository', 25),
    ('topic:machine-learning stars:>500', 'repository', 25),
    ('topic:llm', 'repository', 20),
    ('"model context protocol" mcp server in:name,description', 'mcp', 25),
    ('topic:mcp-server', 'mcp', 20),
]


class GitHubDiscoverer(BaseDiscoverer):
    source_name = "github"

    def __init__(self):
        super().__init__()
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if SETTINGS.github_token:
            headers["Authorization"] = f"Bearer {SETTINGS.github_token}"
        self.client = ResilientClient(self.source_name, rps=SETTINGS.github_rps, default_headers=headers)

    @property
    def is_available(self) -> bool:
        return self.client.available

    def discover(self, limit: int) -> Iterator[RawRecord]:
        yielded = 0
        per_query = max(1, limit // len(REPO_QUERIES))
        for query, entity_type, cap in REPO_QUERIES:
            if yielded >= limit:
                break
            n = min(per_query, cap)
            data = self.client.get(
                f"{API_ROOT}/search/repositories",
                params={"q": query, "sort": "stars", "order": "desc", "per_page": n},
            )
            if not data:
                self.log.info("No data for query=%r (source unreachable or rate-limited).", query)
                continue
            for item in data.get("items", []):
                if yielded >= limit:
                    break
                yield self._to_raw(item, entity_type)
                yielded += 1

    @staticmethod
    def _to_raw(item: dict, entity_type: str) -> RawRecord:
        owner = (item.get("owner") or {}).get("login", "")
        return RawRecord(
            entity_type=entity_type,
            name=item.get("name", "unknown"),
            description=(item.get("description") or "").strip(),
            url=item.get("html_url", ""),
            categories=[t for t in (item.get("topics") or [])][:8],
            source_name="GitHub",
            source_url="https://github.com",
            metadata={
                "stars": item.get("stargazers_count", 0),
                "primary_language": item.get("language"),
                "last_updated": item.get("updated_at"),
                "owner": owner,
                "forks": item.get("forks_count", 0),
                "open_issues": item.get("open_issues_count", 0),
                "license": (item.get("license") or {}).get("spdx_id"),
                "install_method": "git clone / package manager (see repo README)",
                "runtime_requirements": item.get("language") or "unspecified",
            },
        )
