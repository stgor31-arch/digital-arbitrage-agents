from app.services import scheduler


def test_daily_pipeline_runs_steps_in_order(monkeypatch) -> None:
    calls = []

    def fake_collect_demand():
        calls.append("collect_demand")
        return ["demand"]

    def fake_collect_supply():
        calls.append("collect_supply")
        return ["supply"]

    def fake_analyze_deals(demand_items, supply_items):
        calls.append("analyze_deals")
        assert demand_items == ["demand"]
        assert supply_items == ["supply"]
        return ["deal"]

    def fake_generate_sales_messages(deal_matches, demand_items, supply_items):
        calls.append("generate_sales_messages")
        assert deal_matches == ["deal"]
        return ["message"]

    def fake_send_daily_report(deal_matches):
        calls.append("send_daily_report")
        assert deal_matches == ["deal"]

    monkeypatch.setattr(scheduler, "collect_demand", fake_collect_demand)
    monkeypatch.setattr(scheduler, "collect_supply", fake_collect_supply)
    monkeypatch.setattr(scheduler, "analyze_deals", fake_analyze_deals)
    monkeypatch.setattr(scheduler, "generate_sales_messages", fake_generate_sales_messages)
    monkeypatch.setattr(scheduler, "send_daily_report", fake_send_daily_report)

    result = scheduler.daily_pipeline()

    assert calls == [
        "collect_demand",
        "collect_supply",
        "analyze_deals",
        "generate_sales_messages",
        "send_daily_report",
    ]
    assert result == {
        "demand_items": 1,
        "supply_items": 1,
        "deal_matches": 1,
        "sales_messages": 1,
    }


def test_daily_pipeline_logs_and_reports_errors(monkeypatch) -> None:
    class FakeNotifier:
        reported_error = None

        def send_error_report(self, error):
            FakeNotifier.reported_error = error

    error = RuntimeError("collector failed")

    def fake_collect_demand():
        raise error

    monkeypatch.setattr(scheduler, "collect_demand", fake_collect_demand)
    monkeypatch.setattr(scheduler, "TelegramBotService", FakeNotifier)

    try:
        scheduler.daily_pipeline()
    except RuntimeError as exc:
        assert exc is error
    else:
        raise AssertionError("daily_pipeline should re-raise pipeline errors")

    assert FakeNotifier.reported_error is error
