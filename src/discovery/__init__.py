from src.discovery.base import BaseDiscoverer
from src.discovery.github_discovery import GitHubDiscoverer
from src.discovery.huggingface_discovery import HuggingFaceDiscoverer
from src.discovery.youtube_discovery import YouTubeDiscoverer
from src.discovery.news_discovery import NewsDiscoverer
from src.discovery.website_discovery import WebsiteDiscoverer
from src.discovery.directory_discovery import DirectoryDiscoverer
from src.discovery.task_catalog import TaskCatalogDiscoverer
from src.discovery.company_catalog import CompanyDiscoverer

ALL_DISCOVERERS: list[type[BaseDiscoverer]] = [
    GitHubDiscoverer,
    HuggingFaceDiscoverer,
    YouTubeDiscoverer,
    NewsDiscoverer,
    WebsiteDiscoverer,
    DirectoryDiscoverer,
    TaskCatalogDiscoverer,
    CompanyDiscoverer,
]

__all__ = [
    "BaseDiscoverer", "GitHubDiscoverer", "HuggingFaceDiscoverer",
    "YouTubeDiscoverer", "NewsDiscoverer", "WebsiteDiscoverer",
    "DirectoryDiscoverer", "TaskCatalogDiscoverer", "CompanyDiscoverer", "ALL_DISCOVERERS",
]
