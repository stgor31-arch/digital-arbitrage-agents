from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.collectors.marketplace_demand import (
    AvitoDemandCollector,
    DEFAULT_DEMAND_KEYWORDS,
    FLRuDemandCollector,
    KworkDemandCollector,
    ProfiDemandCollector,
    RawMarketplaceItem,
    RussianMarketplaceDemandCollector,
)
from app.models.base import Base


class FakeResponse:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:
        return None


class FakeSession:
    def __init__(self, html: str) -> None:
        self.html = html
        self.urls = []

    def get(self, url, timeout, headers):
        self.urls.append(url)
        return FakeResponse(self.html)


class FakeDemandAgent:
    def __init__(self) -> None:
        self.received = None

    def collect(self, raw_items):
        self.received = raw_items
        return ["classified-demand"]


@pytest.fixture()
def db_session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_default_keywords_include_required_terms() -> None:
    assert DEFAULT_DEMAND_KEYWORDS == [
        "нужен бот",
        "telegram бот",
        "парсер",
        "таблица excel",
        "автоматизация",
        "сайт",
        "презентация",
    ]


def test_kwork_collector_builds_search_urls_and_parses_results() -> None:
    html = """
    <html>
      <body>
        <a href="/projects/123">Нужен telegram бот для заявок</a>
        <div>Бюджет 15 000 руб. Нужно быстро.</div>
      </body>
    </html>
    """
    session = FakeSession(html)
    collector = KworkDemandCollector(keywords=["telegram бот"], session=session)

    items = collector.collect()

    assert "keyword=telegram+%D0%B1%D0%BE%D1%82" in session.urls[0]
    assert len(items) == 1
    assert items[0].source == "kwork"
    assert items[0].keyword == "telegram бот"
    assert items[0].title == "Нужен telegram бот для заявок"
    assert items[0].url == "https://kwork.ru/projects/123"
    assert items[0].budget_min == 15000
    assert items[0].budget_max == 15000


def test_flru_collector_saves_raw_and_passes_items_to_demand_agent(
    db_session: Session,
) -> None:
    collector = FLRuDemandCollector(keywords=["парсер"], session=FakeSession(""))
    raw_items = [
        RawMarketplaceItem(
            source="fl.ru",
            keyword="парсер",
            title="Нужен парсер сайта",
            description="Нужно собрать данные с сайта. Бюджет 10000 руб.",
            url="https://www.fl.ru/projects/456/parser.html",
            budget_min=10000,
            budget_max=10000,
        )
    ]
    fake_agent = FakeDemandAgent()

    saved = collector.save_raw_results(db_session, raw_items)
    classified = fake_agent.collect(
        [item.to_demand_agent_payload() for item in raw_items]
    )

    assert len(saved) == 1
    assert saved[0].title == "Нужен парсер сайта"
    assert saved[0].budget_min == 10000
    assert classified == ["classified-demand"]
    assert fake_agent.received == [
        {
            "source": "fl.ru",
            "title": "Нужен парсер сайта",
            "text": "Нужно собрать данные с сайта. Бюджет 10000 руб.\n\nBudget: 10000 RUB",
            "url": "https://www.fl.ru/projects/456/parser.html",
        }
    ]


def test_profi_collector_builds_search_urls_and_parses_results() -> None:
    html = """
    <html>
      <body>
        <a href="/backoffice/orders/789">Нужна автоматизация отчетов</a>
        <span>Бюджет 20 000 руб.</span>
      </body>
    </html>
    """
    session = FakeSession(html)
    collector = ProfiDemandCollector(keywords=["автоматизация"], session=session)

    items = collector.collect()

    assert "keyword=%D0%B0%D0%B2%D1%82%D0%BE" in session.urls[0]
    assert len(items) == 1
    assert items[0].source == "profi.ru"
    assert items[0].url == "https://profi.ru/backoffice/orders/789"
    assert items[0].budget_min == 20000


def test_avito_collector_builds_search_urls_and_parses_results() -> None:
    html = """
    <html>
      <body>
        <a href="/moskva/predlozheniya_uslug/nuzhen_sayt_123">Нужен сайт для салона</a>
        <p>Оплата 30000 руб.</p>
      </body>
    </html>
    """
    session = FakeSession(html)
    collector = AvitoDemandCollector(keywords=["сайт"], session=session)

    items = collector.collect()

    assert "/rossiya/predlozheniya_uslug?q=%D1%81%D0%B0%D0%B9%D1%82" in session.urls[0]
    assert len(items) == 1
    assert items[0].source == "avito.ru"
    assert items[0].url == "https://www.avito.ru/moskva/predlozheniya_uslug/nuzhen_sayt_123"
    assert items[0].budget_min == 30000


def test_combined_collector_includes_all_sources() -> None:
    collector = RussianMarketplaceDemandCollector(keywords=["сайт"])

    assert [nested.source for nested in collector.collectors] == [
        "kwork",
        "fl.ru",
        "profi.ru",
        "avito.ru",
    ]
