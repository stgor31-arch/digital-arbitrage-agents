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
            user_feedback="interested",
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
    assert "Each deal is sent separately" in text


def test_format_deal_report() -> None:
    deal = DealMatch(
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
        user_feedback="interested",
        score=88.5,
    )

    text = TelegramBotService.format_deal_report(deal, index=1)

    assert text.startswith("*1. Need Telegram bot -> Bot template*")
    assert "Recommendation: *excellent*" in text
    assert "Feedback: `interested`" in text
    assert "Final score: `88.50`" in text
    assert "Fit: `92` | Complexity: `20` | Risk: `15`" in text
    assert "Margin: *$850*" in text
    assert "Deal ID: `1`" in text


def test_send_daily_report_sends_each_deal_separately() -> None:
    sent = []

    class FakeTelegramBotService(TelegramBotService):
        def send_message(self, text, reply_markup=None):
            sent.append({"text": text, "reply_markup": reply_markup})

    deals = [
        DealMatch(id=1, demand_item_id=10, supply_item_id=20, title="First", final_score=80),
        DealMatch(id=2, demand_item_id=11, supply_item_id=21, title="Second", final_score=75),
    ]

    FakeTelegramBotService(bot_token="token", chat_id="chat").send_daily_report(deals)

    assert len(sent) == 3
    assert "Found: *2* deal(s)" in sent[0]["text"]
    assert sent[0]["reply_markup"] is None
    assert sent[1]["text"].startswith("*1. First*")
    assert sent[1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == (
        "deal_feedback:1:interested"
    )
    assert sent[2]["text"].startswith("*2. Second*")
    assert sent[2]["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == (
        "deal_feedback:2:interested"
    )


def test_format_daily_report_without_deals() -> None:
    text = TelegramBotService.format_daily_report([])

    assert text == "*Daily Digital Arbitrage Report*\n\nNo promising deals found today."


def test_format_error_report() -> None:
    text = TelegramBotService.format_error_report(ValueError("Bad source payload"))

    assert text.startswith("*Digital Arbitrage Error*")
    assert "`ValueError`" in text
    assert "Bad source payload" in text


def test_build_deal_feedback_keyboard() -> None:
    deal = DealMatch(
        id=42,
        demand_item_id=10,
        supply_item_id=20,
        title="Deal",
        final_score=80,
    )

    keyboard = TelegramBotService.build_deal_feedback_keyboard(deal)

    assert keyboard == {
        "inline_keyboard": [
            [
                {"text": "Interested", "callback_data": "deal_feedback:42:interested"},
                {"text": "Reject", "callback_data": "deal_feedback:42:reject"},
            ],
            [
                {"text": "Prepare reply", "callback_data": "deal_feedback:42:prepare_reply"},
                {"text": "Take to work", "callback_data": "deal_feedback:42:take_to_work"},
            ],
        ]
    }


def test_parse_feedback_callback() -> None:
    assert TelegramBotService.parse_feedback_callback(
        "deal_feedback:42:take_to_work"
    ) == (42, "take_to_work")
    assert TelegramBotService.parse_feedback_callback("deal_feedback:bad:reject") is None
    assert TelegramBotService.parse_feedback_callback("deal_feedback:42:unknown") is None
    assert TelegramBotService.parse_feedback_callback("other:42:reject") is None
