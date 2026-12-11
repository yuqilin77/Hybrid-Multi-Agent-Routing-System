from datetime import date

from agents import chat_agent, food_agent, llm, orchestrator


class Resp:
    def __init__(self, text):
        self.text = text


class FakeClient:
    """Stands in for the Gemini client; returns canned text or raises."""

    def __init__(self, text=None, error=None):
        self.text = text
        self.error = error
        self.models = self
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return Resp(self.text)


def use(monkeypatch, client):
    monkeypatch.setattr(llm, "get_client", lambda: client)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def test_prompt_includes_today_and_user_input():
    prompt = orchestrator.build_prompt("weather in {Boston} on Friday", date(2026, 9, 23))
    assert "Today is 2026-09-23 (Wednesday)" in prompt
    assert '"date": "2026-09-24"' in prompt
    assert '"time": "2026-09-24 19:00"' in prompt
    assert "describes the weather" in prompt
    assert prompt.endswith("User Input: weather in {Boston} on Friday")


def test_keeps_supported_actions_in_order(monkeypatch):
    use(monkeypatch, FakeClient('[{"action": "weather"}, {"action": "food"}]'))
    assert [t["action"] for t in orchestrator.route("x")] == ["weather", "food"]


def test_drops_unknown_actions(monkeypatch):
    use(monkeypatch, FakeClient('[{"action": "email"}, "junk", {"action": "calendar"}]'))
    assert orchestrator.route("x") == [{"action": "calendar"}]


def test_empty_list_means_no_task(monkeypatch):
    use(monkeypatch, FakeClient("[]"))
    assert orchestrator.route("x") == []


def test_non_list_output_is_a_failure(monkeypatch):
    use(monkeypatch, FakeClient('{"action": "weather"}'))
    assert orchestrator.route("x") is None


def test_invalid_json_is_a_failure(monkeypatch):
    use(monkeypatch, FakeClient("Sure! Here are your tasks..."))
    assert orchestrator.route("x") is None


def test_api_error_is_a_failure(monkeypatch):
    use(monkeypatch, FakeClient(error=Exception("400 bad request")))
    assert orchestrator.route("x") is None


def test_retries_once_on_503(monkeypatch):
    client = FakeClient(error=Exception("503 UNAVAILABLE"))

    def flaky(**kwargs):
        client.calls += 1
        if client.calls == 1:
            raise client.error
        return Resp('[{"action": "food"}]')

    client.generate_content = flaky
    use(monkeypatch, client)

    assert orchestrator.route("x") == [{"action": "food"}]
    assert client.calls == 2


def test_daily_quota_is_not_retried(monkeypatch):
    client = FakeClient(error=Exception("429 RESOURCE_EXHAUSTED PerDay"))
    use(monkeypatch, client)

    assert orchestrator.route("x") is None
    assert client.calls == 1


def test_param_falls_back_on_null_or_blank():
    task = {"event": None, "time": "  ", "location": 123}
    assert orchestrator.param(task, "event", "Event") == "Event"
    assert orchestrator.param(task, "time", "TBD") == "TBD"
    assert orchestrator.param(task, "location", "Bellevue") == "123"
    assert orchestrator.param(task, "missing", "x") == "x"


def test_chat_agent_asks_for_plain_text(monkeypatch):
    seen = {}

    class Client(FakeClient):
        def generate_content(self, **kwargs):
            seen.update(kwargs)
            return Resp("Hi!")

    use(monkeypatch, Client())
    assert chat_agent.reply("hello") == "Hi!"
    assert "plain text" in seen["config"]["system_instruction"]


def test_food_agent_retries_too(monkeypatch):
    client = FakeClient()

    def flaky(**kwargs):
        client.calls += 1
        if client.calls == 1:
            raise Exception("503 UNAVAILABLE")
        return Resp("Clam chowder.")

    client.generate_content = flaky
    use(monkeypatch, client)

    assert food_agent.recommend("Boston") == "[Food Agent] Clam chowder."
    assert client.calls == 2
