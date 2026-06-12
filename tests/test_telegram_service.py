from app.models.deal_match import DealMatch
from app.services.telegram import TelegramBotService


def test_format_daily_report_with_deals() -> None:
    deals = [
        DealMatch(
            id=1,
            demand_item_id=10,
            supply_item_id=20,
            title="Need Telegram bot -> Bot template",
            expected_revenue=1000,
            expected_cost=150,
            expected_margin=850,
            fit_score=92,
            complexity_score=20,
            risk_score=15,
            final_score=88.5,
            recommendation="excellent",
            score=88.5,
        ),
        DealMatch(
            id=2,
            demand_item_id=11,
            supply_item_id=21,
            title="Excel dashboard -> Spreadsheet freelancer",
            expected_revenue=500,
            expected_cost=200,
            expected_margin=300,
            fit_score=78,
            complexity_score=35,
            risk_score=30,
            final_score=72.25,
            recommendation="good",
            score=72.25,
        ),
    ]

    text = TelegramBotService.format_daily_report(deals)

    assert text.startswith("*Daily Digital Arbitrage Report*")
    assert "Found: *2* deal(s)" in text
    assert "*1. Need Telegram bot -> Bot template*" in text
    assert "Recommendation: *excellent*" in text
    assert "Final score: `88.50`" in text
    assert "Fit: `92` | Complexity: `20` | Risk: `15`" in text
    assert "Margin: *$850*" in text
    assert "Deal ID: `1`" in text
    assert "*2. Excel dashboard -> Spreadsheet freelancer*" in text


def test_format_daily_report_without_deals() -> None:
    text = TelegramBotService.format_daily_report([])

    assert text == "*Daily Digital Arbitrage Report*\n\nNo promising deals found today."


def test_format_error_report() -> None:
    text = TelegramBotService.format_error_report(ValueError("Bad source payload"))

    assert text.startswith("*Digital Arbitrage Error*")
    assert "`ValueError`" in text
    assert "Bad source payload" in text
