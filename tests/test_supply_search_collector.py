from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.collectors.supply_search import (
    CATEGORY_SUPPLY_KEYWORDS,
    GitHubSupplyCollector,
    KworkGitHubSupplyCollector,
    KworkSupplyCollector,
    RawSupplyOffer,
)
from app.models.base import Base


class FakeResponse:
    def __init__(self, *, text: str = "", data: dict | None = None) -> None:
        self.text = text
        self.data = data or {}

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return self.data


class FakeSession:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        return self.response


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


def test_supply_keywords_match_demand_categories() -> None:
    assert "telegram_bot" in CATEGORY_SUPPLY_KEYWORDS
    assert "spreadsheet" in CATEGORY_SUPPLY_KEYWORDS
    assert "website" in CATEGORY_SUPPLY_KEYWORDS
    assert "parser" in CATEGORY_SUPPLY_KEYWORDS


def test_kwork_supply_collector_parses_services() -> None:
    html = """
    <html>
      <body>
        <a href="/kwork/123">Сделаю telegram бот для заявок</a>
        <div>Цена 5000 руб. Срок 3 дня.</div>
      </body>
    </html>
    """
    session = FakeSession(FakeResponse(text=html))
    collector = KworkSupplyCollector(categories=["telegram_bot"], session=session)

    offers = collector.collect()

    assert "query=telegram+bot" in session.calls[0]["url"]
    assert len(offers) == 1
    assert offers[0].source == "kwork"
    assert offers[0].category == "telegram_bot"
    assert offers[0].solution_type == "freelancer_service"
    assert offers[0].price == 5000
    assert offers[0].delivery_time == "3 дня"
    assert offers[0].url == "https://kwork.ru/kwork/123"


def test_github_supply_collector_parses_repositories() -> None:
    data = {
        "items": [
            {
                "full_name": "owner/telegram-bot-template",
                "description": "Telegram bot template",
                "html_url": "https://github.com/owner/telegram-bot-template",
                "stargazers_count": 42,
                "license": {"spdx_id": "MIT"},
            }
        ]
    }
    session = FakeSession(FakeResponse(data=data))
    collector = GitHubSupplyCollector(categories=["telegram_bot"], session=session)

    offers = collector.collect()

    assert session.calls[0]["url"] == "https://api.github.com/search/repositories"
    assert session.calls[0]["params"]["sort"] == "stars"
    assert len(offers) == 1
    assert offers[0].source == "github"
    assert offers[0].solution_type == "open_source_code"
    assert offers[0].price == 0
    assert offers[0].seller_rating == 42
    assert "MIT" in offers[0].risk_notes


def test_supply_collector_saves_supply_items(db_session: Session) -> None:
    collector = KworkGitHubSupplyCollector(
        categories=["telegram_bot"],
        collectors=[],
    )
    offers = [
        RawSupplyOffer(
            source="github",
            keyword="telegram bot",
            title="owner/bot",
            description="Open-source bot",
            url="https://github.com/owner/bot",
            category="telegram_bot",
            price=0,
            delivery_time="instant",
            seller_rating=10,
            solution_type="open_source_code",
            risk_notes="Check license.",
        )
    ]

    saved = collector.save_supply_items(db_session, offers)

    assert len(saved) == 1
    assert saved[0].source == "github"
    assert saved[0].category == "telegram_bot"
    assert saved[0].price == 0
    assert saved[0].solution_type == "open_source_code"
    assert saved[0].is_valid_supply is True
