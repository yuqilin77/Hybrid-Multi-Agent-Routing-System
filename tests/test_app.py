from agents import chat_agent, food_agent, orchestrator
from tools.calendar_store import list_events


def post(client, prompt):
    return client.post("/api/smart_agent", json={"prompt": prompt})


def run_food(client, monkeypatch, tasks, weather_ok=True):
    """Send a request with the given tasks and return what the food agent received."""
    monkeypatch.setattr(orchestrator, "route", lambda text: tasks)
    monkeypatch.setattr(orchestrator, "get_weather", lambda loc, date: (
        {"ok": True, "condition": "Rain", "summary": f"{loc}: Rain"} if weather_ok
        else {"ok": False, "summary": f"Could not find '{loc}'."}))
    seen = {}

    def fake_recommend(loc, weather):
        seen.update(loc=loc, weather=weather)
        return "[Food Agent] soup"

    monkeypatch.setattr(food_agent, "recommend", fake_recommend)
    data = post(client, "x").get_json()
    return seen, data


def test_weather_is_passed_to_food(client, monkeypatch):
    seen, data = run_food(client, monkeypatch, [
        {"action": "weather", "location": "Seattle"},
        {"action": "food", "location": "Seattle"},
    ])
    assert seen["weather"] == "Rain"
    assert "weather=Rain" in data["execution_logs"][1]


def test_food_without_location_uses_weather_city(client, monkeypatch):
    seen, _ = run_food(client, monkeypatch, [
        {"action": "weather", "location": "Chicago"},
        {"action": "food"},
    ])
    assert seen == {"loc": "Chicago", "weather": "Rain"}


def test_food_only_gets_no_weather(client, monkeypatch):
    seen, data = run_food(client, monkeypatch, [{"action": "food", "location": "Bellevue"}])
    assert seen["weather"] is None
    assert "weather=none" in data["execution_logs"][0]


def test_weather_for_another_city_is_not_used(client, monkeypatch):
    seen, _ = run_food(client, monkeypatch, [
        {"action": "weather", "location": "Boston"},
        {"action": "food", "location": "Miami"},
    ])
    assert seen == {"loc": "Miami", "weather": None}


def test_weather_is_moved_before_food(client, monkeypatch):
    seen, data = run_food(client, monkeypatch, [
        {"action": "food", "location": "Portland"},
        {"action": "weather", "location": "Portland"},
    ])
    assert seen["weather"] == "Rain"
    assert data["execution_logs"][0] == "[Orchestrator] Reordered tasks so weather runs first"
    assert data["final_response"][0].startswith("[Weather Tool]")


def test_failed_food_does_not_stop_calendar(client, monkeypatch):
    monkeypatch.setattr(orchestrator, "route", lambda text: [
        {"action": "food", "location": "Boston"},
        {"action": "calendar", "event": "Dinner", "time": "7pm"},
    ])

    def broken(loc, weather):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(food_agent, "recommend", broken)

    res = post(client, "food and dinner")
    data = res.get_json()
    assert res.status_code == 200
    assert data["final_response"][0] == "[Food Agent] Could not complete this task right now."
    assert list_events()[0]["event"] == "Dinner"


def test_failed_weather_gives_food_no_weather(client, monkeypatch):
    seen, _ = run_food(client, monkeypatch, [
        {"action": "weather", "location": "Nowhere"},
        {"action": "food"},
    ], weather_ok=False)
    assert seen["weather"] is None


def test_calendar_task_is_saved(client, monkeypatch):
    monkeypatch.setattr(orchestrator, "route", lambda text: [
        {"action": "calendar", "event": "Dinner", "time": "7pm"}])

    post(client, "add dinner at 7pm")
    assert list_events()[0]["event"] == "Dinner"


def test_no_intent_falls_back_to_chat(client, monkeypatch):
    monkeypatch.setattr(orchestrator, "route", lambda text: [])
    monkeypatch.setattr(chat_agent, "reply", lambda text: "Hi there")

    data = post(client, "hello").get_json()
    assert data["parsed_intents"] == []
    assert data["final_response"] == ["[Chat Agent] Hi there"]


def test_router_failure_is_not_sent_to_chat(client, monkeypatch):
    monkeypatch.setattr(orchestrator, "route", lambda text: None)

    def chat_should_not_run(text):
        raise AssertionError("chat was called")

    monkeypatch.setattr(chat_agent, "reply", chat_should_not_run)
    res = post(client, "weather in Boston")
    assert res.status_code == 503
    assert "router" in res.get_json()["error"].lower()


def test_no_city_uses_home_city(client, monkeypatch):
    seen, data = run_food(client, monkeypatch, [{"action": "weather"}, {"action": "food"}])
    assert seen == {"loc": "Testville", "weather": "Rain"}
    assert "[Orchestrator] No city given, using Testville" in data["execution_logs"]


def test_food_alone_with_no_city_uses_home_city(client, monkeypatch):
    seen, data = run_food(client, monkeypatch, [{"action": "food"}])
    assert seen == {"loc": "Testville", "weather": None}
    assert "[Orchestrator] No city given, using Testville" in data["execution_logs"]


def test_chat_fallback_failure_is_503(client, monkeypatch):
    monkeypatch.setattr(orchestrator, "route", lambda text: [])

    def down(text):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(chat_agent, "reply", down)
    assert post(client, "hello").status_code == 503


def test_simple_pages(client):
    assert client.get("/health").status_code == 200
    assert client.get("/welcome").status_code == 200
    assert b"Multi-Agent Orchestrator" in client.get("/ui/agent").data
    assert client.get("/calendar/events").get_json() == []
    assert client.post("/chat", json={}).status_code == 400


def test_null_params_fall_back_to_defaults(client, monkeypatch):
    monkeypatch.setattr(orchestrator, "route", lambda text: [
        {"action": "calendar", "event": None, "time": None}])

    post(client, "add something")
    saved = list_events()[0]
    assert (saved["event"], saved["time"]) == ("Event", "TBD")


def test_empty_prompt_is_rejected(client):
    assert post(client, "   ").status_code == 400


def test_malformed_requests_are_rejected(client):
    assert client.post("/api/smart_agent", json={"prompt": 123}).status_code == 400
    assert client.post("/api/smart_agent", json=["hello"]).status_code == 400
    assert client.post("/api/smart_agent", data="hello",
                       content_type="text/plain").status_code == 400


def test_chat_rejects_bad_numbers(client):
    res = client.post("/chat", json={"prompt": "hi", "temperature": "hot"})
    assert res.status_code == 400


def test_chat_model_failure_is_503(client, monkeypatch):
    def down(*args):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(chat_agent, "reply", down)
    assert client.post("/chat", json={"prompt": "hi"}).status_code == 503
