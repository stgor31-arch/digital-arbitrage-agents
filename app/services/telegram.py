import requests

from app.models.deal_match import DealMatch
from app.services.config import settings
from app.services.database import SessionLocal


def _escape_markdown(value: object) -> str:
    text = "" if value is None else str(value)
    for char in ("\\", "`", "*", "_", "[", "]", "(", ")"):
        text = text.replace(char, f"\\{char}")
    return text


def _format_money(value: float | None) -> str:
    if value is None:
        return "n/a"
    if float(value).is_integer():
        return f"${int(value)}"
    return f"${value:.2f}"


class TelegramNotifier:
    parse_mode = "Markdown"

    def __init__(
        self,
        *,
        bot_token: str | None = None,
        chat_id: str | None = None,
    ) -> None:
        self.bot_token = bot_token or settings.telegram_bot_token
        self.chat_id = chat_id or settings.telegram_chat_id

    def send_message(self, text: str) -> None:
        if not self.bot_token or not self.chat_id:
            return

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        requests.post(
            url,
            json={
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": self.parse_mode,
                "disable_web_page_preview": True,
            },
            timeout=15,
        )

    def send_daily_report(self, deals: list[DealMatch]) -> None:
        self.send_message(self.format_daily_report(deals))

    def send_deal_detail(self, deal_id: int) -> None:
        with SessionLocal() as db:
            deal = db.query(DealMatch).filter(DealMatch.id == deal_id).one_or_none()

        if deal is None:
            self.send_message(f"*Deal not found*\nID: `{deal_id}`")
            return

        self.send_message(self.format_deal_detail(deal))

    def send_error_report(self, error: Exception | str) -> None:
        self.send_message(self.format_error_report(error))

    @staticmethod
    def format_daily_report(deals: list[DealMatch]) -> str:
        if not deals:
            return "*Daily Digital Arbitrage Report*\n\nNo promising deals found today."

        lines = [
            "*Daily Digital Arbitrage Report*",
            "",
            f"Found: *{len(deals)}* deal(s)",
            "",
        ]
        for index, deal in enumerate(deals, start=1):
            lines.extend(
                [
                    f"*{index}. {_escape_markdown(deal.title)}*",
                    f"Recommendation: *{_escape_markdown(deal.recommendation)}*",
                    f"Final score: `{deal.final_score:.2f}`",
                    f"Fit: `{deal.fit_score:.0f}` | Complexity: `{deal.complexity_score:.0f}` | Risk: `{deal.risk_score:.0f}`",
                    f"Margin: *{_format_money(deal.expected_margin)}*",
                    f"Deal ID: `{deal.id}`",
                    "",
                ]
            )
        return "\n".join(lines).strip()

    @staticmethod
    def format_deal_detail(deal: DealMatch) -> str:
        return "\n".join(
            [
                "*Deal Detail*",
                "",
                f"*{_escape_markdown(deal.title)}*",
                f"ID: `{deal.id}`",
                f"Recommendation: *{_escape_markdown(deal.recommendation)}*",
                f"Final score: `{deal.final_score:.2f}`",
                f"Fit score: `{deal.fit_score:.0f}`",
                f"Complexity score: `{deal.complexity_score:.0f}`",
                f"Risk score: `{deal.risk_score:.0f}`",
                f"Expected revenue: *{_format_money(deal.expected_revenue)}*",
                f"Expected cost: *{_format_money(deal.expected_cost)}*",
                f"Estimated margin: *{_format_money(deal.expected_margin)}*",
                "",
                f"Analysis: {_escape_markdown(deal.analysis or 'n/a')}",
            ]
        )

    @staticmethod
    def format_error_report(error: Exception | str) -> str:
        return "\n".join(
            [
                "*Digital Arbitrage Error*",
                "",
                f"`{_escape_markdown(type(error).__name__)}`",
                _escape_markdown(error),
            ]
        )


TelegramBotService = TelegramNotifier
