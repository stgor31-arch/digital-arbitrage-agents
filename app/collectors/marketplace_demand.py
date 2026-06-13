from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Iterable
from urllib.parse import quote_plus, urljoin

import requests
from sqlalchemy.orm import Session

from app.agents.demand_agent import DemandAgent
from app.models.demand_item import DemandItem
from app.models.raw_demand_result import RawDemandResult
from app.services.database import create_raw_demand_result

DEFAULT_DEMAND_KEYWORDS = [
    "нужен бот",
    "telegram бот",
    "парсер",
    "таблица excel",
    "автоматизация",
    "сайт",
    "презентация",
]


@dataclass(frozen=True)
class RawMarketplaceItem:
    source: str
    keyword: str
    title: str
    description: str | None
    url: str | None
    budget_min: float | None = None
    budget_max: float | None = None

    def to_demand_agent_payload(self) -> dict[str, str | None]:
        text = self.description or self.title
        budget_hint = _format_budget_hint(self.budget_min, self.budget_max)
        if budget_hint:
            text = f"{text}\n\nBudget: {budget_hint}"
        return {
            "source": self.source,
            "title": self.title,
            "text": text,
            "url": self.url,
        }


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
        attr_map = dict(attrs)
        href = attr_map.get("href")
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


class MarketplaceDemandCollector:
    source = "marketplace"
    base_url = ""

    def __init__(
        self,
        *,
        keywords: Iterable[str] | None = None,
        timeout: int = 20,
        session: requests.Session | None = None,
    ) -> None:
        self.keywords = list(keywords or DEFAULT_DEMAND_KEYWORDS)
        self.timeout = timeout
        self.session = session or requests.Session()

    def collect(self) -> list[RawMarketplaceItem]:
        items: list[RawMarketplaceItem] = []
        for keyword in self.keywords:
            html = self._fetch(keyword)
            items.extend(self._parse_search_results(keyword, html))
        return self._deduplicate(items)

    def collect_save_and_classify(
        self,
        db: Session,
        demand_agent: DemandAgent | None = None,
    ) -> list[DemandItem]:
        raw_items = self.collect()
        self.save_raw_results(db, raw_items)
        agent = demand_agent or DemandAgent()
        return agent.collect([item.to_demand_agent_payload() for item in raw_items])

    def save_raw_results(
        self,
        db: Session,
        raw_items: list[RawMarketplaceItem],
    ) -> list[RawDemandResult]:
        return [
            create_raw_demand_result(
                db,
                source=item.source,
                keyword=item.keyword,
                title=item.title,
                description=item.description,
                url=item.url,
                budget_min=item.budget_min,
                budget_max=item.budget_max,
            )
            for item in raw_items
        ]

    def search_url(self, keyword: str) -> str:
        raise NotImplementedError

    def _fetch(self, keyword: str) -> str:
        response = self.session.get(
            self.search_url(keyword),
            timeout=self.timeout,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 digital-arbitrage-agents/0.1 "
                    "(contact: local MVP collector)"
                )
            },
        )
        response.raise_for_status()
        return response.text

    def _parse_search_results(self, keyword: str, html: str) -> list[RawMarketplaceItem]:
        parser = _LinkTextParser(self.base_url)
        parser.feed(html)
        results = []
        for title, url in parser.links:
            if not self._looks_like_demand_link(title, url):
                continue
            nearby_text = self._nearby_text(html, title)
            budget_min, budget_max = _extract_budget(nearby_text)
            results.append(
                RawMarketplaceItem(
                    source=self.source,
                    keyword=keyword,
                    title=title,
                    description=nearby_text or title,
                    url=url,
                    budget_min=budget_min,
                    budget_max=budget_max,
                )
            )
        return results

    def _looks_like_demand_link(self, title: str, url: str) -> bool:
        normalized = title.lower()
        if len(normalized) < 8:
            return False
        if any(skip in normalized for skip in ["войти", "регистрация", "помощь", "пользователь"]):
            return False
        return True

    @staticmethod
    def _nearby_text(html: str, title: str, window: int = 500) -> str:
        index = html.find(title)
        if index == -1:
            return title
        start = max(0, index - window)
        end = min(len(html), index + len(title) + window)
        return _clean_text(re.sub(r"<[^>]+>", " ", html[start:end]))

    @staticmethod
    def _deduplicate(items: list[RawMarketplaceItem]) -> list[RawMarketplaceItem]:
        seen = set()
        unique = []
        for item in items:
            key = (item.source, item.url or item.title)
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique


class KworkDemandCollector(MarketplaceDemandCollector):
    source = "kwork"
    base_url = "https://kwork.ru"

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/projects?keyword={quote_plus(keyword)}"

    def _looks_like_demand_link(self, title: str, url: str) -> bool:
        return super()._looks_like_demand_link(title, url) and bool(
            re.search(r"/projects/\d+", url)
        )


class FLRuDemandCollector(MarketplaceDemandCollector):
    source = "fl.ru"
    base_url = "https://www.fl.ru"

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/projects/?search={quote_plus(keyword)}"

    def _looks_like_demand_link(self, title: str, url: str) -> bool:
        return super()._looks_like_demand_link(title, url) and bool(
            re.search(r"/projects/\d+", url)
        )


class ProfiDemandCollector(MarketplaceDemandCollector):
    source = "profi.ru"
    base_url = "https://profi.ru"

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/backoffice/orders/?keyword={quote_plus(keyword)}"

    def _looks_like_demand_link(self, title: str, url: str) -> bool:
        allowed_paths = ("/backoffice/orders/", "/order/", "/orders/")
        return super()._looks_like_demand_link(title, url) and any(
            path in url for path in allowed_paths
        )


class AvitoDemandCollector(MarketplaceDemandCollector):
    source = "avito.ru"
    base_url = "https://www.avito.ru"

    def search_url(self, keyword: str) -> str:
        return f"{self.base_url}/rossiya/predlozheniya_uslug?q={quote_plus(keyword)}"

    def _looks_like_demand_link(self, title: str, url: str) -> bool:
        allowed_paths = ("/predlozheniya_uslug/", "/uslugi/", "/rabota/")
        return super()._looks_like_demand_link(title, url) and any(
            path in url for path in allowed_paths
        )


class RussianMarketplaceDemandCollector:
    def __init__(
        self,
        *,
        keywords: Iterable[str] | None = None,
        collectors: list[MarketplaceDemandCollector] | None = None,
    ) -> None:
        self.keywords = list(keywords or DEFAULT_DEMAND_KEYWORDS)
        self.collectors = collectors or [
            KworkDemandCollector(keywords=self.keywords),
            FLRuDemandCollector(keywords=self.keywords),
            ProfiDemandCollector(keywords=self.keywords),
            AvitoDemandCollector(keywords=self.keywords),
        ]

    def collect(self) -> list[RawMarketplaceItem]:
        items = []
        for collector in self.collectors:
            items.extend(collector.collect())
        return MarketplaceDemandCollector._deduplicate(items)

    def collect_save_and_classify(
        self,
        db: Session,
        demand_agent: DemandAgent | None = None,
    ) -> list[DemandItem]:
        raw_items = self.collect()
        for collector in self.collectors:
            collector.save_raw_results(
                db,
                [item for item in raw_items if item.source == collector.source],
            )
        agent = demand_agent or DemandAgent()
        return agent.collect([item.to_demand_agent_payload() for item in raw_items])


KworkFLRuDemandCollector = RussianMarketplaceDemandCollector


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _extract_budget(text: str) -> tuple[float | None, float | None]:
    numbers = [
        float(match.replace(" ", ""))
        for match in re.findall(r"(\d[\d\s]{2,})\s*(?:₽|руб|р\.|RUB)", text, flags=re.I)
    ]
    if not numbers:
        return None, None
    return min(numbers), max(numbers)


def _format_budget_hint(
    budget_min: float | None,
    budget_max: float | None,
) -> str | None:
    if budget_min is None and budget_max is None:
        return None
    if budget_min == budget_max or budget_max is None:
        return f"{budget_min:.0f} RUB"
    if budget_min is None:
        return f"up to {budget_max:.0f} RUB"
    return f"{budget_min:.0f}-{budget_max:.0f} RUB"
