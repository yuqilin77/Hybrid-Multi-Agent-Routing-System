from agents import food_agent


def test_prompt_mentions_weather_when_given():
    prompt = food_agent.build_prompt("Seattle", "Rain")
    assert "The weather there is Rain" in prompt
    assert "suits this weather" in prompt


def test_prompt_leaves_weather_out_when_missing():
    prompt = food_agent.build_prompt("Seattle", None)
    assert "weather" not in prompt.lower()
    assert "Seattle" in prompt
