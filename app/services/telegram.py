from __future__ import annotations

import requests

from app.models.deal_match import DealMatch
from app.services.config import settings
from app.services.database import SessionLocal
from app.services.deal_feedback import apply_telegram_feedback_action


DEAL_FEEDBACK_ACTIONS = {
    "interested",
    "reject",
    "prepare_reply",
    "take_to_work",
}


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


def _format_score(value: float | None, *, decimals: int = 0) -> str:
    if value is None:
        return "n/a"
    return f"{value:.{decimals}f}"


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

    def send_message(self, text: str, reply_markup: dict | None = None) -> None:
        if not self.bot_token or not self.chat_id:
            return

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": self.parse_mode,
            "disable_web_page_preview": True,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        response = requests.post(
            url,
            json=payload,
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("description", "Telegram sendMessage failed"))

    def send_daily_report(self, deals: list[DealMatch]) -> None:
        self.send_message(self.format_daily_report(deals))
        for index, deal in enumerate(deals, start=1):
            self.send_message(
                self.format_deal_report(deal, index=index),
                reply_markup=self.build_deal_feedback_keyboard(deal),
            )

    def send_deal_detail(self, deal_id: int) -> None:
        with SessionLocal() as db:
            deal = db.query(DealMatch).filter(DealMatch.id == deal_id).one_or_none()

        if deal is None:
            self.send_message(f"*Deal not found*\nID: `{deal_id}`")
            return

        self.send_message(self.format_deal_detail(deal))

    def send_error_report(self, error: Exception | str) -> None:
        self.send_message(self.format_error_report(error))

    def handle_callback_query(self, callback_query: dict) -> str:
        callback_id = callback_query.get("id")
        data = callback_query.get("data", "")
        feedback = self.parse_feedback_callback(data)

        if feedback is None:
            message = "Unsupported callback"
        else:
            deal_id, action = feedback
            with SessionLocal() as db:
                deal = apply_telegram_feedback_action(db, deal_id=deal_id, action=action)
            message = self._feedback_message(deal.id, action)

        if callback_id:
            self.answer_callback_query(callback_id, message)
        return message

    @staticmethod
    def _feedback_message(deal_id: int, action: str) -> str:
        if action == "interested":
            return f"Feedback saved: similar deals boosted for #{deal_id}"
        if action == "reject":
            return f"Deal #{deal_id} rejected"
        if action == "prepare_reply":
            return f"Prepared client reply for deal #{deal_id}"
        if action == "take_to_work":
            return f"Deal #{deal_id} moved to active"
        return f"Feedback saved: deal #{deal_id} -> {action}"

    def answer_callback_query(self, callback_query_id: str, text: str) -> None:
        if not self.bot_token:
            return

        url = f"https://api.telegram.org/bot{self.bot_token}/answerCallbackQuery"
        response = requests.post(
            url,
            json={"callback_query_id": callback_query_id, "text": text},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("description", "Telegram answerCallbackQuery failed"))

    @staticmethod
    def format_daily_report(deals: list[DealMatch]) -> str:
        if not deals:
            return "*Daily Digital Arbitrage Report*\n\nNo promising deals found today."

        return "\n".join(
            [
                "*Daily Digital Arbitrage Report*",
                "",
                f"Found: *{len(deals)}* deal(s)",
                "Each deal is sent separately with its own feedback buttons.",
            ]
        )

    @staticmethod
    def format_deal_report(deal: DealMatch, *, index: int | None = None) -> str:
        title = f"{index}. {deal.title}" if index is not None else deal.title
        return "\n".join(
            [
                f"*{_escape_markdown(title)}*",
                f"Recommendation: *{_escape_markdown(deal.recommendation)}*",
                f"Feedback: `{_escape_markdown(deal.user_feedback or 'none')}`",
                f"Final score: `{_format_score(deal.final_score, decimals=2)}`",
                f"Fit: `{_format_score(deal.fit_score)}` | Complexity: `{_format_score(deal.complexity_score)}` | Risk: `{_format_score(deal.risk_score)}`",
                f"Margin: *{_format_money(deal.expected_margin)}*",
                f"Deal ID: `{deal.id}`",
            ]
        )

    @staticmethod
    def format_deal_detail(deal: DealMatch) -> str:
        return "\n".join(
            [
                "*Deal Detail*",
                "",
                f"*{_escape_markdown(deal.title)}*",
                f"ID: `{deal.id}`",
                f"Recommendation: *{_escape_markdown(deal.recommendation)}*",
                f"Feedback: `{_escape_markdown(deal.user_feedback or 'none')}`",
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
    def build_deal_feedback_keyboard(deal: DealMatch) -> dict:
        return {
            "inline_keyboard": [
                [
                    {
                        "text": "Interested",
                        "callback_data": f"deal_feedback:{deal.id}:interested",
                    },
                    {
                        "text": "Reject",
                        "callback_data": f"deal_feedback:{deal.id}:reject",
                    },
                ],
                [
                    {
                        "text": "Prepare reply",
                        "callback_data": f"deal_feedback:{deal.id}:prepare_reply",
                    },
                    {
                        "text": "Take to work",
                        "callback_data": f"deal_feedback:{deal.id}:take_to_work",
                    },
                ],
            ]
        }

    @classmethod
    def build_daily_report_keyboard(cls, deals: list[DealMatch]) -> dict | None:
        if not deals:
            return None

        keyboard = []
        for deal in deals:
            keyboard.extend(cls.build_deal_feedback_keyboard(deal)["inline_keyboard"])
        return {"inline_keyboard": keyboard}

    @staticmethod
    def parse_feedback_callback(data: str) -> tuple[int, str] | None:
        parts = data.split(":")
        if len(parts) != 3 or parts[0] != "deal_feedback":
            return None

        try:
            deal_id = int(parts[1])
        except ValueError:
            return None

        action = parts[2]
        if action not in DEAL_FEEDBACK_ACTIONS:
            return None

        return deal_id, action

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
