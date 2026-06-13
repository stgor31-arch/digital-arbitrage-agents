from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Iterable
from urllib.parse import quote_plus, urljoin

import requests
from sqlalchemy.orm import Session

from app.models.supply_item import SupplyItem
from app.services.database import create_supply_item

CATEGORY_SUPPLY_KEYWORDS = {
    "telegram_bot": ["telegram bot", "телеграм бот", "бот для заявок"],
    "spreadsheet": ["excel dashboard", "таблица excel", "google sheets template"],
    "website": ["landing page template", "сайт под ключ", "website template"],
    "ai_automation": ["automation script", "ai automation", "автоматизация"],
    "parser": ["parser script", "web scraper", "парсер"],
    "presentation": ["presentation template", "презентация"],
    "no_code": ["no-code template", "notion template", "airtable template"],
}


@dataclass(frozen=True)
class RawSupplyOffer:
    source: str
    keyword: str
    title: str
    description: str | None
    url: str | None
    category: str | None = None
    price: float | None = None
    delivery_time: str | None = None
    seller_rating: float | None = None
    solution_type: str = "unknown"
    risk_notes: str | None = None


class _LinkTextParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self._active_href: str | None = None
        self._active_text: list[str] = []
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self._active_href = urljoin(self.base_url, href)
            self._active_text = []

    def handle_data(self, data: str) -> None:
        if self._active_href:
            self._active_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or not self._active_href:
            return
        title = _clean_text(" ".join(self._active_text))
        if title:
            self.links.append((title, self._active_href))
        self._active_href = None
        self._active_text = []


class SupplySearchCollector:
    def __init__(
        self,
        *,
        categories: Iterable[str] | None = None,
        keywords_by_category: dict[str, list[str]] | None = None,
    ) -> None:
        self.keywords_by_category = keywords_by_category or CATEGORY_SUPPLY_KEYWORDS
        self.categories = list(categories or self.keywords_by_category.keys())

    def collect(self) -> list[RawSupplyOffer]:
        raise NotImplementedError

    def save_supply_items(
        self,
        db: Session,
        offers: list[RawSupplyOffer],
    ) -> list[SupplyItem]:
        return [
            create_supply_item(
                db,
                source=offer.source,
                title=offer.title,
                description=offer.description,
                category=offer.category,
                price=offer.price,
                cost_min=offer.price,
                cost_max=offer.price,
                delivery_time=offer.delivery_time,
                seller_rating=offer.seller_rating,
                solution_type=offer.solution_type,
                summary=offer.description or offer.title,
                risk_notes=offer.risk_notes,
                is_valid_supply=True,
                url=offer.url,
            )
            for offer in offers
        ]

    def collect_and_save(self, db: Session) -> list[SupplyItem]:
        return self.save_supply_items(db, self.collect())

    def _iter_category_keywords(self) -> Iterable[tuple[str, str]]:
        for category in self.categories:
            for keyword in self.keywords_by_category.get(category, []):
                yield category, keyword


class KworkSupplyCollector(SupplySearchCollector):
    source = "kwork"
    base_url = "https://kwork.ru"

    def __init__(
        self,
        *,
        categories: Iterable[str] | None = None,
        keywords_by_category: dict[str, list[str]] | None = None,
        session: requests.Session | None = None,
        timeout: int = 20,
    ) -> None:
        super().__init__(
            categories=categories,
            keywords_by_category=keywords_by_category,
        )
        self.session = session or requests.Session()
        self.timeout = timeout

    def collect(self) -> list[RawSupplyOffer]:
        offers = []
        for category, keyword in self._iter_category_keywords():
            response = self.session.get(
                self.search_url(keyword),
                timeout=self.timeout,
                headers={"User-Agent": "Mozilla/5.0 digital-arbitrage-agents/0.1"},
            )
            response.raise_for_status()
            offers.extend(self._parse_search_results(category, keyword, response.text))
        return _deduplicate_offers(offers)

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/search?query={quote_plus(keyword)}"

    def _parse_search_results(
        self,
        category: str,
        keyword: str,
        html: str,
    ) -> list[RawSupplyOffer]:
        parser = _LinkTextParser(self.base_url)
        parser.feed(html)
        offers = []
        for title, url in parser.links:
            if "/kwork/" not in url or len(title) < 8:
                continue
            nearby_text = _nearby_text(html, title)
            price = _extract_price(nearby_text)
            offers.append(
                RawSupplyOffer(
                    source=self.source,
                    keyword=keyword,
                    title=title,
                    description=nearby_text or title,
                    url=url,
                    category=category,
                    price=price,
                    delivery_time=_extract_delivery_time(nearby_text),
                    solution_type="freelancer_service",
                    risk_notes="Verify delivery scope, revisions, and rights before resale.",
                )
            )
        return offers


class GitHubSupplyCollector(SupplySearchCollector):
    source = "github"
    api_url = "https://api.github.com/search/repositories"

    def __init__(
        self,
        *,
        categories: Iterable[str] | None = None,
        keywords_by_category: dict[str, list[str]] | None = None,
        session: requests.Session | None = None,
        timeout: int = 20,
        per_page: int = 5,
    ) -> None:
        super().__init__(
            categories=categories,
            keywords_by_category=keywords_by_category,
        )
        self.session = session or requests.Session()
        self.timeout = timeout
        self.per_page = per_page

    def collect(self) -> list[RawSupplyOffer]:
        offers = []
        for category, keyword in self._iter_category_keywords():
            response = self.session.get(
                self.api_url,
                params={
                    "q": f"{keyword} in:name,description",
                    "sort": "stars",
                    "order": "desc",
                    "per_page": self.per_page,
                },
                timeout=self.timeout,
                headers={"Accept": "application/vnd.github+json"},
            )
            response.raise_for_status()
            offers.extend(self._parse_response(category, keyword, response.json()))
        return _deduplicate_offers(offers)

    def _parse_response(
        self,
        category: str,
        keyword: str,
        data: dict,
    ) -> list[RawSupplyOffer]:
        offers = []
        for item in data.get("items", []):
            title = item.get("full_name") or item.get("name")
            if not title:
                continue
            license_info = item.get("license") or {}
            license_name = license_info.get("spdx_id") or license_info.get("name")
            offers.append(
                RawSupplyOffer(
                    source=self.source,
                    keyword=keyword,
                    title=title,
                    description=item.get("description"),
                    url=item.get("html_url"),
                    category=category,
                    price=0,
                    delivery_time="instant",
                    seller_rating=float(item.get("stargazers_count") or 0),
                    solution_type="open_source_code",
                    risk_notes=f"Check license and maintenance status. License: {license_name or 'unknown'}.",
                )
            )
        return offers


class KworkGitHubSupplyCollector(SupplySearchCollector):
    def __init__(
        self,
        *,
        categories: Iterable[str] | None = None,
        collectors: list[SupplySearchCollector] | None = None,
    ) -> None:
        super().__init__(categories=categories)
        self.collectors = collectors or [
            KworkSupplyCollector(categories=self.categories),
            GitHubSupplyCollector(categories=self.categories),
        ]

    def collect(self) -> list[RawSupplyOffer]:
        offers = []
        for collector in self.collectors:
            offers.extend(collector.collect())
        return _deduplicate_offers(offers)

    def collect_and_save(self, db: Session) -> list[SupplyItem]:
        return self.save_supply_items(db, self.collect())


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _nearby_text(html: str, title: str, window: int = 500) -> str:
    index = html.find(title)
    if index == -1:
        return title
    start = max(0, index - window)
    end = min(len(html), index + len(title) + window)
    return _clean_text(re.sub(r"<[^>]+>", " ", html[start:end]))


def _extract_price(text: str) -> float | None:
    matches = re.findall(r"(\d[\d\s]{1,})\s*(?:₽|руб|р\.|RUB)", text, flags=re.I)
    if not matches:
        return None
    return float(matches[0].replace(" ", ""))


def _extract_delivery_time(text: str) -> str | None:
    match = re.search(r"(\d+)\s*(день|дня|дней|day|days)", text, flags=re.I)
    if not match:
        return None
    return match.group(0)


def _deduplicate_offers(offers: list[RawSupplyOffer]) -> list[RawSupplyOffer]:
    seen = set()
    unique = []
    for offer in offers:
        key = (offer.source, offer.url or offer.title)
        if key in seen:
            continue
        seen.add(key)
        unique.append(offer)
    return unique
